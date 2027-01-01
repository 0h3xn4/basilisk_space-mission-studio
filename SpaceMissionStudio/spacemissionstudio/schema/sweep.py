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
"""The scenario's ``sweep`` section (schema 29, UXR-S4, decision PS-1):
a grid of chosen values, each point flown as a run of its own
(``engine.sweep``).

A variable is one of :data:`SWEEPABLE_VALUES`, a fixed list and not any
dotted path: each value has its unit, its limits and the checks that it
can be written into this scenario (an orbit given by its elements, a
spacecraft with a fuel tank, a labelled burn). ``engine.sweep_values``
writes a value into a copy of the scenario; this module only checks.

A scenario without the section saves and hashes as before. The outcomes
and the requirements a sweep shows are the scenario's
``monte_carlo.outcomes`` and ``monte_carlo.requirements`` (decision PS-3).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import NamedTuple, Protocol

from .base import _is_finite_number, _require
from .command import is_finite_burn

SWEEP_DESIGNS = ("grid", "paired")
#: The points a sweep makes at most unless its ``point_limit`` says otherwise (decision PS-2).
DEFAULT_POINT_LIMIT = 400
#: The highest ``point_limit`` a scenario may set: every point is a whole run.
MAX_POINT_LIMIT = 10000
#: The values one variable may take at most (one axis of the grid).
MAX_VALUES_PER_VARIABLE = 1000


class SweepableValue(NamedTuple):
    """One value a sweep may change: its title and unit, what it belongs
    to (``scope``) and the range it may take (both ends included). Not a
    record of the scenario file: the table of what a variable may name."""

    title: str
    unit: str
    scope: str  # one of SCOPES
    minimum: float
    maximum: float


#: What a value belongs to: the target a variable names.
SCOPES = ("spacecraft", "ground_station", "command", "run")
_SCOPE_WORDS = {"spacecraft": "a spacecraft", "ground_station": "a ground station",
                "command": "a mission sequence command label", "run": "nothing"}

# Ranges: the validation's own where the schema has one, else wide physical bounds; the point's own validation
# still runs (engine.sweep), so a value inside these that the scenario cannot take fails that point with the reason.
SWEEPABLE_VALUES: dict[str, SweepableValue] = {
    "orbit.altitude_km": SweepableValue("Altitude (semi-major axis less the body's radius)", "km", "spacecraft",
                                        0.0, 1.0e7),
    "orbit.semi_major_axis_km": SweepableValue("Semi-major axis", "km", "spacecraft", 1.0, 1.0e9),
    "orbit.eccentricity": SweepableValue("Eccentricity", "-", "spacecraft", 0.0, 0.999),
    "orbit.inclination_deg": SweepableValue("Inclination", "deg", "spacecraft", 0.0, 180.0),
    "orbit.raan_deg": SweepableValue("RAAN", "deg", "spacecraft", -360.0, 360.0),
    "orbit.arg_periapsis_deg": SweepableValue("Argument of periapsis", "deg", "spacecraft", -360.0, 360.0),
    "orbit.anomaly_deg": SweepableValue("Anomaly (true or mean, as the orbit gives it)", "deg", "spacecraft",
                                        -360.0, 360.0),
    "spacecraft.dry_mass_kg": SweepableValue("Dry mass", "kg", "spacecraft", 1.0e-3, 1.0e6),
    "spacecraft.propellant_kg": SweepableValue("Propellant in the fuel tank", "kg", "spacecraft", 0.0, 1.0e6),
    "spacecraft.drag_coeff": SweepableValue("Drag coefficient", "-", "spacecraft", 0.1, 10.0),
    "spacecraft.drag_area_m2": SweepableValue("Drag area", "m^2", "spacecraft", 1.0e-4, 1.0e4),
    "spacecraft.srp_coeff": SweepableValue("SRP coefficient", "-", "spacecraft", 0.0, 2.0),
    "spacecraft.srp_area_m2": SweepableValue("SRP area", "m^2", "spacecraft", 1.0e-4, 1.0e4),
    "power.battery_capacity_wh": SweepableValue("Battery capacity", "Wh", "spacecraft", 1.0e-3, 1.0e7),
    "power.panel_area_m2": SweepableValue("Solar panel area", "m^2", "spacecraft", 1.0e-4, 1.0e4),
    "rf_link.tx_power_w": SweepableValue("Transmit power", "W", "spacecraft", 1.0e-6, 1.0e5),
    "rf_link.tx_antenna_gain_dbi": SweepableValue("Transmit antenna gain", "dBi", "spacecraft", -50.0, 80.0),
    "ground_station.min_elevation_deg": SweepableValue("Minimum elevation", "deg", "ground_station", 0.0, 90.0),
    "maneuver.delta_v_x_m_s": SweepableValue("Burn delta-V, first component (in its frame)", "m/s", "command",
                                             -1.0e5, 1.0e5),
    "maneuver.delta_v_y_m_s": SweepableValue("Burn delta-V, second component (in its frame)", "m/s", "command",
                                             -1.0e5, 1.0e5),
    "maneuver.delta_v_z_m_s": SweepableValue("Burn delta-V, third component (in its frame)", "m/s", "command",
                                             -1.0e5, 1.0e5),
    "maneuver.burn_time_s": SweepableValue("Burn time of a finite burn", "s", "command", 1.0e-3, 1.0e8),
    "lambert_transfer.time_of_flight_s": SweepableValue("Lambert time of flight", "s", "command", 1.0, 1.0e9),
    "propagate.duration_days": SweepableValue("Propagate duration", "day", "command", 1.0e-6, 1.0e4),
    "run.epoch_shift_days": SweepableValue("Epoch shift from the scenario's epoch", "day", "run", -36500.0, 36500.0),
    "run.duration_days": SweepableValue("Run duration", "day", "run", 1.0e-6, 3650.0 * 10),
    "run.dynamics_step_s": SweepableValue("Dynamics step", "s", "run", 1.0e-3, 86400.0),
    "environment.density_scale": SweepableValue("Scale on the atmospheric density", "-", "run", 0.0, 100.0),
}

#: The command kind each command value needs.
_COMMAND_KINDS = {"maneuver": "maneuver", "lambert_transfer": "lambert_transfer", "propagate": "propagate"}


@dataclass
class SweepVariableConfig:
    """One axis of the sweep: a value of :data:`SWEEPABLE_VALUES` and the
    values it takes, as a list or as ``count`` evenly spaced values from
    ``start`` to ``stop``."""

    value: str  # one of SWEEPABLE_VALUES, e.g. "orbit.altitude_km"
    target: str | None = None  # the spacecraft, ground station or command label it belongs to; none for run values
    values: list | None = None  # the values, in the value's unit; or start, stop and count
    start: float | None = None  # the first value of count evenly spaced ones, in the value's unit
    stop: float | None = None  # the last value of count evenly spaced ones, in the value's unit
    count: int | None = None  # how many evenly spaced values from start to stop, at least 2

    def key(self) -> str:
        """``"orbit.altitude_km@sat-1"``, or the value alone for a run value:
        the variable's column in a sweep's results."""
        return self.value if self.target is None else f"{self.value}@{self.target}"

    def resolved(self) -> list[float]:
        """The values the variable takes, in order (validated first)."""
        if self.values is not None:
            return [float(v) for v in self.values]
        if self.start is None or self.stop is None or self.count is None:
            raise ValueError("a variable needs values, or start, stop and count")  # validated first: never
        step = (float(self.stop) - float(self.start)) / (int(self.count) - 1)
        return [float(self.start) + k * step for k in range(int(self.count) - 1)] + [float(self.stop)]

    def validate(self, where: str, paired: bool = False) -> None:
        _require(self.value in SWEEPABLE_VALUES,
                 f"{where}: value {self.value!r} must be one of {tuple(SWEEPABLE_VALUES)}")
        spec = SWEEPABLE_VALUES[self.value]
        if spec.scope == "run":
            _require(self.target is None, f"{where}: {self.value} belongs to the run; leave target empty")
        else:
            _require(isinstance(self.target, str) and bool(self.target),
                     f"{where}: {self.value} needs a target: {_SCOPE_WORDS[spec.scope]}")
        listed = self.values is not None
        ranged = [name for name in ("start", "stop", "count") if getattr(self, name) is not None]
        _require(listed != bool(ranged), f"{where}: give either values or start, stop and count, not both")
        if self.values is not None:
            _require(isinstance(self.values, list) and 1 <= len(self.values) <= MAX_VALUES_PER_VARIABLE,
                     f"{where}: values must be a list of 1 to {MAX_VALUES_PER_VARIABLE} numbers")
            _require(all(_is_finite_number(v) for v in self.values), f"{where}: every value must be a finite number")
            # A grid point repeated is a run flown twice; a paired sweep can hold one value while another moves.
            _require(paired or len(set(float(v) for v in self.values)) == len(self.values),
                     f"{where}: a value is listed twice")
        else:
            _require(len(ranged) == 3, f"{where}: start, stop and count go together; missing "
                                       f"{', '.join(n for n in ('start', 'stop', 'count') if n not in ranged)}")
            _require(_is_finite_number(self.start) and _is_finite_number(self.stop),
                     f"{where}: start and stop must be finite numbers")
            _require(isinstance(self.count, int) and not isinstance(self.count, bool)
                     and 2 <= self.count <= MAX_VALUES_PER_VARIABLE,
                     f"{where}: count must be a whole number from 2 to {MAX_VALUES_PER_VARIABLE}")
            _require(self.start != self.stop, f"{where}: start and stop must differ")
        unit = "" if spec.unit == "-" else f" {spec.unit}"
        for v in self.resolved():
            _require(spec.minimum <= v <= spec.maximum,
                     f"{where}: {self.value} {v:g}{unit} is outside {spec.minimum:g} to {spec.maximum:g}{unit}")


@dataclass
class SweepConfig:
    """The sweep: its variables, how they combine and how it runs."""

    variables: list = field(default_factory=list)  # list[SweepVariableConfig], at least one
    design: str = "grid"  # "grid": every combination; "paired": the n-th value of each variable together
    thread_count: int = 1  # processes the points fly in, at most one per CPU is used
    point_limit: int = DEFAULT_POINT_LIMIT  # the sweep is refused when it makes more points than this

    def point_count(self) -> int:
        """How many points the sweep makes (validated first)."""
        counts = [len(variable.resolved()) for variable in self.variables]
        if self.design == "paired":
            return counts[0] if counts else 0
        return math.prod(counts) if counts else 0

    def validate(self, scenario) -> None:
        _require(isinstance(self.variables, list) and bool(self.variables),
                 "sweep.variables: give at least one variable")
        _require(self.design in SWEEP_DESIGNS, f"sweep.design {self.design!r} must be one of {SWEEP_DESIGNS}")
        _require(isinstance(self.thread_count, int) and not isinstance(self.thread_count, bool)
                 and self.thread_count >= 1, "sweep.thread_count must be a whole number of at least 1")
        _require(isinstance(self.point_limit, int) and not isinstance(self.point_limit, bool)
                 and 1 <= self.point_limit <= MAX_POINT_LIMIT,
                 f"sweep.point_limit must be a whole number from 1 to {MAX_POINT_LIMIT}")
        keys = []
        for k, variable in enumerate(self.variables):
            where = f"sweep.variables[{k}]"
            _require(isinstance(variable, SweepVariableConfig), f"{where} must be an object")
            variable.validate(where, paired=self.design == "paired")
            _check_target(variable, scenario, where)
            _require(variable.key() not in keys, f"{where}: {variable.key()} is swept twice")
            keys.append(variable.key())
        if self.design == "paired":
            counts = {len(variable.resolved()) for variable in self.variables}
            _require(len(counts) == 1, "sweep: a paired sweep takes the n-th value of each variable together, so "
                                       f"every variable needs the same number of values, got {sorted(counts)}")
        points = self.point_count()
        _require(points <= self.point_limit,
                 f"sweep: {points} points is more than the point limit {self.point_limit} (every point is a whole "
                 "run): use fewer values, or raise sweep.point_limit", "sweep.points", f"{points} points",
                 f"{self.point_limit} points")


def labelled_commands(commands: list, found: dict | None = None) -> dict:
    """``{label: command}`` of every labelled command in ``commands`` and
    their children (the first of a label that is used twice)."""
    found = {} if found is None else found
    for command in commands:
        if command.label and command.label not in found:
            found[command.label] = command
        labelled_commands(command.children, found)
    return found


class _Targeted(Protocol):
    """A variable of a sweep or a solve: a value and what it belongs to."""

    value: str
    target: str | None


def _check_target(variable: _Targeted, scenario, where: str) -> None:
    """The variable's target exists and can take the value (module docstring)."""
    spec = SWEEPABLE_VALUES[variable.value]
    group = variable.value.split(".")[0]
    if spec.scope == "spacecraft":
        spacecraft = {sc.name: sc for sc in scenario.spacecraft}
        _require(variable.target in spacecraft,
                 f"{where}: target {variable.target!r} is not one of this scenario's spacecraft {sorted(spacecraft)}")
        sc = spacecraft[variable.target]
        if group == "orbit":
            _require(sc.orbit.type == "classical_elements",
                     f"{where}: {variable.value} needs {variable.target}'s orbit given by classical elements, "
                     f"not {sc.orbit.type}")
        elif variable.value == "spacecraft.propellant_kg":
            _require(sc.fuel_tank is not None, f"{where}: {variable.target} has no fuel tank")
        elif variable.value in ("spacecraft.drag_area_m2", "spacecraft.srp_area_m2"):
            _require(not sc.facets, f"{where}: {variable.target}'s facets give its area, so "
                                    f"{variable.value} does not act")
        elif group == "power":
            _require(sc.power is not None, f"{where}: {variable.target} has no power section")
        elif group == "rf_link":
            _require(sc.rf_link is not None, f"{where}: {variable.target} has no downlink (rf_link)")
    elif spec.scope == "ground_station":
        names = [gs.name for gs in scenario.ground_stations]
        _require(variable.target in names,
                 f"{where}: target {variable.target!r} is not one of this scenario's ground stations {names}")
    elif spec.scope == "command":
        commands = labelled_commands(scenario.mission_sequence)
        _require(variable.target in commands,
                 f"{where}: target {variable.target!r} is not the label of a mission sequence command "
                 f"{sorted(commands)}")
        kind = _COMMAND_KINDS[group]
        command = commands[variable.target]
        _require(command.kind == kind, f"{where}: {variable.value} needs a {kind} command; "
                                       f"{variable.target!r} is a {command.kind}")
        if kind == "propagate":
            _require(command.params.get("stop_condition", "duration") == "duration",
                     f"{where}: {variable.target!r} stops on {command.params.get('stop_condition')}, "
                     "not after a duration")
        elif variable.value == "maneuver.burn_time_s":
            _require(is_finite_burn(command) and command.params.get("burn_time_s") is not None,
                     f"{where}: {variable.target!r} is not a finite burn given by its burn time")
    elif variable.value == "environment.density_scale":
        _require(any(sc.enable_drag for sc in scenario.spacecraft),
                 f"{where}: no spacecraft has drag, so the density scale does not act")


def rename(section: SweepConfig | None, scope: str, old: str, new: str) -> int:
    """A spacecraft, ground station or command label renamed: the
    variables that name it follow; the count."""
    if section is None:
        return 0
    count = 0
    for variable in section.variables:
        if variable.target == old and SWEEPABLE_VALUES.get(variable.value, None) is not None \
                and SWEEPABLE_VALUES[variable.value].scope == scope:
            variable.target = new
            count += 1
    return count


def from_dict(data, where: str, record, records, fields_of) -> SweepConfig:
    """The section read from its JSON object, with the scenario loader's
    record builders (so every structural error reads the same)."""
    data = fields_of(data, where)
    data["variables"] = records(SweepVariableConfig, data.pop("variables", []), f"{where}.variables")
    return record(SweepConfig, data, where)


def compact(section: dict) -> dict:
    """The saved form of a section (``dataclasses.asdict``): values left at
    their defaults, and a variable's unused fields, left out."""
    out: dict = {"variables": [{key: value for key, value in variable.items()
                                if value is not None} for variable in section["variables"]]}
    defaults = SweepConfig()
    for name in ("design", "thread_count", "point_limit"):
        if section[name] != getattr(defaults, name):
            out[name] = section[name]
    return out
