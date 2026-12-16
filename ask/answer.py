"""RegAegis Ask: answer an EMIR / MiFIR reporting question from the collected sources only.

Usage (from the repo folder):
    python ask/answer.py "How should the valuation be reported for a cleared IRS?"

Needs an Anthropic API key in a .env file in the repo folder:
    ANTHROPIC_API_KEY=sk-ant-...
(.env is in .gitignore, so the key never goes to GitHub.)

Guardrails:
  1. Claude sees only the retrieved sections and must cite them. Citations to
     anything else are dropped, and an answer left with no valid citation is
     replaced by "not covered". No citation, no answer.
  2. Every answer ends with the disclaimer.
  3. Answers that rely on an older source (e.g. the pre-REFIT EMIR Q&A) are flagged.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ask.search import Index, location  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODEL = "claude-opus-5-5"
TOP_K = 8            # sections per search
MAX_SEARCHES = 3     # extra searches Claude may run after the first one
DISCLAIMER = "Not legal or compliance advice. Check the source."
NOT_COVERED = ("The collected ESMA and FCA sources don't cover this, so RegAegis won't guess. "
               "Check the regulator's website or ask your compliance team.")

SYSTEM = """You are RegAegis, a rulebook copilot for EMIR and MiFIR transaction reporting.

You answer questions from reporting professionals using ONLY source sections from RegAegis's
library of official ESMA and FCA documents. Each section has an ID in square brackets, e.g.
[E2:4.2.3] or [M4:026]. The user message comes with the results of a first search.

Searching:
- If those sections don't fully answer the question, call search_sections with different terms:
  official terminology, field numbers and names, codes and values (e.g. "ISO 20022 XML schema",
  "field 29 trading capacity DEAL MTCH AOTC", "Table 2 number of fields"). You may use your own
  knowledge to choose search terms, never to supply facts in the answer.
- You have up to 3 extra searches. Stop searching once you have what you need.

Scope:
- RegAegis covers EMIR and MiFIR (EU and UK) transaction and trade reporting only. If the question
  is about another regime (e.g. SFTR, CFTC, MiFID II best execution, MFN) set covered to false, even
  if a source mentions that regime in passing.

Rules:
- Use only facts stated in the sections. Do not use outside knowledge, even if you are confident.
- Every factual sentence in the answer must end with the ID(s) of the section(s) that support it,
  in square brackets, exactly as given, e.g. "... reported daily [E2:para 117]."
- If the sections do not answer the question, set covered to false and leave answer empty.
  A partial answer is fine if you say clearly what the sources do not cover.
- If sections from different regimes or versions disagree (e.g. EMIR vs UK MiFIR, or an older Q&A vs
  newer guidelines), say so and prefer the newer, more specific source.
- Sections marked OLDER SOURCE pre-date EMIR REFIT in places: if you rely on one, say so in the answer.
- Write plain English for a reporting analyst: lead with the direct answer, then the detail. Use
  field numbers, codes and values exactly as the source writes them. Keep it under 200 words.
- List in citations every section ID you cited, each with a short verbatim quote from that section
  that supports the answer.
