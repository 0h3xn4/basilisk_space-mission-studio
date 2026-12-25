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
"""Attitude › Control margins: what a spacecraft's attitude gains give and
the gain and delay margins of its loop (42 review I42-02 and I42-03,
``analyses.control_margins``).

The read-out (natural frequency, damping, settling time, the predicted
margins) comes at once, without a run. **Run the test** runs the scenario
again many times, shortened, with a gain and a delay in the loop, in a
worker with its progress and Cancel; the margins and every run are shown
when it ends. A test made for another version of the scenario reads "not
current" until it is run again (HF-02)."""

from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .analysis_staleness import scenario_key
from .background_threads import start_detached
from .data_table import DataTable, Row
from .theme import set_role
from . import copy_as_script, units
from .value_sheet import NoteList, ValueSheet, ValueTable
from .widgets import ComboBox, DoubleSpinBox, EmptyState, connect_while_alive

_RUN_HEADERS = ("Run", "Gain [dB]", "Delay [s]", "Result", "First window [deg]", "Last window [deg]", "Why")
_RUN_NUMERIC = (1, 2, 4, 5)
_KINDS = {"baseline": "Baseline", "gain": "Gain", "delay": "Delay"}


class _MarginsWorker(QThread):
    finished_ok = Signal(object)  # analyses.control_margins.ControlMargins
    failed = Signal(str)
    progressed = Signal(str, int)  # what it did, runs done

    def __init__(self, scenario, name: str, max_gain: float, min_gain: float, parent=None):
        super().__init__(parent)
        self._args = (scenario, name, max_gain, min_gain)
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        scenario, name, max_gain, min_gain = self._args
        try:
            from ..analyses import control_margins

            self.finished_ok.emit(control_margins.control_margins(
                scenario, name, max_gain=max_gain, min_gain=min_gain, progress=self.progressed.emit,
                cancelled=lambda: self._cancelled))
        except ImportError as exc:
            self.failed.emit(f"Basilisk is not installed/built ({exc}): the test runs the simulation.")
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- shown on the page, never a crashed thread
            self.failed.emit("cancelled" if self._cancelled else str(exc))


