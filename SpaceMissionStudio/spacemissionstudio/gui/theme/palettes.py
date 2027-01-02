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
"""Chart palettes, generated for each theme.

:data:`CATEGORICAL` is the 8-colour categorical palette of every plot and
diagram, in a fixed order: series take slots in order and never cycle
back to a slot already in use. It was searched for in OKLCH (UI audit B10,
``docs/DECISIONS.md``) and is checked by ``tests/gui/test_theme.py``:

* **every pair of the first six slots** (:data:`SHOWN_TOGETHER`: a plot's
  x, y and z, a quaternion's four parts, the event timeline's six kinds)
  is at least CIEDE2000 Delta E 18 apart with normal vision and at least
  10 under simulated protanopia and deuteranopia and 7.5 under
  tritanopia (Machado, Oliveira and Fernandes 2009, severity 1). The
  first three slots (x, y, z) are at least 30 apart, and 20 under each
  simulation. Measured (light, dark, dim): normal 25.1, 19.1 and 18.6;
  protan 12.3, 10.7 and 10.3; deutan 14.5, 10.7 and 10.4; tritan 10.3,
  9.1 and 9.2;
* neighbouring slots of all eight are at least OKLab Delta E 15 apart;
* the data-visualisation validator passed for the light palette and the
  first dark one (UI audit B10), for adjacent pairs (all eight) and for
  all pairs of the first six; the dark and dim palettes of audit 2026-12
  VC-09 were searched with the rules of this list;
* every colour is at least 3:1 against ``bg.surface`` (light #FFFFFF), and
  at least 4.5:1 in the dark (#111418) and dim (#212429) themes, where a
  thin line on a dark ground needs more (VC-09); every colour has an
  OKLCH chroma of 0.09 or more;
* every colour is at least OKLab Delta E 9 from every status colour (icon
  and text values) and from the accent, and one closer than 15 has a hue
  at least 15 degrees away, so a series is never read as a status.

Each slot keeps its hue family in every theme: indigo, olive, brick,
teal, magenta, violet, plum, orchid. Slots 7 and 8 are checked for
adjacent pairs only; a plot with more than six series keeps its legend,
so colour is never the only cue.

What is drawn on black space or on the Earth's image (Results › 3D View,
the live map) takes the dark theme's steps in every theme
(:func:`depicted`): the light steps are made for a white surface.
"""

from __future__ import annotations

from .typography import BORDER, CONTROL_HEIGHT, FOCUS_RING, RADIUS, SIZE, SPACE


# Hue order (OKLCH h): indigo 280, olive 120, brick 30, teal 190, magenta
# 345, violet 295, plum 310, orchid 330.
CATEGORICAL: dict[str, list[str]] = {
    "light": ["#4C32D4", "#839A0D", "#922116", "#0AA39C", "#B40677", "#9780F7", "#7D4E9D", "#D042C9"],
    # Every slot 4.5:1 or more on the surface (audit 2026-12 VC-09: slots
    # 1, 3, 5 and 7 were 3.1-3.3:1, and slot 1 draws every single-series plot).
    "dark": ["#7766FF", "#9CA30D", "#B66776", "#36A9A3", "#DE28BA", "#CC8FED", "#7E75B8", "#C742D0"],
    # The Dim theme's (VC-07): the dark steps lightened to 4.5:1 on its surface.
    "dim": ["#787BFF", "#9DA303", "#C67181", "#3BA99E", "#F333C3", "#D797FC", "#8584C2", "#D255DC"],
}
# The most series a standard plot shows together, each in its own colour:
# every pair of these first slots is checked, not only neighbours.
SHOWN_TOGETHER = 6


def categorical(mode: str) -> list[str]:
    """The categorical palette of ``mode``: a copy."""
    return list(CATEGORICAL[mode])


def depicted() -> list[str]:
    """The categorical palette for things drawn on black space or the
    Earth's image (the 3D View, the live map), in every theme: the dark
    steps, made for a dark surface. A copy."""
    return list(CATEGORICAL["dark"])


# Each spacecraft's ground track (the 3D View, the live map), one light
# colour per slot of :func:`depicted`: sky blue, pale yellow, coral, mint,
# pink, blush, periwinkle, mauve. An orbit and its track in one colour could
# not be told apart where they cross on screen (the owner, 2026-12-28;
# decision GT-1). Measured, CIEDE2000: a track from its own orbit at least
# 19.6, and 14.4 under each simulated colour-vision deficiency; the first six
# tracks from each other at least 20.5; a track from every orbit's colour
# at least 15.6; from a station's white and the line of sight's green 12.8.
GROUND_TRACKS = ("#8FC8FF", "#FDF47E", "#FFA07A", "#9CFDC6", "#FF86B8", "#FBDAE7", "#B3B7E1", "#D6ACC6")


