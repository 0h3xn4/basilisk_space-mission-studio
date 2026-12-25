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
"""Solve for values that meet goals (UXR-S6, decisions TG-1 to TG-8): the
values of a scenario's ``solve`` section that put each goal's quantity,
right after its labelled command, within its tolerance of its target.

**A try.** The scenario with the values written in
(``engine.sweep_values.point_scenario``, the sweep's case evaluator) is
flown as a whole run, exactly as ``spacemissionstudio run`` flies it, in a
child process. The Mission Sequence keeps each labelled command's exact
state (``engine.results.CommandState``) and the goals are read from it
(``engine.command_outcomes``). There is no restoring of a simulation's
state part way: every try flies from the start (decision TG-3).

**The method** (:func:`newton`, decision TG-4): a damped Newton step on the
misses scaled by their tolerances. The first Jacobian, and any after a
step that fails, is measured by forward differences (one run per
variable, in parallel); after a step that is taken it is updated by
Broyden's rule, so a try usually costs one run. A step is cut to each
variable's ``max_step`` (keeping its direction) and kept inside its
limits, then halved up to three times until the largest scaled miss
falls. With more goals than variables it is a least-squares step, with
fewer the smallest step that meets them.

**What it gives.** The values found and every try, and nothing is
written: applying the values is a separate step (:func:`applied`) that a
person takes (decision TG-5).
"""

from __future__ import annotations

import concurrent.futures
import copy
import math
import multiprocessing
import time
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from ..schema.scenario import Scenario, ScenarioValidationError, usable_thread_count
from ..schema.solve import SolveConfig
from ..schema.sweep import SWEEPABLE_VALUES
from .command_outcomes import GOAL_QUANTITIES, difference, quantity
from .sweep_values import SweepValueError, point_scenario, read, write

#: How a solve ended.
MET = "met"  # every goal within its tolerance
NOT_MET = "not met"  # stopped without meeting them: the reason says why
CANCELLED = "cancelled"

#: Halvings of a step before it counts as failed.
_HALVINGS = 3
#: The perturbation of a variable without its own, relative to its size (at least one unit).
_RELATIVE_PERTURBATION = 1e-5


class SolveError(Exception):
    """The solve cannot start: the message says why."""


class _Cancelled(Exception):
    pass


@dataclass
class SolveTry:
    """One run of the solve: the values flown and what the goals came out as."""

    number: int  # 1, 2, ... in the order flown
    kind: str  # "start", "step", "halved step" or "measure" (a forward-difference run)
    values: dict[str, float]  # {variable key: value}
    achieved: dict[str, float] = field(default_factory=dict)  # {goal key: value}; empty when the run failed
    worst: float = math.inf  # the largest miss in tolerances (1 or less: every goal met)
    error: str = ""  # why the run failed, when it did


@dataclass
class SolveResult:
    """What :func:`solve` gives."""

    status: str  # MET, NOT_MET or CANCELLED
    reason: str  # what happened, in a sentence
    start: dict[str, float]  # {variable key: value} the scenario had
    values: dict[str, float]  # {variable key: value} of the best try
    achieved: dict[str, float]  # {goal key: value} of the best try
    worst: float  # its largest miss in tolerances
    tries: list[SolveTry]
    iterations: int  # Newton steps taken
    seconds: float = 0.0


# -- the method -------------------------------------------------------------------------------------------------


@dataclass
class _Point:
    x: np.ndarray
    w: np.ndarray  # misses in tolerances


def _worst(w: np.ndarray | None) -> float:
    return math.inf if w is None else float(np.max(np.abs(w)))


