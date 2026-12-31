"""Small shared helpers: fiscal years, deterministic chart output."""
from __future__ import annotations

import pandas as pd


def fiscal_year(dates: pd.Series) -> pd.Series:
    """Federal fiscal year: October to September, named for the year it ends in."""
    dates = pd.to_datetime(dates.astype(str).str[:10], format="%Y-%m-%d")
    return (dates.dt.year + (dates.dt.month >= 10).astype(int)).astype("Int64")


def save_chart(fig, path) -> None:
    """Fixed size, no timestamps or version strings, so a rebuild gives the same file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, metadata={"Software": None})


def leader(ax, start, end, color="#777777", linewidth=0.8) -> None:
    """A straight line from a note to the point it is about, in data coordinates.

    Two points, drawn as any plotted line is, with square ends, and without
    moving the axes' limits. Use this and not `annotate(arrowprops=...)`.
    Matplotlib builds an annotation's line as a curve whose control point lies
    on the line, and the renderer turns it into a polyline with an extra middle
    point and rounded joins. The pixels of that line depend on the last bits of
    its coordinates, so two machines draw it differently: the two charts that
    used it were the two that differed in the first continuous-integration run.
    A two-point line has no such point (tests/test_charts.py).
    """
    xlim, ylim = ax.get_xlim(), ax.get_ylim()
    ax.plot([start[0], end[0]], [start[1], end[1]], color=color, linewidth=linewidth,
            solid_capstyle="butt", scalex=False, scaley=False)
    ax.set_xlim(xlim)
    ax.set_ylim(ylim)
