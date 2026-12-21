"""The engine's signature, set by the switch `signature`: `bold` (the default of every figure and profile) draws the
marks below; `develop` (the first set only) and `current` (none of them) remain for comparison. Nothing here changes
a value.

- the seam of a split time axis (a pack's `time_axis.split`): the later years as a faint band behind the data,
  named once per figure (`seam_band`);
- ledger-rule panel heads: a hairline in data ink over every panel title, the width of the panel (`head_rule`);
- range frames: the spines run over the plot's full limits and meet at the corner (`range_frame`);
- ghost context: the sibling series of a small multiple as context lines behind the panel's own (`ghosts`);
- cut and halo: white hairline cuts between matrix rows (`row_cuts`) and a white halo under text over ink (`halo`);
- margin callouts: italic note, hairline leader and a landing dot on the value it names (`callout`);
- map furniture: a 30-degree graticule inside the globe outline (`graticule`) and disputed areas as a dotted
  outline (`disputed`).

`bold` keeps these and changes what a reader sees first:
- type: one family, ITC Franklin Gothic (installed with Windows/Office; embedding allowed, fsType 8), set by
  role after the figure is drawn (`retype`): Book for text and tabular numerals, Demi for heads, Heavy for panel
  letters, Medium Condensed for dense labels; missing glyphs fall back to Arial, then DejaVu Sans;
- a top rule on every figure: 1.4 pt in data ink across the full width (`masthead`), one top gap above the
  highest ink; no title or figure number (the caption carries them);
- panel letters as chips: the bare letter in white Heavy on a data-ink square (`panel_letter`);
- the seam as a mark: a grey bar on the time axis under the later years (`seam_bar`) and a cool wash over them
  drawn above the fills (`seam_wash`), so it is never lost under them;
- cool fills: members' light fill and context in one cool blue-grey family (`MEMBER_FILL`); small-multiple
  context as the range of the sibling series (`envelope`), lighter than the ghost lines;
- evidence states, provisional, shown in every figure whose layers allow them (`evidence_basis`): printed
  (solid), share-based (hatched), no data (plain grey, no hatch), converted (specimen).
"""

from __future__ import annotations

import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.text import Annotation
from matplotlib.textpath import TextPath, text_to_path
from matplotlib.transforms import Affine2D

from lienzo import pack, style

SEAM_BAND = "#F1F3F5"         # a cool grey lighter than COVERAGE_FILL, behind every other mark
# The pack's split time axis (`pack.yaml`, `time_axis`): the later segment's name over the plot (`label`), its legend
# keys (`key`, `bar_key`) and the base profile's attribute that colours its bar (`colour_role`). None by default.
TIME = dict(pack.META.get("time_axis") or {})
OFFSET_PT = 0.0               # gap between a range frame and its plot (2.5 pt: none)
HALO_PT = 1.6                 # width of the white halo under a text that crosses ink
GRATICULE = "#E6E6E6"         # graticule lines, lighter than any data or border
DISPUTED_LS = (0, (1.2, 1.2))  # dotted outline of a disputed area
DISPUTED_PT, DISPUTED_MM = 0.45, 175.0   # its weight on a full-width map...
DISPUTED_MIN_PT = 0.2                    # ... and the least that still prints


def on() -> bool:
    """True when the run asks for the developed signature (`--set signature=develop`, or `bold`, which builds on it)."""
    return style.switch("signature") in ("develop", "bold")


def bold() -> bool:
    """True for the second round (`--set signature=bold`): the levers below, on top of."""
    return style.switch("signature") == "bold"


def _span(ax: plt.Axes, x0: float, x1: float, **kw) -> None:
    """A full-height band from x0 to x1 in the axes' scaled x (after the axis scale, e.g. a split time axis)."""
    from matplotlib.patches import Rectangle

    from lienzo.kinds.axes import scaled_x
    ax.add_patch(Rectangle((x0, 0), x1 - x0, 1, transform=scaled_x(ax), lw=0, **kw))


def seam_band(ax: plt.Axes, x0: float, x1: float) -> None:
    """The later segment of a split time axis (x0 to x1, in the axes' scaled x) as a faint band behind the data."""
    _span(ax, x0, x1, color=SEAM_BAND, zorder=0.2)


def seam_key(label: str | None = None):
    """The band's bottom-legend key (a square with a hairline edge, as the band is near white); its label is the
    pack's `time_axis.key` unless given."""
    from lienzo.kinds.legend import square
    return square(TIME.get("key", "Later years") if label is None else label, SEAM_BAND, edgecolor="#BDBDBD",
                  linewidth=0.3)


