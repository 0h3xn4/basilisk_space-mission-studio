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
"""A thermal solve stored with its run and shown again (thermal coherence
review S6, decisions KS-01 to KS-07).

A solve takes up to minutes; its result is temperatures over time and
the states of the heaters and heat pipes, and everything the thermal page
shows (flows, summaries, margins, events, traces) is computed from them
on the run. So :func:`capture` keeps, per case, the solver's
``Integration`` and how the solve converged, with the scenario that was
solved; ``engine.run_store.save_thermal`` writes them in the run's
folder. :func:`replay` prepares the run again and has
``analysis.solve_case`` build each case from the stored solution instead
of solving it (KS-02): the result is the solve's own, in seconds.

The record says which scenario was solved (its SHA-256 and whether its
thermal model was edited after the run) and which version solved it, so
the page can say when a stored solve no longer matches the run, the
thermal model or the app (:func:`out_of_date`, KS-04).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from datetime import UTC, datetime

import numpy as np

from .. import __version__
from . import analysis as analysis_module
from . import cases as cases_module
from . import solver

#: The stored record's format.
FORMAT = 1


class StoredSolveError(ValueError):
    """A stored solve that cannot be shown again, saying why."""


def capture(analysis, solved_sha: str | None = None, solved_edited: bool = False) -> tuple[dict, dict]:
    """``(record, arrays)`` of ``analysis`` (a ``ThermalAnalysis``) for
    ``run_store.save_thermal``. ``solved_sha`` is the SHA-256 of the
    scenario solved (``output_provenance.scenario_sha256``) and
    ``solved_edited`` whether its thermal models were edited after the
    run, as the page records them."""
    cases, arrays = [], {}
    for k, case in enumerate(analysis.cases):
        solution = case.solved if case.solved is not None else case.solution  # a meshed case's per element
        cases.append({"name": case.name, "start": solution.start,
                      "periodic": dataclasses.asdict(solution.periodic) if solution.periodic is not None else None,
                      "energy_residual_j": float(solution.energy_residual_j),
                      "energy_throughput_j": float(solution.energy_throughput_j),
                      "step_check_k": None if solution.step_check_k is None else float(solution.step_check_k),
                      "warnings": [str(w) for w in solution.warnings],
                      "sized": {name: float(value) for name, value in
                                ((h.name, h.sized_w) for h in case.heaters) if value is not None}})
        run = solution.integration
        arrays[f"c{k}_time_s"] = np.asarray(run.time_s, dtype=float)
        arrays[f"c{k}_temperature_k"] = np.asarray(run.temperature_k, dtype=float)
        arrays[f"c{k}_heater_on"] = np.asarray(run.heater_on, dtype=bool)
        arrays[f"c{k}_pipe_on"] = np.asarray(run.pipe_on, dtype=bool)
    record = {"format": FORMAT, "app_version": __version__,
              "saved_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "scenario": analysis.prepared.scenario.to_dict(), "solved_sha256": solved_sha,
              "solved_edited": bool(solved_edited), "cases": cases}
    return record, arrays


def _solution(entry: dict, arrays: dict, k: int) -> solver.Solution:
    try:
        run = solver.Integration(np.asarray(arrays[f"c{k}_time_s"], float),
                                 np.asarray(arrays[f"c{k}_temperature_k"], float),
                                 np.asarray(arrays[f"c{k}_heater_on"], bool), np.asarray(arrays[f"c{k}_pipe_on"], bool))
    except KeyError as exc:
        raise StoredSolveError(f"case {entry.get('name')!r}: its temperatures are missing") from exc
    periodic = solver.Periodic(**entry["periodic"]) if entry.get("periodic") is not None else None
    return solver.Solution(run, entry["start"], periodic, float(entry["energy_residual_j"]),
                           float(entry["energy_throughput_j"]), entry.get("step_check_k"),
                           list(entry.get("warnings") or []))


def replay(record: dict, arrays: dict, result, sc_name: str, base_dir=None,
           progress: Callable[[str], None] | None = None):
    """The ``ThermalAnalysis`` of a stored solve on its run ``result``:
    the run prepared again, each case built from its stored solution
    (KS-02). Raises :class:`StoredSolveError` for a record this version
    cannot show, ``ThermalAnalysisError`` when the run no longer prepares."""
    from ..schema.scenario import Scenario

    if not isinstance(record, dict) or record.get("format") != FORMAT:
        raise StoredSolveError(f"a stored solve of format {record.get('format') if isinstance(record, dict) else '?'}"
                               f" is not one this version reads ({FORMAT})")
    try:
        scenario = Scenario.from_dict(record["scenario"])
    except (KeyError, TypeError, ValueError) as exc:
        raise StoredSolveError(f"the scenario solved does not read: {exc}") from exc
    prepared = analysis_module.prepare(scenario, result, sc_name, base_dir)
    by_name = {c.name: c for c in cases_module.cases_of(prepared.spacecraft.thermal)}
    solved = []
    for k, entry in enumerate(record.get("cases") or []):
        case = by_name.get(entry.get("name"))
        if case is None:
            raise StoredSolveError(f"case {entry.get('name')!r} is not in the thermal model solved")
        if progress is not None:
            progress(f"showing the stored {case.name} case")
        stored = (_solution(entry, arrays, k), dict(entry.get("sized") or {}))
        columns = stored[0].integration.temperature_k.shape[1] if stored[0].integration.temperature_k.ndim == 2 else -1
        try:
            built = analysis_module.solve_case(prepared, case, size_heaters=False, step_check=False, stored=stored)
        except IndexError as exc:
            raise StoredSolveError(f"case {case.name!r}: the stored temperatures do not fit the network") from exc
        nodes = built.elements.names if built.solved is not None else built.network.names  # meshed: per element
        if columns != len(nodes):
            raise StoredSolveError(f"case {case.name!r}: the stored temperatures do not fit the network")
        solved.append(built)
    if not solved:
        raise StoredSolveError("the stored solve has no case")
    return analysis_module.ThermalAnalysis(prepared, solved)


def out_of_date(record: dict, run_scenario_sha: str | None, current_sha: str | None) -> list[str]:
    """Why a stored solve no longer matches (KS-04): solved by another
    version, on a scenario whose thermal model was edited after the run,
    or on one other than the scenario as it stands now (``current_sha``:
    ``output_provenance.scenario_sha256`` of the open scenario, None to
    skip). Empty when it matches."""
    reasons = []
    if record.get("app_version") != __version__:
        reasons.append(f"it was solved by SpaceMissionStudio {record.get('app_version')}, this is {__version__}")
    if current_sha is not None and record.get("solved_sha256") not in (None, current_sha):
        reasons.append("the scenario changed after this solve")
    if run_scenario_sha is not None and record.get("solved_sha256") not in (None, run_scenario_sha) \
            and not record.get("solved_edited"):
        reasons.append("it was solved on another scenario than the run's")
    return reasons
