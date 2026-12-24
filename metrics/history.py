"""Turning stored closes into exact periods and share-based portfolio values.

Pure functions, no Streamlit imports.
"""
from dataclasses import dataclass

import pandas as pd

PERIOD_MONTHS = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12, "3Y": 36, "5Y": 60, "10Y": 120}


@dataclass(frozen=True)
class PriceWindow:
    prices: pd.DataFrame        # long format, same columns as the input
    start: pd.Timestamp         # the base day: returns begin the day after
    end: pd.Timestamp
    limited_by: tuple           # tickers whose history starts too late, () if none


def period_start(end, label):
    """The calendar day a period of this length begins, counted back from `end`."""
    return pd.Timestamp(end) - pd.DateOffset(months=PERIOD_MONTHS[label])


def fetch_start(end, label):
    """Query start: a few days early so a base price exists before a weekend or holiday."""
    return period_start(end, label) - pd.Timedelta(days=10)


def price_window(price_df, label, benchmark="SPY"):
    """Trim long-format prices to exactly one period.

    The first row kept is the last close on or before the period start, so the
    first return belongs to the first day inside the period. If a ticker has
    less history, the window begins at that ticker's first price instead, for
    everything, and `limited_by` names the tickers responsible.
    """
    end = price_df["date"].max()
    wanted = period_start(end, label)
    bench_dates = price_df.loc[price_df["ticker"] == benchmark, "date"]
    before = bench_dates[bench_dates <= wanted]
    base = before.max() if len(before) else wanted

    first = price_df.groupby("ticker")["date"].min()
    late = first[first > base]
    start = late.max() if len(late) else base
    limited_by = tuple(sorted(late[late == start].index)) if len(late) else ()
    kept = price_df[price_df["date"] >= start].reset_index(drop=True)
    return PriceWindow(kept, start, end, limited_by)


def wide_closes(price_df):
    """Dates down, tickers across, gaps filled from the previous close."""
    return price_df.pivot(index="date", columns="ticker", values="close").sort_index().ffill()


def value_series(closes, shares):
    """Daily value of fixed share counts."""
    held = [t for t in shares if t in closes.columns]
    return closes[held].mul(pd.Series(shares)[held], axis=1).sum(axis=1, min_count=len(held))


def value_returns(values):
    return values.pct_change(fill_method=None).dropna()
