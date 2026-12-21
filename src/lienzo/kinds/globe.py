"""A world map frame: the whole globe in Equal Earth, with the signature's ocean, graticule
and dotted disputed areas. Fills are the figure's own; this module draws only the frame around them."""

from __future__ import annotations

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import PathPatch
from matplotlib.path import Path
from shapely.geometry import Point, Polygon

from lienzo import geo
from lienzo import style as house
from lienzo.kinds import signature
from lienzo.kinds.axes import panel_mm
from lienzo.kinds.legend import line


NO_DATA_EDGE = 0.3       # pt: the outline of a country without a value on a full-width map
NO_DATA_LEAST = 0.6      # and the least share of it on a small one


def sphere(n: int = 721, lat: tuple[float, float] = (-90, 90)) -> gpd.GeoSeries:
    """The outline of the globe in Equal Earth, so the projection reads as such; `lat`: the band between two parallels
    (a parallel is a straight line in this projection)."""
    lat = np.linspace(*lat, n)
    ring = [(-180, y) for y in lat] + [(180, y) for y in lat[::-1]]
    return gpd.GeoSeries([Polygon(ring)], crs=4326).to_crs(geo.EQUAL_EARTH)


def world(admin0) -> gpd.GeoDataFrame:
    """Present-day countries in Equal Earth, Antarctica left out, with `iso3`."""
    w = geo.project(geo.admin0(admin0))
    return w[w["iso3"] != "ATA"].copy()


def frame(ax: plt.Axes, lat: tuple[float, float] = (-90, 90)) -> gpd.GeoSeries:
    """The globe's body and outline (and the graticule under the signature), before any fill. Returns the outline.
    `lat`: the globe cut at two parallels, for small maps; `finish` clips every layer to the cut."""
    outline = sphere(lat=tuple(lat))
    ax._lienzo_cut = tuple(lat) != (-90, 90)
    bold = signature.bold()
    outline.plot(ax=ax, color=signature.OCEAN if bold else "white", edgecolor=house.MUTED,
                 linewidth=0.5 if bold else 0.35, zorder=0)
    if signature.on():
        signature.graticule(ax, geo.EQUAL_EARTH)
    return outline


def fill(ax: plt.Axes, gdf: gpd.GeoDataFrame, color: str, **kw) -> None:
    """Countries of `gdf` in one colour, with the house border."""
    if len(gdf):
        gdf.plot(ax=ax, color=color, edgecolor=house.EDGE, linewidth=0.2, **kw)


def no_data(ax: plt.Axes, gdf: gpd.GeoDataFrame, color: str | None = None) -> None:
    """Countries without a value: the no-data grey with a thin muted outline, as the grey alone is too close to the
    sea's tint. The outline thins with the map's width, so it never outweighs the countries with a value."""
    if len(gdf):
        lw = NO_DATA_EDGE * min(1.0, max(NO_DATA_LEAST, panel_mm(ax) / signature.DISPUTED_MM))
        gdf.plot(ax=ax, color=color or house.NO_DATA, edgecolor=house.MUTED, linewidth=lw)


def inner_points(gdf: gpd.GeoDataFrame, key: str = "iso3") -> dict:
    """{code: a point well inside the country's largest polygon} (the centre of its largest inscribed circle), for one
    mark per country: a centroid of every part can fall at sea or in a neighbour."""
    parts = gdf[[key, "geometry"]].explode(index_parts=False)
    parts = parts.assign(_a=parts.area).sort_values("_a", kind="stable").drop_duplicates(key, keep="last")
    circles = parts.geometry.maximum_inscribed_circle(tolerance=2000)      # a radius line from the centre, metres
    return {c: Point(g.coords[0]) for c, g in zip(parts[key], circles)}


def finish(ax: plt.Axes, outline: gpd.GeoSeries, disputed=None) -> list:
    """Disputed areas over the fills (signature), the whole globe in view, no axes. Returns the legend key the
    disputed areas need (empty without the signature)."""
    keys = []
    if signature.on() and disputed is not None:
        signature.disputed(ax, geo.project(disputed), panel_mm(ax))
        keys.append(line("Disputed or breakaway area (Natural Earth)", house.TEXT, lw=signature.DISPUTED_PT,
                         ls=signature.DISPUTED_LS))
    if getattr(ax, "_lienzo_cut", False):
        edge = PathPatch(Path(np.asarray(outline.iloc[0].exterior.coords)), transform=ax.transData)
        for layer in ax.collections[1:]:                       # the first is the globe's own body and outline
            layer.set_clip_path(edge)
    x0, y0, x1, y1 = outline.total_bounds
    ax.set_xlim(x0 * 1.002, x1 * 1.002)
    ax.set_ylim(y0 * 1.01, y1 * 1.01)
    ax.set_aspect("equal")
    ax.set_axis_off()
    return keys
