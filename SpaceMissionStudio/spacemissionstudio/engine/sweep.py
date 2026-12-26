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
"""Parameter sweeps (UXR-S4, decisions PS-1 to PS-8): fly the scenario
once per point of its ``sweep`` section and keep every outcome and
requirement result against the point's values.

**The case evaluator.** A point is the scenario with its values written in
(``engine.sweep_values.point_scenario``), checked by the scenario's own
validation, then flown exactly as ``spacemissionstudio run`` flies it: the
Mission Sequence when the scenario has one, else the set duration. Its
outcomes are a Monte Carlo run's (``engine.monte_carlo.run_outcomes``:
the overview figures and the scenario's ``monte_carlo.outcomes``), and
each of ``monte_carlo.requirements`` is met, not met or not evaluated on
it (decision PS-3). The targeter (UXR-S6) will use the same evaluator.

**Processes.** Every point flies in a child process (``spawn``), at most
``sweep.thread_count`` at once and one per CPU. A point that the scenario
cannot take is kept as an ``invalid`` row with the reason, one that fails
in flight as a ``failed`` row, so the grid keeps its shape (decision PS-4).
Cancel ends every process and keeps the finished points.

**What is kept.** ``sweep.json`` in the sweep's folder: the scenario as run,
the sweep, the provenance and one row per point. No pickle and no series
(decision PS-5): a point is flown again as an ordinary run when it is
opened (:func:`point_from_file`). Its outcomes agree with the kept ones to
rounding: a run is deterministic for its scenario, but a point flown in a
child process can differ in the last digits (about 1e-12 relative, seen in
tests/test_sweep.py). The file is rewritten after every point,
so a sweep that stops keeps what it finished.
"""

from __future__ import annotations

import concurrent.futures
import dataclasses
import itertools
import json
import logging
import math
import multiprocessing
import os
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable

from ..schema.scenario import Scenario, ScenarioValidationError, monte_carlo_outcome_key, usable_thread_count
from ..schema.sweep import SWEEPABLE_VALUES, SweepConfig
from .sweep_values import SweepValueError, point_scenario

_logger = logging.getLogger(__name__)

SWEEP_FILE = "sweep.json"
SWEEP_FORMAT = "spacemissionstudio-sweep"
SWEEP_FORMAT_VERSION = 1

# A point's status.
OK, INVALID, FAILED, CANCELLED, PENDING = "ok", "invalid", "failed", "cancelled", "pending"
# A requirement on one point, and a point's "meets every requirement".
MET, NOT_MET, NOT_EVALUATED = "met", "not met", "not evaluated"
YES, NO = "yes", "no"


class SweepError(Exception):
    """A sweep that cannot start, or a sweep folder that cannot be read."""


@dataclasses.dataclass
class SweepPoint:
    """One point of a sweep: its values (by variable key, in the values'
    units), what became of it, and its outcomes and requirement results."""

    index: int
    values: dict
    status: str = PENDING
    reason: str = ""
    outcomes: dict = dataclasses.field(default_factory=dict)
    requirements: dict = dataclasses.field(default_factory=dict)  # {requirement name: MET | NOT_MET | NOT_EVALUATED}
    verdict: str = ""  # YES, NO, NOT_EVALUATED; "" without requirements or without an outcome
    warnings: list = dataclasses.field(default_factory=list)  # the run's warnings, as text
    seconds: float = 0.0  # [s] the point's flight

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


def point_values(config: SweepConfig) -> list[dict]:
    """The values of each point, in order (``{variable key: value}``):
    every combination for a ``grid`` (the last variable changing fastest),
    the n-th value of each variable together for a ``paired`` sweep."""
    keys = [variable.key() for variable in config.variables]
    axes = [variable.resolved() for variable in config.variables]
    combos = zip(*axes) if config.design == "paired" else itertools.product(*axes)
    return [dict(zip(keys, combo)) for combo in combos]


def _assignments(config: SweepConfig, values: dict) -> list:
    return [(variable, values[variable.key()]) for variable in config.variables]


def judge(point: SweepPoint, requirements: list) -> None:
    """Set ``point.requirements`` and ``point.verdict`` from its outcomes:
    the point's one value against each requirement's limit (a sweep point
    is one nominal run, so a requirement's confidence and allowed
    probability do not apply)."""
    if not requirements or point.status != OK:
        point.requirements, point.verdict = {}, ""
        return
    results = {}
    for requirement in requirements:
        value = point.outcomes.get(monte_carlo_outcome_key(requirement.spacecraft, requirement.outcome))
        if value is None or not math.isfinite(value):
            results[requirement.name] = NOT_EVALUATED
        elif requirement.at_least is not None:
            results[requirement.name] = MET if value >= requirement.at_least else NOT_MET
        else:
            results[requirement.name] = MET if value <= requirement.at_most else NOT_MET
    point.requirements = results
    point.verdict = NO if NOT_MET in results.values() else NOT_EVALUATED if NOT_EVALUATED in results.values() \
        else YES