def seam_label(ax: plt.Axes, x0: float | None = None, x1: float | None = None, text: str | None = None) -> None:
    """The later segment's name (the pack's `time_axis.label` unless given), once per figure, centred over it just
    above the plot (x in the axes' scaled x; by default the segment that time_axis recorded)."""
    from lienzo.kinds.axes import scaled_x
    cs = pack.base_profile()  # the pack's base profile
    if x0 is None or x1 is None:
        x0, x1 = ax._lienzo_seam
    ax.text((x0 + x1) / 2, 1.0, TIME.get("label", "") if text is None else text, transform=scaled_x(ax),
            ha="center", va="bottom",
            fontsize=cs.PT["note"], color=style.MUTED, fontstyle="italic", clip_on=False)


def head_rule(ax: plt.Axes) -> None:
    """A hairline in data ink over the panel's title row, across the panel; the letter hangs in the margin to
    its left. Every panel opens on the same rule, like a line of a ledger."""
    cs = pack.base_profile()  # the pack's base profile
    pad = plt.rcParams["axes.titlepad"] + cs.PT["panel"] * 0.75 + 2.5  # 2.5 pt over the letter's cap height
    tr = ax.transAxes + plt.matplotlib.transforms.ScaledTranslation(0, pad / 72, ax.figure.dpi_scale_trans)
    ax.plot([0, 1], [1, 1], transform=tr, color=cs.DATA_INK, lw=cs.LW["rule"], solid_capstyle="butt",
            clip_on=False, zorder=5)


def range_frame(ax: plt.Axes, sides=("left", "bottom")) -> None:
    """The spines over the plot's full limits, meeting at the corner (no offset, no bounds).
    the frame offset them and bounded them by the first and last tick: wherever the first tick came after the
    plot's edge, the axis line started late and stood apart from the other one."""
    for s in sides:
        sp = ax.spines[s]
        if sp.get_visible():  # unbounded: the spine follows the final limits (set_bounds would freeze today's)
            sp.set_position(("outward", OFFSET_PT))


def ghosts(ax: plt.Axes, x, series: list) -> None:
    """The sibling series of a small multiple, each a context line behind the panel's own series."""
    cs = pack.base_profile()  # the pack's base profile
    for y in series:
        ax.plot(x, y, color=cs.CONTEXT_LINE, lw=cs.LW["grid"], zorder=2)


def halo(text) -> None:
    """A white halo under a text that sits on data ink (no outline of its own)."""
    text.set_path_effects([pe.withStroke(linewidth=HALO_PT, foreground="white"), pe.Normal()])


def row_cuts(ax: plt.Axes, n: int) -> None:
    """White hairline cuts between the n rows of a matrix drawn with rows at 0..n-1."""
    cs = pack.base_profile()  # the pack's base profile
    for k in range(n - 1):
        ax.axhline(k + 0.5, color="white", lw=cs.LW["grid"], zorder=3)


def callout(ax: plt.Axes, xy: tuple, xytext: tuple, text: str, *, ha: str = "left") -> None:
    """A margin note in italic of the figure's one family, joined to the value it names by a hairline leader
    ending on a small landing dot. `xy` and `xytext` are in data units. At most two per panel."""
    cs = pack.base_profile()  # the pack's base profile
    ax.plot([xy[0]], [xy[1]], "o", ms=1.8, color=cs.DATA_INK, mec="white", mew=0.4, zorder=6)
    t = ax.annotate(text, xy, xytext=xytext, textcoords="data", ha=ha, va="center", fontsize=cs.PT["note"],
                    fontstyle="italic", color=style.TEXT, zorder=6,
                    arrowprops=dict(arrowstyle="-", lw=0.35, color=style.MUTED, shrinkA=1.5, shrinkB=1.2))
    halo(t)


def graticule(ax: plt.Axes, crs, step: int = 30, n: int = 361) -> None:
    """Meridians and parallels every `step` degrees, projected to `crs`, behind the land."""
    import geopandas as gpd
    from shapely.geometry import LineString
    lines = [LineString([(lon, lat) for lat in np.linspace(-90, 90, n)]) for lon in range(-180, 181, step)]
    lines += [LineString([(lon, lat) for lon in np.linspace(-180, 180, n)]) for lat in range(-90 + step, 90, step)]
    gpd.GeoSeries(lines, crs=4326).to_crs(crs).plot(ax=ax, color=GRATICULE, lw=0.3, zorder=0.5)


