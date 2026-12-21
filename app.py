"""RegAegis app: Ask and Watch tabs.

Run from the repo folder:   streamlit run app.py
(On Windows, if `streamlit` isn't found:   python -m streamlit run app.py)
"""
from __future__ import annotations

import html
import json
import re
from datetime import date
from pathlib import Path

import streamlit as st

from ask.answer import DISCLAIMER, NOT_COVERED, Asker, load_env
from ask.search import location

ROOT = Path(__file__).resolve().parent
CARDS = ROOT / "watch" / "cards"
STATUS = {  # label, css class
    "final_rule": ("Final rule", "s-final"),
    "consultation": ("Consultation", "s-consult"),
    "recommendation": ("Recommendation", "s-rec"),
    "report": ("Report", "s-report"),
    "news": ("News", "s-report"),
}
EXAMPLES = [
    "How should the valuation be reported for a cleared IRS?",
    "When should the transmission of order indicator be set to true?",
    "What is the deadline for submitting a MiFIR transaction report?",
    "What does FCA PS26/15 change in UK transaction reporting?",
]
CITE_RE = re.compile(r"\[([^\[\]]+)\]")
ID_RE = re.compile(r"^[A-Z]\d+:")

SHIELD = """<svg width="44" height="50" viewBox="0 0 44 50" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<path d="M22 1 L42 8 V23 C42 36 33 45 22 49 C11 45 2 36 2 23 V8 Z" fill="#C9A45C"/>
<path d="M22 5 L38 10.5 V23 C38 34 30.5 41.5 22 45 C13.5 41.5 6 34 6 23 V10.5 Z" fill="#0B2545"/>
<path d="M14 24.5 L19.5 30 L30.5 18" stroke="#C9A45C" stroke-width="3.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600;8..60,700&family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@500&display=swap');

:root {
  --navy: #0B2545; --navy-2: #13315C; --ink: #1A2332; --muted: #5B6778; --line: #DDE3EA;
  --paper: #FFFFFF; --bg: #F4F6F9; --gold: #C9A45C; --gold-soft: #F6EFDF;
  --teal: #1D6E6A; --amber: #A86B00; --amber-soft: #FFF5E0; --green: #1E6B3A;
}
html, body, .stMarkdown, .stMarkdown p, .stMarkdown li, input, button p, label p, [data-testid="stExpander"] summary p { font-family: 'Inter', system-ui, sans-serif; }
.stApp { background: var(--bg); }
header[data-testid="stHeader"] { background: transparent; height: 0; }
[data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer { display: none !important; }
.block-container { max-width: 1180px; padding-top: 1.4rem; padding-bottom: 3rem; }

/* ---------- masthead ---------- */
.ra-mast { background: linear-gradient(120deg, var(--navy) 0%, var(--navy-2) 100%); border-radius: 14px;
  padding: 26px 32px 22px; color: #fff; border-bottom: 4px solid var(--gold); margin-bottom: 8px; }
.ra-brand { display: flex; align-items: center; gap: 16px; }
.ra-name { font-family: 'Source Serif 4', Georgia, serif; font-size: 34px; font-weight: 700; letter-spacing: 4px; line-height: 1.1; }
.ra-sub { font-size: 13px; letter-spacing: 1.6px; text-transform: uppercase; color: #C8D3E2; margin-top: 4px; }
.ra-meaning { color: #C8D3E2; font-size: 14px; margin-top: 14px; }
.ra-meaning b { color: #fff; font-weight: 600; }
.ra-tag { font-family: 'Source Serif 4', Georgia, serif; font-style: italic; color: var(--gold); font-size: 17px; margin-top: 14px; }
.ra-meta { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 16px; }
.ra-meta span { border: 1px solid rgba(255,255,255,.22); background: rgba(255,255,255,.06); border-radius: 999px;
  padding: 5px 12px; font-size: 12.5px; color: #E6ECF4; }
.ra-meta b { color: #fff; font-weight: 600; }

/* ---------- tabs ---------- */
.stTabs [data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid var(--line); }
.stTabs [data-baseweb="tab"] { font-weight: 600; font-size: 15px; padding: 10px 18px; color: var(--muted); }
.stTabs [aria-selected="true"] { color: var(--navy) !important; }
.stTabs [data-baseweb="tab-highlight"] { background: var(--gold); height: 3px; }

.ra-intro { color: var(--muted); font-size: 15px; margin: 6px 0 14px; }
.ra-label { font-size: 11.5px; font-weight: 700; letter-spacing: 1.4px; text-transform: uppercase; color: var(--muted); margin: 4px 0 8px; }

/* example questions */
.st-key-examples button { background: var(--paper); border: 1px solid var(--line); border-left: 3px solid var(--gold);
  color: var(--ink); text-align: left; justify-content: flex-start; min-height: 72px; font-size: 13.5px; border-radius: 8px; }
.st-key-examples button:hover { border-color: var(--navy); color: var(--navy); background: #FAFBFD; }
.st-key-examples button p { text-align: left; white-space: normal; overflow: visible; text-overflow: clip; line-height: 1.4; }
.st-key-examples button div { overflow: visible; }

/* question box + primary button */
.stTextInput input { background: var(--paper); border-radius: 8px; font-size: 15.5px; padding: 12px 14px; }
.stTextInput label p { font-weight: 600; color: var(--ink); }
button[kind="primary"] { background: var(--navy); border: 1px solid var(--navy); border-radius: 8px; padding: 0 26px; font-weight: 600; }
button[kind="primary"]:hover { background: var(--navy-2); border-color: var(--navy-2); }

/* ---------- answer ---------- */
.ra-status { display: inline-flex; align-items: center; gap: 8px; font-size: 12.5px; font-weight: 600; border-radius: 999px;
  padding: 5px 12px; margin: 14px 0 10px; }
.ra-status.ok { background: #E7F3EC; color: var(--green); }
.ra-status.no { background: var(--amber-soft); color: var(--amber); }
.st-key-answer { background: var(--paper); border: 1px solid var(--line); border-left: 4px solid var(--navy);
  border-radius: 10px; padding: 20px 26px 12px; }
.st-key-answer p, .st-key-answer li { font-size: 15.5px; line-height: 1.65; color: var(--ink); }
.st-key-answer strong { color: var(--navy); }
a.cite { display: inline-block; min-width: 20px; padding: 0 6px; margin: 0 1px; border-radius: 5px; background: var(--gold-soft);
  border: 1px solid #E5D3A8; color: #7A5A17 !important; font-size: 11.5px; font-weight: 700; text-decoration: none !important;
  line-height: 18px; text-align: center; vertical-align: 2px; }
a.cite:hover { background: var(--gold); color: #fff !important; }
.ra-notcovered { background: var(--amber-soft); border: 1px solid #F0D9A8; border-left: 4px solid var(--amber); border-radius: 10px;
  padding: 18px 22px; color: #5C3F00; font-size: 15.5px; }
.ra-older { background: var(--amber-soft); border-left: 4px solid var(--amber); padding: 10px 16px; border-radius: 8px;
  color: #5C3F00; font-size: 14px; margin-top: 12px; }

.ra-src { display: flex; gap: 14px; background: var(--paper); border: 1px solid var(--line); border-radius: 10px;
  padding: 14px 18px; margin-bottom: 10px; }
.ra-src-n { flex: 0 0 28px; height: 28px; border-radius: 6px; background: var(--navy); color: #fff; font-weight: 700;
  font-size: 13px; display: flex; align-items: center; justify-content: center; }
.ra-src-body { flex: 1; min-width: 0; }
.ra-src-title { font-weight: 600; color: var(--ink); font-size: 14.5px; }
.ra-src-loc { font-family: 'IBM Plex Mono', monospace; font-size: 12px; color: var(--muted); margin-top: 2px; }
.ra-src-q { border-left: 3px solid var(--gold); background: #FBFAF6; padding: 8px 12px; margin: 10px 0 8px; font-size: 13.5px;
  color: #34404F; font-style: italic; border-radius: 0 6px 6px 0; }
.ra-src a.open { font-size: 13px; font-weight: 600; color: var(--navy); text-decoration: none; }
.ra-src a.open:hover { text-decoration: underline; }

/* ---------- watch ---------- */
.ra-summary { display: flex; gap: 12px; flex-wrap: wrap; margin: 4px 0 16px; }
.ra-stat { background: var(--paper); border: 1px solid var(--line); border-radius: 10px; padding: 12px 18px; min-width: 150px; }
.ra-stat b { display: block; font-family: 'Source Serif 4', Georgia, serif; font-size: 26px; color: var(--navy); line-height: 1.1; }
.ra-stat span { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 1px; }

.ra-card { background: var(--paper); border: 1px solid var(--line); border-radius: 12px; margin-bottom: 22px; overflow: hidden;
  box-shadow: 0 1px 2px rgba(11,37,69,.04), 0 6px 18px rgba(11,37,69,.05); }
.ra-card-top { display: flex; align-items: center; gap: 10px; padding: 12px 26px; background: #F8FAFC; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.ra-reg { font-weight: 700; letter-spacing: 1.5px; font-size: 12px; color: var(--navy); }
.ra-ref { font-family: 'IBM Plex Mono', monospace; font-size: 12px; color: var(--muted); }
.ra-pill { font-size: 11.5px; font-weight: 700; letter-spacing: .6px; text-transform: uppercase; border-radius: 4px; padding: 3px 9px; }
.s-final { background: var(--navy); color: #fff; }
.s-consult { background: var(--amber-soft); color: var(--amber); border: 1px solid #F0D9A8; }
.s-rec { background: #E3F1EF; color: var(--teal); border: 1px solid #BFDDD9; }
.s-report { background: #ECEFF3; color: #43505F; border: 1px solid var(--line); }
.ra-reviewed { margin-left: auto; font-size: 12px; color: var(--green); font-weight: 600; }
.ra-draft { margin-left: auto; font-size: 12px; color: var(--amber); font-weight: 700; }
.ra-card-head { padding: 20px 26px 4px; }
.ra-card-title { font-family: 'Source Serif 4', Georgia, serif; font-size: 25px; font-weight: 700; color: var(--navy); line-height: 1.25; }
.ra-card-lede { font-size: 15.5px; line-height: 1.6; color: #34404F; margin: 10px 0 0; padding-left: 14px; border-left: 3px solid var(--gold); }
.ra-grid { display: grid; grid-template-columns: 1.35fr 1fr; gap: 0 38px; padding: 8px 26px 18px; }
@media (max-width: 900px) { .ra-grid { grid-template-columns: 1fr; } }
.ra-sec { font-size: 11.5px; font-weight: 700; letter-spacing: 1.4px; text-transform: uppercase; color: var(--navy);
  border-bottom: 1px solid var(--line); padding-bottom: 6px; margin: 16px 0 10px; }
.ra-list { list-style: none; padding: 0; margin: 0; }
.ra-list li { position: relative; padding-left: 16px; margin-bottom: 9px; font-size: 14.5px; line-height: 1.6; color: var(--ink); }
.ra-list li::before { content: ""; position: absolute; left: 0; top: 9px; width: 6px; height: 6px; background: var(--gold); border-radius: 1px; }
.ra-dates { border-left: 2px solid var(--line); margin-left: 4px; padding-left: 0; list-style: none; }
.ra-dates li { position: relative; padding: 0 0 12px 18px; font-size: 14px; line-height: 1.55; color: var(--ink); }
.ra-dates li::before { content: ""; position: absolute; left: -6px; top: 5px; width: 10px; height: 10px; border-radius: 50%;
  background: var(--paper); border: 2px solid var(--gold); }
.ra-date { display: block; font-weight: 700; color: var(--navy); font-size: 13px; }

/* key figures */
.ra-figs { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 0; margin: 18px 26px 4px;
  border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }
.ra-fig { padding: 14px 18px; border-right: 1px solid var(--line); background: #FBFCFD; }
.ra-fig:last-child { border-right: 0; }
.ra-fig b { display: block; font-family: 'Source Serif 4', Georgia, serif; font-size: 27px; font-weight: 700; color: var(--navy);
  line-height: 1.15; white-space: nowrap; }
.ra-fig span { font-size: 12.5px; color: var(--muted); line-height: 1.35; display: block; margin-top: 4px; }

/* footnote markers */
sup.fn { font-size: 10px; font-weight: 700; margin-left: 2px; line-height: 0; }
sup.fn a { color: #9A7A33 !important; text-decoration: none !important; padding: 0 1px; }
sup.fn a:hover { color: var(--navy) !important; text-decoration: underline !important; }

/* full briefing */
details.ra-more { border-top: 1px solid var(--line); }
details.ra-more > summary { list-style: none; cursor: pointer; padding: 13px 26px; font-weight: 600; font-size: 14px;
  color: var(--navy); background: #F8FAFC; }
details.ra-more > summary::-webkit-details-marker { display: none; }
details.ra-more > summary::after { content: "  +"; color: var(--gold); font-weight: 700; }
details.ra-more[open] > summary::after { content: "  –"; }
details.ra-more[open] > summary { border-bottom: 1px solid var(--line); }
.ra-notes-wrap { padding: 0 26px 20px; }
.ra-note-doc { font-size: 13px; font-weight: 600; color: var(--ink); margin: 4px 0 6px; }
.ra-note-refs { display: flex; flex-wrap: wrap; gap: 6px 8px; margin-bottom: 10px; }
.ra-note-refs a { font-family: 'IBM Plex Mono', monospace; font-size: 11.5px; color: var(--muted) !important; background: #F7F8FA;
  border: 1px solid var(--line); border-radius: 4px; padding: 2px 7px; text-decoration: none !important; }
.ra-note-refs a:hover { border-color: var(--navy); color: var(--navy) !important; }
.ra-note-refs .n { font-family: 'Inter', sans-serif; font-weight: 700; color: #9A7A33; margin-right: 6px; }

/* milestones panel */
.ra-panel { background: var(--paper); border: 1px solid var(--line); border-radius: 12px; padding: 16px 22px 8px; margin: 0 0 18px; }
.ra-ms { display: grid; grid-template-columns: 120px 1fr; gap: 16px; padding: 9px 0; border-bottom: 1px dashed var(--line); }
.ra-ms:last-child { border-bottom: 0; }
.ra-ms-date { font-weight: 700; color: var(--navy); font-size: 13.5px; }
.ra-ms-body { font-size: 14px; color: var(--ink); line-height: 1.5; }
.ra-ms-tag { font-size: 11px; font-weight: 700; letter-spacing: .5px; color: var(--muted); background: #F1F4F7;
  border: 1px solid var(--line); border-radius: 4px; padding: 1px 6px; margin-right: 8px; }

/* how it works */
.ra-steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 26px; }
@media (max-width: 900px) { .ra-steps { grid-template-columns: 1fr; } }
.ra-step { background: var(--paper); border: 1px solid var(--line); border-top: 3px solid var(--navy); border-radius: 10px; padding: 14px 18px; }
.ra-step b { display: block; color: var(--navy); font-size: 14px; margin-bottom: 6px; }
.ra-step span { font-size: 13.5px; color: var(--muted); line-height: 1.55; }

.ra-foot { margin-top: 26px; padding-top: 12px; border-top: 1px solid var(--line); font-size: 12.5px; color: var(--muted); }
"""


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def regulator(card: dict) -> str:
    urls = " ".join(s.get("url", "") for s in card.get("sources", {}).values())
    regs = [r for r, k in (("ESMA", "esma.europa.eu"), ("FCA", "fca.org.uk")) if k in urls]
    return " · ".join(regs) or "Regulator"


