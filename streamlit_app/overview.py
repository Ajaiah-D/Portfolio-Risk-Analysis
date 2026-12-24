"""Everything the Home page shows, worked out from closes and share counts.

Pure functions, no Streamlit imports. `closes` is a wide table (dates down,
tickers across, gaps filled) that includes SPY.
"""
from dataclasses import dataclass

import pandas as pd

from metrics import core, history
from streamlit_app import insights, portfolio

BENCHMARK = "SPY"
RISK_GAP = 0.05         # flag a holding whose risk share exceeds its weight by this much
MAX_FINDINGS = 3


@dataclass(frozen=True)
class Row:
    ticker: str
    shares: float
    value: float
    weight: float
    risk: float         # share of the portfolio's variance
    day: float          # today's return


@dataclass(frozen=True)
class Overview:
    value: float
    day_change: float
    day_return: float
    ret: float
    vol: float
    drawdown: float
    spy_ret: float
    spy_vol: float
    spy_drawdown: float
    rows: list


@dataclass(frozen=True)
class Finding:
    title: str
    html: str
    trim: str | None = None     # a ticker worth trying at half its size


def _weights(closes, shares):
    return portfolio.weights(shares, closes.iloc[-1].to_dict())


def build(closes, shares):
    """Needs at least two days of closes."""
    values = history.value_series(closes, shares)
    r, m = history.value_returns(values), history.value_returns(closes[BENCHMARK])
    returns = closes.pct_change(fill_method=None).iloc[1:]
    now, w = closes.iloc[-1], _weights(closes, shares)
    risk = core.risk_contributions(returns, w)
    rows = [Row(t, shares[t], shares[t] * now[t], w[t], risk[t], returns[t].iloc[-1]) for t in w]
    return Overview(
        value=float(values.iloc[-1]),
        day_change=float(values.iloc[-1] - values.iloc[-2]),
        day_return=float(r.iloc[-1]),
        ret=core.total_return(r), vol=core.annualized_volatility(r), drawdown=core.max_drawdown(r),
        spy_ret=core.total_return(m), spy_vol=core.annualized_volatility(m),
        spy_drawdown=core.max_drawdown(m),
        rows=sorted(rows, key=lambda x: -x.value),
    )


def compare(closes, shares, start):
    """Portfolio value from `start`, and the same starting money held in SPY."""
    c = closes[closes.index >= start]
    mine = history.value_series(c, shares)
    return mine, c[BENCHMARK] / c[BENCHMARK].iloc[0] * mine.iloc[0]


def changes(shares, before, now):
    """[(ticker, dollar change)], biggest gain first."""
    out = [(t, n * (now[t] - before[t])) for t, n in shares.items() if t in before and t in now]
    return sorted(out, key=lambda x: -x[1])


# Insights the Home page doesn't already say some other way, with their headings.
_TITLES = {
    "Correlation": "Correlated holdings",
    "Sector": "Sector exposure",
    "Weights": "Concentrated weights",
    "Diversify": "Low diversification",
    "History": "Worst month",
}


def findings(closes, shares, sector_map):
    returns = closes.pct_change(fill_method=None).iloc[1:]
    w = _weights(closes, shares)
    r = history.value_returns(history.value_series(closes, shares))
    out = []
    if len(w) > 1:
        risk = core.risk_contributions(returns, w)
        t = max(risk, key=lambda x: risk[x] - w[x])
        if risk[t] - w[t] >= RISK_GAP:
            out.append(Finding(f"{t} carries more risk than its size",
                               f"It is {w[t]:.0%} of your money and {risk[t]:.0%} of your risk.", trim=t))
    corr = core.correlation_matrix(returns[list(w)])
    for item in insights.generate_insights(
        corr=corr, weights_map=w, sector_map=sector_map, returns_wide=returns, port_r=r,
        bench_r=returns[BENCHMARK], port_metrics={},
        div_score=core.diversification_score(corr, w),
    ):
        if item["tag"] in _TITLES:
            out.append(Finding(_TITLES[item["tag"]], item["text"]))
    return out[:MAX_FINDINGS]