def fly(scenario: Scenario, settings: dict | None = None, allow_scripts: bool = False,
        model_base_dir: str | None = None) -> tuple:
    """The case evaluator's flight (module docstring): (the ``ResultSet``,
    the Mission Sequence's ``CommandSummary`` or None, the outcomes, their
    units) of ``scenario`` flown as a plain run, with
    ``settings`` from ``engine.sweep_values`` (the density scale)."""
    from .monte_carlo import _fly, run_outcomes
    from .service import SimulationService

    settings = settings or {}
    scale = settings.get("density_scale")
    service = SimulationService(scenario, model_base_dir=model_base_dir, density_scale=scale is not None)
    service.build_summary_level = logging.DEBUG  # one build summary per point would fill the log
    if scale is not None:
        service.build(initialize=False)
        if service.density_scale is None:  # built with density_scale=True: never
            raise SweepError("the density scale was not built")
        service.density_scale.scale = float(scale)  # [-] built: validation asked for a spacecraft with drag
        service.initialize()
    result, summary = _fly(service, allow_scripts)
    values, units = run_outcomes(result, scenario.monte_carlo.outcomes)
    return result, summary, values, units


def _fly_point(job: tuple) -> dict:
    """A child process's work (module-level, so it pickles): fly one point
    and give what the parent keeps of it."""
    index, scenario, settings, allow_scripts, model_base_dir = job
    started = time.monotonic()
    try:
        result, _summary, values, units = fly(scenario, settings, allow_scripts, model_base_dir)
    except Exception as exc:  # noqa: BLE001 -- a point that fails is kept with its reason (decision PS-4)
        return {"index": index, "error": f"{type(exc).__name__}: {exc}", "seconds": time.monotonic() - started}
    return {"index": index, "outcomes": values, "units": units, "warnings": [str(w) for w in result.warnings],
            "seconds": time.monotonic() - started}


def check_folder(folder: Path, overwrite: bool) -> None:
    """A sweep writes into an empty or new folder, or over an earlier
    sweep with ``overwrite``; anything else is refused (SweepError)."""
    if not folder.exists():
        return
    if not folder.is_dir():
        raise SweepError(f"{folder} is not a folder")
    entries = list(folder.iterdir())
    if not entries:
        return
    if (folder / SWEEP_FILE).exists():
        if not overwrite:
            raise SweepError(f"{folder} holds an earlier sweep: give another folder, or overwrite it")
        others = [entry.name for entry in entries if entry.name != SWEEP_FILE]
        if others:
            raise SweepError(f"{folder} holds other files besides the earlier sweep ({', '.join(sorted(others)[:3])})"
                             ": give another folder")
        return
    raise SweepError(f"{folder} is not empty and holds no sweep: give an empty or new folder")


def _write(folder: Path, record: dict) -> None:
    """``sweep.json``, replaced in one step (a sweep that stops mid-write
    keeps the previous file)."""
    folder.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=folder, prefix=f".{SWEEP_FILE}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(record, stream, indent=1, allow_nan=False)
            stream.write("\n")
        os.replace(temporary, folder / SWEEP_FILE)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def _variables_record(config: SweepConfig) -> list[dict]:
    return [{"key": variable.key(), "value": variable.value, "target": variable.target,
             "title": SWEEPABLE_VALUES[variable.value].title, "unit": SWEEPABLE_VALUES[variable.value].unit}
            for variable in config.variables]


def _finite(values: dict) -> dict:
    """JSON has no NaN: an outcome that is not a number is left out."""
    return {key: float(value) for key, value in values.items() if isinstance(value, (int, float))
            and math.isfinite(value)}


@dataclasses.dataclass
class SweepRun:
    """What :func:`run_sweep` gives: the points and the folder they were kept in."""

    folder: Path
    points: list
    outcome_units: dict
    cancelled: bool

    def count(self, status: str) -> int:
        return sum(1 for point in self.points if point.status == status)

    def not_meeting(self) -> list:
        """The flown points that do not meet a requirement."""
        return [point for point in self.points if point.verdict == NO]


