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
"""A map of the whole Earth with a quantity in colour bands over it: the
Earth's image, shaded; the bands; the latitude and longitude lines; a
ground track with a marker; and a colour bar. Orbit › Radiation belts and
Orbit › Coverage draw theirs with it."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from .ground_map_widget import GRID_STEP_DEG, TEXTURE_2K, to_pixels, wrap_segments
from .theme import current_theme, on_change

RASTER_WIDTH = 720  # [px] of the bands' image, drawn larger smoothly
_BAR_STEP_PX = 72  # [px] a band's widest swatch in the colour bar


def banded_image(band: np.ndarray, style: dict) -> QImage:
    """``band`` (h, w), the index of each pixel's colour in ``style["bands"]``, as an image; -1 is clear."""
    height, width = band.shape
    colours = np.zeros((len(style["bands"]) + 1, 4), dtype=np.uint8)  # the last row: clear, for band -1
    for k, name in enumerate(style["bands"]):
        c = QColor(name)
        colours[k] = (c.red(), c.green(), c.blue(), round(255 * style["band_alpha"]))
    return QImage(colours[band].tobytes(), width, height, 4 * width, QImage.Format.Format_RGBA8888).copy()


class EarthMapCanvas(QWidget):
    """The map. A subclass gives the look (:meth:`style_now`), the bands
    (:meth:`overlay_image`) and the colour bar (:meth:`edge_texts`)."""

    unit = ""  # after the colour bar
    smooth = True  # the bands' edges are smoothed when they are drawn larger

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.track_deg = np.zeros((0, 2))
        self.index = -1
        self.style = self.style_now(current_theme())
        self._image: QImage | None = None
        self._key = None
        self._texture: QImage | None = None
        self.setMinimumHeight(220)  # [px] the map stays readable in a short window
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        on_change(self._on_theme)

    # -- what a subclass gives ----------------------------------------------------

    def style_now(self, mode: str) -> dict:
        """What the map draws with, for theme ``mode`` (``theme.radiation_belts_style``)."""
        raise NotImplementedError

    def overlay_image(self) -> QImage | None:
        """The bands over the whole Earth, -180 to 180 deg (None: none)."""
        return None

    def edge_texts(self) -> list[str]:
        """The value at each edge of the bands, one more than there are bands; empty: no bands."""
        return []

    def empty_text(self) -> str:
        """What stands in the colour bar's place without bands."""
        return ""

    # -- the map ------------------------------------------------------------------

    def _on_theme(self, mode: str) -> None:
        self.style = self.style_now(mode)
        self._key = None
        self.update()

    def redraw(self) -> None:
        """Draw anew: the data changed."""
        self._on_theme(current_theme())

    def set_index(self, index: int) -> None:
        """The sample of the track to mark (-1: none)."""
        self.index = index
        self.update()

    def map_rect(self) -> QRectF:
        """[px] the map: 2 : 1, above the colour bar."""
        legend = self.fontMetrics().height() + self.style["swatch_px"] + 2 * self.style["gap_px"]
        width, height = max(self.width(), 2), max(self.height() - legend, 1)
        w = min(width, 2.0 * height)
        return QRectF((self.width() - w) / 2.0, 0.0, w, w / 2.0)

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.fillRect(self.rect(), QColor(self.style["margin"]))
            rect = self.map_rect()
            ratio = self.devicePixelRatioF()
            key = (rect.width(), ratio, self.style["mode"])
            if self._image is None or self._key != key:
                self._image, self._key = self._paint_image(rect, ratio), key
            painter.drawImage(rect.topLeft(), self._image)
            self._paint_marker(painter, rect)
            self._paint_legend(painter, rect)
        finally:
            painter.end()

    def _paint_image(self, rect: QRectF, ratio: float) -> QImage:
        style = self.style
        image = QImage(max(1, round(rect.width() * ratio)), max(1, round(rect.height() * ratio)),
                       QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(ratio)
        image.fill(QColor(style["shade"]))
        painter = QPainter(image)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            area = QRectF(0.0, 0.0, rect.width(), rect.height())
            if self._texture is None:
                self._texture = QImage(str(TEXTURE_2K))
            if not self._texture.isNull():
                painter.drawImage(area, self._texture)
            painter.fillRect(area, _colour(style["shade"], style["shade_alpha"]))
            bands = self.overlay_image()
            if bands is not None:
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.smooth)
                painter.drawImage(area, bands)
            painter.setPen(QPen(_colour(style["grid"], style["grid_alpha"]), 1.0))
            for latitude in range(-90 + GRID_STEP_DEG, 90, GRID_STEP_DEG):
                y = (90.0 - latitude) / 180.0 * area.height()
                painter.drawLine(QPointF(0.0, y), QPointF(area.width(), y))
            for longitude in range(-180 + GRID_STEP_DEG, 180, GRID_STEP_DEG):
                x = (longitude + 180.0) / 360.0 * area.width()
                painter.drawLine(QPointF(x, 0.0), QPointF(x, area.height()))
            painter.setPen(QPen(_colour(style["track"], style["track_alpha"]), style["track_px"]))
            for piece in wrap_segments(self.track_deg[:, 0], self.track_deg[:, 1]):
                x, y = to_pixels(piece[:, 0], piece[:, 1], area.width(), area.height())
                painter.drawPolyline(QPolygonF([QPointF(a, b) for a, b in zip(x, y)]))
        finally:
            painter.end()
        return image

    def _paint_marker(self, painter: QPainter, rect: QRectF) -> None:
        if not 0 <= self.index < len(self.track_deg):
            return
        x, y = to_pixels(self.track_deg[self.index, 0], self.track_deg[self.index, 1], rect.width(), rect.height())
        radius = self.style["marker_px"] / 2.0
        painter.setPen(QPen(QColor(self.style["marker_outline"]), 2.0))
        painter.setBrush(QColor(self.style["track"]))
        painter.drawEllipse(QPointF(rect.left() + float(x), rect.top() + float(y)), radius, radius)

    def _paint_legend(self, painter: QPainter, rect: QRectF) -> None:
        style, metrics = self.style, painter.fontMetrics()
        x, top = rect.left(), rect.bottom() + style["gap_px"]
        height = metrics.height()
        edges = self.edge_texts()
        if not edges:
            painter.setPen(QColor(style["text_secondary"]))
            painter.drawText(QRectF(x, top, rect.width(), height), Qt.AlignmentFlag.AlignLeft, self.empty_text())
            return
        # A colour bar: a swatch per band, side by side, with the value at each edge.
        count = len(edges) - 1
        width = min(rect.width() - metrics.horizontalAdvance(self.unit) - 2 * style["gap_px"], count * _BAR_STEP_PX)
        step, bar = width / count, style["swatch_px"]
        for k in range(count):
            painter.fillRect(QRectF(x + k * step, top, step, bar), QColor(style["bands"][k]))
        painter.setPen(QColor(style["text_secondary"]))
        for k, text in enumerate(edges):
            room = metrics.horizontalAdvance(text)
            at = min(max(x + k * step - room / 2.0, x), x + width - room / 2.0)
            painter.drawText(QRectF(at, top + bar, room + 1.0, height), Qt.AlignmentFlag.AlignVCenter, text)
        painter.drawText(QRectF(x + width + 2 * style["gap_px"], top + bar,
                                metrics.horizontalAdvance(self.unit) + 1.0, height), Qt.AlignmentFlag.AlignVCenter,
                         self.unit)


def _colour(name: str, alpha: float) -> QColor:
    colour = QColor(name)
    colour.setAlphaF(alpha)
    return colour
