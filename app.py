"""
app.py — the web page.

Run it:   streamlit run app.py
Then open the link it prints (usually http://localhost:8501).
"""

import importlib
import itertools
import os
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

import sec_data as sd

# Streamlit reloads app.py when it changes, but not always the files it imports.
# So reload sec_data whenever its file has changed since it was last loaded,
# and edits to it show up without restarting.
_changed = os.path.getmtime(sd.__file__)
if getattr(sd, "_loaded_at", None) != _changed:
    sd = importlib.reload(sd)
    sd._loaded_at = _changed

st.set_page_config(page_title="Earnings Explainer", page_icon="📊", layout="wide")

# Two chart colors, checked for colour-blind readability
BLUE, ORANGE = "#257de0", "#f47230"
BLUE_LIGHT = "#b9d4f3"
INK, MUTED, GRID = "#1d2129", "#6b7280", "#ebebe8"

# Which way is "better" for a line. Used to colour the changes green or red.
# Anything not listed (costs, assets, debt...) is shown in grey: going up or
# down isn't good or bad by itself, and a beginner shouldn't be told it is.
UP_IS_GOOD = {
    "Revenue", "Gross profit", "Operating income", "Net income", "Earnings per share",
    "Cash and cash equivalents", "Shareholders' equity", "Operating cash flow",
    "Gross margin", "Operating margin", "Net margin", "EBITDA", "Free cash flow",
    "Current ratio", "Interest coverage", "Return on equity (annualized)", "Cash runway (quarters)",
}
DOWN_IS_GOOD = {"Share count", "Debt to equity"}

# Real quarters that show off different situations
EXAMPLES = {
    "Apple": ("AAPL", 2025, 4),
    "Nvidia": ("NVDA", 2027, 2),
    "Rivian": ("RIVN", 2026, 3),
    "McDonald's": ("MCD", 2025, 3),
    "Bloom Energy": ("BE", 2026, 3),
}

