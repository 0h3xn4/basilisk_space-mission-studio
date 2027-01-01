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
"""Attitude › Controller test: a spacecraft turns by an angle and settles
with its own controller and with others of the list, on the full simulation
(``analyses.controller_test``, decision CTL-3).

**Run the test** flies each controller in a worker, with progress and
Cancel. The chart shows the attitude error over time, the table what was
measured. **Use this controller** puts the controller of the row picked into
the spacecraft (one Undo step). **Your programs** are the firmware projects
that fly this spacecraft's attitude; **Control law in C...** makes one
(decision CTL-10): the test builds each and flies it. A test made for another version of the
scenario reads "not current" until it is run again (HF-02)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QCheckBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..analyses import controller_test as ct
from ..schema import attitude_controllers as controllers
from . import copy_as_script, units
from .analysis_staleness import scenario_key
from .background_threads import start_detached
from .build_commands_dialog import may_build
from .data_table import DataTable, Row
from .field_rows import labelled
from .log_time_chart import LogTimeChart
from .theme import SPACE, set_role
from .theme.radiation_belts_style import controller_test_style
from .value_sheet import NoteList
from .widgets import ComboBox, EmptyState, NumberField, connect_while_alive, flow_row, set_off_reason

_NUMERIC = tuple(range(2, len(ct.HEADERS)))
_TIPS = {2: "The last time the error was above the band", 3: "How far the error passes through zero, as a part of the "
         "first error", 4: "The largest error in the last tenth of the run", 7: "The largest of a reaction wheel, either "
         "way round", 8: "The delay that would make the loop unstable, from its gains alone (no run). Control margins "
         "finds it from runs."}
_AT_FIRST = (controllers.STANDARD, "mrpSteering")  # ticked: the two that differ most
_AXES = (("all", "All three axes"), ("x", "Body x"), ("y", "Body y"), ("z", "Body z"))
MAX_DECADES = 4  # [-] the chart shows, down from the highest
_INTRO = ("Turns the spacecraft away from its target by an angle and shows how each controller brings it back, with the "
          "actuators, the sensors and the disturbances of the scenario. Each controller flies a run of its own; the "
          "scenario does not change.")
_NOT_PICKED = "Off: pick another controller than the spacecraft's own in the table."
_A_PROGRAM = "Off: a program flies the mission in a SIL run. Go to Software › Firmware, then click Fly in SIL Mode..."


def _degrees(power: int) -> str:
    """A power of ten of the chart's axis, as an angle."""
    return f"{10.0 ** power:g}°"


class _TestWorker(QThread):
    finished_ok = Signal(object)  # analyses.controller_test.ControllerTest
    failed = Signal(str)
    progressed = Signal(str, int, int)  # what flies now, runs done, runs

    def __init__(self, scenario, name: str, options: dict, parent=None):
        super().__init__(parent)
        self._args = (scenario, name, options)
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        scenario, name, options = self._args
        try:
            self.finished_ok.emit(ct.controller_test(scenario, name, progress=self.progressed.emit,
                                                     cancelled=lambda: self._cancelled, **options))
        except ImportError as exc:
            self.failed.emit(f"Basilisk is not installed/built ({exc}): the test runs the simulation.")
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- shown on the page, never a crashed thread
            self.failed.emit("cancelled" if self._cancelled else str(exc))