def newton(evaluate: Callable[[list[np.ndarray], list[str]], list[tuple[np.ndarray | None, str]]],
           x0, lower, upper, perturbation, max_step, max_iterations: int) -> tuple[str, str, np.ndarray, int]:
    """The method (module docstring) on ``evaluate(points, kinds)``, which
    gives (the misses in tolerances, or None and the reason) for each point.
    Returns (status, reason, the best x, Newton steps taken). Raises
    ``_Cancelled`` when ``evaluate`` does."""
    lower, upper = np.asarray(lower, float), np.asarray(upper, float)
    perturbation, max_step = np.asarray(perturbation, float), np.asarray(max_step, float)
    x = np.clip(np.asarray(x0, float), lower, upper)
    (w, error), = evaluate([x], ["start"])
    if w is None:
        return NOT_MET, f"the starting values do not fly: {error}", x, 0
    best = _Point(x, w)
    jacobian: np.ndarray | None = None
    for iteration in range(1, max_iterations + 1):
        if _worst(best.w) <= 1.0:
            return MET, f"every goal is met after {iteration - 1} step(s)", best.x, iteration - 1
        measured = jacobian is None
        if jacobian is None:
            jacobian, why = _measure(evaluate, best, lower, upper, perturbation)
            if jacobian is None:
                return NOT_MET, why, best.x, iteration - 1
        step = np.linalg.lstsq(jacobian, -best.w, rcond=None)[0]
        if not np.any(step):
            return NOT_MET, "no variable changes a goal that is missed: check the goals' commands and quantities", \
                best.x, iteration - 1
        scale = min([1.0] + [float(max_step[j] / abs(step[j])) for j in range(len(step))
                             if step[j] != 0.0 and math.isfinite(max_step[j])])
        step *= scale
        taken = None
        for halving in range(_HALVINGS + 1):
            x_new = np.clip(best.x + step / 2 ** halving, lower, upper)
            if np.array_equal(x_new, best.x):
                break
            (w_new, _error), = evaluate([x_new], ["step" if halving == 0 else "halved step"])
            if w_new is not None and float(np.linalg.norm(w_new)) < float(np.linalg.norm(best.w)):
                taken = _Point(x_new, w_new)
                break
        if taken is None:
            if measured:
                at_limit = [j for j in range(len(step)) if (step[j] > 0 and best.x[j] >= upper[j])
                            or (step[j] < 0 and best.x[j] <= lower[j])]
                why = ("a variable is at its limit and the goals need it past" if at_limit else
                       "no step lowers the miss: the goals may not be reachable from here, or a perturbation "
                       "is too small to measure")
                return NOT_MET, why, best.x, iteration - 1
            jacobian = None  # measure again before giving up
            continue
        s = taken.x - best.x
        y = taken.w - best.w
        jacobian = jacobian + np.outer(y - jacobian @ s, s) / float(s @ s)  # Broyden's rule
        best = taken
    if _worst(best.w) <= 1.0:
        return MET, f"every goal is met after {max_iterations} step(s)", best.x, max_iterations
    return NOT_MET, f"the goals are not met after {max_iterations} step(s) (solve.max_iterations)", best.x, \
        max_iterations


def _measure(evaluate, at: _Point, lower, upper, perturbation) -> tuple[np.ndarray | None, str]:
    """The Jacobian at ``at`` by forward differences (backward at an upper limit)."""
    signs = np.where(at.x + perturbation <= upper, 1.0, -1.0)
    points = []
    for j in range(len(at.x)):
        x = at.x.copy()
        x[j] += signs[j] * perturbation[j]
        points.append(np.clip(x, lower, upper))
    flown = evaluate(points, ["measure"] * len(points))
    columns = []
    for j, (w, error) in enumerate(flown):
        if w is None:
            return None, f"a run that measures how the goals change failed: {error}"
        h = points[j][j] - at.x[j]
        if h == 0.0:
            return None, "a variable's limits leave no room to measure how the goals change"
        columns.append((w - at.w) / h)
    return np.column_stack(columns), ""


# -- the scenario ------------------------------------------------------------------------------------------------


def _perturbation(variable, start: float) -> float:
    if variable.perturbation is not None:
        return float(variable.perturbation)
    return _RELATIVE_PERTURBATION * max(abs(start), 1.0)


def start_values(scenario: Scenario, config: SolveConfig) -> dict[str, float]:
    """``{variable key: value}`` the scenario has now: where the solve starts."""
    return {variable.key(): read(scenario, variable.value, variable.target) for variable in config.variables}