def run_sweep(scenario: Scenario, folder: str | Path, allow_scripts: bool = False, overwrite: bool = False,
              thread_count: int | None = None, scenario_file: dict | None = None, model_base_dir: str | None = None,
              on_point: Callable[[SweepPoint, int, int], None] | None = None,
              should_cancel: Callable[[], bool] | None = None) -> SweepRun:
    """Fly every point of ``scenario.sweep`` (module docstring) and keep
    them in ``folder``. ``thread_count`` overrides ``sweep.thread_count``
    for this sweep only; ``scenario_file`` is the provenance's record of
    the file (``output_provenance.scenario_file_record``). ``on_point(point,
    done, total)`` is called as each point ends; ``should_cancel()`` is
    asked while points fly. Raises :class:`SweepError` before any point
    flies when the sweep cannot start."""
    from .monte_carlo import _check_script_consent, MonteCarloError

    config = scenario.sweep
    if config is None:
        raise SweepError("the scenario has no sweep section: add one (sweep.variables) before running a sweep")
    try:
        scenario.validate()
        _check_script_consent(scenario, allow_scripts)
    except (ScenarioValidationError, MonteCarloError) as exc:
        raise SweepError(str(exc)) from exc
    folder = Path(folder)
    check_folder(folder, overwrite)
    processes = usable_thread_count(thread_count if thread_count is not None else config.thread_count)

    points = [SweepPoint(index, values) for index, values in enumerate(point_values(config))]
    jobs = []
    for point in points:
        try:
            flown, settings = point_scenario(scenario, _assignments(config, point.values))
        except (ScenarioValidationError, SweepValueError) as exc:
            point.status, point.reason = INVALID, str(exc)
            continue
        jobs.append((point.index, flown, settings, allow_scripts, model_base_dir))

    started_utc = datetime.now(UTC).isoformat(timespec="seconds")
    units: dict = {}
    record = _record(scenario, config, points, units, scenario_file, started_utc, processes, thread_count)
    _write(folder, record)
    done = sum(1 for point in points if point.status == INVALID)
    for point in points:
        if point.status == INVALID and on_point is not None:
            on_point(point, done, len(points))

    cancelled = False
    if jobs:
        cancelled = _fly_all(jobs, points, processes, scenario, config, units, folder, scenario_file, started_utc,
                             thread_count, done, on_point, should_cancel)
    for point in points:
        if point.status == PENDING:
            point.status, point.reason = CANCELLED, "the sweep was cancelled before this point flew"
    record = _record(scenario, config, points, units, scenario_file, started_utc, processes, thread_count,
                     finished=True, cancelled=cancelled)
    _write(folder, record)
    return SweepRun(folder, points, units, cancelled)


def _fly_all(jobs, points, processes, scenario, config, units, folder, scenario_file, started_utc, thread_count,
             done, on_point, should_cancel) -> bool:
    """Fly ``jobs`` in child processes; True when cancelled."""
    context = multiprocessing.get_context("spawn")
    executor = concurrent.futures.ProcessPoolExecutor(max_workers=processes, mp_context=context)
    futures = {executor.submit(_fly_point, job): job[0] for job in jobs}
    pending = set(futures)
    cancelled = False
    try:
        while pending:
            finished, pending = concurrent.futures.wait(pending, timeout=0.5,
                                                        return_when=concurrent.futures.FIRST_COMPLETED)
            for future in finished:
                point = points[futures[future]]
                _take(point, future, units, scenario)
                done += 1
                _write(folder, _record(scenario, config, points, units, scenario_file, started_utc, processes,
                                       thread_count))
                if on_point is not None:
                    on_point(point, done, len(points))
            if pending and should_cancel is not None and should_cancel():
                cancelled = True
                break
    except KeyboardInterrupt:
        cancelled = True
    finally:
        if cancelled:
            _stop(executor)
        else:
            executor.shutdown(wait=True)
    return cancelled


def _take(point: SweepPoint, future, units: dict, scenario: Scenario) -> None:
    try:
        flown = future.result()
    except Exception as exc:  # noqa: BLE001 -- a child that died (killed, out of memory) fails its point only
        point.status, point.reason = FAILED, f"the point's process ended: {type(exc).__name__}: {exc}"
        return
    point.seconds = float(flown.get("seconds", 0.0))
    if "error" in flown:
        point.status, point.reason = FAILED, flown["error"]
        return
    point.status = OK
    point.outcomes = _finite(flown["outcomes"])
    point.warnings = list(flown.get("warnings", []))
    units.update(flown.get("units", {}))
    judge(point, scenario.monte_carlo.requirements)


def _stop(executor) -> None:
    """End every child process now: a cancelled sweep keeps no process."""
    for future in list(getattr(executor, "_pending_work_items", {}).values()):
        future.future.cancel()
    processes = list((getattr(executor, "_processes", None) or {}).values())
    for process in processes:
        if process.is_alive():
            process.terminate()
    executor.shutdown(wait=False, cancel_futures=True)
    for process in processes:
        process.join(timeout=10)


