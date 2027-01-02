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
"""Orbit › Coverage (GMAT review GM-02, decisions CV-1 to CV-12): how often
the spacecraft of the run shown see each place on the Earth, and how long
the place waits in between (``analyses.coverage``). A map, a table by
latitude and the numbers of the whole region.

The fields say what sees a place and where to look. A change looks again,
in a worker (:class:`model_worker.SerialWorker`), a quarter of a second
after the last key and only while the page shows. A look that is not
wanted any more stops.
"""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..analyses import coverage
from .coverage_map import CoverageMap
from .data_table import DataTable, Row
from .feedback import report
from .field_rows import labelled, together
from .model_worker import SerialWorker
from .theme import SPACE, set_role
from .value_sheet import NoteList, ValueSheet
from .widgets import ComboBox, EmptyState, NumberField, SpinBox, flow_row, set_off_reason

LOOK_DELAY_MS = 250  # [ms] after the last change of a field
ALL_SPACECRAFT = "All spacecraft"
ELEVATION, CONE = "elevation", "cone"  # what sees a place, beside the names of the spacecraft's items
CELL_SIZES_DEG = (0.1, 0.2, 0.5, 1.0, 2.0, 5.0)
DEFAULT_CONE_DEG = 30.0  # [deg]
_INTRO = ("How often the spacecraft of the run see each place on the Earth, and how long the place waits in between. "
          "Pause over the map to read one place.")


