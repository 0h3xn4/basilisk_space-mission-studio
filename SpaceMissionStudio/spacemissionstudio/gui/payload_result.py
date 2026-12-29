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
"""What the payload selected on Scenario › Payloads gives
(``payloads.design`` and ``payloads.over_run``, decisions PAY-1 to PAY-6).

**In its design case** the numbers follow each edit. **Along the last run**
they are for the recorded orbit and attitude of the spacecraft picked, with
a drawing of one quantity over the time. A payload is no part of a run, so
an edited payload does not need a new one; an edit of anything else does,
and the section says so. Both are computed in a worker."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFileDialog, QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..output_provenance import scenario_sha256_except_payloads
from ..payloads import design, over_run
from . import copy_as_script, units
from .course_chart import CourseChart
from .data_table import DataTable, Row
from .beam_pattern import BeamPattern
from .feedback import report
from .model_worker import SerialWorker
from .payload_pass_on import offer
from .places_map import PlacesMap
from .theme import set_role
from .value_sheet import NoteList, ValueSheet
from .widgets import ComboBox

_NO_RUN = "Run the scenario to see the payload along its real orbit and pointing."
_OTHER_RUN = "The last run is of an earlier version of the scenario. Run it again to see the payload along it."


def _head(label: str, unit: str) -> str:
    return f"{label} [{units.shown(unit)}]" if unit else label


def _figures(figure, values: list) -> list:
    """One line of a script for each of ``values``."""
    return [figure(_head(item.label, item.unit), f"found.value({item.label!r})") for item in values]


class PayloadResultSection(QGroupBox):
    """The numbers of the payload shown (:meth:`show_payload`)."""

    shown = Signal(object, object)  # the scenario and the design case shown; None and None: no numbers

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("What it gives", parent)
        self._scenario = None
        self._name = ""
        self._run = (None, None, "")  # (the run's scenario, its result, its scenario's hash without the payloads)
        self.case = None  # design.DesignCase
        self.along = None  # over_run.OverRun
        self.worker = SerialWorker(self)
        self.worker.finished.connect(self._on_computed)
        layout = QVBoxLayout(self)
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        body.addLayout(copy_as_script.row(QHBoxLayout(), self.copy_script_button))
        self.sheet = ValueSheet("In its design case")
        body.addWidget(self.sheet)
        self.table = DataTable("No band.")
        body.addWidget(self.table)
        self.pattern = BeamPattern()
        body.addWidget(self.pattern)
        self.notes = NoteList("warning")
        body.addWidget(self.notes)
        self._build_run(body)
        layout.addWidget(self.body)
        self.body.hide()

    def _build_run(self, body: QVBoxLayout) -> None:
        body.addWidget(set_role(QLabel("Along the last run"), role="heading"))
        self.run_label = set_role(QLabel(_NO_RUN), tone="secondary")
        self.run_label.setWordWrap(True)
        body.addWidget(self.run_label)
        self.run_body = QWidget()
        column = QVBoxLayout(self.run_body)
        column.setContentsMargins(0, 0, 0, 0)
        picks = QHBoxLayout()
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setToolTip("The spacecraft that carries the payload.")
        self.spacecraft_combo.currentIndexChanged.connect(self._request)
        self.channel_combo = ComboBox()
        self.channel_combo.setToolTip("The quantity of the drawing.")
        self.channel_combo.setSizeAdjustPolicy(ComboBox.SizeAdjustPolicy.AdjustToContents)  # each kind has its own
        self.channel_combo.currentIndexChanged.connect(self._draw)
        self.csv_button = QPushButton("Save CSV...")
        self.csv_button.setToolTip("Write every quantity at every time of the run as CSV. For a kind that measures now and then, it is one row for each "
                                   "measurement.")
        self.csv_button.clicked.connect(self._save_clicked)
        for label, combo in (("Spacecraft", self.spacecraft_combo), ("Show", self.channel_combo)):
            picks.addWidget(QLabel(label))
            picks.addWidget(combo)
        picks.addWidget(self.csv_button)
        picks.addStretch(1)
        column.addLayout(picks)
        self.run_sheet = ValueSheet()
        column.addWidget(self.run_sheet)
        self.run_table = DataTable("No region.")
        column.addWidget(self.run_table)
        self.map = PlacesMap()
        column.addWidget(self.map)
        self.chart = CourseChart()
        column.addWidget(self.chart)
        self.run_notes = NoteList("warning")
        column.addWidget(self.run_notes)
        body.addWidget(self.run_body)
        self.run_body.hide()

    # -- what is shown -------------------------------------------------------------------------------------------
    def set_scenario(self, scenario) -> None:
        """The editor's scenario (None while it does not validate)."""
        self._scenario = scenario
        self._request()

    def set_run(self, scenario, result) -> None:
        """The last run (None: none)."""
        self._run = (scenario, result, scenario_sha256_except_payloads(scenario) if scenario is not None else "")
        self._request()

    def show_payload(self, name: str) -> None:
        """The payload selected in the list; empty: none, and the section is hidden."""
        if name != self._name:  # until the numbers of the other one are there
            self.shown.emit(None, None)
        self._name = name
        self.setVisible(bool(name))
        self._request()

    def _payload(self):
        section = self._scenario.payloads if self._scenario is not None else None
        return section.payload(self._name) if section is not None else None

    def _run_problem(self) -> str:
        """Why there is nothing to show along a run, or ""."""
        if self._run[1] is None:
            return _NO_RUN
        return "" if scenario_sha256_except_payloads(self._scenario) == self._run[2] else _OTHER_RUN

    def _request(self, *_args) -> None:
        """Compute the payload shown, for the scenario and the run as they are."""
        self.worker.cancel()
        payload = self._payload()
        if payload is None:
            if self._name:
                self._show_problem("The scenario has a problem. Fix it first.")
            return
        problem = self._run_problem()
        carriers = [sc.name for sc in payload.carriers(self._scenario)]
        offer(self.spacecraft_combo, carriers)
        scenario, name, result, carrier = self._scenario, self._name, self._run[1], self.spacecraft_combo.currentText()

        def compute():
            case = design.design_case(scenario, name)
            if problem or not carrier:
                return scenario, case, None, problem or "No spacecraft carries it."
            try:
                return scenario, case, over_run.payload_over_run(result, scenario, name, carrier), ""
            except design.PayloadError as exc:
                return scenario, case, None, f"Nothing along the run: {exc}"

        self.worker.request(compute)

    def _show_problem(self, text: str) -> None:
        self.case = self.along = None
        copy_as_script.turn(self.copy_script_button, False)
        self.status_label.setText(text)
        self.status_label.show()
        self.body.hide()
        self.shown.emit(None, None)

    def _on_computed(self, found, error: str) -> None:
        if error:
            self._show_problem(f"No numbers: {error}")
            return
        scenario, self.case, self.along, why = found
        self.status_label.hide()
        self.body.show()
        self._show_values(self.sheet, self.case.values)
        self.notes.set_notes(self.case.notes)
        table = self.case.table
        self._show_table(self.table, table)
        self.pattern.setVisible(self.case.pattern is not None)
        if self.case.pattern is not None:
            self.pattern.set_pattern(self.case.pattern)
        self.run_label.setText(why)
        self.run_label.setVisible(bool(why))
        self.run_body.setVisible(self.along is not None)
        copy_as_script.turn(self.copy_script_button, True)
        if self.along is not None:
            self._show_values(self.run_sheet, over_run.summary(self.along))
            self._show_table(self.run_table, self.along.table)
            self.map.setVisible(self.along.own.places is not None)
            if self.along.own.places is not None:
                self.map.set_places(self.along.own.places)
            self._offer_channels([_head(label, unit) for label, unit, _data in self.along.channels])
            self.run_notes.set_notes(self.along.notes)
            self._draw()
        self.shown.emit(scenario, self.case)

    def _offer_channels(self, labels: list) -> None:
        """The combo box with ``labels``; the chosen one stays when it is among them."""
        if labels == [self.channel_combo.itemText(index) for index in range(self.channel_combo.count())]:
            return
        chosen = self.channel_combo.currentText()
        self.channel_combo.blockSignals(True)
        self.channel_combo.clear()
        self.channel_combo.addItems(labels)
        self.channel_combo.setCurrentIndex(max(self.channel_combo.findText(chosen), 0))
        self.channel_combo.blockSignals(False)

    @staticmethod
    def _show_table(widget: DataTable, table) -> None:
        widget.setVisible(table is not None)
        if table is None:
            return
        widget.set_table([table.of, *(_head(label, unit) for label, unit, _help in table.heads)],
                         [Row((name, *(design.number_text(value) for value in row)))
                          for name, row in zip(table.names, table.rows)], numeric=range(1, len(table.heads) + 1), stretch=-1)
        widget.set_header_marks(tooltips={index: text for index, (_label, _unit, text) in enumerate(table.heads, start=1)})
        widget.fit_rows()
        view = widget.view  # with room for its scroll bar, where the columns are wider than the page
        view.setFixedHeight(view.height() + view.horizontalScrollBar().sizeHint().height())

    @staticmethod
    def _show_values(sheet: ValueSheet, values: list) -> None:
        sheet.set_rows(units.display_rows((value.label, design.number_text(value.value), value.unit) for value in values),
                       tips=[value.help for value in values])

    def _draw(self, *_args) -> None:
        chosen = self.channel_combo.currentIndex()
        if self.along is not None and chosen >= 0:
            self.chart.set_course(self.channel_combo.currentText(), self.along.time_s,
                                  np.asarray(self.along.channels[chosen][2]))

    def wait(self) -> None:
        """Until the numbers asked for are computed (tests); they still arrive through the event loop."""
        self.worker.wait()

    # -- files ---------------------------------------------------------------------------------------------------
    def _save_clicked(self) -> None:
        name = f"{self.along.payload}_{self.along.spacecraft}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Save the payload along the run", name, "CSV (*.csv)")
        if path:
            try:
                self.save(Path(path))
            except OSError as exc:
                report(self, f"Not saved: {exc}", kind="error")
            else:
                report(self, f"Saved {Path(path).name}", kind="success")

    def save(self, path: Path) -> Path:
        """Write the payload along the run to ``path``."""
        path.write_text(over_run.csv_text(self.along), encoding="utf-8", newline="")
        return path

    def script_text(self) -> str | None:
        """The numbers shown as a Python program (Copy as script): along the run where there is one."""
        from ..engine.analysis_script import Figure, analysis_script, value

        if self.case is None:
            return None
        base_dir = getattr(self._scenario, "_base_dir", None)
        imports = ["from spacemissionstudio.payloads import design, over_run"]
        if self.along is None:
            return analysis_script("the payload", self._scenario, base_dir, "design.design_case",
                                   {"name": value(self._name)}, _figures(Figure, self.case.values), prelude=imports)
        return analysis_script("the payload along the run", self._scenario, base_dir, "over_run.payload_over_run",
                               {"name": value(self._name), "spacecraft_name": value(self.along.spacecraft)},
                               _figures(Figure, over_run.summary(self.along)), run=self._run[0], prelude=imports,
                               subject="result, scenario")
