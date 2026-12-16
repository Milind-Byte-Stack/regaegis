# RegAegis

**Every answer cited, every change caught.**

RegAegis is an EMIR and MiFIR rulebook copilot and regulatory change watch.

- **Ask:** field-level reporting questions answered only from official ESMA and FCA sources, with a citation on every answer.
- **Watch:** plain-English summary cards for new ESMA and FCA publications: what changed, which fields and controls are affected, and key dates.

> Not legal or compliance advice. Always check the cited source.

## Setup
```
pip install -r requirements.txt
python scripts/fetch_sources.py
python ingest/build_sections.py
```
Official documents are downloaded locally into `data/raw/` and are not stored in this repo.

## Status
- [x] Day 1: sources collected and split into sections (4,094 sections; 5 of 5 spot checks matched)
- [ ] Day 2: Ask with citations, plus a 20-question accuracy test
- [ ] Day 3: Watch cards and demo
