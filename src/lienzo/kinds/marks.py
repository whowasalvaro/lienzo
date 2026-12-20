"""Stamps, titles, legends and notes shared by every kind of figure."""

from __future__ import annotations

import textwrap

import matplotlib.pyplot as plt
from matplotlib.patches import Patch

from lienzo import style
from lienzo.kinds import signature


def synthetic_mark(fig: plt.Figure) -> None:
    """Stamp figures built from synthetic data so they are never mistaken for results."""
    fig.text(0.99, 0.01, "SYNTHETIC DATA", ha="right", va="bottom", fontsize=6, color="#D55E00", alpha=0.8)


PT_MM = 0.3528
NOTE_PT = 6


def _reserve(fig: plt.Figure, *, top_mm: float | None = None, bottom_mm: float | None = None) -> None:
    """Keep a band free at the top or bottom of a figure for stamps and notes. Works with the constrained
    layout (the band is left out of the area the axes may use); other layouts are left as they are."""
    bands = getattr(fig, "_lienzo_bands", {"top": 0.0, "bottom": 0.0})
    if top_mm is not None:
        bands["top"] = max(bands["top"], top_mm)
    if bottom_mm is not None:
        bands["bottom"] = max(bands["bottom"], bottom_mm)
    fig._lienzo_bands = bands
    engine = fig.get_layout_engine()
    if engine is not None and hasattr(engine, "set") and "rect" in engine.get():
        h = fig.get_figheight() * 25.4
        b, t = bands["bottom"] / h, bands["top"] / h
        engine.set(rect=(0, b, 1, 1 - t - b))


def draft_mark(fig: plt.Figure, text: str = "INTERNAL DRAFT - not for circulation") -> None:
    """Stamp internal drafts (e.g. figures from a coauthor's unpublished layers) in a band above the plot. Not on a
    bold figure: its top rule is the image's top edge; the caption says it is a draft."""
    if signature.bold():
        return
    _reserve(fig, top_mm=4)
    fig.text(0.995, 0.997, text, ha="right", va="top", fontsize=NOTE_PT, color="#D55E00", fontweight="bold")


def panel_title(ax: plt.Axes, text: str, letter: str | None = None) -> None:
    """Left-aligned bold panel title, with an optional panel letter."""
    ax.set_title(f"{letter}   {text}" if letter else text, loc="left", fontweight="bold", pad=4)


def legend_handles(labels: list[str], colors: list[str]) -> list[Patch]:
    return [Patch(facecolor=c, edgecolor="none", label=lab) for lab, c in zip(labels, colors)]


def add_legend(target, handles: list[Patch], title: str | None = None, **kw):
    """Frameless legend with a bold, left-aligned title. `target` is an Axes or a Figure."""
    kw.setdefault("frameon", False)
    if not kw["frameon"]:
        kw.setdefault("borderpad", 0.0)  # no frame, no padding inside it: margins fit the content
    from lienzo.kinds.legend import KEY_EM, _Square
    kw.setdefault("handlelength", KEY_EM)  # the one key width, a square's
    kw.setdefault("handleheight", KEY_EM)
    kw.setdefault("handler_map", {Patch: _Square()})
    leg = target.legend(handles=handles, title=title, **kw)
    if title:
        leg.get_title().set_fontweight("bold")
        leg.get_title().set_fontsize(plt.rcParams["legend.fontsize"])
    leg._legend_box.align = "left"
    return leg


def footnote(fig: plt.Figure, text: str) -> None:
    """Small note in a band below the plot (e.g. units not drawn at this scale), wrapped to the figure width."""
    width_mm = fig.get_figwidth() * 25.4
    per_line = int(width_mm / (NOTE_PT * PT_MM * 0.56))
    lines = textwrap.wrap(text, per_line) or [""]
    _reserve(fig, bottom_mm=len(lines) * NOTE_PT * PT_MM * 1.35 + 1.5)
    fig.text(0.005, 0.003, "\n".join(lines), ha="left", va="bottom", fontsize=NOTE_PT, color=style.MUTED,
             linespacing=1.2)


def stamp_mark(fig: plt.Figure, text: str) -> None:
    """A discreet stamp (e.g. «Internal draft — not for circulation») in a thin band above the plot, small and
    grey so it never competes with the data. The CLI adds it from the spec's `stamp`; `--no-stamp` leaves it out."""
    _reserve(fig, top_mm=3)
    fig.text(0.998, 0.998, text, ha="right", va="top", fontsize=5, color="#8A8A8A", fontstyle="italic",
             gid="tg-stamp")
    fig._lienzo_stamped = text


def panel_letter(ax: plt.Axes, letter: str, title: str | None = None, *, size: float | None = None,
                 offset_pt: float = 4) -> None:
    """Panel letter in one place for every panel: bold, left of the axes' left edge, on the baseline of the
    (left-aligned) panel title, which may be absent. `size` defaults to the title size + 1 pt."""
    if title is not None:
        ax.set_title(title, loc="left")
    if signature.on() and not signature.bold():  # (bold heads the figure with its masthead instead)
        signature.head_rule(ax)
    fs = size or plt.rcParams["axes.titlesize"] + 1
    if signature.bold():  # the bare letter as a chip
        signature.chip(ax, style.panel_label(letter).strip("()"), fs, offset_pt + 1.5)
        return
    ax.annotate(style.panel_label(letter), xy=(0, 1), xycoords="axes fraction",
                xytext=(-offset_pt, plt.rcParams["axes.titlepad"]),
                textcoords="offset points", ha="right", va="baseline", fontsize=fs, fontweight="bold",
                color=style.TEXT, annotation_clip=False)


