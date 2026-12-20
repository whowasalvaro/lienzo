"""0.1.16: where a colour of a palette is. Selecting it on the review page leaves its marks in the example figure as they
are, pales the rest and boxes each place, the box never under 22 px, so a mark of one pixel is found; buttons enlarge
one place after another; a figure without the colour says so and offers one that uses it. A colour derived from a
palette's, a label on a coloured cell and a matrix cell follow a proposed colour as every other mark does. The panel
letters' ink is centred in its chip."""

import base64
import io
import json
import re
import shutil
import subprocess

import numpy as np
import pytest
from PIL import Image

from lienzo.review import display, static
from test_page_menu import FIGURES, SIZES, _draw
from test_page_rail import needs_browser

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="Node is not installed")

# Two figures of the palette A (a, b, c, d): f2 paints a (a wide bar, a label on it and one mark of a pixel) and b; f5, c
SVG = {"demo-f2": """<svg width="200pt" height="100pt" viewBox="0 0 200 100"><defs><clipPath id="k"><rect x="0" y="0" width="200" height="100"/></clipPath></defs>
  <path id="bar" d="M 10 10 L 90 10 L 90 30 L 10 30 z" style="fill: #284cac" data-f="cat|a|"/>
  <text id="label" x="20" y="24" style="fill: #ffffff; font-size: 8px" data-i="contrast;cat|a|">12</text>
  <path id="dot" d="M 180 80 L 180.3 80 L 180.3 80.3 L 180 80.3 z" style="fill: #284cac" data-f="cat|a|"/>
  <path id="out" clip-path="url(#k)" d="M 300 10 L 310 10 L 310 20 z" style="fill: #284cac" data-f="cat|a|"/>
  <path id="other" d="M 10 60 L 90 60 L 90 80 L 10 80 z" style="fill: #66bef9; opacity: 0.9" data-f="cat|b|"/></svg>""",
       "demo-f5": """<svg viewBox="0 0 200 100"><path d="M 10 10 L 90 10 L 90 30 z" style="fill: #ba832d" data-f="cat|c|"/></svg>"""}
ROLES = {"demo-f2": {"cat|a|": 3, "cat|b|": 1}, "demo-f5": {"cat|c|": 1}}
EXAMPLES = {i: {"rows": {"A": sum(r.values())}, "live": ["A"], "roles": r, "url": f"{i}.js"} for i, r in ROLES.items()}
PAINT = {"ink": "#333333", "cat": {"row": "A", "by": "name"}}
DRIVE = r"""<script>
setTimeout(async () => {
  window.requestAnimationFrame = (f) => setTimeout(f, 16);               // virtual time draws no frames of its own
  const q = (s) => document.querySelector(s), out = {}, wait = () => new Promise((r) => setTimeout(r, 60));
  const well = async (i) => { q(`#pal-0 .well[data-pos="${i}"]`).click(); await wait(); };
  const svg = () => q("#exfig-0 svg"), dim = () => [...svg().querySelectorAll(".dim")].map((n) => n.id).filter(Boolean);
  const rings = () => [...svg().querySelectorAll(".ring")].map((n) => { const r = n.getBoundingClientRect(), s = svg().getBoundingClientRect();
    return { w: r.width, h: r.height, inside: r.left >= s.left - 1 && r.right <= s.right + 1 && r.top >= s.top - 1 && r.bottom <= s.bottom + 1 }; });
  const words = () => q("#exloc-0").innerText.replace(/\s+/g, " ").trim();
  out.first = q("#exsel-0").value; out.idle = words();
  out.used = [...document.querySelectorAll("#pal-0 .use")].map((u) => !u.hidden);
  await well(1);
  out.one = { words: words(), dim: dim(), rings: rings(), paled: getComputedStyle(svg().querySelector("#other")).opacity,
              menu: [...q("#exsel-0").options].map((o) => o.textContent.endsWith("without colour 1")) };
  q('#exloc-0 [data-step="1"]').click(); q('#exloc-0 [data-step="1"]').click();
  const d = svg().querySelector("#dot").getBoundingClientRect();
  out.near = { words: words(), dot: d.width, rings: rings().filter((r) => r.inside).length, whole: svg().getAttribute("viewBox") !== "0 0 200 100" };
  q('#exloc-0 [data-step="0"]').click(); out.back = svg().getAttribute("viewBox");
  const ink = () => getComputedStyle(svg().querySelector("#label")).fill, before = ink();
  const turns = async (from) => { for (let i = 0; i < 40 && ink() === from; i++) await wait(); };
  q("#hexin-0").value = "#FFE08A"; q("#hexin-0").onchange(); await turns(before);
  out.edit = { bar: getComputedStyle(svg().querySelector("#bar")).fill, before, after: ink(), still: rings().length };
  q("#reset-0").onclick(); await turns("rgb(51, 51, 51)"); out.reset = [getComputedStyle(svg().querySelector("#bar")).fill, ink()];
  await well(1); out.off = { dim: dim().length, rings: rings().length };
  await well(3); out.absent = words(); q("#exloc-0 [data-go]").click(); await wait(); out.went = [q("#exsel-0").value, words()];
  await well(4); out.nowhere = words();
  const box = (s) => q(s).getBoundingClientRect();
  out.order = [box(".pwells").top, box(".pex").top, box(".pleft").top]; out.fits = document.documentElement.scrollWidth <= innerWidth;
  out.errors = window.__errors;
  document.body.insertAdjacentHTML("beforeend", `<pre id="geom">${JSON.stringify(out).replace(/&/g, "&amp;").replace(/</g, "&lt;")}</pre>`);
}, 900);
</script>"""


