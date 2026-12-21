"""Draft a Watch card: a one-screen summary of a regulatory publication.

Usage (from the repo folder):
    python watch/make_card.py W1 W2      # one card from the ESMA report + its press release
    python watch/make_card.py W4         # FCA PS26/15

Claude reads every section of the given documents (from data/sections.jsonl) and writes:
what changed, which reporting fields and controls it touches, who should care, and key
dates. Every point must cite a section ID; points without a valid citation are dropped.

The card is saved to watch/cards/<first ID>.json with status "draft". It only appears in
the app's Watch tab once you review it and click Approve (or set status to "approved").
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ask.answer import MODEL, format_sections, load_env  # noqa: E402
from ask.search import SECTIONS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CARDS = ROOT / "watch" / "cards"
PRICE_IN, PRICE_OUT = 4.0, 20.0   # $ per million tokens, Claude Opus 5.5

SYSTEM = """You are RegAegis Watch. You write one-screen summary cards of regulatory publications
for transaction and trade reporting professionals (EMIR, MiFIR, UK MiFIR).

Use ONLY the source sections in the user message. Each has an ID in square brackets.
Every item you write must carry the ID(s) of the section(s) that support it in "cites".
Do not use outside knowledge. If something isn't in the sections, leave it out.

Write for a reporting analyst or head of regulatory reporting:
- title: short, news-style, e.g. "FCA PS26/15: UK transaction reporting cut from 65 to 52 fields".
- headline: one sentence on why this matters to a reporting team.
- what_changed: 3-6 concrete changes or proposals. Say clearly if something is a proposal,
  recommendation or consultation rather than a final rule.
- fields_and_controls: specific reporting fields, validation rules, reconciliation or data-quality
  controls affected. Use field numbers and names as the source writes them. 0-6 items.
- who_should_care: types of firm or team affected, 1-4 items.
- key_dates: dates in YYYY-MM-DD where the source gives a full date (else as written), with what happens.
- key_figures: 2-4 headline numbers or dates a reader should remember, as a short value
  (e.g. "65 → 52", "3 Apr 2028", "5 → 3 yrs") and a few-word label (e.g. "transaction report fields").
  Only figures the sections state.
