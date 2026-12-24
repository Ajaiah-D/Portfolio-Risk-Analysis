import hashlib
import os
import sqlite3
import sys
import urllib.request

import numpy as np
import pandas as pd
import streamlit as st

sys.path.insert(0, ".")
from data import helpers
from metrics import core, history, optimize
from scripts.symbols import load_delisted, load_mutual_funds
from streamlit_app import allocation, charts, insights, interpret, style
from streamlit_app.interpret import metric_card_html, style_asset_table, corr_cell_css

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Portfolio Risk Analysis",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Bootstrap the price database on hosted deploys ───────────────────────────
# The DB is gitignored (too large for GitHub and growing daily), so a fresh Streamlit
# Cloud container starts with no database at all. If it's missing, pull the
# rolling seed backup that scripts/refresh_prices.py + GitHub Actions keeps
# updated daily (see .github/workflows/refresh_data.yml). No-op locally where
# the DB already exists.
DB_PATH = "data/portfolio_data.db"
DB_SEED_URL = (
    "https://github.com/Ajaiah-D/Portfolio-Risk-Analysis/"
    "releases/download/data-seed/portfolio_data.db"
)


def _ensure_database():
    if os.path.exists(DB_PATH) and os.path.getsize(DB_PATH) > 0:
        return
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with st.spinner("First-time setup: downloading price data (one time per session)…"):
        try:
            urllib.request.urlretrieve(DB_SEED_URL, DB_PATH)
        except Exception as e:
            st.error(f"Failed to download the price database: {e}")
            st.stop()


_ensure_database()

# Light/dark is Streamlit's native theme (.streamlit/config.toml); this only
# styles the app's own HTML cards.
style.inject_css()

# ── Cached data loaders ───────────────────────────────────────────────────────
@st.cache_data
def load_universe():
    """Load S&P 500 constituents + ETF list from DB, merged with GICS sectors."""
    conn = sqlite3.connect("data/portfolio_data.db")
    last_dates = pd.read_sql(
        "SELECT ticker, MAX(date) AS last_date FROM daily_prices GROUP BY ticker", conn
    ).set_index("ticker")["last_date"].to_dict()
    db_tickers = set(last_dates)
    meta = pd.read_sql("SELECT DISTINCT ticker, name FROM tickers_meta", conn)
    conn.close()
    meta_dict = dict(zip(meta["ticker"], meta["name"]))

    # Delisted tickers stay selectable so the label can say why they can't be
    # analysed; the portfolio check further down refuses to run with them.
    delisted = load_delisted()

    def _suffix(sym):
        return f"  (delisted, data ends {last_dates[sym]})" if sym in delisted else ""

    # S&P 500 with GICS sectors
    const = pd.read_csv("tickers/constituents.csv")[["Symbol", "Security", "GICS Sector"]]
    const = const[const["Symbol"].isin(db_tickers)].copy()
    const["label"] = (const["Symbol"] + "  —  " + const["Security"]
                      + const["Symbol"].map(_suffix))
    const = const.sort_values("Symbol").reset_index(drop=True)

    # ETFs and index mutual funds (in DB but not S&P 500). SPY is offered too:
    # it's always the benchmark, but users can also hold it as a position.
    # Mutual funds are labelled so they are not mistaken for ETFs.
    sp500_syms = set(const["Symbol"])
    mutual_funds = load_mutual_funds()
    etf_rows = []
    for sym in sorted(db_tickers - sp500_syms):
        name = meta_dict.get(sym, sym)
        label = (f"{sym}  —  {name}" if name and name != sym else sym)
        if sym in mutual_funds:
            label += "  (mutual fund)"
        etf_rows.append({"symbol": sym, "label": label + _suffix(sym),
                         "mutual_fund": sym in mutual_funds})
    etfs = pd.DataFrame(etf_rows)

    sectors = sorted(const["GICS Sector"].unique().tolist())
    return const, etfs, sectors


const_df, etfs_df, all_sectors = load_universe()

EQUAL_MODE = "Equal weight"
CUSTOM_MODE = "Custom amounts ($)"
_HORIZON_LABELS = {"1": "1Y", "3": "3Y", "5": "5Y", "10": "10Y"}
_HORIZON_NUMS = {v: k for k, v in _HORIZON_LABELS.items()}
_HORIZON_DISPLAY = {"1Y": "1 Year", "3Y": "3 Years", "5Y": "5 Years", "10Y": "10 Years"}


def extract_symbol(label):
    # Labels are "SYM  —  Name  (note)"; symbols never contain spaces.
    return label.split("  ")[0].strip()


