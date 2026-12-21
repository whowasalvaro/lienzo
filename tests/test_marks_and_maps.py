"""0.1.17: what every figure draws through the shared marks: the break of a split time axis, the wash over its later years,
legends laid out row by row, maps (countries without a value, one mark per country, a cut globe), class matrices, tick
text, the data table a build writes beside its images and the text of the page's live examples."""

from __future__ import annotations

import re

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import pytest
from shapely.geometry import MultiPolygon, Point, box

import lienzo
from lienzo import cli, registry
from lienzo.kinds import axes, class_matrix, cut_at_split, equal_columns, globe, legend, signature, tick_text
from lienzo.kinds.matrix import classify
from lienzo.kinds.series import break_gaps
from lienzo.review import display
from lienzo.style import checks


@pytest.fixture
def split_1961(monkeypatch):
    """A pack that splits its time axes at 1961 (the tests' blank pack does not)."""
    monkeypatch.setattr(axes, "SPLIT", 1961)
    monkeypatch.setattr(axes, "BREAK", 1960.5)
    monkeypatch.setattr(axes, "SPAN", (1850, 2023))


@pytest.fixture
def fig():
    f = plt.figure(figsize=(7, 4))
    yield f
    plt.close(f)


# --- the break and the wash ---------------------------------------------------------------------------------------------

def _crosses(x) -> bool:
    """Whether a path drawn over `x` has a segment from a year before the split to one after it."""
    x = np.asarray(x, dtype=float)
    return bool(((x[:-1] < 1960.5) & (x[1:] > 1960.5)).any())


def test_no_line_or_fill_crosses_the_split(split_1961, fig):
    years = np.arange(1955, 1966)
    assert _crosses(years)                                                  # as it was drawn
    x, y, two = cut_at_split(years, years * 2.0, np.vstack([years, years]))
    assert not _crosses(x) and len(x) == len(y) == two.shape[1] == len(years) + 1
    assert np.array_equal(y[np.isfinite(x)], years * 2.0)                   # no value moved or added
    assert list(x[~np.isnan(x)][[5, 6]]) == [1960, 1961]                    # each side keeps its own end year
    gx, _ = break_gaps(years, years * 2.0)
    assert not _crosses(gx)
    ax = fig.add_subplot()
    area = ax.fill_between(x, 0, y)
    assert len(area.get_paths()) == 2 and not any(
        p.vertices[:, 0].min() < 1960.5 < p.vertices[:, 0].max() for p in area.get_paths())


def test_an_axis_without_a_split_is_not_cut():
    years = np.arange(1955, 1966)
    assert np.array_equal(cut_at_split(years, years)[1], years) and _crosses(break_gaps(years, years)[0])


def test_the_wash_lies_over_fills_and_under_lines_and_dots(fig):
    ax = fig.add_subplot()
    signature.seam_wash(ax, 0.5, 1.0)
    wash = ax.patches[-1].get_zorder()
    signature.envelope(ax, [0, 1], [np.array([0.0, 1.0]), np.array([1.0, 2.0])])
    from lienzo.kinds import ridgeline
    ridgeline(ax, np.arange(3), [[(np.array([1.0, 2.0, 1.0]), "#888888", 1.0)]])
    assert all(c.get_zorder() < wash for c in ax.collections)
    line, = ax.plot([0, 1], [0, 1])
    assert line.get_zorder() > wash


def test_tick_text_writes_a_typographic_minus():
    assert tick_text(-2) == "\u22122" and tick_text(-10, "+d", "%") == "\u221210%" and tick_text(0.5) == "0.5"
    assert "-" not in tick_text(-0.25, ".2f")


def test_equal_columns_gives_every_column_one_width_and_every_gap_one_size(fig):
    fig.set_layout_engine("constrained")
    grid = fig.subplots(2, 3)
    for ax, top in zip(grid[1], (1, 10, 100000)):                            # tick labels of three widths
        ax.set_ylim(0, top)
    equal_columns(fig, grid)
    for row in grid:
        p = [ax.get_position() for ax in row]
        assert np.ptp([q.width for q in p]) < 1e-9
        assert (p[1].x0 - p[0].x1) == pytest.approx(p[2].x0 - p[1].x1)
    r = fig.canvas.get_renderer()
    assert grid[1][2].get_tightbbox(r).x0 > grid[1][1].get_window_extent(r).x1   # the widest labels have room


# --- legends ------------------------------------------------------------------------------------------------------------