def ground_tracks() -> list[str]:
    """The colour of each spacecraft's ground track, in the order of
    :func:`depicted`. A copy."""
    return list(GROUND_TRACKS)


# The application icon (gui/icons.py): a mission scene on a dark
# rounded-square plate with a light rim. The Earth, its orbit, a satellite
# on the orbit with a link beam to a ground station, and the Sun. One icon
# for every theme: the taskbar's background is the platform's, not ours.
# The plate gives the icon 3 : 1 or more against light panels, the rim
# against dark panels (Windows 10 and 11, Ubuntu's dock and top bar)
# (docs/developer/windows-views-design.md, section 5; tests/gui/test_icons.py).
APP_ICON = {
    "plate": "#1A2C57",  # the plate: flat at the top, deepening to plate_bottom
    "plate_bottom": "#0A1128",  # the plate's lower part; the satellite's outline
    "rim": "#5B7FC7",  # the plate's rim
    "ocean": "#1A4FA6",  # the Earth when its texture is missing
    "atmosphere": "#9CC7FF",  # the Earth's limb
    "orbit": "#E8EEF8",  # the orbit track
    "sun": "#F2B705",  # the Sun (SUN_COLOUR of the 3D view)
    "panel": "#60A5FA",  # solar panels
    "body": "#CFB87C",  # the satellite's body: gold multi-layer insulation
    "beam": "#5BD27A",  # the link beam (LINE_OF_SIGHT_COLOUR of the 3D view)
    "station": "#F4F5F7",  # the ground station (STATION_COLOUR of the 3D view)
}

# The axes of the 3D model view: x, y, z in the red, green, blue order
# every 3D tool uses. They draw geometry, not status.
AXIS_COLOURS = ("#D62728", "#2CA02C", "#1F77B4")

# The 3D mission view (gui/mission_view_widget.py): depicted things, not
# status, so the same in every theme. Space is black behind the stars;
# the Sun's glow and arrow; a body without a texture (the Moon, Mars);
# the Earth's atmosphere rim; the nadir and velocity arrows; a ground
# station's marker and its line of sight to a spacecraft it sees.
PLAIN_BODY_COLOUR = "#8A8F98"
SUN_COLOUR = "#F2B705"
SPACE_COLOUR = "#000000"
ATMOSPHERE_COLOUR = "#5A9BE8"
NADIR_COLOUR = "#C9CED6"
VELOCITY_COLOUR = "#35C2E0"
STATION_COLOUR = "#F4F5F7"
LINE_OF_SIGHT_COLOUR = "#5BD27A"
# A ground station's glyph (a triangle on a mast, on the globe and the 2D
# map) is outlined in this dark colour, so it reads on clouds, ice, sea and
# the night side alike (2.12.0, decision "Ground tracks, stations and the
# live map"). Its visibility circle takes the station's colour, and the
# line-of-sight colour while a spacecraft is in view: depicted things, not
# status, the same in every theme.
STATION_OUTLINE_COLOUR = "#0B0D10"
# The live 2D map (gui/ground_map_widget.py), over NASA's Blue Marble in
# every theme: the night side's shade (drawn translucent) and the latitude
# and longitude grid (drawn translucent).
NIGHT_COLOUR = "#000814"
MAP_GRID_COLOUR = "#FFFFFF"

# Temperatures on a 3D model (Run › Thermal's 3D model and Results › 3D
# View): the sequential, perceptually uniform "plasma" scale (van der Walt
# and Smith, matplotlib), cold deep blue through magenta and orange to hot
# yellow; the same stops as Plotly's "Plasma", which the Thermal page's 3D
# model takes by name. Equal steps in temperature look like equal steps in
# colour, lightness rises with temperature, and it stays readable with
# colour-vision deficiency and in grey (UX/UI review 2026-12, decision
# UXP-6; it was the diverging RdBu, which puts a false middle at the
# scale's centre). Data, not status, and the same in every theme; every
# view that uses it shows a colour bar with the values and the unit, so
# colour is never the only cue. A part in no thermal node is a neutral grey,
# a colour the scale does not hold.
TEMPERATURE_STOPS = ("#0D0887", "#46039F", "#7201A8", "#9C179E", "#BD3786", "#D8576B", "#ED7953", "#FB9F3A",
                     "#FDCA26", "#F0F921")
