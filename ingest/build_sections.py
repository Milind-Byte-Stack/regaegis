"""Split every source in data/raw/ into small, citable sections.

Output: data/sections.jsonl, one JSON object per line, each with the document ID,
the section or rule ID, the page (PDFs) or sheet and row (Excel), the source URL
and the text.

  - PDFs are split at numbered paragraphs, section headings, Articles and Q&A
    questions, and keep the page they start on.
  - Excel files (validation rules) become one entry per row.
  - Zip files (e.g. the FCA draft schema) are opened and any Excel, CSV or PDF
    inside is handled the same way.

Usage (from the repo folder):  python ingest/build_sections.py
Add --seed N to pick a different set of 5 spot-check sections.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import random
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

import yaml
from openpyxl import load_workbook
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "sections.jsonl"

MAX_CHARS = 4000          # longer sections are split into parts
MIN_CHARS = 30            # shorter sections are dropped (headers, page furniture)
OLDER_SOURCES = {"E4"}    # parts pre-date EMIR REFIT: Ask must flag answers from these

# Patterns that start a new section in a PDF, most specific first.
HEADING_PATTERNS = [
    ("question", re.compile(r"^((?:[A-Z]{2,6}\s+)?Q(?:uestion)?\s*\d+[a-z]?)\b")),
    # Article / Annex only when the line is a heading ("Article 3" or "Article 3 Definitions"),
    # not a cross-reference inside a sentence ("Article 3(1) of Regulation ...").
    ("article", re.compile(r"^(Article\s+\d+[a-z]?)(?:\s+[A-Z][^.;:()]{0,80})?$")),
    ("annex", re.compile(r"^(Annex\s+[IVXLC\d]+)(?:\s+[A-Z][^.;:()]{0,80})?$", re.IGNORECASE)),
    ("section", re.compile(r"^(\d{1,2}(?:\.\d{1,3}){1,4})\.?\s+\S")),
    ("paragraph", re.compile(r"^(\d{1,4})\.\s+\S")),
]


def load_sources() -> dict[str, dict]:
    data = yaml.safe_load((ROOT / "sources.yaml").read_text(encoding="utf-8"))
    out = {}
    for group in ("emir", "mifir", "watch"):
        for s in data.get(group, []):
            out[s["id"]] = s
    return out


def clean(text: str) -> str:
    text = text.replace(" ", " ").replace("­", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


TOC_LINE = re.compile(r"(\.{4,}|…{2,})\s*\d+\s*$")   # "4.2 Valuation ........ 57"


def next_in_outline(prev: list[int], new: list[int]) -> bool:
    """True if section number `new` can follow `prev` in a document outline.

    Field numbers in tables (e.g. 2.12, 1.4) also look like section numbers;
    requiring the outline order to hold filters most of them out.
    """
    if not prev or (len(new) == 2 and new[1] == 1):   # first heading, or new chapter X.1
        return True
    if new == prev + [1]:                                # first child: 4.2 -> 4.2.1
        return True
    for k in range(min(len(prev), len(new))):           # next sibling at some level
        if new[:k] == prev[:k] and prev[k] < new[k] <= prev[k] + 2 and all(n == 1 for n in new[k + 1:]):
            return True
    return False


def match_heading(line: str, state: dict) -> tuple[str, str] | None:
    """Return (kind, id) if the line starts a new section, else None."""
    if TOC_LINE.search(line):
        return None
    for kind, pat in HEADING_PATTERNS:
        m = pat.match(line)
        if not m:
            continue
        ident = m.group(1).strip()
        if kind == "paragraph":
            # Plain "12." numbers also appear in tables and lists: only accept
            # them when they continue the running paragraph count.
            n = int(ident)
            last = state["para"]
            # Small steps always; bigger jumps (a missed paragraph) only for a real
            # sentence, so short table cells like "12. value" don't break the count.
            if not (n == 1 or last < n <= last + 3 or (last < n <= last + 30 and len(line) > 60)):
                return None
            state["para"] = n
        elif kind == "section":
            nums = [int(x) for x in ident.split(".")]
            if not next_in_outline(state["section"], nums):
                return None
            state["section"] = nums
        return kind, ident
    return None


def split_long(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    parts, buf = [], ""
    for para in re.split(r"\n\s*\n|\n", text):
        if buf and len(buf) + len(para) + 1 > MAX_CHARS:
            parts.append(buf)
            buf = ""
        buf = f"{buf}\n{para}" if buf else para
    if buf:
        parts.append(buf)
    # A single huge paragraph: hard-split it.
    final = []
    for p in parts:
        final.extend(p[i:i + MAX_CHARS] for i in range(0, len(p), MAX_CHARS))
    return final


def pdf_sections(data: bytes) -> tuple[list[dict], int, int]:
    reader = PdfReader(io.BytesIO(data))
    sections: list[dict] = []
    current = None
    state = {"para": 0, "section": []}
    empty_pages = 0

    def close():
        """Store the current section, split into parts of up to MAX_CHARS, each with its own pages."""
        if not current or sum(len(l) for _, l in current["lines"]) < MIN_CHARS:
            return
        parts, buf = [], []
        for pno_, line_ in current["lines"]:
            if buf and sum(len(l) + 1 for _, l in buf) + len(line_) > MAX_CHARS:
                parts.append(buf)
                buf = []
            buf.append((pno_, line_))
        if buf:
            parts.append(buf)
        for n, lines in enumerate(parts, start=1):
            sections.append({
                "section_id": current["section_id"], "kind": current["kind"], "part": n,
                "page": lines[0][0], "page_end": lines[-1][0],
                "text": "\n".join(l for _, l in lines),
            })

    for pno, page in enumerate(reader.pages, start=1):
        try:
            text = clean(page.extract_text() or "")
        except Exception:  # damaged page: skip it, keep going
            text = ""
        if not text:
            empty_pages += 1
            continue
        for line in text.split("\n"):
            line = line.strip()
            if not line:
                continue
            hit = match_heading(line, state)
            if hit:
                kind, ident = hit
                if kind == "paragraph":
                    ident = f"para {ident}"
                close()
                current = {"section_id": ident, "kind": kind, "lines": [(pno, line)]}
            else:
                if current is None:
                    current = {"section_id": f"p{pno}", "kind": "page", "lines": []}
                current["lines"].append((pno, line))
    close()
    return sections, len(reader.pages), empty_pages


BLANK_IDS = {"-", "–", "N/A", "NA", "TBC", "TBD", "NONE", "."}


def pick(headers: list[str], row: list[str], words: tuple[str, ...]) -> str:
    """Value of the first column whose header matches, trying words in order of preference."""
    for w in words:
        for h, v in zip(headers, row):
            if v and v.upper() not in BLANK_IDS and (h.lower() == w if w == "id" else w in h.lower()):
                return v
    return ""


def table_sections(rows: list[list], sheet: str) -> list[dict]:
    """One section per data row, using the first row that looks like a header."""
    rows = [["" if c is None else str(c).strip() for c in r] for r in rows]
    header_idx = None
    for i, r in enumerate(rows[:30]):
        if sum(1 for c in r if c and not re.fullmatch(r"[\d.\-]+", c)) >= 3:
            header_idx = i
            break
    if header_idx is None:
        return []
    headers = [h or f"col{j + 1}" for j, h in enumerate(rows[header_idx])]
    out = []
    for i, r in enumerate(rows[header_idx + 1:], start=header_idx + 2):
        filled = [(h, v) for h, v in zip(headers, r) if v]
        if len(filled) < 2:
            continue
        rule_id = re.sub(r"^\d+\.\s*", "", pick(headers, r, ("rule id", "rule_id", "rule number", "rule no", "error code", "code", "id")))
        field = pick(headers, r, ("field name", "field", "name", "element"))
        text = "\n".join(f"{h}: {v}" for h, v in filled)
        out.append({
            "section_id": rule_id if 0 < len(rule_id) <= 40 else f"{sheet}!row{i}",
            "kind": "rule",
            "sheet": sheet,
            "row": i,
            "field": field,
            "text": text,
        })
    return out


def xlsx_sections(data: bytes) -> list[dict]:
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        out.extend(table_sections([list(r) for r in ws.iter_rows(values_only=True)], ws.title))
    wb.close()
    return out


def csv_sections(data: bytes, name: str) -> list[dict]:
    text = data.decode("utf-8-sig", errors="replace")
    return table_sections(list(csv.reader(io.StringIO(text))), name)


def file_sections(name: str, data: bytes, notes: list[str]) -> list[dict]:
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        secs, pages, empty = pdf_sections(data)
        if empty:
            notes.append(f"{name}: {empty} of {pages} pages had no text (scanned or images?)")
        if pages and len(secs) <= 2 and pages > 3:
            notes.append(f"{name}: only {len(secs)} section(s) from {pages} pages - check the file has the real content")
        return secs
    if ext in (".xlsx", ".xlsm"):
        return xlsx_sections(data)
    if ext == ".csv":
        return csv_sections(data, Path(name).stem)
    if ext == ".zip":
        out, skipped = [], Counter()
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for info in z.infolist():
                inner = info.filename
                if info.is_dir() or "__MACOSX" in inner:
                    continue
                if Path(inner).suffix.lower() in (".pdf", ".xlsx", ".xlsm", ".csv"):
                    for s in file_sections(inner, z.read(info), notes):
                        s["inner_file"] = inner
                        out.append(s)
                else:
                    skipped[Path(inner).suffix.lower() or "(none)"] += 1
        if skipped:
            notes.append(f"{name}: skipped inside zip " + ", ".join(f"{n} x {e}" for e, n in skipped.items()))
        return out
    notes.append(f"{name}: file type {ext} not handled, skipped")
    return []


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=None, help="seed for the 5 spot-check picks")
    args = ap.parse_args()

    sources = load_sources()
    files = sorted(p for p in RAW.iterdir() if p.is_file() and not p.name.startswith("."))
    if not files:
        print(f"No files in {RAW}. Run scripts/fetch_sources.py first.")
        return 1

    all_secs, notes, counts = [], [], Counter()
    for path in files:
        doc_id = path.name.split("_")[0].split(".")[0].upper()
        src = sources.get(doc_id)
        if not src:
            notes.append(f"{path.name}: name doesn't start with a known ID (E1, M3, W2...), skipped")
            continue
        try:
            secs = file_sections(path.name, path.read_bytes(), notes)
        except Exception as e:  # keep going so one bad file doesn't stop the run
            notes.append(f"{path.name}: could not be read ({type(e).__name__}: {e})")
            continue
        seen = Counter()
        for s in secs:
            base = s["section_id"]
            if s.get("part", 1) == 1:
                seen[base] += 1
            for sub_no, part in enumerate(split_long(s["text"]), start=1):
                rec = {k: v for k, v in s.items() if k not in ("text", "part")}
                part_no = max(s.get("part", 1), sub_no)
                rec["id"] = f"{doc_id}:{base}" + (f"#{seen[base]}" if seen[base] > 1 else "")
                if part_no > 1:
                    rec["id"] += f"/part{part_no}"
                rec.update({
                    "doc_id": doc_id,
                    "doc_title": src.get("title", ""),
                    "ref": src.get("ref", ""),
                    "url": src.get("url", ""),
                    "source_file": path.name,
                    "older_source": doc_id in OLDER_SOURCES,
                    "text": part,
                })
                all_secs.append(rec)
                counts[doc_id] += 1
        if not secs:
            notes.append(f"{path.name}: no sections found")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for rec in all_secs:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"Wrote {len(all_secs)} sections to {OUT.relative_to(ROOT)}\n")
    print("Sections per document:")
    for doc_id in sorted(counts, key=lambda d: (d[0], int(re.sub(r"\D", "", d) or 0))):
        kinds = Counter(s["kind"] for s in all_secs if s["doc_id"] == doc_id)
        detail = ", ".join(f"{n} {k}" for k, n in kinds.most_common())
        print(f"  {doc_id:<3} {counts[doc_id]:>6}   ({detail})")
    missing = sorted(set(sources) - set(counts) - {"E1"})
    if missing:
        print(f"\nNo sections from: {', '.join(missing)}")
    if notes:
        print("\nNotes:")
        for n in notes:
            print(f"  - {n}")

    seed = args.seed if args.seed is not None else random.randrange(1000)
    rng = random.Random(seed)
    pool = [s for s in all_secs if len(s["text"]) > 200]
    picks = rng.sample(pool, min(5, len(pool)))
    print(f"\nSpot check (seed {seed}): open each document at the location shown and check the text matches.")
    for i, s in enumerate(picks, start=1):
        where = f"page {s['page']}" if "page" in s else f"sheet '{s.get('sheet')}', row {s.get('row')}"
        if s.get("inner_file"):
            where += f" of {s['inner_file']}"
        snippet = re.sub(r"\s+", " ", s["text"])[:300]
        print(f"\n[{i}] {s['id']}  |  {s['source_file']}, {where}")
        print(f"    {snippet}...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