- status: one of final_rule, consultation, recommendation, report, news.
Keep every item to one or two sentences. Plain English.
"""

ITEM = {
    "type": "object",
    "properties": {"text": {"type": "string"}, "cites": {"type": "array", "items": {"type": "string"}}},
    "required": ["text", "cites"],
    "additionalProperties": False,
}
DATE_ITEM = {
    "type": "object",
    "properties": {"date": {"type": "string"}, "what": {"type": "string"},
                   "cites": {"type": "array", "items": {"type": "string"}}},
    "required": ["date", "what", "cites"],
    "additionalProperties": False,
}
FIGURE_ITEM = {
    "type": "object",
    "properties": {"value": {"type": "string"}, "label": {"type": "string"},
                   "cites": {"type": "array", "items": {"type": "string"}}},
    "required": ["value", "label", "cites"],
    "additionalProperties": False,
}
SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "headline": {"type": "string"},
        "status": {"type": "string", "enum": ["final_rule", "consultation", "recommendation", "report", "news"]},
        "what_changed": {"type": "array", "items": ITEM},
        "fields_and_controls": {"type": "array", "items": ITEM},
        "who_should_care": {"type": "array", "items": ITEM},
        "key_dates": {"type": "array", "items": DATE_ITEM},
        "key_figures": {"type": "array", "items": FIGURE_ITEM},
    },
    "required": ["title", "headline", "status", "what_changed", "fields_and_controls", "who_should_care", "key_dates",
                 "key_figures"],
    "additionalProperties": False,
}


def load_doc_sections(doc_ids: list[str]) -> list[dict]:
    if not SECTIONS.exists():
        raise FileNotFoundError(f"{SECTIONS} not found. Run: python ingest/build_sections.py")
    wanted = set(doc_ids)
    return [d for d in map(json.loads, SECTIONS.open(encoding="utf-8")) if d["doc_id"] in wanted]


def clean_items(items: list[dict], valid: set[str], dropped: list[str]) -> list[dict]:
    out = []
    for it in items:
        cites = [c.strip("[] ") for c in it.get("cites", []) if c.strip("[] ") in valid]
        if cites:
            out.append({**it, "cites": cites})
        else:
            dropped.append(it.get("text") or it.get("what") or it.get("label", ""))
    return out


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    doc_ids = [a.upper() for a in sys.argv[1:] if not a.startswith("-")]
    if not doc_ids:
        print("Usage: python watch/make_card.py W1 [W2 ...]")
        return 1
    load_env()
    secs = load_doc_sections(doc_ids)
    if not secs:
        print(f"No sections found for {', '.join(doc_ids)}.")
        return 1
    text = format_sections(secs)
    est_tokens = len(text) // 4
    est_cost = est_tokens / 1e6 * PRICE_IN + 4000 / 1e6 * PRICE_OUT
    print(f"{len(secs)} sections from {', '.join(doc_ids)}, about {est_tokens:,} tokens.")
    print(f"Estimated cost: about ${est_cost:.2f}")
    if "--yes" not in sys.argv and input("Go ahead? (y/n) ").strip().lower() != "y":
        print("Cancelled.")
        return 0

    client = anthropic.Anthropic()
    try:
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
            system=SYSTEM,
            messages=[{"role": "user", "content": f"Source sections:\n\n{text}\n\n===\n\nWrite the Watch card."}],
        )
    except anthropic.APIStatusError as e:
        print(f"API error {e.status_code}: {e.message}")
        return 1
    except anthropic.APIConnectionError:
        print("Couldn't reach the Anthropic API. Check your internet connection.")
        return 1
    if response.stop_reason in ("refusal", "max_tokens"):
        print(f"No card: the model stopped ({response.stop_reason}).")
        return 1
    card = json.loads(next(b.text for b in response.content if b.type == "text"))

    by_id = {s["id"]: s for s in secs}
    dropped: list[str] = []
    keys = ("what_changed", "fields_and_controls", "who_should_care", "key_dates", "key_figures")
    for key in keys:
        card[key] = clean_items(card.get(key, []), set(by_id), dropped)
    used = sorted({c for key in keys
                   for it in card[key] for c in it["cites"]})
    card["sources"] = {
        c: {"doc_id": by_id[c]["doc_id"], "doc_title": by_id[c]["doc_title"], "ref": by_id[c].get("ref", ""),
            "url": by_id[c]["url"], "page": by_id[c].get("page"), "sheet": by_id[c].get("sheet"),
            "row": by_id[c].get("row")}
        for c in used
    }
    card["doc_ids"] = doc_ids
    card["created"] = date.today().isoformat()
    card["review"] = "draft"
    CARDS.mkdir(parents=True, exist_ok=True)
    path = CARDS / f"{doc_ids[0]}.json"
    path.write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")

    cost = response.usage.input_tokens / 1e6 * PRICE_IN + response.usage.output_tokens / 1e6 * PRICE_OUT
    print(f"\n{card['title']}\n{card['headline']}\n")
    for key, label in (("what_changed", "What changed"), ("fields_and_controls", "Fields and controls"),
                       ("who_should_care", "Who should care")):
        print(label + ":")
        for it in card[key]:
            print(f"  - {it['text']} [{', '.join(it['cites'])}]")
    print("Key figures:")
    for it in card["key_figures"]:
        print(f"  - {it['value']}  {it['label']} [{', '.join(it['cites'])}]")
    print("Key dates:")
    for it in card["key_dates"]:
        print(f"  - {it['date']}: {it['what']} [{', '.join(it['cites'])}]")
    if dropped:
        print(f"\n(Dropped {len(dropped)} item(s) without a valid citation.)")
    print(f"\nSaved draft to {path.relative_to(ROOT)}. Cost about ${cost:.2f}.")
    print("Review it in the app's Watch tab and click Approve.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
