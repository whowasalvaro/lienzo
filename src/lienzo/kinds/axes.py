"""Axis helpers shared by every kind: year axes, log axes with round ticks, recessive spines."""

from __future__ import annotations

from collections.abc import Sequence

import matplotlib.pyplot as plt
import numpy as np

from lienzo.kinds import signature


def year_axis(ax: plt.Axes, start: int, end: int, ticks: Sequence[int] | None = None, step: int = 50,
              pad: float = 0.5, labels: bool = True) -> None:
    """X axis over the years start..end (cells centred on whole years), ticks on round years."""
    ax.set_xlim(start - pad, end + pad)
    ticks = list(ticks) if ticks is not None else list(range(int(np.ceil(start / step) * step), end + 1, step))
    ax.set_xticks(ticks)
    if not labels:
        ax.tick_params(axis="x", labelbottom=False)


def log_axis(ax: plt.Axes, lo: float, hi: float, candidates: Sequence[float], axis: str = "y",
             pad: float = 0.04) -> list[float]:
    """Log scale between lo and hi (padded by a share of the log range), major ticks at the candidates inside it,
    labelled plainly (no powers of ten), no minor labels. Returns the ticks used."""
    l0, l1 = np.log10(lo), np.log10(hi)
    d = (l1 - l0) * pad
    lim = (10 ** (l0 - d), 10 ** (l1 + d))
    ticks = [t for t in candidates if lim[0] <= t <= lim[1]]
    fmt = plt.FuncFormatter(lambda v, _: tick_text(v))
    if axis == "y":
        ax.set_yscale("log")
        ax.set_ylim(*lim)
        ax.set_yticks(ticks)
        ax.yaxis.set_major_formatter(fmt)
        ax.yaxis.set_minor_formatter(plt.NullFormatter())
    else:
        ax.set_xscale("log")
        ax.set_xlim(*lim)
        ax.set_xticks(ticks)
        ax.xaxis.set_major_formatter(fmt)
        ax.xaxis.set_minor_formatter(plt.NullFormatter())
    return ticks


def tick_text(v: float, spec: str = "g", suffix: str = "") -> str:
    """A number as a tick label writes it: the format `spec`, the typographic minus (U+2212) that matplotlib's own
    ticks use, and an optional suffix. One minus sign in every figure."""
    return f"{v:{spec}}".replace("-", "\u2212") + suffix


def hide(ax: plt.Axes, *sides: str) -> None:
    """Hide spines (and their ticks) on the given sides: left, right, top, bottom."""
    for s in sides:
        ax.spines[s].set_visible(False)
        if s in ("left", "right"):
            ax.tick_params(axis="y", which="both", **{s: False, f"label{s}": False})
        else:
            ax.tick_params(axis="x", which="both", **{s: False, f"label{s}": False})


def equal_columns(fig: plt.Figure, axes, pad_pt: float = 5.0) -> None:
    """Give a grid of panels (rows x columns of axes) equal columns with equal gaps between them, each gap as wide as
    the widest y labels of any column but the first: a constrained layout gives each column the gap its own labels
    need. Call it last; it lays the figure out and fixes the positions."""
    axes = np.asarray(axes, dtype=object)
    fig.get_layout_engine().execute(fig)
    r = fig.canvas.get_renderer()
    left = [max(ax.get_window_extent(r).x0 - ax.get_tightbbox(r).x0 for ax in col) for col in axes.T[1:]]
    pos = [[ax.get_position() for ax in row] for row in axes]
    x0, x1 = min(p[0].x0 for p in pos), max(p[-1].x1 for p in pos)
    gap = (max(left) + pad_pt * fig.dpi / 72) / fig.bbox.width
    n = axes.shape[1]
    w = (x1 - x0 - gap * (n - 1)) / n
    fig.set_layout_engine("none")
    for row, ps in zip(axes, pos):
        for k, (ax, p) in enumerate(zip(row, ps)):
            ax.set_position([x0 + k * (w + gap), p.y0, w, p.height])


def hgrid(ax: plt.Axes, color: str = "#E8E8E8", lw: float = 0.35) -> None:
    """Light horizontal grid behind the data."""
    ax.grid(axis="y", color=color, lw=lw)
    ax.set_axisbelow(True)