def disputed(ax: plt.Axes, areas, width_mm: float | None = None) -> None:
    """Disputed and breakaway areas (Natural Earth) as a dotted outline over the countries' fills; the
    fill stays the administering country's, so no value moves. Dots and gaps scale with the map's width (a dash is
    counted in line widths): DISPUTED_PT on a map DISPUTED_MM wide, in proportion on a smaller one, never under
    DISPUTED_MIN_PT."""
    lw = DISPUTED_PT if width_mm is None else min(DISPUTED_PT, max(DISPUTED_MIN_PT, DISPUTED_PT * width_mm / DISPUTED_MM))
    areas.boundary.plot(ax=ax, color=style.TEXT, lw=lw, ls=DISPUTED_LS, zorder=4)


def specimen(ax: plt.Axes, row: dict, title: str, *, width_mm: float, height_mm: float, pt: float) -> None:
    """A specimen card in a diagram: one real row of a table, column names over values in monospace, exactly as
    the layer holds them, on a light card opened by a data-ink bar. `ax` is laid out in millimetres (x right,
    y down) over width_mm x height_mm; the card fills it."""
    from matplotlib.patches import Rectangle

    from lienzo.kinds.diagram import MONO, PT_MM
    cs = pack.base_profile()  # the pack's base profile
    ax.set_xlim(0, width_mm)
    ax.set_ylim(height_mm, 0)
    ax.set_axis_off()
    ax.add_patch(Rectangle((0, 0), width_mm, height_mm, fc="#F7F7F7", ec="none", zorder=1))
    ax.add_patch(Rectangle((0, 0), 0.9, height_mm, fc=cs.DATA_INK, ec="none", zorder=2))
    line_mm = pt * PT_MM * 1.45
    ax.text(3, 1.2 + line_mm / 2, title, fontsize=pt, fontstyle="italic", color=style.TEXT, va="center",
            ha="left", zorder=3)
    char = pt * PT_MM * 0.60
    x = 3.0
    for name, value in row.items():
        ax.text(x, 1.2 + 1.5 * line_mm, name, fontsize=pt, family=MONO, color=style.MUTED, va="center", ha="left",
                zorder=3)
        ax.text(x, 1.2 + 2.5 * line_mm, value, fontsize=pt, family=MONO, color=style.TEXT, va="center", ha="left",
                zorder=3)
        x += (max(len(name), len(value)) + 2) * char
    if x > width_mm:
        raise ValueError(f"specimen row {x:.0f} mm wide, card {width_mm} mm")


# --- signature=bold -------------------------------------------------------------------------------------------

FONT = {"book": "Franklin Gothic Book", "medium": "Franklin Gothic Medium", "demi": "Franklin Gothic Demi",
        "heavy": "Franklin Gothic Heavy", "cond": "Franklin Gothic Medium Cond"}
FALLBACK = ["Arial", "DejaVu Sans"]
MEMBER_FILL = "#E2E8EE"       # the members' light fill, a cool step of the amount ramp's hue
ENVELOPE = "#C7D1DB"          # range of the sibling series
WASH = "#CFCFCF"              # wash over the later years of a split axis (neutral), above fills, below lines
WASH_ALPHA = 0.45
WASH_Z = 1.9                  # its place in the stack: fills below (at most 1.5), lines and dots above (2 or more)
BAR_PT = 2.6                  # the bar under the later years on the time axis
RULE_MM_ABOVE = 0.9           # from the rule's centre to the figure's top edge (cut away by the saved box)
RULE_PT = 1.4                 # the top rule's weight
OCEAN = "#EEF2F6"             # the globe's body inside its outline (the whole globe is drawn)


def family(role: str) -> list[str]:
    return [FONT[role], *FALLBACK]


def coverage_fill() -> str:
    """A share's light fill: the cool member fill in bold, else the profile's COVERAGE_FILL."""
    cs = pack.base_profile()  # the pack's base profile
    return MEMBER_FILL if bold() else cs.COVERAGE_FILL


def evidence_basis(basis: str) -> str:
    """Provisional: in bold, a figure on the default basis shows the share-based figures as their own,
    hatched state («separate»); its numbers stay those of printed values («separate» counts as «exclude»)."""
    return "separate" if bold() and basis == "exclude" else basis


def seam_colour() -> str:
    """The bar's colour: the base profile's attribute the pack names (`time_axis.colour_role`), else the muted grey."""
    role = TIME.get("colour_role")
    return getattr(pack.base_profile(), role) if role and pack.has_base() else style.MUTED


