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

Kept in memory for the session only, never written: storing a solve with
its run is review slice S6, which adds output files. A solve holds its
temperature series, so at most :data:`LIMIT` are kept, the oldest dropped
first, and a new scenario opened starts a new list.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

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