"""

SCHEMA = {
    "type": "object",
    "properties": {
        "covered": {"type": "boolean"},
        "answer": {"type": "string"},
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"section_id": {"type": "string"}, "quote": {"type": "string"}},
                "required": ["section_id", "quote"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["covered", "answer", "citations"],
    "additionalProperties": False,
}


SEARCH_TOOL = {
    "name": "search_sections",
    "description": ("Keyword search over RegAegis's library of ESMA and FCA EMIR/MiFIR source sections "
                    "(guidelines, RTS, Q&As, validation rules, FCA policy). Returns the best-matching "
                    "sections you haven't seen yet, each with its citable ID."),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {"query": {"type": "string", "description": "Search terms: terminology, field numbers, codes."}},
        "required": ["query"],
        "additionalProperties": False,
    },
}


def load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


@dataclass
class Result:
    question: str
    covered: bool
    answer: str
    sources: list[dict] = field(default_factory=list)   # cited sections, with quote
    older_source: bool = False
    retrieved: list[str] = field(default_factory=list)  # IDs Claude was shown
    searches: list[str] = field(default_factory=list)   # queries run, first one is the question
    note: str = ""

    def render(self) -> str:
        lines = [self.answer if self.covered else NOT_COVERED, ""]
        if self.covered:
            lines.append("Sources:")
            for s in self.sources:
                ref = f" ({s['ref']})" if s.get("ref") else ""
                lines.append(f"  [{s['id']}] {s['doc_title']}{ref}, {location(s)}")
                lines.append(f"      \"{s['quote']}\"")
                lines.append(f"      {s['url']}")
            if self.older_source:
                lines.append("\nNote: this answer relies on an older source (parts pre-date EMIR REFIT). "
                             "Check it against the current guidelines.")
        if self.note:
            lines.append(f"\n({self.note})")
        lines.append(f"\n{DISCLAIMER}")
        return "\n".join(lines)


def format_sections(hits: list[dict]) -> str:
    blocks = []
    for h in hits:
        tag = " OLDER SOURCE" if h.get("older_source") else ""
        head = f"[{h['id']}]{tag} {h['doc_title']} {h.get('ref', '')}, {location(h)}"
        blocks.append(f"{head}\n{h['text']}")
    return "\n\n---\n\n".join(blocks)


class Asker:
    def __init__(self, index: Index | None = None):
        load_env()
        self.index = index or Index()
        self.client = anthropic.Anthropic()

    def _search(self, query: str, by_id: dict) -> str:
        """Run one search, remember the sections, and format only the ones Claude hasn't seen."""
        hits = self.index.search(query, k=TOP_K)
        new = [h for h in hits if h["id"] not in by_id]
        seen = [h["id"] for h in hits if h["id"] in by_id]
        for h in new:
            by_id[h["id"]] = h
        out = format_sections(new) if new else "No new sections."
        if seen:
            out += "\n\n(Also matched, already shown above: " + ", ".join(seen) + ")"
        return out

    def ask(self, question: str) -> Result:
        by_id: dict[str, dict] = {}
        first = self._search(question, by_id)
        res = Result(question=question, covered=False, answer="")
        res.searches = [question]
        messages = [{
            "role": "user",
            "content": f"First search results:\n\n{first}\n\n===\n\nQuestion: {question}",
        }]
        extra = 0
        for _round in range(MAX_SEARCHES + 3):   # hard stop if the model keeps calling tools
            response = self.client.beta.messages.create(
                model=MODEL,
                max_tokens=16000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                cache_control={"type": "ephemeral"},
                output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
                system=SYSTEM,
                tools=[SEARCH_TOOL],
                messages=messages,
            )
            if response.stop_reason != "tool_use":
                break
            if _round == MAX_SEARCHES + 2:
                res.note = "stopped: too many search rounds"
                return res
            messages.append({"role": "assistant", "content": response.content})
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                query = str(block.input.get("query", "")).strip() if isinstance(block.input, dict) else ""
                if extra >= MAX_SEARCHES:
                    content, err = "Search limit reached. Answer from the sections you have.", True
                elif not query:
                    content, err = "Empty query.", True
                else:
                    extra += 1
                    res.searches.append(query)
                    content, err = self._search(query, by_id), False
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": content, "is_error": err})
            messages.append({"role": "user", "content": results})
        res.retrieved = list(by_id)

        if response.stop_reason == "refusal":
            res.note = "the model declined to answer"
            return res
        if response.stop_reason == "max_tokens":
            res.note = "the answer was cut off"
            return res
        text = next((b.text for b in response.content if b.type == "text"), "")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            res.note = "the model's reply could not be read"
            return res

        for c in data.get("citations", []):
            sid = c["section_id"].strip("[] ")
            if sid in by_id and sid not in {s["id"] for s in res.sources}:
                res.sources.append({**by_id[sid], "quote": c["quote"]})
        dropped = [c["section_id"] for c in data.get("citations", []) if c["section_id"].strip("[] ") not in by_id]
        if dropped:
            res.note = f"dropped citations not in the retrieved sections: {', '.join(dropped)}"

        if data.get("covered") and data.get("answer") and res.sources:
            res.covered = True
            res.answer = data["answer"].strip()
            res.older_source = any(s.get("older_source") for s in res.sources)
        elif data.get("covered"):
            res.note = (res.note + "; " if res.note else "") + "answer had no valid citation, so it was withheld"
        return res


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) < 2:
        print('Usage: python ask/answer.py "your question"')
        return 1
    load_env()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("No API key found. Create a file called .env in the regaegis folder containing:\n"
              "ANTHROPIC_API_KEY=sk-ant-...")
        return 1
    try:
        result = Asker().ask(" ".join(sys.argv[1:]))
    except FileNotFoundError as e:
        print(e)
        return 1
    except anthropic.AuthenticationError:
        print("The API key was rejected. Check ANTHROPIC_API_KEY in the .env file.")
        return 1
    except anthropic.PermissionDeniedError:
        print("The API key can't use this model. Check your Console account and credit.")
        return 1
    except anthropic.RateLimitError:
        print("Rate limited even after retries. Wait a minute and try again.")
        return 1
    except anthropic.APIStatusError as e:
        print(f"API error {e.status_code}: {e.message}")
        return 1
    except anthropic.APIConnectionError:
        print("Couldn't reach the Anthropic API. Check your internet connection.")
        return 1
    print(result.render())
    return 0


if __name__ == "__main__":
    sys.exit(main())
