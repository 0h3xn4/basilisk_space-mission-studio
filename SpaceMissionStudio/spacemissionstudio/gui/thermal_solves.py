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
"""The thermal solves of this session (thermal coherence review S2,
TC-09): one per run and spacecraft, so a new run no longer throws away a
solve that took minutes.

The thermal page solves on the last run, and a new run clears it. Each
solve it shows is kept here (:class:`SolveStore`) with what it was solved
on: the run's scenario and result, and which thermal model. Going back to
that run and spacecraft (the Thermal area's **Kept solves**, or picking the
spacecraft again) shows the solve again at once, with the same status line
as before ("The thermal model in the editor changed after this solve" when
it did).

Kept in memory for the session, at most :data:`LIMIT` (a solve holds its
temperature series), the oldest dropped first; a new scenario opened
starts a new list. A solve on a saved run is also stored with the run
(review slice S6, decisions KS-01 to KS-07: :class:`StoreWorker`), so a
later session lists it (:class:`StoredSolve`) and shows it again from disk
(:class:`ReplayWorker`), saying when it no longer matches.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime

from PySide6.QtCore import QThread, Signal

logger = logging.getLogger(__name__)

#: The most solves kept at once (each holds its temperature series).
LIMIT = 8


def _now_utc() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True, eq=False)
class SolveSnapshot:
    """A solve as the thermal page showed it: the analysis and what the
    page needs to show it again."""

    run_name: str  # "Run 3"
    spacecraft: str
    scenario: object  # the run's scenario (schema.SimulationScenario)
    result: object  # the run's result
    base_dir: object
    analysis: object  # thermal.analysis.ThermalAnalysis
    solved_sha: str | None  # output_provenance.scenario_sha256 of the scenario solved
    solved_edited: bool  # its thermal models were edited after the run
    when_utc: str = field(default_factory=_now_utc)
    stored_note: str = ""  # shown from the solve stored with the run (S6): when it was stored, why out of date

    @property
    def case_count(self) -> int:
        return len(getattr(self.analysis, "cases", ()) or ())

    def label(self) -> str:
        """"Run 3 · microsat-1 · 4 cases · solved 18:40:12Z"."""
        count = self.case_count
        return (f"{self.run_name or 'A run'} · {self.spacecraft} · {count} case{'' if count == 1 else 's'} · "
                f"solved {self.when_utc[11:]}")


class SolveStore:
    """The solves kept this session, newest last, at most :data:`LIMIT`,
    one per run (its result object) and spacecraft. ``serial`` is the
    window's count of scenarios opened: a solve of another scenario is not
    offered."""

    def __init__(self, limit: int = LIMIT) -> None:
        self.limit = limit
        self._kept: list[tuple[int, SolveSnapshot]] = []

    def keep(self, snapshot: SolveSnapshot, serial: int = 0) -> None:
        """Keep ``snapshot``, in place of an earlier solve of its run and
        spacecraft."""
        self._kept = [(s, kept) for s, kept in self._kept
                      if not (kept.result is snapshot.result and kept.spacecraft == snapshot.spacecraft)]
        self._kept.append((serial, snapshot))
        del self._kept[:-self.limit]

    def find(self, result, spacecraft: str, serial: int | None = None) -> SolveSnapshot | None:
        """The solve kept for ``result``'s run and ``spacecraft``, or None."""
        return next((kept for s, kept in reversed(self._kept) if kept.result is result and kept.spacecraft == spacecraft
                     and (serial is None or s == serial)), None)

    def kept(self, serial: int | None = None) -> list[SolveSnapshot]:
        """The solves kept (of scenario ``serial``), newest first."""
        return [kept for s, kept in reversed(self._kept) if serial is None or s == serial]

    def clear(self) -> None:
        self._kept.clear()

    def __len__(self) -> int:
        return len(self._kept)


# -- stored with the run (S6) ------------------------------------------------------------------------------------


@dataclass(frozen=True, eq=False)
class StoredSolve:
    """A solve stored with a saved run (S6, KS-05), listed with the kept
    solves: not in memory; showing it reads it back and replays it."""

    record: object  # the saved run (gui.run_history.RunRecord)
    spacecraft: str
    analysis = None  # not in memory until shown

    def label(self) -> str:
        """"Run 3, 12:19 · microsat-1 · stored with the run"."""
        return f"{self.record.name} · {self.spacecraft} · stored with the run"


class StoreWorker(QThread):
    """One solve written into its saved run's folder, off the GUI thread
    (KS-01). A solve not stored is logged; the run and the page are not
    affected."""

    done = Signal(object, str)  # the SolveSnapshot, the error ("" if stored)

    def __init__(self, root, run_id: str, snapshot: SolveSnapshot) -> None:
        super().__init__()  # no parent (K-44): background_threads.start_detached
        self._root, self._run_id, self.snapshot = root, run_id, snapshot

    def run(self) -> None:
        from ..engine import run_store
        from ..thermal import saved_solves

        error = ""
        try:
            record, arrays = saved_solves.capture(self.snapshot.analysis, self.snapshot.solved_sha,
                                                  self.snapshot.solved_edited)
            run_store.save_thermal(self._root, self._run_id, self.snapshot.spacecraft, record, arrays)
        except run_store.RunStoreError as exc:
            error = str(exc)
        except Exception as exc:  # noqa: BLE001 -- storing is extra: never a crashed thread
            logger.exception("Storing the thermal solve failed")
            error = f"Could not store the solve: {exc}"
        self.done.emit(self.snapshot, error)


class ReplayWorker(QThread):
    """A stored solve read back with its run and shown again (KS-02): the
    run's series and the stored temperatures read, the run prepared again
    and each case built from its stored solution. Seconds, not a solve."""

    done = Signal(object, object, str)  # the StoredSolve, the SolveSnapshot (None on error), the error

    def __init__(self, root, entry: StoredSolve, base_dir=None) -> None:
        super().__init__()  # no parent (K-44): background_threads.start_detached
        self._root, self.entry, self._base_dir = root, entry, base_dir

    def run(self) -> None:
        from ..engine import run_store
        from .. import output_provenance
        from ..schema.scenario import Scenario
        from ..thermal import saved_solves
        from ..thermal.analysis import ThermalAnalysisError

        entry, record = self.entry, self.entry.record
        snapshot, error = None, ""
        try:
            stored = run_store.load_thermal(self._root, record.saved.run_id, entry.spacecraft)
            if stored is None:
                raise saved_solves.StoredSolveError("the run has no stored solve for this spacecraft any more")
            data, arrays = stored
            result = record._result if record._result is not None else run_store.load_result(self._root, record.saved)
            analysis = saved_solves.replay(data, arrays, result, entry.spacecraft, self._base_dir)
            run_scenario = Scenario.from_dict(record.scenario)
            reasons = saved_solves.out_of_date(data, output_provenance.scenario_sha256(run_scenario), None)
            note = f"Stored with the run, solved {data.get('saved_utc', '?')}."
            if reasons:
                note += " Out of date: " + "; ".join(reasons) + ". Press Solve again."
            snapshot = SolveSnapshot(f"Run {record.number}", entry.spacecraft, run_scenario, result, self._base_dir,
                                     analysis, data.get("solved_sha256"), bool(data.get("solved_edited")),
                                     stored_note=note)
        except (run_store.RunStoreError, saved_solves.StoredSolveError, ThermalAnalysisError) as exc:
            error = str(exc)
        except Exception as exc:  # noqa: BLE001 -- a stored solve that does not show: say so, never crash
            logger.exception("Showing the stored thermal solve failed")
            error = str(exc)
        self.done.emit(entry, snapshot, error)
