"""Distributions: ridgelines (one profile per row) and jittered strips with a median bar."""

from __future__ import annotations

from collections.abc import Sequence

import matplotlib.pyplot as plt
import numpy as np


def ridgeline(ax: plt.Axes, x: np.ndarray, rows: Sequence[Sequence[tuple]], *, height: float = 0.82,
              step: bool = False, baseline: str | None = "#E6E6E6", baseline_lw: float = 0.3,
              y0: Sequence[float] | None = None) -> list[float]:
    """One filled profile per row, rows top to bottom at y = 0, -1, -2, ... (or at `y0`). Each row is a list
    of layers (values, color, alpha), drawn in order from the row's baseline; the row is scaled to its own
    maximum over all layers, so a profile shows shape, not size. Nothing is smoothed. Returns the baselines."""
    x = np.asarray(x, dtype=float)
    bases = list(y0) if y0 is not None else [-float(i) for i in range(len(rows))]
    for base, layers in zip(bases, rows):
        top = max((np.nanmax(v) if len(v) else 0) for v, _, _ in layers) if layers else 0
        if baseline:
            ax.axhline(base, color=baseline, lw=baseline_lw, zorder=0)
        for values, color, alpha in layers:
            v = np.asarray(values, dtype=float)
            h = height * v / top if top else v * 0
            ax.fill_between(x, base, base + h, color=color, alpha=alpha, lw=0, step="mid" if step else None,
                            zorder=1.5)
    return bases


def strip_median(ax: plt.Axes, groups: Sequence[np.ndarray], positions: Sequence[float] | None = None, *,
                 color: str = "#8F8F8F", median_color: str = "#C8402A", size: float = 4, alpha: float = 0.6,
                 jitter: float = 0.18, width: float = 0.56, median_lw: float = 1.4, seed: int = 1,
                 min_n: int = 1) -> list[float]:
    """Each group as a strip of dots, spread sideways by a seeded (reproducible) jitter that carries no data,
    with a bar at its median when the group has at least min_n values. Empty groups draw nothing. Returns the
    medians (NaN for empty groups and groups below min_n)."""
    rng = np.random.default_rng(seed)
    positions = list(positions) if positions is not None else list(range(len(groups)))
    meds = []
    for p, v in zip(positions, groups):
        v = np.asarray(v, dtype=float)
        v = v[np.isfinite(v)]
        if not len(v):
            meds.append(float("nan"))
            continue
        ax.scatter(p + rng.uniform(-jitter, jitter, len(v)), v, s=size, color=color, alpha=alpha, lw=0, zorder=2)
        if len(v) < min_n:
            meds.append(float("nan"))
            continue
        m = float(np.median(v))
        ax.plot([p - width / 2, p + width / 2], [m, m], color=median_color, lw=median_lw, zorder=3,
                solid_capstyle="butt")
        meds.append(m)
    return meds
