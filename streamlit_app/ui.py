"""Look and wording shared by the Holdings pages.

Colours come from the text colour Streamlit's active theme sets, so light and
dark both work without knowing which is on. Our own HTML goes through st.html,
which leaves dollar signs alone.
"""
import html

import plotly.graph_objects as go
import streamlit as st

PINK = "#fc88e5"
GREY = "#8c8c94"

_CSS = """
<style>
:root:root {
  --accent: #fc88e5; --accent-dim: rgba(252,136,229,.16);
  --mute: color-mix(in srgb, currentColor 64%, transparent);
  --line: color-mix(in srgb, currentColor 14%, transparent);
  --up: #0b7a4b; --down: #c02643;
}
@supports (color: light-dark(#000, #fff)) {
  :root:root { --up: light-dark(#0b7a4b, #4fd19a); --down: light-dark(#c02643, #ff8093); }
}
.block-container.block-container { max-width: none; padding: 3.5rem clamp(16px, 2.2vw, 48px) 3rem; }
.hd { font-variant-numeric: tabular-nums; line-height: 1.5; }
.hd p, .hd h1, .hd h2 { margin: 0; padding: 0; }
.hd .m { color: var(--mute); font-size: 14px; }
.hd .up { color: var(--up); } .hd .down { color: var(--down); }
.hd h1.val { font-size: clamp(40px, 5vw, 60px); line-height: 1.05; letter-spacing: -.03em; font-weight: 600; margin: 4px 0 8px; }
.hd h1.say { font-size: clamp(32px, 4.4vw, 52px); line-height: 1.12; letter-spacing: -.03em; font-weight: 600; margin: 20px 0 10px; }
.hd h2 { font-size: 18px; font-weight: 600; line-height: 1.4; }
.hd .lead { font-size: 18px; max-width: 80ch; }
.brand { font-size: 20px; font-weight: 700; letter-spacing: -.02em; margin-right: 12px; }
.st-key-nav { border-bottom: 1px solid var(--line); margin-bottom: 8px; }
.nums { display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); border-block: 1px solid var(--line); margin: 4px 0 16px; }
.nums div { padding: 16px; } .nums div + div { border-left: 1px solid var(--line); } .nums div:first-child { padding-left: 0; }
.nums b { display: block; font-size: 28px; font-weight: 600; line-height: 1.25; letter-spacing: -.02em; }
.note { padding: 12px 0; border-top: 1px solid var(--line); } .note > b { display: block; }
.hd table { width: 100%; border-collapse: collapse; border: 0; margin: 0; }
.hd th, .hd td { padding: 10px 8px; border: 0; border-bottom: 1px solid var(--line); text-align: right; white-space: nowrap; }
.hd th { color: var(--mute); font-weight: 500; font-size: 14px; }
.hd th:first-child, .hd td:first-child { text-align: left; padding-left: 0; white-space: normal; }
.bar { display: grid; grid-template-columns: 60px minmax(0,1fr) 84px; gap: 12px; align-items: center; padding: 6px 0; }
.bar > span:last-child { text-align: right; }
.tr { position: relative; height: 16px; } .tr i { position: absolute; top: 0; bottom: 0; border-radius: 1px; }
/* White on pink, or pink on white, is too faint to read. Streamlit has no
   setting for either, so these two rules name its buttons by their role. */
button[kind="primary"], button[kind="primaryFormSubmit"] { color: #131315 !important; font-weight: 600; }
button[role="radio"][aria-checked="true"] { background: var(--accent) !important; color: #131315 !important; }
.hero-title.hero-title span, .gcard-tag.gcard-tag { color: inherit; }
@media (max-width: 760px) {
  .nums { grid-template-columns: repeat(2, minmax(0,1fr)); }
  .nums div:nth-child(3) { border-left: 0; padding-left: 0; }
  .nums div:nth-child(n+3) { border-top: 1px solid var(--line); }
  .nums b { font-size: 24px; } .hd .o { display: none; }
}
</style>
"""


def inject_css():
    st.html(_CSS)


