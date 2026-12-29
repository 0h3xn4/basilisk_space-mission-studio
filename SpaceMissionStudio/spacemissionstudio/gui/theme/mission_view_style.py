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
"""The look of Results › 3D View (the page ``gui/assets/mission_view/`` or
the C++ view), as data it applies with ``setStyle``: the colours of what it
depicts (the same in every theme), each spacecraft's colour (the
categorical palette's dark steps in order, in every theme: they are drawn
on black space) and its ground track's, and the CSS of its overlays (the
time/speed panel and the labels), which take the theme's surfaces, text
colours, fonts, sizes and radii. The page itself holds no colour, font
or size of its own."""

from __future__ import annotations

from .palettes import (ATMOSPHERE_COLOUR, AXIS_COLOURS, LINE_OF_SIGHT_COLOUR, NADIR_COLOUR, PLAIN_BODY_COLOUR,
                       SPACE_COLOUR, STATION_COLOUR, STATION_OUTLINE_COLOUR, SUN_COLOUR, VELOCITY_COLOUR, depicted,
                       ground_tracks)
from .plotly_template import font_faces
from .tokens import tokens
from .typography import (BORDER, MONO_FONT_FAMILY, RADIUS, SIZE, SPACE, UI_FONT_FAMILY, WEB_FONT_STACK, WEB_MONO_STACK,
                         WEIGHT)

_CONE_OPACITY = 0.22  # [-] a field of view or a plume
_PATH_OPACITY = 0.45  # [-] the whole path, under the trail
_TARGET_PX = 14  # [px] a target's sign, about its height on screen at any zoom
_STATION_MARKER_PX = 14  # [px] a station's glyph (a triangle on a mast), its height on screen at any zoom
_SUN_GLOW_PX = 96  # [px] the Sun's glow
_RING_OPACITY = 0.5  # [-] a station's visibility circle with no spacecraft in view
_RING_CONTACT_OPACITY = 0.95  # [-] the same, while the spacecraft is in view
_TRACK_OPACITY = 0.9  # [-] the ground track flown
_FUTURE_TRACK_OPACITY = 0.6  # [-] the ground track still to come (dashed)
_ORBIT_PX = 2.0  # [px] an orbit's width (C++ view; WebGL has no line wider than one pixel)
_TRACK_PX = 2.0  # [px] a ground track's width (C++ view)
_ARROW_PX = 2.5  # [px] the width of an arrow's shaft (C++ view)
_TRACK_DASH_PX = (6, 4)  # [px] dash and gap of the track still to come, on screen


_FOOTPRINT_OPACITY = 0.3  # [-] the ground a camera sees now, inside its outline
_STRIP_OPACITY = 0.25  # [-] the ground it has covered so far
_BEAM_OPACITY = 0.1  # [-] each side of the cone from the spacecraft down to that ground
_FOOTPRINT_PX = 2.0  # [px] the outline's width