def applied(scenario: Scenario, values: dict[str, float]) -> Scenario:
    """A copy of ``scenario`` with the solved ``values`` written in (the
    solve section kept), validated: what Apply saves (decision TG-5)."""
    config = scenario.solve
    if config is None:
        raise SolveError("the scenario has no solve section")
    out = copy.deepcopy(scenario)
    for variable in config.variables:
        write(out, variable.value, variable.target, float(values[variable.key()]), {})
    out.validate()
    return out


def fly_try(job: tuple) -> dict:
    """A child process's work (module-level, so it pickles): fly one try
    and give each goal's value, or the reason it failed."""
    scenario, settings, goals, allow_scripts, model_base_dir = job
    from .sweep import fly

    started = time.monotonic()
    try:
        _result, summary, _values, _units = fly(scenario, settings, allow_scripts, model_base_dir)
        return {"achieved": goal_values(scenario, summary, goals), "seconds": time.monotonic() - started}
    except Exception as exc:  # noqa: BLE001 -- a try that fails is kept with its reason
        return {"error": f"{type(exc).__name__}: {exc}", "seconds": time.monotonic() - started}


def goal_values(scenario: Scenario, summary, goals: list) -> dict[str, float]:
    """``{goal key: value}`` from a flown Mission Sequence's command states."""
    from .orbit_conversion import central_body_mu
    from .. import constants

    body = scenario.gravity.central_body
    mu = central_body_mu(body)  # [m^3/s^2] Basilisk's, as the run's
    radius_km = constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM.get(body, math.nan)  # [km]
    states = {} if summary is None else summary.command_states
    out = {}
    for goal in goals:
        state = states.get(goal.command)
        if state is None:
            raise SolveError(f"command {goal.command!r} did not run (a branch or loop left it out)")
        out[goal.key()] = quantity(goal.quantity, state.position_m[goal.spacecraft],
                                   state.velocity_m_s[goal.spacecraft], mu, radius_km * 1e3)
    return out


class _Evaluator:
    """The ``evaluate`` of :func:`newton` for one solve: flies each point as
    a run in ``executor``, keeps every try in ``tries`` and returns each
    point's misses in tolerances (or None and why)."""

    def __init__(self, scenario: Scenario, config, executor, run_options: tuple,
                 on_try: Callable[[SolveTry], None] | None, should_cancel: Callable[[], bool] | None) -> None:
        self.scenario, self.config, self.executor = scenario, config, executor
        self.allow_scripts, self.model_base_dir = run_options
        self.on_try, self.should_cancel = on_try, should_cancel
        self.keys = [variable.key() for variable in config.variables]
        self.tolerances = np.array([goal.tolerance for goal in config.goals], float)
        self.tries: list[SolveTry] = []

    def __call__(self, points: list[np.ndarray], kinds: list[str]) -> list[tuple[np.ndarray | None, str]]:
        attempts = [SolveTry(len(self.tries) + k + 1, kinds[k], dict(zip(self.keys, (float(v) for v in x))))
                    for k, x in enumerate(points)]
        self.tries.extend(attempts)
        self._wait(self._submit(points, attempts))
        out = []
        for attempt in attempts:
            out.append(self._score(attempt))
            if self.on_try is not None:
                self.on_try(attempt)
        self._check_cancel()
        return out

    def _submit(self, points: list[np.ndarray], attempts: list[SolveTry]) -> dict:
        """Start a run for each point whose scenario is valid; the others
        fail their try at once."""
        jobs: dict = {}
        for x, attempt in zip(points, attempts):
            try:
                flown, settings = point_scenario(self.scenario, list(zip(self.config.variables, x)))
            except (ScenarioValidationError, SweepValueError) as exc:
                attempt.error = str(exc)
                continue
            flown.solve = None
            job = (flown, settings, self.config.goals, self.allow_scripts, self.model_base_dir)
            jobs[self.executor.submit(fly_try, job)] = attempt
        return jobs

    def _wait(self, jobs: dict) -> None:
        """Wait for the runs, writing each result or error into its try."""
        pending = set(jobs)
        while pending:
            finished, pending = concurrent.futures.wait(pending, timeout=0.5,
                                                        return_when=concurrent.futures.FIRST_COMPLETED)
            for future in finished:
                try:
                    flown = future.result()
                except Exception as exc:  # noqa: BLE001 -- a child that died fails its try only
                    flown = {"error": f"the run's process ended: {type(exc).__name__}: {exc}"}
                if "error" in flown:
                    jobs[future].error = flown["error"]
                else:
                    jobs[future].achieved = flown["achieved"]
            if pending:
                self._check_cancel()

    def _score(self, attempt: SolveTry) -> tuple[np.ndarray | None, str]:
        """``attempt``'s misses in tolerances, and its worst; or None and why."""
        if attempt.error:
            return None, attempt.error
        misses = np.array([difference(goal.quantity, attempt.achieved[goal.key()], goal.target)
                           for goal in self.config.goals]) / self.tolerances
        if not np.all(np.isfinite(misses)):
            attempt.worst = math.inf
            return None, "a goal's value is not a number"
        attempt.worst = _worst(misses)
        return misses, ""

    def _check_cancel(self) -> None:
        if self.should_cancel is not None and self.should_cancel():
            raise _Cancelled


