"""Numbers on the Home page, checked against small hand-worked cases."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import numpy as np
import pandas as pd
import pytest

from metrics import core
from streamlit_app import insights, overview


def closes(**cols):
    n = len(next(iter(cols.values())))
    return pd.DataFrame(cols, index=pd.bdate_range("2026-01-01", periods=n), dtype=float)


def test_value_day_change_and_weights():
    c = closes(A=[10, 11, 12], B=[100, 100, 90], SPY=[50, 50, 55])
    o = overview.build(c, {"A": 10, "B": 1})
    assert o.value == 210
    assert o.day_change == pytest.approx(210 - 210)
    assert [r.ticker for r in o.rows] == ["A", "B"]          # largest first
    assert o.rows[0].weight == pytest.approx(120 / 210)
    assert o.rows[1].day == pytest.approx(-0.10)


def test_same_money_in_spy_starts_level():
    c = closes(A=[10, 11, 12, 13], SPY=[50, 60, 55, 70])
    mine, spy = overview.compare(c, {"A": 5}, c.index[1])
    assert mine.iloc[0] == spy.iloc[0] == 55
    assert spy.iloc[-1] == pytest.approx(55 * 70 / 60)


def test_numbers_match_the_metrics_engine():
    c = closes(A=[10, 9, 12, 11], SPY=[50, 51, 49, 52])
    o = overview.build(c, {"A": 1})
    r = c["A"].pct_change().dropna()
    assert o.ret == pytest.approx(0.1)
    assert o.vol == pytest.approx(core.annualized_volatility(r))
    assert o.drawdown == pytest.approx(core.max_drawdown(r))
    assert o.spy_ret == pytest.approx(0.04)


def test_changes_are_dollars_per_holding():
    old, new = {"A": 10.0, "B": 5.0}, {"A": 12.0, "B": 4.0}
    assert overview.changes({"A": 3, "B": 10}, old, new) == [("A", 6.0), ("B", -10.0)]


def test_a_holding_without_an_earlier_price_is_left_out_of_changes():
    assert overview.changes({"A": 1, "NEW": 1}, {"A": 1.0}, {"A": 2.0, "NEW": 5.0}) == [("A", 1.0)]


def test_risk_shares_add_to_one_and_favour_the_volatile_holding():
    rng = np.random.default_rng(1)
    r = pd.DataFrame({"CALM": rng.normal(0, .005, 250), "WILD": rng.normal(0, .03, 250)})
    s = core.risk_contributions(r, {"CALM": .5, "WILD": .5})
    assert sum(s.values()) == pytest.approx(1)
    assert s["WILD"] > .9


def test_risk_shares_when_nothing_moves():
    r = pd.DataFrame({"A": [0.0, 0.0, 0.0]})
    assert core.risk_contributions(r, {"A": 1.0}) == {"A": 1.0}


def test_findings_flag_risk_bigger_than_size():
    rng = np.random.default_rng(2)
    n = 253
    c = pd.DataFrame({
        "CALM": 100 * np.cumprod(1 + rng.normal(0, .004, n)),
        "WILD": 100 * np.cumprod(1 + rng.normal(0, .03, n)),
        "SPY": 100 * np.cumprod(1 + rng.normal(0, .01, n)),
    }, index=pd.bdate_range("2025-10-01", periods=n))
    found = overview.findings(c, {"CALM": 1, "WILD": 1}, {})
    assert found[0].title == "WILD carries more risk than its size"
    assert len(found) <= 3


def test_one_holding_works():
    c = closes(A=[10, 11, 12], SPY=[50, 50, 55])
    o = overview.build(c, {"A": 1})
    assert o.rows[0].risk == pytest.approx(1)
    overview.findings(c, {"A": 1}, {})


def test_funds_are_not_called_a_sector():
    """Funds share a bucket only because their sector is unknown."""
    rng = np.random.default_rng(3)
    r = pd.DataFrame(rng.normal(0, .01, (60, 3)), columns=["VTI", "GLD", "JNJ"],
                     index=pd.bdate_range("2026-01-01", periods=60))
    out = insights.generate_insights(
        corr=r.corr(), weights_map={"VTI": .4, "GLD": .4, "JNJ": .2},
        sector_map={"JNJ": "Health Care"}, returns_wide=r, port_r=r.mean(axis=1),
        bench_r=r["VTI"], port_metrics={}, div_score=80)
    assert not [i for i in out if i["tag"] == "Sector"]
