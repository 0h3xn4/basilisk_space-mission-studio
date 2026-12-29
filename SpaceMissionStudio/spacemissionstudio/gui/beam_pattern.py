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
"""What a payload has on the ground in its design case, seen from above: the
outlines of its beams, with a scale (Scenario › Payloads)."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from .lifetime_sweep_section import nice_ticks
from .theme import current_theme, on_change
from .theme.radiation_belts_style import beam_pattern_style


class BeamPattern(QWidget):
    """The drawing. Its owner calls :meth:`set_pattern`."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.pattern = None
        self.style = beam_pattern_style(current_theme())
        self.setMinimumHeight(320)  # [px]
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        on_change(self._on_theme)

    def _on_theme(self, mode: str) -> None:
        self.style = beam_pattern_style(mode)
        self.update()

    def set_pattern(self, pattern) -> None:
        """``pattern``: a ``payloads.design.Pattern``."""
        self.pattern = pattern
        self.setAccessibleName(f"Drawing: {pattern.title}")
        self.update()

    def view(self) -> tuple[float, QPointF, tuple]:
        """The scale [px/km], where the point below the spacecraft is [px], and the edges of what is drawn [km]: left,
        right, bottom, top."""
        points = np.concatenate([*self.pattern.outlines_km, np.zeros((1, 2))])
        (left, bottom), (right, top) = points.min(axis=0), points.max(axis=0)
        line, gap = self.fontMetrics().height(), self.style["gap_px"]
        width, height = max(self.width() - 2.0 * gap, 1.0), max(
            self.height() - (2 + len(self._foot())) * line - 5.0 * gap, 1.0)
        scale = min(width / max(right - left, 1e-6), height / max(top - bottom, 1e-6))
        middle = QPointF(self.width() / 2.0, line + 2.0 * gap + height / 2.0)
        return scale, QPointF(middle.x() - scale * (left + right) / 2.0, middle.y() + scale * (bottom + top) / 2.0), (
            left, right, bottom, top)

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        painter = QPainter(self)
        try:
            style = self.style
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.fillRect(self.rect(), QColor(style["surface"]))
            if self.pattern is None or not self.pattern.outlines_km:
                return
            scale, below, (left, right, _bottom, _top) = self.view()
            line, gap = painter.fontMetrics().height(), style["gap_px"]
            painter.setPen(QColor(style["text"]))
            painter.drawText(QRectF(gap, gap, self.width() - 2.0 * gap, line), Qt.AlignmentFlag.AlignLeft, self.pattern.title)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for outline, group in zip(self.pattern.outlines_km, self.pattern.group):
                painter.setPen(QPen(QColor(style["outlines"][group]), style["line_px"]))
                painter.drawPolygon(QPolygonF([QPointF(below.x() + scale * x, below.y() - scale * y) for x, y in outline]))
            painter.setPen(QPen(QColor(style["text"]), style["line_px"]))
            for dx, dy in ((style["dot_px"], 0.0), (0.0, style["dot_px"])):  # a cross at the point below the spacecraft
                painter.drawLine(QPointF(below.x() - dx, below.y() - dy), QPointF(below.x() + dx, below.y() + dy))
            self._paint_foot(painter, scale, right - left)
        finally:
            painter.end()

    def _foot(self) -> list[list[int]]:
        """The groups in each line of the legend: as many as fit."""
        metrics, gap = self.fontMetrics(), self.style["gap_px"]
        lines, x = [[]], gap
        for index, name in enumerate(self.pattern.groups):
            width = self.style["swatch_px"] + 3.0 * gap + metrics.horizontalAdvance(name)
            if lines[-1] and x + width > self.width():
                lines.append([])
                x = gap
            lines[-1].append(index)
            x += width
        return lines

    def _paint_foot(self, painter: QPainter, scale: float, width_km: float) -> None:
        """The length of a round number of kilometres, and the colours."""
        style, line = self.style, painter.fontMetrics().height()
        gap, lines = style["gap_px"], self._foot()
        bar = nice_ticks(0.0, width_km / 3.0)[-1] or width_km / 3.0  # [km]
        y = self.height() - gap - line * (len(lines) + 0.5)
        painter.setPen(QPen(QColor(style["text_secondary"]), style["line_px"]))
        painter.drawLine(QPointF(gap, y), QPointF(gap + scale * bar, y))
        self._text(painter, 2.0 * gap + scale * bar, y, f"{bar:g} km. Flight is up, the cross is below the spacecraft.")
        for row in lines:
            x, y = gap, y + line
            for index in row:
                painter.setPen(QPen(QColor(style["outlines"][index]), 2.0 * style["line_px"]))
                painter.drawLine(QPointF(x, y), QPointF(x + style["swatch_px"], y))
                painter.setPen(QColor(style["text_secondary"]))
                x = self._text(painter, x + style["swatch_px"] + gap, y, self.pattern.groups[index]) + 2.0 * gap

    def _text(self, painter: QPainter, x: float, y: float, text: str) -> float:
        """[px] The right end of the text."""
        metrics = painter.fontMetrics()
        width = metrics.horizontalAdvance(text)
        painter.drawText(QRectF(x, y - metrics.height() / 2.0, width + 2.0, metrics.height()), Qt.AlignmentFlag.AlignVCenter,
                         text)
        return x + width
