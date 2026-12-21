# REGAEGIS — EMIR & MiFIR copilot

**Every answer cited, every change caught.**

*Reg* (regulation) + *Aegis* (the shield of Greek myth): a shield for regulatory reporting teams.

REGAEGIS answers field-level EMIR and MiFIR reporting questions and tracks what is changing, with every answer tied to an official ESMA or FCA source.

- **Ask:** type a question like *"How should the valuation be reported for a cleared IRS?"* and get a plain-English answer that quotes and links the exact validation rule, guideline paragraph or Q&A. If the sources don't cover it, REGAEGIS says so instead of guessing.
- **Watch:** one-screen summary cards of new ESMA and FCA publications on transaction and trade reporting: what changed, which fields and controls it touches, who should care, and the key dates. A person reviews every card before it is published.

> Not legal or compliance advice. Always check the cited source.

### Ask the rulebook
A field-level question, answered only from official sources. Each numbered marker opens the exact rule or paragraph it came from.

![Ask: a cited answer on how to report the valuation of a cleared IRS](docs/screenshots/ask.png)

### Regulatory watch
Reviewed briefings on new ESMA and FCA publications: key figures, key points, upcoming milestones, and a footnoted source for every point.

![Regulatory watch: the FCA PS26/15 briefing](docs/screenshots/watch.png)

## Accuracy

Tested against 20 known-answer questions (MiFIR, EMIR REFIT, UK PS26/15, and two out-of-scope questions that should be declined):

**18 of 20 correct and properly cited** (17 Dec 2026, each answer marked by hand).

The two misses ask for the total number of fields in an RTS 22 report (65) and an EMIR REFIT report (203). The sources list the fields as numbered tables but never state the total, so REGAEGIS declined rather than count or guess. Questions are in [`tests/questions.yaml`](tests/questions.yaml).

## Guardrails

1. **Only answers from the collected sources.** Every point cites a document, reference and section or rule ID. Citations are checked against what was actually retrieved; anything else is dropped, and an answer with no valid citation becomes "not covered".
2. **Stays in scope.** Questions about other regimes (SFTR, CFTC, ...) are declined even when a source mentions them in passing.
3. **Flags older sources.** Answers relying on the EMIR Q&A, which pre-dates REFIT in places, carry a warning.
4. **Disclaimer on every answer.**
5. **No official documents in this repo.** A download script and links instead.

## How it works

```
sources.yaml            16 official ESMA / FCA sources (EMIR, MiFIR, Watch items)
scripts/fetch_sources.py  downloads them into data/raw/ (not committed)
ingest/build_sections.py  splits PDFs by paragraph / section / Article / Q&A, and
                          validation-rule spreadsheets one rule per row -> data/sections.jsonl
ask/search.py             keyword (BM25) search, aware of field numbers, rule IDs and codes
ask/answer.py             Claude reads the search results, can run up to 3 follow-up
                          searches, and answers in structured JSON with citations
watch/make_card.py        Claude drafts a Watch card from a publication; every point cited
watch/check_updates.py    weekly check of ESMA and FCA pages for new reporting publications
app.py                    Streamlit app with Ask and Watch tabs
tests/                    20-question accuracy test
```

Built with Python, the Claude API (Claude Opus 5.5) and Streamlit.

## Run it

```
pip install -r requirements.txt
python scripts/fetch_sources.py        # then save the few "by hand" files it lists
python ingest/build_sections.py
```
Put your Anthropic API key in a file called `.env` in this folder (it is git-ignored):
```
ANTHROPIC_API_KEY=sk-ant-...
```
Then:
```
streamlit run app.py                                   # the app
python ask/answer.py "When should field 25 be true?"   # one question from the terminal
python tests/run_eval.py                               # the accuracy test -> tests/results.md
python watch/check_updates.py                          # weekly: anything new?
python watch/make_card.py W4                           # draft a Watch card
```

## Sources

EMIR REFIT guidelines (ESMA74-362-2281), validation rules (ESMA74-362-2683), EMIR Q&A (ESMA70-1861941480-52), RTS 22 (EU 2017/590), MiFIR transaction reporting guidelines (ESMA/2016/1452), Q&A on MiFIR data reporting, validation rules (ESMA65-8-2594), technical reporting instructions (ESMA65-8-2356), MiFIR data quality framework (May 2025), ESMA's "report once" final report (Jul 2026), ESMA's RTS 22/24 final report (Jun 2025), FCA PS26/15, FCA CP26/34 and the FCA's draft validation rules. Full list with links: [`sources.yaml`](sources.yaml).

## Limits

- Coverage is limited to the documents in `sources.yaml`; Level 1 texts (MiFIR, EMIR) are not included.
- Keyword search can miss a section phrased very differently from the question; follow-up searches reduce this but don't remove it.
- Watch cards are drafted by AI and reviewed by a person; they summarise, they don't replace reading the publication.
