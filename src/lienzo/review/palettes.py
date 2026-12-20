"""The review page's colour tab: the pack's Custom, greyscale where it chose no palette, the palettes it may take for each role, and, when the pack has a review module (`pack.optional("review")`),
its colour proposals, the map from a figure's colour roles to the page's palette rows (`paint`) and its texts. Each
palette row names what each colour stands for (`names`), so a comment on a colour can quote it."""

from __future__ import annotations

import json
from pathlib import Path

from lienzo import pack
from lienzo import proposals as published
from lienzo.style import custom as cu


def options(offered: list[dict] | None = None) -> list[dict]:
    """The palettes Custom offers for each role: `offered` (default: the pack's own palettes for Custom, its adapted
    module's OPTIONS, else its custom module's, e.g. a blank pack's published palettes), then, when the pack has a Custom, its own palette for
    every role it chose, the default of that role. A role with no palette chosen is greyscale.
    [{key, name, role, theme, colors[, default]}]"""
    own, mod = pack.custom_palette(), pack.custom_module()
    if offered is None:
        offered = getattr(pack.optional("adapted"), "OPTIONS", None) or getattr(mod, "OPTIONS", [])
    return [{**o, "default": False} for o in offered] + ([
        {"key": "custom", "name": "Custom", "role": r, "default": True, "theme": own.themes[r], "colors": cols}
        for r, cols in own.roles().items() if own.themes[r] != cu.GREY_NAME] if own is not None else [])


def _review():
    """The pack's review module (its proposals on the page), or None."""
    return pack.optional("review")


def custom_options() -> list[dict]:
    """The palettes Custom offers beside the proposals for each role, with what each colour stands for (`names`), its
    subjects and source: [{key, name, role, theme, colors, names, subjects, source, default}]. The pack's review
    module gives them when it has one; otherwise its Custom's roles and the library's descriptions."""
    if _review() is not None:
        return _review().custom_options()
    own, mod = pack.custom_palette(), pack.custom_module()
    names = {r: cu.names(n, kind, r) for r, (n, kind) in (mod.ROLES if mod is not None else {}).items()}
    return [{**o, "default": bool(o.get("default")), "names": names[o["role"]],
             "subjects": list(own.colour_subjects[o["role"]]) if o["key"] == "custom"
             else list(o.get("subjects") or [""] * len(o["colors"])), "source": o.get("source", "")}
            for o in options()]


def grey() -> dict:
    """{role: greys} a Custom role shows when no palette is chosen for it (the roles of the pack's Custom)."""
    mod = pack.custom_module()
    return {r: cu.grey(n, kind) for r, (n, kind) in (mod.ROLES if mod is not None else {}).items()}


def payload() -> list[dict]:
    """[{key, name, character, version, roles, checks}]: the pack's colour proposals (its review module), or none."""
    return _review().payload() if _review() is not None else []


def paint() -> dict:
    """How a figure's colour roles map to the page's palette rows, for the live examples (the pack's, none: {})."""
    return dict(getattr(_review(), "PAINT", {}))


def custom_payload() -> dict:
    """Custom, the default combination: its checks (the engine's and the pack's own rules, e.g. a harmony rule)
    and every colour it changed, old -> new and why, for the page's Custom panel. the pack's own texts for that
    panel (`PAGE` in its custom module: character, eyebrow, changes_note); without them the page says something
    neutral."""
    mod, own, pr = pack.custom_module(), pack.custom_palette(), pack.optional("proposals")
    if own is None:
        return {"checks": [], "changes": []}
    extra = mod.harmony(own) if hasattr(mod, "harmony") else []
    return {"checks": (pr.report(own) if pr is not None else []) + extra,
            "changes": mod.changes() if mod is not None and hasattr(mod, "changes") else [],
            **dict(getattr(mod, "PAGE", {}))}


def amount_l() -> tuple[float, float]:
    """The amount ramps' lightness at v = 0 and v = 1 (the base profile's AMOUNT_L): a region ramp starts at the first.
    A pack with no base profile (a blank pack): the greyscale ramp's."""
    return pack.base_profile().AMOUNT_L if pack.has_base() else cu._RAMP_L


def wada() -> list[list[str]]:
    """[[name, hex]] of the 159 colours of Wada's dictionary (wada/colors.json), for the nearest named colours
    the colour editor offers."""
    data = json.loads((Path(__file__).with_name("wada") / "colors.json").read_text(encoding="utf-8"))
    return [[c["name"], c["hex"].upper()] for c in data]


def sources() -> list[dict]:
    """The publications behind the proposals: [{name, citation, url, licence}]; the address without its scheme, as text,
    since the page loads nothing from the web."""
    return [{"name": k, "citation": c, "url": u.split("://", 1)[-1], "licence": lic}
            for k, (c, u, lic) in published.SOURCES.items()]