@needs_browser
@SIZES
def test_a_selected_colour_is_shown_in_the_figure(tmp_path, size):
    for i, svg in SVG.items():
        (tmp_path / f"{i}.js").write_text(f"(window.TG_EX = window.TG_EX || {{}})[{json.dumps(i)}] = {json.dumps(svg)};", encoding="utf-8")
    g = _draw(tmp_path, size, "#proposal-p1", drive=DRIVE, examples=EXAMPLES, paint=PAINT,
              figures=[{**f, "versions": []} for f in FIGURES])
    assert not g["errors"]
    assert g["first"] == "demo-f2" and g["used"] == [True, True, False, False] and "Select a colour" in g["idle"]
    one = g["one"]
    assert "paints 2 marks of F2" in one["words"] and "2 places" in one["words"]          # the clipped one is not drawn
    assert one["dim"] == ["other"] and float(one["paled"]) < 0.2 and one["menu"] == [False, True]
    assert len(one["rings"]) == 2 and all(r["w"] >= 21 and r["h"] >= 21 and r["inside"] for r in one["rings"])
    assert "2 of 2" in g["near"]["words"] and g["near"]["dot"] > 5 and g["near"]["rings"] == 1 and g["near"]["whole"]
    assert g["back"] == "0 0 200 100"
    assert g["edit"] == {"bar": "rgb(255, 224, 138)", "before": "rgb(255, 255, 255)", "after": "rgb(51, 51, 51)", "still": 2}
    assert g["reset"] == ["rgb(40, 76, 172)", "rgb(255, 255, 255)"] and g["off"] == {"dim": 0, "rings": 0}
    assert g["absent"].startswith("F2 does not use colour 3 (c).") and "Show F5" in g["absent"]
    assert g["went"][0] == "demo-f5" and "paints 1 mark of F5" in g["went"][1]
    assert "No other figure on this page does either" in g["nowhere"] and g["fits"]
    if size.startswith("500"):
        assert g["order"] == sorted(g["order"])                                           # colours, figure, then the editor


