"""Home: value, what changed, what stands out, and the holdings themselves."""
import html

import pandas as pd
import streamlit as st

from metrics import history
from streamlit_app import links, market, mix, overview, storage, ui
from streamlit_app import portfolio as pf
from streamlit_app.views import editor, restore, welcome

EDIT = "edit"
RANGES = ["1M", "3M", "6M", "1Y"]


def _day(d):
    return f"{pd.Timestamp(d):%b} {pd.Timestamp(d).day}, {pd.Timestamp(d).year}"


# ── Once per visit ───────────────────────────────────────────────────────────
def _check_visit(p):
    """Note when the visitor was last here, look for splits since, then record
    today. A suspected split waits for an answer before today is recorded."""
    ss = st.session_state
    if ss.get("visit_checked") or storage.is_demo():
        return
    ss["visit_checked"] = True
    latest = market.latest_date()
    if p.last_visit and p.last_visit < latest:
        ss["since"] = p.last_visit
    then = market.prices_on(tuple(sorted(p.last_prices)), p.last_visit) if p.last_visit else {}
    ss["suspects"] = {t: r for t, r in pf.split_suspects(p.last_prices, then).items() if t in p.shares}
    if not ss["suspects"]:
        stamped = pf.stamp(p, latest, market.prices_now(p.shares))
        if stamped != p:
            storage.put(stamped)
            st.rerun()


def _answer_split(ticker, multiplier):
    p, suspects = storage.get(), st.session_state["suspects"]
    suspects.pop(ticker)
    p = pf.with_shares(p, {**p.shares, ticker: p.shares[ticker] * multiplier})
    if suspects:        # keep the old prices for the ones still to answer
        p = pf.Portfolio(p.shares, p.cost, p.risk_free, p.last_visit,
                         {t: x for t, x in p.last_prices.items() if t in suspects})
    else:
        p = pf.stamp(p, market.latest_date(), market.prices_now(p.shares))
    storage.put(p)


def _split_prompts(p):
    for t, ratio in st.session_state.get("suspects", {}).items():
        if t not in p.shares:
            continue
        multiplier, label = pf.likely_split(ratio)
        with st.container(border=True):
            ui.show(f"<b>Did {t} split?</b> Its past prices changed in a way that looks like a {label} split. "
                    f"You have {ui.count(p.shares[t])} shares saved.")
            with st.container(horizontal=True):
                st.button(f"Change to {ui.count(p.shares[t] * multiplier)} shares", key=f"split_y_{t}",
                          type="primary", on_click=_answer_split, args=(t, multiplier))
                st.button(f"Keep {ui.count(p.shares[t])}", key=f"split_n_{t}",
                          on_click=_answer_split, args=(t, 1.0))


# ── Changing the portfolio ───────────────────────────────────────────────────
def commit(p, shares):
    """Save new share counts. While a possible split is unanswered, the prices
    from the last visit are kept so the question isn't lost."""
    storage.put(pf.with_shares(p, shares) if st.session_state.get("suspects")
                else editor.finished(shares, base=p))


def _save_edit():
    shares = dict(st.session_state[EDIT])
    editor.clear(EDIT)
    commit(storage.get(), shares)


@st.dialog("Edit holdings", width="large")
def _edit_dialog():
    draft = editor.holdings(EDIT)
    if not draft:
        st.caption("Add at least one holding, or delete the portfolio from Home instead.")
    if st.button("Save changes", type="primary", disabled=not draft):
        _save_edit()
        st.rerun()


@st.dialog("Delete this portfolio?")
def _delete_dialog():
    st.write("This removes it from this browser. It can't be undone unless you have a backup file.")
    if st.button("Delete portfolio", type="primary"):
        storage.delete()
        st.rerun()


def _actions(p):
    with st.container(horizontal=True):
        if st.button("Edit holdings"):
            editor.clear(EDIT)
            st.session_state[EDIT] = dict(p.shares)
            _edit_dialog()
        if storage.is_demo():
            return
        with st.popover("Backup"):
            st.download_button("Download a backup", pf.dumps(p), mime="application/json",
                               file_name=f"holdings-backup-{market.latest_date()}.json")
            restore.uploader(replacing=len(p.shares))
        if st.button("Delete"):
            _delete_dialog()


# ── The page ─────────────────────────────────────────────────────────────────
def left_out(p, prices):
    """Say which holdings have no current prices, and offer to remove them."""
    missing = pf.not_covered(p.shares, prices)
    if not missing:
        return
    known = market.listings()
    why = [f"{t} (prices stopped {_day(known[t].last_date)})" if t in known else f"{t} (not in the price data)"
           for t in missing]
    with st.container(border=True, horizontal=True, vertical_alignment="center"):
        ui.show(f"<b>Left out of every number here:</b> {html.escape(', '.join(why))}.")
        if len(missing) < len(p.shares):
            st.button(f"Remove {', '.join(missing)}", on_click=commit,
                      args=(p, {t: n for t, n in p.shares.items() if t not in missing}))