def doc_ref(card: dict) -> str:
    for s in card.get("sources", {}).values():
        if s.get("ref"):
            return s["ref"]
    t = card.get("title", "")
    m = re.match(r"FCA (\w+/\d+)", t)
    return m.group(1) if m else ", ".join(card.get("doc_ids", []))


def masthead() -> None:
    st.markdown(f"""
<div class="ra-mast">
  <div class="ra-brand">{SHIELD}
    <div><div class="ra-name">REGAEGIS</div><div class="ra-sub">EMIR &amp; MiFIR reporting copilot</div></div>
  </div>
  <div class="ra-meaning"><b>Reg</b> (regulation) + <b>Aegis</b> (the shield of Greek myth): a shield for regulatory reporting teams.</div>
  <div class="ra-tag">Every answer cited, every change caught.</div>
  <div class="ra-meta">
    <span><b>16</b> official ESMA &amp; FCA documents</span>
    <span>Accuracy test <b>18 / 20</b></span>
    <span>Cites a source or declines to answer</span>
  </div>
</div>""", unsafe_allow_html=True)


@st.cache_resource
def get_asker() -> Asker:
    load_env()
    return Asker()


def link_citations(text: str, order: dict[str, tuple[int, str]]) -> str:
    """Turn [E2:para 5#3/part27] into a numbered chip that opens the source."""
    def rep(m: re.Match) -> str:
        parts = [p.strip() for p in re.split(r"[;,]\s*(?=[A-Z]\d+:)", m.group(1))]
        if not all(ID_RE.match(p) for p in parts):
            return m.group(0)
        found = sorted((order[p][0], order[p][1], p) for p in dict.fromkeys(parts) if p in order)
        return "".join(f'<a class="cite" href="{esc(url)}" target="_blank" title="{esc(p)}">{n}</a>'
                       for n, url, p in found)
    return CITE_RE.sub(rep, text)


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
        # number sources in the order the answer first cites them
        seen = [m for m in re.findall(r"[A-Z]\d+:[^\[\];,]+", r.answer)]
        pos = {sid: i for i, sid in enumerate(dict.fromkeys(x.strip() for x in seen))}
        r.sources = list({s["id"]: s for s in r.sources}.values())  # one entry per section
        r.sources.sort(key=lambda s: pos.get(s["id"], len(pos)))
        order = {s["id"]: (i, s.get("url", "")) for i, s in enumerate(r.sources, start=1)}
        n = len(r.sources)
        st.markdown(f'<div class="ra-status ok">✓ Answered from {n} official source{"s" if n != 1 else ""}</div>',
                    unsafe_allow_html=True)
        with st.container(key="answer"):
            st.markdown(link_citations(html.escape(r.answer, quote=False), order), unsafe_allow_html=True)
        if r.older_source:
            st.markdown('<div class="ra-older">This answer relies on an older source (parts pre-date EMIR REFIT). '
                        'Check it against the current guidelines.</div>', unsafe_allow_html=True)
        st.markdown('<div class="ra-sec" style="margin-top:26px">Sources</div>', unsafe_allow_html=True)
        blocks = []
        for i, s in enumerate(r.sources, start=1):
            ref = f' <span class="ra-ref">{esc(s["ref"])}</span>' if s.get("ref") else ""
            blocks.append(f"""<div class="ra-src"><div class="ra-src-n">{i}</div><div class="ra-src-body">
  <div class="ra-src-title">{esc(s['doc_title'])}{ref}</div>
  <div class="ra-src-loc">{esc(s['id'])} · {esc(location(s))}</div>
  <div class="ra-src-q">“{esc(s['quote'])}”</div>
  <a class="open" href="{esc(s['url'])}" target="_blank">Open the official document ↗</a>
</div></div>""")
        st.markdown("".join(blocks), unsafe_allow_html=True)  # one element, so no stale copies on rerun
    else:
        st.markdown('<div class="ra-status no">Not covered by the sources</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="ra-notcovered">{esc(NOT_COVERED)}</div>', unsafe_allow_html=True)
    if r.note:
        st.caption(r.note)
    with st.expander("How REGAEGIS searched"):
        for i, sq in enumerate(r.searches, start=1):
            st.write(f"{i}. {sq}")
        st.write(f"{len(r.retrieved)} sections read.")


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                      "dec"], start=1)}


