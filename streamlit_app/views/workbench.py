"""Workbench: try changes to the mix and see every metric before and after."""
import html
from dataclasses import replace

import streamlit as st

from metrics import core, history
from streamlit_app import analysis, figures, glossary, links, market, mix, storage, ui
from streamlit_app import metric_catalog as mc
from streamlit_app import portfolio as pf
from streamlit_app.views import glossary as glossary_page
from streamlit_app.views import home, welcome

VIEWS = ["Portfolio metrics", "Asset metrics", "Optimizer", "Monte Carlo"]
PERIODS = ["1Y", "3Y", "5Y", "10Y"]
ADD_WEIGHT = .05
DEFAULT_GROWTH = 6.0


def _date(d):
    return f"{d:%b} {d.day}, {d.year}"


# ── Your mix ─────────────────────────────────────────────────────────────────
def _slide(ticker, prices):
    mix.set_weight(ticker, st.session_state[f"w_{ticker}"] / 100, prices)


def _add():
    ticker = st.session_state.get("wb_add")
    if ticker:
        mix.set_weight(ticker, ADD_WEIGHT, market.prices_now({*mix.get(), ticker}))
        st.session_state["wb_add"] = None


def _save(p):
    home.commit(p or pf.Portfolio(), mix.to_save(p))
    st.session_state["mix_saved"] = True
    st.session_state.pop("mix_is_shared", None)


def _mix_panel(p, prices):
    weights, value = pf.weights(mix.get(), prices), pf.total_value(mix.get(), prices)
    ui.heading(f"Your mix, {ui.usd(value)}", "Move a slider. The others adjust to keep the total the same.")
    if mix.changed() or mix.can_undo():
        with st.container(horizontal=True):
            st.button("Save this mix" if not storage.is_demo() else "Keep this mix", type="primary",
                      disabled=not mix.changed(), on_click=_save, args=(p,))
            st.button("Undo", on_click=mix.undo, disabled=not mix.can_undo())
            if mix.base():
                st.button("Start over", on_click=mix.reset)
    for t, w in weights.items():
        st.session_state[f"w_{t}"] = min(max(round(w * 100, 1), .1), 100.0 if len(weights) == 1 else 99.9)
        with st.container(horizontal=True, vertical_alignment="bottom", key=f"mixrow_{t}"):
            st.slider(f"**{t}** :small[{ui.usd(w * value)}]".replace("$", "\\$"), .1, 100.0 if len(weights) == 1 else 99.9,
                      step=.1, format="%.1f%%", key=f"w_{t}", help=market.name(t),
                      disabled=len(weights) == 1, on_change=_slide, args=(t, prices))
            st.button("✕", key=f"wb_rm_{t}", help=f"Remove {t}", disabled=len(weights) == 1,
                      on_click=mix.set_weight, args=(t, 0, prices))
    if len(weights) < pf.MAX_HOLDINGS:
        st.selectbox("Add a holding at 5%", [t for t in market.tradable() if t not in weights], index=None,
                     key="wb_add", format_func=market.label,
                     placeholder="Type a ticker, company or sector", on_change=_add)
    if st.session_state.pop("mix_saved", False):
        st.success("Kept until you close the page." if storage.is_demo() else "Saved to your portfolio.")
    with st.container(horizontal=True):
        if len(weights) > 1:
            st.button("Equal weights", on_click=mix.set_weights, args=(dict.fromkeys(weights, 1 / len(weights)), prices))
        with st.popover("Share this mix"):
            st.write("Anyone with this link sees the tickers and percentages. It holds no share counts or dollar amounts.")
            st.code(links.share_url(weights, st.context.url), language=None, wrap_lines=True)
    st.caption("This is a record in the app only. Nothing here places a trade.")


# ── Calculation settings ─────────────────────────────────────────────────────
def _save_rate(p):
    storage.put(replace(p, risk_free=st.session_state["wb_rf"] / 100))