# ── URL prefill (shareable portfolios) ────────────────────────────────────────
# ?t=AAPL,MSFT&h=5&r=5&a=1000,2000 (custom $) or &v=25000 (portfolio value)
_qp = st.query_params
if "t" in _qp and not st.session_state.get("qp_loaded"):
    st.session_state.qp_loaded = True
    _syms = [s.strip().upper() for s in _qp["t"].split(",") if s.strip()]
    _sp500 = set(const_df["Symbol"])
    _labels = const_df[const_df["Symbol"].isin(_syms)]["label"].tolist()
    if not etfs_df.empty:
        _etf_syms = [s for s in _syms if s not in _sp500]
        _labels += etfs_df[etfs_df["symbol"].isin(_etf_syms)]["label"].tolist()
    st.session_state["holdings_sel"] = _labels
    st.session_state["horizon"] = _HORIZON_LABELS.get(_qp.get("h", "5"), "5Y")
    try:
        _r = float(_qp.get("r", 5.0))
        st.session_state["rfr_pct"] = min(max(round(_r, 1), 0.0), 10.0)
    except ValueError:
        pass
    if "a" in _qp:
        _amts = _qp["a"].split(",")
        st.session_state["wmode"] = CUSTOM_MODE
        try:
            st.session_state["amounts"] = {
                s: float(a) for s, a in zip(_syms, _amts) if a
            }
        except ValueError:
            pass
    elif "v" in _qp:
        try:
            st.session_state["pv"] = int(float(_qp["v"]))
        except ValueError:
            pass
    st.session_state.analysis_run = True


# ── Example portfolio (onboarding) ────────────────────────────────────────────
def _load_example():
    ex_stocks = ["AAPL", "MSFT", "JNJ", "XOM", "PG"]
    _labels = const_df[const_df["Symbol"].isin(ex_stocks)]["label"].tolist()
    if not etfs_df.empty:
        _labels += etfs_df[etfs_df["symbol"].isin(["QQQ", "GLD"])]["label"].tolist()
    st.session_state["holdings_sel"] = _labels
    st.session_state["wmode"] = EQUAL_MODE
    st.session_state.analysis_run = True


def _reset_amounts():
    """Clear manual edits so custom amounts re-balance from scratch."""
    st.session_state["amt_locked"] = []
    st.session_state["amounts"] = {}
    st.session_state["amt_budget_prev"] = None
    st.session_state["amt_nonce"] = st.session_state.get("amt_nonce", 0) + 1


# ── Sidebar ───────────────────────────────────────────────────────────────────
# Session defaults set before widgets so preset values (URL prefill, example
# button) never conflict with widget default arguments.
st.session_state.setdefault("horizon", "5Y")
st.session_state.setdefault("wmode", EQUAL_MODE)
st.session_state.setdefault("rfr_pct", 5.0)