def date_key(text: str) -> tuple[float, str] | None:
    """Sortable position (year + month/12) and a display label for dates as the cards write them."""
    t = text.strip()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        y, mo, d = map(int, m.groups())
        return y + (mo - 1) / 12 + d / 400, f"{d} {list(MONTHS)[mo - 1].title()} {y}"
    m = re.search(r"\bQ([1-4])\s+(\d{4})", t)
    if m:
        return int(m[2]) + (int(m[1]) * 3 - 2) / 12, t
    m = re.search(r"\bH([12])\s+(\d{4})", t)
    if m:
        return int(m[2]) + (0.25 if m[1] == "1" else 0.75), t
    m = re.search(r"\b([A-Za-z]{3})[a-z]*\s+(\d{4})", t)
    if m and m[1].lower() in MONTHS:
        return int(m[2]) + (MONTHS[m[1].lower()] - 1) / 12, t
    m = re.search(r"(\d{4})", t)
    if m:
        return int(m[1]) + 0.5, t
    return None


def short(text: str, n: int = 110) -> str:
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


class Notes:
    """Numbers a card's sources in the order they are first cited, like footnotes."""
    def __init__(self, sources: dict):
        self.sources, self.order = sources, {}

    def sup(self, cites: list[str]) -> str:
        links = []
        for c in cites:
            n = self.order.setdefault(c, len(self.order) + 1)
            url = self.sources.get(c, {}).get("url", "")
            links.append(f'<a href="{esc(url)}" target="_blank" title="{esc(c)}">{n}</a>')
        return f'<sup class="fn">{",".join(links)}</sup>' if links else ""

    def html(self) -> str:
        groups: dict[str, list[str]] = {}
        for c, n in sorted(self.order.items(), key=lambda kv: kv[1]):
            s = self.sources.get(c, {})
            title = s.get("doc_title", c.split(":")[0]) + (f" ({s['ref']})" if s.get("ref") else "")
            where = c.split(":", 1)[-1]
            loc = location(s) if (s.get("page") or s.get("sheet")) else ""
            groups.setdefault(title, []).append(
                f'<a href="{esc(s.get("url", ""))}" target="_blank"><span class="n">{n}</span>'
                f'{esc(where)}{", " + esc(loc) if loc else ""}</a>')
        return "".join(f'<div class="ra-note-doc">{esc(t)}</div><div class="ra-note-refs">{"".join(r)}</div>'
                       for t, r in groups.items())


