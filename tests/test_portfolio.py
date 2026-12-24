import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest

from streamlit_app import portfolio as pf

PRICES = {"A": 10.0, "B": 20.0, "C": 50.0}


def test_value_and_weights_skip_uncovered_holdings():
    shares = {"A": 10, "B": 5, "ZZZ": 3}
    assert pf.total_value(shares, PRICES) == 200
    assert pf.weights(shares, PRICES) == {"A": 0.5, "B": 0.5}
    assert pf.not_covered(shares, PRICES) == ["ZZZ"]


def test_weights_to_shares_round_trip():
    shares = pf.shares_for({"A": 0.25, "C": 0.75}, 1000, PRICES)
    assert shares == {"A": 25.0, "C": 15.0}
    assert pf.weights(shares, PRICES) == pytest.approx({"A": 0.25, "C": 0.75})


def test_shift_scales_the_others():
    out = pf.shift_weight({"A": 0.5, "B": 0.3, "C": 0.2}, "A", 0.2)
    assert out == pytest.approx({"A": 0.2, "B": 0.48, "C": 0.32})
    assert list(out) == ["A", "B", "C"]


def test_shift_adds_and_removes():
    assert pf.shift_weight({"A": 0.5, "B": 0.5}, "C", 0.1) == pytest.approx({"A": .45, "B": .45, "C": .1})
    assert pf.shift_weight({"A": 0.5, "B": 0.5}, "A", 0) == {"B": 1.0}


def test_only_holding_stays_at_everything():
    assert pf.shift_weight({"A": 1.0}, "A", 0.3) == {"A": 1.0}


def test_split_is_flagged_and_dividend_drift_is_not():
    assert pf.split_suspects({"A": 1000, "B": 101, "C": 5}, {"A": 100, "B": 100, "C": 50}) \
        == {"A": 10.0, "C": 0.1}


def test_save_and_load_round_trip():
    p = pf.Portfolio({"A": 1.5}, {"A": 9.0}, 0.04, "2026-12-22", {"A": 10.0})
    assert pf.loads(pf.dumps(p)) == p


@pytest.mark.parametrize("text", [
    "", "nonsense", "[]", "{}", None,
    json.dumps({"version": 99, "shares": {"A": 1}}),
    json.dumps({"version": 1, "shares": {}}),
    json.dumps({"version": 1, "shares": {"<script>": 1}}),
    json.dumps({"version": 1, "shares": {"A": -1}}),
    json.dumps({"version": 1, "shares": {"A": True}}),
    '{"version": 1, "shares": {"A": NaN}}',
    json.dumps({"version": 1, "shares": {f"T{i}": 1 for i in range(26)}}),
])
def test_bad_files_are_refused(text):
    with pytest.raises(pf.PortfolioError):
        pf.loads(text)


def test_share_link_has_no_amounts():
    params = pf.share_params({"A": 0.6, "B": 0.4})
    assert params == {"t": "A,B", "w": "60.0,40.0"}
    assert pf.weights_from_params(params) == pytest.approx({"A": 0.6, "B": 0.4})


def test_old_links_still_open():
    assert pf.weights_from_params({"t": "A,B", "a": "3000,1000"}) == {"A": 0.75, "B": 0.25}
    assert pf.weights_from_params({"t": "A,B", "v": "25000"}) == {"A": 0.5, "B": 0.5}


def test_broken_links_do_not_crash():
    assert pf.weights_from_params({}) == {}
    assert pf.weights_from_params({"t": "<b>"}) == {}
    assert pf.weights_from_params({"t": "A,B", "w": "x,1"}) == {"A": 0.5, "B": 0.5}


# ── Visits, splits and starting points ───────────────────────────────────────
def test_stamp_records_prices_for_held_tickers_only():
    p = pf.Portfolio(shares={"AAPL": 2.0}, cost={"AAPL": 90.0}, risk_free=0.04)
    s = pf.stamp(p, "2026-10-13", {"AAPL": 100.0, "SPY": 500.0})
    assert (s.last_visit, s.last_prices) == ("2026-10-13", {"AAPL": 100.0})
    assert (s.shares, s.cost, s.risk_free) == (p.shares, p.cost, 0.04)
    assert p.last_visit is None                      # the original is unchanged


def test_likely_split():
    assert pf.likely_split(9.97) == (10.0, "10-for-1")
    assert pf.likely_split(1.497) == (1.5, "3-for-2")
    assert pf.likely_split(1.25) == (1.25, "5-for-4")
    # dividends paid since then push the ratio off a whole number
    assert pf.likely_split(10.2) == (10.0, "10-for-1")
    ratio, label = pf.likely_split(0.1002)
    assert ratio == pytest.approx(0.1) and label == "1-for-10"


def test_with_shares_keeps_only_costs_still_held():
    p = pf.Portfolio(shares={"AAPL": 1.0, "KO": 1.0}, cost={"AAPL": 90.0, "KO": 50.0})
    assert pf.with_shares(p, {"KO": 3.0}).cost == {"KO": 50.0}


def test_templates_are_complete_mixes():
    for name, (_, mix) in pf.TEMPLATES.items():
        assert sum(mix.values()) == pytest.approx(1), name