def seam_bar(ax: plt.Axes, x0: float, x1: float) -> None:
    """A grey bar on the x axis under the later years of a split axis. On a drawn axis line it is centred on the
    line, standing out as much above as below it; with no axis line (matrices) it sits just under the plot, its top
    edge on the plot's edge."""
    from matplotlib.transforms import ScaledTranslation

    from lienzo.kinds.axes import scaled_x
    down = OFFSET_PT if ax.spines["bottom"].get_visible() else OFFSET_PT + BAR_PT / 2
    tr = scaled_x(ax) + ScaledTranslation(0, -down / 72, ax.figure.dpi_scale_trans)
    ax.plot([x0, x1], [0, 0], transform=tr, color=seam_colour(), lw=BAR_PT, solid_capstyle="butt", clip_on=False,
            zorder=6)


def seam_wash(ax: plt.Axes, x0: float, x1: float) -> None:
    """A cool wash over the later years of a split axis (the axes' scaled x): above every fill (zorder under
    WASH_Z), below every line and dot (matplotlib's lines start at 2), so a data line keeps one colour on both sides
    of the break."""
    _span(ax, x0, x1, color=WASH, alpha=WASH_ALPHA, zorder=WASH_Z)


def seam_bar_key(label: str | None = None):
    """The bar's legend key; its label is the pack's `time_axis.bar_key` unless given."""
    from lienzo.kinds.legend import line
    return line(TIME.get("bar_key", "Later years") if label is None else label, seam_colour(), lw=BAR_PT,
                solid_capstyle="butt")


def envelope(ax: plt.Axes, x, series: list) -> None:
    """The range (lowest to highest) of the sibling series of a small multiple, as one light band."""
    lo, hi = np.fmin.reduce(np.vstack(series)), np.fmax.reduce(np.vstack(series))    # NaN where every series is
    ax.fill_between(x, lo, hi, color=ENVELOPE, alpha=0.5, lw=0, zorder=1.5)


class Chip(Annotation):
    """A panel letter whose ink is centred in its chip. Matplotlib centres a text's box, which keeps blank under the
    letter for descenders it does not have, so every letter stood high. The chip's centre is the middle of a capital's
    height over the title's baseline, the same for every letter; a letter whose ink is off it (Q's tail) is moved."""

    def __init__(self, letter: str, *args, xytext: tuple, **kw):
        super().__init__(letter, *args, xytext=xytext, **kw)
        ink, cap = (self._extents(x) for x in (letter, "H"))
        advance = text_to_path.get_text_width_height_descent(letter, self.get_fontproperties(), False)[0]
        self._middle_pt = (cap.y0 + cap.y1) / 2                          # over the baseline
        self._nudge_pt = (advance / 2 - (ink.x0 + ink.x1) / 2, self._middle_pt - (ink.y0 + ink.y1) / 2)
        self.xyann = (xytext[0] + self._nudge_pt[0], xytext[1] + self._nudge_pt[1])

    def _extents(self, text: str):
        return TextPath((0, 0), text, size=self.get_fontsize(), prop=self.get_fontproperties()).get_extents()

    def update_bbox_position_size(self, renderer) -> None:
        super().update_bbox_position_size(renderer)                       # its size: the text box and the pad
        patch, px = self.get_bbox_patch(), renderer.points_to_pixels(1.0)
        box = patch.get_path().get_extents(patch.get_transform())
        baseline = self.get_transform().transform(self.get_unitless_position())[1] - self._nudge_pt[1] * px
        patch.set_transform(patch.get_data_transform() + Affine2D().translate(
            -self._nudge_pt[0] * px, baseline + self._middle_pt * px - (box.y0 + box.y1) / 2))


def chip(ax: plt.Axes, letter: str, size: float, offset_pt: float, ha: str = "right"):
    """The panel letter as a chip, white Heavy on a data-ink square, `offset_pt` left of the axes (right-aligned
    to the title's start by default), its ink centred in it (`Chip`). Returns the annotation. 0.1.11: a pack's base
    profile may set `LETTER_CHIP = "circle"` (else `"square"`, the default) for a round chip."""
    cs = pack.base_profile()  # the pack's base profile
    shape = getattr(cs, "LETTER_CHIP", "square")
    if shape not in CHIP_SHAPES:
        raise ValueError(f"LETTER_CHIP {shape!r}: one of {sorted(CHIP_SHAPES)}")
    t = Chip(letter, xy=(0, 1), xycoords="axes fraction",
             xytext=(-offset_pt, plt.rcParams["axes.titlepad"]), textcoords="offset points", ha=ha,
             va="baseline", fontsize=size, color="white", family=family("heavy"),
             bbox=dict(boxstyle=CHIP_SHAPES[shape], fc=cs.DATA_INK, ec="none"), annotation_clip=False,
             gid="tg-letter")
    ax.add_artist(t)
    t.set_clip_on(False)                                                  # it hangs in the margin
    return t