def spread(values: list[float], gap: float, lo: float | None = None, hi: float | None = None) -> list[float]:
    """Move positions apart, keeping their order, so neighbours are at least `gap` apart (for direct labels).
    The block is shifted back inside [lo, hi] when it can be. Returns positions in the input order."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    pos = [values[i] for i in order]
    for k in range(1, len(pos)):
        pos[k] = max(pos[k], pos[k - 1] + gap)
    if hi is not None and pos and pos[-1] > hi:
        shift = pos[-1] - hi
        pos = [p - shift for p in pos]
        for k in range(len(pos) - 2, -1, -1):
            pos[k] = min(pos[k], pos[k + 1] - gap)
    if lo is not None and pos and pos[0] < lo:
        pos = [p + (lo - pos[0]) for p in pos]
    out = [0.0] * len(values)
    for k, i in enumerate(order):
        out[i] = pos[k]
    return out


def direct_labels(ax: plt.Axes, ys: list[float], labels: list[str], colors: list[str] | None = None, *,
                  x: float | None = None, gap_pt: float = 7, dx_pt: float = 3, **text_kw) -> None:
    """Label line ends at the right of the plot (x defaults to the right x limit), in the text colour with an
    optional short coloured key line, spaced at least gap_pt apart. Works on linear and log y axes."""
    fig = ax.figure
    if fig.get_layout_engine() is not None:
        fig.get_layout_engine().execute(fig)
    x = ax.get_xlim()[1] if x is None else x
    to_disp = ax.transData.transform
    disp = [to_disp((x, y))[1] for y in ys]
    gap = gap_pt * fig.dpi / 72
    bbox = ax.get_window_extent()
    moved = spread(disp, gap, bbox.y0, bbox.y1)
    inv = ax.transData.inverted()
    kw = {"fontsize": plt.rcParams["legend.fontsize"], "color": style.TEXT, "va": "center", "ha": "left",
          **text_kw}
    for k, (yd, lab) in enumerate(zip(moved, labels)):
        y = inv.transform((to_disp((x, 0))[0], yd))[1]
        if colors is not None:
            ax.annotate("", xy=(x, y), xycoords="data", xytext=(dx_pt + 7, 0), textcoords="offset points",
                        arrowprops=dict(arrowstyle="-", color=colors[k], lw=1.4, shrinkA=0, shrinkB=0),
                        annotation_clip=False)
            ax.annotate(lab, xy=(x, y), xycoords="data", xytext=(dx_pt + 9, 0), textcoords="offset points",
                        annotation_clip=False, **kw)
        else:
            ax.annotate(lab, xy=(x, y), xycoords="data", xytext=(dx_pt, 0), textcoords="offset points",
                        annotation_clip=False, **kw)


def panel_letter_outer(ax: plt.Axes, letter: str, title: str | None = None, *, size: float | None = None,
                       gap_pt: float = 3) -> None:
    """Panel letter (and title) for a panel whose y axis carries long category labels: both start at the left
    of those labels instead of at the axes' edge. Call it last, once the labels are set; the layout is run once
    to measure them."""
    fig = ax.figure
    if fig.get_layout_engine() is not None:
        fig.get_layout_engine().execute(fig)
    r = fig.canvas.get_renderer()
    w_pt = (ax.get_window_extent(r).x0 - ax.get_tightbbox(r).x0) * 72 / fig.dpi
    fs = size or plt.rcParams["axes.titlesize"] + 1
    pad = plt.rcParams["axes.titlepad"]
    lab = style.panel_label(letter)
    x0 = -w_pt
    if signature.bold():  # the bare letter as a chip, its box (pad 0.22 em) inside the labels' column
        x0 += 0.22 * fs
        t = signature.chip(ax, lab.strip("()"), fs, -x0, ha="left")
    else:
        t = ax.annotate(lab, xy=(0, 1), xycoords="axes fraction", xytext=(-w_pt, pad), textcoords="offset points",
                        ha="left", va="baseline", fontsize=fs, fontweight="bold", color=style.TEXT,
                        annotation_clip=False)
    if title:
        lab_pt = t.get_window_extent(r).width * 72 / fig.dpi + (0.22 * fs if signature.bold() else 0.0)
        ax.annotate(title, xy=(0, 1), xycoords="axes fraction", xytext=(x0 + lab_pt + gap_pt, pad),
                    textcoords="offset points", ha="left", va="baseline", fontsize=plt.rcParams["axes.titlesize"],
                    fontweight="bold", color=style.TEXT, annotation_clip=False)


def label_on(text, fill, by: str = "contrast") -> None:
    """Put a label's ink on its fill: white or the text colour, by `contrast` (whichever contrasts more) or by `luma`
    (white on a fill darker than 0.55). The label carries the fill, so a display copy recoloured in the browser picks
    its ink again by the same rule (`review/page.html`, `TG.ink`)."""
    from matplotlib.colors import to_hex, to_rgb

    from lienzo.style import checks
    if by == "contrast":
        ink = max(("#FFFFFF", style.TEXT), key=lambda c: checks.contrast(to_hex(fill), c))
    elif by == "luma":
        ink = "#FFFFFF" if sum(w * v for w, v in zip((0.2126, 0.7152, 0.0722), to_rgb(fill))) < 0.55 else style.TEXT
    else:
        raise ValueError(f"label_on: by={by!r}, not contrast or luma")
    text.set_color(ink)
    text.set_gid(f"tg-ink-{by}-{to_hex(fill)[1:]}")