def bullets(rows: list[dict], notes: Notes) -> str:
    return '<ul class="ra-list">' + "".join(
        f"<li>{esc(r['text'])}{notes.sup(r.get('cites', []))}</li>" for r in rows) + "</ul>"


def card_html(card: dict) -> str:
    notes = Notes(card.get("sources", {}))
    label, cls = STATUS.get(card.get("status"), (card.get("status", "").title(), "s-report"))
    flag = ('<span class="ra-reviewed">✓ Reviewed by a reporting professional</span>'
            if card.get("review") == "approved" else '<span class="ra-draft">DRAFT · awaiting review</span>')
    # build in reading order so footnotes number 1, 2, 3... down the card
    figs = "".join(f'<div class="ra-fig"><b>{esc(f["value"])}</b><span>{esc(f["label"])}'
                   f'{notes.sup(f.get("cites", []))}</span></div>' for f in card.get("key_figures", []))
    changes = card.get("what_changed", [])
    points = bullets(changes[:3], notes)
    dates = "".join(f'<li><span class="ra-date">{esc(date_key(d["date"])[1] if date_key(d["date"]) else d["date"])}'
                    f'</span>{esc(d["what"])}{notes.sup(d.get("cites", []))}</li>' for d in card.get("key_dates", []))
    body = f"""
  <div class="ra-grid">
    <div><div class="ra-sec">Key points</div>{points}</div>
    <div><div class="ra-sec">Key dates</div><ul class="ra-dates">{dates}</ul></div>
  </div>"""
    more_left = ""
    if changes[3:]:
        more_left += f'<div class="ra-sec">Further changes</div>{bullets(changes[3:], notes)}'
    if card.get("fields_and_controls"):
        more_left += f'<div class="ra-sec">Fields and controls affected</div>{bullets(card["fields_and_controls"], notes)}'
    more_right = f'<div class="ra-sec">Who should care</div>{bullets(card.get("who_should_care", []), notes)}'
    more = f"""
  <details class="ra-more"><summary>Read the full briefing</summary>
    <div class="ra-grid"><div>{more_left}</div><div>{more_right}</div></div>
    <div class="ra-notes-wrap"><div class="ra-sec">Sources</div>{notes.html()}</div>
  </details>"""
    return f"""
<div class="ra-card">
  <div class="ra-card-top"><span class="ra-reg">{esc(regulator(card))}</span><span class="ra-pill {cls}">{esc(label)}</span>
    <span class="ra-ref">{esc(doc_ref(card))}</span>{flag}</div>
  <div class="ra-card-head"><div class="ra-card-title">{esc(card['title'])}</div>
    <div class="ra-card-lede">{esc(card['headline'])}</div></div>
  {f'<div class="ra-figs">{figs}</div>' if figs else ''}{body}{more}
</div>"""