CHIP_SHAPES = {"square": "square,pad=0.22", "circle": "circle,pad=0.18"}   # the circle: a ring of blank around the letter, as the square


def retype(fig) -> None:
    """Every text of the drawn figure in the family's face for its role (monospace texts kept). The labels of one
    legend take one face: where a dense label is condensed, so are the ones with digits only."""
    import matplotlib.text as mtext
    from matplotlib.font_manager import weight_dict
    legends = [*fig.legends, *(lg for ax in fig.axes if (lg := ax.get_legend()) is not None)]
    worded = {id(t) for lg in legends if any(c.isalpha() for t in lg.get_texts() for c in t.get_text())
              for t in lg.get_texts()}
    for t in fig.findobj(mtext.Text):
        fam = t.get_fontfamily()
        if not t.get_text() or any("Mono" in f or f in ("Consolas", "Courier New", "monospace") for f in fam):
            continue
        if t.get_gid() == "tg-letter":
            continue
        w = t.get_fontweight()
        w = weight_dict.get(w, 400) if isinstance(w, str) else w
        if w >= 600:
            role = "demi"
        elif t.get_fontstyle() != "normal":  # notes and callouts keep the Book italic
            role = "book"
        elif t.get_fontsize() <= 6.0 and (id(t) in worded or any(c.isalpha() for c in t.get_text())):
            role = "cond"
        else:
            role = "book"
        t.set_fontfamily(family(role))
        t.set_fontweight("normal")


def masthead(fig) -> None:
    """The figure's top rule, 1.4 pt in data ink across the full width. No title or figure number: the
    caption carries them (2026-12-10).  : the rule's lower edge stands `spacing.TOP_GAP_MM` above the
    figure's highest ink, wherever the frozen layout left it, so blank above the content is cut and every figure
    has the same head. The figure's height becomes what that needs (under the stamp's line when there is a stamp);
    axes, legends and texts keep their size and their distance from the lower edge; figure-level texts anchored in
    the band at the top (stamp_mark, draft_mark) stay at the top, above the rule."""
    from lienzo import spacing
    cs = pack.base_profile()  # the pack's base profile
    w, h = fig.get_size_inches()
    # the band kept free at the top for stamps and notes (stamp_mark, draft_mark): its texts stay above the rule
    base = max(3.0 if getattr(fig, "_lienzo_stamped", None) else 0.0, getattr(fig, "_lienzo_bands", {}).get("top", 0.0))
    base = 0.0 if not getattr(fig, "_lienzo_stamped", None) and not any(t.get_position()[1] > 0.99 for t in fig.texts) \
        else base  # with nothing above it, the rule is the top edge (no reserved band)
    top_y = 1 - base / (h * 25.4) - 1e-9
    band = [t for t in fig.texts if t.get_position()[1] >= top_y]
    ink = spacing.ink_top_in(fig, hide=band)
    rule_in = (h if ink is None else ink) + spacing.TOP_GAP_MM / 25.4 + RULE_PT / 144
    H = rule_in + (RULE_MM_ABOVE + base) / 25.4
    k = h / H
    for ax in fig.axes:
        x, y, ww, hh = ax.get_position().bounds
        ax.set_position([x, y * k, ww, hh * k])
    for leg in fig.legends:
        bb = leg.get_bbox_to_anchor().transformed(fig.transFigure.inverted())
        leg.set_bbox_to_anchor((bb.x0, bb.y0 * k, bb.width, bb.height * k), transform=fig.transFigure)
    for t in fig.texts:
        if t not in band:
            x, y = t.get_position()
            t.set_position((x, y * k))
    fig.set_size_inches(w, H)
    rule = rule_in / H
    ln = plt.Line2D([-1, 2], [rule, rule], transform=fig.transFigure, color=cs.DATA_INK, lw=RULE_PT,
                    solid_capstyle="butt")  # wider than any image: the saved box cuts it at both sides
    ln.set_in_layout(False)  # the box is the content's, plus the rule on top
    fig.add_artist(ln)
    fig._lienzo_rule = rule  # export crops the image at the rule's top edge (export.save_box)
