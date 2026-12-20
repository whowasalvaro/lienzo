"""Display copies of an engine SVG for the review page's live examples: the same drawing, light enough to load and
made only of shapes a browser can recolour one by one. The engine's own files are never touched."""

from __future__ import annotations

import base64
import io
import math
import re

import numpy as np
from PIL import Image

_IMAGE = re.compile(r"<image [^>]*?/>", re.S)
_DATA = re.compile(r"base64,([^\"]*)\"")
_PATH = re.compile(r' d="([^"]*)"')
_STEP = re.compile(r"([A-Za-z])([^A-Za-z]*)")


def _runs(a: np.ndarray) -> np.ndarray:
    """Start of every run of equal rows of `a` (and its length at the end)."""
    change = np.flatnonzero((a[1:] != a[:-1]).reshape(len(a) - 1, -1).any(axis=1)) + 1
    return np.concatenate([[0], change, [len(a)]])


def _pixels(image: str) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(_DATA.search(image).group(1)))).convert("RGBA"))


def _cells(image: str, cut_as: str) -> str:
    """One <image> of a matrix as a group of rectangles, one per run of equal cells in a row of the image `cut_as`, in
    the same place."""
    def number(name: str, default: float) -> float:
        m = re.search(rf' {name}="([-\d.]+)"', image)
        return float(m.group(1)) if m else default
    png, cut = _pixels(image), _pixels(cut_as)
    h, w = png.shape[:2]
    x0, y0 = number("x", 0), number("y", 0)
    sx, sy = number("width", w) / w, number("height", h) / h
    place = re.search(r' transform="([^"]*)"', image)
    out = []
    rows = _runs(cut)
    for a, b in zip(rows, rows[1:]):
        cols = _runs(cut[a])
        for c, d in zip(cols, cols[1:]):
            r, g, bl, alpha = png[a, c]
            if alpha:
                out.append(f'<rect x="{x0 + c * sx:.6g}" y="{y0 + a * sy:.6g}" width="{(d - c) * sx:.6g}" '
                           f'height="{(b - a) * sy:.6g}" style="fill: #{r:02x}{g:02x}{bl:02x}"/>')
    return f'<g shape-rendering="crispEdges"{place.group(0) if place else ""}>' + "".join(out) + "</g>"


def vectorise(svg: str, cut_as: str | None = None) -> str:
    """`svg` with every raster matrix as rectangles, which take a colour as any other mark does; cut as in `cut_as`
    (the same figure in other colours), so the two compare rectangle by rectangle."""
    cuts = iter(_IMAGE.findall(cut_as or svg))
    return _IMAGE.sub(lambda m: _cells(m.group(0), next(cuts)), svg)


def compact(svg: str, step: float = 0.01) -> str:
    """`svg` with its path data rounded to multiples of `step` (points) and the line points that then repeat the one
    before left out. Neighbouring shapes round their shared border alike, so no gap opens between them."""
    digits = max(1, -math.floor(math.log10(step)))

    def number(x: str) -> str:
        text = f"{round(float(x) / step) * step:.{digits}f}".rstrip("0").rstrip(".")
        return "0" if text == "-0" else text

    def path(m):
        out, last, steps = [], None, _STEP.findall(m.group(1))
        for k, (command, args) in enumerate(steps):
            xy = [number(v) for v in args.split()]
            ends = k + 1 == len(steps) or steps[k + 1][0] != "L"
            if command == "L" and xy == last and not (ends and out[-1][0] == "M"):   # a dot keeps its one line
                continue
            out.append(" ".join([command, *xy]))
            last = xy[-2:]
        return f' d="{" ".join(out)}"'
    return _PATH.sub(path, svg)
