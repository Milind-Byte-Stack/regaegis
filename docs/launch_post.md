# RegAegis — LinkedIn launch post (draft)

**Before posting:** make the GitHub repo public (Settings → General → Danger zone → Change visibility), check the README screenshots show, and have the video and thumbnail ready.

**When:** Tuesday to Thursday, 8–10 am IST. Spend 15 minutes commenting on other reporting posts first. Within the first hour, send it directly to 10 people (former colleagues, reporting leads, recruiters you know).

---

## Post

ESMA says EU firms could save up to €1bn a year by simplifying transaction reporting. The FCA has already cut UK transaction reporting from 65 fields to 52, from 3 April 2028.

If you work in regulatory reporting, the rulebook is moving. So I built a tool to keep up with it.

RegAegis — EMIR & MiFIR copilot. Every answer cited, every change caught.

🔎 Ask: type a field-level question ("when is the transmission of order indicator true?", "how is a cleared IRS valued under EMIR REFIT?") and get a plain-English answer quoting the exact ESMA or FCA rule, paragraph or Q&A, with a link to the source.

📰 Watch: new ESMA and FCA publications turned into one-screen cards: what changed, which fields and controls it touches, who should care, and the key dates.

What I cared about most is that it doesn't bluff:
• Every point must cite a source it actually retrieved, or it's dropped
• If the sources don't cover it, it says "not covered" instead of guessing
• Answers from the older EMIR Q&A are flagged

I tested it on 20 known-answer questions: 18 correct and properly cited. The two misses were field counts that the sources never state outright, and it declined rather than made up a number.

After 20+ years in EMEA regulatory reporting, I think this is where AI helps most: not replacing judgement, but getting you to the right paragraph in seconds.

Built with Python, the Claude API and Streamlit. Video below. Code and the accuracy test are in the first comment.

What reporting question would you throw at it?

#RegulatoryReporting #EMIR #MiFIR #TransactionReporting #RegTech #AI

---

## First comment (post it yourself straight after publishing)

Code, sources and the 20-question accuracy test: https://github.com/Milind-Byte-Stack/regaegis

Not legal or compliance advice; always check the cited source.

---

## Follow-up posts (one Watch card each, 1–2 a week)

1. PS26/15: the fields the FCA is dropping, and what it means for your controls
2. ESMA's "report once" report: what could change for EMIR and MiFIR reporting teams
3. FCA CP26/34 and the draft validation rules: what to check before 2028
4. ESMA's RTS 22/24 report: the changes that were put on hold, and why
