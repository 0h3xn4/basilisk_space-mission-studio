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
"""Results › Compare › Trajectory (GMAT review GM-08): how far apart each
spacecraft is in the ticked runs and in the base run
(``engine.trajectory_difference``), as a table, with the plot over time on
the Plots tab and a CSV. The differences are computed in a worker when the
tab is first on screen for the runs ticked. Also the ephemeris files that
Compare lists beside the runs (:class:`EphemerisRecord`)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ..engine import trajectory_difference as trajectories
from .data_table import DataTable, Row
from .feedback import report
from .model_worker import SerialWorker
from .run_history import RunRecord
from .value_sheet import NoteList
from .widgets import set_off_reason

#: The Plots tab's series of a difference: this, the quantity, the spacecraft (in the base run).
PLOT_PREFIX = "difference:"
QUANTITIES = (("position", "Position difference"), ("velocity", "Velocity difference"))
_KM_FROM_M = 1e4  # [m] a difference this large is plotted in km


class EphemerisRecord(RunRecord):
    """A CCSDS OEM listed in Compare beside the runs, to check a run
    against another tool or real data (decision TD-6). It is not in the run
    store; ``number`` is below 0, so no run and no bundle has it."""

    def __init__(self, number: int, path: Path, scenario: dict, result) -> None:
        super().__init__(number, scenario, result, scenario.get("epoch_utc", ""), datetime.now(),
                         scenario_path=str(path))
        self.path = Path(path)
        self.short_name = self.comparison_label = self.path.name

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def label(self) -> str:
        return f"The ephemeris file {self.path}"


def comparison_name(record) -> str:
    """How files name a run: "run 2", an ephemeris its file."""
    return getattr(record, "comparison_label", "") or f"run {record.number}"


def read_ephemeris(number: int, path: Path) -> EphemerisRecord:
    """In the worker: the OEM at ``path`` as a record of Compare. Raises
    ``ExternalRunError`` or OSError."""
    from ..engine import external_run

    scenario, result = external_run.open_as_run(path)
    return EphemerisRecord(number, path, scenario.to_dict(), result)


def computed(base, others) -> list[tuple]:
    """In the worker: ``(record, TrajectoryDifference or None, why not)``
    per other run and spacecraft."""
    out = []
    for record in others:
        pairs = trajectories.pairs(base.result, record.result)
        if not pairs:
            out.append((record, None, "no spacecraft with states in both runs"))
        for spacecraft, other in pairs:
            try:
                out.append((record, trajectories.difference(base.scenario, base.result, record.scenario, record.result,
                                                            spacecraft, other), ""))
            except (trajectories.TrajectoryDifferenceError, ValueError) as exc:
                out.append((record, None, str(exc)))
    return out


def plot_choices(base, others) -> dict[str, str]:
    """The Plots tab's differences: their key and their label."""
    names = dict.fromkeys(name for record in others for name, _other in trajectories.pairs(base.result, record.result))
    return {f"{PLOT_PREFIX}{quantity}:{name}": f"{name}: {label} from the base run"
            for name in names for quantity, label in QUANTITIES}


def plot_lines(base, others, key: str, column: int) -> tuple[str, str, list[tuple]]:
    """``(axis name, unit, [(record, time_s, values)])`` of the difference
    ``key`` of each other run; ``column``: 0 to 2 the axes, 3 the total."""
    quantity, _colon, spacecraft = key.removeprefix(PLOT_PREFIX).partition(":")
    found = []
    for record in others:
        other = dict(trajectories.pairs(base.result, record.result)).get(spacecraft)
        if other is None:
            continue
        try:
            difference = trajectories.difference(base.scenario, base.result, record.scenario, record.result,
                                                 spacecraft, other)
        except (trajectories.TrajectoryDifferenceError, ValueError):
            continue  # the Trajectory tab says why
        data, total = ((difference.position_m, difference.distance_m) if quantity == "position"
                       else (difference.velocity_m_s, difference.speed_m_s))
        found.append((record, difference.time_s, total if column == 3 else data[:, column]))
    unit = "m" if quantity == "position" else "m/s"
    if quantity == "position" and any(np.abs(values).max() >= _KM_FROM_M for _record, _t, values in found):
        unit, found = "km", [(record, t, values * 1e-3) for record, t, values in found]
    return dict(QUANTITIES)[quantity], unit, found


def columns(key: str) -> tuple[str, ...]:
    """What the Plots tab's column list offers for the difference ``key``."""
    return (*trajectories.AXES, "Distance" if key.startswith(f"{PLOT_PREFIX}position") else "Speed")