# ---------------------------------------------------------
# Styling on top of the theme in .streamlit/config.toml
# ---------------------------------------------------------
st.markdown("""
<style>
/* Start below Streamlit's top bar (60px). It turns solid when the sidebar is closed,
   and would otherwise cut off the top of the banner. */
.block-container { padding-top: 4.5rem; padding-bottom: 4rem; max-width: 1180px; }
[data-testid="stSidebar"] .block-container { padding-top: 1.5rem; }

/* Sidebar brand */
.brand { font-size: 1.25rem; font-weight: 700; letter-spacing: -0.01em; }
.brand-sub { color: #6b7280; font-size: 0.85rem; line-height: 1.4; margin: 0.2rem 0 0.4rem; }
.side-label { font-size: 0.75rem; font-weight: 700; text-transform: uppercase;
              letter-spacing: 0.08em; color: #6b7280; margin: 0.6rem 0 0.2rem; }

/* Hero */
.hero { background: linear-gradient(130deg, #0e2440 0%, #17406f 55%, #2266b8 100%);
        color: #fff; border-radius: 20px; padding: 1.8rem 2rem 1.6rem;
        box-shadow: 0 10px 30px -12px rgba(14,36,64,0.45); margin-bottom: 0.8rem; }
.hero-kicker { text-transform: uppercase; letter-spacing: 0.12em; font-size: 0.72rem;
               font-weight: 600; opacity: 0.7; }
.hero-title { font-size: 2.4rem; font-weight: 750; line-height: 1.1; margin: 0.35rem 0 0.4rem;
              letter-spacing: -0.02em; }
.hero-ticker { font-size: 0.95rem; font-weight: 650; vertical-align: middle; margin-left: 0.5rem;
               padding: 0.2rem 0.7rem; border-radius: 999px; background: rgba(255,255,255,0.16); }
.hero-sub { opacity: 0.78; font-size: 0.95rem; }
.chips { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 1.1rem; }
.chip { font-size: 0.8rem; font-weight: 600; padding: 0.3rem 0.8rem; border-radius: 999px;
        background: rgba(255,255,255,0.13); }
.chip-ok { background: rgba(74,222,128,0.22); }
.chip-bad { background: rgba(251,191,36,0.3); }

/* Section headings */
.sec { margin: 2.6rem 0 1rem; }
.sec-kicker { color: #257de0; font-weight: 700; font-size: 0.72rem; text-transform: uppercase;
              letter-spacing: 0.12em; }
.sec-title { font-size: 1.55rem; font-weight: 720; letter-spacing: -0.015em; margin: 0.15rem 0 0.2rem; }
.sec-note { color: #6b7280; font-size: 0.95rem; }

/* Headline numbers: five cards across, two per row on phones */
.kpis { display: grid; grid-template-columns: repeat(5, 1fr); gap: 0.75rem; align-items: start; }
.kpi { background: #fff; border: 1px solid #e3e4e1; border-radius: 12px; padding: 0.85rem 0.95rem 0.7rem; }
.kpi-label { font-size: 0.8rem; font-weight: 600; color: #6b7280; }
.kpi-value { font-size: 1.65rem; font-weight: 700; letter-spacing: -0.01em; color: #1d2129;
             margin: 0.15rem 0 0.35rem; line-height: 1.15; }
.kpi-value.small { font-size: 1.15rem; color: #9ca3af; padding: 0.25rem 0; }
.kpi-delta { display: inline-block; font-size: 0.8rem; font-weight: 600; border-radius: 999px;
             padding: 0.1rem 0.5rem; }
.kpi-delta.good { color: #17803f; background: rgba(31,157,85,0.1); }
.kpi-delta.bad { color: #c0392b; background: rgba(192,57,43,0.09); }
.kpi-delta.flat { color: #6b7280; background: #f1f1ef; }
.kpi-help { margin-top: 0.55rem; }
.kpi-help summary { cursor: pointer; color: #257de0; font-size: 0.78rem; font-weight: 600;
                    list-style: none; }
.kpi-help summary::-webkit-details-marker { display: none; }
.kpi-help summary::before { content: "ⓘ "; }
.kpi-help p { color: #4b5563; font-size: 0.8rem; line-height: 1.45; margin: 0.4rem 0 0; }
@media (max-width: 900px) { .kpis { grid-template-columns: repeat(3, 1fr); } }

/* Signal cards */
.signals { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.8rem; }
@media (max-width: 760px) { .signals { grid-template-columns: 1fr; } }
.signal { background: #fff; border: 1px solid #e3e4e1; border-left-width: 4px;
          border-radius: 12px; padding: 0.9rem 1rem 0.8rem; }
.signal.warning { border-left-color: #e8a400; }
.signal.good { border-left-color: #1f9d55; }
.signal.info { border-left-color: #257de0; }
.signal-tag { font-size: 0.68rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.1em; }
.warning .signal-tag { color: #a36b00; }
.good .signal-tag { color: #17803f; }
.info .signal-tag { color: #1d64b4; }
.signal-head { font-weight: 620; line-height: 1.4; margin: 0.25rem 0 0.4rem; color: #1d2129; }
.signal details summary { cursor: pointer; color: #257de0; font-size: 0.84rem; font-weight: 600; }
.signal details p { color: #4b5563; font-size: 0.88rem; line-height: 1.55; margin: 0.45rem 0 0; }

/* "Show more" for signal cards and report tables. A hidden checkbox does the
   toggling, so the button can sit *below* the extra content (no JavaScript). */
.more-toggle { display: none; }
.more-content { display: none; }
.more-toggle:checked ~ .more-content { display: block; }
.more-btn { cursor: pointer; display: inline-block; user-select: none;
            color: #257de0; font-weight: 600; font-size: 0.88rem;
            padding: 0.4rem 0.9rem; border: 1px solid #cfe0f5; border-radius: 999px;
            background: #fff; margin-top: 0.8rem; }
.more-btn:hover { background: #f2f7fd; }
.more-toggle:checked ~ .more-btn .when-closed,
.more-toggle:not(:checked) ~ .more-btn .when-open { display: none; }
.more-content > .signals { margin-top: 0.8rem; }
.tbl-wrap .more-content { border-top: 1px solid #f0f0ee; }
.tbl-wrap .more-btn { margin: 0.6rem 0.9rem; position: sticky; left: 0.9rem; }

/* Report tables. Too wide for the screen? The box scrolls sideways. */
.tbl-wrap { background: #fff; border: 1px solid #e3e4e1; border-radius: 14px;
            overflow-x: auto; -webkit-overflow-scrolling: touch;
            --line: 270px; --num: 112px; }           /* column widths */
table.report { border-collapse: separate; border-spacing: 0; font-size: 0.9rem; table-layout: fixed;
               width: max(100%, calc(var(--line) + var(--n, 5) * var(--num))); }
table.report col.c-line { width: var(--line); }
table.report col.c-num { width: var(--num); }
/* Line names stay put while the numbers scroll underneath */
table.report td.line, table.report th:first-child {
  position: sticky; left: 0; z-index: 1; background: #fff; box-shadow: 1px 0 0 #e9e9e6; }
table.report th:first-child { background: #f6f6f4; z-index: 2; }
/* The picked quarter stays pinned too, right after the line names */
table.report td.now, table.report th.now-h {
  position: sticky; left: var(--line); z-index: 1; box-shadow: 1px 0 0 #dfe7f3; }
table.report td.now { background: #f6f9fe; }
table.report th.now-h { color: #1d2129; background: #eef3fb; z-index: 2; }
table.report .grp { border-left: 1px solid #f0f0ee; }  /* start of each compared quarter */
.th-sub { font-size: 0.62rem; font-weight: 500; text-transform: none; letter-spacing: 0;
          color: #9ca3af; margin-top: 0.1rem; }
table.report th { text-align: right; font-size: 0.72rem; font-weight: 700; text-transform: uppercase;
                  letter-spacing: 0.06em; color: #6b7280; background: #f6f6f4;
                  padding: 0.65rem 0.9rem; border-bottom: 1px solid #e3e4e1; white-space: nowrap; }
table.report th:first-child { text-align: left; }
table.report td { padding: 0.6rem 0.9rem; border-bottom: 1px solid #f0f0ee; vertical-align: top; }
table.report tr:last-child td { border-bottom: none; }
table.report tr:hover td { background: #fafaf8; }
td.line .name { font-weight: 600; color: #1d2129; }
td.line .def { color: #6b7280; font-size: 0.8rem; line-height: 1.35; margin-top: 0.1rem; max-width: 30rem; }
td.num { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; color: #4b5563; }
td.num.now { font-weight: 700; color: #1d2129; }
.chg { font-weight: 600; font-size: 0.85rem; }
.chg.good { color: #17803f; }
.chg.bad { color: #c0392b; }
.chg.flat { color: #6b7280; }
.calc { color: #b26a00; font-weight: 700; }
.missing { color: #9ca3af; font-weight: 400; cursor: pointer;
           border-bottom: 1px dotted #c3c6cc; }
/* Tapping a blank opens its reason in a panel at the bottom of the screen */
.why-toggle, .why-sheet { display: none; }
.why-toggle:checked + .missing { color: #257de0; border-bottom-color: #257de0; }
.why-toggle:checked + .missing + .why-sheet {
  display: block; position: fixed; left: 50%; bottom: 1.2rem; transform: translateX(-50%);
  width: min(26rem, calc(100vw - 2rem)); z-index: 1000; background: #1d2129; color: #f3f4f6;
  border-radius: 12px; padding: 0.9rem 1rem 0.8rem; box-shadow: 0 14px 34px rgba(0,0,0,0.28);
  white-space: normal; text-align: left; font-size: 0.86rem; font-weight: 400; line-height: 1.5; }
.why-sheet b { display: block; color: #fff; margin-bottom: 0.25rem; }
.why-close { display: block; width: fit-content; margin-top: 0.55rem; color: #8ec1ff;
             font-weight: 600; cursor: pointer; }
/* A blank in a pinned column: lift its cell so the panel isn't drawn under other pinned cells */
table.report td:has(.why-toggle:checked) { z-index: 1001; }
.tbl-note { color: #6b7280; font-size: 0.82rem; margin-top: 0.6rem; line-height: 1.5; }

/* Data checks */
.checks { display: grid; gap: 0.5rem; }
.check { display: flex; gap: 0.7rem; align-items: flex-start; background: #fff;
         border: 1px solid #e3e4e1; border-radius: 10px; padding: 0.65rem 0.9rem; font-size: 0.92rem; }
.check-icon { flex: none; width: 1.4rem; height: 1.4rem; border-radius: 999px; display: grid;
              place-items: center; font-size: 0.8rem; font-weight: 700; }
.check.ok .check-icon { background: rgba(31,157,85,0.14); color: #17803f; }
.check.bad .check-icon { background: rgba(232,164,0,0.2); color: #a36b00; }

.footer { color: #9ca3af; font-size: 0.8rem; text-align: center; margin-top: 3rem; }

.phone-only { display: none; }

/* ---------- Phones ---------- */
@media (max-width: 640px) {
  /* Start below Streamlit's top bar (60px, solid on phones), so it doesn't cover the banner */
  .block-container { padding-left: 1rem; padding-right: 1rem; padding-top: 4.25rem; }
  .hero { padding: 1.2rem 1.1rem; border-radius: 16px; }
  .hero-title { font-size: 1.75rem; }
  .hero-ticker { font-size: 0.8rem; }
  .hero-sub { font-size: 0.88rem; }
  .chip { font-size: 0.74rem; padding: 0.25rem 0.65rem; }
  .sec { margin: 2rem 0 0.8rem; }
  .sec-title { font-size: 1.3rem; }

  /* Headline cards two per row, so all five fit on about one screen */
  .kpis { grid-template-columns: repeat(2, 1fr); gap: 0.6rem; }
  .kpi:last-child:nth-child(odd) { grid-column: span 2; }   /* lone last card: full width */
  .kpi { padding: 0.75rem 0.8rem 0.65rem; }
  .kpi-value { font-size: 1.35rem; }

  /* Tables: narrower columns; swipe sideways for the rest */
  .tbl-wrap { --line: 140px; --num: 88px; }
  table.report { font-size: 0.8rem; }
  table.report th, table.report td { padding: 0.55rem 0.45rem; }
  table.report th { font-size: 0.64rem; letter-spacing: 0.03em; white-space: normal; }
  td.num .chg { white-space: normal; }       /* "Turned positive" may wrap */
  td.line .def { font-size: 0.72rem; }
  .tbl-wrap .more-btn { margin: 0.6rem 0.45rem; left: 0.45rem; }
  .phone-only { display: block; }
}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------
# Number formatting
# ---------------------------------------------------------
def fmt(value, unit):
    if value is None:
        return "—"
    sign = "-" if value < 0 else ""
    v = abs(value)
    if unit == "USD":
        return f"{sign}${v / 1e9:,.2f}B" if v >= 1e9 else f"{sign}${v / 1e6:,.1f}M"
    if unit == "pct":
        return f"{value:.1%}"
    if unit == "x":
        return f"{value:.2f}×"
    if unit == "q":
        return f"{value:.1f} quarters"
    if unit == "shares":
        return f"{value / 1e9:,.2f}B" if v >= 1e9 else f"{value / 1e6:,.1f}M"
    return f"{sign}${v:,.2f}"          # per-share figures


def change(new, old, unit):
    """Change vs an earlier quarter, in words a beginner can read."""
    if new is None or old is None:
        return "—"
    if unit == "pct":
        pts = (new - old) * 100
        return "0.0 pts" if abs(pts) < 0.05 else f"{pts:+.1f} pts"
    if old < 0 <= new:
        return "Turned positive"
    if new < 0 <= old:
        return "Turned negative"
    g = sd.growth(new, old)
    return "—" if g is None else f"{g:+.0%}"


def tone(name, new, old):
    """'good', 'bad' or 'flat': is this move good news for this line?"""
    if new is None or old is None or new == old:
        return "flat"
    up = new > old
    if name in UP_IS_GOOD:
        return "good" if up else "bad"
    if name in DOWN_IS_GOOD:
        return "bad" if up else "good"
    return "flat"


def short(label):
    """'Q3 2025' -> 'Q3 ’25' so eight quarters fit under a chart."""
    q, y = label.split()
    return f"{q} ’{y[2:]}"


# ---------------------------------------------------------
# Loading data (cached for a day, so we don't hit the SEC every click)
# ---------------------------------------------------------
# max_entries caps memory: only the most recently used companies are kept
@st.cache_data(ttl=24 * 3600, max_entries=200, show_spinner="Downloading filings from the SEC…")
def load_company(ticker, email):
    return sd.load_company(ticker, email)


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def load_company_list(email):
    return sd.company_list(email)


@st.cache_data(ttl=24 * 3600, max_entries=500, show_spinner="Working out the numbers…")
def load_history(ticker, email, year, quarter, version):
    # `version` is sec_data.VERSION: the cache can't see changes to sec_data.py,
    # so bumping the version there makes it recalculate.
    name, facts = load_company(ticker, email)
    return name, sd.history(facts, year, quarter, n=8)


# ---------------------------------------------------------
# Sidebar
# ---------------------------------------------------------
for key, default in (("ticker", "BE"), ("year", 2026), ("quarter", 3)):
    st.session_state.setdefault(key, default)

# Your email, sent to the SEC with each request (see sd.contact_email). Visitors never see it.
# Online, Streamlit Community Cloud hands secrets to the app only through st.secrets,
# so read it from there first and pass it on to sec_data.
try:
    _secret = str(st.secrets.get("SEC_CONTACT_EMAIL", "")).strip()
except Exception:            # no secrets set up at all
    _secret = ""
if "@" in _secret and _secret != sd.PLACEHOLDER_EMAIL:
    os.environ["SEC_CONTACT_EMAIL"] = _secret
email = sd.contact_email()
ONLINE = sd.SECRETS_FILE.as_posix().startswith("/mount/src/")   # running on Streamlit Community Cloud


def use_example():
    pick = st.session_state.get("example")
    if pick:
        st.session_state.ticker, st.session_state.year, st.session_state.quarter = EXAMPLES[pick]
    st.session_state.example = None


with st.sidebar:
    st.markdown('<div class="brand">📊 Earnings Explainer</div>'
                '<div class="brand-sub">Learn to read a company\'s quarterly report, '
                'using its real numbers from the SEC.</div>', unsafe_allow_html=True)
    st.markdown('<div class="side-label">Try an example</div>', unsafe_allow_html=True)
    st.pills("Try an example", list(EXAMPLES), key="example", on_change=use_example,
             label_visibility="collapsed")
    st.markdown('<div class="side-label">Or pick any company</div>', unsafe_allow_html=True)
    try:
        names = dict(load_company_list(email)) if email else None
    except Exception:
        names = None          # SEC list unavailable: fall back to typing a ticker
    if names:
        if st.session_state.ticker not in names:
            st.session_state.ticker = None
        st.selectbox("Company", list(names), key="ticker",
                     format_func=lambda t: f"{names[t]} ({t})",
                     placeholder="Type a company name or ticker",
                     help="Start typing part of the name, like 'coca' or 'nvidia', "
                          "or the ticker, like 'KO'.")
    else:
        st.text_input("Ticker", key="ticker", placeholder="e.g. MSFT")
    c1, c2 = st.columns([3, 2])
    c1.number_input("Fiscal year", min_value=2010, max_value=2030, step=1, key="year")
    c2.selectbox("Quarter", [1, 2, 3, 4], key="quarter", format_func=lambda q: f"Q{q}")
    st.caption("Quarters follow the company's own fiscal year, which isn't always "
               "the calendar year.")
    st.divider()
    st.caption("For learning only — not investment advice.")

if email is None:
    # Only the person running the site sees this, before it's set up
    st.warning("**One-time setup: add your contact email for the SEC.**")
    why = """
The SEC asks every tool that downloads its data to say who runs it, with an email
address in each request. That's your email, as the person running this site.
Your visitors never see it and are never asked for it.
"""
    if ONLINE:
        steps = """
1. Click **Manage app** (bottom right), then **⋮ → Settings → Secrets**.
2. Paste this line, with your own email:
   ```toml
   SEC_CONTACT_EMAIL = "you@yourmail.com"
   ```
3. Click **Save**. The app restarts by itself in about a minute.
"""
    else:
        steps = f"""
1. Open `{sd.SECRETS_FILE}`
2. Change the line to your own email:
   ```toml
   SEC_CONTACT_EMAIL = "you@yourmail.com"
   ```
3. Save the file, then refresh this page.

When you put the site online, add the same line in the hosting service's **Secrets**
settings instead. Don't upload `secrets.toml` itself.
"""
    st.markdown(why + steps)
    st.stop()

ticker = (st.session_state.ticker or "").strip().upper()
year, quarter = int(st.session_state.year), int(st.session_state.quarter)
if not ticker:
    st.info("Pick a company in the sidebar (type part of its name), or try an example.")
    st.stop()

try:
    company, hist = load_history(ticker, email, year, quarter, sd.VERSION)
except Exception as e:
    st.error(f"Couldn't load {ticker}: {e}")
    st.stop()
# The same readable name as in the company picker ("McDonald's", not "MCDONALDS CORP")
company = sd.FRIENDLY_NAMES.get(ticker) or sd.clean_name(company)

by_label = {h["label"]: h for h in hist}
now = by_label.get(f"Q{quarter} {year}")
if now is None:
    st.warning(f"No report found for {company}, fiscal {year} Q{quarter}. "
               "It may not be filed yet. Try an earlier quarter.")
    st.stop()
prev_year, prev_quarter = sd.previous_quarter(year, quarter)
last_q = by_label.get(f"Q{prev_quarter} {prev_year}", {})
year_ago = by_label.get(f"Q{quarter} {year - 1}", {})
year_ago_label = f"Q{quarter} {year - 1}"

checks = sd.quality_checks(now)
failed = [m for ok, m in checks if not ok]
found = sd.signals(now, year_ago, last_q)


def show_more(content, closed_label, open_label, uid):
    """Extra content that opens with a button underneath it."""
    return (f'<input type="checkbox" class="more-toggle" id="more-{uid}">'
            f'<div class="more-content">{content}</div>'
            f'<label class="more-btn" for="more-{uid}"><span class="when-closed">{closed_label}</span>'
            f'<span class="when-open">{open_label}</span></label>')


def section(kicker, title, note=""):
    st.markdown(f'<div class="sec"><div class="sec-kicker">{kicker}</div>'
                f'<div class="sec-title">{title}</div>'
                + (f'<div class="sec-note">{note}</div>' if note else "") + "</div>",
                unsafe_allow_html=True)


# ---------------------------------------------------------
# Header
# ---------------------------------------------------------
n_warn = sum(k == "warning" for k, _, _ in found)
n_good = sum(k == "good" for k, _, _ in found)
check_chip = (f'<span class="chip chip-ok">✓ All {len(checks)} data checks passed</span>'
              if checks and not failed else
              f'<span class="chip chip-bad">⚠ {len(failed)} of {len(checks)} data checks failed</span>'
              if failed else '<span class="chip">Not enough data to run checks</span>')
st.html(f"""
<div class="hero">
  <div class="hero-kicker">Fiscal {year} · Q{quarter} earnings</div>
  <div class="hero-title">{escape(company)}<span class="hero-ticker">{escape(ticker)}</span></div>
  <div class="hero-sub">Quarter ended {now['end'].strftime('%B')} {now['end'].day}, {now['end'].year}.
  Changes compare with {year_ago_label}, the same quarter a year earlier.</div>
  <div class="chips">
    {check_chip}
    <span class="chip">⚠ {n_warn} warning sign{'s' if n_warn != 1 else ''}</span>
    <span class="chip">✓ {n_good} good sign{'s' if n_good != 1 else ''}</span>
  </div>
</div>
""")

with st.expander("New here? How to read this page"):
    st.markdown("""
Work down the page. Each section answers one question.

1. **The headline:** is the company selling more, keeping more of each sale, and turning
   profit into actual cash?
2. **What stands out:** patterns worth a closer look. Open *Why this matters* on any of them.
3. **Trends:** one quarter can mislead; eight quarters show the direction.
4. **The reports:** every line, with a plain-English explanation.
5. **Check the numbers:** whether the figures add up the way a real report must.

The three reports answer different questions: the **income statement** asks *did we make
money?*, the **balance sheet** asks *what do we own and owe?*, and the **cash flow
statement** asks *where did the actual cash go?*
""")

# ---------------------------------------------------------
# 1. Headline numbers
# ---------------------------------------------------------
section("1 · The headline", "Five numbers that tell most of the story",
        f"Arrows compare with {year_ago_label}. Tap “What is this?” on any card to learn "
        "what the number means.")
headline = ["Revenue", "Gross margin", "Net income", "Operating cash flow", "Free cash flow"]


def headline_card(name):
    """
    One headline number as a card. The explanation opens inside the card when
    "What is this?" is tapped, which works on phones (a hover tooltip doesn't).
    """
    unit = sd.UNITS[name]
    new, old = now.get(name), year_ago.get(name)
    d = change(new, old, unit)
    if d in ("Turned positive", "Turned negative"):
        # % change is meaningless across zero, so show the dollar move instead
        move = new - old
        d = ("+" if move >= 0 else "") + fmt(move, unit)
    label = {"Operating cash flow": "Operating cash"}.get(name, name)
    if new is None:
        value = "Not reported" if name in now.get("_not_reported", ()) else "—"
        explain = (f'<p>{escape(sd.DEFINITIONS.get(name, ""))}</p>'
                   f'<p><b>Why there\'s no number:</b> {escape(sd.why_missing(name, now))}</p>')
        link = "Why no number?"
    else:
        value = fmt(new, unit)
        explain = f'<p>{escape(sd.DEFINITIONS.get(name, ""))}</p>'
        link = "What is this?"
    if d in ("—", "0.0 pts"):
        delta = '<div class="kpi-delta flat">No change</div>' if d == "0.0 pts" else ""
    else:
        arrow = "↑" if new > old else "↓"
        delta = f'<div class="kpi-delta {tone(name, new, old)}">{arrow} {escape(d)}</div>'
    return (f'<div class="kpi"><div class="kpi-label">{escape(label)}</div>'
            f'<div class="kpi-value{" small" if new is None else ""}">{value}</div>{delta}'
            f'<details class="kpi-help"><summary>{link}</summary>{explain}</details></div>')


st.html(f'<div class="kpis">{"".join(headline_card(n) for n in headline)}</div>')

# ---------------------------------------------------------
# 2. What stands out
# ---------------------------------------------------------
section("2 · What stands out", "Patterns worth a closer look",
        "Signals to learn from, not advice. Warnings come first.")
if not found:
    st.info("Not enough data to flag anything for this quarter.")
else:
    tags = {"warning": "Warning sign", "good": "Good sign", "info": "Worth knowing"}

    def cards(items):
        return "".join(
            f'<div class="signal {kind}"><div class="signal-tag">{tags[kind]}</div>'
            f'<div class="signal-head">{escape(head)}</div>'
            f'<details><summary>Why this matters</summary><p>{escape(why)}</p></details></div>'
            for kind, head, why in items)

    # Show four first: up to three warnings, then the rest by priority, so a
    # company with lots of problems still shows at least one good sign.
    warnings = [s for s in found if s[0] == "warning"]
    first = (warnings[:3] + [s for s in found if s not in warnings[:3]])[:4]
    rest = [s for s in found if s not in first]
    more = show_more(f'<div class="signals">{cards(rest)}</div>',
                     f"Show {len(rest)} more", "Show fewer", "signals") if rest else ""
    st.html(f'<div class="signals">{cards(first)}</div>{more}')


# ---------------------------------------------------------
# 3. Trends
# ---------------------------------------------------------
def chart(series, unit, kind="line"):
    """series: {legend name: variable name}. Draws the last 8 quarters."""
    biggest = max((abs(h[v]) for h in hist for v in series.values() if h.get(v) is not None),
                  default=0)
    scale, y_title = (1e9, "$ billions") if biggest >= 1e10 else (1e6, "$ millions")
    if unit == "pct":
        scale, y_title = 0.01, "%"
    order = [short(h["label"]) for h in hist]
    rows = [{"Quarter": short(h["label"]), "Series": legend, "Value": h[var] / scale,
             "Label": fmt(h[var], unit),                      # "$1.24B", "33.8%": as on the page
             "Right half": order.index(short(h["label"])) >= len(order) / 2}
            for h in hist for legend, var in series.items() if h.get(var) is not None]
    if not rows:
        st.caption("Not enough data for this chart.")
        return
    df = pd.DataFrame(rows)
    current = short(f"Q{quarter} {year}")
    names = [n for n in series if n in set(df["Series"])]   # no legend entry for an empty line
    # Quarter names on two lines ("Q3" over "'25"), so all eight fit side by side.
    # On a very narrow screen, labelOverlap skips some instead of letting them overlap.
    x = alt.X("Quarter:N", sort=order, title=None,
              axis=alt.Axis(labelExpr="split(datum.label, ' ')", labelLineHeight=13,
                            labelOverlap="greedy", labelSeparation=3))
    # Leave empty space above the highest point, so the numbers written at the top
    # of the chart don't sit on the lines
    low, high = min(0, df["Value"].min()), max(0, df["Value"].max())
    room = (high - low) * 0.5
    y = alt.Y("Value:Q", title=y_title, axis=alt.Axis(format=",.0f", tickCount=5),
              scale=alt.Scale(domain=[low, high + room], nice=False))
    base = alt.Chart(df)

    # Tap (or hover) anywhere on the chart: the nearest quarter is picked, and its
    # numbers are written on the chart. It starts on the quarter picked in the sidebar.
    pick = alt.selection_point(fields=["Quarter"], nearest=True, on="pointerover",
                               clear=False, value=[{"Quarter": current}])
    catcher = (base.mark_point(size=600, opacity=0)
               .encode(x=x, y=y, tooltip=alt.value(None)).add_params(pick))
    guide = base.mark_rule(color="#9ca3af", strokeDash=[3, 3]).encode(x=x).transform_filter(pick)

    def labels(y_pos=y, ink=INK, data=base, field="Label", weight=700, **where):
        """Each picked value as text, with a white outline so it reads over lines."""
        text = alt.Text(f"{field}:N")
        return [data.mark_text(fontSize=12, fontWeight=weight, stroke="white", strokeWidth=4,
                               strokeJoin="round", **where).encode(x=x, y=y_pos, text=text),
                data.mark_text(fontSize=12, fontWeight=weight, **where).encode(
                    x=x, y=y_pos, text=text, color=alt.value(ink))]

    def beside_guide(y_pos, ink, data, **style):
        """Text next to the dashed line: right of it on the left half, left of it on the right half."""
        out = []
        for right_half, align, dx in ((False, "left", 6), (True, "right", -6)):
            test = "datum['Right half']" if right_half else "!datum['Right half']"
            out += [l.transform_filter(pick).transform_filter(test)
                    for l in labels(y_pos, ink, data, align=align, dx=dx, baseline="top", **style)]
        return out

    # The picked quarter's name at the top, since phones skip some names on the axis
    quarter_name = beside_guide(alt.value(8), MUTED,
                                base.transform_filter(alt.datum.Series == names[0]),
                                field="Quarter", weight=500)

    if kind == "bar":
        # The picked quarter in full colour, the others lighter
        # Each bar takes 65% of its quarter's slot, so bars never overlap on narrow screens
        marks = [base.mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5,
                               width=alt.RelativeBandSize(0.65)).encode(
            x=x, y=y, tooltip=alt.value(None),
            color=alt.condition(pick, alt.value(BLUE), alt.value(BLUE_LIGHT)))]
        shown = quarter_name + [layer.transform_filter(pick)
                                for layer in labels(dy=-10, baseline="bottom")]
    else:
        color = alt.Color("Series:N", scale=alt.Scale(domain=names, range=[BLUE, ORANGE][:len(names)]),
                          legend=alt.Legend(orient="top", title=None, symbolType="circle")
                          if len(names) > 1 else None)
        marks = [base.mark_line(strokeWidth=2.5).encode(x=x, y=y, color=color, tooltip=alt.value(None)),
                 base.mark_point(size=50, filled=True, opacity=1).encode(
                     x=x, y=y, color=color, tooltip=alt.value(None))]
        big_dot = base.mark_point(size=120, filled=True, opacity=1, stroke="white",
                                  strokeWidth=2).encode(x=x, y=y, color=color).transform_filter(pick)
        # The values sit in rows at the top of the chart, under the quarter's name, one
        # row per line in that line's colour, so lines close together can't make
        # their labels overlap.
        shown = [big_dot] + quarter_name
        for i, name in enumerate(names):
            shown += beside_guide(alt.value(8 + 17 * (i + 1)), [BLUE, ORANGE][i],
                                  base.transform_filter(alt.datum.Series == name))
    zero = alt.Chart(pd.DataFrame({"z": [0]})).mark_rule(color="#c9cac6").encode(y="z:Q")
    styled = (alt.layer(*marks, zero, guide, catcher, *shown)
              .properties(height=230, background="transparent")
              .configure_view(stroke=None)
              .configure_axis(labelFont="Inter", titleFont="Inter", labelColor=MUTED,
                              titleColor=MUTED, labelFontSize=11, titleFontSize=11,
                              titleFontWeight=500, domain=False, ticks=False)
              .configure_axisX(grid=False, labelAngle=0, labelPadding=6)
              .configure_axisY(gridColor=GRID, labelPadding=6)
              .configure_legend(labelFont="Inter", labelColor=INK, labelFontSize=12))
    st.altair_chart(styled, width="stretch", theme=None)


section("3 · Trends", f"The last {len(hist)} quarters",
        "One quarter can mislead. The direction over two years tells you more. "
        "Tap or hover on a chart to see the numbers for any quarter.")
c1, c2 = st.columns(2)
with c1.container(border=True):
    st.markdown("**Revenue**")
    chart({"Revenue": "Revenue"}, "USD", kind="bar")
    st.caption("Look for: steady growth. A single jump can be a one-off big order.")
with c2.container(border=True):
    st.markdown("**Margins**")
    chart({"Gross margin": "Gross margin", "Operating margin": "Operating margin"}, "pct")
    st.caption("Look for: both lines rising as revenue grows. That means the business gets "
               "more efficient as it scales.")
c3, c4 = st.columns(2)
with c3.container(border=True):
    st.markdown("**Profit vs cash**")
    chart({"Net income": "Net income", "Operating cash flow": "Operating cash flow"}, "USD")
    st.caption("Look for: the two lines moving together. If profit keeps rising while cash "
               "doesn't, find out where the cash is going.")
with c4.container(border=True):
    st.markdown("**Cash vs debt**")
    chart({"Cash": "Cash and cash equivalents", "Long-term debt": "Long-term debt"}, "USD")
    st.caption("Look for: how big the cash pile is next to the debt, and whether cash is "
               "shrinking quarter after quarter.")


# ---------------------------------------------------------
# 4. The three reports + ratios
# ---------------------------------------------------------
_blank_ids = itertools.count()


def blank(label, reason, group):
    """
    A blank in a table that explains itself. Hover shows the reason (computers);
    tapping or clicking opens a panel at the bottom of the screen with the reason
    and a Close button (phones can't hover). `group` is one per table: opening one
    reason closes any other in the same table.
    """
    i = next(_blank_ids)
    return (f'<input type="radio" class="why-toggle" name="{group}" id="why-{i}">'
            f'<label class="missing" for="why-{i}" title="{escape(reason, quote=True)}">{label}</label>'
            f'<span class="why-sheet"><b>Why there\'s no number</b>{escape(reason)}'
            f'<label class="why-close" for="{group}-none">Close</label></span>')


def cell(quarter_values, name, group):
    """A table value, marked * if the app calculated it, n/m if it would mean nothing."""
    if not quarter_values:                       # that whole quarter isn't available
        return blank("—", "This quarter isn't in the company's filings.", group)
    if quarter_values.get(name) is None:
        if name in quarter_values.get("_not_meaningful", ()):
            label = "n/m"
        elif name in quarter_values.get("_not_reported", ()):
            label = "not reported"
        else:
            label = "—"
        return blank(label, sd.why_missing(name, quarter_values), group)
    text = fmt(quarter_values.get(name), sd.UNITS[name])
    if name in quarter_values.get("_calculated", ()):
        text += '<span class="calc"> *</span>'
    return text


def change_cell(name, base):
    new, old = now.get(name), base.get(name)
    text = change(new, old, sd.UNITS[name])
    if text == "—":
        return '<span class="chg flat">—</span>'
    arrow = "" if text.startswith("Turned") else ("▲&nbsp;" if new > old else "▼&nbsp;" if new < old else "")
    return f'<span class="chg {tone(name, new, old)}">{arrow}{text.lstrip("+-")}</span>'


# The lines a beginner should read first in each report. The rest sit behind "Show all".
KEY_LINES = {
    "Income statement": ["Revenue", "Gross profit", "Operating income", "Net income",
                         "Earnings per share"],
    "Balance sheet": ["Cash and cash equivalents", "Total assets", "Total liabilities",
                      "Long-term debt", "Shareholders' equity"],
    "Cash flow statement": ["Operating cash flow", "Capital expenditures",
                            "Investing cash flow", "Financing cash flow"],
    "Ratios": ["Gross margin", "Operating margin", "Net margin", "Free cash flow",
               "Current ratio", "Debt to equity"],
}


def quarters_back(label):
    """How many quarters before the picked one: 'Q2 2026' -> 1 when Q3 2026 is picked."""
    q, y = label.split()
    return (year * 4 + quarter) - (int(y) * 4 + int(q[1]))


def how_long_ago(label):
    n = quarters_back(label)
    return {1: "last quarter", 4: "a year ago", 8: "two years ago"}.get(n, f"{n} quarters ago")


def report_table(report, names, compare):
    """
    One report as a table: the line, the picked quarter, then for each quarter in
    `compare` (newest first) two columns: its value, and the change from it.
    Wider than the screen? It scrolls sideways, with the line names pinned on the left.
    """
    shown = [n for n in names
             if any(h.get(n) is not None or n in h.get("_not_meaningful", ())
                    or n in h.get("_not_reported", ())
                    for h in [now] + [by_label[c] for c in compare])]
    key = [n for n in shown if n in KEY_LINES[report]]
    extra = [n for n in shown if n not in key]
    group = "why-" + report.replace(" ", "-").lower()     # one open reason per table at a time

    def rows(lines):
        return "".join(
            f'<tr><td class="line"><div class="name">{escape(n)}</div>'
            f'<div class="def">{escape(sd.DEFINITIONS.get(n, ""))}</div></td>'
            f'<td class="num now">{cell(now, n, group)}</td>'
            + "".join(f'<td class="num grp">{cell(by_label[c], n, group)}</td>'
                      f'<td class="num">{change_cell(n, by_label[c])}</td>' for c in compare)
            + "</tr>"
            for n in lines)

    # The same column widths for both halves of the table, so they line up
    cols = ('<colgroup><col class="c-line"><col class="c-num">'
            + '<col class="c-num"><col class="c-num">' * len(compare) + '</colgroup>')
    width = f'style="--n: {1 + 2 * len(compare)}"'          # number of number columns
    head = (f'<tr><th>Line</th><th class="now-h">{short(f"Q{quarter} {year}")}'
            f'<div class="th-sub">picked</div></th>'
            + "".join(f'<th class="grp">{short(c)}<div class="th-sub">{how_long_ago(c)}</div></th>'
                      f'<th>vs {short(c)}<div class="th-sub">change</div></th>' for c in compare)
            + "</tr>")
    more = show_more(f'<table class="report" {width}>{cols}<tbody>{rows(extra)}</tbody></table>',
                     f"Show all {len(shown)} lines", "Show key lines only",
                     report.replace(" ", "-").lower()) if extra else ""
    hidden = len(names) - len(shown)
    # The "nothing open" choice that every Close button selects
    closed = f'<input type="radio" class="why-toggle" name="{group}" id="{group}-none" checked>'
    st.html(closed + f'<div class="tbl-wrap"><table class="report" {width}>{cols}<thead>{head}</thead>'
            f'<tbody>{rows(key or shown)}</tbody></table>{more if key else ""}</div>'
            + (f'<div class="tbl-note">{hidden} line{"s" if hidden != 1 else ""} this company '
               f'doesn\'t report {"are" if hidden != 1 else "is"} hidden.</div>' if hidden else ""))


section("4 · The reports", "Line by line",
        "Green and red show whether a change is good or bad news for that line. "
        "Grey means it depends: higher costs can be fine if sales grew more.")

# Which earlier quarters to compare with. Each one adds two columns.
earlier = sorted((h["label"] for h in hist if h["label"] != now["label"]), key=quarters_back)
compare = st.multiselect(
    "Compare with", earlier,
    default=[c for c in earlier if quarters_back(c) in (1, 4)],     # last quarter and a year ago
    format_func=lambda c: f"{c} ({how_long_ago(c)})",
    key=f"compare-{ticker}-{year}-{quarter}",       # fresh choice for each company and quarter
    placeholder="Pick earlier quarters to compare with",
    help="Each quarter you add puts two columns in the tables: its value, and the change "
         "from it. If the table gets wider than the screen, scroll it sideways.")
compare = sorted(compare, key=quarters_back)        # newest first, whatever order they were picked
st.markdown('<div class="phone-only tbl-note">Swipe a table sideways to see more columns.</div>',
            unsafe_allow_html=True)
tabs = st.tabs(["Income statement", "Balance sheet", "Cash flow statement", "Ratios"])
for tab, report in zip(tabs[:3], ["Income statement", "Balance sheet", "Cash flow statement"]):
    with tab:
        report_table(report, [n for n, r in sd.REPORT_OF.items() if r == report], compare)
with tabs[3]:
    report_table("Ratios", list(sd.RATIO_UNITS), compare)
    st.caption("P/E, market cap and price-to-sales need the live share price, "
               "so they're not here yet.")
st.markdown('<div class="tbl-note">Tap or hover over a blank (<span class="missing">—</span>) to see '
            'why there\'s no number. <span class="calc">*</span> The company didn\'t file this '
            'line, so the app calculated it from other lines. <b>n/m</b> = not meaningful '
            '(for example, dividing by negative equity). <b>Not reported</b> = the company '
            'doesn\'t report this, and it can\'t be worked out reliably. Numbers are as the company first '
            'reported them; later restatements aren\'t shown.</div>', unsafe_allow_html=True)

# ---------------------------------------------------------
# 5. Data checks
# ---------------------------------------------------------
section("5 · Check the numbers", "Does everything add up?",
        "Financial reports have built-in rules, so the app tests its own numbers against them. "
        "A failed check means a number may be missing or wrong: compare it with the "
        "company's own report.")
if checks:
    rows = "".join(
        f'<div class="check {"ok" if ok else "bad"}"><div class="check-icon">{"✓" if ok else "!"}</div>'
        f'<div>{escape(msg)}</div></div>' for ok, msg in checks)
    st.html(f'<div class="checks">{rows}</div>')
else:
    st.caption("Not enough data to run the checks for this quarter.")
calculated = sorted(now.get("_calculated", ()))
if calculated:
    st.caption("Calculated by the app, not filed by the company: " + ", ".join(calculated)
               + ". A check is skipped when it would only compare one of these with the "
                 "numbers it was calculated from.")

st.markdown('<div class="footer">Data: SEC EDGAR filings · For learning only, not investment '
            'advice · Always check numbers against the company\'s own report.</div>',
            unsafe_allow_html=True)