# --- One time axis --------------------------------------------------------------------------------------------------
# Ticks every `step` years with the last year at the end. A pack may split every time axis at one year (its
# `pack.yaml`, `time_axis: {split: <first year after the seam>, span: [first, last]}`): the years before it and from it
# are two segments of one axis, apart by a blank break with a «/» at each inner end; the later segment may carry a
# wash and a bar (`signature`). The break is a width on paper in proportion to its panel: GAP_REL of the panel's
# width, kept within GAP_MM, the same rule for every figure, converted to the axis's drawn years from the panel's
# width (`panel_mm`). The later years may also be compressed to a share of the drawn years. Nothing is resampled: only
# the x coordinate of the later years moves. Two ways in: data already drawn at compress(x) or split(x) (a linear
# axis, used by images), or data drawn in plain years (time_axis then sets a split scale). Without a split (the
# default) none of this is drawn, and a time axis without a span takes the pack's `span` or the data's.
_TIME = dict(signature.pack.META.get("time_axis") or {})
SPLIT: int | None = _TIME.get("split")                     # the first year after the seam, or None (no split)
SPAN: tuple[int, int] | None = tuple(_TIME["span"]) if _TIME.get("span") else None   # the default span, or None
BREAK: float | None = SPLIT - 0.5 if SPLIT is not None else None
GAP_REL = 0.015          # the break as a share of its panel's width on paper...
GAP_MM = (1.4, 2.0)      # ... within these bounds (mm): no narrow panel crowds its «/ /», no wide one gapes
USABLE = 0.92            # share of a gridspec cell the constrained layout leaves to the plot (labels take the rest)


def _span(y0: int | None, y1: int | None) -> tuple[int, int]:
    if y0 is not None and y1 is not None:
        return y0, y1
    if SPAN is None:
        raise ValueError("give the axis's span (y0, y1): the pack sets no default span (time_axis.span)")
    return (SPAN[0] if y0 is None else y0), (SPAN[1] if y1 is None else y1)


def _crosses(y0: int, y1: int) -> bool:
    return SPLIT is not None and y0 <= SPLIT <= y1


def panel_mm(ax: plt.Axes) -> float:
    """The panel's width on paper (mm), from its gridspec cell before the layout runs: the cell's share of the
    subplot area, times the figure width and USABLE. Panels of one column (shared x) get the same width."""
    fig, sp = ax.figure, ax.figure.subplotpars
    frac = ax.get_position(original=True).width / (sp.right - sp.left)
    return frac * fig.get_figwidth() * 25.4 * USABLE


def gap_mm(ax: plt.Axes) -> float:
    """The break's width on paper for this panel."""
    return float(np.clip(GAP_REL * panel_mm(ax), *GAP_MM))


def compress_factor(y0: int | None = None, y1: int | None = None, share: float = 0.15) -> float:
    """The scale of the later years when compressed to `share` of the drawn years (1 without a split)."""
    y0, y1 = _span(y0, y1)
    if BREAK is None:
        return 1.0
    l1, l2 = BREAK - (y0 - 0.5), (y1 + 0.5) - BREAK
    return share * l1 / (l2 * (1 - share))


def _k(y0: int, y1: int, compressed: bool, share: float) -> float:
    return compress_factor(y0, y1, share) if compressed else 1.0


def gap_width(y0: int | None = None, y1: int | None = None, *, ax: plt.Axes, compressed: bool = True,
              share: float = 0.15) -> float:
    """The break's width in the drawn years of `ax`'s axis: gap_mm(ax) of the panel's width, from the span before the
    split and the span after it as drawn. Zero when the axis does not cross the split (or there is none)."""
    y0, y1 = _span(y0, y1)
    if not _crosses(y0, y1):
        return 0.0
    drawn = (BREAK - (y0 - 0.5)) + ((y1 + 0.5) - BREAK) * _k(y0, y1, compressed, share)
    f = gap_mm(ax) / panel_mm(ax)
    return f * drawn / (1 - f)


def split(x, y0: int | None = None, y1: int | None = None, *, ax: plt.Axes, compressed: bool = False,
          share: float = 0.15):
    """X on the split time axis of `ax`: years before the split unchanged; the later ones moved past the break (and
    scaled when compressed). Without a split, x as it is."""
    y0, y1 = _span(y0, y1)
    x = np.asarray(x, dtype=float)
    if BREAK is None:
        return x
    k, g = _k(y0, y1, compressed, share), gap_width(y0, y1, ax=ax, compressed=compressed, share=share)
    return np.where(x <= BREAK, x, BREAK + g + (x - BREAK) * k)


