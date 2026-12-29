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
"""Places on a map of the Earth, in groups that have a colour each: the
profiles of a payload along a run (Scenario › Payloads)."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .earth_map_canvas import EarthMapCanvas
from .ground_map_widget import to_pixels
from .theme.radiation_belts_style import places_map_style


class PlacesMap(EarthMapCanvas):
    """The map. Its owner calls :meth:`set_places`."""

    def __init__(self, parent: QWidget | None = None) -> None:
        self.places = None
        super().__init__(parent)
        self.setMinimumHeight(300)  # [px]

    def style_now(self, mode: str) -> dict:
        return places_map_style(mode)

    def set_places(self, places) -> None:
        """``places``: a ``payloads.design.Places``."""
        self.places = places
        self.track_deg = np.zeros((0, 2)) if places.track_deg is None else places.track_deg
        self.setAccessibleName(f"Map: {places.title}")
        self.redraw()

    def _paint_marker(self, painter: QPainter, rect: QRectF) -> None:
        if self.places is None:
            return
        x, y = to_pixels(self.places.latitude_deg, self.places.longitude_deg, rect.width(), rect.height())
        dot = self.style["dot_px"]
        painter.setPen(QPen(QColor(self.style["marker_outline"]), 1.0))
        for left, top, group in zip(x, y, self.places.group):
            painter.setBrush(QColor(self.style["dots"][group]))
            painter.drawEllipse(QPointF(rect.left() + float(left), rect.top() + float(top)), dot / 2.0, dot / 2.0)

    def _paint_legend(self, painter: QPainter, rect: QRectF) -> None:
        if self.places is None:
            return
        gap, dot, metrics = self.style["gap_px"], self.style["dot_px"], painter.fontMetrics()
        x, top = rect.left(), rect.bottom() + gap
        for index, name in enumerate(self.places.groups):
            text = f"{name} ({self.places.group.count(index)})"
            painter.setPen(QPen(QColor(self.style["marker_outline"]), 1.0))
            painter.setBrush(QColor(self.style["dots"][index]))
            painter.drawEllipse(QPointF(x + dot, top + metrics.height() / 2.0), dot, dot)
            x += 2.0 * dot + gap
            painter.setPen(QColor(self.style["text_secondary"]))
            painter.drawText(QRectF(x, top, metrics.horizontalAdvance(text) + 2.0, metrics.height()),
                             Qt.AlignmentFlag.AlignVCenter, text)
            x += metrics.horizontalAdvance(text) + 2 * gap