@needs_node
def test_a_derived_pair_keeps_apart_as_its_rule_says(tmp_path):
    from lienzo.style import checks
    model = re.search(r'<script id="tg-model">(.*?)</script>', static.PAGE.read_text(encoding="utf-8"), re.S).group(1)
    (tmp_path / "m.js").write_text(model, encoding="utf-8")
    rule = {"chroma": [0, 0.04], "light": [x / 100 for x in (0, 5, -5, 10, -10, 15, 20, 25, 30)], "tints": [0.6, 0.5, 0.7, 0.4],
            "tint": 0.6, "others": ["#4D4D4D", "#FFFFFF"], "min_de": 12, "min_cvd": 6, "min_grey": 0.06}
    run = subprocess.run([NODE, "-e", "const T=require(process.argv[1]);const r=JSON.parse(process.argv[2]);"
                          "console.log(JSON.stringify(['#205795','#000000','#B03A2E'].map((c)=>T.derive(c,r))))",
                          str(tmp_path / "m.js"), json.dumps(rule)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    got = json.loads(run.stdout)
    assert len({p["fill"] for p in got}) == 3                                             # each base gives its own pair
    for p in got:
        pairs = [(p["fill"], p["line"])] + [(x, y) for x in p.values() for y in rule["others"]]
        assert min(checks.delta_e(a, b) for a, b in pairs) >= rule["min_de"] - 0.1
        assert min(checks.delta_e(a, b, k) for a, b in pairs for k in ("protan", "deutan")) >= rule["min_cvd"] - 0.1


def test_a_matrix_becomes_rectangles_in_its_place():
    cells = np.zeros((2, 3, 4), dtype="uint8")
    cells[0], cells[1, 0] = (40, 76, 172, 255), (102, 190, 249, 255)                      # a row of one colour; one cell
    buf = io.BytesIO()
    Image.fromarray(cells, "RGBA").save(buf, "PNG")
    out = display.vectorise('<svg><g><image xlink:href="data:image/png;base64,%s" id="i" width="3" height="2" '
                            'transform="matrix(2 0 0 5 10 20)"/></g></svg>' % base64.b64encode(buf.getvalue()).decode())
    assert re.findall(r'<rect x="(\S+)" y="(\S+)" width="(\S+)" height="(\S+)" style="fill: (\S+)"/>', out) == [
        ("0", "0", "3", "1", "#284cac"), ("0", "1", "1", "1", "#66bef9")]
    assert 'transform="matrix(2 0 0 5 10 20)"' in out and "<image" not in out


def test_a_compact_copy_keeps_every_mark():
    svg = '<path d="M 1.003 2.001 \nL 1.004 2.002 \nL 9.5 2 \nz" style=""/><path d="M 5 5 \nL 5.01 5 \n"/>'
    assert display.compact(svg, 0.1) == '<path d="M 1 2 L 9.5 2 z" style=""/><path d="M 5 5 L 5 5"/>'


@pytest.mark.parametrize("shape", ["square", "circle"])
def test_panel_letters_ink_is_centred_in_the_chip(shape, monkeypatch):
    import matplotlib.pyplot as plt
    from types import SimpleNamespace

    from lienzo.kinds import signature
    monkeypatch.setattr(signature.pack, "base_profile", lambda: SimpleNamespace(LETTER_CHIP=shape, DATA_INK="#222222"))
    fig, axes = plt.subplots(5, 6, figsize=(7, 6), dpi=300)
    chips = [signature.chip(ax, letter, 8, 6) for ax, letter in zip(axes.flat, "ABCDEFGHIJKLMNOPQRSTUVWXYZ")]
    for ax in axes.flat:
        ax.set_axis_off()
    fig.canvas.draw()
    grey = np.asarray(fig.canvas.buffer_rgba())[..., :3].mean(axis=2)
    plt.close(fig)
    for t in chips:
        b = t.get_bbox_patch().get_window_extent()
        half, cx, cy = b.width * 0.33, (b.x0 + b.x1) / 2, grey.shape[0] - (b.y0 + b.y1) / 2
        part = grey[int(cy - half):int(cy + half) + 1, int(cx - half):int(cx + half) + 1]
        light = (part - part.min()) / (255 - part.min())
        for axis, centre, start in ((1, cy, int(cy - half)), (0, cx, int(cx - half))):
            v = light.max(axis=axis)
            on = np.flatnonzero(v > 0.1)
            ink = start + (on[0] + 1 - v[on[0]] + on[-1] + v[on[-1]]) / 2
            assert abs(ink - centre) <= 0.02 * b.width + 0.1, (t.get_text(), axis, (ink - centre) / b.width)
