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
"""A chart of values over the time of a run, on a logarithmic scale:
the flux of Orbit › Radiation belts, and how well an orbit is known
(Orbit › Orbit knowledge). Each gives its lines, its colours and its
title."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from .theme import current_theme, on_change, ui_font

MAX_CHART_POINTS = 4000  # [-] of a line


class LogTimeChart(QWidget):
    """Lines over time. ``style_of(theme mode)`` gives the look, with the
    colour of each line under ``lines``; ``power_text(power)`` writes a
    power of ten. ``time_clicked(time [s])``: a click in the plot."""

    time_clicked = Signal(float)

    def __init__(self, style_of, power_text, widest: str = "1e10", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._style_of, self._power_text, self._widest = style_of, power_text, widest
        self.time_s = np.zeros(0)
        self.lines: list[tuple[str, np.ndarray]] = []  # (name, values at time_s)
        self.title = ""
        self.range = (0, 0)  # powers of ten, bottom and top
        self.cursor_s: float | None = None
        self.style = style_of(current_theme())
        self.setMinimumHeight(150)  # [px]
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        on_change(self._on_theme)

    def _on_theme(self, mode: str) -> None:
        self.style = self._style_of(mode)
        self.update()

    def set_lines(self, time_s: np.ndarray, lines: list[tuple[str, np.ndarray]], range_: tuple[int, int],
                  title: str) -> None:
        """``(name, values (n,))`` at ``time_s`` (n,) [s]; each drawn point is the largest of the samples it stands for."""
        stride = max(1, math.ceil(len(time_s) / MAX_CHART_POINTS))
        starts = np.arange(0, len(time_s), stride)
        self.time_s = np.asarray(time_s, dtype=float)[starts]
        self.lines = [(name, np.maximum.reduceat(values, starts) if len(values) else np.zeros(0))
                      for name, values in lines]
        self.range, self.title = range_, title
        self.update()

    def set_cursor(self, time_s: float | None) -> None:
        self.cursor_s = time_s
        self.update()

    def plot_rect(self) -> QRectF:
        """[px] the plot, inside its title and its labels."""
        line = self.fontMetrics().height()
        left = self.fontMetrics().horizontalAdvance(self._widest) + 2 * self.style["gap_px"]
        return QRectF(left, line + self.style["gap_px"], max(self.width() - left - self.style["gap_px"], 1.0),
                      max(self.height() - 2 * line - 3 * self.style["gap_px"], 1.0))

    def _x(self, time_s, plot: QRectF):
        span = (self.time_s[-1] - self.time_s[0]) or 1.0
        return plot.left() + (time_s - self.time_s[0]) / span * plot.width()

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        painter = QPainter(self)
        style = self.style
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.fillRect(self.rect(), QColor(style["surface"]))
            painter.setFont(ui_font("small"))
            plot, line = self.plot_rect(), painter.fontMetrics().height()
            painter.setPen(QColor(style["text_secondary"]))
            painter.drawText(QRectF(style["pad_px"], 0.0, self.width(), line), Qt.AlignmentFlag.AlignLeft, self.title)
            if len(self.lines) > 1:
                self._paint_legend(painter)
            painter.setPen(QPen(QColor(style["border"]), style["border_px"]))
            painter.drawRect(plot)
            if len(self.time_s) < 2:
                return
            low, high = self.range if self.range != (0, 0) else (0, 1)
            self._paint_axes(painter, plot, line, low, high)
            for (_name, values), colour in zip(self.lines, style["lines"]):
                with np.errstate(divide="ignore"):
                    level = np.clip((np.log10(values) - low) / (high - low), 0.0, 1.0)
                x, y = self._x(self.time_s, plot), plot.bottom() - level * plot.height()
                painter.setPen(QPen(QColor(colour), style["line_px"]))
                painter.drawPolyline(QPolygonF([QPointF(a, b) for a, b in zip(x, y)]))
            if self.cursor_s is not None and self.time_s[0] <= self.cursor_s <= self.time_s[-1]:
                painter.setPen(QPen(QColor(style["text"]), style["cursor_px"]))
                at = self._x(self.cursor_s, plot)
                painter.drawLine(QPointF(at, plot.top()), QPointF(at, plot.bottom()))
        finally:
            painter.end()

    def _paint_legend(self, painter: QPainter) -> None:
        """The lines' names, right of the title."""
        style, metrics = self.style, painter.fontMetrics()
        x, middle = metrics.horizontalAdvance(self.title) + 3 * style["gap_px"], metrics.height() / 2.0
        for (name, _values), colour in zip(self.lines, style["lines"]):
            painter.setPen(QPen(QColor(colour), 2.0 * style["line_px"]))
            painter.drawLine(QPointF(x, middle), QPointF(x + style["swatch_px"], middle))
            x += style["swatch_px"] + style["pad_px"]
            width = metrics.horizontalAdvance(name) + 1.0
            painter.setPen(QColor(style["text_secondary"]))
            painter.drawText(QRectF(x, 0.0, width, metrics.height()), Qt.AlignmentFlag.AlignLeft, name)
            x += width + 2 * style["gap_px"]

    def _paint_axes(self, painter: QPainter, plot: QRectF, line: int, low: int, high: int) -> None:
        style = self.style
        every = max(1, math.ceil((high - low) * line / plot.height()))
        for power in range(low, high + 1, every):
            y = plot.bottom() - (power - low) / (high - low) * plot.height()
            painter.setPen(QPen(QColor(style["border"]), style["border_px"]))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(QColor(style["text_secondary"]))
            painter.drawText(QRectF(0.0, y - line / 2.0, plot.left() - style["pad_px"], line),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self._power_text(power))
        scale, unit = time_unit(self.time_s[-1] - self.time_s[0])
        for tick in ticks(self.time_s[0] / scale, self.time_s[-1] / scale):
            x = self._x(tick * scale, plot)
            half = painter.fontMetrics().horizontalAdvance(f"{tick:g} {unit}") / 2.0 + 1.0
            x = min(max(x, half), self.width() - half)  # the last label stays inside the chart
            painter.drawText(QRectF(x - 40.0, plot.bottom() + style["pad_px"], 80.0, line),
                             Qt.AlignmentFlag.AlignHCenter, f"{tick:g} {unit}")

    def mousePressEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        plot = self.plot_rect()
        if len(self.time_s) >= 2 and event.button() == Qt.MouseButton.LeftButton and plot.contains(event.position()):
            share = (event.position().x() - plot.left()) / plot.width()
            self.time_clicked.emit(float(self.time_s[0] + share * (self.time_s[-1] - self.time_s[0])))
        super().mousePressEvent(event)


def time_unit(span_s: float) -> tuple[float, str]:
    """``(seconds per unit, its name)`` that reads best over ``span_s``."""
    if span_s >= 3.0 * 86400.0:
        return 86400.0, "d"
    return (3600.0, "h") if span_s >= 2.0 * 3600.0 else (60.0, "min")


def ticks(low: float, high: float, about: int = 6) -> list[float]:
    """Round values (1, 2, 3, 6 or 12 times a power of ten) from ``low`` to ``high``."""
    raw = max(high - low, 1e-9) / about
    power = 10.0 ** math.floor(math.log10(raw))
    step = next(s * power for s in (1.0, 2.0, 3.0, 6.0, 12.0) if s * power >= raw)
    return [k * step for k in range(math.ceil(low / step - 1e-9), math.floor(high / step + 1e-9) + 1)]
