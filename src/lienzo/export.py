"""Write a figure: image files, a caption file and a sidecar with fingerprints of inputs, code and outputs."""

from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from lienzo import REPO_ROOT, spacing, versions
from lienzo.inputs import root_path
from lienzo.registry import Spec
from lienzo.style import checks


PAD_IN = 0.02  # margin around the tight bounding box (inches): the saved image is the figure's size, not more
# , strict: margins fit the content. The blank band on any side of the saved image may not exceed this (mm): the
# padding above (0.5 mm) plus the empty part of a text line's box (its descent, at most 0.7 mm at 6.5-7 pt); checked
# on every build (checks.margins).
MARGIN_MAX_MM = 1.2
# No creation dates in SVG/PDF metadata. (SVG clip-path and image ids stay random while svg.hashsalt is unset.)
STABLE_METADATA = {"svg": {"Date": None}, "pdf": {"CreationDate": None, "ModDate": None}}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _commit() -> str:
    try:
        out = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(REPO_ROOT), "status", "--porcelain"],
                               capture_output=True, text=True, check=True).stdout.strip()
        return out + ("-dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def destination(spec: Spec, out_root: Path | None = None) -> Path:
    """Output folder; a run with switches off their defaults writes to a variant subfolder, never over the default."""
    from lienzo import style
    style.apply(spec.style)
    tag = style.variant_tag(spec.style)
    if out_root is not None:
        return out_root / spec.work / tag if tag else out_root / spec.work
    if tag:
        return REPO_ROOT / "out" / spec.work / "variants" / tag
    if spec.output:
        return root_path(spec.output)
    return REPO_ROOT / "out" / spec.work


def fill(text: str, numbers: dict | None) -> str:
    """Put the numbers a build computed into its caption: each `{{key}}` becomes numbers[key] (already formatted by
    the figure). A placeholder without a number stays visible, so a caption never states a number nobody computed."""
    if not numbers:
        return text
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(numbers.get(m.group(1), m.group(0))), text)


def _repository() -> str:
    """The workspace's repository name in a caption's code line (`repository` in config/workspace.yaml)."""
    from lienzo import setting
    return setting("repository", REPO_ROOT.name)


def auto_numbers(spec: Spec, numbers: dict | None, fig=None) -> dict | None:
    """Numbers every caption of a profiled figure may cite besides the build's own: the project's (`caption_numbers`
    hook, e.g. a switch's effect in words)."""
    from lienzo import projects
    if spec.style == "house":
        return numbers
    hook = projects.hook(spec.work, "caption_numbers")
    out = dict(numbers or {})
    return hook(out, spec, fig) if hook is not None else out


def style_fill(text: str, numbers: dict | None) -> str:
    from lienzo import style
    return style.journal_text(fill(text, numbers))


def caption_of(spec: Spec, fig: plt.Figure | None = None) -> str:
    """The caption as built: numbers filled, panel references in the profile's panel-label format."""
    from lienzo import style
    style.apply(spec.style)
    return style.journal_text(style.panel_refs(fill(spec.caption, figure_numbers(fig) if fig is not None else None)))


class MarginError(ValueError):
    pass


def rule_rows(dpi: float) -> int:
    """Pixel rows the top rule may take at the top of a saved image."""
    from lienzo.kinds.signature import RULE_PT
    return int(np.ceil(RULE_PT / 72 * dpi)) + 1


def save_box(fig: plt.Figure) -> dict:
    """Savefig's box: the content's ink plus PAD_IN on every side; on a figure with a top rule (bold) the top edge
    is the rule's own (no white above it, cut 0.1 pt inside its edge so the first pixel row is ink).
: the box is measured on the ink, not on the artists' boxes, so every figure has the same
    outer margin: a text's box carries blank above and below its letters, and matplotlib's tight box leaves out the
    boxes drawn around texts (the panel-letter chips), which lost their padding at the figure's edge."""
    from matplotlib.text import Text
    from matplotlib.transforms import Bbox

    from lienzo import spacing
    dpi = spacing.dpi()
    old = fig.dpi
    fig.set_dpi(dpi)  # measured at the PNG's dpi (text hinting depends on it)
    try:
        r = fig.canvas.get_renderer()
        fig.draw(r)  # places the text boxes
        boxes = [fig.get_tightbbox(r)] + [
            t.get_bbox_patch().get_window_extent(r).transformed(fig.dpi_scale_trans.inverted())
            for t in fig.findobj(Text) if t.get_visible() and t.get_text() and t.get_bbox_patch() is not None]
    finally:
        fig.set_dpi(old)
    rule = getattr(fig, "_lienzo_rule", None)
    outer = Bbox.union(boxes).padded(0.1)  # every artist inside, with room
    if rule is not None:
        from lienzo.kinds.signature import RULE_PT
        top = rule * fig.get_figheight() + (RULE_PT / 2 - 0.1) / 72
        outer = Bbox.from_extents(outer.x0, outer.y0, outer.x1, top)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches=outer)
    ink = spacing.ink_mask(buf.getvalue())
    if rule is not None:  # the rule spans the image: the sides are the content's below it
        ink[: rule_rows(dpi)] = False
    rows, cols = np.flatnonzero(ink.any(axis=1)), np.flatnonzero(ink.any(axis=0))
    x0, x1 = outer.x0 + cols[0] / dpi - PAD_IN, outer.x0 + (cols[-1] + 1) / dpi + PAD_IN
    y0 = outer.y1 - (rows[-1] + 1) / dpi - PAD_IN
    y1 = top if rule is not None else outer.y1 - rows[0] / dpi + PAD_IN
    return {"bbox_inches": Bbox.from_extents(x0, y0, x1, y1)}