def _record(scenario, config, points, units, scenario_file, started_utc, processes, thread_count,
            finished: bool = False, cancelled: bool = False) -> dict:
    """``sweep.json``'s content (module docstring)."""
    from .. import output_provenance

    provenance = dict(output_provenance.scenario_record(scenario), scenario_file="", scenario_file_sha256="",
                      scenario_file_migrations=[])
    provenance.update(scenario_file or {})
    provenance.update(sweep_started_utc=started_utc, processes=processes,
                      thread_count_override=thread_count, finished=finished, cancelled=cancelled)
    if finished:
        provenance["sweep_finished_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    return {"format": SWEEP_FORMAT, "format_version": SWEEP_FORMAT_VERSION,
            "scenario": scenario.to_dict(), "sweep": dataclasses.asdict(config),
            "variables": _variables_record(config),
            "requirements": [dataclasses.asdict(requirement) for requirement in scenario.monte_carlo.requirements],
            "outcome_units": dict(sorted(units.items())), "provenance": provenance,
            "points": [point.to_dict() for point in points]}


@dataclasses.dataclass
class SweepFile:
    """A sweep folder as read back (:func:`load`)."""

    folder: Path
    scenario: Scenario
    variables: list  # [{"key", "value", "target", "title", "unit"}]
    requirements: list  # [dict], as monte_carlo.requirements
    outcome_units: dict
    provenance: dict
    points: list  # [SweepPoint]


def load(folder: str | Path) -> SweepFile:
    """Read the sweep kept in ``folder`` (SweepError when it holds none, or
    one this version cannot read)."""
    folder = Path(folder)
    path = folder / SWEEP_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SweepError(f"{folder} holds no sweep ({SWEEP_FILE})") from exc
    except (OSError, ValueError) as exc:
        raise SweepError(f"{path} cannot be read: {exc}") from exc
    if not isinstance(data, dict) or data.get("format") != SWEEP_FORMAT:
        raise SweepError(f"{path} is not a sweep file")
    if data.get("format_version") != SWEEP_FORMAT_VERSION:
        raise SweepError(f"{path} is a sweep file of format version {data.get('format_version')!r}; this version "
                         f"reads version {SWEEP_FORMAT_VERSION}")
    try:
        scenario = Scenario.from_dict(data["scenario"])
        points = [SweepPoint(**point) for point in data["points"]]
        return SweepFile(folder, scenario, list(data["variables"]), list(data["requirements"]),
                         dict(data["outcome_units"]), dict(data["provenance"]), points)
    except (KeyError, TypeError, ScenarioValidationError) as exc:
        raise SweepError(f"{path} cannot be read: {exc}") from exc


def point_from_file(sweep: SweepFile, index: int) -> tuple:
    """(the scenario of point ``index``, its service settings): the point as
    it flew, to fly it again as an ordinary run (Open point, decision PS-5)."""
    if not 0 <= index < len(sweep.points):
        raise SweepError(f"the sweep has points 0 to {len(sweep.points) - 1}, not {index}")
    config = sweep.scenario.sweep
    if config is None:
        raise SweepError("the kept scenario has no sweep section")
    return point_scenario(sweep.scenario, _assignments(config, sweep.points[index].values))


def table_columns(variables: list, requirements: list, outcome_units: dict) -> list[tuple[str, str]]:
    """The columns of a sweep's points table, (key, header): the point, each
    variable and outcome with its unit, each requirement, then the point's
    status, verdict and reason."""
    columns = [("index", "point")]
    columns += [(f"value:{v['key']}", f"{v['key']} [{v['unit']}]") for v in variables]
    columns += [(f"outcome:{key}", f"{key} [{unit}]") for key, unit in sorted(outcome_units.items())]
    columns += [(f"requirement:{r['name'] if isinstance(r, dict) else r.name}",
                 r["name"] if isinstance(r, dict) else r.name) for r in requirements]
    return columns + [("status", "status"), ("verdict", "meets every requirement"), ("reason", "reason")]


def table_row(point: SweepPoint, columns: list) -> list[str]:
    """One point as text, in the order of ``columns`` (:func:`table_columns`)."""
    cells = []
    for key, _header in columns:
        kind, _, name = key.partition(":")
        if kind == "value":
            cells.append(f"{point.values[name]:.10g}")
        elif kind == "outcome":
            value = point.outcomes.get(name)
            cells.append("" if value is None else f"{value:.10g}")
        elif kind == "requirement":
            cells.append(point.requirements.get(name, ""))
        else:
            cells.append(str(getattr(point, key)))
    return cells


def write_csv(path: str | Path, variables: list, requirements: list, outcome_units: dict, points: list,
              provenance: dict) -> Path:
    """The points table as CSV at ``path``, with its provenance beside it as
    ``<path>.provenance.json`` (as a Monte Carlo batch's Runs table)."""
    import csv

    path = Path(path)
    columns = table_columns(variables, requirements, outcome_units)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([header for _key, header in columns])
        for point in points:
            writer.writerow(table_row(point, columns))
    beside = path.with_name(path.name + ".provenance.json")
    beside.write_text(json.dumps(provenance, indent=1) + "\n", encoding="utf-8")
    return path
