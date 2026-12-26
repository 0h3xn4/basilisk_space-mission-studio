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
"""Correlation with measured temperatures (thermal review R13, decisions
CR-01 to CR-07): read temperatures measured in a thermal vacuum test or in
flight telemetry, compare a solved case with them node by node, and fit
chosen parameters of the thermal model so the case comes closer.

The measured file is CSV (:func:`read_measurements`): a first column
``time_s`` (seconds from the start of the case's pass, as the plots show)
or ``time_utc`` (ISO 8601), then a column per node or thermal sensor (a
``sensors`` entry names the node it reads), in degC, or in K with a
``[K]`` header suffix. A blank cell is a missing sample.

The comparison (:func:`compare`) interpolates the case's temperature at
each measured time inside the case's pass, and gives per column the
mean, the standard deviation, the largest and the RMS of predicted less
measured, with their count. It leaves out, and says so, a column that
names no node or sensor and the samples outside the pass.

The fit (:func:`fit`) moves the chosen parameters (any path a case's
overrides take, ``parameters[<name>].value`` included) within their
bounds to bring the RMS of all the differences down. It is a bounded
Levenberg-Marquardt search (Marquardt, J. SIAM 11, 1963) with a
forward-difference Jacobian, each residual one solve of the case on the
prepared fluxes: nothing reruns in Basilisk. It proposes values; the
thermal model does not change (CR-05).
"""

from __future__ import annotations

import csv
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..schema.epochs import parse_epoch_utc
from . import sweeps

#: The headers the first column may have.
TIME_COLUMNS = ("time_s", "time_utc")
DEFAULT_MAX_SOLVES = 40
_KELVIN = 273.15  # [K] at 0 degC


class CorrelationError(ValueError):
    """A measured file that does not read, or a comparison or fit that
    cannot be made."""


@dataclass
class Measurements:
    """Measured temperatures: ``values_c`` (n, s) [degC] at ``time_s``
    (n,) [s from the start of the pass] or at ``time_utc`` (n,) texts,
    a column per name of ``names``; NaN where a sample is missing."""

    names: list
    values_c: np.ndarray
    time_s: np.ndarray | None = None
    time_utc: list | None = None
    source: str = ""

    def times_s(self, epoch_utc: str | None) -> np.ndarray:
        """The sample times [s] from ``epoch_utc`` (the case's pass start)."""
        if self.time_s is not None:
            return self.time_s
        if not epoch_utc:
            raise CorrelationError("the measured times are UTC, but the case has no epoch to count from")
        start = parse_epoch_utc(epoch_utc)
        return np.array([(parse_epoch_utc(text) - start).total_seconds() for text in self.time_utc])


def _number(text: str, where: str) -> float:
    text = text.strip()
    if text == "" or text.lower() == "nan":
        return math.nan
    try:
        value = float(text)
    except ValueError:
        raise CorrelationError(f"{where}: {text!r} is not a number") from None
    if not math.isfinite(value):
        raise CorrelationError(f"{where}: {text!r} is not a finite number")
    return value


def _column(header: str) -> tuple[str, bool]:
    """A header's name and whether it is in kelvin (``name [K]``)."""
    name = header.strip()
    for suffix, kelvin in (("[K]", True), ("[degC]", False), ("[°C]", False)):
        if name.endswith(suffix):
            return name[: -len(suffix)].strip(), kelvin
    return name, False