class ControllerTestPage(QWidget):
    """The Controller test page of the Attitude area."""

    section_changed = Signal(str, object)  # (spacecraft, its new flight_software): Use this controller
    law_requested = Signal(str)  # (spacecraft): Control law in C...

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._worker: _TestWorker | None = None
        self._computed_key = None
        self._tested: tuple | None = None  # (scenario, spacecraft, options) of the last test
        self._message = ""  # why the last test gave nothing
        self._path_provider = None  # gives the scenario's file, from which the programs' folders count
        self.result: ct.ControllerTest | None = None
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        self.empty_state = EmptyState(
            "No controller to test", "Give a spacecraft a pointing mode (Attitude › Attitude) in a full-attitude "
            "scenario to test its controller. The modes Spin-stabilised and Momentum bias have a law of their own.",
            compact=True)
        layout.addWidget(self.empty_state)
        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        intro = set_role(QLabel(_INTRO), tone="secondary")
        intro.setWordWrap(True)
        body.addWidget(intro)
        self._build_choices(body)
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        body.addWidget(self.status_label)
        self.chart = LogTimeChart(controller_test_style, _degrees, widest="0.0001°")
        self.chart.setMinimumHeight(220)  # [px]
        self.chart.setAccessibleName("The attitude error of each controller over time")
        body.addWidget(self.chart)
        self.table = DataTable("Run the test to compare the controllers.")
        self.table.set_single_pick()
        self.table.row_chosen.connect(lambda _row: self._update_enabled())
        body.addWidget(self.table)
        self.use_button = QPushButton("Use this controller")
        self.use_button.setToolTip("Put the controller of the row picked into the spacecraft, with its default values "
                                   "(Undo takes it back). Its values are then under Attitude › Attitude.")
        self.use_button.clicked.connect(self.use_picked)
        buttons = QHBoxLayout()
        buttons.addWidget(self.use_button)
        buttons.addStretch(1)
        body.addLayout(buttons)
        self.notes = NoteList("note")
        body.addWidget(self.notes)
        body.addStretch(1)
        layout.addWidget(self.body)
        layout.addStretch(1)
        self._show_spacecraft()

    def _build_choices(self, body: QVBoxLayout) -> None:
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.currentTextChanged.connect(lambda _name: self._show_spacecraft())
        self.turn_spin = NumberField("deg", ct.MIN_TURN_DEG, ct.MAX_TURN_DEG, 1, 5.0, ct.DEFAULT_TURN_DEG)
        self.turn_spin.setToolTip("How far from its target attitude the spacecraft starts")
        self.axis_combo = ComboBox()
        for code, label in _AXES:
            self.axis_combo.addItem(label, userData=code)
        self.axis_combo.setToolTip("The body axis of the turn. A mode that points one axis, such as Sun pointing, does "
                                   "not see a turn about that axis.")
        self.band_spin = NumberField("deg", 0.001, 90.0, 3, 0.1, ct.DEFAULT_BAND_DEG)
        self.band_spin.setToolTip("The spacecraft has settled when its error stays below this")
        self.length_spin = NumberField("s", 0.0, 1.0e7, 0, 60.0, 0.0)
        self.length_spin.setSpecialValueText("Automatic")
        self.length_spin.setToolTip("How long each run lasts. Automatic: long enough for the slowest controller to "
                                    "settle, from its gains and its largest rate.")
        body.addWidget(flow_row(labelled("Spacecraft", self.spacecraft_combo), labelled("Turn", self.turn_spin),
                                labelled("About", self.axis_combo), labelled("Settled within", self.band_spin),
                                labelled("Length of a run", self.length_spin), spacing=SPACE["lg"]))
        self.compare_checks: dict[str, QCheckBox] = {}
        for controller in controllers.COMPARED:
            check = QCheckBox(controller.short)
            check.setChecked(controller.code in _AT_FIRST)
            check.setToolTip(f"{controller.title}. {controller.summary}")
            check.toggled.connect(lambda _on: self._show_result())
            self.compare_checks[controller.code] = check
        body.addWidget(flow_row(QLabel("Compare with"), *self.compare_checks.values(), spacing=SPACE["md"]))
        self.program_checks: dict[str, QCheckBox] = {}  # by the firmware project's id
        self._programs_ticked: set[str] = set()
        self.programs_row = flow_row(QLabel("Your programs"), spacing=SPACE["md"])
        self.law_button = QPushButton("Control law in C...")
        self.law_button.setToolTip("Write the law yourself: the app gives you a C file with a law that works, and you "
                                   "change it. The app keeps the pointing and the commands to the actuators.")
        self.law_button.clicked.connect(lambda: self.law_requested.emit(self._name()))
        self.programs_row.layout().addWidget(self.law_button)
        body.addWidget(self.programs_row)
        self.run_button = set_role(QPushButton("Run the test"), variant="primary")
        self.run_button.setToolTip("Fly the turn with each controller (some seconds for each)")
        self.run_button.clicked.connect(self._run_clicked)
        self.save_button = QPushButton("Save...")
        self.save_button.setToolTip("Write the record (controller_test.json): the measured values, the error over time "
                                    "and the provenance")
        self.save_button.clicked.connect(self._save_clicked)
        row = QHBoxLayout()
        row.addWidget(self.run_button)
        row.addWidget(self.save_button)
        row.addStretch(1)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        body.addLayout(copy_as_script.row(row, self.copy_script_button))

    # -- the scenario ------------------------------------------------------------------------------------------

    def set_scenario(self, scenario) -> None:
        """The scenario now open (None: none)."""
        self._scenario = scenario
        names = ct.testable_spacecraft(scenario) if scenario is not None else []
        current = self.spacecraft_combo.currentText()
        self.spacecraft_combo.blockSignals(True)
        self.spacecraft_combo.clear()
        self.spacecraft_combo.addItems(names)
        if current in names:
            self.spacecraft_combo.setCurrentText(current)
        self.spacecraft_combo.blockSignals(False)
        self._show_spacecraft()

    def _name(self) -> str:
        return self.spacecraft_combo.currentText()

    def _show_spacecraft(self) -> None:
        name = self._name()
        self.empty_state.setVisible(not name)
        self.body.setVisible(bool(name))
        if name:
            found = {c.code: c for c in ct.candidates(self._scenario, name)}
            for code, check in self.compare_checks.items():  # its own flies in any case
                check.setVisible(code in found and not found[code].current)
        self._show_programs(ct.programs_of(self._scenario, name) if name else [])
        self._show_result()

    def set_path_provider(self, provider) -> None:
        """``provider()`` gives the scenario's file, or None before it is saved."""
        self._path_provider = provider

    def _path(self) -> Path | None:
        found = self._path_provider() if self._path_provider is not None else None
        return Path(found) if found else None

    def _show_programs(self, projects: list) -> None:
        """A tick box for each of ``projects``, before the button."""
        row = self.programs_row.layout()
        for check in self.program_checks.values():
            row.removeWidget(check)
            check.hide()
            check.deleteLater()
        self.program_checks = {}
        row.removeWidget(self.law_button)
        for project in projects:
            check = QCheckBox(project.name)
            check.setChecked(project.id in self._programs_ticked)
            check.setToolTip(f"The firmware project {project.id}: the test builds it and flies it in its own process")
            check.toggled.connect(lambda on, code=project.id: self.tick_program(code, on))
            self.program_checks[project.id] = check
            row.addWidget(check)
        row.addWidget(self.law_button)

    def tick_program(self, project_id: str, on: bool = True) -> None:
        """Fly the firmware project ``project_id`` in the next test, or not."""
        (self._programs_ticked.add if on else self._programs_ticked.discard)(project_id)
        check = self.program_checks.get(project_id)
        if check is not None and check.isChecked() != on:
            check.setChecked(on)

    def options(self) -> dict:
        """The choices of the page, as ``controller_test`` takes them."""
        return {"turn_deg": self.turn_spin.value(), "axis": self.axis_combo.currentData(),
                "band_deg": self.band_spin.value(), "duration_s": self.length_spin.value() or None,
                "codes": [code for code, check in self.compare_checks.items() if check.isChecked()]} | self._programs()

    def _programs(self) -> dict:
        ticked = [code for code, check in self.program_checks.items() if check.isChecked()]
        path = self._path()
        return {"programs": ticked, "scenario_path": str(path) if path else None,
                "run_build_commands": True} if ticked else {}

    # -- the result --------------------------------------------------------------------------------------------

    def _stale(self) -> bool:
        return self.result is not None and (self.result.spacecraft != self._name()
                                            or self._computed_key != scenario_key(self._scenario))

    def _show_result(self) -> None:
        result = self.result
        shown = result is not None and result.spacecraft == self._name()
        for widget in (self.chart, self.table, self.use_button, self.notes):
            widget.setVisible(shown)
        if shown:
            stale = self._stale()
            rows = [run.row() for run in result.runs]
            if stale:  # a test of another version of the scenario says nothing of this one (HF-02)
                rows = [[row[0], "not current", *[""] * (len(row) - 2)] for row in rows]
            self.table.set_table([units.label(text) for text in ct.HEADERS], [Row(tuple(row)) for row in rows],
                                 numeric=_NUMERIC, stretch=0)
            self.table.set_header_marks((), _TIPS)
            self.table.fit_rows()
            self.table.setFixedHeight(self.table.view.height())  # not its empty text's
            self._show_chart([] if stale else result.runs)
            self.chart.setVisible(not stale)
            self.notes.set_notes([] if stale else list(result.notes))
        if self._worker is None:
            self.status_label.setText(self._status(shown))
        self._update_enabled()

    def _status(self, shown: bool) -> str:
        if self._message:
            return self._message
        if not shown:
            return "Press Run the test to fly the turn with each controller."
        if self._stale():
            return "The scenario changed since the test: its values are not current. Run the test again."
        return (f"A turn of {self.result.turn_deg:g}° for {self.result.spacecraft}, {len(self.result.runs)} runs of "
                f"{self.result.duration_s:.4g} s.")

    def _show_chart(self, runs: list) -> None:
        """The error of each run that flew to its end, over the same time."""
        flown = [run for run in runs if not run.failure and len(run.time_s) >= 2]
        flown = [run for run in flown if len(run.time_s) == len(flown[0].time_s)]
        if not flown:
            self.chart.set_lines(np.zeros(0), [], (0, 0), "Attitude error [°]")
            return
        top = math.ceil(math.log10(max(float(run.error_deg.max()) for run in flown)))
        lowest = min(float(run.error_deg[run.error_deg > 0.0].min(initial=10.0 ** top)) for run in flown)
        bottom = max(top - MAX_DECADES, min(math.floor(math.log10(lowest)), top - 1))
        band = np.full(len(flown[0].time_s), self.result.band_deg)
        self.chart.set_lines(flown[0].time_s, [*((run.label, run.error_deg) for run in flown), (f"Settled below {self.result.band_deg:g}°", band)],
                             (bottom, top), "Attitude error [°]")

    def _picked(self):
        """The run of the row picked when it can be used, else None."""
        row = self.table.chosen_row()
        if self.result is None or row is None or self._stale() or self._worker is not None:
            return None
        return self.result.runs[row]

    def use_picked(self) -> None:
        """Hand on the controller of the row picked (``section_changed``)."""
        run = self._picked()
        if run is None or run.current or run.program:
            return
        name = self._name()
        section = next(c.section for c in ct.candidates(self._scenario, name) if c.code == run.code and not c.current)
        self.section_changed.emit(name, section)

    def _update_enabled(self) -> None:
        running = self._worker is not None
        self.run_button.setText("Cancel" if running else "Run the test")
        self.save_button.setEnabled(self.result is not None and not running and not self._stale())
        picked = self._picked()
        set_off_reason(self.use_button, picked is not None and not picked.current and not picked.program,
                       _A_PROGRAM if picked is not None and picked.program else _NOT_PICKED)
        for widget in (self.spacecraft_combo, self.turn_spin, self.axis_combo, self.band_spin, self.length_spin,
                       *self.compare_checks.values(), *self.program_checks.values(), self.law_button):
            widget.setEnabled(not running)

    # -- the test ----------------------------------------------------------------------------------------------

    def _run_clicked(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self.status_label.setText("Cancelling after the run under way...")
        else:
            self.run_test()

    def run_test(self) -> None:
        """Start the test of the spacecraft picked."""
        if self._worker is not None or not self._name():
            return
        options = self.options()
        self._message = self._refusal(options.get("programs", []))
        if self._message:
            self.status_label.setText(self._message)
            return
        self._computed_key = scenario_key(self._scenario)
        self._tested = (self._scenario, self._name(), options)
        copy_as_script.turn(self.copy_script_button, False)
        self._worker = _TestWorker(*self._tested)  # no parent (K-44)
        connect_while_alive(self._worker.finished_ok, self._done)
        connect_while_alive(self._worker.failed, self._failed)
        connect_while_alive(self._worker.progressed, self._progress)
        connect_while_alive(self._worker.finished, self._worker_done)
        self.status_label.setText("Starting...")
        self._update_enabled()
        start_detached(self._worker)

    def _refusal(self, programs: list) -> str:
        """Why the programs ticked cannot be built; "" when they can."""
        from ..schema.firmware import source_folder

        for project in ct.programs_of(self._scenario, self._name()):
            if project.id not in programs:
                continue
            if self._path() is None and not Path(project.source.folder).is_absolute():
                return f"Save the scenario first: the folder of {project.name} counts from its file."
            if not may_build(project, source_folder(project, self._path()), self):
                return f"Not tested: the build commands of {project.name} were not agreed to."
        return ""

    def script_text(self) -> str | None:
        """The test shown as a Python program (Copy as script)."""
        from ..engine.analysis_script import Figure, analysis_script, value

        if self.result is None or self._tested is None:
            return None
        scenario, name, options = self._tested
        figures = [figure for index, run in enumerate(self.result.runs) for figure in (
            Figure(f"{run.label}, settling time [s]", f"found.runs[{index}].settling_s"),
            Figure(f"{run.label}, final error [deg]", f"found.runs[{index}].final_deg"))]
        return analysis_script("the controller test", scenario, getattr(scenario, "_base_dir", None),
                               "controller_test.controller_test",
                               {"name": value(name)} | {key: value(item) for key, item in options.items()}, figures,
                               prelude=["from spacemissionstudio.analyses import controller_test"])

    def wait_for_worker(self, timeout_ms: int = 600000) -> None:
        """Blocks until a running test ends (tests, shutdown)."""
        if self._worker is not None:
            self._worker.wait(timeout_ms)

    def cancel(self) -> None:
        if self._worker is not None:
            self._worker.cancel()

    def _progress(self, text: str, done: int, runs: int) -> None:
        self.status_label.setText(f"Run {done + 1} of {runs}: {text}...")

    def _done(self, result) -> None:
        self.result = result

    def _failed(self, message: str) -> None:
        self.result = None
        self._message = "Test cancelled." if message == "cancelled" else f"Could not test: {message}"

    def _worker_done(self) -> None:
        self._worker = None
        self._show_result()
        copy_as_script.turn(self.copy_script_button, self.result is not None)

    def _save_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save the controller test", "controller_test.json",
                                              "JSON (*.json)")
        if path:
            self.save(Path(path))

    def save(self, path: Path) -> Path:
        """Write the record of the last test to ``path``."""
        from ..engine import analysis_records

        return analysis_records.write(path, ct.record(self.result, self._scenario))