with st.sidebar:

    # ── Holdings — one search box for everything ──
    st.markdown('<span class="sb-label">Build Your Portfolio</span>', unsafe_allow_html=True)
    if selected_sectors := st.multiselect(
        "Filter by Sector",
        options=all_sectors,
        default=[],
        placeholder="Filter stocks by sector (optional)",
        label_visibility="collapsed",
    ):
        stock_pool = const_df[const_df["GICS Sector"].isin(selected_sectors)]
    else:
        stock_pool = const_df

    _options = stock_pool["label"].tolist()
    if not etfs_df.empty:
        _options += etfs_df["label"].tolist()
    # Selected labels stay visible even if a sector filter would hide them
    _options = sorted(set(_options) | set(st.session_state.get("holdings_sel", [])))

    selected_labels = st.multiselect(
        "Holdings",
        options=_options,
        placeholder="Search any stock, ETF or mutual fund…",
        max_selections=25,
        key="holdings_sel",
        label_visibility="collapsed",
    )
    _n_funds = int(etfs_df["mutual_fund"].sum()) if not etfs_df.empty else 0
    _fund_text = f", {len(etfs_df) - _n_funds} ETFs and {_n_funds} mutual funds" if _n_funds \
        else f" and {len(etfs_df)} ETFs"
    st.caption(
        f"Type a ticker or company name. One box covers all {len(const_df)} stocks"
        f"{_fund_text}. SPY is always the benchmark. Add it if you want to hold it too."
    )

    # Symbols the user actually picked (their holdings)
    user_picks = list(dict.fromkeys(extract_symbol(l) for l in selected_labels))[:29]

    st.markdown('<div class="sb-gap"></div>', unsafe_allow_html=True)

    # ── Weighting ──
    st.markdown('<span class="sb-label">Weighting</span>', unsafe_allow_html=True)
    weight_mode = st.segmented_control(
        "Weighting",
        [EQUAL_MODE, CUSTOM_MODE],
        key="wmode",
        label_visibility="collapsed",
    ) or EQUAL_MODE

    st.markdown('<span class="sb-label">Portfolio Value (Optional)</span>', unsafe_allow_html=True)
    portfolio_value = st.number_input(
        "Portfolio Value",
        min_value=0, max_value=100_000_000, value=0, step=1000,
        format="%d", key="pv", label_visibility="collapsed",
    )
    if weight_mode == CUSTOM_MODE:
        st.caption("Set a total and the amounts below balance to it automatically. Edit one holding and the rest adjust. Leave it at 0 to type any amounts.")
    else:
        st.caption("Enter your total investment to translate risk percentages into dollar amounts.")

    amounts = {}
    if weight_mode == CUSTOM_MODE and user_picks:
        _budget = float(portfolio_value or 0)
        _saved = {t: float(v) for t, v in st.session_state.get("amounts", {}).items()
                  if t in user_picks}
        _locked = [t for t in st.session_state.get("amt_locked", []) if t in user_picks]

        # Warning queued by the previous run (a rejected edit snapped back)
        _queued = st.session_state.pop("amt_warning", None)
        if _queued:
            st.warning(_queued, icon="⚠️")

        if _budget > 0:
            if sum(_saved.get(t, 0.0) for t in _locked) > _budget + 0.005:
                # Budget was lowered below what's already locked — start fresh
                _locked = []
                st.session_state["amt_locked"] = []
            if (st.session_state.get("amt_budget_prev") != _budget
                    or any(t not in _saved for t in user_picks)):
                _saved = allocation.spread(_budget, _locked, _saved, user_picks)
        else:
            for t in user_picks:
                _saved.setdefault(t, 1000.0)
        st.session_state["amt_budget_prev"] = _budget
        st.session_state["amounts"] = _saved

        _nonce = st.session_state.get("amt_nonce", 0)
        _rows = pd.DataFrame(
            {"Ticker": user_picks,
             "Amount ($)": [float(_saved[t]) for t in user_picks]}
        )
        _edited = st.data_editor(
            _rows,
            hide_index=True,
            disabled=["Ticker"],
            column_config={
                "Amount ($)": st.column_config.NumberColumn(
                    "Amount ($)", min_value=0.0, step=1.0, format="$%.2f"
                ),
            },
            key=f"amt_editor_{_nonce}_{int(_budget)}_{'_'.join(user_picks)}",
            width="stretch",
        )
        _entered = {
            str(r["Ticker"]): float(r["Amount ($)"] or 0.0)
            for _, r in _edited.iterrows()
        }
        _edits = {t: v for t, v in _entered.items()
                  if abs(v - _saved.get(t, 0.0)) > 0.005}

        if _edits and _budget > 0:
            _ok, _new_amounts, _new_locked, _over = allocation.apply_edit(
                _budget, _locked, _saved, user_picks, _edits
            )
            if _ok:
                st.session_state["amounts"] = _new_amounts
                st.session_state["amt_locked"] = _new_locked
            else:
                st.session_state["amt_warning"] = (
                    f"That change puts your allocations ${_over:,.2f} over the "
                    f"${_budget:,.0f} portfolio value. Reduce another holding first."
                )
            st.session_state["amt_nonce"] = _nonce + 1
            st.rerun()
        elif _edits:
            st.session_state["amounts"] = {**_saved, **_edits}

        amounts = {t: float(st.session_state["amounts"].get(t, 0.0)) for t in user_picks}
        _total = sum(amounts.values())
        if _budget > 0:
            _mismatch = allocation.total_mismatch(
                _budget, st.session_state.get("amt_locked", []), amounts, user_picks
            )
            if _mismatch:
                st.warning(
                    f"Every amount is set manually, so nothing is left to auto-balance. "
                    f"The total is ${_total:,.2f}, "
                    f"${abs(_mismatch):,.2f} {'over' if _mismatch > 0 else 'under'} your portfolio value.",
                    icon="⚠️",
                )
            else:
                st.caption(f"Total ${_total:,.2f} of ${_budget:,.0f}. Your edits are kept and the rest auto-balance.")
            st.button("Rebalance equally", on_click=_reset_amounts, width="stretch")
        else:
            st.caption(f"Total: ${_total:,.2f}. Metrics use these dollar weights.")
    elif weight_mode == CUSTOM_MODE:
        st.caption("Pick stocks or ETFs above to enter dollar amounts.")

    st.markdown('<div class="sb-gap"></div>', unsafe_allow_html=True)

    # ── Analysis settings ──
    st.markdown('<span class="sb-label">Time Horizon</span>', unsafe_allow_html=True)
    time_horizon = st.segmented_control(
        "Time Horizon",
        ["1Y", "3Y", "5Y", "10Y"],
        key="horizon",
        label_visibility="collapsed",
    ) or "5Y"

    st.markdown('<span class="sb-label">Risk-Free Rate</span>', unsafe_allow_html=True)
    rfr_pct = st.slider(
        "Risk-Free Rate",
        min_value=0.0, max_value=10.0,
        step=0.1, format="%.1f%%",
        key="rfr_pct",
        label_visibility="collapsed",
    )
    rfr = rfr_pct / 100
    st.caption(f"Currently {rfr_pct:.1f}%. This is the 'safe' return you could get from a T-bill. The metrics use it to check the extra risk is actually paying you.")

    st.markdown('<div class="sb-gap"></div>', unsafe_allow_html=True)
    run_btn = st.button("Run Analysis", width="stretch", type="primary")
    st.caption("After running, your setup is saved in the page URL. Copy it from the address bar to share or bookmark.")
    st.caption("Light or dark mode: open the ⋮ menu (top right) and pick Light, Dark, or System (matches your device).")

# ── Dates ─────────────────────────────────────────────────────────────────────
latest_date = helpers.latest_price_date()
start_date = history.fetch_start(latest_date, time_horizon).date()

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown(
    '<h1 class="hero-title">Portfolio <span>Risk</span> Analysis</h1>',
    unsafe_allow_html=True,
)
st.markdown(
    '<p class="hero-sub">Understand what your portfolio actually does: how much risk you\'re taking, '
    "where it comes from, and what the same holdings could look like with different weights. "
    "Every metric is explained in plain English, and the Glossary page has full definitions.</p>",
    unsafe_allow_html=True,
)