def read_measurements(path) -> Measurements:
    """The measured temperatures of CSV file ``path`` (module docstring).
    Lines starting with ``#`` are comments."""
    path = Path(path)
    try:
        lines = [line for line in path.read_text(encoding="utf-8-sig").splitlines()
                 if line.strip() and not line.lstrip().startswith("#")]
    except (OSError, UnicodeDecodeError) as exc:
        raise CorrelationError(f"{path.name}: cannot be read ({exc})") from None
    rows = list(csv.reader(lines))
    if len(rows) < 2:
        raise CorrelationError(f"{path.name}: needs a header and at least one row of samples")
    header = [h.strip() for h in rows[0]]
    kind = header[0].lower()
    if kind not in TIME_COLUMNS:
        raise CorrelationError(f"{path.name}: the first column must be time_s or time_utc, not {header[0]!r}")
    columns = [_column(h) for h in header[1:]]
    names = [name for name, _kelvin in columns]
    if not names or any(not name for name in names):
        raise CorrelationError(f"{path.name}: give a name to every temperature column")
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise CorrelationError(f"{path.name}: columns {twice} appear more than once")
    times, values = [], []
    for k, row in enumerate(rows[1:], start=2):
        if len(row) != len(header):
            raise CorrelationError(f"{path.name}, line {k}: {len(row)} cells, the header has {len(header)}")
        times.append(row[0].strip())
        values.append([_number(cell, f"{path.name}, line {k}, {names[j]}") + (-_KELVIN if columns[j][1] else 0.0)
                       for j, cell in enumerate(row[1:])])
    values_c = np.array(values, dtype=float)
    if kind == "time_s":
        time_s = np.array([_number(t, f"{path.name}, time_s") for t in times])
        if np.isnan(time_s).any() or (np.diff(time_s) <= 0.0).any():
            raise CorrelationError(f"{path.name}: time_s must be given on every row and increase")
        return Measurements(names, values_c, time_s=time_s, source=path.name)
    for text in times:
        try:
            parse_epoch_utc(text)
        except ValueError as exc:
            raise CorrelationError(f"{path.name}: time_utc {text!r} does not read ({exc})") from None
    return Measurements(names, values_c, time_utc=times, source=path.name)


@dataclass
class SeriesComparison:
    """One measured column against the node it reads: the differences
    predicted less measured [K] over ``count`` samples."""

    name: str
    node: str
    count: int
    mean_k: float
    std_k: float
    max_abs_k: float
    rms_k: float


@dataclass
class Comparison:
    """A case against the measurements: a row per compared column, the
    RMS of every difference, and what was left out."""

    case: str
    rows: list
    rms_k: float
    count: int
    left_out: list = field(default_factory=list)
    residuals_k: np.ndarray = field(default_factory=lambda: np.zeros(0), repr=False)

    def outside(self, limit_k: float) -> list[str]:
        """The columns whose largest difference passes ``limit_k`` [K]."""
        return [row.name for row in self.rows if row.max_abs_k > limit_k]


def node_for(name: str, thermal) -> str | None:
    """The node a measured column reads: a node of that name, else the
    node of the thermal sensor of that name (R14)."""
    if any(node.name == name for node in thermal.nodes):
        return name
    return next((s.node for s in getattr(thermal, "sensors", []) or [] if s.name == name), None)


def compare(case, measurements: Measurements, thermal) -> Comparison:
    """``case`` (a ``results.CaseResult``) against ``measurements``
    (module docstring); ``thermal`` is the case's section (its nodes and
    sensors)."""
    epoch = (getattr(case, "flight", None) or {}).get("epoch_utc")
    times = measurements.times_s(epoch)
    span = (float(case.time_s[0]), float(case.time_s[-1]))
    inside = (times >= span[0]) & (times <= span[1])
    rows, left_out, residuals = [], [], []
    if (~inside).any():
        left_out.append(f"{int((~inside).sum())} of {len(times)} sample times are outside the case's pass "
                        f"({span[0]:g} to {span[1]:g} s)")
    for j, name in enumerate(measurements.names):
        node = node_for(name, thermal)
        if node is None:
            left_out.append(f"{name}: no node or thermal sensor of that name")
            continue
        measured = measurements.values_c[:, j]
        use = inside & np.isfinite(measured)
        if not use.any():
            left_out.append(f"{name}: no sample inside the case's pass")
            continue
        predicted = np.interp(times[use], np.asarray(case.time_s, float), np.asarray(case.temperature_c(node), float))
        diff = predicted - measured[use]
        residuals.append(diff)
        rows.append(SeriesComparison(name, node, int(use.sum()), float(np.mean(diff)), float(np.std(diff)),
                                     float(np.max(np.abs(diff))), float(np.sqrt(np.mean(diff ** 2)))))
    if not rows:
        raise CorrelationError("no measured column could be compared: " + "; ".join(left_out))
    every = np.concatenate(residuals)
    return Comparison(case.name, rows, float(np.sqrt(np.mean(every ** 2))), int(every.size), left_out, every)


@dataclass
class FitParameter:
    """A parameter the fit moves, by path, within ``low`` .. ``high``."""

    path: str
    low: float
    high: float


