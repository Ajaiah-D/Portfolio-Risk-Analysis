"""Charts for the Holdings pages. Pink is always the visitor's own portfolio or
mix, grey is always the market, and lines are named at their ends."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
import plotly.graph_objects as go

PINK = "#fc88e5"
GREY = "#8c8c94"
SAVED = "#a8659a"           # the saved mix, while a changed one is on screen
_CLEAR = "rgba(0,0,0,0)"
_LABEL_GAP = 17             # pixels between line-end names


@dataclass(frozen=True)
class Line:
    name: str
    values: pd.Series
    color: str = PINK
    width: float = 3
    dash: str = "solid"
    fill: bool = False


def you(values, **kw):
    return Line("You", values, **kw)


def saved(values):
    return Line("Saved mix", values, SAVED, 1.8, "dash")


def market(values, name="SPY"):
    return Line(name, values, GREY, 1.5)


def _base(height, right=92, bottom=40):
    return dict(height=height, margin=dict(l=56, r=right, t=8, b=bottom), showlegend=False,
                paper_bgcolor=_CLEAR, plot_bgcolor=_CLEAR,
                yaxis=dict(nticks=5, zeroline=False, automargin=False))


def _spread(ends, scale):
    """Pixel shifts that keep line-end names from overlapping."""
    order = sorted(range(len(ends)), key=lambda i: ends[i])
    at = [ends[i] * scale for i in order]
    placed = list(at)
    for i in range(1, len(placed)):
        placed[i] = max(placed[i], placed[i - 1] + _LABEL_GAP)
    middle = (sum(placed) - sum(at)) / len(at)
    return {i: placed[k] - at[k] - middle for k, i in enumerate(order)}


def lines(series, fmt, height=340, zero=False):
    """Line chart over time or years. `fmt` is a d3 number format."""
    dates = isinstance(series[0].values.index, pd.DatetimeIndex)
    fig = go.Figure()
    for s in reversed(series):          # the first one is drawn on top
        fig.add_trace(go.Scatter(
            x=s.values.index, y=s.values, name=s.name, mode="lines",
            line=dict(color=s.color, width=s.width, dash=s.dash),
            fill="tozeroy" if s.fill else None, fillcolor="rgba(252,136,229,.16)" if s.fill else None,
            hovertemplate=f"%{{y:{fmt}}}"))
    low = min(s.values.min() for s in series)
    high = max(s.values.max() for s in series)
    if zero:
        low, high = min(low, 0), max(high, 0)
    span = (high - low) or 1
    shift = _spread([s.values.iloc[-1] for s in series], (height - 48) / (span * 1.1))
    for i, s in enumerate(series):
        fig.add_annotation(x=1, xref="paper", y=s.values.iloc[-1], showarrow=False, xanchor="left",
                           text=f"<b>{s.name}</b>" if i == 0 else s.name, xshift=8, yshift=shift[i])
    layout = _base(height)
    layout["yaxis"] |= dict(tickformat=fmt, range=[low - span * .05, high + span * .05])
    if dates:
        index = series[0].values.index
        long = (index[-1] - index[0]).days > 120
        layout["xaxis"] = dict(showgrid=False, nticks=6, tickangle=0, hoverformat="%b %-d, %Y",
                               tickformat="%b<br>%Y" if long else "%b %-d")
    fig.update_layout(hovermode="x unified", **layout)
    return fig


def scatter(r, m, beta):
    """Each day's return against SPY's, with the line whose slope is beta."""
    edge = float(np.quantile(np.abs(np.concatenate([r, m])), .995))
    alpha = float(r.mean() - beta * m.mean())
    fig = go.Figure(go.Scatter(
        x=m, y=r, mode="markers", marker=dict(color=GREY, size=5, opacity=.45),
        text=[f"{d:%b} {d.day}, {d.year}" for d in r.index],
        hovertemplate="%{text}<br>You %{y:.2%}<br>SPY %{x:.2%}<extra></extra>"))
    x = np.array([-edge, edge])
    fig.add_trace(go.Scatter(x=x, y=alpha + beta * x, mode="lines", hoverinfo="skip",
                             line=dict(color=PINK, width=4)))
    layout = _base(380, right=8, bottom=48)
    layout["yaxis"] |= dict(title="You", tickformat=".1%", range=[-edge, edge])
    layout["margin"]["l"] = 72
    fig.update_layout(xaxis=dict(title="SPY", tickformat=".1%", range=[-edge, edge], showgrid=False, nticks=6), **layout)
    return fig


def histogram(r, cutoff):
    """Daily returns, with the days at or below `cutoff` in pink and a normal curve."""
    limit = float(np.clip(np.abs(r).max(), .01, .06))
    edges = np.linspace(-limit, limit, 49)
    counts, _ = np.histogram(np.clip(r, -limit, limit), edges)
    mid, width = (edges[:-1] + edges[1:]) / 2, edges[1] - edges[0]
    fig = go.Figure(go.Bar(
        x=mid, y=counts, width=width * .88, marker=dict(color=[PINK if x <= cutoff else GREY for x in mid]),
        hovertemplate="About %{x:.1%}: %{y} days<extra></extra>"))
    sd = float(r.std())
    if sd > 0:
        normal = len(r) * width * np.exp(-((mid - r.mean()) ** 2) / 2 / sd ** 2) / sd / np.sqrt(2 * np.pi)
        fig.add_trace(go.Scatter(x=mid, y=normal, mode="lines", hoverinfo="skip",
                                 line=dict(color=SAVED, width=2.5)))
    layout = _base(340, right=8)
    layout["yaxis"] |= dict(title="Days")
    layout["margin"]["l"] = 64
    fig.update_layout(xaxis=dict(tickformat=".0%", showgrid=False), **layout)
    return fig


def name_positions(points, near=.07):
    """Which side of each point its name goes, so close points don't overlap.
    In a tight group the highest point is named above and the rest beside or below."""
    scaled = ((points - points.min()) / (points.max() - points.min()).replace(0, 1)).to_numpy()
    out = {}
    for i in np.argsort(-points["ret"].to_numpy(), kind="stable"):
        close = [j for j in range(len(scaled)) if j != i and np.abs(scaled[i] - scaled[j]).max() < near]
        sides = ("top center", "middle right", "middle left", "bottom center") if close else ("middle right",)
        taken = {out.get(j) for j in close}
        out[i] = next((s for s in sides if s not in taken), "middle right")
    return [out[i] for i in range(len(scaled))]


def frontier(o):
    """Random mixes shaded by Sharpe ratio, with the ones that matter named."""
    s = o.cloud["sharpe"].fillna(o.cloud["sharpe"].min())
    strength = (s - s.min()) / ((s.max() - s.min()) or 1)
    fig = go.Figure(go.Scatter(
        x=o.cloud["vol"], y=o.cloud["ret"], mode="markers", customdata=o.cloud["sharpe"],
        marker=dict(color=PINK, size=6, opacity=.1 + .8 * strength),
        hovertemplate="Return %{y:.1%}<br>Volatility %{x:.1%}<br>Sharpe %{customdata:.2f}<extra>Random mix</extra>"))
    fig.add_trace(go.Scatter(
        x=o.assets["vol"], y=o.assets["ret"], mode="markers+text", text=o.assets.index,
        textposition=name_positions(o.assets), marker=dict(color=GREY, size=8),
        hovertemplate="Return %{y:.1%}<br>Volatility %{x:.1%}<extra>%{text}</extra>"))
    for name, p, symbol, away in (("Yours", o.current, "star", (-96, -24)), ("Max Sharpe", o.max_sharpe, "triangle-up", (-52, -30)),
                                  ("Min volatility", o.min_vol, "square", (-52, 30))):
        fig.add_trace(go.Scatter(
            x=[p["vol"]], y=[p["ret"]], mode="markers",
            marker=dict(symbol=symbol, size=17, color="#131315", line=dict(color="#ffffff", width=2)),
            hovertemplate=f"Return %{{y:.1%}}<br>Volatility %{{x:.1%}}<br>Sharpe {p['sharpe']:.2f}<extra>{name}</extra>"))
        fig.add_annotation(x=p["vol"], y=p["ret"], text=f"<b>{name}</b>", ax=away[0], ay=away[1],
                           arrowwidth=1, arrowcolor=GREY)
    layout = _base(460, right=48, bottom=48)
    layout["yaxis"] |= dict(title="Return a year", tickformat=".0%")
    layout["margin"]["l"] = 72
    # Room on the right for the name of the most volatile holding.
    left, far = min(o.cloud["vol"].min(), o.assets["vol"].min()), max(o.cloud["vol"].max(), o.assets["vol"].max())
    fig.update_layout(xaxis=dict(title="Volatility", tickformat=".0%", showgrid=False,
                                 range=[max(left - (far - left) * .15, 0), far + (far - left) * .15]), **layout)
    return fig


def fan(bands, goal):
    """Simulated values: the middle half, the middle 80%, the median and the goal."""
    x = bands.index
    fig = go.Figure()
    for low, high, name, shade in ((10, 90, "10th to 90th percentile", .16), (25, 75, "25th to 75th percentile", .28)):
        fig.add_trace(go.Scatter(x=x, y=bands[low], mode="lines", line=dict(width=0), hovertemplate="%{y:$,.0f}",
                                 name=f"{low}th percentile"))
        fig.add_trace(go.Scatter(x=x, y=bands[high], mode="lines", line=dict(width=0), fill="tonexty",
                                 fillcolor=f"rgba(252,136,229,{shade})", hovertemplate="%{y:$,.0f}",
                                 name=f"{high}th percentile"))
    fig.add_trace(go.Scatter(x=x, y=bands[50], mode="lines", line=dict(color=PINK, width=3),
                             hovertemplate="%{y:$,.0f}", name="Median"))
    fig.add_hline(y=goal, line=dict(color=GREY, width=1.5))
    top = max(bands[90].max(), goal) * 1.05
    height, low = 380, min(bands[10].min(), goal) * .95
    ends = [bands[50].iloc[-1], goal]
    shift = _spread(ends, (height - 56) / ((top - low) or 1))
    for i, name in enumerate(("<b>Median</b>", "Goal")):
        fig.add_annotation(x=1, xref="paper", y=ends[i], text=name, showarrow=False, xanchor="left",
                           xshift=8, yshift=shift[i])
    layout = _base(height, bottom=48)
    layout["yaxis"] |= dict(tickformat="$~s", range=[low, top])
    fig.update_layout(hovermode="x unified", xaxis=dict(title="Years from now", showgrid=False, hoverformat=".1f"), **layout)
    return fig
