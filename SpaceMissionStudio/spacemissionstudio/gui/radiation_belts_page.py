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
"""Orbit › Radiation belts (idea I42-15): the trapped protons and
electrons along the last run's orbit (``analyses.trapped_radiation``),
in two tabs, **Flux** and **Dose** (:mod:`gui.radiation_dose_view`: the
dose behind an aluminium shield). The Flux tab:

* **The map**: the flux above the chosen energy at the orbit's mean
  altitude, in bands of a decade over the Earth's image, with the ground
  track. In a low orbit it shows the South Atlantic Anomaly.
* **The chart**: the same flux along the orbit over the run, on a
  logarithmic scale. A click sets the shared time cursor, which the chart
  and the map show.
* **The table**: per energy the mean and the peak flux, the share of the
  time with flux, the fluence of the run and of a year.

**Electrons** need NASA's AE8 maps, which the app does not have. While
they are missing the page works for protons, says so, and offers the
download (Reference Data's own prompt, with the source and the licence).

The belts are computed in a worker (:class:`model_worker.SerialWorker`)
when a run is there and the page is on screen; a hidden page does no work.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..analyses import trapped_radiation as belts
from ..engine import radiation_belts
from .data_table import DataTable, Row
from .feedback import show_toast
from .ground_map_widget import GRID_STEP_DEG, TEXTURE_2K, to_pixels, wrap_segments
from .model_worker import SerialWorker
from .radiation_dose_view import DoseView
from .theme import SPACE, current_theme, on_change, set_role, ui_font
from .theme.radiation_belts_style import radiation_belts_style
from .value_sheet import NoteList
from .widgets import ComboBox, EmptyState, TabWidget

SOLAR_LABELS = (("Worst case", "worst"), ("Solar minimum", "minimum"), ("Solar maximum", "maximum"))
FIELD_LABELS = (("The maps' own", "map"), ("The run's date", "date"))
PARTICLE_LABELS = {"proton": "Protons", "electron": "Electrons"}
DEFAULT_ENERGY_MEV = {"proton": 10.0, "electron": 1.0}  # [MeV] shown at first
MAX_BANDS = 8  # [-] decades of flux the map and the chart show, down from the highest
_BAR_STEP_PX = 72  # [px] a decade's widest swatch in the colour bar
RASTER_WIDTH = 720  # [px] of the flux image, drawn larger smoothly
MAX_CHART_POINTS = 4000  # [-] of the chart's line
UNIT = "1/(cm² s)"
FLUX_TAB, DOSE_TAB = "Flux", "Dose"
_NO_RUN = ("No run yet", "Run a scenario around the Earth: the trapped protons and electrons along its orbits are "
           "shown here.")
_NOT_EARTH = ("No belts for this run", "NASA's belt maps are of the Earth only, and need the positions of a run "
              "around it.")


def decades(flux: np.ndarray) -> tuple[int, int]:
    """``(low, high)``: the flux is shown from 10^low to 10^high, at most
    :data:`MAX_BANDS` decades; ``(0, 0)`` without flux."""
    top = float(np.max(flux, initial=0.0))
    if top <= 0.0:
        return 0, 0
    high = max(math.floor(math.log10(top)) + 1, 1)
    return max(high - MAX_BANDS, 0), high


def flux_text(power: int) -> str:
    """10^``power`` as the legend and the axis write it."""
    return f"{10 ** power:g}" if power < 4 else f"1e{power}"


class BeltMapCanvas(QWidget):
    """The map. Its owner calls :meth:`set_data` and :meth:`set_index`."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.grid: belts.BeltMapGrid | None = None
        self.column = 0
        self.track_deg = np.zeros((0, 2))
        self.index = -1
        self.range = (0, 0)
        self.style = radiation_belts_style(current_theme())
        self._image: QImage | None = None
        self._key = None
        self._texture: QImage | None = None
        self.setMinimumHeight(220)  # [px] the map stays readable in a short window
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        on_change(self._on_theme)

    def _on_theme(self, mode: str) -> None:
        self.style = radiation_belts_style(mode, self.range[1] - self.range[0])
        self._key = None
        self.update()

    def set_data(self, grid, column: int, track_deg: np.ndarray) -> None:
        """The flux map (None: none), the energy's column, and the ground track (n, 2) [deg]."""
        self.grid, self.column, self.track_deg = grid, column, track_deg
        self.range = decades(grid.flux[:, :, column]) if grid is not None else (0, 0)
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

    def flux_image(self) -> QImage | None:
        """The bands, clear where there is no flux of 1 or more."""
        if self.grid is None or self.range == (0, 0):
            return None
        low, high = self.range
        w, h = RASTER_WIDTH, RASTER_WIDTH // 2
        # Half a decade under the scale where there is none, so that an edge lies between two grid points.
        logs = np.log10(np.maximum(self.grid.flux[:, :, self.column], 10.0 ** (low - 0.5)))
        column = (np.arange(w) + 0.5) / w * (len(self.grid.longitudes_deg) - 1)
        row = (1.0 - (np.arange(h) + 0.5) / h) * (len(self.grid.latitudes_deg) - 1)
        i, j = np.floor(row).astype(int), np.floor(column).astype(int)
        u, v = (row - i)[:, None], (column - j)[None, :]
        value = ((1 - u) * ((1 - v) * logs[np.ix_(i, j)] + v * logs[np.ix_(i, j + 1)])
                 + u * ((1 - v) * logs[np.ix_(i + 1, j)] + v * logs[np.ix_(i + 1, j + 1)]))
        band = np.clip(np.floor(value).astype(int) - low, -1, high - low - 1)
        colours = np.zeros((high - low + 1, 4), dtype=np.uint8)  # the last row: clear, for band -1
        for k, name in enumerate(self.style["bands"]):
            c = QColor(name)
            colours[k] = (c.red(), c.green(), c.blue(), round(255 * self.style["band_alpha"]))
        rgba = colours[band]
        return QImage(rgba.tobytes(), w, h, 4 * w, QImage.Format.Format_RGBA8888).copy()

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
            flux = self.flux_image()
            if flux is not None:
                painter.drawImage(area, flux)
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

    def legend(self) -> list[tuple[str, str]]:
        """(colour, text) of each band, lowest first."""
        low, high = self.range
        return [(self.style["bands"][k], f"{flux_text(low + k)} to {flux_text(low + k + 1)}") for k in range(high - low)]

    def _paint_legend(self, painter: QPainter, rect: QRectF) -> None:
        style, metrics = self.style, painter.fontMetrics()
        x, top = rect.left(), rect.bottom() + style["gap_px"]
        height = metrics.height()
        entries = self.legend()
        if not entries:
            painter.setPen(QColor(style["text_secondary"]))
            painter.drawText(QRectF(x, top, rect.width(), height), Qt.AlignmentFlag.AlignLeft,
                             "No flux above this energy at this altitude." if self.grid is not None else "")
            return
        # A colour bar: a swatch per decade, side by side, with the flux at each edge.
        width = min(rect.width() - metrics.horizontalAdvance(UNIT) - 2 * style["gap_px"], len(entries) * _BAR_STEP_PX)
        step, bar = width / len(entries), style["swatch_px"]
        for k, (colour, _text) in enumerate(entries):
            painter.fillRect(QRectF(x + k * step, top, step, bar), QColor(colour))
        painter.setPen(QColor(style["text_secondary"]))
        low = self.range[0]
        for k in range(len(entries) + 1):
            text = flux_text(low + k)
            room = metrics.horizontalAdvance(text)
            at = min(max(x + k * step - room / 2.0, x), x + width - room / 2.0)
            painter.drawText(QRectF(at, top + bar, room + 1.0, height), Qt.AlignmentFlag.AlignVCenter, text)
        painter.drawText(QRectF(x + width + 2 * style["gap_px"], top + bar, metrics.horizontalAdvance(UNIT) + 1.0, height),
                         Qt.AlignmentFlag.AlignVCenter, UNIT)


