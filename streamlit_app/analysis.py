"""The Workbench's calculations. Pure functions, no Streamlit imports.

`closes` is a wide table (dates down, tickers across, gaps filled) that
includes SPY. Everything except the optimizer follows share counts through
time; the optimizer compares fixed weights, which is what it can solve for.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from metrics import core, history, optimize
from streamlit_app import metric_catalog, portfolio

BENCHMARK = "SPY"
DAYS = 252
CLOUD = 1200                    # random mixes drawn on the efficient frontier
PATHS = 1000                    # simulated futures
STEP = 21                       # trading days between simulated points: one month
METHODS = ("Normal distribution", "Resampled past days")
BANDS = (10, 25, 50, 75, 90)


def returns_of(closes):
    return closes.pct_change(fill_method=None).iloc[1:]


def context(closes, shares, rf, tail):
    values = history.value_series(closes, shares)
    weights = portfolio.weights(shares, closes.iloc[-1].to_dict())
    return metric_catalog.Context(
        r=history.value_returns(values), m=history.value_returns(closes[BENCHMARK]),
        value=float(values.iloc[-1]), weights=weights,
        corr=core.correlation_matrix(returns_of(closes)[list(weights)]), rf=rf, tail=tail)


def verdict(c):
    gap = core.total_return(c.r) - core.total_return(c.m)
    vol = core.annualized_volatility(c.r) - core.annualized_volatility(c.m)
    result = "matched" if abs(gap) < .0005 else "beat" if gap > 0 else "trailed"
    swing = "" if abs(vol) < .0005 else f", with {'lower' if vol < 0 else 'higher'} volatility"
    return f"This mix {result} the market{swing}."


# ── Series for the charts ────────────────────────────────────────────────────
def growth_of_one(r):
    """What 1 becomes, starting the day before the first return so a first-day
    loss still counts as a fall."""
    start = pd.Series([1.0], index=[r.index[0] - pd.Timedelta(days=1)])
    return pd.concat([start, (1 + r).cumprod()])


def growth(values):
    return values / values.iloc[0] - 1


def drawdown(values):
    return values / values.cummax() - 1


def _window(r, window):
    return max(2, min(window, len(r) - 1))


def rolling_volatility(r, window):
    return r.rolling(_window(r, window)).std().dropna() * np.sqrt(DAYS)


def rolling_sharpe(r, window, rf):
    roll = r.rolling(_window(r, window))
    return ((roll.mean() * DAYS - rf) / (roll.std() * np.sqrt(DAYS))).dropna()


def rolling_beta(r, m, window):
    w = _window(r, window)
    return (r.rolling(w).cov(m) / m.rolling(w).var()).dropna()


@dataclass(frozen=True)
class Fall:
    peak: pd.Timestamp
    low: pd.Timestamp
    recovered: pd.Timestamp | None
    depth: float


def largest_drawdowns(values, limit=5):
    """Falls from a peak to the day it was regained, deepest first."""
    out, peak, low = [], 0, 0
    v, dates = values.to_numpy(), values.index
    for i in range(1, len(v) + 1):
        if i == len(v) or v[i] >= v[peak]:
            if v[low] < v[peak]:
                out.append(Fall(dates[peak], dates[low], dates[i] if i < len(v) else None,
                                float(v[low] / v[peak] - 1)))
            peak = low = i
        elif v[i] < v[low]:
            low = i
    return sorted(out, key=lambda f: f.depth)[:limit]


# ── Tables ───────────────────────────────────────────────────────────────────
def monthly_returns(values):
    """Years down, months 1-12 across. The first and last months may be partial."""
    ends = values.groupby(values.index.to_period("M")).last()
    r = ends / ends.shift(1).fillna(values.iloc[0]) - 1
    return pd.DataFrame({"y": r.index.year, "m": r.index.month, "r": r.to_numpy()}) \
        .pivot(index="y", columns="m", values="r").reindex(columns=range(1, 13))


def asset_table(closes, weights, rf, tail):
    returns = returns_of(closes)
    m = returns[BENCHMARK]
    rows = {}
    for t in [*sorted((t for t in weights if t != BENCHMARK), key=lambda t: -weights[t]), BENCHMARK]:
        r = returns[t]
        rows[t] = {
            "Weight": weights.get(t, np.nan), "Return": core.total_return(r),
            "Volatility": core.annualized_volatility(r), "Sharpe": core.sharpe_ratio(r, rf),
            "Sortino": core.sortino_ratio(r, rf), "Beta": core.beta(r, m),
            "Max drawdown": core.max_drawdown(r), "VaR": core.var_historical(r, tail),
            "CVaR": core.cvar_historical(r, tail),
        }
    return pd.DataFrame(rows).T


def sectors(weights, sector_map):
    out = {}
    for t, w in weights.items():
        name = sector_map.get(t) or "Funds"
        out[name] = out.get(name, 0.0) + w
    return sorted(out.items(), key=lambda x: -x[1])


# ── Optimizer ────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Optimized:
    current: dict           # weights, ret, vol, sharpe
    max_sharpe: dict
    min_vol: dict
    cloud: pd.DataFrame     # ret, vol, sharpe of random mixes
    assets: pd.DataFrame    # ret, vol of each holding and SPY


def optimize_mix(closes, weights, rf):
    """Best fixed-weight mixes of the same holdings, found with hindsight."""
    returns = returns_of(closes)
    held = returns[list(weights)]
    found = optimize.optimize_portfolios(held, rf)
    current = {"weights": dict(weights), **optimize.portfolio_stats(held, weights, rf)}
    # The search samples mixes, so a current mix that is already better wins.
    best = max(found["max_sharpe"], current, key=lambda x: np.nan_to_num(x["sharpe"], nan=-np.inf))
    calm = min(found["min_vol"], current, key=lambda x: x["vol"])

    w = np.random.default_rng(42).dirichlet(np.ones(len(weights)), size=CLOUD)
    ret = w @ held.mean().to_numpy() * DAYS
    vol = np.sqrt(np.einsum("ij,jk,ik->i", w, np.atleast_2d(held.cov().to_numpy()) * DAYS, w))
    shown = returns[list(dict.fromkeys([*weights, BENCHMARK]))]
    return Optimized(
        current, best, calm,
        pd.DataFrame({"ret": ret, "vol": vol, "sharpe": (ret - rf) / np.where(vol > 0, vol, np.nan)}),
        pd.DataFrame({"ret": shown.mean() * DAYS, "vol": shown.std() * np.sqrt(DAYS)}))


# ── Monte Carlo ──────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Simulation:
    bands: pd.DataFrame     # index in years, one column per percentile in BANDS
    final: np.ndarray       # value of every path at the end

    def chance(self, goal):
        return float((self.final >= goal).mean())


def simulate(r, value, years, method, growth, seed=0):
    """`growth` is the average yearly growth to assume. None keeps the past average.
    Day-to-day volatility always comes from the past returns."""
    past = r.to_numpy(dtype=float)
    daily = past.mean() if growth is None else (1 + growth) ** (1 / DAYS) - 1
    rng = np.random.default_rng(seed)
    n = int(years * DAYS)
    if method == METHODS[0]:
        moves = rng.normal(daily, past.std(ddof=1), size=(PATHS, n))
    else:
        moves = rng.choice(past - past.mean() + daily, size=(PATHS, n))
    paths = np.cumsum(np.log1p(np.maximum(moves, -.99)), axis=1)[:, STEP - 1::STEP]
    paths = value * np.exp(np.hstack([np.zeros((PATHS, 1)), paths]))
    bands = pd.DataFrame(np.percentile(paths, BANDS, axis=0).T, columns=BANDS,
                         index=np.arange(paths.shape[1]) * STEP / DAYS)
    return Simulation(bands, paths[:, -1])
