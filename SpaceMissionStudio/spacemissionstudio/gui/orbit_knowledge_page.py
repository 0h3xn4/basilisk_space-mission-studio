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
"""Orbit › Orbit knowledge (GMAT review GM-05, decisions OK-1 to OK-9):
how well the orbit of the run shown can be known with the tracking that
the fields describe (``analyses.orbit_knowledge``), as a chart over time
and a table.

A change of a field works it out again, in a worker
(:class:`model_worker.SerialWorker`), a quarter of a second after the last
key and only while the page shows. Nothing of the page is in the scenario.
"""

from __future__ import annotations

import math
import threading
from pathlib import Path

import numpy as np
from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..analyses import orbit_knowledge as ok
from .data_table import DataTable, Row
from .feedback import report
from .field_rows import labelled, together
from .log_time_chart import LogTimeChart
from .model_worker import SerialWorker
from .theme import SPACE, set_role
from .theme.radiation_belts_style import orbit_knowledge_style
from .value_sheet import NoteList, ValueSheet
from .widgets import ComboBox, EmptyState, NumberField, flow_row

WORK_DELAY_MS = 250  # [ms] after the last change of a field
MAX_DECADES = 6  # [-] the chart shows, down from the highest
DEFAULT_ANGLE_DEG, DEFAULT_GNSS_M = 0.05, 10.0  # [deg], [m] the fields' values before a choice
_DAY_S = 86400.0  # [s]
_MM, _NM = 1.0e-3, 1.0e-9  # [m]
_ALL, _NONE = "All stations", "No station"
_INTRO = ("How well the orbit of the run can be known with the tracking below, and how fast it is lost without "
          "tracking. An estimate from noise and geometry: no measurement is made up.")


