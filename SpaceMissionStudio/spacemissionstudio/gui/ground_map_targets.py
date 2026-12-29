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
"""The targets of Scenario › Operations on the 2D map (decision FOV-7).

A ring is a target. It is empty until a camera has seen the place, and has
a dot inside from then on; while a camera sees it, the ring is larger, has
a cross around it, the colour of a line of sight, and its name. So the
three states differ in shape as well as in colour. A polygon also has its
edge. The globe draws the same signs (``cpp/view3d/mission_view.cpp``).
"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

from ..engine import footprint
from .ground_map_paths import colour, draw_path, to_pixels

_PICK_PX = 10  # [px] a click this near to a target is on it
_SMALL, _LARGE = 0.28, 0.4  # [-] the ring's radius, in heights of a station's glyph


def _place(rect: QRectF, point_km: np.ndarray) -> QPointF:
    """[px] of a body-fixed point: geocentric latitude, as all of the map."""
    lat, lon = footprint.latitude_longitude(point_km)
    x, y = to_pixels(lat, lon, rect.width(), rect.height())
    return QPointF(rect.left() + float(x), rect.top() + float(y))


def target_at(targets: list, rect: QRectF, position: QPointF):
    """The target within reach of ``position``, the nearest one; or None."""
    near = [(QPointF(_place(rect, target.points_km[0]) - position).manhattanLength(), k)
            for k, target in enumerate(targets)]
    distance, k = min(near, default=(_PICK_PX + 1, 0))
    return targets[k] if distance <= _PICK_PX else None


def paint_targets(painter: QPainter, rect: QRectF, targets: list, in_view: set, covered: set, picked: str | None,
                  style: dict) -> list[tuple[str, QPointF]]:
    """The signs; gives the names to write, with where each goes."""
    names = []
    for target in targets:
        seen, large = target.name in in_view, target.name in in_view or target.name == picked
        ink = colour(style["link"] if seen else style["station"])
        if target.corners_km is not None:
            lat, lon = footprint.latitude_longitude(np.concatenate([target.corners_km, target.corners_km[:1]]))
            painter.save()
            painter.translate(rect.topLeft())
            painter.setPen(QPen(ink, style["footprint_px"]))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            draw_path(painter, lat, lon, rect.width(), rect.height())
            painter.restore()
        at = _place(rect, target.points_km[0])
        radius = style["glyph_px"] * (_LARGE if large else _SMALL)
        sign = QPainterPath()
        sign.addEllipse(at, radius, radius)
        if large:
            for x, y in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                sign.moveTo(at + QPointF(x, y) * radius * 0.6)
                sign.lineTo(at + QPointF(x, y) * radius * 1.7)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for pen_ink, width in ((QColor(style["station_outline"]), 2 * style["footprint_px"]),
                               (ink, style["footprint_px"])):
            pen = QPen(pen_ink, width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawPath(sign)
        if target.name in covered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ink)
            painter.drawEllipse(at, radius * 0.55, radius * 0.55)
        if large:
            names.append((target.name, at + QPointF(style["glyph_px"], -style["glyph_px"] / 2.0)))
    return names
