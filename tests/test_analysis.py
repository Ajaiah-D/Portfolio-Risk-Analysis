"""The Workbench's calculations, against small hand-worked cases."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import numpy as np
import pandas as pd
import pytest

from metrics import core
from streamlit_app import analysis
from streamlit_app import metric_catalog as mc


def closes(n=400, seed=1, **vols):
    rng = np.random.default_rng(seed)
    cols = {t: 100 * np.cumprod(1 + rng.normal(.0004, v, n)) for t, v in vols.items()}
    return pd.DataFrame(cols, index=pd.bdate_range("2025-01-01", periods=n))


C = closes(A=.01, B=.02, SPY=.009)


def test_context_follows_share_counts():
    c = analysis.context(C, {"A": 2, "B": 1}, .05, .05)
    v = C["A"] * 2 + C["B"]
    assert c.value == pytest.approx(v.iloc[-1])
    assert core.total_return(c.r) == pytest.approx(v.iloc[-1] / v.iloc[0] - 1)
    assert all(np.isfinite(r.value) for r in mc.evaluate_all(c).values())


def test_largest_drawdowns():
    v = pd.Series([100, 90, 95, 101, 80, 85.], index=pd.bdate_range("2026-01-01", periods=6))
    first, second = analysis.largest_drawdowns(v)
    assert first.depth == pytest.approx(80 / 101 - 1) and first.recovered is None
    assert second.depth == pytest.approx(-.10)
    assert (second.peak, second.low, second.recovered) == (v.index[0], v.index[1], v.index[3])


def test_no_drawdowns_when_it_only_rises():
    assert analysis.largest_drawdowns(pd.Series([1, 2, 3.], index=pd.bdate_range("2026-01-01", periods=3))) == []


def test_drawdown_curve_bottoms_at_the_metric():
    r = C["A"].pct_change().dropna()
    assert analysis.drawdown(C["A"]).min() == pytest.approx(core.max_drawdown(r))


def test_a_first_day_loss_counts_as_a_drawdown():
    r = pd.Series([-.10, .05, .02], index=pd.bdate_range("2026-01-01", periods=3))
    curve = analysis.drawdown(analysis.growth_of_one(r))
    assert curve.min() == pytest.approx(-.10) == core.max_drawdown(r)


def test_rolling_ends_on_the_plain_metric():
    r, m = C["A"].pct_change().dropna(), C["SPY"].pct_change().dropna()
    assert analysis.rolling_volatility(r, 63).iloc[-1] == pytest.approx(core.annualized_volatility(r[-63:]))
    assert analysis.rolling_sharpe(r, 63, .05).iloc[-1] == pytest.approx(core.sharpe_ratio(r[-63:], .05))
    assert analysis.rolling_beta(r, m, 63).iloc[-1] == pytest.approx(core.beta(r[-63:], m[-63:]))


def test_monthly_returns_multiply_to_the_total():
    t = analysis.monthly_returns(C["A"])
    assert np.nanprod(1 + t.to_numpy()) == pytest.approx(C["A"].iloc[-1] / C["A"].iloc[0])


def test_asset_table_includes_spy_once():
    t = analysis.asset_table(C, {"A": .5, "SPY": .5}, .05, .05)
    assert list(t.index) == ["A", "SPY"]
    assert t.loc["SPY", "Beta"] == pytest.approx(1)


def test_optimizer_never_does_worse_than_the_current_mix():
    o = analysis.optimize_mix(C, {"A": .5, "B": .5}, .05)
    assert o.max_sharpe["sharpe"] >= o.current["sharpe"] - 1e-6
    assert o.min_vol["vol"] <= o.current["vol"] + 1e-6
    assert sum(o.max_sharpe["weights"].values()) == pytest.approx(1)
    assert len(o.cloud) == analysis.CLOUD


@pytest.mark.parametrize("method", analysis.METHODS)
def test_simulation_centres_on_the_chosen_growth(method):
    r = C["A"].pct_change().dropna()
    s = analysis.simulate(r, 1000, 5, method, growth=.06)
    assert s.bands.iloc[0].tolist() == [1000] * 5
    assert s.final.mean() == pytest.approx(1000 * 1.06 ** 5, rel=.05)
    assert s.bands.iloc[-1].is_monotonic_increasing
    assert s.chance(0) == 1 and s.chance(1e12) == 0


def test_simulation_can_use_past_growth():
    r = pd.Series([.001, .001, .001])
    assert analysis.simulate(r, 100, 1, analysis.METHODS[0], None).final[0] == pytest.approx(100 * 1.001 ** 252)


def test_verdict():
    r = pd.Series([.01, -.005] * 50)
    flat = pd.DataFrame({"A": [1.0]}, index=["A"])
    up = mc.Context(r, r / 2, 1, {"A": 1}, flat)
    assert analysis.verdict(up) == "This mix beat the market, with higher volatility."
    assert analysis.verdict(mc.Context(r, r, 1, {"A": 1}, flat)) == "This mix matched the market."


def test_sectors_group_funds():
    assert analysis.sectors({"A": .2, "B": .5, "C": .3}, {"A": "Energy", "B": None, "C": None}) == \
        [("Funds", .8), ("Energy", .2)]