class TrajectoryTab(QWidget):
    """The tab. :meth:`set_runs` gives it the ticked runs (``RunRecord``);
    ``plot_requested``: the key of the difference to plot."""

    plot_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._runs: tuple = (None, [])
        self._dirty = False
        self.found: list[tuple] = []
        self.worker = SerialWorker(self)
        self.worker.finished.connect(self._on_computed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.table = DataTable("Tick two or more runs to compare them.")
        self.table.setAccessibleName("Trajectory differences")
        layout.addWidget(self.table, 1)
        self.notes = NoteList("note")
        layout.addWidget(self.notes)
        buttons = QHBoxLayout()
        self.plot_button = QPushButton("Show plot")
        self.plot_button.setToolTip("The difference over time, on the Plots tab: radial, along-track, cross-track or "
                                    "the distance")
        self.plot_button.clicked.connect(self._on_plot)
        self.save_button = QPushButton("Save CSV...")
        self.save_button.setToolTip("Write the difference over time, of the spacecraft and the run of the row picked "
                                    "(the first without one)")
        self.save_button.clicked.connect(self._on_save)
        buttons.addWidget(self.plot_button)
        buttons.addWidget(self.save_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        self.set_runs(None, [])

    def set_runs(self, base, others: list) -> None:
        """The base and the runs compared with it (None: none ticked)."""
        self._runs = (base, list(others))
        self.worker.cancel()
        self._dirty = base is not None and bool(others)
        self._show([])
        if self._dirty and self.isVisible():
            self._compute()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().showEvent(event)
        if self._dirty:
            self._compute()

    def _compute(self) -> None:
        self._dirty = False
        base, others = self._runs
        # The records' series are read back on the GUI thread, as an export does.
        for record in (base, *others):
            _ = record.result
        self.table.clear("Comparing the trajectories...")
        self.worker.request(lambda: computed(base, others))

    def wait(self) -> None:
        """Until the differences asked for are computed (tests)."""
        self.worker.wait()

    def _on_computed(self, found, error: str) -> None:
        self._show(found or [])
        if error:
            self.table.clear(f"The trajectories could not be compared: {error.partition(': ')[2] or error}.")

    def _show(self, found: list) -> None:
        self.found = [(record, difference) for record, difference, _why in found if difference is not None]
        table, self._row_of = [], []
        for index, (record, difference) in enumerate(self.found):
            name = getattr(record, "short_name", "") or f"Run {record.number}"
            subject = difference.spacecraft if difference.other == difference.spacecraft else (
                f"{difference.other} from {difference.spacecraft}")
            for row in trajectories.rows(difference):
                table.append(Row((name, subject, *row)))
                self._row_of.append(index)
        self.table.set_table(("Run", "Spacecraft", *trajectories.HEADERS), table, numeric=(4, 5, 6), stretch=2)
        notes = [f"{record.name}: {why}." for record, _d, why in found if why]
        notes += list(dict.fromkeys(f"{record.name}: {note}" for record, d in self.found for note in d.notes))
        self.notes.set_notes(notes)
        if not table:
            self.table.clear("No trajectories to compare." if found else "Tick two or more runs to compare them.")
        for button in (self.plot_button, self.save_button):
            set_off_reason(button, bool(self.found), "Off: no trajectory to compare yet.")

    def picked(self) -> tuple | None:
        """``(record, TrajectoryDifference)`` of the row picked, the first without one."""
        if not self.found:
            return None
        selected = self.table.view.selectionModel().selectedRows()
        row = self.table.proxy.mapToSource(selected[0]).row() if selected else 0
        return self.found[self._row_of[row]]

    def _on_plot(self) -> None:
        picked = self.picked()
        if picked is not None:
            self.plot_requested.emit(f"{PLOT_PREFIX}position:{picked[1].spacecraft}")

    def _on_save(self) -> None:
        picked = self.picked()
        if picked is None:
            return
        name = f"trajectory_difference_{picked[1].spacecraft}_{comparison_name(picked[0])}.csv".replace(" ", "_")
        path, _filter = QFileDialog.getSaveFileName(self, "Save the trajectory difference", name, "CSV (*.csv)")
        if not path:
            return
        try:
            Path(path).write_text(trajectories.csv_text(picked[1]), encoding="utf-8")
        except OSError as exc:
            report(self, f"Could not write {path}: {exc}")
            return
        report(self, f"Saved the trajectory difference to {path}", kind="success")