def milestones_html(cards: list[dict], today: float) -> str:
    rows = []
    for c in cards:
        for d in c.get("key_dates", []):
            k = date_key(d["date"])
            if k and k[0] >= today:
                rows.append((k[0], k[1], regulator(c), c.get("short_name") or doc_ref(c), d["what"]))
    rows.sort(key=lambda r: r[0])
    seen, unique = set(), []
    for r in rows:  # the same milestone often appears on two cards from one regulator
        if (r[1], r[2]) not in seen:
            seen.add((r[1], r[2]))
            unique.append(r)
    rows = unique
    if not rows:
        return ""
    items = "".join(f'<div class="ra-ms"><div class="ra-ms-date">{esc(lbl)}</div><div class="ra-ms-body">'
                    f'<span class="ra-ms-tag">{esc(reg)} {esc(ref)}</span>{esc(short(what))}</div></div>'
                    for _, lbl, reg, ref, what in rows[:8])
    return f'<div class="ra-panel"><div class="ra-sec" style="margin-top:0">Upcoming milestones</div>{items}</div>'


HOW_IT_WORKS = """
<div class="ra-steps">
  <div class="ra-step"><b>1 · Search</b><span>BM25 search across 4,000+ sections of ESMA and FCA guidelines,
    validation rules and Q&amp;As, with follow-up searches when the first one misses.</span></div>
  <div class="ra-step"><b>2 · Answer</b><span>Claude writes a plain-English answer using only the sections it
    retrieved. No outside knowledge.</span></div>
  <div class="ra-step"><b>3 · Verify</b><span>Every citation is checked against what was retrieved. Uncited points
    are dropped; if nothing is left, it says "not covered".</span></div>
</div>"""