class FluxChart(QWidget):
    """The flux along the orbit over the run, on a logarithmic scale.
    ``time_clicked(time [s])``: a click in the plot."""

    time_clicked = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.time_s = np.zeros(0)
        self.flux = np.zeros(0)
        self.title = ""
        self.range = (0, 0)
        self.cursor_s: float | None = None
        self.style = radiation_belts_style(current_theme())
        self.setMinimumHeight(150)  # [px]
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        on_change(self._on_theme)

    def _on_theme(self, mode: str) -> None:
        self.style = radiation_belts_style(mode)
        self.update()

    def set_data(self, time_s: np.ndarray, flux: np.ndarray, title: str) -> None:
        """The flux (n,) at ``time_s`` (n,) [s]; each drawn point is the largest of the samples it stands for."""
        stride = max(1, math.ceil(len(time_s) / MAX_CHART_POINTS))
        starts = np.arange(0, len(time_s), stride)
        self.time_s = np.asarray(time_s, dtype=float)[starts]
        self.flux = np.maximum.reduceat(flux, starts) if len(flux) else np.zeros(0)
        self.title, self.range = title, decades(self.flux)
        self.update()

    def set_cursor(self, time_s: float | None) -> None:
        self.cursor_s = time_s
        self.update()

    def plot_rect(self) -> QRectF:
        """[px] the plot, inside its title and its labels."""
        line = self.fontMetrics().height()
        left = self.fontMetrics().horizontalAdvance("1e10") + 2 * self.style["gap_px"]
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
            painter.setPen(QPen(QColor(style["border"]), style["border_px"]))
            painter.drawRect(plot)
            if len(self.time_s) < 2:
                return
            low, high = self.range if self.range != (0, 0) else (0, 1)
            self._paint_axes(painter, plot, line, low, high)
            with np.errstate(divide="ignore"):
                level = np.clip((np.log10(self.flux) - low) / (high - low), 0.0, 1.0)
            x, y = self._x(self.time_s, plot), plot.bottom() - level * plot.height()
            painter.setPen(QPen(QColor(style["line"]), style["line_px"]))
            painter.drawPolyline(QPolygonF([QPointF(a, b) for a, b in zip(x, y)]))
            if self.cursor_s is not None and self.time_s[0] <= self.cursor_s <= self.time_s[-1]:
                painter.setPen(QPen(QColor(style["text"]), style["cursor_px"]))
                at = self._x(self.cursor_s, plot)
                painter.drawLine(QPointF(at, plot.top()), QPointF(at, plot.bottom()))
        finally:
            painter.end()

    def _paint_axes(self, painter: QPainter, plot: QRectF, line: int, low: int, high: int) -> None:
        style = self.style
        every = max(1, math.ceil((high - low) * line / plot.height()))
        for power in range(low, high + 1, every):
            y = plot.bottom() - (power - low) / (high - low) * plot.height()
            painter.setPen(QPen(QColor(style["border"]), style["border_px"]))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(QColor(style["text_secondary"]))
            painter.drawText(QRectF(0.0, y - line / 2.0, plot.left() - style["pad_px"], line),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, flux_text(power))
        scale, unit = _time_unit(self.time_s[-1] - self.time_s[0])
        for tick in _ticks(self.time_s[0] / scale, self.time_s[-1] / scale):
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