def solve(scenario: Scenario, allow_scripts: bool = False, thread_count: int | None = None,
          model_base_dir: str | None = None, on_try: Callable[[SolveTry], None] | None = None,
          should_cancel: Callable[[], bool] | None = None) -> SolveResult:
    """Solve ``scenario.solve`` (module docstring). ``thread_count``
    overrides ``solve.thread_count``; ``on_try(attempt)`` is called as each
    run ends; ``should_cancel()`` is asked while runs fly. Raises
    :class:`SolveError` before any run flies when the solve cannot start."""
    from .monte_carlo import MonteCarloError, _check_script_consent

    config = scenario.solve
    if config is None:
        raise SolveError("the scenario has no solve section: add one (solve.variables and solve.goals) first")
    try:
        scenario.validate()
        _check_script_consent(scenario, allow_scripts)
        start = start_values(scenario, config)
    except (ScenarioValidationError, MonteCarloError, SweepValueError) as exc:
        raise SolveError(str(exc)) from exc
    started = time.monotonic()
    keys = [variable.key() for variable in config.variables]
    processes = usable_thread_count(thread_count if thread_count is not None else config.thread_count)
    context = multiprocessing.get_context("spawn")
    executor = concurrent.futures.ProcessPoolExecutor(max_workers=processes, mp_context=context)

    evaluate = _Evaluator(scenario, config, executor, (allow_scripts, model_base_dir), on_try, should_cancel)
    tries = evaluate.tries
    x0 = [start[key] for key in keys]
    limits = [variable.limits() for variable in config.variables]
    perturbations = [_perturbation(variable, start[variable.key()]) for variable in config.variables]
    steps = [math.inf if variable.max_step is None else float(variable.max_step) for variable in config.variables]
    try:
        status, reason, _best, iterations = newton(evaluate, x0, [low for low, _ in limits],
                                                   [high for _, high in limits], perturbations, steps,
                                                   config.max_iterations)
    except _Cancelled:
        status, reason, iterations = CANCELLED, "the solve was cancelled", 0
        _stop(executor)
    except KeyboardInterrupt:
        status, reason, iterations = CANCELLED, "the solve was interrupted", 0
        _stop(executor)
    else:
        executor.shutdown(wait=True)
    flown_tries = [attempt for attempt in tries if attempt.achieved]
    best = min(flown_tries, key=lambda attempt: attempt.worst) if flown_tries else None
    return SolveResult(status, reason, start, dict(best.values) if best else dict(start),
                       dict(best.achieved) if best else {}, best.worst if best else math.inf, tries,
                       iterations, time.monotonic() - started)


def _stop(executor) -> None:
    from .sweep import _stop as stop_sweep

    stop_sweep(executor)


def value_unit(key: str) -> str:
    """The unit of a variable key (``"maneuver.delta_v_x_m_s@TOI"``)."""
    return SWEEPABLE_VALUES[key.split("@", 1)[0]].unit


def goal_unit(key: str) -> str:
    """The unit of a goal key (``"radius_km@sat-1@coast"``)."""
    return GOAL_QUANTITIES[key.split("@", 1)[0]].unit
