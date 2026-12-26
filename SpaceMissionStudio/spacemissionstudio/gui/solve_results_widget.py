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
"""Results › Solve: what a solve found (UXR-S6 part 2, decisions TG-9 to
TG-12).

:class:`SolveWorker` runs ``engine.solve.solve`` off the GUI thread: the
runs fly in child processes there, and each run that ends comes back as
``try_done``. Cancel ends every child; the best run so far is kept.

:class:`SolveResultsWidget` shows an ``engine.solve.SolveResult``: a line
that says whether every goal is met and why the solve stopped, the
variables (where each started and what was found), the goals (target,
achieved, tolerance, met) and every run in the order flown. **Apply
solved values** writes the values into the scenario as one edit, which
Undo takes back (decision TG-5); it is offered only when every goal is
met. **Export JSON...** writes the solve record (ICD 5.3.3.14).
"""

from __future__ import annotations

import math

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSplitter, QVBoxLayout, QWidget

from .data_table import DataTable, Row
from .theme import set_role
from .widgets import set_off_reason

_MET_MARK = ("circle-check", "status.normal", "status.normal.text")
_MISSED_MARK = ("triangle-alert", "status.caution", "status.caution.text")
_FAILED_MARK = ("triangle-alert", "status.warning", "status.warning.text")


def _number(value: float) -> str:
    return f"{value:.10g}" if isinstance(value, (int, float)) and math.isfinite(value) else "-"


class SolveWorker(QThread):
    """``engine.solve.solve`` in a thread: ``try_done(attempt)`` as each run
    ends (an ``engine.solve.SolveTry``); ``finished_ok(result)`` with the
    ``engine.solve.SolveResult``; ``failed(message)`` when the solve cannot
    start or stops on an error."""

    try_done = Signal(object)
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, scenario, allow_scripts: bool = False, model_base_dir: str | None = None, parent=None):
        super().__init__(parent)
        self.scenario = scenario
        self.allow_scripts = allow_scripts  # the user agreed to the Mission Sequence's script blocks
        self.model_base_dir = model_base_dir
        self._cancel = False

    def request_cancel(self) -> None:
        """Stop the solve: its processes end, the best run so far is kept."""
        self._cancel = True

    def run(self) -> None:
        from ..engine import solve

        try:
            result = solve.solve(self.scenario, allow_scripts=self.allow_scripts, model_base_dir=self.model_base_dir,
                                 on_try=self.try_done.emit, should_cancel=lambda: self._cancel)
        except solve.SolveError as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:  # noqa: BLE001 -- any failure reaches the window, never ends the thread silently
            self.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.finished_ok.emit(result)