def cut_at_split(x, *ys) -> tuple:
    """Plain years `x` and the series on them (last axis = years) with a NaN between the last year before the split
    and the first one after it, so no line or fill is drawn across the break: the first segment ends at its last
    year, the second starts at its first. Unchanged without a split or when `x` does not cross it. Call it before
    `split` / `compress`."""
    x = np.asarray(x, dtype=float)
    ys = [np.asarray(y, dtype=float) for y in ys]
    k = 0 if BREAK is None else int(np.searchsorted(x, BREAK))
    if 0 < k < len(x) and np.isfinite(x[k - 1:k + 1]).all():
        x, ys = np.insert(x, k, np.nan), [np.insert(y, k, np.nan, axis=-1) for y in ys]
    return (x, *ys)


def compress(x, y0: int | None = None, y1: int | None = None, share: float = 0.15, *, ax: plt.Axes):
    """X on the compressed, split time axis of `ax` (years before the split unchanged; the later ones past the
    break, scaled)."""
    return split(x, y0, y1, ax=ax, compressed=True, share=share)


def post_start(y0: int | None = None, y1: int | None = None, *, ax: plt.Axes, compressed: bool = True,
               share: float = 0.15) -> float:
    """Where the split year's cell starts on `ax`'s split axis drawn at split /compress coordinates."""
    y0, y1 = _span(y0, y1)
    if BREAK is None:
        raise ValueError("post_start: the pack sets no split year (time_axis.split)")
    return BREAK + gap_width(y0, y1, ax=ax, compressed=compressed, share=share)


def _unsplit(u, y0, y1, compressed, share, ax):
    k, g = _k(y0, y1, compressed, share), gap_width(y0, y1, ax=ax, compressed=compressed, share=share)
    u = np.asarray(u, dtype=float)
    return np.where(u <= BREAK, u, np.where(u < BREAK + g, BREAK, BREAK + (u - BREAK - g) / k))


def time_axis(ax: plt.Axes, y0: int | None = None, y1: int | None = None, *, compressed: bool = False,
              rule: bool = True, labels: bool = True, share: float = 0.15, step: int = 25,
              mapped: bool | None = None, first: bool = False) -> None:
    """A time axis on `ax`, over y0..y1 (default: the pack's span, else the data's). `mapped`: the data are already
    drawn at split /compress coordinates (the default when compressed); otherwise they are in plain years and the
    axis gets a split scale. `rule`: mark the later segment (wash, band or rule) when the axis is split. `first`: a tick
    at the span's first year too, for an axis that starts well before its first round year."""
    if (y0 is None or y1 is None) and SPAN is None:
        lo, hi = ax.dataLim.intervalx
        y0 = int(np.floor(lo + 0.5)) if y0 is None else y0
        y1 = int(np.ceil(hi - 0.5)) if y1 is None else y1
    y0, y1 = _span(y0, y1)
    mapped = compressed if mapped is None else mapped
    crosses = _crosses(y0, y1)
    if compressed and SPLIT is not None:
        ticks = [t for t in range(int(np.ceil(y0 / step) * step), SPLIT, step)] + [y1]
    else:
        ticks = [t for t in range(int(np.ceil(y0 / step) * step), y1 + 1, step)]
        if not ticks:  # a span shorter than the step with no round year in it: its two ends
            ticks = sorted({y0, y1})
        elif y1 not in ticks and y1 - ticks[-1] >= 0.6 * step:
            ticks.append(y1)
        elif y1 not in ticks and y1 > ticks[-1]:
            ticks[-1] = y1  # the last year at the end, in place of a round year too close to it
    if first and ticks[0] != y0:
        ticks.insert(0, y0)
    if crosses and mapped:
        ax.set_xlim(y0 - 0.5, float(split(y1 + 0.5, y0, y1, ax=ax, compressed=compressed, share=share)))
        ax.set_xticks([float(split(t, y0, y1, ax=ax, compressed=compressed, share=share)) for t in ticks],
                      [str(t) for t in ticks])
    else:
        if crosses:  # plain years on a split scale
            ax.set_xscale("function", functions=(
                lambda x: split(x, y0, y1, ax=ax, compressed=compressed, share=share),
                lambda u: _unsplit(u, y0, y1, compressed, share, ax)))
        ax.set_xlim(y0 - 0.5, y1 + 0.5)
        ax.set_xticks(ticks, [str(t) for t in ticks])
        ax.xaxis.set_minor_locator(plt.NullLocator())
    if not labels:
        ax.tick_params(axis="x", labelbottom=False)
    if signature.on():
        signature.range_frame(ax)
    if not crosses:
        return
    # Everything below is drawn in the axis's scaled x (the years before the split; the break; then the later years).
    x0 = BREAK + gap_width(y0, y1, ax=ax, compressed=compressed, share=share)
    x1 = float(split(y1 + 0.5, y0, y1, ax=ax, compressed=compressed, share=share))
    ax._lienzo_seam = (x0, x1)  # for figure code: the later segment, in the axis's scaled x
    if rule:
        if signature.bold():  # a wash over the later years, above the fills
            signature.seam_wash(ax, x0, x1)
        elif signature.on():  # the seam as a band
            signature.seam_band(ax, x0, x1)
        else:  # signature=current (comparison only): a thin rule at the split
            rule_at_split(ax)
    if signature.bold():  # the bar on the axis, also under matrices
        signature.seam_bar(ax, x0, x1)
    split_break(ax, BREAK, x0)