def show(markup):
    st.html(f'<div class="hd">{markup}</div>')


def heading(title, note=""):
    show(f"<h2>{html.escape(title)}</h2>" + (f'<p class="m">{html.escape(note)}</p>' if note else ""))


def usd(v, signed=False):
    sign = "−" if round(v) < 0 else "+" if signed and round(v) > 0 else ""
    return f"{sign}${abs(v):,.0f}"


def pct(v, digits=1):
    text = f"{abs(v) * 100:.{digits}f}%"
    return f"−{text}" if v < 0 and float(text[:-1]) else text


def count(n):
    """A share count: up to four decimals, more only for tiny fractions."""
    text = f"{n:,.4f}" if n >= 0.0001 else f"{n:.8f}"
    return text.rstrip("0").rstrip(".")


def move(v, text):
    """A gain or loss: arrow plus colour, so colour is never the only signal."""
    if float(f"{v:.6f}") == 0:
        return text
    return f'<span class="{"up" if v > 0 else "down"}">{"▲" if v > 0 else "▼"} {text}</span>'


def numbers_html(items):
    """items: (label, value, note)."""
    return '<div class="nums">' + "".join(
        f'<div><span class="m">{html.escape(a)}</span><b>{html.escape(b)}</b>'
        f'<span class="m">{html.escape(c)}</span></div>' for a, b, c in items) + "</div>"


def holdings_html(rows, names):
    body = "".join(
        f'<tr><td><b>{html.escape(r.ticker)}</b> <span class="m o">{html.escape(names[r.ticker])}</span></td>'
        f'<td class="o">{count(r.shares)}</td><td>{usd(r.value)}</td><td>{pct(r.weight, 0)}</td>'
        f'<td class="o">{pct(r.risk, 0)}</td><td>{move(r.day, pct(abs(r.day)))}</td></tr>' for r in rows)
    return ('<table><thead><tr><th>Holding</th><th class="o">Shares</th><th>Value</th><th>Weight</th>'
            f'<th class="o">Risk</th><th>Today</th></tr></thead><tbody>{body}</tbody></table>')


def changes_html(changes):
    biggest = max((abs(x) for _, x in changes), default=0) or 1
    out = ""
    for t, x in changes:
        w = abs(x) / biggest * 50
        out += (f'<div class="bar"><b>{html.escape(t)}</b><div class="tr"><i style="left:{50 - w if x < 0 else 50:.2f}%;'
                f'width:{w:.2f}%;background:var(--{"down" if x < 0 else "up"})"></i></div>'
                f"<span>{usd(x, signed=True)}</span></div>")
    return out


def value_chart(mine, spy):
    """Portfolio value against the same starting money in SPY, named at the line ends."""
    fig = go.Figure()
    for name, s, color, width in (("Same in SPY", spy, GREY, 1.5), ("You", mine, PINK, 3)):
        fig.add_trace(go.Scatter(x=s.index, y=s, name=name, mode="lines",
                                 line=dict(color=color, width=width),
                                 hovertemplate="%{y:$,.0f}"))
    span = max(mine.max(), spy.max()) - min(mine.min(), spy.min())
    gap = (mine.iloc[-1] - spy.iloc[-1]) / span if span else 0
    apart = 9 if abs(gap) < .07 else 0      # nudge labels that would overlap
    for name, s, way in (("<b>You</b>", mine, 1 if gap >= 0 else -1), ("Same in SPY", spy, -1 if gap >= 0 else 1)):
        fig.add_annotation(x=1, xref="paper", y=s.iloc[-1], text=name, showarrow=False,
                           xanchor="left", xshift=8, yshift=apart * way)
    long = (mine.index[-1] - mine.index[0]).days > 120
    fig.update_layout(
        height=360, margin=dict(l=56, r=92, t=8, b=40), showlegend=False, hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, nticks=6, tickangle=0, tickformat="%b<br>%Y" if long else "%b %-d",
                   hoverformat="%b %-d, %Y"),
        yaxis=dict(tickformat="$,.0f", nticks=5, zeroline=False, automargin=False),
    )
    return fig
