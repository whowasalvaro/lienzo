"""Palette checks, computed rather than eyeballed.

A port of the checks of the `dataviz` skill's validator (OKLab distances x100, Machado-Oliveira-Fernandes 2009
colour-vision-deficiency simulation at severity 1.0, WCAG contrast), with the same thresholds, plus a greyscale
check for print: the lightness of each colour once printed in grey (CIE relative luminance).

Levels: the core's norms are required, whoever's style draws the figure: colour vision (the
colour-vision-deficiency and normal-vision separations; greyscale neighbours for print), contrast against the surface
(below 3:1 a colour must be drawn with labels or gaps: `relief`), minimum type size at print size (`print_size`) and
data integrity (pinned inputs, flow and ledger sums: `inputs`, `kinds.flow`, `kinds.ledger`). The lightness band and
the chroma floor are conventions, warnings only: they never fail a palette (state `warn`).

A pack may lower where a built figure's colour checks fail (`check_floors` in pack.yaml, 0.1.18): then a legend key or
pair fails only when a reader can hardly tell it apart, and a value between that floor and the core's target passes
with state `floor`, its detail kept in the sidecar.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from itertools import combinations

import numpy as np

BAND = (0.43, 0.78)        # OKLCH L, light surface
CHROMA_FLOOR = 0.10        # OKLCH C
CVD_TARGET, CVD_FLOOR = 8.0, 6.0
NORMAL_FLOOR = 15.0
CONTRAST_MIN = 3.0
GREY_MIN_DL = 0.06         # min greyscale L* difference (0-1) between neighbours, for print

# The floors a pack may set (`check_floors`), each in its check's unit: `normal` and `cvd`, the dE of a pair of keys
# (normal vision, simulated deficiency); `greyscale`, the dL* of two neighbouring keys; `surface`, the dE of a key
# under 3:1 with no outline against the surface. A floor absent keeps the core's own (CVD_FLOOR, NORMAL_FLOOR,
# GREY_MIN_DL; a key under CONTRAST_MIN with no outline fails).
FLOOR_KEYS = ("normal", "cvd", "greyscale", "surface")


def _state(value: float, target: float, floor: float | None) -> str:
    """pass at or above the target; `floor` between a pack's floor and the target; fail under it."""
    return "pass" if value >= target else "floor" if floor is not None and value >= floor else "fail"

_MACHADO = {
    "protan": np.array([[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216],
                        [-0.003882, -0.048116, 1.051998]]),
    "deutan": np.array([[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413],
                        [-0.011820, 0.042940, 0.968881]]),
    "tritan": np.array([[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602],
                        [0.004733, 0.691367, 0.303900]]),
}


def _lin(hex_: str) -> np.ndarray:
    h = hex_.lstrip("#")
    s = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


def _oklab(lin: np.ndarray) -> np.ndarray:
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return m2 @ np.cbrt(m1 @ lin)


def oklch(hex_: str) -> tuple[float, float]:
    L, a, b = _oklab(_lin(hex_))
    return float(L), float(np.hypot(a, b))


def delta_e(c1: str, c2: str, kind: str | None = None) -> float:
    """OKLab distance x100, under normal vision or a simulated deficiency (protan, deutan, tritan)."""
    l1, l2 = _lin(c1), _lin(c2)
    if kind:
        l1, l2 = np.clip(_MACHADO[kind] @ l1, 0, 1), np.clip(_MACHADO[kind] @ l2, 0, 1)
    return float(100 * np.linalg.norm(_oklab(l1) - _oklab(l2)))


def luminance(hex_: str) -> float:
    return float(np.array([0.2126, 0.7152, 0.0722]) @ _lin(hex_))


def grey_lightness(hex_: str) -> float:
    """CIE L* (0-1) of the colour printed in greyscale."""
    y = luminance(hex_)
    return (116 * np.cbrt(y) - 16) / 100 if y > 0.008856 else 9.033 * y


def contrast(c1: str, c2: str) -> float:
    a, b = sorted([luminance(c1), luminance(c2)], reverse=True)
    return (a + 0.05) / (b + 0.05)


REQUIRED, WARNING = "required", "warning"


@dataclass
class Check:
    name: str
    state: str  # pass | floor | relief | fail; warn: a warning-level check not met
    detail: str
    level: str = REQUIRED


