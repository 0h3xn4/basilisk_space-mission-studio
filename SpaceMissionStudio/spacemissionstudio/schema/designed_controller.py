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
"""A user's own attitude controller, designed in a table without code
(decision CTL-7): the chain module ``designedController`` of
``flight_software.chain`` has one in its ``design``.

With e the rotation vector from the reference to the body [rad], w the rate
error [rad/s] and q the integral of e [rad s], the law is

    u = -(Kp e + Kd w + Ki q + C x + D [e, w]),   x := A x + B [e, w]

then the filters, the feedforward and the limit about each axis. ``law`` says
which of the gains the user gives: per axis (``axes``), as a matrix from a
design tool such as an LQR (``matrix``), or as a state space (``states``).
``fsw_export/app_modules/designedController.c`` runs it; ``engine.designed_controller``
makes its table and its frequency response.

Pure data, no Basilisk import.
"""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field

from .base import ScenarioValidationError

LAWS = ("axes", "matrix", "states")
FILTER_KINDS = ("low_pass", "low_pass_2", "notch", "lead_lag")
MAX_FILTERS, MAX_STATES = 8, 24
AXES = "xyz"


@dataclass
class TorqueFilterConfig:
    """One filter on the torque command. ``frequency_hz`` is the corner of a
    low-pass filter, the middle of a notch, and the zero of a lead-lag."""

    kind: str  # low_pass (first order), low_pass_2 (second order), notch or lead_lag
    frequency_hz: float  # [Hz] its frequency
    axes: str = "xyz"  # the body axes that it filters
    damping: float = 0.7071  # [-] of a second-order low-pass filter; half the width of a notch over its frequency
    depth: float = 0.1  # [-] the gain at the middle of a notch
    pole_hz: float | None = None  # [Hz] the pole of a lead-lag filter: above its zero it leads, below it lags

    def validate(self, where: str) -> None:
        if self.kind not in FILTER_KINDS:
            _refuse(where, f"kind {self.kind!r} must be one of {FILTER_KINDS}")
        _above(where, "frequency_hz", self.frequency_hz, "Hz")
        if not self.axes or any(self.axes.count(axis) != 1 for axis in self.axes) or set(self.axes) - set(AXES):
            _refuse(where, f"axes {self.axes!r} must be one or more of x, y and z, each once")
        _above(where, "damping", self.damping)
        if not _finite(self.depth) or not 0.0 <= self.depth < 1.0:
            _refuse(where, "depth must be 0 or more and less than 1")
        if self.kind == "lead_lag":
            _above(where, "pole_hz", self.pole_hz, "Hz")
            if self.pole_hz == self.frequency_hz:
                _refuse(where, "pole_hz and frequency_hz are the same: the filter would do nothing")


@dataclass
class StateSpaceConfig:
    """The matrices of a controller with states, each a list of rows. The
    inputs are the three angles [rad], then the three rates [rad/s]; the
    torque is minus the output [N*m]."""

    a: list = field(default_factory=list)  # n rows of n numbers
    b: list = field(default_factory=list)  # n rows of 6 numbers
    c: list = field(default_factory=list)  # 3 rows of n numbers
    d: list = field(default_factory=list)  # 3 rows of 6 numbers; empty: zero
    sample_time_s: float = 0.0  # [s] the step that the matrices are for; 0: they are continuous

    def validate(self, where: str) -> None:
        count = len(self.a)
        if not 1 <= count <= MAX_STATES:
            _refuse(where, f"a needs 1 to {MAX_STATES} rows, one for each state")
        _matrix(where, "a", self.a, count, (count,))
        _matrix(where, "b", self.b, count, (6,))
        _matrix(where, "c", self.c, 3, (count,))
        if self.d:
            _matrix(where, "d", self.d, 3, (6,))
        if not _finite(self.sample_time_s) or self.sample_time_s < 0.0:
            _refuse(where, "sample_time_s must be 0 s (continuous matrices) or more")