def _settings(p):
    with st.expander("Calculation settings"):
        a, b, c = st.columns(3)
        if p:
            st.session_state["wb_rf"] = round(p.risk_free * 100, 2)
        else:
            ui.keep("wb_rf", 5.0)
        ui.keep("wb_tail", 5)
        ui.keep("wb_roll", 63)
        rf = a.number_input("Risk-free rate, %", 0.0, 10.0, step=.1, key="wb_rf",
                            on_change=_save_rate if p else None, args=(p,) if p else None) / 100
        tail = b.number_input("Tail level for VaR and CVaR, %", 1, 10, key="wb_tail") / 100
        window = c.number_input("Rolling window, trading days", 21, 252, key="wb_roll")
    return rf, tail, window


# ── Portfolio metrics ────────────────────────────────────────────────────────
def _name(m, tail):
    return f"{m.name}, {tail * 100:.0f}%" if m.key == "var" else m.name


def _pick(key):
    st.session_state["metric"] = key


def _button(kind, r, was, tail, selected=False):
    note = f"was {was.text}" if was and was.text != r.text else r.reading
    ui.metric_button(_name(r.metric, tail), r.text, note, f"{kind}_{r.metric.key}", selected, _pick, (r.metric.key,))


def _metrics(c, was, closes, shares, window):
    results = mc.evaluate_all(c)
    before = mc.evaluate_all(was) if was else {}
    current = results.get(st.session_state.setdefault("metric", "total_return"), results["total_return"])
    metric = current.metric

    for col, (group, key) in zip(st.columns(4), mc.CARDS.items()):
        with col:
            _button("card", results[key], before.get(key), c.tail, selected=group == metric.group)

    detail, others = st.columns([2.6, 1], gap="large")
    with others:
        ui.heading(f"{metric.group} metrics")
        with st.container(gap=None):
            for m in mc.METRICS:
                if m.group == metric.group and m is not metric:
                    _button("row", results[m.key], before.get(m.key), c.tail)
    with detail:
        old = before.get(metric.key)
        notes = [current.reading, f"SPY is {current.spy_text}" if current.spy_text else "",
                 f"saved mix is {old.text}" if old and old.text != current.text else ""]
        ui.show(f'<p class="m">{_name(metric, c.tail)}</p><p class="big">{current.text}</p>'
                f'<p class="m">{html.escape(", ".join(n for n in notes if n))}</p>'
                f'<p class="lead">{html.escape(current.explanation)}</p>')
        CHARTS[metric.chart](c, was, closes, shares, window)
        if metric.key == "max_drawdown":
            _falls(closes, shares, c.value)
        with st.expander("How it is calculated"):
            st.code(metric.formula, language=None, wrap_lines=True)
        term = glossary.for_metric(metric.key)
        if st.button(f"{term} in the Glossary", type="tertiary", key="to_glossary"):
            glossary_page.show(term)
            links.go("glossary")


def _lines(key, title, note, make, c, was, fmt, spy=None, zero=False, fill=False):
    """`make` turns a Context into a series. The saved mix joins in when it differs."""
    ui.heading(title, note)
    series = [figures.you(make(c), fill=fill)]
    if was:
        series.append(figures.saved(make(was)))
    if spy is not None:
        series.append(spy)
    ui.plot(figures.lines(series, fmt, zero=zero), key)


def _market(c):
    return replace(c, r=c.m)


def _grow(c, was, *_):
    def make(x):
        return analysis.growth(analysis.growth_of_one(x.r))
    _lines("ch_grow", "Cumulative return", "Growth since the start of the period.", make, c, was, ".0%",
           figures.market(make(_market(c))), zero=True)


def _relative(c, was, *_):
    _lines("ch_rel", "Relative return", "Above zero means ahead of SPY by that much since the start.",
           lambda x: analysis.growth(analysis.growth_of_one(x.r)) - analysis.growth(analysis.growth_of_one(x.m)), c, was, ".0%", zero=True)


