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

"""Reports › Reproduce a Bundle... (decision FA-14): the command line's
``reproduce`` in the app.

:class:`BundleReproduction` does it in two worker threads, with the
window's progress strip and its Cancel (``Esc``, design rule 6):

1. the check (:class:`_CheckWorker`): ``bundle.json``, the SHA-256 of
   every copied file and of the scenario
   (:func:`reproduction.read_manifest`, :func:`reproduction.bundled_scenario`),
   and the scenario's ``script_block`` steps;
2. the window asks before a script block runs (``consent``: the same
   dialog as Run, saying that the bundle's scripts run); No stops here;
3. the run and the comparison (:class:`_RunWorker`):
   :func:`reproduction.reproduce`, the command line's own, in chunks so
   that Cancel stops it at the next checkpoint, into a temporary folder.

The answer (:class:`Outcome`) is the report, with the lines ``reproduce``
prints (REPRODUCED or NOT REPRODUCED, the largest difference, USED:,
DIFFERS:), the new run and the bundle's own run read back from its CSV
files (:func:`read_bundle_result`) as a :class:`BundleRunRecord`, which
Results › Compare lists before the session's runs.
"""

from __future__ import annotations

import json
import shutil
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QThread, Signal

from .. import reproduction, temp_folders
from .run_history import RunRecord

BUNDLE_NUMBER = 0  # the bundle's run in Compare: no saved run has this number (they start at 1)
_WORKERS: set = set()  # the threads running, kept until each ends (not a widget's child)


class BundleRunRecord(RunRecord):
    """The bundle's own run, read back from its files, for Results ›
    Compare: named after its folder, compared as "bundle" in the JSON
    (``compare --out``'s labels), with the provenance ``provenance.json``
    holds. It is not in the run store."""

    def __init__(self, folder: Path, scenario: dict, result, provenance: dict | None, finished: datetime) -> None:
        super().__init__(BUNDLE_NUMBER, scenario, result, scenario.get("epoch_utc", ""), finished)
        self.folder = Path(folder)
        self.short_name = "Bundle"
        self.comparison_label = "bundle"
        self.provenance_record = provenance

    @property
    def name(self) -> str:
        return f"Bundle {self.folder.name}"

    @property
    def label(self) -> str:
        return f"The bundle's run ({self.folder}): {self.scenario.get('name', '')}"


def _units_of(columns: list[str]) -> tuple[list[str], str]:
    """A series' columns and unit from a CSV header written by
    ``TimeSeries.to_csv`` ("x_m", "y_m": columns x, y in m), when no new
    series of that name gives them."""
    units = {column.rpartition("_")[2] for column in columns if "_" in column}
    if len(units) == 1 and all("_" in column for column in columns):
        unit = units.pop()
        return [column[: -len(unit) - 1] for column in columns], unit
    return list(columns), ""


def read_bundle_result(bundle: Path, template=None):
    """The bundle's series as a :class:`engine.results.ResultSet`, from its
    CSV files (``events.csv`` and the other non-series files left out).
    A series the new run ``template`` also has takes its columns and unit;
    another one, the ones its header gives."""
    import csv

    from ..engine.results import ResultSet, TimeSeries

    bundle = Path(bundle)
    found = ResultSet(template.scenario_name if template is not None else bundle.name)
    for path in sorted(bundle.glob("*.csv")):
        if path.name in reproduction.NOT_SERIES:
            continue
        with path.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.reader(stream))
        if not rows:
            continue
        header, body = rows[0], np.array([[float(value) for value in row] for row in rows[1:]], dtype=float)
        body = body.reshape(len(rows) - 1, len(header))
        like = template.series.get(path.stem) if template is not None else None
        if like is not None and len(like.columns) == len(header) - 1:
            columns, unit = list(like.columns), like.units
        else:
            columns, unit = _units_of(header[1:])
        found.add(TimeSeries(path.stem, body[:, 0], tuple(columns), body[:, 1:], units=unit))
    return found


@dataclass
class Checked:
    """What the check found: the bundle, its manifest, the scenario's
    script blocks (``(path, command)``) and its name."""

    bundle: Path
    manifest: dict
    blocks: list
    scenario_name: str


@dataclass
class Outcome:
    """The reproduction: the report (:class:`reproduction.Reproduction`,
    with the new run's scenario and result) and the bundle's own run."""

    report: reproduction.Reproduction
    bundle_run: BundleRunRecord

    @property
    def lines(self) -> list[str]:
        return self.report.lines()


class _CheckWorker(QThread):
    done = Signal(object)  # Checked
    failed = Signal(str)

    def __init__(self, bundle: Path) -> None:
        super().__init__()
        self.bundle = Path(bundle)

    def run(self) -> None:
        from ..schema.command import script_blocks
        from ..schema.scenario import ScenarioValidationError

        try:
            manifest = reproduction.read_manifest(self.bundle)
            scenario, _substitutions = reproduction.bundled_scenario(self.bundle, manifest)
        except (reproduction.BundleError, ScenarioValidationError) as exc:
            self.failed.emit(f"Not a bundle that can run again: {exc}")
            return
        except Exception as exc:  # noqa: BLE001 -- said in a toast, never a crashed thread
            self.failed.emit(f"Could not read the bundle: {exc}")
            return
        self.done.emit(Checked(self.bundle, manifest, script_blocks(scenario.mission_sequence), scenario.name))


