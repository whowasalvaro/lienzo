"""Reusable drawing primitives. Each takes tidy data (one row per mark) and the house style; nothing here is
specific to one figure, and no primitive fills, interpolates or smooths values. Figure code stays in figures/.

- marks:        stamps (synthetic, internal draft, stamp_mark), panel titles and letters, legends, footnotes,
                spread / direct_labels
- matrix:       class_matrix (row x column classes with a «No data» class), value_matrix (continuous, group gaps)
- series:       small_multiples (lines break at gaps in x); aggregate_series / member_series, the aggregate-emphasis
                standard (stronger colour, never width or size)
- choropleth:   choropleth_categorical, a categorical map with a «No data» class and optional context land
- composition:  stacked_composition, stacked bars of a category's share or amount over x
- distribution: ridgeline (one profile per row), strip_median (jittered dots with a median bar)
- axes:         year_axis, log_axis, hide, hgrid, tick_text; the set's time_axis / compress / cut_at_split /
                rule_at_split, decade_axis
- flow:         sankey (counts in columns, conservation checked at every node; capped nodes drawn not to scale)
- ledger:       ledger with Stage, Part (a drill-down ledger of counts; parts checked to add up)
- diagram:      diagram with Box, Arrow, Group (schematics laid out in millimetres: data models, file layouts)
- legend:       bottom_legend (one row of keys below the figure or a panel), square / line / mark keys
"""

from lienzo.kinds.choropleth import choropleth_categorical
from lienzo.kinds.composition import stacked_composition
from lienzo.kinds.axes import (break_mark, compress, cut_at_split, decade_axis, equal_columns, hgrid, hide, log_axis, rule_at_split, tick_text,
                               time_axis, year_axis)
from lienzo.kinds.diagram import Arrow, Box, Group, diagram
from lienzo.kinds.distribution import ridgeline, strip_median
from lienzo.kinds.flow import Node, sankey
from lienzo.kinds.marks import (add_legend, direct_labels, draft_mark, footnote, label_on, legend_handles,
                                         panel_letter, panel_letter_outer, panel_title, spread, stamp_mark, synthetic_mark)
from lienzo.kinds.legend import bottom_legend
from lienzo.kinds.matrix import class_matrix, value_matrix
from lienzo.kinds.series import aggregate_series, member_series, small_multiples

__all__ = ["Arrow", "Box", "Group", "Node", "add_legend", "aggregate_series", "bottom_legend", "break_mark", "choropleth_categorical",
           "class_matrix", "compress", "cut_at_split", "decade_axis", "diagram", "direct_labels", "draft_mark", "equal_columns", "footnote", "hgrid",
           "hide", "legend_handles", "log_axis", "member_series", "panel_letter", "panel_letter_outer", "panel_title",
           "ridgeline", "rule_at_split", "sankey", "small_multiples", "spread", "stacked_composition", "stamp_mark",
           "strip_median", "synthetic_mark", "tick_text", "time_axis", "value_matrix", "year_axis"]
