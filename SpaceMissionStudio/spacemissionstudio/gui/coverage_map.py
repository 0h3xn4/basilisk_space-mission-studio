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
"""The map of Orbit › Coverage: one number of each place
(``analyses.coverage``) in colour bands over the Earth. A place that is
never seen, or has no such number, stays clear. A pause of the pointer
over a place tells all its numbers."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QEvent
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QToolTip, QWidget

from ..analyses import coverage
from .earth_map_canvas import RASTER_WIDTH, EarthMapCanvas, banded_image
from .ground_map_widget import from_pixels
from .theme.radiation_belts_style import radiation_belts_style

MAX_BANDS = 8  # [-]


def band_edges(values: np.ndarray) -> list[float]:
    """The edges of at most :data:`MAX_BANDS` bands over the finite
    ``values``, at round numbers a step of 1, 2 or 5 apart; empty: no value."""
    finite = values[np.isfinite(values)]
    if not len(finite):
        return []
    low, high = float(finite.min()), float(finite.max())
    raw = max((high - low) / MAX_BANDS, abs(high) * 1e-3, 1e-6)
    power = 10.0 ** math.floor(math.log10(raw))
    for step in (k * scale * power for scale in (1.0, 10.0) for k in (1.0, 2.0, 5.0)):
        first, last = math.floor(low / step + 1e-9), math.ceil(high / step - 1e-9)
        if last - first <= MAX_BANDS and step >= raw * 0.999:
            break
    return [round(k * step, 9) for k in range(first, max(last, first + 1) + 1)]


class CoverageMap(EarthMapCanvas):
    """The map. Its owner calls :meth:`set_data`."""

    smooth = False  # the cells keep their edges

    def __init__(self, parent: QWidget | None = None) -> None:
        self.found: coverage.Coverage | None = None
        self.values = np.zeros(0)
        self.edges: list[float] = []
        super().__init__(parent)

    def style_now(self, mode: str) -> dict:
        return radiation_belts_style(mode, len(self.edges) - 1)

    def set_data(self, found: coverage.Coverage | None, key: str = "longest") -> None:
        """The coverage to show (None: none), and which of its numbers (``coverage.QUANTITIES``)."""
        self.found = found
        self.values = coverage.values(found, key) if found is not None else np.zeros(0)
        self.edges = band_edges(self.values)
        self.unit = {name: unit for name, _label, unit in coverage.QUANTITIES}[key]
        self.redraw()

    def overlay_image(self) -> QImage | None:
        if self.found is None or not self.edges:
            return None
        height = RASTER_WIDTH // 2
        latitude, longitude = from_pixels(np.arange(RASTER_WIDTH) + 0.5, np.arange(height) + 0.5, RASTER_WIDTH, height)
        cell = self.found.cells.index_at(latitude[:, None], longitude[None, :])
        band = np.searchsorted(self.edges, self.values, side="right") - 1
        band = np.where(np.isfinite(self.values), np.clip(band, 0, len(self.edges) - 2), -1)
        return banded_image(np.where(cell >= 0, band[cell], -1), self.style)

    def edge_texts(self) -> list[str]:
        return [f"{edge:g}" for edge in self.edges]

    def empty_text(self) -> str:
        return "No place has this number in this run." if self.found is not None else ""

    def text_at(self, x: float, y: float) -> str:
        """What the tooltip says at ``(x, y)`` [px] of the widget; "" beside the region."""
        rect = self.map_rect()
        if self.found is None or not rect.contains(x, y):
            return ""
        latitude, longitude = from_pixels(x - rect.left(), y - rect.top(), rect.width(), rect.height())
        cell = int(self.found.cells.index_at(latitude, longitude))
        return coverage.place_text(self.found, cell) if cell >= 0 else ""

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.ToolTip:
            text = self.text_at(event.pos().x(), event.pos().y())
            QToolTip.showText(event.globalPos(), text, self)
            return True
        return super().event(event)