def _time_unit(span_s: float) -> tuple[float, str]:
    """``(seconds per unit, its name)`` that reads best over ``span_s``."""
    if span_s >= 3.0 * 86400.0:
        return 86400.0, "d"
    return (3600.0, "h") if span_s >= 2.0 * 3600.0 else (60.0, "min")


def _ticks(low: float, high: float, about: int = 6) -> list[float]:
    """Round values (1, 2, 3, 6 or 12 times a power of ten) from ``low`` to ``high``."""
    raw = max(high - low, 1e-9) / about
    power = 10.0 ** math.floor(math.log10(raw))
    step = next(s * power for s in (1.0, 2.0, 3.0, 6.0, 12.0) if s * power >= raw)
    return [k * step for k in range(math.ceil(low / step - 1e-9), math.floor(high / step + 1e-9) + 1)]


def _colour(name: str, alpha: float) -> QColor:
    colour = QColor(name)
    colour.setAlphaF(alpha)
    return colour


def compute(result, scenario, name: str, solar: str, field_choice: str) -> tuple:
    """In the worker: the belts along the orbit, and per particle the map at the orbit's mean altitude."""
    found = belts.trapped_radiation(result, scenario, name, solar, field_choice)
    maps = {particle: belts.belt_map(scenario, particle, found.mean_altitude_km, solar, field_choice)
            for particle in found.belts}
    return found, maps


