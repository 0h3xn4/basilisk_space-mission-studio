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
"""The look of Results › Sky View (``gui/sky_view_widget.py``), as data.

The sky is drawn as the 3D View draws space: black in every theme, with
the depicted colours of the Sun, the Earth's atmosphere and a plain body
(the Moon), and each mounted item in the categorical palette's dark
steps in order (:func:`.palettes.depicted`), as the 3D View's spacecraft.
Labels on the sky take the 3D View's light station colour; the margins
and the legend take the theme's surfaces and text. The widget's module
holds no colour or size of its own."""

from __future__ import annotations

from .palettes import ATMOSPHERE_COLOUR, MAP_GRID_COLOUR, PLAIN_BODY_COLOUR, SPACE_COLOUR, STATION_COLOUR, SUN_COLOUR, depicted
from .tokens import tokens
from .typography import SPACE

_GRID_ALPHA = 0.22  # [-] the 30-degree lines of the map
_FILL_ALPHA = 0.16  # [-] a field of view's fill
_DISC_ALPHA = 0.42  # [-] the central body's disc at the time shown
_PATH_ALPHA_FIRST = 0.25  # [-] a path's opacity at the start of the run, rising to 1 at the end
_PLATE_ALPHA = 0.72  # [-] the dark plate under a label, over the paths and the fields of view
_HIDDEN_ALPHA = 0.35  # [-] the Sun's path while the spacecraft is in umbra (dotted)
_PATH_PX = 2  # [px] a body's path
_CONE_PX = 1.5  # [px] a field of view's and an exclusion cone's outline
_MARKER_PX = 12  # [px] a body's marker at the time shown (diameter)
_BORESIGHT_PX = 9  # [px] an item's boresight cross (width)
#: Qt dash patterns (in line widths) of the exclusion cones, by the body they keep out.
_EXCLUSION_DASH = {"sun": (6.0, 3.0), "central": (1.5, 2.5), "moon": (6.0, 2.5, 1.5, 2.5)}


def sky_view_style(mode: str) -> dict:
    """Everything the sky view draws with, for theme ``mode``."""
    t = tokens(mode)
    return {
        "mode": mode, "sky": SPACE_COLOUR, "grid": MAP_GRID_COLOUR, "grid_alpha": _GRID_ALPHA,
        "sky_text": STATION_COLOUR, "items": depicted(),
        "bodies": {"sun": SUN_COLOUR, "central": ATMOSPHERE_COLOUR, "moon": PLAIN_BODY_COLOUR},
        "fill_alpha": _FILL_ALPHA, "disc_alpha": _DISC_ALPHA, "path_alpha_first": _PATH_ALPHA_FIRST,
        "hidden_alpha": _HIDDEN_ALPHA, "plate_alpha": _PLATE_ALPHA, "path_px": _PATH_PX, "cone_px": _CONE_PX, "marker_px": _MARKER_PX,
        "boresight_px": _BORESIGHT_PX, "exclusion_dash": dict(_EXCLUSION_DASH),
        "margin": t["bg.canvas"], "text": t["text.primary"], "text_secondary": t["text.secondary"],
        "pad_px": SPACE["xs"], "gap_px": SPACE["sm"], "inset_px": SPACE["lg"],
    }