if run_btn:
    st.session_state.analysis_run = True

# ── Onboarding empty state ────────────────────────────────────────────────────
if not st.session_state.get("analysis_run", False):
    _steps = st.columns(3)
    _step_content = [
        ("1", "Pick your holdings",
         "Choose up to 25 stocks and ETFs in the sidebar. Search by ticker or company name. SPY is always included as the market benchmark."),
        ("2", "Set your amounts",
         "Use equal weighting to explore, or switch to Custom amounts and enter the dollars you actually hold in each position."),
        ("3", "Run the analysis",
         "Get risk metrics with plain-English interpretations, automatic insights, and suggested weightings from the same holdings."),
    ]
    for col, (num, title, desc) in zip(_steps, _step_content):
        with col:
            st.markdown(
                f'<div class="step-card"><div class="step-num">{num}</div>'
                f'<div class="step-title">{title}</div>'
                f'<div class="step-desc">{desc}</div></div>',
                unsafe_allow_html=True,
            )
    st.markdown("<br>", unsafe_allow_html=True)
    _c1, _c2 = st.columns([1, 2.2])
    with _c1:
        st.button("Try an example portfolio →", type="primary", on_click=_load_example,
                  width="stretch")
    with _c2:
        st.caption("Loads a 7-asset mix (tech, healthcare, energy, consumer staples, QQQ, gold) so you can explore every feature immediately.")
    st.stop()

# ── Parse selections ──────────────────────────────────────────────────────────
if not user_picks:
    st.warning("Select at least one stock or ETF from the sidebar before running analysis.", icon="⚠️")
    st.stop()

tickers_list = list(dict.fromkeys(["SPY"] + user_picks))[:30]

# ── Fetch + compute ───────────────────────────────────────────────────────────
with st.spinner("Fetching data and computing metrics…"):
    try:
        df = helpers.get_price_data(tickers_list, str(start_date), latest_date)
    except Exception as e:
        st.error(f"Failed to load price data: {e}")
        st.stop()

    actual  = df["ticker"].unique().tolist()
    missing = [t for t in tickers_list if t not in actual]
    held    = [t for t in user_picks if t in actual]

    if not held:
        st.error("None of the selected tickers have data for this period.")
        st.stop()

    # A ticker whose prices stop before the analysis period ends would be
    # forward-filled as a flat line, so refuse the portfolio and say why.
    ended = helpers.find_ended_tickers(df, held)
    if ended:
        _period_end = df["date"].max().date()
        _delisted = load_delisted()
        _lines = "\n".join(
            f"- **{t}** has no price data after **{d}**"
            + (" (delisted)." if t in _delisted else ".")
            for t, d in sorted(ended.items())
        )
        st.error(
            "**This portfolio can't be analysed as selected.**\n\n"
            f"{_lines}\n\n"
            f"The analysis period runs to {_period_end}. Past its last price, a holding "
            "would be treated as flat (0% every day), which would understate the "
            "portfolio's risk and distort every metric. Remove "
            f"{', '.join(sorted(ended))} from your holdings to continue.",
            icon="⚠️",
        )
        st.stop()

    # Exactly the period on the label, or less if a holding is newer than that.
    window = history.price_window(df, time_horizon)
    df = window.prices
    period_note = ""
    if window.limited_by:
        _why = "the stored price history begins" if "SPY" in window.limited_by \
            else f"prices for {', '.join(window.limited_by)} begin"
        period_note = (f"This covers {window.start:%b %d, %Y} to {window.end:%b %d, %Y}, less than "
                       f"the {_HORIZON_DISPLAY[time_horizon].lower()} selected, because {_why} then.")

    # ── Weights: the user's actual portfolio ──
    if weight_mode == CUSTOM_MODE and sum(amounts.get(t, 0) for t in held) > 0:
        _total = sum(amounts.get(t, 0.0) for t in held)
        weights_map = {t: amounts.get(t, 0.0) / _total for t in held}
        portfolio_value = int(round(_total))
        weighting_desc = "Custom ($ amounts)"
    else:
        weights_map = {t: 1.0 / len(held) for t in held}
        weighting_desc = f"Equal ({100 / len(held):.0f}% each)"
    full_weights = {**{t: 0.0 for t in actual}, **weights_map}

    asset_df = core.compute_asset_metrics(df, benchmark_ticker="SPY", risk_free_rate=rfr)
    port_dict, corr = core.compute_portfolio_metrics(
        df, full_weights, benchmark_ticker="SPY", risk_free_rate=rfr
    )
    div_score = core.diversification_score(corr, weights_map)

    returns_wide  = df.pivot(index="date", columns="ticker", values="close").ffill().pct_change(fill_method=None).dropna(how="all")
    port_r_series = core.portfolio_return_series(returns_wide, full_weights)
    bench_r       = returns_wide["SPY"]

    sector_map = df.drop_duplicates("ticker").set_index("ticker")["sector"].to_dict()

    # ── Optimizer + insights ──
    opt = None
    if len(held) >= 2:
        opt = optimize.optimize_portfolios(returns_wide[held], rfr=rfr)
    cur_stats = optimize.portfolio_stats(returns_wide[held], weights_map, rfr=rfr)

    insight_items = insights.generate_insights(
        corr=corr,
        weights_map=weights_map,
        sector_map=sector_map,
        returns_wide=returns_wide,
        port_r=port_r_series,
        bench_r=bench_r,
        port_metrics=port_dict,
        div_score=div_score,
        opt=opt,
    )

