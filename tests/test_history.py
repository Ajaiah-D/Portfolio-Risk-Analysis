import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd
import pytest

from metrics import history


def long_prices(starts, end="2026-06-30"):
    rows = []
    for ticker, start in starts.items():
        for i, d in enumerate(pd.date_range(start, end, freq="B")):
            rows.append({"date": d, "ticker": ticker, "close": 100.0 + i})
    return pd.DataFrame(rows)


def test_one_year_starts_exactly_one_year_back():
    df = long_prices({"SPY": "2024-01-01", "AAA": "2024-01-01"})
    w = history.price_window(df, "1Y")
    assert w.start == pd.Timestamp("2025-06-30")
    assert w.end == pd.Timestamp("2026-06-30")
    assert w.limited_by == ()


def test_base_day_is_the_last_close_before_a_weekend():
    # Three months before 30 June 2025 is Sunday 30 March, so the base is Friday 28 March.
    df = long_prices({"SPY": "2024-01-01"}, end="2025-06-30")
    assert history.price_window(df, "3M").start == pd.Timestamp("2025-03-28")


def test_short_history_moves_the_start_and_names_the_ticker():
    df = long_prices({"SPY": "2020-01-01", "AAA": "2020-01-01", "NEW": "2025-02-03"})
    w = history.price_window(df, "5Y")
    assert w.start == pd.Timestamp("2025-02-03")
    assert w.limited_by == ("NEW",)
    assert w.prices["date"].min() == w.start


def test_fetch_start_covers_the_base_day():
    df = long_prices({"SPY": "2024-01-01"}, end="2025-06-30")
    assert history.fetch_start(df["date"].max(), "3M") <= history.price_window(df, "3M").start


def test_value_series_uses_share_counts():
    closes = pd.DataFrame({"A": [10.0, 11.0], "B": [20.0, 18.0]},
                          index=pd.to_datetime(["2026-01-01", "2026-01-02"]))
    v = history.value_series(closes, {"A": 3, "B": 2})
    assert v.tolist() == [70.0, 69.0]
    assert history.value_returns(v).tolist() == pytest.approx([-1 / 70])
