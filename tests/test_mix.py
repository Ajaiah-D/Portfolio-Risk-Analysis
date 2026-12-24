"""Trying changes on a copy of the portfolio."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
import streamlit

from streamlit_app import mix
from streamlit_app import portfolio as pf

PRICES = {"A": 10.0, "B": 20.0, "C": 5.0}


@pytest.fixture(autouse=True)
def state(monkeypatch):
    ss = {}
    monkeypatch.setattr(streamlit, "session_state", ss)
    return ss


def start(shares=None):
    p = pf.Portfolio(shares or {"A": 10.0, "B": 5.0})
    mix.open(p, PRICES)
    return p


def test_starts_as_the_saved_mix():
    start()
    assert mix.get() == {"A": 10, "B": 5} and not mix.changed()


def test_changing_a_weight_keeps_the_total_and_the_original():
    p = start()
    mix.set_weight("A", .8, PRICES)
    assert pf.weights(mix.get(), PRICES)["A"] == pytest.approx(.8)
    assert pf.total_value(mix.get(), PRICES) == pytest.approx(200)
    assert mix.changed() and p.shares == {"A": 10, "B": 5}


def test_undo_and_start_over():
    start()
    mix.set_weight("A", .8, PRICES)
    mix.set_weight("C", .05, PRICES)
    mix.undo()
    assert "C" not in mix.get() and mix.changed()
    mix.reset()
    assert not mix.changed() and not mix.can_undo()


def test_the_last_holding_cannot_be_removed():
    start({"A": 1.0})
    mix.set_weight("A", 0, PRICES)
    assert mix.get() == {"A": 1.0}


def test_reopening_keeps_changes_until_the_portfolio_itself_changes():
    p = start()
    mix.set_weight("A", .8, PRICES)
    mix.open(p, PRICES)
    assert mix.changed()
    mix.open(pf.Portfolio({"A": 1.0}), PRICES)
    assert mix.get() == {"A": 1.0} and not mix.changed()


def test_saving_keeps_holdings_without_prices():
    p = start({"A": 10.0, "ZZZ": 3.0})
    assert mix.get() == {"A": 10}
    mix.set_weight("B", .5, PRICES)
    assert mix.to_save(p) == {"A": 5.0, "B": 2.5, "ZZZ": 3.0}


def test_a_shared_mix_without_a_portfolio():
    mix.propose_weights(None, {"A": .5, "B": .5}, PRICES)
    mix.open(None, PRICES)
    assert pf.total_value(mix.get(), PRICES) == pytest.approx(pf.TEMPLATE_VALUE)
    assert mix.changed() and mix.base() == {}


def test_a_dropped_ticker_does_not_shrink_the_mix():
    p = pf.Portfolio({"A": 10.0, "B": 5.0})
    mix.propose_weights(p, {"A": .5, "GONE": .5}, PRICES)
    assert pf.total_value(mix.get(), PRICES) == pytest.approx(200)
