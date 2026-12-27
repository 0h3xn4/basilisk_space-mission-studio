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
"""Orbit › Radiation belts › Dose: the dose of the trapped protons and
electrons behind an aluminium shield (``analyses.radiation_dose``), from
the flux the page beside it (Flux) shows.

* **The choices**: the material the dose is in, the shield's shape and
  thickness, and the length of the mission.
* **The values** behind the chosen thickness, part by part.
* **The chart**: the dose against the thickness, on two logarithmic
  scales. A click sets the thickness.
* **The table**: the same for round thicknesses.

Without the electron maps there are only the protons, and **no total**:
the page says so beside the value, not only in its notes.

A material or a shape is worked out in a worker
(:class:`model_worker.SerialWorker`); the thickness and the years only
read and scale what is there.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QFileDialog, QFormLayout, QHBoxLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ..analyses import radiation_dose
from ..engine import radiation_belts, shielding_dose
from ..engine.shielding_dose import GY_PER_KRAD
from .data_table import DataTable, Row
from .feedback import show_toast
from .model_worker import SerialWorker
from .theme import SPACE, current_theme, on_change, ui_font
from .theme.radiation_belts_style import radiation_dose_style
from .value_sheet import NoteList, ValueSheet
from .widgets import ComboBox, NumberField

MAX_DECADES = 7  # [-] of dose the chart shows, down from the highest
CURVE_POINTS = 240  # [-] of a chart line


class DoseChart(QWidget):
    """The dose against the thickness of the shield, both on logarithmic
    scales. ``thickness_clicked(thickness [mm])``: a click in the plot."""

    thickness_clicked = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.thickness_mm = np.geomspace(shielding_dose.MIN_THICKNESS_MM, shielding_dose.MAX_THICKNESS_MM, CURVE_POINTS)
        self.parts: dict[str, np.ndarray] = {}  # part -> [krad]
        self.marker_mm = radiation_dose.DEFAULT_THICKNESS_MM
        self.range = (0, 1)  # powers of ten of the dose [krad]
        self.style = radiation_dose_style(current_theme())
        self.setMinimumHeight(220)  # [px]
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        on_change(self._on_theme)

    def _on_theme(self, mode: str) -> None:
        self.style = radiation_dose_style(mode)
        self.update()

    def set_dose(self, dose: radiation_dose.Dose | None) -> None:
        self.parts = {} if dose is None else {part: values / GY_PER_KRAD
                                              for part, values in dose.parts_gy(self.thickness_mm).items()}
        top = max((float(values.max()) for values in self.parts.values()), default=0.0)
        bottom = min((float(values[values > 0.0].min()) for values in self.parts.values() if np.any(values > 0.0)),
                     default=0.0)
        if top > 0.0:
            high = math.floor(math.log10(top)) + 1
            self.range = (max(high - MAX_DECADES, min(math.floor(math.log10(bottom)), high - 1)), high)
        else:
            self.range = (0, 1)
        self.update()

    def set_marker(self, thickness_mm: float) -> None:
        self.marker_mm = thickness_mm
        self.update()

    def legend(self) -> list[tuple[str, str]]:
        """(colour, text) of each line."""
        names = {**radiation_dose.PARTS, "total": "Total"}
        return [(self.style["parts"][part], names[part]) for part in self.parts]

    def plot_rect(self) -> QRectF:
        """[px] the plot, inside its legend and its labels."""
        line, gap = self.fontMetrics().height(), self.style["gap_px"]
        left = self.fontMetrics().horizontalAdvance("1e-10") + 2 * gap
        return QRectF(left, line + gap, max(self.width() - left - 2 * gap, 1.0),
                      max(self.height() - 3 * line - 3 * gap, 1.0))

    def _x(self, thickness_mm, plot: QRectF):
        low, high = self.thickness_mm[0], self.thickness_mm[-1]
        return plot.left() + np.log(thickness_mm / low) / math.log(high / low) * plot.width()

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        painter = QPainter(self)
        style = self.style
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.fillRect(self.rect(), QColor(style["surface"]))
            painter.setFont(ui_font("small"))
            plot = self.plot_rect()
            self._paint_axes(painter, plot)
            self._paint_legend(painter, plot)
            painter.setPen(QPen(QColor(style["text"]), style["cursor_px"], Qt.PenStyle.DashLine))
            x = float(self._x(self.marker_mm, plot))
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
            painter.setClipRect(plot)
            low, high = self.range
            across = self._x(self.thickness_mm, plot)
            for part, values in self.parts.items():
                shown = values > 0.0
                level = (np.log10(values[shown]) - low) / (high - low)
                y = plot.bottom() - np.maximum(level, -1.0) * plot.height()  # below the plot: clipped
                width = style["total_px"] if part == "total" else style["line_px"]
                painter.setPen(QPen(QColor(style["parts"][part]), width))
                painter.drawPolyline(QPolygonF([QPointF(a, b) for a, b in zip(across[shown], y)]))
        finally:
            painter.end()

    def _paint_axes(self, painter: QPainter, plot: QRectF) -> None:
        style, line = self.style, painter.fontMetrics().height()
        grid, words = QPen(QColor(style["border"]), style["border_px"]), QColor(style["text_secondary"])
        low, high = self.range
        for power in range(low, high + 1, max(1, math.ceil((high - low) * line / plot.height()))):
            y = plot.bottom() - (power - low) / (high - low) * plot.height()
            painter.setPen(grid)
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(words)
            painter.drawText(QRectF(0.0, y - line / 2.0, plot.left() - style["pad_px"], line),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, power_text(power))
        for tick in (0.1, 1.0, 10.0, 100.0):
            x = float(self._x(tick, plot))
            painter.setPen(grid)
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
            painter.setPen(words)
            painter.drawText(QRectF(x - 40.0, plot.bottom() + style["pad_px"], 80.0, line),
                             Qt.AlignmentFlag.AlignHCenter, f"{tick:g}")
        painter.setPen(grid)
        painter.drawRect(plot)
        painter.setPen(words)
        painter.drawText(QRectF(plot.left(), plot.bottom() + line + style["pad_px"], plot.width(), line),
                         Qt.AlignmentFlag.AlignHCenter, "Aluminium [mm]")
        painter.drawText(QRectF(style["pad_px"], 0.0, plot.left(), line), Qt.AlignmentFlag.AlignLeft, "krad")

    def _paint_legend(self, painter: QPainter, plot: QRectF) -> None:
        style, metrics = self.style, painter.fontMetrics()
        x, middle = plot.left(), metrics.height() / 2.0
        for colour, text in self.legend():
            painter.setPen(QPen(QColor(colour), style["total_px"]))
            painter.drawLine(QPointF(x, middle), QPointF(x + style["swatch_px"], middle))
            x += style["swatch_px"] + style["pad_px"]
            width = metrics.horizontalAdvance(text) + 1.0
            painter.setPen(QColor(style["text_secondary"]))
            painter.drawText(QRectF(x, 0.0, width, metrics.height()), Qt.AlignmentFlag.AlignLeft, text)
            x += width + 2 * style["gap_px"]

    def mousePressEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        plot = self.plot_rect()
        if self.parts and event.button() == Qt.MouseButton.LeftButton and plot.contains(event.position()):
            low, high = float(self.thickness_mm[0]), float(self.thickness_mm[-1])
            share = (event.position().x() - plot.left()) / plot.width()
            self.thickness_clicked.emit(low * (high / low) ** share)
        super().mousePressEvent(event)


def power_text(power: int) -> str:
    """10^``power`` as an axis writes it."""
    return f"{10.0 ** power:g}" if -3 <= power < 5 else f"1e{power}"


class DoseView(QWidget):
    """The Dose tab. :meth:`set_belts` gives it the flux along the orbit
    (None: none) and what a record needs of its run."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._found = self._scenario = self._result = None
        self.dose: radiation_dose.Dose | None = None
        self.worker = SerialWorker(self)
        self.worker.finished.connect(self._on_computed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, SPACE["sm"], 0, 0)
        layout.setSpacing(SPACE["sm"])
        top = QHBoxLayout()
        top.setSpacing(SPACE["xl"])
        choices = QVBoxLayout()
        choices.addLayout(self._build_choices())
        choices.addStretch(1)
        top.addLayout(choices)
        self.sheet = ValueSheet(self._title(), empty="Working out the dose...")
        top.addWidget(self.sheet, 1)
        layout.addLayout(top)
        self.chart = DoseChart()
        self.chart.thickness_clicked.connect(self._on_thickness_clicked)
        layout.addWidget(self.chart, 3)
        self.table = DataTable()
        self.table.set_fit_width()
        self.table.setMinimumHeight(180)  # [px] its header and four rows
        layout.addWidget(self.table, 2)
        self.notes = NoteList("note")
        layout.addWidget(self.notes)
        self._refresh()

    def _build_choices(self) -> QFormLayout:
        form = QFormLayout()
        form.setSpacing(SPACE["sm"])
        self.material_combo = ComboBox()
        for key, material in shielding_dose.MATERIALS.items():
            self.material_combo.addItem(material.label, key)
        self.material_combo.setToolTip("The dose is the energy that a small piece of this material takes in, per mass. "
                                       "Silicon is usual for electronics")
        self.geometry_combo = ComboBox()
        for key, (label, tip) in shielding_dose.GEOMETRIES.items():
            self.geometry_combo.addItem(label, key)
            self.geometry_combo.setItemData(self.geometry_combo.count() - 1, tip, Qt.ItemDataRole.ToolTipRole)
        self.geometry_combo.setToolTip("The shape of the aluminium and the place in it. The centre of a solid sphere, "
                                       "with particles from all sides, gives the most dose and is the usual choice")
        self.thickness_field = NumberField("mm", shielding_dose.MIN_THICKNESS_MM, shielding_dose.MAX_THICKNESS_MM,
                                           decimals=2, step=0.5, value=radiation_dose.DEFAULT_THICKNESS_MM)
        self.thickness_field.setToolTip("The aluminium between space and the material, on all sides. A click in the "
                                        "chart sets it too")
        self.years_field = NumberField("yr", 0.01, radiation_dose.MAX_YEARS, decimals=2, step=1.0, value=1.0)
        self.years_field.setToolTip("The dose is of this many years at the mean flux of the run")
        self.save_button = QPushButton("Save dose...")
        self.save_button.setToolTip("Write the record (radiation_dose.json): the choices, the dose per thickness, what "
                                    "it leaves out, the tables and the provenance")
        self.save_button.clicked.connect(self._save_clicked)
        for text, field in (("Dose in", self.material_combo), ("Shield shape", self.geometry_combo),
                            ("Aluminium", self.thickness_field), ("Mission", self.years_field), ("", self.save_button)):
            form.addRow(text, field)
        self.material_combo.currentIndexChanged.connect(self._compute)
        self.geometry_combo.currentIndexChanged.connect(self._compute)
        self.thickness_field.valueChanged.connect(self._on_thickness)
        self.years_field.valueChanged.connect(self._on_years)
        return form

    def set_belts(self, found, scenario=None, result=None) -> None:
        """The flux whose dose is shown (a ``trapped_radiation.TrappedRadiation``)."""
        self._found, self._scenario, self._result = found, scenario, result
        self._compute()

    def _compute(self, _index: int = 0) -> None:
        self.worker.cancel()
        self.dose = None
        self._refresh()
        if self._found is None:
            return
        found, material, geometry = self._found, self.material_combo.currentData(), self.geometry_combo.currentData()
        self.worker.request(lambda: radiation_dose.dose(found, material, geometry))

    def wait(self) -> None:
        """Until the dose asked for is worked out (tests); it still arrives through the event loop."""
        self.worker.wait()

    def _on_computed(self, dose, error: str) -> None:
        if error:
            self.sheet.empty_label.setText(f"No dose: {error.partition(': ')[2] or error}")
            return
        self.dose = dose.of_years(self.years_field.value())
        self._refresh()

    def _on_years(self, years: float) -> None:
        if self.dose is not None:
            self.dose = self.dose.of_years(years)
        self._refresh()

    def _on_thickness_clicked(self, thickness_mm: float) -> None:
        self.thickness_field.setValue(round(thickness_mm, 2))

    def _on_thickness(self, thickness_mm: float) -> None:
        self.chart.set_marker(thickness_mm)
        self._show_values()

    def _refresh(self) -> None:
        self.save_button.setEnabled(self.dose is not None)
        self.chart.set_dose(self.dose)
        if self.dose is None:
            self.table.set_table((), [])
            self.notes.set_notes([])
        else:
            headers = radiation_dose.table_headers(self.dose)
            self.table.set_table(headers, [Row(row) for row in radiation_dose.table_rows(self.dose)],
                                 numeric=tuple(range(len(headers))))
            self.notes.set_notes([note for note in self.dose.notes if note != radiation_belts.MISSING_ELECTRONS])
        self._show_values()

    def _title(self) -> str:
        return f"Behind {self.thickness_field.value():g} mm of aluminium, in {self.years_field.value():g} yr"

    def _show_values(self) -> None:
        """The values behind the chosen thickness; without the electrons, a line in the total's place says so."""
        self.sheet.title_label.setText(self._title())
        if self.dose is None:
            self.sheet.set_rows([])
            return
        parts = self.dose.parts_gy(self.thickness_field.value())
        names = {**radiation_dose.PARTS, "total": "Total"}
        rows = [(names[part], radiation_dose.krad_text(float(values[0])), "krad") for part, values in parts.items()]
        if not self.dose.complete:
            rows += [("Electrons", "Missing", ""), ("Total", "Unknown without the electrons", "")]
        self.sheet.update_values(rows)

    # -- the record ------------------------------------------------------------------

    def _save_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save the radiation dose", "radiation_dose.json", "JSON (*.json)")
        if not path:
            return
        try:
            self.save(Path(path))
        except OSError as exc:
            show_toast(self, f"Could not write {path}: {exc}", kind="error")

    def save(self, path: Path) -> Path:
        """Write the record of the dose shown to ``path``; the chosen thickness is one of its rows."""
        from ..engine import analysis_records

        thickness = np.unique([*radiation_dose.TABLE_THICKNESS_MM, self.thickness_field.value()])
        return analysis_records.write(path, radiation_dose.record(self.dose, self._found, self._scenario, self._result,
                                                                  thickness))
