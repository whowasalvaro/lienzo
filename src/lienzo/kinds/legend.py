"""One legend convention: every key sits in a row below the figure (or below one panel), centred, with
coloured squares for categories, short line samples for lines and single marks for marks. No legend inside a
plot area. Reading order is row by row, left to right, whatever the number of rows."""

from __future__ import annotations

import math
from collections.abc import Sequence

import matplotlib.pyplot as plt
from matplotlib.legend_handler import HandlerLine2D, HandlerPatch
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle


class _Square(HandlerPatch):
    """A patch handle as a square filling the handle box (every key is a square's width). An outline is drawn
    inside the square, so an outlined key («No data») is no wider than a plain one; no pixel snapping, so every
    square has the same width whatever its column."""

    def create_artists(self, legend, orig, xdescent, ydescent, width, height, fontsize, trans):
        lw = orig.get_linewidth() if orig.get_edgecolor()[3] > 0 else 0.0
        r = Rectangle((-xdescent + lw / 2, -ydescent + lw / 2), width - lw, height - lw)
        self.update_prop(r, orig, legend)
        r.set_snap(False)
        r.set_transform(trans)
        return [r]


class _Line(HandlerLine2D):
    """A line sample across the square handle box, with butt ends, so a thick line is no wider than a square."""

    def create_artists(self, legend, orig, xdescent, ydescent, width, height, fontsize, trans):
        out = super().create_artists(legend, orig, xdescent, ydescent, width, height, fontsize, trans)
        for a in out:
            a.set_solid_capstyle("butt")
            a.set_dash_capstyle("butt")
            a.set_snap(False)  # as the squares: the same edges, the same width
        return out


class _Mark(HandlerLine2D):
    """A line handle without a line (a mark key): one marker at the centre of the square handle box."""

    def create_artists(self, legend, orig, xdescent, ydescent, width, height, fontsize, trans):
        m = Line2D([-xdescent + width / 2], [-ydescent + height / 2], ls="none")
        self.update_prop(m, orig, legend)
        m.set_transform(trans)
        return [m]


def square(label: str, color: str, **kw) -> Patch:
    """Key of a category: a coloured square, without an outline unless kw gives one (edgecolor, linewidth)."""
    kw.setdefault("edgecolor", "none")
    return Patch(facecolor=color, label=label, **kw)


class _Ramp(HandlerPatch):
    """A ramp's steps as adjoining squares, one key box each, lightest first, in one thin outline."""

    def legend_artist(self, legend, orig, fontsize, handlebox):
        w, h = handlebox.width, handlebox.height
        x, y = -handlebox.xdescent, -handlebox.ydescent
        steps = [Rectangle((x + k * w, y), w, h, facecolor=c, edgecolor="none", lw=0) for k, c in enumerate(orig._steps)]
        handlebox.width = w * len(steps)                     # the key is as wide as its steps
        for r in (*steps, Rectangle((x, y), w * len(steps), h, facecolor="none", edgecolor=orig.get_edgecolor(),
                                    lw=orig.get_linewidth())):
            r.set_snap(False)
            r.set_transform(handlebox.get_transform())
            handlebox.add_artist(r)
        steps[-1]._lienzo_ramp = list(orig._steps)
        return steps[-1]                                     # the key's colour, for the checks: the full step


def ramp(label: str, colors: Sequence[str], *, edgecolor: str = "#BDBDBD", linewidth: float = 0.3) -> Patch:
    """Key of an ordered ramp: its steps side by side before the label."""
    h = Patch(facecolor=colors[-1], edgecolor=edgecolor, linewidth=linewidth, label=label)
    h._steps = list(colors)
    return h


def line(label: str, color: str, *, lw: float = 1.0, ls="-", **kw) -> Line2D:
    """Key of a line: a short sample of it."""
    return Line2D([], [], color=color, lw=lw, ls=ls, label=label, **kw)


def mark(label: str, color: str, *, marker: str = "o", size: float = 3.2, face: str | None = None,
         edge_width: float = 0.7, **kw) -> Line2D:
    """Key of a mark (a dot or an open circle), drawn without a line."""
    h = Line2D([], [], ls="none", marker=marker, markersize=size, markerfacecolor=face or color,
               markeredgecolor=color, markeredgewidth=edge_width, label=label, **kw)
    h._lienzo_mark = True
    return h


