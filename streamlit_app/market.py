"""Cached access to the price database for the pages."""
import datetime
import sqlite3
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from data import helpers
from metrics import history
from scripts.symbols import load_mutual_funds
from streamlit_app import data_access

STALE_DAYS = 7      # a ticker this far behind the newest date has stopped trading
TTL = 3600


@st.cache_resource(ttl=TTL, show_spinner="Checking price data…")
def ensure_database():
    status = data_access.sync()
    if status == "downloaded":
        st.cache_data.clear()
        _load.clear()
    return status


@dataclass(frozen=True)
class Listing:
    name: str
    sector: str | None      # None for funds
    last_date: str


# cache_resource hands back the same object. cache_data would copy all of it on
# every call, and the pickers ask for hundreds of names. Treat it as read-only.
@st.cache_resource(ttl=TTL, show_spinner=False)
def _load():
    conn = sqlite3.connect(helpers.DB_PATH)
    last = dict(conn.execute("SELECT ticker, MAX(date) FROM daily_prices GROUP BY ticker"))
    names = dict(conn.execute("SELECT ticker, name FROM tickers_meta"))
    conn.close()
    sp500 = pd.read_csv("tickers/constituents.csv").set_index("Symbol")
    listings = {}
    for t in sorted(last):
        known = t in sp500.index
        name = sp500.at[t, "Security"] if known else (names.get(t) or t)
        listings[t] = Listing(name, sp500.at[t, "GICS Sector"] if known else None, str(last[t])[:10])
    return max(x.last_date for x in listings.values()), listings


def latest_date():
    return _load()[0]


def listings():
    return _load()[1]


def tradable():
    """Tickers with current prices."""
    cutoff = datetime.date.fromisoformat(latest_date()) - datetime.timedelta(days=STALE_DAYS)
    return [t for t, x in listings().items() if x.last_date >= cutoff.isoformat()]


def name(ticker):
    return listings()[ticker].name if ticker in listings() else ticker


def label(ticker):
    """What the pickers show. The sector is there so typing one filters the list."""
    x = listings()[ticker]
    kind = x.sector or ("mutual fund" if ticker in _mutual_funds() else "fund")
    return f"{ticker}, {x.name} ({kind})"


@st.cache_resource(show_spinner=False)
def _mutual_funds():
    return load_mutual_funds()


@st.cache_data(ttl=TTL, show_spinner=False)
def window(tickers, period, latest):
    """(closes, limited_by) for one period. `latest` is part of the cache key."""
    df = helpers.get_price_data(sorted({*tickers, "SPY"}),
                                str(history.fetch_start(latest, period).date()), latest)
    w = history.price_window(df, period)
    return history.wide_closes(w.prices), w.limited_by


@st.cache_data(ttl=TTL, show_spinner=False)
def prices_on(tickers, date):
    """{ticker: close} on one date, or the last close in the week before it."""
    if not tickers:
        return {}
    start = (datetime.date.fromisoformat(date) - datetime.timedelta(days=STALE_DAYS)).isoformat()
    df = helpers.get_price_data(sorted(tickers), start, date)
    return df.groupby("ticker")["close"].last().astype(float).to_dict()


def prices_now(tickers):
    """Latest closes for the tickers that still trade."""
    return prices_on(tuple(sorted(set(tickers) & set(tradable()))), latest_date())
