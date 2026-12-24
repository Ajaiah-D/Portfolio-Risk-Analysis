"""The portfolio a visitor saves: share counts, plus the rules for changing and
moving it around. Pure Python, no Streamlit imports.
"""
import json
import math
import re
from dataclasses import dataclass, field, replace

VERSION = 1
MAX_HOLDINGS = 25
SPLIT_TOLERANCE = 1.2      # dividends shift adjusted prices a little, splits a lot
_TICKER = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,9}$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# Starting points offered to a new visitor: name -> (description, weights).
TEMPLATES = {
    "Broad market": ("Mostly the whole US market, with some gold", {"VTI": .85, "GLD": .15}),
    "Lower volatility": ("Market fund, healthcare, energy and gold",
                         {"VTI": .45, "JNJ": .20, "XOM": .10, "GLD": .25}),
    "Tech heavy": ("Big tech, with higher volatility",
                   {"AAPL": .30, "MSFT": .30, "NVDA": .25, "VTI": .15}),
}
TEMPLATE_VALUE = 10_000
DEMO = {"AAPL": 20.0, "MSFT": 12.0, "JNJ": 15.0, "XOM": 25.0, "VTI": 30.0, "GLD": 10.0, "NVDA": 30.0}


class PortfolioError(ValueError):
    """A saved or uploaded portfolio that can't be used. The message is shown to the visitor."""


@dataclass
class Portfolio:
    shares: dict = field(default_factory=dict)       # ticker -> share count
    cost: dict = field(default_factory=dict)         # ticker -> purchase price per share, optional
    risk_free: float = 0.05
    last_visit: str | None = None                    # price date seen at the last visit
    last_prices: dict = field(default_factory=dict)  # closes on that date


# ── Changing a portfolio (always returns a new one) ──────────────────────────
def with_shares(p, shares):
    return replace(p, shares=dict(shares), cost={t: c for t, c in p.cost.items() if t in shares})


def stamp(p, date, prices):
    """Record today's visit, so the next one can say what changed since."""
    return replace(p, last_visit=date, last_prices={t: prices[t] for t in p.shares if t in prices})


# ── Weights and shares ───────────────────────────────────────────────────────
def total_value(shares, prices):
    return sum(n * prices[t] for t, n in shares.items() if t in prices)


def weights(shares, prices):
    total = total_value(shares, prices)
    return {t: n * prices[t] / total for t, n in shares.items() if t in prices} if total else {}


def not_covered(shares, prices):
    """Holdings with no stored price: kept, but left out of every calculation."""
    return sorted(t for t in shares if t not in prices)


def shares_for(target_weights, value, prices):
    return {t: w * value / prices[t] for t, w in target_weights.items() if w > 0}


def shift_weight(current, ticker, new):
    """Set one holding's weight and scale the others so the total stays 1.
    A new weight of 0 removes it. A ticker not yet held is added."""
    new = min(max(float(new), 0.0), 1.0)
    others = {t: w for t, w in current.items() if t != ticker}
    room = sum(others.values())
    if not room:
        return {ticker: 1.0}           # the only holding has to be everything
    out = {t: w / room * (1 - new) for t, w in current.items() if t != ticker}
    if new > 0:
        out = {t: (new if t == ticker else out[t]) for t in [*current, ticker]
               if t == ticker or t in out}
    return {t: w for t, w in out.items() if w > 0}


# ── Splits ───────────────────────────────────────────────────────────────────
def split_suspects(saved_prices, current_prices_same_date):
    """{ticker: ratio} where the price recorded at the last visit no longer
    matches the database's price for that same day. A ratio of 10 suggests a
    10-for-1 split, so the share count probably needs multiplying by 10."""
    out = {}
    for t, old in saved_prices.items():
        now = current_prices_same_date.get(t)
        if not now or not old:
            continue
        ratio = old / now
        if ratio >= SPLIT_TOLERANCE or ratio <= 1 / SPLIT_TOLERANCE:
            out[t] = ratio
    return out


def likely_split(ratio):
    """The simple split nearest to a price ratio, as (share multiplier, name)."""
    size = max(ratio, 1 / ratio)
    options = [(max(round(size * b), b + 1), b) for b in (1, 2, 3, 4)]
    miss = lambda o: abs(o[0] / o[1] / size - 1)
    a, b = next((o for o in options if miss(o) <= 0.03), min(options, key=miss))
    return (a / b, f"{a}-for-{b}") if ratio >= 1 else (b / a, f"{b}-for-{a}")


# ── Saving, backup and restore ───────────────────────────────────────────────
def dumps(p):
    return json.dumps({
        "version": VERSION, "shares": p.shares, "cost": p.cost, "risk_free": p.risk_free,
        "last_visit": p.last_visit, "last_prices": p.last_prices,
    })


def _numbers(raw, what):
    if not isinstance(raw, dict):
        raise PortfolioError(f"The {what} in this file can't be read.")
    out = {}
    for t, n in raw.items():
        t = str(t).upper()
        if not _TICKER.match(t):
            raise PortfolioError("This file contains something that isn't a ticker symbol.")
        if isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) or n <= 0:
            raise PortfolioError(f"The {what} for {t} must be a number above zero.")
        out[t] = float(n)
    return out


def loads(text):
    """Read a saved or uploaded portfolio, trusting nothing in it."""
    try:
        raw = json.loads(text)
    except (TypeError, ValueError, RecursionError) as e:
        raise PortfolioError("This isn't a portfolio backup file.") from e
    if not isinstance(raw, dict) or "shares" not in raw:
        raise PortfolioError("This isn't a portfolio backup file.")
    if raw.get("version") != VERSION:
        raise PortfolioError("This backup was made by a different version of the app.")
    shares = _numbers(raw["shares"], "share count")
    if not shares:
        raise PortfolioError("This backup has no holdings in it.")
    if len(shares) > MAX_HOLDINGS:
        raise PortfolioError(f"A portfolio can have up to {MAX_HOLDINGS} holdings.")
    rate = raw.get("risk_free", 0.05)
    if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not 0 <= rate <= 0.10:
        rate = 0.05
    visit = raw.get("last_visit")
    visit = visit if isinstance(visit, str) and _DATE.match(visit) else None
    return Portfolio(
        shares=shares,
        cost={t: c for t, c in _numbers(raw.get("cost") or {}, "purchase price").items() if t in shares},
        risk_free=float(rate),
        last_visit=visit,
        last_prices=_numbers(raw.get("last_prices") or {}, "saved price") if visit else {},
    )


# ── Share links: tickers and percentages only ────────────────────────────────
def share_params(current_weights):
    return {"t": ",".join(current_weights),
            "w": ",".join(f"{w * 100:.1f}" for w in current_weights.values())}


def weights_from_params(params):
    """Weights from a share link. Also reads links made by the old app, which
    carried dollar amounts in `a`. Returns {} if there is nothing usable."""
    tickers = [t.strip().upper() for t in params.get("t", "").split(",")]
    tickers = [t for t in tickers if _TICKER.match(t)]
    tickers = list(dict.fromkeys(tickers))[:MAX_HOLDINGS]
    if not tickers:
        return {}
    raw = params.get("w") or params.get("a") or ""
    try:
        sizes = [float(x) for x in raw.split(",")]
    except ValueError:
        sizes = []
    if len(sizes) != len(tickers) or not all(math.isfinite(s) and s >= 0 for s in sizes) or not sum(sizes):
        sizes = [1.0] * len(tickers)
    total = sum(sizes)
    return {t: s / total for t, s in zip(tickers, sizes) if s > 0}
