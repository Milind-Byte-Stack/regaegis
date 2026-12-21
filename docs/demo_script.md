# REGAEGIS — 3-minute demo video script

Record the screen with the app open (`streamlit run app.py`), browser zoomed to 125% so text is readable on a phone. Speak over it; no need to show your face. Windows: press **Win + Alt + R** (Xbox Game Bar) to record, or use the Snipping Tool's video mode.

Run each question once before recording so you know what comes back, then record in one take or three short clips.

---

**0:00–0:20 — The problem (Ask tab open, empty)**

> "ESMA says EU firms could save up to a billion euros a year by simplifying transaction reporting, and the FCA has just cut UK reporting from 65 fields to 52. If you work in regulatory reporting, the rulebook is moving under your feet. So I built REGAEGIS: an EMIR and MiFIR copilot where every answer is cited and every change is caught."

**0:20–1:10 — Ask (field-level question)**

Point at the three "how it works" boxes, then click the example *"How should the valuation be reported for a cleared IRS?"*, then **Ask**.

> "I ask a question the way I would on the desk. REGAEGIS searches the ESMA guidelines, validation rules and Q&As, and answers only from them."

When the answer appears, point at a citation, open one source in **Sources**:

> "Every line is tied to a source: here, the EMIR REFIT validation rule that says field 2.24 must be CCPV when the trade is cleared, and the guideline paragraph on daily valuation. One click takes me to the official document."

Open **How REGAEGIS searched**:

> "If the first search misses, it searches again with better terms, so it can find a rule phrased differently from my question."

**1:10–1:40 — Saying no (the guardrail)**

Type: *"What are the SFTR reporting deadlines for securities lending?"* → **Ask**.

> "And when the sources don't cover something, it says so instead of guessing. For a compliance tool, 'I don't know' is a feature."

**1:40–2:30 — Watch (change feed)**

Switch to the **Regulatory watch** tab. Pause on the Upcoming milestones panel, then the PS26/15 card's key figures, then click **Read the full briefing**.

> "Watch turns new ESMA and FCA publications into one-screen cards: what changed, which reporting fields and controls it touches, who should care and the key dates. Here's PS26/15: 3 April 2028, and the fields that go. Each point links back to the paragraph it came from, and I review every card before it's published."

**2:30–3:00 — Proof and close**

Show the README accuracy section on GitHub (or say it):

> "I tested it against 20 known-answer questions: 18 correct and properly cited. The two misses were field counts the sources never state, and it declined rather than guessed. Code and the test are on GitHub, link in the comments. Not legal advice — always check the source."

---

**Thumbnail:** a screenshot of an Ask answer with citations, with the text "Every answer cited." in large letters. Make it in Canva or PowerPoint (1280×720).