@dataclass
class DesignedControllerConfig:
    """The table (module docstring). Lists of three are per body axis."""

    law: str = "axes"  # axes (gains per axis), matrix (a gain matrix) or states (a state space)
    kp: list = field(default_factory=lambda: [0.0] * 3)  # [N*m/rad] gain on the angle
    kd: list = field(default_factory=lambda: [0.0] * 3)  # [N*m*s/rad] gain on the rate
    ki: list = field(default_factory=lambda: [0.0] * 3)  # [N*m/(rad*s)] gain on the integral of the angle
    integral_limit_deg_s: list = field(default_factory=lambda: [10.0] * 3)  # [deg*s] the largest integral
    matrix: list = field(default_factory=list)  # 3 rows of 6 gains (3 angles, 3 rates) or 9 (3 integrals too)
    states: StateSpaceConfig | None = None  # the matrices of a controller with states
    filters: list = field(default_factory=list)  # list[TorqueFilterConfig], in the order they run
    deadband_deg: list = field(default_factory=lambda: [0.0] * 3)  # [deg] no torque below this angle and
    deadband_rate_deg_s: list = field(default_factory=lambda: [0.0] * 3)  # [deg/s] below this rate
    max_torque_n_m: list = field(default_factory=lambda: [0.0] * 3)  # [N*m] the largest torque; 0: no limit
    gyroscopic: bool = True  # takes out the gyroscopic torque of the body and its wheels
    reference_acceleration: bool = True  # adds the torque that the reference's own motion needs
    known_torque_n_m: list = field(default_factory=lambda: [0.0] * 3)  # [N*m] an outside torque to take out

    def validate(self, where: str) -> None:
        if self.law not in LAWS:
            _refuse(where, f"law {self.law!r} must be one of {LAWS}")
        for name, unit in (("kp", "N*m/rad"), ("kd", "N*m*s/rad"), ("ki", "N*m/(rad*s)"),
                           ("integral_limit_deg_s", "deg*s"), ("deadband_deg", "deg"),
                           ("deadband_rate_deg_s", "deg/s"), ("max_torque_n_m", "N*m")):
            _three(where, name, getattr(self, name), f"0 {unit} or more", lowest=0.0)
        _three(where, "known_torque_n_m", self.known_torque_n_m, "a number [N*m]")
        for name in ("gyroscopic", "reference_acceleration"):
            if not isinstance(getattr(self, name), bool):
                _refuse(where, f"{name} must be true or false")
        for angle, rate, axis in zip(self.deadband_deg, self.deadband_rate_deg_s, AXES):
            if (angle > 0.0) != (rate > 0.0):
                _refuse(where, f"the deadband about {axis} needs both an angle and a rate")
        if self.law == "axes" and not any(self.kp):
            _refuse(where, "kp needs a gain above 0 about one axis or more")
        if self.law == "matrix":
            _matrix(where, "matrix", self.matrix, 3, (6, 9))
        if self.law == "states":
            if self.states is None:
                raise ScenarioValidationError(f"{where}: the law 'states' needs the matrices in states")
            self.states.validate(f"{where}.states")
        if len(self.filters) > MAX_FILTERS:
            _refuse(where, f"filters has more than {MAX_FILTERS} entries")
        for index, item in enumerate(self.filters):
            item.validate(f"{where}.filters[{index}]")


def matrix_of_text(text: str) -> list[list[float]]:
    """The matrix in ``text``, as people paste one: a row on each line, or
    MATLAB's ``[1 2; 3 4]``, or Python's ``[[1, 2], [3, 4]]``.
    ``ValueError`` names what is no number."""
    rows = re.sub(r"\]\s*,?\s*\[", ";", text.strip())
    rows = re.sub(r"\.\.\.\s*\n", " ", rows)  # MATLAB: the row goes on
    found = []
    for row in re.split(r"[;\n]", rows.replace("[", " ").replace("]", " ")):
        numbers = [part for part in re.split(r"[,\s]+", row) if part]
        for part in numbers:
            try:
                float(part)
            except ValueError:
                raise ValueError(f"{part!r} is not a number") from None
        if numbers:
            found.append([float(part) for part in numbers])
    return found


def text_of_matrix(rows: list) -> str:
    """``rows`` with a line each, which :func:`matrix_of_text` reads back to the same numbers."""
    return "\n".join("  ".join(repr(float(value)) for value in row) for row in rows)


def from_dict(data, where: str, record, records, fields_of) -> DesignedControllerConfig | None:
    """The table read from JSON, with the scenario reader's helpers."""
    if data is None:
        return None
    data = fields_of(data, where)
    data["filters"] = records(TorqueFilterConfig, data.get("filters", []), f"{where}.filters")
    if data.get("states") is not None:
        data["states"] = record(StateSpaceConfig, data["states"], f"{where}.states")
    return record(DesignedControllerConfig, data, where)


def compact(design: dict) -> dict:
    """The table as saved (``dataclasses.asdict``): ``law`` and what
    differs from the defaults."""
    def changed(values: dict, defaults: dict) -> dict:
        return {key: value for key, value in values.items() if value != defaults[key]}

    out = {"law": design["law"], **changed(design, asdict(DesignedControllerConfig()))}
    if "filters" in out:
        first = asdict(TorqueFilterConfig("", 0.0))
        out["filters"] = [changed(item, first) for item in out["filters"]]
    if "states" in out:
        out["states"] = changed(out["states"], asdict(StateSpaceConfig()))
    return out


def _refuse(where: str, reason: str) -> None:
    raise ScenarioValidationError(f"{where}: {reason}")


def _finite(value) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _above(where: str, name: str, value, unit: str = "") -> None:
    if not _finite(value) or value <= 0.0:
        _refuse(where, f"{name} must be more than 0 {unit}".rstrip())


def _three(where: str, name: str, values, what: str, lowest: float = -math.inf) -> None:
    if not isinstance(values, list) or len(values) != 3 or not all(_finite(v) and v >= lowest for v in values):
        _refuse(where, f"{name} must be three numbers, each {what}")


def _matrix(where: str, name: str, rows, count: int, widths: tuple[int, ...]) -> None:
    fits = isinstance(rows, list) and len(rows) == count and all(isinstance(row, list) for row in rows)
    if not fits or not any(all(len(row) == width for row in rows) for width in widths):
        _refuse(where, f"{name} must have {count} rows of {' or '.join(map(str, widths))} numbers")
    if not all(_finite(value) for row in rows for value in row):
        _refuse(where, f"{name} must have finite numbers only")