# ── Chart remount signature ──────────────────────────────────────────────────
# Plotly charts need a key (two identical charts would collide on auto-IDs),
# but a keyed chart can keep showing a stale figure when its data changes.
# Deriving the key from the inputs forces a clean remount on every change.
_data_sig = hashlib.md5(
    f"{time_horizon}|{rfr_pct}|{','.join(sorted(held))}|{portfolio_value}"
    f"|{weighting_desc}|{sorted(weights_map.items())}".encode()
).hexdigest()[:10]

# ── Persist setup in the URL (share / bookmark) ───────────────────────────────
_qp_out = {"t": ",".join(held), "h": _HORIZON_NUMS[time_horizon], "r": f"{rfr_pct:g}"}
if weight_mode == CUSTOM_MODE and amounts:
    _qp_out["a"] = ",".join(str(int(amounts.get(t, 0))) for t in held)
elif portfolio_value:
    _qp_out["v"] = str(int(portfolio_value))
try:
    st.query_params.from_dict(_qp_out)
except Exception:
    pass

if period_note:
    st.info(period_note)

# ── Info bar ──────────────────────────────────────────────────────────────────
chips = " ".join(
    f'<span class="chip {"chip-bench" if t == "SPY" and t not in held else ""}">{t}'
    + (f' {weights_map[t]*100:.0f}%' if t in held and len(held) > 1 else "")
    + "</span>"
    for t in actual
)
st.markdown(
    f'<div class="info-bar">'
    f"<b>Portfolio</b> &nbsp; {chips} <br>"
    f"<b>Period</b> &nbsp; {window.start.date()} → {window.end.date()} &nbsp;&nbsp;"
    f"<b>Horizon</b> &nbsp; {_HORIZON_DISPLAY[time_horizon]} &nbsp;&nbsp;"
    f"<b>Risk-free rate</b> &nbsp; {rfr * 100:.1f}% &nbsp;&nbsp;"
    f"<b>Weighting</b> &nbsp; {weighting_desc}"
    f"</div>",
    unsafe_allow_html=True,
)
if missing:
    st.warning(
        f"No data found for: **{', '.join(missing)}**. Only tickers with data are shown.",
        icon="⚠️",
    )

# ── Shared stats for scorecard ────────────────────────────────────────────────
_port_total = float((1 + port_r_series.dropna()).prod() - 1)
_spy_total  = float((1 + bench_r.dropna()).prod() - 1)
_port_vol   = float(port_r_series.std() * np.sqrt(252))
_spy_vol    = float(bench_r.std() * np.sqrt(252))
_max_dd     = port_dict.get("MaxDrawdown", np.nan)


def _scard(label, value, sub="", cls=""):
    return (
        f'<div class="scard"><div class="scard-label">{label}</div>'
        f'<div class="scard-val {cls}">{value}</div>'
        f'<div class="scard-sub">{sub}</div></div>'
    )


def _section(title, heading, desc):
    st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="section-heading">{heading}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="section-desc">{desc}</div>', unsafe_allow_html=True)


# ── Tabs ──────────────────────────────────────────────────────────────────────
tab_overview, tab_perf, tab_risk, tab_div, tab_whatif, tab_plan = st.tabs(
    ["Overview", "Performance", "Risk", "Diversification", "What-If & Optimize", "Planning"],
    key="main_tabs",  # style.py sizes these up via .st-key-main_tabs
)

