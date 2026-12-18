"""RegAegis app: Ask and Watch tabs.

Run from the repo folder:   streamlit run app.py
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from ask.answer import DISCLAIMER, NOT_COVERED, Asker, load_env
from ask.search import location

ROOT = Path(__file__).resolve().parent
CARDS = ROOT / "watch" / "cards"
STATUS_LABEL = {"final_rule": "Final rule", "consultation": "Consultation", "recommendation": "Recommendation",
                "report": "Report", "news": "News"}
EXAMPLES = [
    "How should the valuation be reported for a cleared IRS?",
    "When should the transmission of order indicator be set to true?",
    "What is the deadline for submitting a MiFIR transaction report?",
    "What does FCA PS26/15 change in UK transaction reporting?",
]

st.set_page_config(page_title="RegAegis — EMIR & MiFIR copilot", page_icon="🛡️", layout="wide")
st.title("🛡️ RegAegis — EMIR & MiFIR copilot")
st.caption("Every answer cited, every change caught.")


@st.cache_resource
def get_asker() -> Asker:
    load_env()
    return Asker()


def cite_list(cites: list[str], sources: dict) -> str:
    parts = []
    for c in cites:
        s = sources.get(c, {})
        parts.append(f"[{c}]({s['url']})" if s.get("url") else c)
    return " ".join(parts)


def show_answer(q: str) -> None:
    try:
        asker = get_asker()
    except FileNotFoundError as e:
        st.error(str(e))
        return
    with st.spinner("Searching the sources and writing a cited answer..."):
        try:
            r = asker.ask(q)
        except Exception as e:  # show API problems in the page instead of a stack trace
            st.error(f"Couldn't get an answer: {e}")
            return
    if r.covered:
        st.markdown(r.answer)
        if r.older_source:
            st.warning("This answer relies on an older source (parts pre-date EMIR REFIT). "
                       "Check it against the current guidelines.")
        st.subheader("Sources")
        for s in r.sources:
            ref = f" ({s['ref']})" if s.get("ref") else ""
            with st.expander(f"[{s['id']}] {s['doc_title']}{ref}, {location(s)}"):
                st.markdown(f"> {s['quote']}")
                st.markdown(f"[Open the official document]({s['url']})")
    else:
        st.info(NOT_COVERED)
    if r.note:
        st.caption(r.note)
    with st.expander("How RegAegis searched"):
        for i, sq in enumerate(r.searches, start=1):
            st.write(f"{i}. {sq}")
        st.write(f"{len(r.retrieved)} sections read.")
    st.caption(DISCLAIMER)


ask_tab, watch_tab = st.tabs(["Ask", "Watch"])

with ask_tab:
    st.write("Ask a field-level EMIR or MiFIR reporting question. Answers come only from official "
             "ESMA and FCA sources, with a citation on every point.")
    if "q" not in st.session_state:
        st.session_state.q = ""
    cols = st.columns(len(EXAMPLES))
    for col, ex in zip(cols, EXAMPLES):
        if col.button(ex, use_container_width=True):
            st.session_state.q = ex
    q = st.text_input("Your question", key="q", placeholder="e.g. What values can the trading capacity field take?")
    if st.button("Ask", type="primary") and q.strip():
        show_answer(q.strip())

with watch_tab:
    st.write("One-screen summaries of new ESMA and FCA publications on transaction and trade reporting. "
             "Each card is drafted from the publication and reviewed by a person before it appears here.")
    cards = []
    for p in sorted(CARDS.glob("*.json")):
        try:
            cards.append((p, json.loads(p.read_text(encoding="utf-8"))))
        except json.JSONDecodeError:
            st.warning(f"Couldn't read {p.name}")
    show_drafts = st.toggle("Show drafts awaiting review", value=False)
    shown = [(p, c) for p, c in cards if c.get("review") == "approved" or show_drafts]
    if not shown:
        st.info("No approved cards yet. Create one with: python watch/make_card.py W4"
                if not cards else "No approved cards yet. Turn on 'Show drafts' to review them.")
    for path, card in sorted(shown, key=lambda pc: pc[1].get("key_dates", [{}])[0].get("date", ""), reverse=True):
        src = card.get("sources", {})
        with st.container(border=True):
            badge = STATUS_LABEL.get(card.get("status"), card.get("status", ""))
            draft = " · DRAFT" if card.get("review") != "approved" else ""
            st.caption(f"{badge} · {', '.join(card.get('doc_ids', []))}{draft}")
            st.subheader(card["title"])
            st.write(card["headline"])
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**What changed**")
                for it in card["what_changed"]:
                    st.markdown(f"- {it['text']} {cite_list(it['cites'], src)}")
                if card.get("fields_and_controls"):
                    st.markdown("**Fields and controls affected**")
                    for it in card["fields_and_controls"]:
                        st.markdown(f"- {it['text']} {cite_list(it['cites'], src)}")
            with c2:
                st.markdown("**Who should care**")
                for it in card["who_should_care"]:
                    st.markdown(f"- {it['text']} {cite_list(it['cites'], src)}")
                if card.get("key_dates"):
                    st.markdown("**Key dates**")
                    for it in card["key_dates"]:
                        st.markdown(f"- **{it['date']}**: {it['what']} {cite_list(it['cites'], src)}")
            if card.get("review") != "approved":
                if st.button("Approve this card", key=f"approve-{path.name}"):
                    card["review"] = "approved"
                    path.write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
                    st.rerun()
    st.caption(DISCLAIMER)
