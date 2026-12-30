#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#
"""The look of Orbit › Radiation belts (``gui/radiation_belts_page.py``),
as data. The map is drawn as the live map: the Earth's image in every
theme, shaded so that the flux stands out; the flux in bands of a decade,
in the sequential plasma scale of the temperature maps (lightness rises
with the flux); the ground track in the light colour of what is drawn on
the image. The chart takes the theme's surfaces and text, and the first
categorical colour for its one line."""

from __future__ import annotations

from .palettes import MAP_GRID_COLOUR, NIGHT_COLOUR, STATION_COLOUR, categorical, contour_band_colours
from .tokens import tokens
from .typography import BORDER, SPACE

_SHADE_ALPHA = 0.45  # [-] the shade over the Earth's image
_BAND_ALPHA = 0.78  # [-] a flux band over the image
_GRID_ALPHA = 0.30  # [-] the latitude and longitude lines
_TRACK_ALPHA = 0.60  # [-] the ground track
_TRACK_PX = 1.0  # [px] a run of a day crosses the map 15 times: thin
_LINE_PX = 1.5  # [px] the flux line of the chart
_CURSOR_PX = 1.0  # [px] the time cursor's line
_DOT_PX = 5.0  # [px] a place among many
_MARKER_PX = 11  # [px] the spacecraft at the time shown (diameter)
_SWATCH_PX = 12  # [px] a legend swatch


def radiation_belts_style(mode: str, bands: int = 1) -> dict:
    """Everything the page draws with, for theme ``mode``; ``bands``: how many decades of flux the map shows."""
    t = tokens(mode)
    return {
        "mode": mode, "shade": NIGHT_COLOUR, "shade_alpha": _SHADE_ALPHA, "bands": contour_band_colours(max(bands, 1)),
        "band_alpha": _BAND_ALPHA, "grid": MAP_GRID_COLOUR, "grid_alpha": _GRID_ALPHA, "track": STATION_COLOUR,
        "track_alpha": _TRACK_ALPHA, "track_px": _TRACK_PX, "marker_px": _MARKER_PX, "marker_outline": NIGHT_COLOUR,
        "lines": categorical(mode)[:1], "line_px": _LINE_PX, "cursor_px": _CURSOR_PX, "swatch_px": _SWATCH_PX,
        "margin": t["bg.canvas"], "surface": t["bg.surface"], "border": t["border.subtle"],
        "text": t["text.primary"], "text_secondary": t["text.secondary"], "border_px": BORDER,
        "pad_px": SPACE["xs"], "gap_px": SPACE["sm"],
    }


def places_map_style(mode: str) -> dict:
    """The map of the places of a payload: the map above, with a categorical colour for the dots of each group. The map is
    dark in both themes, so the colours are the ones for a dark ground."""
    return {**radiation_belts_style(mode), "dots": categorical("dark"), "dot_px": _DOT_PX}


def beam_pattern_style(mode: str) -> dict:
    """The drawing of a payload's beams on the ground: the theme's surfaces and text, and a categorical colour for the
    outlines of each group."""
    return {**radiation_belts_style(mode), "outlines": categorical(mode), "dot_px": _DOT_PX}


def radiation_dose_style(mode: str) -> dict:
    """The chart of the dose behind a shield: the chart above, with a line per part of the dose in the categorical
    colours, and the total, the line that counts, in the text's colour and thicker."""
    style = radiation_belts_style(mode)
    colours = categorical(mode)
    style["parts"] = {"proton": colours[0], "electron": colours[1], "x_ray": colours[2], "total": style["text"]}
    style["total_px"] = 2.0 * _LINE_PX
    return style


def orbit_knowledge_style(mode: str) -> dict:
    """The chart of Orbit › Orbit knowledge: the chart above with three lines, in the first categorical colours."""
    return {**radiation_belts_style(mode), "lines": categorical(mode)[:3]}


def controller_test_style(mode: str) -> dict:
    """The chart of Attitude › Controller test: the chart above with a line per controller, in the categorical colours."""
    return {**radiation_belts_style(mode), "lines": categorical(mode)}


def loop_response_style(mode: str) -> dict:
    """The charts of Attitude › Control margins: the chart above with a line per body axis."""
    return {**radiation_belts_style(mode), "lines": categorical(mode)[:3]}