# ═══ OVERVIEW ═════════════════════════════════════════════════════════════════
with tab_overview:
    # ── In brief: the headline numbers written out as sentences ──
    _gap = (_port_total - _spy_total) * 100
    _brief = [
        (f"{'▲' if _port_total >= 0 else '▼'} Returned <strong>{_port_total*100:+.1f}%</strong>, "
         f"<strong>{abs(_gap):.1f} points {'ahead of' if _gap >= 0 else 'behind'}</strong> "
         f"SPY ({_spy_total*100:+.1f}%).",
         "up" if _port_total >= 0 else "down"),
        (f"Swings were <strong>{'smaller' if _port_vol <= _spy_vol else 'larger'}</strong> than the "
         f"market's: {_port_vol*100:.1f}% a year against {_spy_vol*100:.1f}% for SPY.",
         "good" if _port_vol <= _spy_vol else "bad"),
    ]
    if not pd.isna(_max_dd):
        # &#36; is "$": a bare "$...$" pair would be read as LaTeX by st.markdown
        _dd_dollars = (f", or &#36;{abs(_max_dd) * portfolio_value:,.0f} on &#36;{portfolio_value:,.0f}"
                       if portfolio_value else "")
        _brief.append((f"Worst fall from a peak: <strong>{_max_dd*100:.1f}%</strong>{_dd_dollars}.",
                       "neutral"))
    _watch = [i["tag"].lower() for i in insight_items if i["level"] in ("warn", "risk")]
    if _watch:
        _n = len(_watch)
        _brief.append((f"<strong>{_n} {'thing' if _n == 1 else 'things'} to watch</strong> in the "
                       f"insights below: {', '.join(_watch)}.", "warn"))
    else:
        _brief.append(("No warnings in the insights below.", "good"))
    st.markdown(
        style.brief_html(
            "In brief",
            # Show the real date range: history starts in January 2020, so a 10-year
            # horizon currently covers less than 10 years and should say so.
            f"{_HORIZON_DISPLAY[time_horizon]} · prices {df['date'].min().date()} to {df['date'].max().date()} · "
            "compared with SPY · written automatically from your selection",
            _brief,
        ),
        unsafe_allow_html=True,
    )

    _section("At a Glance", "Portfolio vs. Market",
             "How your portfolio performed against simply holding SPY over the same period.")

    _sc = st.columns(4)
    _ret_cls = "pos" if _port_total >= _spy_total else "neg"
    _vol_cls = "pos" if _port_vol <= _spy_vol else "neg"
    _sharpe_v = port_dict.get("Sharpe", np.nan)
    _, _sharpe_word, _ = interpret.interpret_sharpe(_sharpe_v)
    _dd_sub = (f"−${abs(_max_dd) * portfolio_value:,.0f} on ${portfolio_value:,.0f}"
               if portfolio_value else "worst peak-to-trough drop")
    _cards = [
        ("Total Return", f"{_port_total*100:+.1f}%", f"SPY: {_spy_total*100:+.1f}%", _ret_cls),
        ("Volatility (Ann.)", f"{_port_vol*100:.1f}%", f"SPY: {_spy_vol*100:.1f}%", _vol_cls),
        ("Sharpe Ratio", f"{_sharpe_v:.2f}" if not pd.isna(_sharpe_v) else "—", _sharpe_word, ""),
        ("Max Drawdown", f"{_max_dd*100:.1f}%" if not pd.isna(_max_dd) else "—", _dd_sub, ""),
    ]
    for col, (lbl, val, sub, cls) in zip(_sc, _cards):
        with col:
            st.markdown(_scard(lbl, val, sub, cls), unsafe_allow_html=True)

    if insight_items:
        _section("Insights", "What Stands Out",
                 "Automatic findings from your portfolio's data: concentration, correlation, history, and things worth improving.")
        for item in insight_items:
            st.markdown(insights.insight_html(item), unsafe_allow_html=True)

    _section("Combined View", "Portfolio Metrics",
             "Your holdings treated as a single weighted position. These figures describe how the portfolio behaves as a whole.")
    _metric_keys = ["Sharpe", "Sortino", "Beta", "MaxDrawdown", "VaR", "CVaR", "DivScore"]
    _metric_vals = {**port_dict, "DivScore": div_score}
    cols = st.columns(3)
    for i, key in enumerate(_metric_keys):
        with cols[i % 3]:
            st.markdown(metric_card_html(key, _metric_vals.get(key, np.nan)), unsafe_allow_html=True)

    # Dollar drawdown translation
    if portfolio_value and portfolio_value > 0 and not pd.isna(_max_dd):
        _ann_ret = float(port_r_series.mean() * 252)
        _dollar_loss = abs(_max_dd * portfolio_value)
        if _ann_ret > 0 and _max_dd < 0:
            _recovery_needed = 1 / (1 + _max_dd) - 1
            _recovery_months = (np.log(1 + _recovery_needed) / np.log(1 + _ann_ret)) * 12
            _recovery_txt = f"At the portfolio's historical average annual return of <b>{_ann_ret*100:.1f}%</b>, estimated recovery is <b>~{_recovery_months:.0f} months</b>."
        else:
            _recovery_txt = "Recovery time cannot be estimated because the portfolio's historical average annual return is negative or zero."
        st.markdown(
            f'<div class="info-bar">'
            f"<b>Dollar Context</b> &nbsp; Based on a <b>${portfolio_value:,.0f}</b> portfolio: "
            f"the max drawdown of <b>{_max_dd*100:.1f}%</b> represents a peak loss of <b>${_dollar_loss:,.0f}</b>. &nbsp;"
            f"{_recovery_txt}"
            f"</div>",
            unsafe_allow_html=True,
        )

# ═══ PERFORMANCE ══════════════════════════════════════════════════════════════
with tab_perf:
    _section("Performance", "Cumulative Returns",
             "Growth of the period. The bold line is your weighted portfolio, the dotted line is SPY. Hover to compare values.")
    st.plotly_chart(charts.build_cumulative_chart(df, weights_map), width="stretch", key=f"ch_cum_{_data_sig}")

    _section("Breakdown", "Asset Metrics",
             "Per-holding risk and return over the selected period. SPY is the benchmark, so Beta, Sharpe, and Sortino are measured against it. "
             "Green = favorable &nbsp;·&nbsp; Amber = neutral &nbsp;·&nbsp; Rose = elevated risk.")
    st.dataframe(style_asset_table(asset_df), width="stretch")

    _section("Composition", "Sector Exposure",
             "Where your money sits across GICS sectors, using your current weights. ETFs and funds without a sector are grouped as Other / ETF.")
    st.plotly_chart(charts.build_sector_chart(df, weights_map), width="stretch", key=f"ch_sector_perf_{_data_sig}")