def heading(label: str) -> Patch:
    """A legend row's heading (the variable its keys classify): text without a key, in a `flow` legend."""
    h = Patch(facecolor="none", edgecolor="none", label=label)
    h._lienzo_heading = True
    return h


def _row_major(items: list, ncol: int) -> list:
    """Order items so that matplotlib's column-first fill shows them row by row."""
    nrow = math.ceil(len(items) / ncol)
    full = len(items) - (nrow - 1) * ncol  # columns with nrow entries (the first ones)
    out = []
    for c in range(ncol):
        for r in range(nrow if c < full else nrow - 1):
            out.append(items[r * ncol + c])
    return out


def _draw(target, handles, ncol, kw):
    from lienzo import style
    for h in handles:  # keys that name panels («(a)») follow the profile's panel-label format
        h.set_label(style.panel_refs(h.get_label()))
    ordered = _row_major(list(handles), ncol)
    hmap = {Patch: _Square(), Line2D: _Line()}
    for h in handles:
        if getattr(h, "_lienzo_mark", False):
            hmap[h] = _Mark()
        elif hasattr(h, "_steps"):
            hmap[h] = _Ramp()
    if isinstance(target, plt.Figure):  # the figure's bottom legend, which places (spacing.fit_legend)
        leg = target.legend(handles=ordered, loc="outside lower center", ncol=ncol, handler_map=hmap, **kw)
        leg._lienzo_bottom = True
        return leg
    return target.legend(handles=ordered, loc="upper center", bbox_to_anchor=(0.5, kw.pop("y", -0.02)), ncol=ncol,
                         handler_map=hmap, **kw)


def side_legend(fig, handles: Sequence, xy: tuple[float, float], *, fontsize: float | None = None, **kw):
    """A figure legend of one column whose upper-left corner sits at `xy` (figure fraction), beside a panel rather
    than under the figure (a map's key in its blank margin; panel C's key beside panel C). The house keys,
    not the figure's bottom legend: does not move it."""
    from lienzo import style as house
    style = {**KW, "fontsize": fontsize or plt.rcParams["legend.fontsize"], **kw}
    hmap = {Patch: _Square(), Line2D: _Line()}
    for h in handles:
        h.set_label(house.panel_refs(h.get_label()))
        if getattr(h, "_lienzo_mark", False):
            hmap[h] = _Mark()
    return fig.legend(handles=list(handles), loc="upper left", bbox_to_anchor=xy, ncol=1, handler_map=hmap, **style)


def _blank() -> Patch:
    return Patch(facecolor="none", edgecolor="none", label=" ")


def _sections(groups: list[list], ncol: int) -> list:
    """Pad each section to whole rows, so every section starts a new row and columns align across sections."""
    out = []
    for g in groups:
        out += list(g) + [_blank() for _ in range(-len(g) % ncol)]
    return out


# The legend's spacing (one set for every figure); bottom_legend's own keyword arguments override it. Every key, square, line sample or mark, takes the same box, a square KEY_EM wide and high, in every
# figure, so the labels of a column start at one distance from their keys.
KEY_EM = 0.8
KW = dict(frameon=False, handlelength=KEY_EM, handleheight=KEY_EM, handletextpad=0.6, columnspacing=1.3,
          borderaxespad=0.3, borderpad=0.0, labelspacing=0.35)  # no frame: no padding inside it either


