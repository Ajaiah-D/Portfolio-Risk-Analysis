"""Every metric in the app, described once: what it is called, how to compute
it, how to read it and which chart explains it. The Workbench builds its cards,
lists and explanations from this, so adding a metric means adding one entry.

Pure Python, no Streamlit imports. Explanations contain plain "$"; escape it
before passing text to st.markdown, which reads $...$ as maths.
"""
import math
from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

from metrics import core

RETURN, RISK, RISK_ADJUSTED, DIVERSIFICATION = "Return", "Risk", "Risk-adjusted return", "Diversification"
# group -> the metric shown on its card. The card is titled with the metric's own name.
CARDS = {
    RETURN: "total_return",
    RISK: "volatility",
    RISK_ADJUSTED: "sharpe",
    DIVERSIFICATION: "diversification",
}


@dataclass(frozen=True)
class Context:
    r: pd.Series            # portfolio daily returns
    m: pd.Series            # SPY daily returns, same dates
    value: float            # portfolio value today
    weights: dict           # ticker -> weight today
    corr: pd.DataFrame      # correlation of the holdings' daily returns
    rf: float = 0.05
    tail: float = 0.05


@dataclass(frozen=True)
class Metric:
    key: str
    name: str
    group: str
    compute: Callable       # Context -> float
    fmt: Callable           # float -> str
    reading: Callable       # (value, spy value or None) -> short verdict
    explain: Callable       # (Context, value) -> one plain sentence or two
    formula: str
    chart: str              # grow, relative, scatter, histogram, volatility, drawdown, beta, sharpe, correlation
    has_spy: bool = True    # False when comparing with SPY itself means nothing


@dataclass(frozen=True)
class Result:
    metric: Metric
    value: float
    spy: float | None
    text: str
    spy_text: str | None
    reading: str
    explanation: str


def _minus(text):
    return text.replace("-", "\u2212")


def pct(v, digits=1):
    text = f"{v * 100:.{digits}f}%"
    return _minus(text) if float(text[:-1]) else f"{0:.{digits}f}%"


def num(v, digits=2):
    text = f"{v:.{digits}f}"
    return _minus(text) if float(text) else f"{0:.{digits}f}"


def usd(v):
    return f"${v:,.0f}"


def bands(*steps, otherwise):
    """bands((2, "Great"), (1, "Good"), otherwise="Poor"): the first threshold
    the value reaches wins."""
    def read(v, _spy=None):
        return next((label for floor, label in steps if v >= floor), otherwise)
    return read


def _ahead(v, spy):
    return "Ahead of the market" if v >= spy else "Behind the market"


def _sharpe_text(c, v):
    lo, hi = core.sharpe_range(c.r, c.rf)
    return (f"Return above the {pct(c.rf)} safe rate for each unit of volatility. "
            f"With this much history, the true figure is probably between {num(lo)} and {num(hi)}.")


def _drawdown_text(c, v):
    text = f"The deepest fall from a high point. The same fall today would be {usd(-v * c.value)}."
    months = core.recovery_months(v, core.annualized_return(c.r))
    if math.isfinite(months):
        text += (f" At the portfolio's past average return of {pct(core.annualized_return(c.r))} a year, "
                 f"recovering would take about {months:.0f} {'month' if round(months) == 1 else 'months'}.")
    return text