def scaled_x(ax: plt.Axes):
    """Transform with x in the axes' scaled coordinates (data after the axis scale) and y in axes fraction."""
    from matplotlib.transforms import blended_transform_factory
    return blended_transform_factory(ax.transLimits + ax.transAxes, ax.transAxes)


SLASH_PT = 5.0      # the «/» marks at the break's ends, at most...
SLASH_SHARE = 0.9   # ... else this share of the break, so the two marks stay apart in a narrow one


def split_break(ax: plt.Axes, a: float, b: float) -> None:
    """The break between a and b (scaled x): blank over the plot (nothing is drawn across it), the bottom axis
    line in two segments, and a «/» at each inner end, as in Fig. 1."""
    from matplotlib.patches import Rectangle

    from lienzo import style
    tr = scaled_x(ax)
    ax.add_patch(Rectangle((a, 0), b - a, 1, transform=tr, fc="white", ec="none", lw=0, zorder=5.5))
    # and the antialiased bottom edge of fills, which runs a hair below the plot (else a pale line crosses the break)
    ax.plot([a, b], [0, 0], transform=tr, color="white", lw=1.2, solid_capstyle="butt", clip_on=False, zorder=5.55)
    sp = ax.spines["bottom"]
    if not sp.get_visible():
        return
    lo, hi = sorted(ax.transScale.transform([[v, 0] for v in ax.get_xlim()])[:, 0])
    col, lw = sp.get_edgecolor(), sp.get_linewidth()
    sp.set_visible(False)
    for s, e in ((lo, a), (b, hi)):
        ax.plot([s, e], [0, 0], transform=tr, color=col, lw=lw, solid_capstyle="butt", clip_on=False, zorder=5.6)
    ms = min(SLASH_PT, SLASH_SHARE * gap_mm(ax) / 25.4 * 72)  # the «/ /» in proportion to the break
    ax.plot([a, b], [0, 0], transform=tr, marker=[(-1, -1.6), (1, 1.6)], markersize=ms, ls="none", mec=style.MUTED,
            mew=0.6, clip_on=False, zorder=6.5)


def break_mark(ax: plt.Axes, x: float) -> None:
    """A «//» on the bottom axis line at `x` (data units) where the scale changes: both sides go on, nothing is blank."""
    from matplotlib.transforms import ScaledTranslation

    from lienzo import style
    for dx in (-1.0, 1.0):
        tr = ax.get_xaxis_transform() + ScaledTranslation(dx / 72, 0, ax.figure.dpi_scale_trans)
        ax.plot([x], [0], transform=tr, marker=[(-0.8, -1.6), (0.8, 1.6)], markersize=SLASH_PT, ls="none",
                mec=style.MUTED, mew=0.6, clip_on=False, zorder=6.5)


def rule_at_split(ax: plt.Axes) -> None:
    """The thin rule at the split (where the source regime changes), behind the data."""
    from lienzo import style
    ax.axvline(BREAK, color=style.MUTED, lw=0.35, ls=(0, (1, 1.2)), zorder=0.5)


def decade_axis(ax: plt.Axes, decades: Sequence[int], positions: Sequence[float] | None = None,
                every: int = 1) -> None:
    """Decades labelled «1850s», horizontal; with every = 2 only every other label is written."""
    pos = list(positions) if positions is not None else list(decades)
    ax.set_xticks(pos, [f"{d}s" if k % every == 0 else "" for k, d in enumerate(decades)], rotation=0)