class SolveResultsWidget(QWidget):
    """Results › Solve (module docstring)."""

    apply_requested = Signal()  # Apply solved values: the window writes self.result.values into the scenario
    export_requested = Signal()  # Export JSON...

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.result = None  # engine.solve.SolveResult shown
        self.scenario = None  # the scenario it solved (its goals and names)
        layout = QVBoxLayout(self)
        self.title_label = QLabel("No solve yet")
        set_role(self.title_label, role="heading")
        layout.addWidget(self.title_label)
        self.summary_label = QLabel("Set the variables and goals on Scenario › Solve, then Run in Solve mode.")
        self.summary_label.setWordWrap(True)
        set_role(self.summary_label, tone="secondary")
        layout.addWidget(self.summary_label)
        buttons = QHBoxLayout()
        self.apply_button = QPushButton("Apply solved values")
        self.apply_button.setToolTip("Write the values found into the scenario as one edit; Undo takes it back. "
                                     "Offered when every goal is met.")
        self.apply_button.clicked.connect(self.apply_requested)
        self.export_button = QPushButton("Export JSON...")
        self.export_button.setToolTip("Write the solve record: every run, the values found and the goals reached.")
        self.export_button.clicked.connect(self.export_requested)
        buttons.addWidget(self.apply_button)
        buttons.addWidget(self.export_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        splitter = QSplitter(Qt.Orientation.Vertical)
        self.variables_table = DataTable("No variables.")
        self.goals_table = DataTable("No goals.")
        self.runs_table = DataTable("No runs yet.")
        for table in (self.variables_table, self.goals_table, self.runs_table):
            splitter.addWidget(table)
        layout.addWidget(splitter, 1)
        self._update_buttons()

    def start(self, scenario) -> None:
        """A solve of ``scenario`` begins: the tables empty, the runs fill in
        as they end (:meth:`add_try`)."""
        self.result, self.scenario = None, scenario
        self._tries: list = []
        self.title_label.setText(f"Solving {scenario.name}...")
        self.summary_label.setText("Each run is listed as it ends.")
        self.variables_table.set_table(["Variable"], [])
        self.goals_table.set_table(["Goal"], [])
        self._show_runs()
        self._update_buttons()

    def add_try(self, attempt) -> None:
        self._tries.append(attempt)
        self._show_runs()

    def show_result(self, result, scenario) -> None:
        """Show ``result``, the ``engine.solve.SolveResult`` of ``scenario``."""
        from ..engine import command_outcomes, solve

        self.result, self.scenario = result, scenario
        self._tries = list(result.tries)
        stopped = {solve.MET: "every goal met", solve.NOT_MET: "goals not met", solve.CANCELLED: "cancelled"}
        self.title_label.setText(f"Solve of {scenario.name}: {stopped.get(result.status, result.status)}")
        self.summary_label.setText(f"{result.reason[0].upper()}{result.reason[1:]}. {len(result.tries)} run(s) "
                                   f"in {result.seconds:.0f} s. The tables show the best run.")
        rows = [Row([key, _number(result.start[key]), _number(result.values[key]),
                     _number(result.values[key] - result.start[key]), solve.value_unit(key)])
                for key in result.values]
        self.variables_table.set_table(["Variable", "Start", "Solved", "Change", "Unit"], rows, numeric=[1, 2, 3],
                                       stretch=0)
        rows = []
        for goal in scenario.solve.goals if scenario.solve is not None else []:
            achieved = result.achieved.get(goal.key(), math.nan)
            miss = abs(command_outcomes.difference(goal.quantity, achieved, goal.target)) \
                if math.isfinite(achieved) else math.inf
            met = miss <= goal.tolerance
            rows.append(Row([goal.key(), _number(goal.target), _number(achieved), _number(goal.tolerance),
                             solve.goal_unit(goal.key()), "met" if met else "not met"],
                            marks={5: _MET_MARK if met else _MISSED_MARK}))
        self.goals_table.set_table(["Goal", "Target", "Achieved", "Tolerance", "Unit", "Met"], rows,
                                   numeric=[1, 2, 3], stretch=0)
        self._show_runs()
        self._update_buttons()

    def _show_runs(self) -> None:
        tries = getattr(self, "_tries", [])
        keys = list(tries[0].values) if tries else []
        rows = []
        for attempt in tries:
            worst = "failed" if attempt.error else _number(attempt.worst)
            marks = {len(keys) + 2: _FAILED_MARK if attempt.error else _MET_MARK if attempt.worst <= 1.0
                     else _MISSED_MARK}
            rows.append(Row([str(attempt.number), attempt.kind] + [_number(attempt.values[k]) for k in keys] + [worst],
                            marks=marks, tooltips={len(keys) + 2: attempt.error} if attempt.error else {}))
        self.runs_table.set_table(["Run", "Kind"] + keys + ["Largest miss (tolerances)"], rows,
                                  numeric=[0] + list(range(2, len(keys) + 3)), stretch=1)

    def _update_buttons(self) -> None:
        from ..engine import solve

        met = self.result is not None and self.result.status == solve.MET
        set_off_reason(self.apply_button, met, "No solve yet: Run in Solve mode." if self.result is None
                       else "The goals are not met, so there is nothing to apply.")
        set_off_reason(self.export_button, self.result is not None, "No solve yet: Run in Solve mode.")