def _flow(target, groups: list[list], limit: float, style: dict):
    """One bottom legend whose rows are laid out one by one: each section starts a new row, takes as few rows as fit
    `limit` (display units), and its keys stand apart by their own widths, whatever the labels above or below."""
    from matplotlib.offsetbox import HPacker, VPacker
    fig = target if isinstance(target, plt.Figure) else target.figure
    keys = [h for g in groups for h in g]
    leg = _draw(target, keys, len(keys), dict(style))          # one column per key: the items in reading order
    items = [col.get_children()[0] for col in leg._legend_handle_box.get_children()]
    for h, it in zip(keys, items):
        if getattr(h, "_lienzo_heading", False):
            it.get_children()[0].set_visible(False)         # no key: the text starts where a key would
            it._children = it.get_children()[1:]
    r = fig.canvas.get_renderer()
    pt = leg._fontsize                                      # in points, also when the size was given by name
    sep = style["columnspacing"] * pt * r.points_to_pixels(1.0)
    width = {id(h): it.get_bbox(r).width for h, it in zip(keys, items)}
    of = dict(zip(map(id, keys), items))

    def rows(g, k):                                          # g in k rows, as even as they can be in number of keys
        n = math.ceil(len(g) / k)
        return [g[i:i + n] for i in range(0, len(g), n)]

    lines = []
    for g in groups:
        k = next((k for k in range(1, len(g) + 1) if all(
            sum(width[id(h)] for h in row) + sep * (len(row) - 1) <= limit for row in rows(g, k))), len(g))
        lines += rows(g, k)
    box = VPacker(pad=0, sep=style["labelspacing"] * pt, align="center", children=[
        HPacker(pad=0, sep=style["columnspacing"] * pt, align="baseline", children=[of[id(h)] for h in row])
        for row in lines])
    leg._legend_box._children = [c if c is not leg._legend_handle_box else box for c in leg._legend_box.get_children()]
    leg._legend_handle_box = box
    box.set_figure(fig)
    return leg


def bottom_legend(target, handles: Sequence, *, ncol: int | None = None, fontsize: float | None = None,
                  width_frac: float = 0.98, flow: bool = False, **kw):
    """The one legend of a figure (target = Figure), or of one panel (target = Axes, placed just below it): a
    centred row of keys. With ncol None the keys go in as few rows as fit the width (the legend takes the
    least height possible, no column cap), balanced across rows, and
    read row by row. `handles` may be a list of sections (lists of keys): each section then starts a new row
    and columns align across sections. With `flow` columns are not aligned: each row's keys
    are spaced by their own widths (`_flow`), for ordered classes that belong on one row and for rows that open with
    a `heading`. Returns the legend."""
    style = {**KW, "fontsize": fontsize or plt.rcParams["legend.fontsize"], **kw}
    if flow:
        groups = [list(g) for g in handles] if isinstance(handles[0], (list, tuple)) else [list(handles)]
        fig = target if isinstance(target, plt.Figure) else target.figure
        return _flow(target, groups, fig.bbox.width * width_frac, style)
    if handles and isinstance(handles[0], (list, tuple)):
        groups = [list(g) for g in handles]
        fig = target if isinstance(target, plt.Figure) else target.figure
        if ncol is None:  # the widest grid that fits (no cap), then the narrowest with as few rows
            r = fig.canvas.get_renderer()
            limit = fig.bbox.width * width_frac
            for k in range(max(len(g) for g in groups), 0, -1):
                leg = _draw(target, _sections(groups, k), k, dict(style))
                w = leg.get_window_extent(r).width
                leg.remove()
                if w <= limit or k == 1:
                    break
            nrows = sum(math.ceil(len(g) / k) for g in groups)
            ncol = min(j for j in range(1, k + 1) if sum(math.ceil(len(g) / j) for g in groups) == nrows)
        return _draw(target, _sections(groups, ncol), ncol, dict(style))
    handles = list(handles)
    if ncol is not None:
        return _draw(target, handles, ncol, dict(style))
    fig = target if isinstance(target, plt.Figure) else target.figure
    renderer = fig.canvas.get_renderer()
    limit = fig.bbox.width * width_frac if isinstance(target, plt.Figure) else max(
        target.get_window_extent(renderer).width, fig.bbox.width * 0.5)
    n = len(handles)
    for k in range(n, 0, -1):  # the fewest rows that fit the width (no column cap), every figure
        leg = _draw(target, handles, k, dict(style))
        w = leg.get_window_extent(renderer).width
        leg.remove()
        if w <= limit or k == 1:
            break
    rows = math.ceil(n / k)
    return _draw(target, handles, math.ceil(n / rows), dict(style))