class CoveragePage(QWidget):
    """The page. :meth:`set_run` gives it the run shown."""

    run_requested = Signal()  # the empty state's Run

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._run: tuple | None = None  # (scenario, result, label)
        self._dirty = True
        self._filling = False
        self._stop = threading.Event()  # of the look that runs
        self.found: coverage.Coverage | None = None
        self.worker = SerialWorker(self)
        self.worker.finished.connect(self._on_looked)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(LOOK_DELAY_MS)
        self._timer.timeout.connect(self.look_now)
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        intro = set_role(QLabel(_INTRO), tone="secondary")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self._build_look(layout)
        self._build_region(layout)
        self.stack = QStackedWidget()
        self.empty = EmptyState("No run yet", "", "Run")
        self.empty.button.clicked.connect(self.run_requested)
        self.stack.addWidget(self.empty)
        scroll = QScrollArea()  # a short window scrolls the page rather than squeeze its map and its table
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self._build_found())
        self.stack.addWidget(scroll)
        layout.addWidget(self.stack, 1)
        self.set_run(None, None)

    def _build_look(self, layout: QVBoxLayout) -> None:
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setToolTip("The spacecraft that look at the ground")
        self.by_combo = ComboBox()
        self.by_combo.setToolTip("What a spacecraft sees: every place above the elevation, those in a cone straight down, "
                                 "those in reach of a payload from Scenario › Payloads, or those that a camera or "
                                 "an antenna of the 3D model sees. A payload, a camera and an antenna look where the "
                                 "run points them")
        self.elevation_field = NumberField("deg", 0.0, 89.0, 1, 1.0, coverage.DEFAULT_ELEVATION_DEG)
        self.elevation_field.setToolTip("The spacecraft is at least this high above the horizon of the place")
        self.cone_field = NumberField("deg", 0.1, 180.0, 1, 1.0, DEFAULT_CONE_DEG)
        self.cone_field.setToolTip("The full angle of the cone")
        self.least_spin = SpinBox()
        self.least_spin.setRange(1, 1)
        self.least_spin.setToolTip("How many spacecraft must see a place at the same time. Navigation needs four")
        self.daylight_box = QCheckBox("Sun at least")
        self.daylight_box.setToolTip("Count a place only while the Sun is this high above its horizon, for a camera "
                                     "that needs daylight")
        self.sun_field = NumberField("deg", -90.0, 89.0, 1, 1.0, coverage.DEFAULT_SUN_ELEVATION_DEG)
        self.sun_field.setToolTip("The elevation of the Sun at the place")
        layout.addWidget(flow_row(
            labelled("Spacecraft", self.spacecraft_combo),
            together(labelled("Field of view", self.by_combo), self.cone_field),
            labelled("Elevation at least", self.elevation_field), labelled("Spacecraft at once", self.least_spin),
            together(self.daylight_box, self.sun_field), spacing=SPACE["md"]))
        self.by_combo.currentIndexChanged.connect(self._on_by)
        self.daylight_box.toggled.connect(self._on_by)
        self.spacecraft_combo.currentIndexChanged.connect(self._on_spacecraft)
        for field in (self.elevation_field, self.cone_field, self.least_spin, self.sun_field):
            field.valueChanged.connect(self._ask)

    def _build_region(self, layout: QVBoxLayout) -> None:
        whole = coverage.Region()
        self.south_field = NumberField("deg", -90.0, 90.0, 1, 5.0, whole.south_deg)
        self.north_field = NumberField("deg", -90.0, 90.0, 1, 5.0, whole.north_deg)
        self.west_field = NumberField("deg", -180.0, 180.0, 1, 5.0, whole.west_deg)
        self.east_field = NumberField("deg", -180.0, 360.0, 1, 5.0, whole.east_deg)
        for field, what in ((self.south_field, "The south edge of the region"),
                            (self.north_field, "The north edge of the region"),
                            (self.west_field, "The west edge of the region, east longitude"),
                            (self.east_field, "The east edge of the region, east longitude. Across the date line, go "
                                              "on above 180")):
            field.setToolTip(what)
            field.valueChanged.connect(self._ask)
        self.cell_combo = ComboBox()
        for size in CELL_SIZES_DEG:
            self.cell_combo.addItem(f"{size:g}°", size)
        self.cell_combo.setCurrentIndex(CELL_SIZES_DEG.index(coverage.DEFAULT_CELL_DEG))
        self.cell_combo.setToolTip("The distance between two places. One degree is 111 km. Small cells take longer: "
                                   "choose a smaller region for them")
        self.cell_combo.currentIndexChanged.connect(self._ask)
        self.save_button = QPushButton("Save CSV...")
        self.save_button.setToolTip("Write the numbers of each place to a CSV file")
        self.save_button.clicked.connect(self._on_save)
        layout.addWidget(flow_row(
            together(labelled("Latitude", self.south_field), labelled("to", self.north_field)),
            together(labelled("Longitude", self.west_field), labelled("to", self.east_field)),
            labelled("Cells", self.cell_combo), self.save_button, spacing=SPACE["md"]))

    def _build_found(self) -> QWidget:
        found = QWidget()
        column = QVBoxLayout(found)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        self.show_combo = ComboBox()
        for key, name, unit in coverage.QUANTITIES:
            self.show_combo.addItem(f"{name} [{unit}]", key)
        self.show_combo.setToolTip("What the colours of the map show")
        self.show_combo.currentIndexChanged.connect(self._show_map)
        self.caption = set_role(QLabel(""), tone="secondary")
        self.caption.setWordWrap(True)
        picks = QHBoxLayout()
        picks.addWidget(labelled("Show", self.show_combo))
        picks.addWidget(self.caption, 1)
        column.addLayout(picks)
        self.map = CoverageMap()
        beside = QHBoxLayout()
        beside.setSpacing(SPACE["lg"])
        beside.addWidget(self.map, 1)
        self.sheet = ValueSheet("The whole region")
        beside.addWidget(self.sheet)
        column.addLayout(beside, 3)
        self.notes = NoteList("note")
        column.addWidget(self.notes)
        self.table = DataTable()
        self.table.set_fit_width()
        self.table.setMinimumHeight(180)  # [px] its header and four rows
        self.table.setAccessibleName("Coverage by latitude")
        column.addWidget(self.table, 2)
        return found

    # -- the run ------------------------------------------------------------------

    def set_run(self, scenario, result, label: str = "") -> None:
        """The run shown (None, None: none)."""
        self._run = (scenario, result, label) if result is not None and scenario is not None else None
        names = [sc.name for sc in scenario.spacecraft if f"{sc.name}.position_N" in result.series] if self._run else []
        items = coverage.item_names(scenario) if self._run else []
        payloads = coverage.payload_names(scenario) if self._run else []
        self._filling = True
        spacecraft, by = self.spacecraft_combo.currentText(), self.by_combo.currentData()
        self.spacecraft_combo.clear()
        self.spacecraft_combo.addItems(([ALL_SPACECRAFT] if len(names) > 1 else []) + names)
        self.spacecraft_combo.setCurrentIndex(max(self.spacecraft_combo.findText(spacecraft), 0))
        self.by_combo.clear()
        self.by_combo.addItem("Everything above the elevation", ELEVATION)
        self.by_combo.addItem("A cone straight down", CONE)
        for payload in payloads:
            self.by_combo.addItem(f"{payload} (payload)", f"payload {payload}")
        for item in items:
            self.by_combo.addItem(item, f"item {item}")
        self.by_combo.setCurrentIndex(max(self.by_combo.findData(by), 0))
        self._filling = False
        self._on_spacecraft()
        self._on_by()

    def _on_spacecraft(self, _index: int = 0) -> None:
        many = self.spacecraft_combo.count() - 1 if self.spacecraft_combo.currentText() == ALL_SPACECRAFT else 1
        self.least_spin.setMaximum(max(many, 1))
        set_off_reason(self.least_spin, many > 1, "Only one spacecraft looks.")
        self._ask()

    def _on_by(self, _value=None) -> None:
        cone = self.by_combo.currentData() == CONE
        self.cone_field.setVisible(cone)
        self.sun_field.setEnabled(self.daylight_box.isChecked())
        self._ask()

    # -- the look ---------------------------------------------------------------------

    def look(self) -> coverage.Look:
        """What the fields ask for."""
        by, name = self.by_combo.currentData() or ELEVATION, self.spacecraft_combo.currentText()
        return coverage.Look(
            self.elevation_field.value(), self.cone_field.value() if by == CONE else None,
            by.removeprefix("item ") if by.startswith("item ") else "", self.least_spin.value(),
            self.sun_field.value() if self.daylight_box.isChecked() else None,
            () if name in ("", ALL_SPACECRAFT) else (name,),
            by.removeprefix("payload ") if by.startswith("payload ") else "")

    def region(self) -> coverage.Region:
        return coverage.Region(self.south_field.value(), self.north_field.value(), self.west_field.value(),
                               self.east_field.value(), self.cell_combo.currentData())

    def _ask(self, *_args) -> None:
        """Look a moment after the last change, or when the page is next shown."""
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
            self.look_now()

    def look_now(self) -> None:
        """Look with the fields as they are."""
        self._timer.stop()
        self._stop.set()
        self._dirty = False
        self.found = None
        self.save_button.setEnabled(False)
        if self._run is None or self.spacecraft_combo.count() == 0:
            self._show_empty("No run yet", "Run a scenario around the Earth: the places that its spacecraft see are "
                             "shown here.", "Run")
            return
        scenario, result, _label = self._run
        look, region = self.look(), self.region()
        stop = self._stop = threading.Event()
        self.worker.request(lambda: coverage.of_run(result, scenario, look, region, stop.is_set))
        self._show_empty("Looking at the Earth...", "Many spacecraft, long runs and small cells take longer.", None)

    def wait(self) -> None:
        """Until the look asked for is done (tests); the result still arrives through the event loop."""
        self.worker.wait()

    def _show_empty(self, title: str, text: str, action: str | None) -> None:
        self.empty.set_text(title, text, action)
        self.stack.setCurrentIndex(0)

    def _on_looked(self, found, error: str) -> None:
        if found is None:
            reason = error.partition(": ")[2] or error
            self._show_empty("No coverage for these choices", f"{reason[:1].upper()}{reason[1:]}.", None)
            return
        self.found = found
        self.sheet.set_rows(coverage.summary(found))
        self.notes.set_notes([*found.notes, coverage.LIMITS])
        self.table.set_table(coverage.HEADERS, [Row(row) for row in coverage.rows(found)], numeric=coverage.NUMERIC)
        label = self._run[2] if self._run else ""
        many = len(found.spacecraft)
        self.caption.setText(f"{label + ', ' if label else ''}{found.length_s / 86400.0:.2f} days, "
                             f"{many} spacecraft, {len(found.accesses):,} places. A clear place is not seen, or has no "
                             "such number.")
        self._show_map()
        self.save_button.setEnabled(True)
        self.stack.setCurrentIndex(1)

    def _show_map(self, _index: int = 0) -> None:
        self.map.set_data(self.found, self.show_combo.currentData())
        self.map.setAccessibleName(f"World map: {self.show_combo.currentText()}")

    def _on_save(self) -> None:
        if self.found is None:
            return
        path, _filter = QFileDialog.getSaveFileName(self, "Save the coverage", "coverage.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            Path(path).write_text(coverage.csv_text(self.found), encoding="utf-8")
        except OSError as exc:
            report(self, f"Could not write {path}: {exc}")
            return
        report(self, f"Saved the coverage to {path}", kind="success")
