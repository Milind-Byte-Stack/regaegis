"""Weekly check: list new publications on the ESMA and FCA pages that Watch follows.

Usage (from the repo folder):   python watch/check_updates.py

It reads the pages under `watch_pages` in sources.yaml, collects their links, and prints
the ones it hasn't seen before that look relevant to transaction or trade reporting.
Seen links are stored in data/watch_seen.json. The first run only records what is there.

When something relevant appears: download it into data/raw/ (name it W7_..., W8_...),
add it to sources.yaml under `watch`, re-run ingest/build_sections.py, then
python watch/make_card.py W7. Free: no API calls.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from html import unescape
from pathlib import Path
from urllib.parse import urljoin

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
SEEN = ROOT / "data" / "watch_seen.json"
HEADERS = {"User-Agent": "RegAegis watch (personal research project)"}
LINK = re.compile(r'<a\b[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
KEYWORDS = re.compile(
    r"transaction report|trade report|reporting|EMIR|MiFIR|MiFID|RTS 22|RTS 2[24]|SFTR|data quality|"
    r"validation rule|trade repositor|UTI|LEI|ISIN|ARM|FIRDS|report once|simplif",
    re.IGNORECASE,
)


def page_links(url: str) -> list[tuple[str, str]]:
    r = requests.get(url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    out = []
    for href, label in LINK.findall(r.text):
        text = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", label))).strip()
        if len(text) < 15:          # menus, icons, "Read more"
            continue
        out.append((urljoin(url, href), text))
    return out


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    pages = yaml.safe_load((ROOT / "sources.yaml").read_text(encoding="utf-8")).get("watch_pages", [])
    seen = json.loads(SEEN.read_text(encoding="utf-8")) if SEEN.exists() else {}
    first_run = not seen
    new_relevant, new_other, failed = [], 0, []
    for page in pages:
        try:
            links = page_links(page)
        except requests.RequestException as e:
            failed.append((page, str(e)))
            continue
        for link, text in links:
            if link in seen:
                continue
            seen[link] = {"title": text, "first_seen": date.today().isoformat(), "page": page}
            if KEYWORDS.search(text):
                new_relevant.append((text, link))
            else:
                new_other += 1
    SEEN.parent.mkdir(parents=True, exist_ok=True)
    SEEN.write_text(json.dumps(seen, indent=1, ensure_ascii=False), encoding="utf-8")

    if first_run:
        print(f"First run: recorded {len(seen)} links. Next time, only new ones will show.")
    elif new_relevant:
        print(f"{len(new_relevant)} new item(s) that look relevant to reporting:\n")
        for text, link in new_relevant:
            print(f"  - {text}\n    {link}")
    else:
        print("Nothing new that looks relevant to reporting.")
    if not first_run and new_other:
        print(f"\n({new_other} other new link(s) skipped as not reporting-related.)")
    for page, err in failed:
        print(f"\nCouldn't read {page}: {err}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