@dataclass
class Fit:
    """A fit's proposal: the values found, the comparison before and after,
    and every solve ``(values, rms [K])``."""

    case: str
    parameters: list
    start: list
    values: list
    before: Comparison
    after: Comparison
    converged: bool
    solves: list = field(default_factory=list)

    def overrides(self) -> dict:
        """The values found as a case's overrides."""
        return {p.path: v for p, v in zip(self.parameters, self.values)}


def _check(parameters: list) -> None:
    if not parameters:
        raise CorrelationError("give at least one parameter to fit")
    paths = [p.path for p in parameters]
    if len(set(paths)) != len(paths):
        raise CorrelationError("a parameter is given twice")
    for p in parameters:
        if not (math.isfinite(p.low) and math.isfinite(p.high) and p.low < p.high):
            raise CorrelationError(f"{p.path}: the lowest value must be below the highest")


def fit(prepared, case, measurements: Measurements, parameters: list, max_solves: int = DEFAULT_MAX_SOLVES,
        progress: Callable[[str], None] | None = None) -> Fit:
    """Fit ``parameters`` (:class:`FitParameter`) so ``case`` (a
    ``ThermalCaseConfig``) comes closest to ``measurements`` (module
    docstring). Starts from the model's values, clipped to the bounds."""
    _check(parameters)
    resolved = sweeps._resolved(prepared, case)
    low = np.array([p.low for p in parameters], float)
    high = np.array([p.high for p in parameters], float)
    start = np.clip([sweeps.current_value(resolved, p.path, prepared.spacecraft) for p in parameters], low, high)
    solves: list = []
    cache: dict = {}

    def residuals(values: np.ndarray) -> tuple[np.ndarray, Comparison]:
        key = tuple(float(v) for v in values)
        if key not in cache:
            if len(solves) >= max_solves:
                raise _Budget
            if progress is not None:
                progress(f"solve {len(solves) + 1} of at most {max_solves}: "
                         + ", ".join(f"{p.path} = {v:.4g}" for p, v in zip(parameters, key)))
            solved = sweeps._solve(prepared, case, {p.path: v for p, v in zip(parameters, key)})
            found = compare(solved, measurements, resolved)
            cache[key] = (found.residuals_k, found)
            solves.append((list(key), found.rms_k))
        return cache[key]

    r, before = residuals(start)
    best, best_r, best_cmp = start, r, before
    damping, converged = 1.0e-2, False
    width = high - low
    try:
        while True:
            jacobian = np.empty((best_r.size, len(parameters)))
            for i in range(len(parameters)):
                step = 0.01 * width[i] * (1.0 if best[i] + 0.01 * width[i] <= high[i] else -1.0)
                moved = best.copy()
                moved[i] += step
                moved_r, _ = residuals(moved)
                if moved_r.size != best_r.size:
                    raise CorrelationError("the samples compared change with the parameters; check the time span")
                jacobian[:, i] = (moved_r - best_r) / step
            normal = jacobian.T @ jacobian
            gradient = jacobian.T @ best_r
            if not np.any(normal):
                converged = True  # no parameter moves a compared temperature
                break
            while True:
                lhs = normal + damping * np.diag(np.maximum(np.diag(normal), 1.0e-12))
                trial = np.clip(best - np.linalg.solve(lhs, gradient), low, high)
                if np.all(np.abs(trial - best) <= 1.0e-6 * width):
                    converged = True
                    break
                trial_r, trial_cmp = residuals(trial)
                if trial_cmp.rms_k < best_cmp.rms_k:
                    gain = (best_cmp.rms_k - trial_cmp.rms_k) / max(best_cmp.rms_k, 1.0e-12)
                    best, best_r, best_cmp = trial, trial_r, trial_cmp
                    damping = max(damping / 3.0, 1.0e-6)
                    converged = gain < 1.0e-3
                    break
                damping *= 4.0
                if damping > 1.0e6:
                    converged = True  # no step lowers the RMS: a minimum within the bounds
                    break
            if converged:
                break
    except _Budget:
        converged = False
    return Fit(case.name, list(parameters), [float(v) for v in start], [float(v) for v in best], before, best_cmp,
               converged, solves)


class _Budget(Exception):
    """The fit used its solves."""
