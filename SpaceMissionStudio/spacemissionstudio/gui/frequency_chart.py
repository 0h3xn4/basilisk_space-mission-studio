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

"""One value of a loop's frequency response over the frequency (Attitude ›
Control margins): its gain or its phase, a line for each body axis. The
frequency is logarithmic."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from .theme import current_theme, on_change, ui_font
from .theme.radiation_belts_style import loop_response_style


class FrequencyChart(QWidget):
    """Lines over a logarithmic frequency [Hz]. ``mark``: the value of the
    line that the margins are read from (0 dB, -180 deg); ``every``: the
    values' labels are at multiples of it."""

    def __init__(self, title: str, mark: float, every: float, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.title, self.mark, self.every = title, mark, every
        self.frequency_hz = np.zeros(0)
        self.lines: list[tuple[str, np.ndarray]] = []  # (name, values at frequency_hz)
        self.range = (0.0, 1.0)  # bottom and top
        self.style = loop_response_style(current_theme())
        self.setMinimumHeight(170)  # [px]
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName(title)
        on_change(self._on_theme)

    def _on_theme(self, mode: str) -> None:
        self.style = loop_response_style(mode)
        self.update()

    def set_lines(self, frequency_hz: np.ndarray, lines: list[tuple[str, np.ndarray]], range_: tuple[float, float]) -> None:
        self.frequency_hz, self.lines, self.range = np.asarray(frequency_hz, dtype=float), lines, range_
        self.update()

    def plot_rect(self) -> QRectF:
        """[px] the plot, inside its title and its labels."""
        line, gap = self.fontMetrics().height(), self.style["gap_px"]
        left = self.fontMetrics().horizontalAdvance("-1000") + 2 * gap
        return QRectF(left, line + gap, max(self.width() - left - gap, 1.0), max(self.height() - 2 * line - 3 * gap, 1.0))

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        painter = QPainter(self)
        style = self.style
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.fillRect(self.rect(), QColor(style["surface"]))
            painter.setFont(ui_font("small"))
            plot = self.plot_rect()
            self._paint_title(painter)
            painter.setPen(QPen(QColor(style["border"]), style["border_px"]))
            painter.drawRect(plot)
            if len(self.frequency_hz) < 2:
                return
            low, high = self.range
            logs = np.log10(self.frequency_hz)
            x = plot.left() + (logs - logs[0]) / (logs[-1] - logs[0]) * plot.width()
            self._paint_axes(painter, plot, logs)
            painter.setClipRect(plot)
            for (_name, values), colour in zip(self.lines, style["lines"]):
                y = plot.bottom() - (values - low) / (high - low) * plot.height()
                painter.setPen(QPen(QColor(colour), style["line_px"]))
                painter.drawPolyline(QPolygonF([QPointF(a, b) for a, b in zip(x, np.clip(y, -1.0e4, 1.0e4))]))
        finally:
            painter.end()

    def _paint_title(self, painter: QPainter) -> None:
        """The title, and the lines' names right of it."""
        style, metrics = self.style, painter.fontMetrics()
        painter.setPen(QColor(style["text_secondary"]))
        painter.drawText(QRectF(style["pad_px"], 0.0, self.width(), metrics.height()), Qt.AlignmentFlag.AlignLeft, self.title)
        x, middle = metrics.horizontalAdvance(self.title) + 3 * style["gap_px"], metrics.height() / 2.0
        for (name, _values), colour in zip(self.lines, style["lines"]):
            painter.setPen(QPen(QColor(colour), 2.0 * style["line_px"]))
            painter.drawLine(QPointF(x, middle), QPointF(x + style["swatch_px"], middle))
            x += style["swatch_px"] + style["pad_px"]
            painter.setPen(QColor(style["text_secondary"]))
            painter.drawText(QRectF(x, 0.0, 200.0, metrics.height()), Qt.AlignmentFlag.AlignLeft, name)
            x += metrics.horizontalAdvance(name) + 2 * style["gap_px"]

    def _paint_axes(self, painter: QPainter, plot: QRectF, logs: np.ndarray) -> None:
        style, line = self.style, painter.fontMetrics().height()
        low, high = self.range
        for k in range(math.ceil(low / self.every), math.floor(high / self.every) + 1):
            value = k * self.every
            y = plot.bottom() - (value - low) / (high - low) * plot.height()
            painter.setPen(QPen(QColor(style["text_secondary" if value == self.mark else "border"]), style["border_px"]))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(QColor(style["text_secondary"]))
            painter.drawText(QRectF(0.0, y - line / 2.0, plot.left() - style["pad_px"], line),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{value:g}")
        for power in range(math.ceil(logs[0]), math.floor(logs[-1]) + 1):
            x = plot.left() + (power - logs[0]) / (logs[-1] - logs[0]) * plot.width()
            painter.setPen(QPen(QColor(style["border"]), style["border_px"]))
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
            painter.setPen(QColor(style["text_secondary"]))
            painter.drawText(QRectF(min(max(x - 50.0, 0.0), self.width() - 100.0), plot.bottom() + style["pad_px"], 100.0, line),
                             Qt.AlignmentFlag.AlignHCenter, f"{10.0 ** power:g} Hz")