def check_categorical(colors: list[str], *, pairs: str = "adjacent", surface: str = "#FFFFFF",
                      neighbours: list[tuple[str, str]] | None = None, floors: dict | None = None) -> list[Check]:
    """The dataviz checks on a categorical palette in its drawing order. `pairs` = adjacent (stacks, ridges) or
    all (maps, scatter). Adds a greyscale check (neighbours must differ in printed lightness); `neighbours` gives the
    pairs that touch when they are not the palette's consecutive colours (a legend of ramps). `floors`: a pack's
    `check_floors` (FLOOR_KEYS), where the colour checks fail instead of the core's own."""
    floors = floors or {}
    n = len(colors)
    pl = list(combinations(range(n), 2)) if pairs == "all" else [(i, i + 1) for i in range(n - 1)]
    out = []
    off = [(c, round(oklch(c)[0], 3)) for c in colors if not BAND[0] <= oklch(c)[0] <= BAND[1]]
    out.append(Check("lightness band", "warn" if off else "pass", f"outside {BAND}: {off}" if off else "ok", WARNING))
    low = [(c, round(oklch(c)[1], 3)) for c in colors if oklch(c)[1] < CHROMA_FLOOR]
    out.append(Check("chroma floor", "warn" if low else "pass", f"below {CHROMA_FLOOR}: {low}" if low else "ok",
                     WARNING))
    cvd = min((delta_e(colors[i], colors[j], k), k, colors[i], colors[j]) for i, j in pl for k in ("protan", "deutan"))
    state = _state(cvd[0], CVD_TARGET, floors.get("cvd", CVD_FLOOR))
    out.append(Check(f"CVD separation ({pairs})", state, f"worst {cvd[2]}-{cvd[3]} dE {cvd[0]:.1f} ({cvd[1]})"))
    nv = min((delta_e(colors[i], colors[j]), colors[i], colors[j]) for i, j in pl)
    out.append(Check(f"normal vision ({pairs})", _state(nv[0], NORMAL_FLOOR, floors.get("normal")),
                     f"worst {nv[1]}-{nv[2]} dE {nv[0]:.1f}"))
    weak = [(c, round(contrast(c, surface), 2)) for c in colors if contrast(c, surface) < CONTRAST_MIN]
    out.append(Check("contrast vs surface", "relief" if weak else "pass",
                     f"below {CONTRAST_MIN}:1 (needs labels or gaps): {weak}" if weak else "ok"))
    gl = min((abs(grey_lightness(a) - grey_lightness(b)), a, b) for a, b in neighbours or zip(colors, colors[1:]))
    out.append(Check("greyscale neighbours", _state(gl[0], GREY_MIN_DL, floors.get("greyscale")),
                     f"closest {gl[1]}-{gl[2]} dL* {gl[0]:.2f}"))
    return out


# --- Margins ------------------------------------------------------------------------------------------------

@dataclass
class MarginCheck:
    bands_mm: dict         # blank band on each side of the saved image: left, right, top, bottom (mm)
    max_mm: float

    @property
    def ok(self) -> bool:
        return all(v <= self.max_mm + 1e-9 for v in self.bands_mm.values())

    def as_dict(self) -> dict:
        return {"bands_mm": {k: round(v, 2) for k, v in self.bands_mm.items()}, "max_mm": self.max_mm, "ok": self.ok}


def margins(png: bytes, dpi: float, max_mm: float, white: int = 250, skip_top_px: int = 0) -> MarginCheck:
    """The blank band on each side of a saved PNG, in mm at `dpi`: the outermost rows and columns whose pixels are
    all near-white (every channel >= `white`), so the faintest ink (a context fill, a light grid line) counts as
    content. margins fit the content; a band wider than `max_mm` breaks the rule. `skip_top_px` rows at the
    top (the full-width top rule) are left out, so the rule never hides a blank band at the sides; the top
    band is then 0 (the rule is the top edge; the band under it is the masthead's, by design)."""
    from PIL import Image
    a = np.asarray(Image.open(io.BytesIO(png)).convert("RGB"))[skip_top_px:]
    ink = (a < white).any(axis=2)
    h, w = ink.shape
    rows, cols = np.flatnonzero(ink.any(axis=1)), np.flatnonzero(ink.any(axis=0))
    mm = 25.4 / dpi
    if not len(rows):
        return MarginCheck({"left": w * mm, "right": w * mm, "top": h * mm, "bottom": h * mm}, max_mm)
    return MarginCheck({"left": cols[0] * mm, "right": (w - 1 - cols[-1]) * mm,
                        "top": 0.0 if skip_top_px else rows[0] * mm,  # with a top rule, the rule is the top edge
                        "bottom": (h - 1 - rows[-1]) * mm}, max_mm)