_WARNED_OLD_NUMBERS: set = set()


def figure_numbers(fig) -> dict | None:
    """The numbers the figure handed over with `lienzo.caption_numbers`; the older attribute `fig._tg_numbers` is still
    read, with a one-time warning that the form is deprecated."""
    numbers = getattr(fig, "_lienzo_numbers", None)
    old = getattr(fig, "_tg_numbers", None)
    if old is not None:
        if not _WARNED_OLD_NUMBERS:
            import sys
            _WARNED_OLD_NUMBERS.add(True)
            print("lienzo: `fig._tg_numbers = {...}` is deprecated; use `lienzo.caption_numbers(fig, {...})`",
                  file=sys.stderr)
        numbers = {**old, **(numbers or {})}
    return numbers


def save(fig: plt.Figure, spec: Spec, fingerprints: dict[str, str], out_root: Path | None = None) -> list[Path]:
    """Save every format, the caption (<id>.md) and the sidecar (<id>.json). Returns the written paths. A figure hands
    the numbers its caption states to `lienzo.caption_numbers(fig, {key: formatted text})`; they fill the caption's
    `{{key}}` placeholders and are kept in the sidecar's `numbers`; a table it hands to `lienzo.data_table` is written
    beside the images as `<id>-<name>.csv`. The PNG is rendered first and its margins checked:
    a figure with a blank band wider than MARGIN_MAX_MM on any side raises MarginError and writes nothing."""
    buf = io.BytesIO()
    box = save_box(fig)
    fig.savefig(buf, format="png", **box)
    png = buf.getvalue()
    dpi = plt.rcParams["savefig.dpi"]
    dpi = fig.dpi if dpi == "figure" else dpi
    skip = rule_rows(dpi) if getattr(fig, "_lienzo_rule", None) is not None else 0  # check the sides below the rule
    mc = checks.margins(png, dpi, MARGIN_MAX_MM, skip_top_px=skip)
    fig._lienzo_margins = mc.as_dict()
    if not mc.ok:
        plt.close(fig)
        raise MarginError(f"{spec.id}: blank band beyond {MARGIN_MAX_MM} mm: "
                          + ", ".join(f"{k} {v:.1f}" for k, v in mc.bands_mm.items() if v > MARGIN_MAX_MM))
    try:  # the one top gap and plot-to-legend gap, measured on this PNG's ink
        fig._lienzo_spacing = spacing.check(fig, png, skip if skip else None)
    except spacing.SpacingError as e:
        plt.close(fig)
        raise spacing.SpacingError(f"{spec.id}: {e}") from None
    folder = destination(spec, out_root)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for fmt in spec.formats:
        p = folder / f"{spec.id}.{fmt}"
        if fmt == "png":
            p.write_bytes(png)
        else:
            fig.savefig(p, **box, metadata=STABLE_METADATA.get(fmt))
        written.append(p)
    for name, frame in getattr(fig, "_lienzo_tables", {}).items():
        p = folder / f"{spec.id}-{name}.csv"
        frame.write_csv(p)
        written.append(p)
    numbers = auto_numbers(spec, figure_numbers(fig), fig)
    fig._lienzo_numbers = numbers
    text = caption_of(spec, fig)
    plt.close(fig)
    commit = _commit()
    caption = folder / f"{spec.id}.md"
    caption.write_text(
        f"# {spec.title}\n\n{text}\n\n"
        f"- Message: {style_fill(spec.message, numbers)}\n- Inputs: {', '.join(f'{k} ({v})' for k, v in fingerprints.items())}\n"
        f"- Code: {_repository()} `projects/{spec.work}/figures/{spec.id}.py` at {commit}\n",
        encoding="utf-8")
    side = folder / f"{spec.id}.json"
    side.write_text(json.dumps({
        "id": spec.id, "status": spec.status, "engine": versions.current(), "commit": commit,
        "built": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "inputs": fingerprints, "code_sha256": _sha(spec.module), "style": spec.style,
        "stamp": getattr(fig, "_lienzo_stamped", None), "print": getattr(fig, "_lienzo_print", None),
        "checks": getattr(fig, "_lienzo_checks", None),
        "margins": getattr(fig, "_lienzo_margins", None), "spacing": getattr(fig, "_lienzo_spacing", None),
        "numbers": numbers, "switches": getattr(fig, "_lienzo_switches", None),
        "outputs": {p.name: _sha(p) for p in written},
    }, indent=1), encoding="utf-8")
    return written + [caption, side]
