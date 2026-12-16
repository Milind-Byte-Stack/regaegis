"""Run the 20-question accuracy test and write tests/results.md for marking.

Usage (from the repo folder):
    python tests/run_eval.py            # all questions
    python tests/run_eval.py Q03 Q12    # just these

The script does an automatic first check (covered vs not covered, and whether the
answer cites one of the expected documents). The real score is Milind's: open
tests/results.md and mark each answer correct and properly cited, or not.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ask.answer import Asker  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "tests" / "questions.yaml"
RESULTS = ROOT / "tests" / "results.md"


def auto_check(q: dict, r) -> tuple[bool, str]:
    if not q["expected_covered"]:
        return (not r.covered, "said not covered" if not r.covered else "answered something out of scope")
    if not r.covered:
        return False, "said not covered" + (f" ({r.note})" if r.note else "")
    cited = {s["doc_id"] for s in r.sources}
    want = set(q.get("expected_sources") or [])
    if want and not cited & want:
        return False, f"cited {', '.join(sorted(cited))}, expected one of {', '.join(sorted(want))}"
    if q.get("expect_older_source_flag") and not r.older_source:
        return False, "older-source flag missing"
    return True, f"cited {', '.join(sorted(cited))}"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    qs = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))["questions"]
    only = {a.upper() for a in sys.argv[1:]}
    if only:
        qs = [q for q in qs if q["id"] in only]
    asker = Asker()
    out = [f"# RegAegis accuracy test - {datetime.now():%d %b %Y %H:%M}", "",
           "Mark each answer: **Correct and cited?** yes / no. The final score is the count of yes.", ""]
    passed = 0
    for q in qs:
        print(f"{q['id']}: {q['question']}")
        r = asker.ask(q["question"])
        ok, why = auto_check(q, r)
        passed += ok
        print(f"     auto-check: {'PASS' if ok else 'CHECK'} - {why}")
        out += [f"## {q['id']}. {q['question']}", "",
                f"**Expected:** {q['expected'].strip()}", "",
                "**RegAegis answered:**", "", r.render(), "",
                f"**Searches run:** {' | '.join(r.searches)}", "",
                f"**Auto-check:** {'pass' if ok else 'check'} ({why})", "",
                "**Correct and cited?** ____", "", "---", ""]
    RESULTS.write_text("\n".join(out), encoding="utf-8")
    print(f"\nAuto-check: {passed} of {len(qs)} passed. This is a first pass only.")
    print(f"Mark the real score in {RESULTS.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
