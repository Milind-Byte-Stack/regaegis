"""Keyword search (BM25) over data/sections.jsonl.

Tuned for reporting questions: field numbers (2.12), rule IDs (VR-001, EMIR-VR-1002),
codes (CCPV, NEWT, SESH) and Article / Q&A references are kept as whole tokens, and
an exact match on a section ID or field name counts extra.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECTIONS = ROOT / "data" / "sections.jsonl"

TOKEN = re.compile(r"[a-z0-9]+(?:[.\-_/][a-z0-9]+)*")
STOP = set("""a an and are as at be by can do does for from how i in is it its of on or
should the this to what when where which who why will with under shall must my we
our your there their than that these those into if""".split())

K1, B = 1.4, 0.75


def tokens(text: str) -> list[str]:
    out = []
    for t in TOKEN.findall(text.lower()):
        if t in STOP:
            continue
        out.append(t)
        if any(c in t for c in ".-_/"):          # "emir-vr-1002" also matches "1002"
            out.extend(p for p in re.split(r"[.\-_/]", t) if p and p not in STOP and not p.isdigit())
    return out


class Index:
    def __init__(self, path: Path = SECTIONS):
        if not path.exists():
            raise FileNotFoundError(f"{path} not found. Run: python ingest/build_sections.py")
        self.docs = [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]
        self.tf, self.len = [], []
        df = Counter()
        for d in self.docs:
            head = f"{d.get('section_id', '')} {d.get('field', '')}"
            c = Counter(tokens(f"{head} {head} {d['text']}"))   # heading terms weigh double
            self.tf.append(c)
            self.len.append(sum(c.values()))
            df.update(c.keys())
        n = len(self.docs)
        self.avg = sum(self.len) / max(n, 1)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.postings = defaultdict(list)
        for i, c in enumerate(self.tf):
            for t in c:
                self.postings[t].append(i)

    def search(self, query: str, k: int = 10, per_doc: int = 5) -> list[dict]:
        q = tokens(query)
        scores = Counter()
        for t in set(q):
            idf = self.idf.get(t)
            if idf is None:
                continue
            for i in self.postings[t]:
                f = self.tf[i][t]
                scores[i] += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * self.len[i] / self.avg))
        ql = query.lower()
        for i in list(scores):
            d = self.docs[i]
            sid = str(d.get("section_id", "")).lower()
            field = str(d.get("field", "")).lower()
            if len(sid) > 2 and re.search(rf"(?<![\w.]){re.escape(sid)}(?![\w.])", ql):
                scores[i] *= 1.5
            if len(field) > 4 and field in ql:
                scores[i] *= 1.3
        results, used = [], Counter()
        for i, s in scores.most_common():
            d = self.docs[i]
            if used[d["doc_id"]] >= per_doc:
                continue
            used[d["doc_id"]] += 1
            results.append({**d, "score": round(s, 2)})
            if len(results) >= k:
                break
        return results


def location(d: dict) -> str:
    if d.get("page"):
        loc = f"p. {d['page']}" + (f"-{d['page_end']}" if d.get("page_end", d["page"]) != d["page"] else "")
    else:
        loc = f"sheet '{d.get('sheet')}', row {d.get('row')}"
    if d.get("inner_file"):
        loc += f" of {d['inner_file']}"
    return loc


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    idx = Index()
    for r in idx.search(" ".join(sys.argv[1:]) or "valuation cleared IRS"):
        print(f"{r['score']:>7}  {r['id']:<30} {location(r)}")
        print("         " + re.sub(r"\s+", " ", r["text"])[:160])