# --- Print size ----------------------------------------------------------------------------------------------------

@dataclass
class PrintCheck:
    width_mm: float        # size of the saved image (tight bounding box, as export.save writes it)
    height_mm: float
    scale: float           # factor the image is scaled by to fit the print box (<= 1)
    min_pt: float          # smallest text at print size
    small: list            # (text, pt at print size) under the floor
    floor_pt: float

    @property
    def ok(self) -> bool:
        return not self.small

    def as_dict(self) -> dict:
        return {"saved_mm": [round(self.width_mm, 1), round(self.height_mm, 1)], "scale": round(self.scale, 3),
                "min_pt": round(self.min_pt, 2), "floor_pt": self.floor_pt, "ok": self.ok,
                "small": [[t, round(s, 2)] for t, s in self.small[:10]]}


def print_size(fig, width_mm: float, max_height_mm: float, floor_pt: float = 6.0, pad_in: float = 0.02) -> PrintCheck:
    """Every visible text of the figure, in points, once the saved image (tight box + pad, as savefig writes it)
    is fitted into width_mm x max_height_mm (never enlarged). Texts tagged gid='tg-stamp' (draft stamps, left
    out of final versions) are not counted."""
    from matplotlib.text import Text

    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    bb = fig.get_tightbbox(r)
    w_in, h_in = bb.width + 2 * pad_in, bb.height + 2 * pad_in
    scale = float(min(1.0, width_mm / 25.4 / w_in, max_height_mm / 25.4 / h_in))
    hidden = set()  # axis texts of axes drawn without axes (maps): never rendered
    for ax in fig.axes:
        if not ax.axison:
            for axis in (ax.xaxis, ax.yaxis):
                hidden |= {id(axis.label), id(axis.offsetText)}
                for tk in axis.get_major_ticks() + axis.get_minor_ticks():
                    hidden |= {id(tk.label1), id(tk.label2)}
    sizes, small = [], []
    for t in fig.findobj(Text):
        if not t.get_visible() or not t.get_text().strip() or t.get_gid() == "tg-stamp" or id(t) in hidden:
            continue
        if t.axes is not None and not t.get_window_extent(r).overlaps(fig.bbox):
            continue  # a tick label outside the view is never drawn
        if t.get_window_extent(r).width == 0:
            continue
        pt = float(t.get_fontsize() * scale)   # a plain float: details read the same with any numpy
        sizes.append(pt)
        if pt < floor_pt - 1e-6:
            small.append((t.get_text()[:40], pt))
    return PrintCheck(w_in * 25.4, h_in * 25.4, scale, min(sizes) if sizes else float("nan"), small, floor_pt)


# --- A built figure's required checks ----------------------------------------------------------------------------------

# The print box and type floor of a figure whose style profile sets none (`PRINT`): its width, at most this high.
PRINT_DEFAULT = {"max_height_mm": 230.0, "floor_pt": 6.0}


def legend_keys(fig) -> list[tuple[str, str | None]]:
    """[(colour, edge colour or None)] of every legend key of the figure (figure and axes legends), in order, each
    colour once: the categories a reader must tell apart."""
    from matplotlib.collections import Collection
    from matplotlib.colors import to_hex, to_rgba
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    legends = list(fig.legends) + [ax.get_legend() for ax in fig.axes if ax.get_legend() is not None]
    out, seen = [], set()
    for lg in legends:
        for h in getattr(lg, "legend_handles", []):
            face = edge = None
            if isinstance(h, Patch):
                fc, ec = h.get_facecolor(), h.get_edgecolor()
                face = to_hex(fc) if fc[3] > 0 else None
                edge = to_hex(ec) if ec[3] > 0 and h.get_linewidth() > 0 else None
                if face is None:
                    face, edge = edge, None
            elif isinstance(h, Line2D):
                c = h.get_color() if h.get_linestyle() not in ("None", "none", "") else h.get_markerfacecolor()
                if isinstance(c, str) and c.lower() == "none":
                    c = h.get_markeredgecolor()
                face = to_hex(to_rgba(c))
                if h.get_linestyle() in ("None", "none", "") and h.get_markeredgewidth() > 0:  # an open mark's ring
                    ec = to_rgba(h.get_markeredgecolor())                                    # is its outline (0.1.18)
                    edge = to_hex(ec) if ec[3] > 0 and to_hex(ec) != face else None
            elif isinstance(h, Collection):           # scatter keys (PathCollection) and other collections
                fc, ec, lw = h.get_facecolor(), h.get_edgecolor(), h.get_linewidth()
                face = to_hex(fc[0]) if len(fc) and fc[0][3] > 0 else None
                edge = to_hex(ec[0]) if len(ec) and ec[0][3] > 0 and len(lw) and lw[0] > 0 else None
                if face is None:
                    face, edge = edge, None
            if face and face not in seen:
                seen.add(face)
                out.append((face, edge))
    return out


