import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import numpy as np
import pandas as pd
import pytest

from streamlit_app import metric_catalog as mc

CHARTS = {"grow", "relative", "scatter", "histogram", "volatility",
          "drawdown", "beta", "sharpe", "correlation"}


@pytest.fixture
def ctx():
    rng = np.random.default_rng(1)
    dates = pd.date_range("2025-01-01", periods=252, freq="B")
    m = pd.Series(rng.normal(0.0004, 0.01, 252), dates)
    a = m + rng.normal(0, 0.005, 252)
    b = pd.Series(rng.normal(0.0003, 0.008, 252), dates)
    both = pd.DataFrame({"A": a, "B": b})
    return mc.Context(both.mean(axis=1), m, 10_000, {"A": 0.5, "B": 0.5}, both.corr())


def test_every_metric_evaluates(ctx):
    results = mc.evaluate_all(ctx)
    assert len(results) == len(mc.METRICS) == 22
    for r in results.values():
        assert np.isfinite(r.value), r.metric.key
        assert r.text and r.reading and r.explanation and r.metric.formula
        assert "nan" not in (r.text + r.explanation).lower()
        assert (r.spy is not None) == r.metric.has_spy


def test_entries_are_consistent():
    assert len(mc.BY_KEY) == len(mc.METRICS)
    assert {m.chart for m in mc.METRICS} <= CHARTS
    assert {m.group for m in mc.METRICS} == set(mc.CARDS)
    for group, key in mc.CARDS.items():
        assert mc.BY_KEY[key].group == group


def test_dollar_amounts_use_the_portfolio_value(ctx):
    r = mc.evaluate(mc.BY_KEY["volatility"], ctx)
    assert "$10,000" in r.explanation
    assert mc.usd(r.value * 10_000) in r.explanation


def test_one_holding_reports_missing_correlation(ctx):
    alone = mc.Context(ctx.r, ctx.m, 1.0, {"A": 1.0}, ctx.corr)
    r = mc.evaluate(mc.BY_KEY["average_correlation"], alone)
    assert (r.text, r.reading) == ("\u2014", "Not enough data")


def test_formatting():
    assert mc.pct(-0.193) == "\u221219.3%"
    assert mc.pct(-0.0001) == "0.0%"
    assert mc.num(-0.001) == "0.00"
    assert mc.bands((2, "hi"), (1, "mid"), otherwise="low")(1.5) == "mid"
