"""Small multiples: one panel per facet, the same x scale, lines broken at gaps."""

from __future__ import annotations

import math
from collections.abc import Sequence

import matplotlib.pyplot as plt
import numpy as np
import polars as pl

from lienzo import pack, style


def break_gaps(x: np.ndarray, y: np.ndarray, max_step: float = 1) -> tuple[np.ndarray, np.ndarray]:
    """Insert NaN wherever consecutive x differ by more than max_step, and at the pack's split year, so a line never
    bridges a gap nor the break of a split time axis."""
    from lienzo.kinds.axes import BREAK
    order = np.argsort(x)
    x, y = np.asarray(x, dtype=float)[order], np.asarray(y, dtype=float)[order]
    gap = np.diff(x) > max_step
    if BREAK is not None:
        gap |= (x[:-1] < BREAK) & (x[1:] > BREAK)
    cut = np.where(gap)[0] + 1
    return np.insert(x, cut, np.nan), np.insert(y, cut, np.nan)


def small_multiples(fig: plt.Figure, data: pl.DataFrame, facet: str, x: str, y: str, *, ncols: int = 4,
                    facets: Sequence | None = None, facet_labels: dict | None = None, sharey: bool = True,
                    color: str | None = None, max_step: float = 1, xlim: tuple | None = None,
                    ylabel: str | None = None) -> list[plt.Axes]:
    """One line per facet in a grid of panels. Points without a neighbour within max_step are drawn as dots,
    so isolated observations stay visible. Returns the axes used, in facet order."""
    facets = list(facets) if facets is not None else sorted(data[facet].unique().to_list())
    nrows = math.ceil(len(facets) / ncols)
    axes = fig.subplots(nrows, ncols, sharex=True, sharey=sharey, squeeze=False).ravel()
    color = color or style.SEQUENTIAL[4]
    for ax, f in zip(axes, facets):
        sub = data.filter(pl.col(facet) == f)
        xs, ys = break_gaps(sub[x].to_numpy(), sub[y].to_numpy(), max_step)
        ax.plot(xs, ys, color=color)
        lone = np.isfinite(xs) & ~np.isfinite(np.r_[np.nan, xs[:-1]]) & ~np.isfinite(np.r_[xs[1:], np.nan])
        ax.plot(xs[lone], ys[lone], "o", ms=1.5, color=color)
        ax.set_title(facet_labels.get(f, f) if facet_labels else f, loc="left", fontsize=6, pad=2)
        ax.grid(axis="y", color="#E0E0E0", lw=0.4)
        if xlim:
            ax.set_xlim(*xlim)
    for ax in axes[len(facets):]:
        ax.set_visible(False)
    if ylabel:
        for ax in axes[::ncols]:
            ax.set_ylabel(ylabel)
    return list(axes[:len(facets)])


def aggregate_series(ax: plt.Axes, x, y, *, line: bool = True) -> None:
    """An aggregate series (e.g. «All crops», the world) in its own panel, by the engine standard (the pack's base profile,
    «Aggregate emphasis»): a stronger fill (AGGREGATE_FILL) under a data-ink line of data weight. Its panel has the
    size of its members' panels; nothing is emphasised by width or size."""
    cs = pack.base_profile()  # the pack's base profile
    ax.fill_between(x, 0, y, color=cs.AGGREGATE_FILL, lw=0, zorder=1)
    if line:
        ax.plot(x, y, color=cs.DATA_INK, lw=cs.LW["data"], zorder=4)


def member_series(ax: plt.Axes, x, y, aggregate=None, *, fill: bool = True) -> None:
    """A member of an aggregate (e.g. one crop group): the light fill (COVERAGE_FILL) under a data-ink line, with
    the aggregate repeated as a dashed reference in AGGREGATE_REF when given. `fill=False`: the line alone, over a band
    (the siblings' range) the fill would merge with."""
    from lienzo.kinds import signature
    cs = pack.base_profile()  # the pack's base profile
    if fill:
        ax.fill_between(x, 0, y, color=signature.coverage_fill(), lw=0, zorder=1)
    if aggregate is not None:
        ax.plot(x, aggregate, color=cs.AGGREGATE_REF, lw=cs.LW["data"], ls=cs.AGGREGATE_REF_LS, zorder=3)
    ax.plot(x, y, color=cs.DATA_INK, lw=cs.LW["data"], zorder=4)