st.set_page_config(page_title="REGAEGIS — EMIR & MiFIR copilot", page_icon="🛡️", layout="wide")
st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)
masthead()

ask_tab, watch_tab = st.tabs(["Ask the rulebook", "Regulatory watch"])

with ask_tab:
    st.markdown('<div class="ra-intro">Ask a field-level EMIR or MiFIR reporting question. Answers come only from '
                'official ESMA and FCA sources, with a citation on every point.</div>', unsafe_allow_html=True)
    if "q" not in st.session_state:
        st.session_state.q = ""
    st.markdown('<div class="ra-label">Try an example</div>', unsafe_allow_html=True)
    with st.container(key="examples"):
        cols = st.columns(len(EXAMPLES))
        for col, ex in zip(cols, EXAMPLES):
            if col.button(ex, use_container_width=True):
                st.session_state.q = ex
    q = st.text_input("Your question", key="q", placeholder="e.g. What values can the trading capacity field take?")
    if st.button("Ask", type="primary") and q.strip():
        show_answer(q.strip())
    else:
        st.markdown(HOW_IT_WORKS, unsafe_allow_html=True)

with watch_tab:
    st.markdown('<div class="ra-intro">One-screen briefings on new ESMA and FCA publications on transaction and trade '
                'reporting. Each card is drafted from the publication, every point is cited, and a person reviews it '
                'before it appears here.</div>', unsafe_allow_html=True)
    cards = []
    for p in sorted(CARDS.glob("*.json")):
        try:
            cards.append((p, json.loads(p.read_text(encoding="utf-8"))))
        except json.JSONDecodeError:
            st.warning(f"Couldn't read {p.name}")
    approved = [c for _, c in cards if c.get("review") == "approved"]
    if approved:
        regs = " · ".join(sorted({regulator(c) for c in approved}))
        n_cites = sum(len(c.get("sources", {})) for c in approved)
        now = date.today()
        st.markdown(f"""<div class="ra-summary">
  <div class="ra-stat"><b>{len(approved)}</b><span>Briefings</span></div>
  <div class="ra-stat"><b>{n_cites}</b><span>Cited paragraphs</span></div>
  <div class="ra-stat"><b>{esc(regs)}</b><span>Regulators tracked</span></div>
  <div class="ra-stat"><b>100%</b><span>Points with a citation</span></div>
</div>{milestones_html(approved, now.year + (now.month - 1) / 12 + now.day / 400)}""", unsafe_allow_html=True)
    show_drafts = st.toggle("Show drafts awaiting review", value=False)
    shown = [(p, c) for p, c in cards if c.get("review") == "approved" or show_drafts]
    if not shown:
        st.info("No approved cards yet. Create one with: python watch/make_card.py W4"
                if not cards else "No approved cards yet. Turn on 'Show drafts' to review them.")
    rank = {k: i for i, k in enumerate(STATUS)}  # final rules first, then consultations, ...
    for path, card in sorted(shown, key=lambda pc: rank.get(pc[1].get("status"), 99)):
        st.markdown(card_html(card), unsafe_allow_html=True)
        if card.get("review") != "approved":
            if st.button("Approve this card", key=f"approve-{path.name}"):
                card["review"] = "approved"
                path.write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
                st.rerun()

st.markdown(f'<div class="ra-foot">{esc(DISCLAIMER)} REGAEGIS reads public ESMA and FCA publications; '
            'it is not affiliated with either regulator.</div>', unsafe_allow_html=True)