# ═══ RISK ═════════════════════════════════════════════════════════════════════
with tab_risk:
    _section("Drawdowns", "Underwater Chart",
             "How far below its previous peak the portfolio was at every point in time. "
             "Depth shows how bad losses got; width shows how long recovery took.")
    st.plotly_chart(charts.build_underwater_chart(port_r_series), width="stretch", key=f"ch_underwater_{_data_sig}")

    _rc1, _rc2 = st.columns(2)
    with _rc1:
        _section("Volatility Over Time", "Rolling Volatility",
                 "Risk isn't constant. This shows when your portfolio was calm and when it was rough, next to SPY.")
        st.plotly_chart(charts.build_rolling_vol_chart(port_r_series, bench_r), width="stretch", key=f"ch_rvol_{_data_sig}")
    with _rc2:
        _section("Market Sensitivity", "Rolling Beta",
                 "How strongly your portfolio tracked the market over time. Above 1 = amplifies market moves; below 1 = defensive.")
        st.plotly_chart(charts.build_rolling_beta_chart(port_r_series, bench_r), width="stretch", key=f"ch_rbeta_{_data_sig}")

# ═══ DIVERSIFICATION ══════════════════════════════════════════════════════════
with tab_div:
    _section("Diversification", "How Independent Are Your Holdings?",
             "Diversification only works when holdings don't all move together. "
             "The score combines average correlation between your holdings with how evenly your money is spread.")
    _dc1, _dc2 = st.columns([1, 2])
    with _dc1:
        st.markdown(metric_card_html("DivScore", div_score), unsafe_allow_html=True)
        _n_eff = core.effective_holdings(list(weights_map.values()))
        st.markdown(
            f'<div class="info-bar"><b>Effective positions</b> &nbsp; Your {len(held)} holdings '
            f"behave like <b>~{_n_eff:.1f}</b> independent positions once weights are accounted for.</div>",
            unsafe_allow_html=True,
        )
    with _dc2:
        st.plotly_chart(charts.build_sector_chart(df, weights_map), width="stretch", key=f"ch_sector_div_{_data_sig}")

    _section("Correlations", "Correlation Matrix",
             "How closely each holding moves with the others. "
             "<b style='color:#10b981'>Near 0 or negative</b> = independent or inverse moves (good diversification). "
             "<b style='color:#f43f5e'>Near 1.0</b> = move together (lower diversification).")
    st.dataframe(
        corr.style.map(corr_cell_css).format("{:.2f}"),
        width="stretch",
    )