def _notices(p, prices):
    if storage.is_demo():
        with st.container(border=True, horizontal=True, vertical_alignment="center"):
            ui.show("<b>Sample portfolio.</b> Try anything. Nothing here is saved.")
            st.button("Build my own", type="primary", on_click=storage.close_demo)
    elif not storage.can_save():
        st.warning("This browser isn't saving your portfolio. Download a backup before you close the page.")
    left_out(p, prices)


def page():
    p = storage.get()
    if p is None:
        welcome.page()
        return
    _check_visit(p)
    prices = market.prices_now(p.shares)
    _notices(p, prices)
    _split_prompts(p)
    shares = {t: n for t, n in p.shares.items() if t in prices}
    if not shares:
        ui.heading("None of these holdings have current prices.")
        _actions(p)
        return

    latest = market.latest_date()
    closes, limited_by = market.window(tuple(sorted(shares)), "1Y", latest)
    if len(closes) < 3:
        ui.heading("There isn't enough price history for these holdings yet.",
                   f"{', '.join(limited_by)} only just started trading.")
        _actions(p)
        return
    o = overview.build(closes, shares)

    chart, insights = st.columns([2.6, 1], gap="large")
    with chart:
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="bottom"):
            ui.show(f'<p class="m">{"Sample" if storage.is_demo() else "My"} portfolio, prices as of {_day(latest)}</p>'
                    f'<h1 class="val">{ui.usd(o.value)}</h1>'
                    f"<p>{ui.move(o.day_change, f'{ui.usd(abs(o.day_change))} ({ui.pct(abs(o.day_return), 2)})')} on the day</p>")
            period = st.segmented_control("Chart period", RANGES, default="1Y", key="range",
                                          label_visibility="collapsed") or "1Y"
        start = max(closes.index[0], closes.index[closes.index <= history.period_start(latest, period)].max()
                    if (closes.index <= history.period_start(latest, period)).any() else closes.index[0])
        ui.plot(ui.value_chart(*overview.compare(closes, shares, start)), "value_chart")
        if limited_by:
            st.caption(f"Starts {_day(closes.index[0])}, when prices for {', '.join(limited_by)} begin.")
    with insights:
        ui.heading("Insights")
        sectors = {t: market.listings()[t].sector for t in shares}
        found = overview.findings(closes, shares, sectors)
        for f in found:
            ui.show(f'<div class="note"><b>{f.title}</b><span class="m">{f.html}</span></div>')
            if f.trim and st.button(f"Try trimming {f.trim}", help="Opens the Workbench with it at half its size. Nothing is saved."):
                weights = pf.weights(shares, prices)
                mix.propose_weights(p, pf.shift_weight(weights, f.trim, weights[f.trim] / 2), prices)
                links.go("workbench")
        if not found:
            ui.show('<div class="note m">Nothing stands out right now.</div>')

    span = f"since {_day(closes.index[0])}" if limited_by else "1 year"
    top = o.rows[0]
    numbers = [
        (f"Return, {span}", ui.pct(o.ret), f"SPY {ui.pct(o.spy_ret)}", "total_return"),
        (f"Volatility, {span}", ui.pct(o.vol), f"SPY {ui.pct(o.spy_vol)}", "volatility"),
        (f"Max drawdown, {span}", ui.pct(o.drawdown), f"SPY {ui.pct(o.spy_drawdown)}", "max_drawdown"),
        ("Largest holding", top.ticker, f"{ui.pct(top.weight, 0)} of your money", "effective_positions"),
    ]
    for col, (name, value, note, metric) in zip(st.columns(4), numbers):
        with col:
            if ui.metric_button(name, value, note, f"card_home_{metric}"):
                st.session_state["metric"] = metric
                ui.keep_set("wb_view", "Portfolio metrics")
                ui.keep_set("wb_period", "1Y")
                links.go("workbench")

    table, change = st.columns([1.6, 1], gap="large")
    with table:
        ui.heading("Holdings")
        ui.show(ui.holdings_html(o.rows, {t: market.name(t) for t in shares}))
        _actions(p)
    with change:
        since = st.session_state.get("since")
        before = market.prices_on(tuple(sorted(shares)), since) if since else closes.iloc[-min(6, len(closes))].to_dict()
        ui.heading(f"Change since your last visit, {_day(since)}" if since else "Change over the past week")
        ui.show(ui.changes_html(overview.changes(shares, before, prices)))
    st.caption("History assumes you held today's share counts the whole time, with dividends reinvested. "
               "Risk is each holding's share of the portfolio's variance over the same period. "
               "Past results don't predict future ones.")