class ControlMarginsPage(QWidget):
    """The Control margins page of the Attitude area (decision AW-6)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._worker: _MarginsWorker | None = None
        self._computed_key = None
        self.result = None  # the last ControlMargins
        layout = QVBoxLayout(self)
        self.empty_state = EmptyState(
            "No attitude controller", "Give a spacecraft a pointing mode (Attitude control) in a full-attitude "
            "scenario to see what its gains give and to test its margins.", compact=True)
        layout.addWidget(self.empty_state)
        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        intro = set_role(QLabel(
            "What the attitude gains give, and how much more gain or delay the loop takes before it goes "
            "unstable. The test runs the scenario again, shortened, with a gain and then a delay between the "
            "controller and the actuators."), tone="secondary")
        intro.setWordWrap(True)
        body.addWidget(intro)
        top = QHBoxLayout()
        top.addWidget(QLabel("Spacecraft"))
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.currentTextChanged.connect(lambda _name: self._show_readout())
        top.addWidget(self.spacecraft_combo, 1)
        top.addWidget(QLabel("Gains from"))
        self.min_gain_spin = self._gain_spin(0.01, 0.99, 0.25, "The smallest loop gain the test tries")
        top.addWidget(self.min_gain_spin)
        top.addWidget(QLabel("to"))
        self.max_gain_spin = self._gain_spin(1.1, 1000.0, 10.0, "The largest loop gain the test tries")
        top.addWidget(self.max_gain_spin)
        self.run_button = set_role(QPushButton("Run the test"), variant="primary")
        self.run_button.setToolTip("Run the scenario again with a gain and a delay in the attitude loop, to find "
                                   "its margins (a few minutes for a long run)")
        self.run_button.clicked.connect(self._run_clicked)
        top.addWidget(self.run_button)
        self.save_button = QPushButton("Save...")
        self.save_button.setToolTip("Write the record (control_margins.json): the read-out, every run, the margins "
                                    "and the provenance")
        self.save_button.clicked.connect(self._save_clicked)
        top.addWidget(self.save_button)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        top.addWidget(self.copy_script_button)
        body.addLayout(top)
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        body.addWidget(self.status_label)
        # The bandwidth and damping the gains were worked out from, when the spacecraft has a design (GD-1).
        self.design_sheet = ValueSheet("Gains designed for")
        body.addWidget(self.design_sheet)
        self.response_table = ValueTable(
            "What the gains give (small-angle loop)",
            ["Axis", "Natural frequency [Hz]", "Damping ratio", "Settling time [s]", "Overshoot [%]"],
            numeric=(1, 2, 3, 4))
        body.addWidget(self.response_table)
        self.prediction_table = ValueTable(
            "Predicted margins (small-angle continuous loop)",
            ["Axis", "Crossover [rad/s]", "Phase margin [deg]", "Delay margin [s]"], numeric=(1, 2, 3))
        body.addWidget(self.prediction_table)
        self.readout_notes = NoteList("warning")
        body.addWidget(self.readout_notes)
        self.margins_sheet = ValueSheet("Measured margins")
        body.addWidget(self.margins_sheet)
        self.runs_table = DataTable()
        body.addWidget(self.runs_table)
        self.notes = NoteList("note")
        body.addWidget(self.notes)
        layout.addWidget(self.body)
        layout.addStretch(1)
        self._show_readout()

    @staticmethod
    def _gain_spin(low: float, high: float, value: float, tip: str) -> DoubleSpinBox:
        spin = DoubleSpinBox()
        spin.setRange(low, high)
        spin.setDecimals(2)
        spin.setValue(value)
        spin.setSuffix(" ×")
        spin.setToolTip(tip)
        return spin

    def set_scenario(self, scenario) -> None:
        """The scenario now open (None: none)."""
        from ..analyses import control_margins

        self._scenario = scenario
        names = control_margins.controlled_spacecraft(scenario) if scenario is not None else []
        current = self.spacecraft_combo.currentText()
        self.spacecraft_combo.blockSignals(True)
        self.spacecraft_combo.clear()
        self.spacecraft_combo.addItems(names)
        if current in names:
            self.spacecraft_combo.setCurrentText(current)
        self.spacecraft_combo.blockSignals(False)
        self._show_readout()

    def _name(self) -> str:
        return self.spacecraft_combo.currentText()

    def _show_readout(self) -> None:
        from ..analyses import control_margins
        from ..engine import control_gains

        name = self._name()
        self.empty_state.setVisible(not name)
        self.body.setVisible(bool(name))
        prepared = None
        if name:
            try:
                prepared = control_margins.prepare(self._scenario, name)
            except control_margins.ControlMarginsError as exc:
                self.status_label.setText(str(exc))
        self.response_table.set_rows(control_gains.response_rows(prepared.responses) if prepared else [])
        self.prediction_table.set_rows([[p.axis, f"{p.crossover_rad_s:.4g}", f"{p.phase_margin_deg:.3g}",
                                         f"{p.delay_margin_s:.4g}"] for p in prepared.predictions]
                                       if prepared else [])
        self.readout_notes.set_notes(prepared.notes if prepared else [])
        self.design_sheet.set_rows(units.display_rows(prepared.design_rows) if prepared else [])
        self.design_sheet.setVisible(bool(prepared and prepared.design_rows))
        self._update_enabled()
        self._show_result()

    def _stale(self) -> bool:
        return self.result is not None and (self.result.spacecraft != self._name()
                                            or self._computed_key != scenario_key(self._scenario))

    def _show_result(self) -> None:
        result = self.result
        shown = result is not None and result.spacecraft == self._name()
        self.margins_sheet.setVisible(shown)
        self.runs_table.setVisible(shown)
        self.notes.setVisible(shown)
        if not shown:
            if self._worker is None:
                self.status_label.setText("Press Run the test to find the margins.")
            return
        stale = self._stale()
        rows = result.summary_rows()
        if stale:  # a test of another version of the scenario says nothing of this one (HF-02)
            rows = [(label, "not current", "") for label, _value, _unit in rows]
        self.margins_sheet.set_rows(rows)
        self.runs_table.set_table(_RUN_HEADERS, [Row((
            _KINDS.get(t.kind, t.kind), f"{t.gain_db:.3g}", f"{t.delay_s:.4g}", "stable" if t.stable else "unstable",
            "" if not math.isfinite(t.first_window_rad) else f"{math.degrees(t.first_window_rad):.3g}",
            "" if not math.isfinite(t.last_window_rad) else f"{math.degrees(t.last_window_rad):.3g}", t.reason))
            for t in result.trials], numeric=_RUN_NUMERIC, stretch=6)
        self.runs_table.fit_rows()
        self.notes.set_notes(list(result.notes))
        if self._worker is None:
            self.status_label.setText(
                "The scenario changed since the test: its margins are not current. Run the test again." if stale
                else f"{len(result.trials)} runs for {result.spacecraft}.")

    def _update_enabled(self) -> None:
        running = self._worker is not None
        self.run_button.setText("Cancel" if running else "Run the test")
        self.run_button.setEnabled(bool(self._name()))
        self.save_button.setEnabled(self.result is not None and not running and not self._stale())
        for widget in (self.spacecraft_combo, self.min_gain_spin, self.max_gain_spin):
            widget.setEnabled(not running)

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
        self._computed_key = scenario_key(self._scenario)
        self._tested = (self._scenario, self._name(), self.max_gain_spin.value(), self.min_gain_spin.value())
        copy_as_script.turn(self.copy_script_button, False)
        self._worker = _MarginsWorker(self._scenario, self._name(), self.max_gain_spin.value(),
                                      self.min_gain_spin.value())  # no parent (K-44)
        connect_while_alive(self._worker.finished_ok, self._done)
        connect_while_alive(self._worker.failed, self._failed)
        connect_while_alive(self._worker.progressed, self._progress)
        connect_while_alive(self._worker.finished, self._worker_done)
        self.status_label.setText("Running the baseline...")
        self._update_enabled()
        start_detached(self._worker)

    def script_text(self) -> str | None:
        """The test shown as a Python program (Copy as script): the
        scenario's values tested and ``analyses.control_margins`` with the
        gains tried."""
        from ..engine.analysis_script import Figure, analysis_script, value

        tested = getattr(self, "_tested", None)
        if self.result is None or tested is None:
            return None
        scenario, name, max_gain, min_gain = tested
        figures = [Figure("Gain margin [-]", "found.gain_margin"),
                   Figure("Low gain margin [-]", "found.low_gain_margin"),
                   Figure("Delay margin [steps]", "found.delay_margin_steps")]
        return analysis_script("the control margins test", scenario, getattr(scenario, "_base_dir", None),
                               "control_margins.control_margins", {"name": value(name), "max_gain": value(max_gain),
                                                                    "min_gain": value(min_gain)}, figures,
                               prelude=["from spacemissionstudio.analyses import control_margins"])

    def wait_for_worker(self, timeout_ms: int = 600000) -> None:
        """Blocks until a running test ends (tests, shutdown)."""
        if self._worker is not None:
            self._worker.wait(timeout_ms)

    def cancel(self) -> None:
        if self._worker is not None:
            self._worker.cancel()

    def _progress(self, text: str, done: int) -> None:
        self.status_label.setText(f"Run {done} done ({text})...")

    def _done(self, result) -> None:
        self.result = result

    def _failed(self, message: str) -> None:
        self.result = None
        self.status_label.setText("Test cancelled." if message == "cancelled" else f"Could not test: {message}")

    def _worker_done(self) -> None:
        self._worker = None
        failed_text = self.status_label.text() if self.result is None else ""
        self._update_enabled()
        self._show_result()
        copy_as_script.turn(self.copy_script_button, self.result is not None)
        if failed_text.startswith(("Test cancelled", "Could not test")):
            self.status_label.setText(failed_text)

    def _save_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save the control margins", "control_margins.json",
                                              "JSON (*.json)")
        if path:
            self.save(Path(path))

    def save(self, path: Path) -> Path:
        """Write the record of the last test to ``path``."""
        from ..analyses import control_margins
        from ..engine import analysis_records

        return analysis_records.write(path, control_margins.record(self.result, self._scenario))