def _drawdown(c, was, *_):
    def make(x):
        return analysis.drawdown(analysis.growth_of_one(x.r))
    _lines("ch_dd", "Drawdown", "Depth is how bad it got. Width is how long recovery took.", make, c, was, ".0%",
           figures.market(make(_market(c))), zero=True, fill=True)


def _volatility(c, was, closes, shares, window):
    def make(x):
        return analysis.rolling_volatility(x.r, window)
    _lines("ch_vol", "Rolling volatility", f"Annualised, over the previous {window} trading days.", make, c, was, ".0%",
           figures.market(make(_market(c))))
    ui.heading("Risk contribution", "Top bar: share of your money. Pink bar: share of the portfolio's variance.")
    ui.show(ui.risk_html(c.weights, core.risk_contributions(analysis.returns_of(closes), c.weights)))


def _sharpe(c, was, closes, shares, window):
    def make(x):
        return analysis.rolling_sharpe(x.r, window, x.rf)
    _lines("ch_sharpe", "Rolling Sharpe ratio", f"Over the previous {window} trading days. Short windows jump around a lot.",
           make, c, was, ".1f", figures.market(make(_market(c))), zero=True)


def _scatter(c, *_):
    ui.heading("Daily returns against SPY", "Each dot is one day. The slope of the pink line is beta. "
                                            "The few most extreme days fall outside the chart.")
    ui.plot(figures.scatter(c.r, c.m, core.beta(c.r, c.m)), "ch_scatter")


def _beta(c, was, closes, shares, window):
    _scatter(c)

    def make(x):
        return analysis.rolling_beta(x.r, x.m, window)
    mine = make(c)
    _lines("ch_beta", "Rolling beta", f"Over the previous {window} trading days. Above 1 means bigger moves than the market.",
           lambda x: mine if x is c else make(x), c, was, ".2f", figures.market(mine * 0 + 1, "Market"))


def _histogram(c, *_):
    ui.heading("Distribution of daily returns",
               f"Pink bars are the worst {c.tail * 100:.0f}% of days. The curve is what a normal distribution would expect. "
               "The end bars also hold anything more extreme.")
    ui.plot(figures.histogram(c.r, core.var_historical(c.r, c.tail)), "ch_hist")


def _correlation(c, was, closes, *_):
    ui.heading("Correlation matrix", "1 means they move in step. Near 0 means they move independently. "
                                     "Below 0 means they tend to move in opposite directions.")
    names = list(dict.fromkeys([*c.weights, analysis.BENCHMARK]))
    ui.show(ui.correlation_html(core.correlation_matrix(analysis.returns_of(closes)[names])))
    ui.heading("Sector exposure", "Funds are grouped together, because the app does not look inside them.")
    known = market.listings()
    ui.show(ui.shares_html(analysis.sectors(c.weights, {t: known[t].sector for t in c.weights})))


CHARTS = {"grow": _grow, "relative": _relative, "drawdown": _drawdown, "volatility": _volatility, "sharpe": _sharpe,
          "scatter": _scatter, "beta": _beta, "histogram": _histogram, "correlation": _correlation}


def _falls(closes, shares, value):
    falls = analysis.largest_drawdowns(history.value_series(closes, shares))
    if not falls:
        return
    ui.heading("Largest drawdowns", "Each one runs from a peak to the day it was regained.")
    ui.show(ui.table_html(
        ["Peak", "Low point", "Recovered", "Drawdown", "At today's value"],
        [[_date(f.peak), _date(f.low), _date(f.recovered) if f.recovered is not None else "Not yet",
          ui.pct(f.depth), ui.usd(f.depth * value)] for f in falls]))