# ═══ WHAT-IF & OPTIMIZE ═══════════════════════════════════════════════════════
with tab_whatif:
    if opt is not None:
        _section("Optimizer", "What the Same Holdings Could Do",
                 "Two reference allocations found from your holdings' history: the mix that maximised risk-adjusted return (Max Sharpe), "
                 "and the mix that minimised volatility (Min Volatility). "
                 "<b>These describe the past, not the future.</b> Treat them as a study aid, not advice.")

        _oc = st.columns(3)
        _opt_rows = [
            ("Your Portfolio", cur_stats, ""),
            ("Max Sharpe", opt["max_sharpe"], "bg"),
            ("Min Volatility", opt["min_vol"], "by"),   # matches the amber frontier marker
        ]
        for col, (lbl, s, cls) in zip(_oc, _opt_rows):
            with col:
                st.markdown(
                    _scard(lbl,
                           f"Sharpe {s['sharpe']:.2f}" if not pd.isna(s["sharpe"]) else "—",
                           f"Return {s['ret']*100:.1f}% · Vol {s['vol']*100:.1f}%",
                           cls),
                    unsafe_allow_html=True,
                )

        _reb = pd.DataFrame({
            "Current": {t: weights_map.get(t, 0.0) for t in held},
            "Max Sharpe": opt["max_sharpe"]["weights"],
            "Min Volatility": opt["min_vol"]["weights"],
        }).loc[held]
        _reb["Shift to Max Sharpe"] = _reb["Max Sharpe"] - _reb["Current"]
        st.dataframe(
            _reb.style.format("{:+.1%}", subset=["Shift to Max Sharpe"])
                .format("{:.1%}", subset=["Current", "Max Sharpe", "Min Volatility"])
                .map(lambda v: "color: #16a34a" if v > 0.005 else ("color: #dc2626" if v < -0.005 else "color: #888888"),
                     subset=["Shift to Max Sharpe"]),
            width="stretch",
        )

    _section("Risk vs. Return", "Efficient Frontier",
             "Each dot is one of 2,500 randomly weighted combinations of your holdings, coloured by Sharpe ratio (darker blue = higher). "
             "The star is your portfolio; the green and amber markers are the optimizer's reference mixes. "
             "Portfolios toward the <b>upper-left</b> are best: higher return for less risk.")
    _opt_points = None
    if opt is not None:
        _opt_points = {
            "Max Sharpe": (opt["max_sharpe"]["vol"] * 100, opt["max_sharpe"]["ret"] * 100),
            "Min Volatility": (opt["min_vol"]["vol"] * 100, opt["min_vol"]["ret"] * 100),
        }
    frontier_fig = charts.build_frontier_chart(df, weights_map, rfr=rfr, opt_points=_opt_points)
    if frontier_fig:
        st.plotly_chart(frontier_fig, width="stretch", key=f"ch_frontier_{_data_sig}")
    else:
        st.info("Select at least 2 holdings to see the efficient frontier.", icon="ℹ️")

    # ── What-if sliders ──
    _section("What-If", "Adjust Portfolio Weights",
             "Drag the sliders to try different allocations. Metrics and sector breakdown update instantly. "
             "Weights are normalised automatically, so the total always equals 100%.")

    def _apply_slider_weights(wmap):
        for t in held:
            st.session_state[f"cw_{t}"] = round(float(wmap.get(t, 0.0)) * 100, 1)

    _bc1, _bc2, _bc3, _ = st.columns([1, 1, 1, 1.4])
    _bc1.button("Reset to current", on_click=_apply_slider_weights, args=(weights_map,),
                width="stretch")
    if opt is not None:
        _bc2.button("Apply Max Sharpe", on_click=_apply_slider_weights,
                    args=(opt["max_sharpe"]["weights"],), width="stretch")
        _bc3.button("Apply Min Volatility", on_click=_apply_slider_weights,
                    args=(opt["min_vol"]["weights"],), width="stretch")

    _w_cols = st.columns(min(len(held), 4))
    _raw_w = {}
    for i, ticker in enumerate(sorted(held)):
        _default = round(float(weights_map.get(ticker, 0.0)) * 100, 1)
        _raw_w[ticker] = _w_cols[i % len(_w_cols)].slider(
            ticker, 0.0, 100.0, _default, 1.0, key=f"cw_{ticker}"
        )

    _total_w = sum(_raw_w.values())
    if _total_w > 0:
        _slider_weights = {t: _raw_w.get(t, 0.0) / _total_w for t in held}
        _whatif_sig = hashlib.md5(str(sorted(_slider_weights.items())).encode()).hexdigest()[:8]
        _slider_full = {**{t: 0.0 for t in actual}, **_slider_weights}
        _custom_port_dict, _ = core.compute_portfolio_metrics(
            df, _slider_full, benchmark_ticker="SPY", risk_free_rate=rfr
        )
        _custom_vals = {**_custom_port_dict,
                        "DivScore": core.diversification_score(corr, _slider_weights)}

        eff_chips = " ".join(
            f'<span class="chip">{t} {v*100:.1f}%</span>'
            for t, v in sorted(_slider_weights.items(), key=lambda x: -x[1])
        )
        st.markdown(
            f'<div class="info-bar"><b>Effective weights</b> &nbsp; {eff_chips}</div>',
            unsafe_allow_html=True,
        )

        _adj_cols = st.columns(3)
        for i, key in enumerate(_metric_keys):
            with _adj_cols[i % 3]:
                st.markdown(
                    metric_card_html(key, _custom_vals.get(key, np.nan)),
                    unsafe_allow_html=True,
                )

        st.plotly_chart(
            charts.build_sector_chart(df, _slider_weights),
            width="stretch", key=f"ch_sector_whatif_{_data_sig}_{_whatif_sig}",
        )

# ═══ PLANNING ═════════════════════════════════════════════════════════════════
with tab_plan:
    _section("Planning", "Monte Carlo Simulation",
             "Simulates 1,000 possible futures for your portfolio based on its historical daily return and volatility. "
             "It shows a range of outcomes, not a prediction. "
             "<b>Assumes normally distributed returns</b> based on past data, which underestimates extreme events.")

    if not (portfolio_value and portfolio_value > 0):
        st.info(
            "Enter your portfolio value in the sidebar (or switch to Custom amounts) to enable the Monte Carlo simulation.",
            icon="ℹ️",
        )
    else:
        _mc_col1, _mc_col2 = st.columns(2)
        with _mc_col1:
            _target_value = st.number_input(
                "Target portfolio value ($)",
                min_value=int(portfolio_value),
                max_value=100_000_000,
                value=int(portfolio_value * 2),
                step=1000,
                format="%d",
            )
        with _mc_col2:
            _mc_years = st.slider("Time horizon (years)", 1, 30, 10)

        _mc_fig, _prob, _med, _p10, _p90 = charts.build_monte_carlo(
            port_r_series, portfolio_value, _target_value, _mc_years
        )
        st.plotly_chart(_mc_fig, width="stretch", key=f"ch_mc_{_data_sig}_{_mc_years}_{int(_target_value)}")

        _prob_cls = "bg" if _prob >= 0.6 else ("by" if _prob >= 0.35 else "br")
        _prob_badge = f"<span class='mcard-badge {_prob_cls}'>{_prob*100:.0f}% probability</span>"
        st.markdown(
            f'<div class="info-bar">'
            f"{_prob_badge} &nbsp; of reaching <b>${_target_value:,.0f}</b> within <b>{_mc_years} years</b>. &nbsp; "
            f"Median outcome: <b>${_med:,.0f}</b> &nbsp;·&nbsp; "
            f"10th %ile: <b>${_p10:,.0f}</b> &nbsp;·&nbsp; "
            f"90th %ile: <b>${_p90:,.0f}</b>"
            f"</div>",
            unsafe_allow_html=True,
        )