def _rows(leg, fig) -> list[list[tuple[str, float, float]]]:
    """[(text, left, right)] of a legend's labels, row by row from the top."""
    fig.canvas.draw()
    rows: dict = {}
    for t in leg.get_texts():
        b = t.get_window_extent()
        rows.setdefault(round(b.y0 / 4), []).append((t.get_text(), b.x0, b.x1))
    return [sorted(rows[k], key=lambda q: q[1]) for k in sorted(rows, reverse=True)]


def test_a_flow_legend_keeps_each_section_on_its_row_and_spaces_keys_by_their_own_width(fig):
    classes = [legend.square(x, "#336699") for x in ("a", "b", "c", "d")]
    other = [legend.square("A label that is a good deal longer than any class", "#999999")]
    leg = legend.bottom_legend(fig, [[legend.heading("What the classes are")], classes, other], flow=True)
    rows = _rows(leg, fig)
    assert [[t for t, *_ in r] for r in rows] == [["What the classes are"], ["a", "b", "c", "d"], [other[0].get_label()]]
    gaps = [b[1] - a[2] for a, b in zip(rows[1], rows[1][1:])]
    assert max(gaps) - min(gaps) < 2 and max(gaps) < 0.1 * fig.bbox.width     # not the long label's width
    aligned = _rows(legend.bottom_legend(fig, [classes, other * 4], ncol=4), fig)[0]
    assert aligned[1][1] - aligned[0][2] > 2 * max(gaps)                      # what columns of one width did


def test_a_flow_legend_takes_more_rows_when_a_section_does_not_fit(fig):
    many = [legend.square(f"a class with a long name, {k}", "#336699") for k in range(8)]
    rows = _rows(legend.bottom_legend(fig, [many], flow=True), fig)
    assert len(rows) > 1 and [t for r in rows for t, *_ in r] == [h.get_label() for h in many]
    assert all(r[-1][2] - r[0][1] < fig.bbox.width for r in rows)


def test_a_heading_draws_no_key_and_is_not_checked_as_a_colour(fig):
    legend.bottom_legend(fig, [[legend.heading("Heading:"), legend.square("x", "#336699")]], flow=True)
    assert checks.legend_keys(fig) == [("#336699", None)]


def test_two_ramp_keys_meet_at_a_light_step_not_at_their_full_colours(fig):
    # two colours of one printed lightness, each the end of its own ramp: side by side they would fail in greyscale
    a, b = "#7a7a7a", "#7b7b7b"
    legend.bottom_legend(fig, [[legend.ramp("one", ["#fafafa", a]), legend.ramp("two", ["#fafafa", b])]], flow=True)
    keys = [k for k, _ in checks.legend_keys(fig)]
    assert keys == [a, b]
    grey = {n: next(c for c in checks.check_categorical(keys, neighbours=p) if c.name == "greyscale neighbours").state
            for n, p in (("full colours", None), ("as drawn", checks._neighbours(fig, keys)))}
    assert grey == {"full colours": "fail", "as drawn": "pass"}
    fig.canvas.draw()


def test_the_labels_of_one_legend_take_one_face(fig):
    ax = fig.add_subplot()
    leg = ax.legend(handles=[legend.square(x, "#336699") for x in ("under 25%", "25-50%")], fontsize=6)
    tick = ax.text(0.5, 0.5, "25-50%", fontsize=6)
    signature.retype(fig)
    faces = [t.get_fontfamily()[0] for t in leg.get_texts()]
    assert faces == [signature.FONT["cond"]] * 2 and tick.get_fontfamily()[0] == signature.FONT["book"]


# --- maps ---------------------------------------------------------------------------------------------------------------

@pytest.fixture
def countries():
    """Two countries: one of a large and a small part, whose common centroid falls between them."""
    parts = MultiPolygon([box(0, 0, 4e6, 4e6), box(12e6, 0, 13e6, 1e6)])
    return gpd.GeoDataFrame({"iso3": ["AAA", "BBB"], "geometry": [parts, box(5e6, 0, 9e6, 4e6)]})


def test_one_mark_per_country_lies_inside_its_largest_part(countries):
    at = globe.inner_points(countries)
    assert set(at) == {"AAA", "BBB"} and all(isinstance(p, Point) for p in at.values())
    assert box(1e6, 1e6, 3e6, 3e6).contains(at["AAA"])                        # well inside the large part


