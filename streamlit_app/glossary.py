"""Every term the app uses, explained. Pure data, no Streamlit imports.

Entries with a `metric` take their formula from metric_catalog, so the Glossary
and the Workbench can't disagree. A test checks that every metric has an entry.
"""
from dataclasses import dataclass

from streamlit_app import metric_catalog as mc


@dataclass(frozen=True)
class Term:
    name: str
    text: str
    example: str = ""
    metric: str = ""        # key in metric_catalog

    @property
    def formula(self):
        return mc.BY_KEY[self.metric].formula if self.metric else ""


SECTIONS = {
    "Basics": [
        Term("Stock (equity)",
             "A share of ownership in a company. If the company does well, the price tends to rise. "
             "If it does poorly, the price tends to fall.",
             "One share of Apple (AAPL) makes you a part-owner of Apple Inc."),
        Term("Portfolio",
             "Everything you hold, looked at together. Spreading money across many investments means "
             "no single one decides the result.",
             "Shares in AAPL, MSFT and AMZN together are a portfolio of three holdings."),
        Term("ETF (exchange-traded fund)",
             "One investment that holds many others, like a ready-made basket. It trades on an exchange "
             "all day, just like a stock.",
             "SPY is an ETF that holds the companies in the S&P 500."),
        Term("Mutual fund",
             "Also a basket of investments, but it has one price a day, set after the market closes. "
             "The app covers nine index mutual funds from Fidelity and Vanguard.",
             "FXAIX tracks the S&P 500, as SPY does, but is priced once a day."),
        Term("S&P 500",
             "An index of about 500 of the largest US public companies. It is the most common measure of how the "
             "US stock market is doing."),
        Term("Benchmark (SPY)",
             "What your portfolio is compared with. This app always uses SPY, the S&P 500 ETF. Earning "
             "less than SPY means the plain index would have done better.",
             "If SPY returned 25% and your portfolio returned 18%, you trailed the benchmark by 7 percentage points."),
        Term("Weight",
             "A holding's share of the portfolio's total value. The weights always add up to 100%.",
             "$2,000 of XOM in a $10,000 portfolio is a 20% weight."),
        Term("Equal weighting",
             "Splitting the money evenly across every holding. It makes no guess about which will do best. "
             "The Equal weights button in the Workbench does this to your mix.",
             "Five holdings at equal weights are 20% each."),
        Term("Custom weighting",
             "Any split that isn't equal. Your weights come from the shares you own and today's prices, so "
             "every metric describes your real portfolio. The Workbench sliders let you try others.",
             "With $6,000 of QQQ and $2,000 of XOM, QQQ has three times the weight."),
        Term("Adjusted price",
             "A past price corrected for splits and dividends. All history here uses adjusted prices, so returns "
             "include dividends as if they were reinvested.",
             "After a 10-for-1 split, a past price of $1,000 is shown as $100, so the split doesn't look like a crash."),
        Term("GICS sector",
             "The Global Industry Classification Standard sorts companies into 11 sectors by what they do. "
             "Type a sector's name in any stock picker to see only its companies.",
             "Apple is in Information Technology, JPMorgan in Financials, ExxonMobil in Energy."),
    ],
    "Return": [
        Term("Return",
             "How much an investment gained or lost, as a percentage. A daily return is one day's change.",
             "A stock that goes from $100 to $110 has returned 10%."),
        Term("Total return",
             "The gain or loss over the whole period, from the first day to the last.",
             "$10,000 that becomes $14,000 is a total return of 40%.", "total_return"),
        Term("Cumulative return",
             "Total return drawn day by day, so you can see how it built up. In the charts, the pink line is "
             "your portfolio and the grey line is SPY.",
             "A line at 50% means $1,000 invested at the start is worth $1,500 on that day."),
        Term("CAGR",
             "Compound annual growth rate. The steady yearly rate that would give the same total return. It lets you "
             "compare periods of different lengths.",
             "A 61% total return over five years is a CAGR of 10%.", "cagr"),
        Term("Relative return",
             "Your cumulative return minus SPY's. Above zero means you are ahead of the market since the start."),
        Term("Alpha (Jensen)",
             "The yearly return left after allowing for how much market risk was taken. Positive alpha means the "
             "portfolio earned more than its beta alone would explain.",
             "With a 5% risk-free rate, a market return of 10% and a beta of 1.2, you'd expect 11%. Earning 13% is an alpha of 2%.",
             "alpha"),
        Term("Up capture",
             "On days the market rose, the average share of that rise you got.",
             "110% means that when SPY gained 1%, you gained 1.1% on average.", "up_capture"),
        Term("Down capture",
             "On days the market fell, the average share of that fall you took. Lower is better.",
             "80% means that when SPY lost 1%, you lost 0.8% on average.", "down_capture"),
        Term("Win rate",
             "The share of trading days that ended higher. It ignores size, so a high win rate can still lose money.",
             "53% means a little over half of all days were up.", "win_rate"),
    ],
    "Risk": [
        Term("Volatility",
             "How widely returns swing around their average, measured as the standard deviation of daily returns "
             "and scaled to a year.",
             "With 15% volatility, a year's return would land within 15 percentage points of the average about two "
             "times in three, if returns followed a normal distribution.", "volatility"),
        Term("Rolling volatility",
             "Volatility over a moving window, 63 trading days (about three months) unless you change it. It shows when "
             "the portfolio was calm and when it wasn't, which one overall number hides."),
        Term("Risk-free rate",
             "What you could earn with almost no risk, usually the yield on short-term US Treasury bills. Several "
             "metrics count only the return above it. You can change it in Calculation settings.",
             "If Treasury bills pay 5% and your portfolio earned 4%, the risk wasn't rewarded."),
        Term("Max drawdown",
             "The largest fall from a high point to the low that followed. It is the worst loss you would have sat "
             "through.",
             "−30% means the portfolio was at one point 30% below its earlier high.", "max_drawdown"),
        Term("Underwater (drawdown) chart",
             "How far the portfolio was below its last high on each day. Depth is how bad the fall got. Width is how "
             "long recovery took.",
             "A dip to −20% that takes a year to return to zero is a year spent below the old high."),
        Term("Value at risk (VaR)",
             "A cutoff for bad days. At the 5% level, about 5 days in every 100 were worse than this number. It comes "
             "from past returns only.",
             "A 5% VaR of −2% means about one day in twenty lost more than 2%.", "var"),
        Term("Expected shortfall (CVaR)",
             "The average loss on the days at or beyond the VaR cutoff. It says how bad the bad days were, not "
             "just where they start.",
             "With a VaR of −2%, a CVaR of −3% means those worst days lost 3% on average.", "cvar"),
        Term("Beta",
             "How much the portfolio tends to move when the market moves. 1 matches the market, above 1 "
             "exaggerates it, below 1 softens it, and below 0 tends to move the other way.",
             "A beta of 1.5 suggests a fall of about 15% when the market falls 10%.", "beta"),
        Term("Rolling beta",
             "Beta over a moving window. A portfolio can average 1.0 while swinging between 0.7 and 1.3."),
        Term("R² with SPY",
             "How much of the portfolio's daily movement the market explains, from 0 to 1.",
             "0.90 means 90% of the variation in your daily returns moved with SPY.", "r_squared"),
        Term("Tracking error",
             "How far your returns typically stray from the benchmark's in a year. Near zero behaves like an index fund.",
             "", "tracking_error"),
        Term("Skew",
             "Whether extreme days lean toward losses or gains. Negative skew means the biggest surprises were "
             "losses.", "", "skew"),
        Term("Excess kurtosis",
             "How often extreme days happen compared with a normal distribution, which scores 0. High values are "
             "called fat tails, and mean a normal distribution understates the risk.", "", "kurtosis"),
        Term("Risk contribution",
             "Each holding's share of the portfolio's variance. It depends on its weight, its volatility and how it "
             "moves with everything else.",
             "A holding can be 16% of your money and 34% of your risk."),
    ],
    "Risk-adjusted return": [
        Term("Sharpe ratio",
             "Return above the risk-free rate for each unit of volatility. Above 1 is generally considered good and "
             "above 2 exceptional. The range shown with it is approximate: about 95% likely to contain the true figure, "
             "given how little history there is.",
             "Earning 15% with a 5% risk-free rate and 10% volatility is a Sharpe ratio of 1.", "sharpe"),
        Term("Rolling Sharpe ratio",
             "The Sharpe ratio over a moving window. It jumps around a lot over short windows, so look at the "
             "overall level more than any single peak."),
        Term("Sortino ratio",
             "Like Sharpe, but only days below the risk-free rate count as risk. Big gains aren't held against you.",
             "A stock that often jumps but rarely falls hard scores better on Sortino than on Sharpe.", "sortino"),
        Term("Calmar ratio",
             "CAGR divided by the size of the max drawdown. It asks whether the growth was worth the worst fall.",
             "12% a year with a −24% max drawdown is a Calmar ratio of 0.5.", "calmar"),
        Term("Information ratio",
             "Return above SPY for each unit of tracking error. It shows whether being different from the market paid "
             "off, and how reliably.", "", "information"),
    ],
    "Diversification": [
        Term("Diversification",
             "Spreading money across investments that don't all move together, so one bad day doesn't sink everything.",
             "Ten unrelated holdings are safer than ten that all do the same thing."),
        Term("Correlation matrix",
             "How closely each pair of holdings moves together. 1 means in step, 0 means independently, and below 0 "
             "means they tend to move in opposite directions.",
             "Two large tech stocks often sit well above 0.5. Gold and stocks are often near 0."),
        Term("Average correlation",
             "The correlation of every pair of holdings, averaged with more weight on the larger ones. Lower means "
             "better spread.", "", "average_correlation"),
        Term("Effective positions",
             "How many equal-sized holdings your money is spread across in practice. It looks at size only, not at "
             "whether the holdings move together.",
             "Ten holdings with 80% in one behave like about 1.5.", "effective_positions"),
        Term("Diversification score",
             "This app's own score from 0 to 100. It combines how independently the holdings move with how evenly the "
             "money is spread. It is not an industry standard.",
             "Tech stocks score low together because they move together. Bonds or gold usually raise the score.",
             "diversification"),
    ],
    "Optimizer and forecasts": [
        Term("Efficient frontier",
             "The edge of what was possible with your holdings: the best past return at each level of volatility. The "
             "chart draws 1,200 random mixes, and the best ones sit toward the upper left. It describes the past, not "
             "the future."),
        Term("Max Sharpe and Min volatility",
             "Two mixes of your own holdings found with hindsight: the one with the best Sharpe ratio, and the one with "
             "the lowest volatility. What worked best in the past often doesn't in the future."),
        Term("Fixed weights and share counts",
             "The Optimizer assumes the weights are kept constant by regular rebalancing. Everything else follows "
             "a fixed number of shares, so winners grow into a bigger part of the portfolio. That is why the two give "
             "slightly different figures."),
        Term("Monte Carlo simulation",
             "A thousand possible futures, built from random daily returns with your mix's past volatility. Average "
             "growth is 6% a year unless you change it. The result is a range, not a prediction.",
             "\"65% reached $50,000\" means 650 of the 1,000 simulations got there."),
        Term("Normal distribution",
             "The bell curve. Simulating with it is standard, but real markets have more extreme days than it expects."),
        Term("Resampled past days",
             "The other way to simulate: draw real past days at random. It keeps the extreme days that a "
             "normal distribution misses, but only the kinds of days your period contains."),
        Term("Percentile",
             "The point that a given share of results fall below. The median is the 50th percentile.",
             "At the 10th percentile, 1 simulation in 10 did worse."),
    ],
}


def for_metric(key):
    """The name of the entry that explains a metric."""
    return next(t.name for terms in SECTIONS.values() for t in terms if t.metric == key)


def search(text="", section=None):
    """{section: [terms]} matching every word typed, leaving out empty sections.
    A match in a term's name beats matches elsewhere."""
    words = text.casefold().split()
    pool = {s: terms for s, terms in SECTIONS.items() if section in (None, s)}

    def pick(read):
        found = {s: [t for t in terms if all(w in read(t).casefold() for w in words)] for s, terms in pool.items()}
        return {s: terms for s, terms in found.items() if terms}
    return pick(lambda t: t.name) or pick(lambda t: f"{t.name} {t.text}")
