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
"""Requirement criteria for SIL runs (FSW review slice SW-11): the
series a SIL run is judged on, and the verdict of each criterion of the
scenario's ``firmware.sil`` entry for the spacecraft.

The series share the program's step times. The pointing and rate error
come from the guidance message of the run flown (``sil.guidance``);
the wheel speeds and the commanded torque are the run's own records,
interpolated to those times. The criteria use the metric library of the
wheel bench (``fil.metrics``), as the design's section 9 asks.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..schema.firmware import SilSetup
from .bench import WheelLimits
from .cases import ERROR, FAILED, PASSED, CriterionResult, judge
from .plants.wheel_drive import DriveParameters


@dataclass
class SilVerdict:
    """The criteria of one SIL run and their verdicts; ``error`` when the
    run gave no series to judge."""

    checks: SilSetup
    criteria: list[CriterionResult] = field(default_factory=list)
    error: str | None = None

    @property
    def verdict(self) -> str:
        if self.error is not None:
            return ERROR
        return PASSED if self.criteria and all(c.verdict == PASSED for c in self.criteria) else FAILED

    def rows(self) -> list[dict]:
        """Each criterion as a row of the SIL report (``sil_report.json``)."""
        rows = []
        for result in self.criteria:
            c = result.criterion
            rows.append({"metric": c.metric, "signal": c.signal, "comparator": c.comparator, "limit": result.limit,
                         "unit": c.unit, "window": c.window, "value": result.value, "margin": result.margin,
                         "at_s": result.metric.time_s if result.metric is not None else None,
                         "verdict": result.verdict, "note": result.note})
        return rows


def _interp(t_s: np.ndarray, series, columns: slice | None = None) -> np.ndarray | None:
    """``series`` (an engine TimeSeries) at the times ``t_s``, each column."""
    if series is None or not len(series.time_s):
        return None
    data = np.asarray(series.data, dtype=float)
    data = data if columns is None else data[:, columns]
    return np.column_stack([np.interp(t_s, series.time_s, data[:, k]) for k in range(data.shape[1])])


def _wheels(scenario, spacecraft: str) -> list:
    craft = next((sc for sc in scenario.spacecraft if sc.name == spacecraft), None)
    return [] if craft is None else [a for a in craft.actuators if a.kind == "reaction_wheel"]


def _wheel_series(out: dict, t_s: np.ndarray, result, scenario, spacecraft: str) -> None:
    speeds = _interp(t_s, result.series.get(f"{spacecraft}.rw_speeds"))
    wheels = _wheels(scenario, spacecraft)
    if speeds is None or not wheels or speeds.shape[1] < len(wheels):
        return
    from .cases import wheel_limits

    speeds = speeds[:, :len(wheels)]
    limits = [wheel_limits(w) for w in wheels]
    out["wheel_speed_rad_s"] = np.max(np.abs(speeds), axis=1)
    if all(math.isfinite(lim.speed_max_rad_s) for lim in limits):
        out["wheel_speed_fraction"] = np.max(np.abs(speeds) / np.array([lim.speed_max_rad_s for lim in limits]),
                                             axis=1)
    axes = np.array([np.asarray(w.params["gsHat_B"], dtype=float) / np.linalg.norm(w.params["gsHat_B"])
                     for w in wheels])  # (n, 3)
    momentum = (speeds * np.array([lim.inertia_kg_m2 for lim in limits])) @ axes  # (steps, 3) [N*m*s]
    out["wheel_momentum_Nms"] = np.linalg.norm(momentum, axis=1)


def series(result, report, scenario, spacecraft: str) -> dict[str, np.ndarray] | None:
    """The series of :data:`schema.firmware.SIL_SIGNALS` that the SIL run
    gives (``result`` an engine ResultSet, ``report`` its SilReport), with
    ``time_s``; None when the run had no guidance message (no step times
    to judge on)."""
    guidance = getattr(report, "guidance", None) or {}
    if not len(guidance.get("time_s", ())):
        return None
    t_s = np.asarray(guidance["time_s"], dtype=float)
    out = {"time_s": t_s,
           "pointing_error_deg": np.degrees(4.0 * np.arctan(np.linalg.norm(guidance["sigma_BR"], axis=1))),
           "rate_error_deg_s": np.degrees(np.linalg.norm(guidance["omega_BR_B"], axis=1))}
    if result is not None:
        torque = _interp(t_s, result.series.get(f"{spacecraft}.control_torque"))
        if torque is not None:
            out["control_torque_Nm"] = np.linalg.norm(torque, axis=1)
        _wheel_series(out, t_s, result, scenario, spacecraft)
    return out


_NO_WHEEL = WheelLimits(0.0, math.inf, math.inf)


def judge_run(scenario, spacecraft: str, result, report) -> SilVerdict | None:
    """The verdict of the scenario's SIL criteria for ``spacecraft`` on the
    run (``result`` and ``report``); None when the scenario has none for it."""
    section = getattr(scenario, "firmware", None)
    checks = section.sil_setup(spacecraft) if section is not None else None
    if checks is None or not checks.criteria:
        return None
    data = series(result, report, scenario, spacecraft)
    if data is None:
        return SilVerdict(checks, error="the run has no guidance message (sigma_BR, omega_BR_B): "
                                        "there is no pointing error to judge")
    return SilVerdict(checks, [judge(c, data, _NO_WHEEL, DriveParameters()) for c in checks.criteria])


def apply(report, scenario, result) -> SilVerdict | None:
    """Judges the run and writes the verdicts into ``report`` (a
    :class:`..sil.report.SilReport`); None without criteria."""
    verdict = judge_run(scenario, report.spacecraft, result, report)
    if verdict is not None:
        report.criteria = {"requirement": verdict.checks.requirement, "verdict": verdict.verdict,
                           "error": verdict.error or "", "rows": verdict.rows()}
    return verdict