def _neighbours(fig, keys: list[str]) -> list[tuple[str, str]]:
    """The pairs of legend colours that stand side by side: each key and the next one, where a ramp key
    (`kinds.legend.ramp`) starts at its lightest step and ends at its full one, so two ramps' full colours never meet."""
    from matplotlib.colors import to_hex
    first = {to_hex(h._lienzo_ramp[-1]): to_hex(h._lienzo_ramp[0]) for lg in fig.legends
             for h in getattr(lg, "legend_handles", []) if hasattr(h, "_lienzo_ramp")}
    return [(a, first.get(b, b)) for a, b in zip(keys, keys[1:])]


def figure(fig, *, width_mm: float, max_height_mm: float, floor_pt: float, pad_in: float = 0.02,
           surface: str = "#FFFFFF", floors: dict | None = None) -> list[Check]:
    """The required checks of a built figure, and its warnings: minimum type size at print size (`print_size`);
    colour vision and greyscale neighbours of its legend keys (`check_categorical`, every pair); contrast of each
    key against the surface (below CONTRAST_MIN:1 a key passes only with an outline that reaches it). With a pack's
    `floors` (FLOOR_KEYS) the colour checks fail only under them; a key under CONTRAST_MIN:1 with no outline then
    fails only when its dE from the surface is under `surface`, and is told from it by its colour otherwise."""
    floors = floors or {}
    pc = print_size(fig, width_mm, max_height_mm, floor_pt, pad_in=pad_in)
    out = [Check("minimum type size", "pass" if pc.ok else "fail",
                 f"min {pc.min_pt:.2f} pt at print size (floor {floor_pt})"
                 + (f"; under it: {[(t, round(float(s), 2)) for t, s in pc.small[:5]]}" if pc.small else ""))]
    keys = legend_keys(fig)
    if len(keys) >= 2:
        cols = [k for k, _ in keys]
        out += [c for c in check_categorical(cols, pairs="all", surface=surface, neighbours=_neighbours(fig, cols),
                                             floors=floors)
                if c.name != "contrast vs surface"]
    weak = [(k, round(float(contrast(k, surface)), 2)) for k, e in keys
            if contrast(k, surface) < CONTRAST_MIN and not (e and contrast(e, surface) >= CONTRAST_MIN)]
    hard = weak if "surface" not in floors else [w for w in weak if delta_e(w[0], surface) < floors["surface"]]
    if hard:
        tail = "" if "surface" not in floors else f", hardly told from the surface (dE under {floors['surface']})"
        out.append(Check("contrast vs surface", "fail", f"keys below {CONTRAST_MIN}:1 with no outline{tail}: {hard}"))
    elif weak:
        out.append(Check("contrast vs surface", "floor",
                         f"keys below {CONTRAST_MIN}:1 with no outline, told from the surface by colour: {weak}"))
    else:
        out.append(Check("contrast vs surface", "pass", "ok"))
    fig._lienzo_print = pc.as_dict()
    return out


def failures(results: list[Check], excused=lambda check: False) -> list[Check]:
    """The required checks that failed. A failure `excused(check)` accepts (the pack's exception: no worse than recorded) is marked
    `excused` instead and left out."""
    for c in results:
        if c.level == REQUIRED and c.state == "fail" and excused(c):
            c.state = "excused"
    return [c for c in results if c.level == REQUIRED and c.state == "fail"]