class OrbitKnowledgePage(QWidget):
    """The page. :meth:`set_run` gives it the run shown."""

    run_requested = Signal()  # the empty state's Run

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._run: tuple | None = None  # (scenario, result, label)
        self._dirty = True
        self._filling = False
        self._stop = threading.Event()  # of the work that runs
        self.found: ok.Knowledge | None = None
        self.worker = SerialWorker(self)
        self.worker.finished.connect(self._on_worked)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(WORK_DELAY_MS)
        self._timer.timeout.connect(self.work_now)
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        intro = set_role(QLabel(_INTRO), tone="secondary")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self._build_tracking(layout)
        self._build_model(layout)
        self.stack = QStackedWidget()
        self.empty = EmptyState("No run yet", "", "Run")
        self.empty.button.clicked.connect(self.run_requested)
        self.stack.addWidget(self.empty)
        scroll = QScrollArea()  # a short window scrolls the page rather than squeeze its chart and its table
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self._build_found())
        self.stack.addWidget(scroll)
        layout.addWidget(self.stack, 1)
        self.set_run(None, None)

    def _measured(self, text: str, tip: str, field: NumberField, on: bool) -> tuple[QCheckBox, QWidget]:
        """A box that says whether something is measured, and the field of its noise."""
        box = QCheckBox(text)
        box.setChecked(on)
        box.setToolTip(tip)
        field.setToolTip("One standard deviation of the noise of one measurement")
        field.setAccessibleName(f"{text} noise")
        box.toggled.connect(self._on_boxes)
        field.valueChanged.connect(self._ask)
        return box, together(box, field)

    def _build_tracking(self, layout: QVBoxLayout) -> None:
        start = ok.Tracking()
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setToolTip("The spacecraft of the run")
        self.station_combo = ComboBox()
        self.station_combo.setToolTip("The ground stations that track. A station measures while the spacecraft is above "
                                      "its lowest elevation")
        self.range_field = NumberField("m", 0.001, 1e6, 3, 1.0, start.range_m)
        self.range_box, range_ = self._measured("Range", "The distance from the station", self.range_field, True)
        self.bias_field = NumberField("m", 0.0, 1e6, 3, 1.0, start.range_bias_m)
        self.bias_field.setToolTip("One standard deviation of a constant error of each station's range. It is estimated "
                                   "with the orbit")
        self.rate_field = NumberField("mm/s", 0.001, 1e6, 3, 0.1, start.range_rate_m_s / _MM)
        self.rate_box, rate = self._measured("Range rate", "The speed away from the station, from the Doppler shift",
                                             self.rate_field, True)
        self.angle_field = NumberField("deg", 1e-5, 45.0, 4, 0.01, DEFAULT_ANGLE_DEG)
        self.angle_box, angle = self._measured("Angles", "The two pointing angles of the station's antenna",
                                               self.angle_field, False)
        self.gnss_field = NumberField("m", 0.001, 1e6, 3, 1.0, DEFAULT_GNSS_M)
        self.gnss_box, gnss = self._measured("GNSS position", "A GNSS receiver on the spacecraft, on each axis",
                                             self.gnss_field, False)
        self.interval_field = NumberField("s", 1.0, 86400.0, 1, 10.0, start.interval_s)
        self.interval_field.setToolTip("The time between two measurements")
        self.until_box = QCheckBox("Stop after")
        self.until_box.setToolTip("Stop the tracking then. The rest of the run is a prediction")
        self.until_field = NumberField("d", 0.0, 1e5, 3, 0.5, 1.0)
        self.until_field.setToolTip("The time of the last measurement, in days after the run's epoch")
        layout.addWidget(flow_row(
            labelled("Spacecraft", self.spacecraft_combo), labelled("Tracked by", self.station_combo),
            range_, labelled("Range bias", self.bias_field), rate, angle, gnss,
            labelled("One every", self.interval_field), together(self.until_box, self.until_field),
            spacing=SPACE["md"]))
        self.spacecraft_combo.currentIndexChanged.connect(self._ask)
        self.station_combo.currentIndexChanged.connect(self._on_boxes)
        self.until_box.toggled.connect(self._on_boxes)
        for field in (self.bias_field, self.interval_field, self.until_field):
            field.valueChanged.connect(self._ask)

    def _build_model(self, layout: QVBoxLayout) -> None:
        start = ok.Model()
        self.position_field = NumberField("m", 0.001, 1e9, 3, 100.0, start.position_m)
        self.position_field.setToolTip("One standard deviation of the position on each axis, before the first "
                                       "measurement")
        self.velocity_field = NumberField("m/s", 1e-6, 1e4, 4, 0.1, start.velocity_m_s)
        self.velocity_field.setToolTip("One standard deviation of the velocity on each axis, before the first "
                                       "measurement")
        self.drag_field = NumberField("%", 0.0, 1000.0, 1, 5.0, start.drag_pct)
        self.drag_field.setToolTip("One standard deviation of the error of the drag. Models of the air's density are "
                                   "about 15 % wrong (F. A. Marcos, AIAA 2006-470)")
        self.acceleration_field = NumberField("nm/s²", 0.0, 1e9, 2, 1.0, start.acceleration_m_s2 / _NM)
        self.acceleration_field.setToolTip("One standard deviation, on each axis, of an acceleration that the orbit "
                                           "model of the ground does not have. It is another one after about 10 minutes")
        layout.addWidget(flow_row(
            labelled("Known at the start: position", self.position_field), labelled("velocity", self.velocity_field),
            labelled("Error of the drag", self.drag_field),
            labelled("Unmodelled acceleration", self.acceleration_field), spacing=SPACE["md"]))
        for field in (self.position_field, self.velocity_field, self.drag_field, self.acceleration_field):
            field.valueChanged.connect(self._ask)

    def _build_found(self) -> QWidget:
        found = QWidget()
        column = QVBoxLayout(found)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        self.save_button = QPushButton("Save CSV...")
        self.save_button.setToolTip("Write one standard deviation of the position and the velocity at each step")
        self.save_button.clicked.connect(self._on_save)
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(self.summary, 1)
        top.addWidget(self.save_button)
        column.addLayout(top)
        self.chart = LogTimeChart(orbit_knowledge_style, _metres, widest="0.001")
        self.chart.setMinimumHeight(220)  # [px]
        self.chart.setAccessibleName("How well the position is known, over time")
        self.sheet = ValueSheet("Measurements")
        beside = QHBoxLayout()
        beside.setSpacing(SPACE["lg"])
        beside.addWidget(self.chart, 1)
        beside.addWidget(self.sheet)
        column.addLayout(beside, 3)
        self.notes = NoteList("note")
        column.addWidget(self.notes)
        self.table = DataTable()
        self.table.set_fit_width()
        self.table.setMinimumHeight(180)  # [px] its header and four rows
        self.table.setAccessibleName("How well the position is known, by part of the run")
        column.addWidget(self.table, 2)
        return found

    # -- the run ------------------------------------------------------------------

    def set_run(self, scenario, result, label: str = "") -> None:
        """The run shown (None, None: none)."""
        self._run = (scenario, result, label) if result is not None and scenario is not None else None
        names = [sc.name for sc in scenario.spacecraft if f"{sc.name}.position_N" in result.series] if self._run else []
        stations = [station.name for station in scenario.ground_stations] if self._run else []
        self._filling = True
        spacecraft, station = self.spacecraft_combo.currentText(), self.station_combo.currentText()
        self.spacecraft_combo.clear()
        self.spacecraft_combo.addItems(names)
        self.spacecraft_combo.setCurrentIndex(max(self.spacecraft_combo.findText(spacecraft), 0))
        self.station_combo.clear()
        if len(stations) != 1:
            self.station_combo.addItem(_ALL if stations else _NONE, tuple(stations))
        for name in stations:
            self.station_combo.addItem(name, (name,))
        self.station_combo.setCurrentIndex(max(self.station_combo.findText(station), 0))
        self._filling = False
        self._on_boxes()

    def _on_boxes(self, _value=None) -> None:
        """Only the fields that count can be changed."""
        some = bool(self.station_combo.currentData())
        for box, field in ((self.range_box, self.range_field), (self.rate_box, self.rate_field),
                           (self.angle_box, self.angle_field)):
            box.setEnabled(some)
            field.setEnabled(some and box.isChecked())
        self.bias_field.setEnabled(some and self.range_box.isChecked())
        self.gnss_field.setEnabled(self.gnss_box.isChecked())
        self.until_field.setEnabled(self.until_box.isChecked())
        self._ask()

    # -- the work ---------------------------------------------------------------------

    def tracking(self) -> ok.Tracking:
        """What the fields say measures the orbit."""
        def noise(box: QCheckBox, field: NumberField, unit: float = 1.0) -> float | None:
            return field.value() * unit if box.isChecked() else None

        return ok.Tracking(self.station_combo.currentData() or (), noise(self.range_box, self.range_field),
                           self.bias_field.value(), noise(self.rate_box, self.rate_field, _MM),
                           noise(self.angle_box, self.angle_field), noise(self.gnss_box, self.gnss_field),
                           self.interval_field.value(), noise(self.until_box, self.until_field, _DAY_S))

    def model(self) -> ok.Model:
        return ok.Model(self.position_field.value(), self.velocity_field.value(), self.drag_field.value(),
                        self.acceleration_field.value() * _NM)

    def _ask(self, *_args) -> None:
        """Work it out a moment after the last change, or when the page is next shown."""
        if self._filling:
            return
        self._stop.set()
        self.worker.cancel()
        self._dirty = True
        if self.isVisible():
            self._timer.start()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().showEvent(event)
        if self._dirty:
            self.work_now()

    def work_now(self) -> None:
        """Work it out with the fields as they are."""
        self._timer.stop()
        self._stop.set()
        self._dirty = False
        self.found = None
        if self._run is None or self.spacecraft_combo.count() == 0:
            self._show_empty("No run yet", "Run a scenario around the Earth: how well its orbit can be known is shown "
                             "here.", "Run")
            return
        scenario, result, _label = self._run
        name, tracking, model = self.spacecraft_combo.currentText(), self.tracking(), self.model()
        stop = self._stop = threading.Event()
        self.worker.request(lambda: ok.knowledge(result, scenario, name, tracking, model, stop.is_set))
        self._show_empty("Working it out...", "", None)

    def wait(self) -> None:
        """Until the work asked for is done (tests); the result still arrives through the event loop."""
        self.worker.wait()

    def _show_empty(self, title: str, text: str, action: str | None) -> None:
        self.empty.set_text(title, text, action)
        self.stack.setCurrentIndex(0)

    def _on_worked(self, found, error: str) -> None:
        if found is None:
            reason = error.partition(": ")[2] or error
            self._show_empty("Nothing to show for these choices", f"{reason[:1].upper()}{reason[1:]}.", None)
            return
        self.found = found
        self.summary.setText(ok.summary(found))
        self.sheet.set_rows([(source.name, ok.count_text(source), "") for source in found.sources])
        lines = [(name, ok.SIGMAS * found.position_m[:, k]) for k, name in enumerate(ok.AXES)]
        self.chart.set_lines(found.time_s, lines, _range(np.array([values for _name, values in lines])),
                             f"Position, {ok.SIGMAS:g} sigma [m]")
        self.chart.set_cursor(found.until_s if found.until_s < found.time_s[-1] else None)
        self.notes.set_notes([*found.notes, ok.LIMITS])
        self.table.set_table(ok.HEADERS, [Row(row) for row in ok.rows(found)], numeric=ok.NUMERIC, stretch=2)
        self.stack.setCurrentIndex(1)

    def _on_save(self) -> None:
        if self.found is None:
            return
        name = f"{self.found.spacecraft}_orbit_knowledge.csv".replace(" ", "_")
        path, _filter = QFileDialog.getSaveFileName(self, "Save the orbit knowledge", name, "CSV (*.csv)")
        if not path:
            return
        try:
            Path(path).write_text(ok.csv_text(self.found), encoding="utf-8")
        except OSError as exc:
            report(self, f"Could not write {path}: {exc}")
            return
        report(self, f"Saved the orbit knowledge to {path}", kind="success")


def _metres(power: int) -> str:
    """10^``power`` metres as the axis writes it."""
    return f"{10.0 ** power:g}" if -4 < power < 5 else f"1e{power}"


def _range(values: np.ndarray) -> tuple[int, int]:
    """``(low, high)`` powers of ten around ``values``, at most :data:`MAX_DECADES` apart."""
    seen = values[values > 0.0]
    if not len(seen):
        return 0, 0
    high = math.ceil(math.log10(seen.max()))
    low = max(min(math.floor(math.log10(seen.min())), high - 1), high - MAX_DECADES)
    return (low, high) if (low, high) != (0, 0) else (0, 1)