def test_a_country_without_a_value_has_an_outline_that_thins_with_the_map(countries):
    widths = {}
    for mm in (175, 40):
        f, ax = plt.subplots(figsize=(mm / 25.4, 2))
        globe.no_data(ax, countries)
        layer = ax.collections[-1]
        widths[mm] = layer.get_linewidth()[0]
        edge = layer.get_edgecolor()[0]
        plt.close(f)
    assert widths[40] < widths[175] <= globe.NO_DATA_EDGE
    from matplotlib.colors import to_hex
    assert checks.contrast(to_hex(edge), signature.OCEAN) > 3                 # the grey itself: about 1.1


def test_the_dots_of_a_disputed_area_scale_with_the_map_and_never_vanish():
    area = gpd.GeoDataFrame({"geometry": [box(0, 0, 1, 1)]})
    lw = []
    for mm in (None, 175, 88, 10):
        f, ax = plt.subplots()
        signature.disputed(ax, area, mm)
        lw.append(ax.collections[-1].get_linewidth()[0])
        plt.close(f)
    assert lw[0] == lw[1] == signature.DISPUTED_PT
    assert lw[2] == pytest.approx(signature.DISPUTED_PT * 88 / signature.DISPUTED_MM) and lw[3] == signature.DISPUTED_MIN_PT


def test_a_globe_cut_at_two_parallels_clips_every_layer(countries, fig):
    ax = fig.add_subplot()
    whole = globe.sphere().total_bounds
    outline = globe.frame(ax, lat=(-60, 80))
    globe.fill(ax, countries, "#336699")
    globe.finish(ax, outline)
    x0, y0, x1, y1 = outline.total_bounds
    assert whole[1] < y0 < y1 < whole[3] and (x0, x1) == pytest.approx((whole[0], whole[2]))
    assert all(c.get_clip_path() is not None for c in ax.collections[1:])


# --- matrices -----------------------------------------------------------------------------------------------------------

def test_classes_closed_on_the_left_put_a_limit_in_the_upper_class():
    bins = [0, 0.25, 0.5, 1.0]
    assert classify(np.array([0.25, 0.5, 1.0]), bins).tolist() == [1, 2, 3]
    assert classify(np.array([0.0, 0.25, 0.5, 1.0]), bins, "left").tolist() == [1, 2, 3, 3]
    with pytest.raises(ValueError):
        classify(np.array([1.01]), bins, "left")


def test_a_blank_row_and_the_cells_outside_a_row_s_span_are_not_no_data(fig):
    data = pl.DataFrame({"r": ["a", "a", "b"], "c": [1900, 1905, 1902]})
    ax = fig.add_subplot()
    class_matrix(ax, data, "r", "c", rows=["a", None, "b"], cols=range(1900, 1907), spans={"a": (1901, 1903)})
    im = ax.images[0]
    grid = np.asarray(im.get_array())
    assert grid[0].tolist() == [1, 0, 0, 0, -1, 1, -1]      # 1900 and 1905 lie outside the span and are still drawn
    assert (grid[1] == -1).all() and grid[2].tolist() == [0, 0, 1, 0, 0, 0, 0]
    assert im.cmap(im.norm(-1))[3] == 0                     # nothing painted
    assert [t.get_text() for t in ax.get_yticklabels()] == ["a", "", "b"]


# --- the table beside the images; the page's examples -------------------------------------------------------------------

def test_a_build_writes_the_figure_s_data_table_beside_its_images(tmp_path):
    spec = next(s for s in registry.all_specs("demo"))
    frame = pl.DataFrame({"unit": ["x", "y"], "n": [1, 2]})
    written = cli.build(spec, tmp_path, inspect=lambda f: lienzo.data_table(f, "units", frame))
    table = tmp_path / "demo" / f"{spec.id}-units.csv"
    assert table in written and pl.read_csv(table).equals(frame)
    import json
    side = json.loads((tmp_path / "demo" / f"{spec.id}.json").read_text(encoding="utf-8"))
    assert table.name in side["outputs"]


def test_every_text_of_an_example_is_held_to_its_built_width():
    svg = ('<svg viewBox="0 0 100 20"><text style="font-size: 6px; font-family: \'DejaVu Sans\'; text-anchor: end" x="60" '
           'y="9">Wide &amp; long label</text><text style="font-size: 6px; font-family: \'DejaVu Sans\'" x="1" y="9">A</text></svg>')
    out = display.fit_text(svg)
    held = [float(x) for x in re.findall(r'textLength="([\d.]+)"', out)]
    assert held == [pytest.approx(display.text_width("Wide & long label", "'DejaVu Sans'", 6.0), abs=0.01)]
    assert re.sub(r'textLength="[^"]*" lengthAdjust="[^"]*" ', "", out) == svg      # nothing else touched