# ── Asset metrics ────────────────────────────────────────────────────────────
def _assets(c, closes, shares):
    ui.heading("Monthly returns", "The whole mix, month by month. The first and last months may be partial.")
    ui.show(ui.monthly_html(analysis.monthly_returns(history.value_series(closes, shares))))
    ui.heading("Asset metrics", "The same metrics for every holding, with SPY for comparison.")
    table = analysis.asset_table(closes, c.weights, c.rf, c.tail)

    def cell(name, v):
        if v != v:
            return ""
        if name in ("Sharpe", "Sortino", "Beta"):
            return mc.num(v)
        return ui.pct(v, 0 if name == "Weight" else 2 if name in ("VaR", "CVaR") else 1)
    ui.show(ui.table_html(["Holding", *table.columns],
                          [[f"<b>{t}</b>", *(cell(k, v) for k, v in row.items())] for t, row in table.iterrows()]))


# ── Optimizer ────────────────────────────────────────────────────────────────
@st.cache_data(ttl=market.TTL, show_spinner="Searching for better mixes…")
def _optimized(closes, weights, rf):
    return analysis.optimize_mix(closes, weights, rf)


def _optimizer(c, closes, prices):
    if len(c.weights) < 2:
        st.info("Add a second holding to compare mixes.")
        return
    o = _optimized(closes, c.weights, c.rf)
    ui.heading("Optimized allocations",
               "Found with hindsight, so they describe the past and are not advice. Every mix here is held at fixed weights, "
               "so your figures differ slightly from the Portfolio metrics tab, which follows share counts.")
    for col, (name, p, key) in zip(st.columns(3), (("Yours", o.current, None), ("Max Sharpe", o.max_sharpe, "ms"),
                                                   ("Min volatility", o.min_vol, "mv"))):
        with col.container(border=True, height="stretch"):
            ui.show(f'<p class="m">{name}</p><p class="sum">Sharpe {mc.num(p["sharpe"])}</p>'
                    f'<p class="m">Return {ui.pct(p["ret"])} a year, volatility {ui.pct(p["vol"])}</p>')
            if key:
                st.button("Use this mix", key=f"use_{key}", on_click=mix.set_weights,
                          args=({t: w for t, w in p["weights"].items() if w > 0}, prices))
    left, right = st.columns([1.4, 1], gap="large")
    with left:
        ui.heading("Efficient frontier", "Each pink dot is a random mix of your holdings. Stronger pink means a higher Sharpe ratio. "
                                         "Higher and further left was better.")
        ui.plot(figures.frontier(o), "ch_frontier")
    with right:
        ui.heading("Weights side by side", "Shift is the change from yours to Max Sharpe, in percentage points.")
        rows = []
        for t, w in sorted(c.weights.items(), key=lambda x: -x[1]):
            best, calm = o.max_sharpe["weights"].get(t, 0), o.min_vol["weights"].get(t, 0)
            rows.append([f"<b>{t}</b>", ui.pct(w), ui.pct(best), ui.pct(calm), f"{'+' if best - w >= .0005 else ''}{ui.pct(best - w)}"])
        ui.show(ui.table_html(["Holding", "Yours", "Max Sharpe", "Min vol.", "Shift"], rows))


# ── Monte Carlo ──────────────────────────────────────────────────────────────
@st.cache_data(ttl=market.TTL, show_spinner="Simulating…", max_entries=50)
def _simulated(r, value, years, method, growth):
    return analysis.simulate(r, value, years, method, growth)