NO_TEMPERATURE_COLOUR = "#A0A0A0"


def temperature_rgb(fraction):
    """The colour at ``fraction`` (0 coldest to 1 hottest, clipped; a
    number or an array) of :data:`TEMPERATURE_STOPS`, linear between
    stops, as 0 to 255 sRGB floats (shape ``fraction.shape + (3,)``)."""
    import numpy as np

    stops = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in TEMPERATURE_STOPS], dtype=float)
    position = np.clip(np.asarray(fraction, dtype=float), 0.0, 1.0) * (len(stops) - 1)
    low = np.minimum(np.floor(position).astype(int), len(stops) - 2)
    weight = (position - low)[..., None]
    return stops[low] * (1.0 - weight) + stops[low + 1] * weight


def ink_on(colour: str) -> str:
    """Black or white, whichever reads on a fill of ``colour`` (a colour
    the user picked, such as a 3D part's)."""
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return "#000000" if (r * 299 + g * 587 + b * 114) > 128000 else "#FFFFFF"


def swatch_style(colour: str, edge: str, focus: str) -> str:
    """The style sheet of a button that shows a colour the user picked
    (``#RRGGBB``), labelled in ink that reads on it; its edge has the
    colour ``edge``, and ``focus`` while the keyboard is on it. It names
    the edge because Qt leaves a button without one to the app's style,
    and the C++ style does not know the colour."""
    ring = FOCUS_RING - BORDER
    line = SIZE["body"] + 4  # [px] the text and its leading, as in the app's sheet (qss.py)
    pad = (CONTROL_HEIGHT["default"] - 2 * BORDER - line) // 2
    return (f"QPushButton {{ background-color: {colour}; color: {ink_on(colour)}; border: {BORDER}px solid {edge}; "
            f"border-radius: {RADIUS['control']}px; padding: {pad}px {SPACE['md']}px; "
            f"min-height: {line}px; }} "
            f"QPushButton:focus {{ border: {FOCUS_RING}px solid {focus}; "
            f"padding: {pad - ring}px {SPACE['md'] - ring}px; }}")


# The banded temperature map of a thermal case (Run › Thermal › 3D model,
# meshed thermal models, decision TM-08): the temperature range cut into
# equal bands, each one flat colour sampled from a scale, as thermal
# analysis tools draw a contour. "Plasma" (above, UXP-6) is the default;
# "Rainbow" is Google's Turbo (A. Mikhailov, 2019, Apache-2.0; the stops of
# Plotly's "Turbo"), the blue-to-red look of Thermal Desktop pictures with
# a smoother lightness than the old jet. A value below or above a fixed
# range takes the out-of-range colour of its side, shown as its own band
# in the legend ("< low", "> high"). Data, not status, the same in every
# theme; the legend always gives the values and the unit.
RAINBOW_STOPS = ("#30123B", "#4145AB", "#4675ED", "#39A2FC", "#1BCFD4", "#24ECA6", "#61FC6C", "#A4FC3B",
                 "#D1E834", "#F3C63A", "#FE9B2D", "#F36315", "#D93806", "#B11901", "#7A0402")
CONTOUR_PALETTES = {"Plasma": TEMPERATURE_STOPS, "Rainbow": RAINBOW_STOPS}
#: Out-of-range colours per palette: (below the fixed range, above it), each outside its scale.
CONTOUR_OUT_OF_RANGE = {"Plasma": ("#000000", "#00E5FF"), "Rainbow": ("#14002A", "#FF6EF5")}

#: The two grounds a picture is drawn on to leave its background out (``gui.satellite_picture``): black, then white.
CUT_OUT_GROUNDS = ("#000000", "#FFFFFF")


def contour_band_colours(count: int, palette: str = "Plasma") -> list[str]:
    """``count`` flat band colours, coldest first, sampled at each band's
    middle from the stops of ``palette`` (a key of
    :data:`CONTOUR_PALETTES`), as ``#RRGGBB``."""
    import numpy as np

    stops = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in CONTOUR_PALETTES[palette]], dtype=float)
    out = []
    for k in range(count):
        position = (k + 0.5) / count * (len(stops) - 1)
        low = min(int(position), len(stops) - 2)
        weight = position - low
        rgb = stops[low] * (1.0 - weight) + stops[low + 1] * weight
        out.append("#" + "".join(f"{int(round(v)):02X}" for v in rgb))
    return out