def overlay_css(t: dict[str, str]) -> str:
    """The CSS of the page's overlays: the time panel (``#hud``), the
    labels (``.label``) and the live badge, on the theme's raised surface."""
    panel = (f"background: {t['bg.raised']}; color: {t['text.primary']}; border: {BORDER}px solid "
             f"{t['border.subtle']}; border-radius: {RADIUS['panel']}px;")
    return (f"{font_faces()} "
            f"html, body {{ margin: 0; height: 100%; overflow: hidden; background: {SPACE_COLOUR}; "
            f"font-family: {WEB_FONT_STACK}; font-size: {SIZE['small']}px; }} "
            f"#view {{ position: absolute; inset: 0; }} "
            f"#hud {{ position: absolute; left: {SPACE['md']}px; top: {SPACE['md']}px; {panel} "
            f"padding: {SPACE['sm']}px {SPACE['md']}px; font-family: {WEB_MONO_STACK}; "
            f"font-size: {SIZE['small']}px; line-height: {SIZE['small'] + SPACE['xs'] + SPACE['xs']}px; "
            f"pointer-events: none; white-space: pre; }} "
            f"#hud .muted {{ color: {t['text.secondary']}; }} "
            f"#live {{ display: none; margin-left: {SPACE['sm']}px; padding: 0 {SPACE['xs']}px; "
            f"border-radius: {RADIUS['control']}px; background: {t['status.critical.soft']}; "
            f"color: {t['text.primary']}; font-family: {WEB_FONT_STACK}; font-weight: {WEIGHT['semibold']}; }} "
            f".label {{ position: absolute; transform: translate({SPACE['sm']}px, -50%); {panel} "
            f"padding: 0 {SPACE['xs']}px; font-size: {SIZE['caption']}px; font-weight: {WEIGHT['medium']}; "
            f"pointer-events: none; white-space: nowrap; }} "
            f".label .dot {{ display: inline-block; width: {SPACE['sm']}px; height: {SPACE['sm']}px; "
            f"border-radius: 50%; margin-right: {SPACE['xs']}px; }} "
            # A ground station: its glyph's foot on the station, its name in a panel to the right.
            f".label.station {{ background: none; border: 0; padding: 0; transform: none; width: 0; height: 0; }} "
            f".label.station .glyph {{ position: absolute; left: -{_STATION_MARKER_PX // 2}px; "
            f"top: -{_STATION_MARKER_PX}px; width: {_STATION_MARKER_PX}px; height: {_STATION_MARKER_PX}px; "
            f"overflow: visible; }} "
            f".label.station .glyph path {{ fill: {STATION_COLOUR}; stroke: {STATION_OUTLINE_COLOUR}; "
            f"stroke-width: {BORDER}px; stroke-linejoin: round; paint-order: stroke; }} "
            f".label.station.contact .glyph path {{ fill: {LINE_OF_SIGHT_COLOUR}; }} "
            f".label.station .name {{ position: absolute; left: {_STATION_MARKER_PX // 2 + SPACE['xs']}px; "
            f"top: -{_STATION_MARKER_PX + SPACE['xs']}px; {panel} padding: 0 {SPACE['xs']}px; }}")


def overlay_look(t: dict[str, str]) -> dict:
    """The same look as :func:`overlay_css`, for the C++ view."""
    return {
        "back": t["bg.raised"], "border": t["border.subtle"], "text": t["text.primary"],
        "muted": t["text.secondary"], "live": t["status.critical.soft"],
        "font": UI_FONT_FAMILY, "mono": MONO_FONT_FAMILY, "small": SIZE["small"], "caption": SIZE["caption"],
        "gap": SPACE["xs"], "corner": RADIUS["panel"], "corner_small": RADIUS["control"],
    }


def mission_view_style(mode: str) -> dict:
    """Everything ``MV.setStyle`` takes for theme ``mode``."""
    t = tokens(mode)
    return {
        "mode": mode, "css": overlay_css(t), "panel": overlay_look(t), "space": SPACE_COLOUR, "crafts": depicted(),
        "tracks": ground_tracks(), "sun": SUN_COLOUR, "plain": PLAIN_BODY_COLOUR, "atmosphere": ATMOSPHERE_COLOUR,
        "axes": list(AXIS_COLOURS), "nadir": NADIR_COLOUR, "velocity": VELOCITY_COLOUR,
        "station": STATION_COLOUR, "link": LINE_OF_SIGHT_COLOUR, "fov": t["accent"], "plume": t["status.caution"],
        "cone_opacity": _CONE_OPACITY, "path_opacity": _PATH_OPACITY, "station_px": _STATION_MARKER_PX, "target_px": _TARGET_PX,
        "sun_px": _SUN_GLOW_PX, "station_outline": STATION_OUTLINE_COLOUR, "ring_opacity": _RING_OPACITY,
        "ring_contact_opacity": _RING_CONTACT_OPACITY, "track_opacity": _TRACK_OPACITY,
        "footprint_opacity": _FOOTPRINT_OPACITY, "strip_opacity": _STRIP_OPACITY, "footprint_px": _FOOTPRINT_PX,
        "beam_opacity": _BEAM_OPACITY,
        "future_track_opacity": _FUTURE_TRACK_OPACITY, "track_dash_px": list(_TRACK_DASH_PX),
        "orbit_px": _ORBIT_PX, "track_px": _TRACK_PX, "arrow_px": _ARROW_PX,
    }