def _monte_carlo(c):
    ui.heading("Monte Carlo simulation", f"{analysis.PATHS:,} possible futures using this mix's past volatility. "
                                         "It shows a range, not a prediction.")
    ui.keep("mc_goal", float(max(round(c.value * 2, -3), 1000)))
    ui.keep("mc_years", 10)
    ui.keep("mc_growth", "Set a rate")
    ui.keep("mc_rate", DEFAULT_GROWTH)
    ui.keep("mc_method", analysis.METHODS[0])
    with st.container(horizontal=True, vertical_alignment="bottom", gap="medium"):
        goal = st.number_input("Goal, $", 1.0, 1e9, step=1000.0, format="%.0f", key="mc_goal", width=170)
        years = st.number_input("Years", 1, 30, key="mc_years", width=120)
        past = st.segmented_control("Average yearly growth", ["Set a rate", "Past average"], key="mc_growth") == "Past average"
        rate = st.number_input("Growth rate, %", -20.0, 30.0, step=.5, format="%.1f", key="mc_rate", disabled=past, width=140)
        method = st.segmented_control("Daily returns", analysis.METHODS, key="mc_method")
    if past:
        st.caption("Assumes the past keeps repeating. After a strong period, this looks far too optimistic.")
    s = _simulated(c.r, c.value, years, method or analysis.METHODS[0], None if past else rate / 100)
    ui.show(f'<p class="sum">{ui.pct(s.chance(goal), 0)} of the simulations reached {ui.usd(goal)} '
            f'after {years} {"year" if years == 1 else "years"}.</p>')
    ui.plot(figures.fan(s.bands, goal), "ch_fan")
    end = s.bands.iloc[-1]
    ui.show(ui.table_html(["Outcome", "Value at the end"], [
        ["10th percentile (1 in 10 did worse)", ui.usd(end[10])], ["Median", ui.usd(end[50])],
        ["90th percentile (1 in 10 did better)", ui.usd(end[90])]]))


# ── The page ─────────────────────────────────────────────────────────────────
def page():
    p = storage.get()
    if p is None and not st.session_state.get("mix_is_shared"):
        welcome.page()
        return
    prices = market.prices_now({*(p.shares if p else {}), *st.session_state.get("mix", {})})
    mix.open(p, prices)
    if not mix.get():
        st.info("None of your holdings have current prices, so there is nothing to analyse. Edit them on Home.")
        return
    if storage.is_demo():
        st.caption("Sample portfolio. Try anything. Nothing here is saved.")
    if p:
        home.left_out(p, prices)
    if st.session_state.get("_dropped"):
        st.warning(f"Left out of this mix, because there are no current prices: {', '.join(st.session_state['_dropped'])}.")
    if st.session_state.get("mix_is_shared") and mix.changed():
        st.info("This mix came from a link. It only becomes yours if you save it."
                + (" Your saved portfolio hasn't changed." if p else f" It is shown as {ui.usd(pf.TEMPLATE_VALUE)}.".replace("$", "\\$")))

    side, main = st.columns([1, 3.6], gap="large")
    with side, st.container(key="wb_mix"):
        _mix_panel(p, prices)
    with main:
        ui.keep("wb_view", VIEWS[0])
        view = st.segmented_control("View", VIEWS, key="wb_view", label_visibility="collapsed") or VIEWS[0]
        ui.keep("wb_period", "5Y")
        title = st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center")
        with title:
            verdict = st.container(width="content")
            period = st.segmented_control("Period", PERIODS, key="wb_period", label_visibility="collapsed") or "5Y"
        rf, tail, window = _settings(p)

        shares, base = mix.get(), mix.base()
        closes, limited_by = market.window(tuple(sorted({*shares, *base})), period, market.latest_date())
        if len(closes) < 30:
            st.info(f"{', '.join(limited_by)} has under 30 days of prices, which is too little to analyse. Remove it to continue.")
            return
        c = analysis.context(closes, shares, rf, tail)
        was = analysis.context(closes, base, rf, tail) if base and mix.changed() else None
        with verdict:
            ui.show(f'<p class="sum">{analysis.verdict(c)}</p>')
        if limited_by:
            why = "the stored price history begins" if analysis.BENCHMARK in limited_by else f"prices for {', '.join(limited_by)} begin"
            st.caption(f"Covers {_date(closes.index[0])} to {_date(closes.index[-1])}, less than the {period} selected, because {why} then.")

        if view == VIEWS[0]:
            _metrics(c, was, closes, shares, window)
        elif view == VIEWS[1]:
            _assets(c, closes, shares)
        elif view == VIEWS[2]:
            _optimizer(c, closes, prices)
        else:
            _monte_carlo(c)
        st.caption("History assumes these share counts were held the whole time, with dividends reinvested. "
                   "Past results don't predict future ones.")
