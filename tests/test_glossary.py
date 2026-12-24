import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from streamlit_app import analysis, glossary
from streamlit_app import metric_catalog as mc

TERMS = [t for terms in glossary.SECTIONS.values() for t in terms]

# Every entry the first version of the app had.
ORIGINAL = """Stock|Portfolio|ETF|S&P 500|Benchmark (SPY)|Return|Equal weighting|Custom weighting|Volatility|
Risk-free rate|Max drawdown|Value at risk|CVaR|Underwater|Rolling volatility|Sharpe ratio|Sortino ratio|Beta|
Rolling beta|Cumulative return|Efficient frontier|Max Sharpe|Monte Carlo|Correlation matrix|Diversification|
Diversification score|Effective positions|GICS sector""".replace("\n", "").split("|")


def test_no_original_entry_was_lost():
    assert len(ORIGINAL) == 28
    names = " | ".join(t.name for t in TERMS)
    assert [n for n in ORIGINAL if n not in names] == []


def test_every_metric_has_one_entry_with_its_formula():
    assert sorted(t.metric for t in TERMS if t.metric) == sorted(mc.BY_KEY)
    for m in mc.METRICS:
        assert glossary.for_metric(m.key)
    assert all(t.formula for t in TERMS if t.metric)


def test_names_are_unique():
    assert len({t.name for t in TERMS}) == len(TERMS)


def test_search():
    assert [t.name for t in glossary.search("sharpe")["Risk-adjusted return"]] == ["Sharpe ratio", "Rolling Sharpe ratio"]
    assert glossary.search("treasury") == {"Risk": [t for t in TERMS if t.name == "Risk-free rate"]}
    assert glossary.search("zzz") == {}
    assert list(glossary.search(section="Return")) == ["Return"]
    assert glossary.search() == glossary.SECTIONS


def test_numbers_in_the_text_match_the_code():
    text = " ".join(t.text for t in TERMS)
    assert f"{analysis.CLOUD:,} random mixes" in text
    assert analysis.PATHS == 1000 and "A thousand possible futures" in text