class RadiationBeltsPage(QWidget):
    """Orbit › Radiation belts. :meth:`set_run` gives it the run;
    :meth:`set_time_cursor` the shared cursor. ``run_requested``: the empty
    state's Run; ``electrons_requested``: the download of the electron maps."""

    run_requested = Signal()
    electrons_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._result = None
        self._label = ""
        self._time_cursor = None
        self._dirty = False  # something waits to be computed until the page is shown
        self._had_electrons = False  # whether AE8 was there when the belts shown were computed
        self.found: belts.TrappedRadiation | None = None
        self.maps: dict = {}
        self.worker = SerialWorker(self)
        self.worker.finished.connect(self._on_computed)
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        layout.addLayout(self._build_bar())
        self.stack = QStackedWidget()
        self.empty = EmptyState(*_NO_RUN, "Run")
        self.empty.button.clicked.connect(self.run_requested)
        self.stack.addWidget(self.empty)
        scroll = QScrollArea()  # a short window scrolls the page rather than squeeze its map and its table
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self._build_content())
        self.stack.addWidget(scroll)
        layout.addWidget(self.stack, 1)
        self._refresh_enabled()

    def _build_bar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setSpacing(SPACE["sm"])
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setToolTip("The spacecraft whose orbit the belts are read along")
        self.solar_combo = ComboBox()
        for label, key in SOLAR_LABELS:
            self.solar_combo.addItem(label, key)
        self.solar_combo.setToolTip("Which of NASA's maps are read. Worst case: the ones with more flux, solar minimum "
                                    "for protons (AP8 MIN) and solar maximum for electrons (AE8 MAX)")
        self.field_combo = ComboBox()
        for label, key in FIELD_LABELS:
            self.field_combo.addItem(label, key)
        self.field_combo.setToolTip("The magnetic field the maps are read in. Their own (1960 or 1970) gives the right "
                                    "flux in low orbits, with the South Atlantic Anomaly where it was then. The run's "
                                    "date puts the anomaly where it is now, with too much flux")
        for text, combo, stretch in (("Spacecraft", self.spacecraft_combo, 1), ("Solar activity", self.solar_combo, 0),
                                     ("Magnetic field", self.field_combo, 0)):
            bar.addWidget(QLabel(text))
            bar.addWidget(combo, stretch)
            combo.currentIndexChanged.connect(self._on_choice)
        self.save_button = QPushButton("Save...")
        self.save_button.setToolTip("Write the record (radiation_belts.json): the choices, the maps, the flux and "
                                    "fluence per energy, and the provenance")
        self.save_button.clicked.connect(self._save_clicked)
        bar.addWidget(self.save_button)
        return bar

    def _build_content(self) -> QWidget:
        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        self.missing = QWidget()
        missing = QHBoxLayout(self.missing)
        missing.setContentsMargins(0, 0, 0, 0)
        self.missing_label = QLabel("Electrons are missing. NASA's electron maps (AE8) cannot come with the app: "
                                    "their licence does not allow it. You can download them.")
        self.missing_label.setWordWrap(True)
        missing.addWidget(self.missing_label, 1)
        self.electrons_button = QPushButton("Get electron maps...")
        self.electrons_button.setToolTip("Shows the source, the size and the licence, and asks before it downloads")
        self.electrons_button.clicked.connect(self.electrons_requested)
        missing.addWidget(self.electrons_button)
        column.addWidget(self.missing)
        self.tabs = TabWidget()
        self.tabs.addTab(self._build_flux(), FLUX_TAB)
        self.dose_view = DoseView()
        self.tabs.addTab(self.dose_view, DOSE_TAB)
        column.addWidget(self.tabs, 1)
        return content

    def _build_flux(self) -> QWidget:
        flux = QWidget()
        column = QVBoxLayout(flux)
        column.setContentsMargins(0, SPACE["sm"], 0, 0)
        column.setSpacing(SPACE["sm"])
        picks = QHBoxLayout()
        picks.setSpacing(SPACE["sm"])
        self.particle_combo = ComboBox()
        self.particle_combo.setToolTip("The particle the map, the chart and the table show")
        self.particle_combo.currentIndexChanged.connect(self._on_particle)
        self.energy_combo = ComboBox()
        self.energy_combo.setToolTip("The map and the chart show the flux of all particles above this energy")
        self.energy_combo.currentIndexChanged.connect(self._show_flux)
        for text, combo in (("Particle", self.particle_combo), ("Above", self.energy_combo)):
            picks.addWidget(QLabel(text))
            picks.addWidget(combo)
        self.caption = set_role(QLabel(""), tone="secondary")
        self.caption.setWordWrap(True)
        picks.addWidget(self.caption, 1)
        column.addLayout(picks)
        self.map = BeltMapCanvas()
        column.addWidget(self.map, 3)
        self.chart = FluxChart()
        self.chart.time_clicked.connect(self._on_time_clicked)
        column.addWidget(self.chart, 2)
        self.table = DataTable()
        self.table.set_fit_width()
        self.table.setMinimumHeight(180)  # [px] its header and four rows
        column.addWidget(self.table, 2)
        self.notes = NoteList("note")
        column.addWidget(self.notes)
        return flux

    # -- the run ----------------------------------------------------------------

    def set_run(self, scenario, result, label: str = "") -> None:
        """The run shown (None: none)."""
        self._scenario, self._result, self._label = scenario, result, label
        names = belts.spacecraft_names(scenario, result)
        current = self.spacecraft_combo.currentText()
        self.spacecraft_combo.blockSignals(True)
        self.spacecraft_combo.clear()
        self.spacecraft_combo.addItems(names)
        if current in names:
            self.spacecraft_combo.setCurrentText(current)
        self.spacecraft_combo.blockSignals(False)
        self._forget()
        if not names:
            self._show_empty(*(_NO_RUN if result is None else _NOT_EARTH), run=result is None)
        self._ask()

    def _forget(self) -> None:
        self.worker.cancel()
        self.found, self.maps = None, {}
        self.dose_view.set_belts(None)
        self._refresh_enabled()

    def _ask(self) -> None:
        """Compute for the choices now, or when the page is next shown."""
        self._dirty = bool(self.spacecraft_combo.currentText()) and self._result is not None
        if self._dirty and self.isVisible():
            self._compute()

    def _on_choice(self, _index: int) -> None:
        self._forget()
        self._ask()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().showEvent(event)
        self.refresh_electrons()
        if self._dirty:
            self._compute()

    def refresh_electrons(self) -> None:
        """Compute again when the electron maps came (or went) since the belts shown were computed."""
        if self.found is not None and radiation_belts.available("electron") != self._had_electrons:
            self._on_choice(0)

    def _compute(self) -> None:
        self._dirty = False
        result, scenario, name = self._result, self._scenario, self.spacecraft_combo.currentText()
        solar, field_choice = self.solar_combo.currentData(), self.field_combo.currentData()
        self._show_empty("Reading the belts...", f"{name}: the magnetic field along the orbit, then NASA's maps in it.",
                         run=False)
        self.worker.request(lambda: compute(result, scenario, name, solar, field_choice))

    def wait(self) -> None:
        """Until the belts asked for are computed (tests); the result still arrives through the event loop."""
        self.worker.wait()

    def _show_empty(self, title: str, text: str, run: bool) -> None:
        self.empty.set_text(title, text, "Run")
        self.empty.button.setVisible(run)
        self.stack.setCurrentIndex(0)

    def _on_computed(self, answer, error: str) -> None:
        if error:
            self._show_empty("The belts could not be read", error.partition(": ")[2] or error, run=False)
            return
        self.found, self.maps = answer
        self._had_electrons = "electron" in self.found.belts
        self.missing.setVisible(not self._had_electrons)
        self.notes.set_notes([note for note in self.found.notes if note != radiation_belts.MISSING_ELECTRONS])
        current = self.particle_combo.currentData()
        self.particle_combo.blockSignals(True)
        self.particle_combo.clear()
        for particle in self.found.belts:
            self.particle_combo.addItem(PARTICLE_LABELS[particle], particle)
        self.particle_combo.setCurrentIndex(max(self.particle_combo.findData(current), 0))
        self.particle_combo.blockSignals(False)
        self._on_particle()
        self.dose_view.set_belts(self.found, self._scenario, self._result)
        self.stack.setCurrentIndex(1)
        self._refresh_enabled()
        self._on_cursor_moved()

    def _refresh_enabled(self) -> None:
        self.save_button.setEnabled(self.found is not None)

    # -- the particle and the energy ----------------------------------------------

    def _belt(self) -> belts.BeltFlux | None:
        return None if self.found is None else self.found.belts.get(self.particle_combo.currentData())

    def _on_particle(self, _index: int = 0) -> None:
        belt = self._belt()
        if belt is None:
            return
        self.energy_combo.blockSignals(True)
        self.energy_combo.clear()
        self.energy_combo.addItems([f"{energy:g} MeV" for energy in belt.energies_mev])
        self.energy_combo.setCurrentIndex(belt.column(DEFAULT_ENERGY_MEV[belt.particle]))
        self.energy_combo.blockSignals(False)
        self.table.set_table(belts.SPECTRUM_HEADERS, [Row(row) for row in belts.spectrum_rows(belt)],
                             numeric=tuple(range(len(belts.SPECTRUM_HEADERS))))
        self._show_flux()

    def _show_flux(self, _index: int = 0) -> None:
        belt, column = self._belt(), self.energy_combo.currentIndex()
        if belt is None or column < 0:
            return
        what = f"{PARTICLE_LABELS[belt.particle]} above {belt.energies_mev[column]:g} MeV"
        run = f"{self._label}, " if self._label else ""
        self.caption.setText(f"{run}{belt.label} in {belt.field_name}. Map at the mean altitude, "
                             f"{self.found.mean_altitude_km:,.0f} km, with the ground track.")
        self.map.set_data(self.maps[belt.particle], column, self.found.track_deg)
        self.map.setAccessibleName(f"World map: {what}")
        self.chart.set_data(self.found.time_s, belt.flux[:, column], f"{what} along the orbit [{UNIT}]")

    # -- the time cursor ----------------------------------------------------------

    def set_time_cursor(self, cursor) -> None:
        """Follow ``cursor`` (a :class:`gui.time_cursor.TimeCursor`); a click in the chart sets it."""
        self._time_cursor = cursor
        cursor.changed.connect(self._on_cursor_moved)

    def _on_time_clicked(self, time_s: float) -> None:
        if self._time_cursor is not None:
            self._time_cursor.set_time(time_s)

    def _on_cursor_moved(self, _time_s=None) -> None:
        time_s = self._time_cursor.time_s if self._time_cursor is not None else None
        self.chart.set_cursor(time_s)
        index = -1
        if time_s is not None and self.found is not None:
            index = int(np.argmin(np.abs(self.found.time_s - time_s)))
        self.map.set_index(index)

    # -- the record ------------------------------------------------------------------

    def _save_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save the radiation belts", "radiation_belts.json", "JSON (*.json)")
        if not path:
            return
        try:
            self.save(Path(path))
        except OSError as exc:
            show_toast(self, f"Could not write {path}: {exc}", kind="error")

    def save(self, path: Path) -> Path:
        """Write the record of the belts shown to ``path``."""
        from ..engine import analysis_records

        return analysis_records.write(path, belts.record(self.found, self._scenario, self._result))
