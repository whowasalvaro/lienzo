"""One vertical spacing in every figure, measured on the ink as the PNG shows it.

- **Top:** from the lower edge of the top rule to the first ink below it, `TOP_GAP_MM` (the tight head of Fig. 5,
  which the reviewer preferred): the masthead sets the rule there (`signature.masthead`), so blank the layout leaves above
  the content (a map's globe in a taller box) is cut.
- **Legend:** from the lowest ink of the plots (tick labels, axis titles, a map's globe) to the highest ink of the
  bottom legend, `LEGEND_GAP_MM`: `fit_legend` moves the legend there.
- **Sides and bottom:** the outer padding of (`export.PAD_IN`, at most `export.MARGIN_MAX_MM`).

Both gaps are measured on a raster at the PNG's dpi (pixels with every channel >= `WHITE` are blank, as in
`checks.margins`) and checked on every build: a gap off its value by more than `TOL_MM` stops the figure."""

from __future__ import annotations

import io

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.transforms import Bbox

TOP_GAP_MM = 1.5      # rule to first ink
LEGEND_GAP_MM = 3.0   # plots' lowest ink to the legend's highest ink
TOL_MM = 0.15         # under two pixels at 300 dpi
WHITE = 250


class SpacingError(ValueError):
    pass


def dpi() -> float:
    d = plt.rcParams["savefig.dpi"]
    return 100.0 if d == "figure" else float(d)


def ink(fig, hide=(), above_in: float = 0.0) -> np.ndarray:
    """Rows x columns of the whole figure, and `above_in` inches over it, at the PNG's dpi, True where a pixel is ink;
    artists in `hide` left out."""
    was = [(a, a.get_visible()) for a in hide]
    for a, _ in was:
        a.set_visible(False)
    try:
        buf = io.BytesIO()
        w, h = fig.get_size_inches()
        fig.savefig(buf, format="png", dpi=dpi(), bbox_inches=Bbox([[0, 0], [w, h + above_in]]))
    finally:
        for a, v in was:
            a.set_visible(v)
    return ink_mask(buf.getvalue())


def ink_mask(png: bytes) -> np.ndarray:
    """True where a pixel of the PNG is ink: any colour channel under WHITE, not transparent."""
    from PIL import Image
    a = np.asarray(Image.open(io.BytesIO(png)).convert("RGBA"))
    return (a[..., :3] < WHITE).any(axis=2) & (a[..., 3] > 0)


def bottom_legends(fig) -> list:
    return [lg for lg in fig.legends if getattr(lg, "_lienzo_bottom", False)]


def legend_gap_px(fig, legends) -> tuple[int, int] | None:
    """(blank rows between the plots' lowest ink and the legend's highest ink, figure height in rows)."""
    rest = ink(fig, hide=legends)
    keys = ink(fig) & ~rest
    rows_k = np.flatnonzero(keys.any(axis=1))
    if not len(rows_k):
        return None
    above = np.flatnonzero(rest[: rows_k[0]].any(axis=1))
    if not len(above):
        return None
    return int(rows_k[0] - above[-1] - 1), rest.shape[0]


def fit_legend(fig) -> None:
    """Move the bottom legend so that LEGEND_GAP_MM of blank separate it from the plots' lowest ink. The shift is
    a whole number of pixels, so the legend's raster is the same before and after. Leaves `fig._lienzo_spacing`."""
    legends = bottom_legends(fig)
    if not legends:
        return
    gap = legend_gap_px(fig, legends)
    if gap is None:
        return
    blank, rows = gap
    shift = blank - round(LEGEND_GAP_MM / 25.4 * dpi())  # rows to move up (negative: down)
    for lg in legends:
        bb = lg.get_bbox_to_anchor().transformed(fig.transFigure.inverted())
        lg.set_bbox_to_anchor((bb.x0, bb.y0 + shift / rows, bb.width, bb.height), transform=fig.transFigure)
    blank, _ = legend_gap_px(fig, legends)
    fig._lienzo_spacing = {"legend_mm": round(blank * 25.4 / dpi(), 2)}


def ink_top_in(fig, hide=()) -> float | None:
    """Height of the figure's highest ink above its lower edge, in inches; None for an empty figure."""
    m = ink(fig, hide)
    if m[0].any():        # it reaches the canvas's edge: a panel letter's chip may go on above it
        m = ink(fig, hide, above_in=0.2)
    rows = np.flatnonzero(m.any(axis=1))
    return None if not len(rows) else (m.shape[0] - rows[0]) / dpi()


def top_gap_mm(png: bytes, rule_px: int) -> float:
    """Blank under the top rule of a saved PNG, in mm: rows after the rule's ink (the first `rule_px` rows at most)
    up to the first ink."""
    rows = ink_mask(png).any(axis=1)
    r = 0
    while r < min(rule_px, len(rows)) and rows[r]:
        r += 1
    nxt = np.flatnonzero(rows[r:])
    return (nxt[0] if len(nxt) else len(rows) - r) * 25.4 / dpi()


def check(fig, png: bytes, rule_px: int | None) -> dict:
    """The figure's gaps against, as the sidecar keeps them; raises SpacingError when one is off."""
    out = dict(getattr(fig, "_lienzo_spacing", {}))
    if rule_px is not None:
        out["top_mm"] = round(top_gap_mm(png, rule_px), 2)
    want = {"top_mm": TOP_GAP_MM, "legend_mm": LEGEND_GAP_MM}
    off = {k: v for k, v in out.items() if abs(v - want[k]) > TOL_MM}
    out["ok"] = not off
    if off:
        raise SpacingError(", ".join(f"{k} {v:.2f} (want {want[k]})" for k, v in off.items()))
    return out
