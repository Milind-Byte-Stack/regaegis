"""Download every source marked direct: true into data/raw/ and list the ones to fetch by hand.

Usage (from the repo folder):  python scripts/fetch_sources.py
"""
from pathlib import Path
import sys

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
HEADERS = {"User-Agent": "RegAegis source fetcher (personal research project)"}


def main() -> int:
    sources = yaml.safe_load((ROOT / "sources.yaml").read_text(encoding="utf-8"))
    RAW.mkdir(parents=True, exist_ok=True)
    manual, failed = [], []
    for group in ("emir", "mifir", "watch"):
        for s in sources.get(group, []):
            if not s.get("direct"):
                manual.append(s)
                continue
            target = RAW / f"{s['id']}_{Path(s['url']).name}"
            if target.exists():
                print(f"[skip] {s['id']} already downloaded")
                continue
            try:
                r = requests.get(s["url"], headers=HEADERS, timeout=60)
                r.raise_for_status()
                target.write_bytes(r.content)
                print(f"[ok]   {s['id']} -> {target.name} ({len(r.content) // 1024} KB)")
            except requests.RequestException as e:
                failed.append((s, str(e)))
                print(f"[fail] {s['id']}: {e}")
    print("\nDownload these by hand into data/raw/ (name them <ID>_<original file name>):")
    for s in manual:
        print(f"  {s['id']}: {s['title']}\n      {s['url']}")
    if failed:
        print("\nFailed downloads - open the link in your browser instead:")
        for s, err in failed:
            print(f"  {s['id']}: {s['url']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