class _RunWorker(QThread):
    phase = Signal(str)
    fraction = Signal(float)
    done = Signal(object)  # Outcome
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, checked: Checked, out_dir: Path, allow_scripts: bool, cancel: threading.Event) -> None:
        super().__init__()
        self.checked, self.out_dir, self.allow_scripts, self._cancel = checked, out_dir, allow_scripts, cancel

    def _progress(self, _partial, fraction: float) -> None:
        self.phase.emit(f"Running the bundle's scenario again: {fraction * 100.0:.0f} %")
        self.fraction.emit(float(fraction))

    def _step(self, number: int, total: int, _command) -> None:
        self.phase.emit(f"Running the bundle's scenario again: step {number} of {total}")
        self.fraction.emit((number - 1) / total if total else 0.0)

    def run(self) -> None:
        from ..schema.scenario import ScenarioValidationError, parse_scenario_text

        bundle = self.checked.bundle
        try:
            from ..engine.service import SimulationCancelled  # Basilisk: before anything runs
        except ImportError as exc:
            self.failed.emit(f"Basilisk is not installed/built ({exc}): the bundle cannot run again.")
            return
        from ..engine.mission_engine import MissionEngineCancelled

        self.phase.emit("Building the bundle's scenario in Basilisk")
        try:
            report = reproduction.reproduce(bundle, self.out_dir, allow_scripts=self.allow_scripts,
                                            on_progress=self._progress, should_cancel=self._cancel.is_set,
                                            on_step=self._step)
            self.phase.emit("Reading the bundle's series for Results › Compare")
            path = bundle / self.checked.manifest.get("scenario", reproduction.SCENARIO_AS_RUN)
            scenario = parse_scenario_text(path.read_text(encoding="utf-8"), str(path)).to_dict()
            provenance = json.loads((bundle / "provenance.json").read_text(encoding="utf-8"))
            created = self.checked.manifest.get("created_utc", "")
            try:
                finished = datetime.fromisoformat(created).astimezone().replace(tzinfo=None)
            except (TypeError, ValueError):
                finished = datetime.now()
            bundle_run = BundleRunRecord(bundle, scenario, read_bundle_result(bundle, report.result), provenance,
                                         finished)
        except (SimulationCancelled, MissionEngineCancelled):
            self.cancelled.emit()
            return
        except (reproduction.BundleError, ScenarioValidationError) as exc:
            self.failed.emit(f"Not a bundle that can run again: {exc}")
            return
        except Exception as exc:  # noqa: BLE001 -- any run failure, with its message, as the command line says it
            self.failed.emit(f"The bundle's run failed: {exc}")
            return
        self.done.emit(Outcome(report, bundle_run))


class BundleReproduction(QObject):
    """One reproduction of ``bundle`` (module docstring). ``consent(blocks)``
    asks before the bundle's script blocks run; False stops it (``refused``).
    The temporary folder of the new run's files goes when :meth:`clean_up`
    is called (the window keeps the new run in Run › History)."""

    phase = Signal(str)
    fraction = Signal(float)
    finished_ok = Signal(object)  # Outcome
    failed = Signal(str)
    cancelled = Signal()
    refused = Signal(str)  # the user did not let the scripts run

    def __init__(self, bundle: Path, consent, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.bundle = Path(bundle)
        self._consent = consent
        self._cancel = threading.Event()
        self._worker: QThread | None = None
        self.out_dir: Path | None = None

    def start(self) -> None:
        self.phase.emit("Checking the bundle: bundle.json and the SHA-256 of each file")
        self._begin(_CheckWorker(self.bundle), self._on_checked)

    def request_cancel(self) -> None:
        """Stop at the next checkpoint (the end of the check, or a chunk of the run)."""
        self._cancel.set()

    @property
    def running(self) -> bool:
        return self._worker is not None

    def wait(self, timeout_ms: int = 600000) -> None:
        """Wait for the worker going (for the window's close and tests)."""
        if self._worker is not None:
            self._worker.wait(timeout_ms)

    def clean_up(self) -> None:
        if self.out_dir is not None:
            shutil.rmtree(self.out_dir, ignore_errors=True)
            self.out_dir = None

    def _begin(self, worker: QThread, on_done) -> None:
        self._worker = worker
        worker.done.connect(on_done)
        worker.failed.connect(self._on_failed)
        for name in ("phase", "fraction"):
            if hasattr(worker, name):
                getattr(worker, name).connect(getattr(self, name))
        if hasattr(worker, "cancelled"):
            worker.cancelled.connect(self._on_cancelled)
        _WORKERS.add(worker)
        worker.finished.connect(lambda: _WORKERS.discard(worker))
        worker.start()

    def _end(self) -> None:
        worker, self._worker = self._worker, None
        if worker is not None:
            worker.wait()

    def _on_checked(self, checked: Checked) -> None:
        self._end()
        if self._cancel.is_set():
            self.cancelled.emit()
            return
        allow = False
        if checked.blocks:
            if not self._consent(checked.blocks):
                self.refused.emit(f"Not reproduced: the bundle's scenario has {len(checked.blocks)} script "
                                  "block(s), and they were not allowed to run.")
                return
            allow = True
        if self._cancel.is_set():
            self.cancelled.emit()
            return
        self.out_dir = temp_folders.folder_removed_at_exit(temp_folders.REPRODUCTION)
        self._begin(_RunWorker(checked, self.out_dir, allow, self._cancel), self._on_done)

    def _on_done(self, outcome: Outcome) -> None:
        self._end()
        self.finished_ok.emit(outcome)

    def _on_failed(self, message: str) -> None:
        self._end()
        self.clean_up()
        self.failed.emit(message)

    def _on_cancelled(self) -> None:
        self._end()
        self.clean_up()
        self.cancelled.emit()
