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
"""One quantity over the time as a small drawing (Scenario › Contact and
Scenario › Payloads)."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from .lifetime_sweep_section import nice_ticks
from .theme import PALETTE, SERIES_COLORS


def thinned(t_s: np.ndarray, values: np.ndarray, columns: int) -> tuple:
    """At most two points for each of ``columns``, the least and the largest: no short peak is lost."""
    count = len(t_s)
    if count <= 2 * columns:
        return t_s, values
    edges = np.linspace(0, count, columns + 1).astype(int)
    picked = sorted({start + int(find(values[start:end])) for start, end in zip(edges[:-1], edges[1:])
                     for find in (np.argmin, np.argmax)})
    return t_s[picked], values[picked]


class CourseChart(QWidget):
    """One quantity over the time [s], with a dashed line at a marked time.
    One series: the first categorical colour, no legend. A value that is not
    a number leaves a gap."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._t = self._values = np.zeros(0)
        self._title, self._mark_s, self._mark = "", None, ""
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def sizeHint(self) -> QSize:
        return QSize(480, 220)

    def set_course(self, title: str, t_s, values, mark_s: float | None = None, mark: str = "") -> None:
        """Show ``values`` over ``t_s``; ``mark`` names the time ``mark_s``."""
        self._title, self._t, self._values = title, np.asarray(t_s, dtype=float), np.asarray(values, dtype=float)
        self._mark_s, self._mark = mark_s, mark
        self.setAccessibleName(f"{title} over the time")
        self.update()

    def course(self) -> tuple:
        return self._t, self._values

    def _drawn(self, columns: int) -> tuple:
        """What is drawn of a course without a gap."""
        return thinned(self._t, self._values, columns)

    def _pieces(self, columns: int) -> list[tuple]:
        """What is drawn of each stretch between two gaps."""
        known = np.isfinite(self._values)
        stretches = np.split(np.arange(len(known)), np.flatnonzero(np.diff(known)) + 1)
        return [thinned(self._t[index], self._values[index], columns) for index in stretches
                if known[index[0]] and len(index) > 1]

    def paintEvent(self, event) -> None:  # noqa: N802 -- Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(PALETTE["surface"]))
        if len(self._t) < 2 or not np.isfinite(self._values).any():
            painter.end()
            return
        start, end = float(self._t[0]), float(self._t[-1])  # [s]
        low, high = min(float(np.nanmin(self._values)), 0.0), max(float(np.nanmax(self._values)), 0.0)
        high += 0.05 * (high - low) or 1.0
        title_height = float(painter.fontMetrics().height())  # [px]
        plot = QRectF(62.0, title_height + 6.0, self.width() - 78.0, self.height() - 34.0 - title_height)  # [px]

        def point(t_s, value):
            return QPointF(plot.left() + plot.width() * (t_s - start) / (end - start),
                           plot.bottom() - plot.height() * (value - low) / (high - low))

        axis_pen, text_pen = QPen(QColor(PALETTE["border"])), QPen(QColor(PALETTE["text_muted"]))
        painter.setPen(axis_pen)
        painter.drawRect(plot)
        for value in nice_ticks(low, high):
            y = point(start, value).y()
            painter.setPen(axis_pen)
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(text_pen)
            painter.drawText(QRectF(0.0, y - 8.0, plot.left() - 6.0, 16.0),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{value:.4g}")
        for t_s in nice_ticks(start, end):
            painter.drawText(QRectF(point(t_s, low).x() - 40.0, plot.bottom() + 4.0, 80.0, 16.0),
                             Qt.AlignmentFlag.AlignHCenter, f"{t_s:.5g} s")
        painter.drawText(QRectF(4.0, 0.0, plot.right(), title_height), Qt.AlignmentFlag.AlignLeft, self._title)
        line = QPen(QColor(SERIES_COLORS[0]))
        line.setWidthF(2.0)
        painter.setPen(line)
        for piece in self._pieces(max(int(plot.width()), 1)):
            painter.drawPolyline(QPolygonF([point(t_s, value) for t_s, value in zip(*piece)]))
        if self._mark_s is not None and start <= self._mark_s <= end:
            marked = QPen(QColor(PALETTE["text_muted"]))
            marked.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(marked)
            x = point(self._mark_s, low).x()
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
            left = x > plot.center().x()
            painter.drawText(QRectF(x - 84.0 if left else x + 4.0, plot.top() + 2.0, 80.0, 16.0),
                             Qt.AlignmentFlag.AlignRight if left else Qt.AlignmentFlag.AlignLeft, self._mark)
        painter.end()