METRICS = [
    Metric("total_return", "Total return", RETURN,
           lambda c: core.total_return(c.r), pct, _ahead,
           lambda c, v: f"How much the portfolio grew over the whole period. The market grew {pct(core.total_return(c.m))}.",
           "(last value / first value) - 1", "grow"),
    Metric("cagr", "CAGR", RETURN,
           lambda c: core.cagr(c.r), pct, _ahead,
           lambda c, v: "The steady yearly rate that would give the same total return.",
           "(1 + total return) ^ (252 / days) - 1", "grow"),
    Metric("alpha", "Alpha (Jensen)", RETURN,
           lambda c: core.alpha_jensen(c.r, c.m, c.rf), pct,
           lambda v, s: "Extra return beyond market exposure" if v > 0 else "Less than market exposure explains",
           lambda c, v: "Yearly return left over after allowing for how much market risk was taken.",
           "(Rp - Rf) - beta x (Rm - Rf), arithmetic and annualised", "relative", has_spy=False),
    Metric("up_capture", "Up capture", RETURN,
           lambda c: core.up_capture(c.r, c.m), lambda v: pct(v, 0),
           lambda v, s: "Gains more on good days" if v > 1 else "Gains less on good days",
           lambda c, v: "On days the market rose, the average share of that rise you got.",
           "mean(rp | rm > 0) / mean(rm | rm > 0)", "scatter", has_spy=False),
    Metric("down_capture", "Down capture", RETURN,
           lambda c: core.down_capture(c.r, c.m), lambda v: pct(v, 0),
           lambda v, s: "Loses less on bad days" if v < 1 else "Loses more on bad days",
           lambda c, v: "On days the market fell, the average share of that fall you took.",
           "mean(rp | rm < 0) / mean(rm | rm < 0)", "scatter", has_spy=False),
    Metric("win_rate", "Win rate", RETURN,
           lambda c: core.win_rate(c.r), pct, lambda v, s: "Share of trading days",
           lambda c, v: "How often the portfolio finished the day higher.",
           "count(r > 0) / count(r)", "histogram"),

    Metric("volatility", "Volatility", RISK,
           lambda c: float(core.annualized_volatility(c.r)), pct,
           lambda v, s: "Less volatile than SPY" if v <= s else "More volatile than SPY",
           lambda c, v: f"The typical size of a year's swing. On {usd(c.value)}, that is roughly {usd(v * c.value)} either side of average.",
           "stdev(daily returns, n-1) x sqrt(252)", "volatility"),
    Metric("max_drawdown", "Max drawdown", RISK,
           lambda c: float(core.max_drawdown(c.r)), pct,
           bands((-.05, "Minimal"), (-.15, "Low"), (-.25, "Moderate"), (-.40, "Severe"), otherwise="Extreme"),
           _drawdown_text,
           "min(value / running peak - 1)", "drawdown"),
    Metric("beta", "Beta", RISK,
           lambda c: float(core.beta(c.r, c.m)), num,
           bands((1.5, "Very aggressive"), (1.2, "Aggressive"), (.8, "Market-like"),
                 (.5, "Defensive"), (0, "Very defensive"), otherwise="Inverse"),
           lambda c, v: f"When the market moves 1%, the portfolio has tended to move {num(v)}%.",
           "cov(rp, rm) / var(rm), both with n-1", "beta", has_spy=False),
    Metric("var", "Value at risk", RISK,
           lambda c: float(core.var_historical(c.r, c.tail)), lambda v: pct(v, 2),
           bands((-.015, "Low"), (-.025, "Moderate"), (-.035, "Elevated"), otherwise="High"),
           lambda c, v: f"On about {c.tail * 100:.0f} of every 100 trading days, the result was worse than {pct(v, 2)}, or {usd(-v * c.value)} at today's value.",
           "the chosen percentile of daily returns (historical method)", "histogram"),
    Metric("cvar", "Expected shortfall (CVaR)", RISK,
           lambda c: float(core.cvar_historical(c.r, c.tail)), lambda v: pct(v, 2),
           bands((-.02, "Low"), (-.03, "Moderate"), (-.045, "Elevated"), otherwise="Severe"),
           lambda c, v: f"The average loss on those worst days: {usd(-v * c.value)} at today's value.",
           "mean(r | r <= VaR)", "histogram"),
    Metric("r_squared", "R\u00b2 with SPY", RISK,
           lambda c: core.r_squared(c.r, c.m), num,
           lambda v, s: f"Market explains {pct(v, 0)} of moves",
           lambda c, v: "How much of the daily movement comes from the market overall.",
           "corr(rp, rm) ^ 2", "scatter", has_spy=False),
    Metric("tracking_error", "Tracking error", RISK,
           lambda c: core.tracking_error(c.r, c.m), pct, lambda v, s: "Yearly gap from SPY",
           lambda c, v: "How far returns typically stray from the benchmark.",
           "stdev(rp - rm) x sqrt(252)", "relative", has_spy=False),
    Metric("skew", "Skew", RISK,
           lambda c: core.skewness(c.r), num,
           lambda v, s: "Larger surprises on the downside" if v < 0 else "Larger surprises on the upside",
           lambda c, v: "Whether extreme days lean toward losses or gains.",
           "third standardised moment, bias-corrected", "histogram"),
    Metric("kurtosis", "Excess kurtosis", RISK,
           lambda c: core.excess_kurtosis(c.r), num,
           lambda v, s: "Fatter tails than normal" if v > 1 else "Close to normal",
           lambda c, v: "How often extreme days happen compared with a bell curve. High values mean a bell-curve forecast understates risk.",
           "fourth standardised moment - 3, bias-corrected", "histogram"),

    Metric("sharpe", "Sharpe ratio", RISK_ADJUSTED,
           lambda c: float(core.sharpe_ratio(c.r, c.rf)), num,
           bands((2, "Exceptional"), (1, "Strong"), (.5, "Acceptable"), (0, "Weak"), otherwise="Negative"),
           _sharpe_text, "(mean(r) x 252 - Rf) / volatility", "sharpe"),
    Metric("sortino", "Sortino ratio", RISK_ADJUSTED,
           lambda c: core.sortino_ratio(c.r, c.rf), num,
           bands((2, "Excellent"), (1, "Good"), (.5, "Moderate"), (0, "Limited"), otherwise="High risk"),
           lambda c, v: "Like Sharpe, but only days below the safe rate count as risk.",
           "(mean(r) x 252 - Rf) / sqrt(mean(min(0, r - Rf/252)^2) x 252)", "sharpe"),
    Metric("calmar", "Calmar ratio", RISK_ADJUSTED,
           lambda c: core.calmar_ratio(c.r), num,
           lambda v, s: "Better than SPY" if v > s else "Worse than SPY",
           lambda c, v: "CAGR for each unit of max drawdown.",
           "CAGR / |max drawdown|", "drawdown"),
    Metric("information", "Information ratio", RISK_ADJUSTED,
           lambda c: core.information_ratio(c.r, c.m), num,
           lambda v, s: "Paid for differing from SPY" if v > 0 else "Not paid for differing",
           lambda c, v: "Extra return over SPY for each unit of tracking error.",
           "(mean(rp - rm) x 252) / tracking error", "relative", has_spy=False),

    Metric("diversification", "Diversification score", DIVERSIFICATION,
           lambda c: float(core.diversification_score(c.corr, c.weights)), lambda v: f"{v:.0f} / 100",
           bands((65, "Well diversified"), (45, "Moderate"), (25, "Concentrated"), otherwise="Highly concentrated"),
           lambda c, v: "Combines how independently your holdings move with how evenly the money is spread.",
           "100 x clip((0.8 - avg corr) / 0.8, 0, 1) x (1 - 1 / effective positions)", "correlation", has_spy=False),
    Metric("effective_positions", "Effective positions", DIVERSIFICATION,
           lambda c: core.effective_holdings(list(c.weights.values())), lambda v: num(v, 1),
           lambda v, s: "Equal-sized holdings",
           lambda c, v: f"You own {len(c.weights)}, but your money is spread as if it were {num(v, 1)} of equal size.",
           "1 / sum(w^2)", "correlation", has_spy=False),
    Metric("average_correlation", "Average correlation", DIVERSIFICATION,
           lambda c: core.average_correlation(c.corr, c.weights), num,
           lambda v, s: "Low" if v < .3 else "Medium" if v < .6 else "High",
           lambda c, v: "Weighted average of how closely each pair of holdings moves together.",
           "sum(wi wj corr_ij) / sum(wi wj), for i != j", "correlation", has_spy=False),
]
BY_KEY = {m.key: m for m in METRICS}


def evaluate(metric, c):
    value = metric.compute(c)
    if value is None or not math.isfinite(value):
        return Result(metric, float("nan"), None, "\u2014", None, "Not enough data",
                      "There isn't enough data in this period to work this out.")
    spy = None
    if metric.has_spy:
        spy = metric.compute(Context(c.m, c.m, c.value, c.weights, c.corr, c.rf, c.tail))
        spy = spy if math.isfinite(spy) else None
    reading = metric.reading(value, spy) if spy is not None or not metric.has_spy \
        else "SPY comparison unavailable"
    return Result(metric, value, spy, metric.fmt(value),
                  metric.fmt(spy) if spy is not None else None, reading, metric.explain(c, value))


def evaluate_all(c):
    return {m.key: evaluate(m, c) for m in METRICS}
