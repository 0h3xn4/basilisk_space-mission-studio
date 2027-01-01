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
"""The scenario's ``solve`` section (schema 31, UXR-S6, decision TG-1):
values to change, and goals the state must meet right after labelled
Mission Sequence commands. ``engine.solve`` finds the values, flying the
scenario as a whole run for each try, and proposes them; the scenario
keeps its own values until they are applied.

A variable names a value of :data:`SOLVABLE_VALUES`, the sweep's table
(``schema.sweep``) less the values that do not move a spacecraft
(power, links, a station's mask, the run's length and step) and the
density scale, which is not a scenario field and so cannot be applied.
A goal names a labelled command, a spacecraft and one of
``engine.command_outcomes.GOAL_QUANTITIES``.

A scenario without the section saves and hashes as before.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .base import _is_finite_number, _require
from .sweep import SWEEPABLE_VALUES, _check_target, labelled_commands

#: The values a solve may change (decision TG-1).
SOLVABLE_VALUES = tuple(value for value in SWEEPABLE_VALUES
                        if value.split(".")[0] in ("orbit", "maneuver", "lambert_transfer", "propagate")
                        or value in ("spacecraft.dry_mass_kg", "spacecraft.propellant_kg", "spacecraft.drag_coeff",
                                     "spacecraft.drag_area_m2", "spacecraft.srp_coeff", "spacecraft.srp_area_m2",
                                     "run.epoch_shift_days"))

#: The quantities a goal may name; engine.command_outcomes.GOAL_QUANTITIES has their titles and units
#: (tests/test_solve.py keeps the two the same). Here so validation needs no numpy.
GOAL_QUANTITY_NAMES = (
    "radius_km", "altitude_km", "speed_km_s", "position_x_km", "position_y_km", "position_z_km",
    "semi_major_axis_km", "eccentricity", "inclination_deg", "raan_deg", "arg_periapsis_deg",
    "true_anomaly_deg", "periapsis_altitude_km", "apoapsis_altitude_km",
)

#: Tries at most, unless the section says otherwise; and the highest it may say.
DEFAULT_MAX_ITERATIONS = 25
MAX_ITERATIONS = 200
#: Variables and goals a solve may have at most: each try flies one run per variable.
MAX_VARIABLES = 12


@dataclass
class SolveVariableConfig:
    """A value the solve may change, with how far it may move."""

    value: str  # one of SOLVABLE_VALUES, e.g. "maneuver.delta_v_x_m_s"
    target: str | None = None  # the spacecraft or command label it belongs to; none for a run value
    perturbation: float | None = None  # the change that measures its effect, in its unit; None: by its size
    minimum: float | None = None  # the least it may take, in its unit; None: the value's own range
    maximum: float | None = None  # the most it may take, in its unit; None: the value's own range
    max_step: float | None = None  # the most it may change in one try, in its unit; None: no limit

    def key(self) -> str:
        """``"maneuver.delta_v_x_m_s@TOI"``, or the value alone for a run value."""
        return self.value if self.target is None else f"{self.value}@{self.target}"

    def limits(self) -> tuple[float, float]:
        """(least, most) the variable may take: its own limits, else the value's range."""
        spec = SWEEPABLE_VALUES[self.value]
        return (spec.minimum if self.minimum is None else float(self.minimum),
                spec.maximum if self.maximum is None else float(self.maximum))

    def validate(self, where: str) -> None:
        _require(self.value in SOLVABLE_VALUES, f"{where}: value {self.value!r} must be one of {SOLVABLE_VALUES}")
        spec = SWEEPABLE_VALUES[self.value]
        if spec.scope == "run":
            _require(self.target is None, f"{where}: {self.value} belongs to the run; leave target empty")
        else:
            _require(isinstance(self.target, str) and bool(self.target), f"{where}: {self.value} needs a target")
        for name in ("perturbation", "minimum", "maximum", "max_step"):
            number = getattr(self, name)
            _require(number is None or _is_finite_number(number), f"{where}: {name} must be a finite number")
        for name in ("perturbation", "max_step"):
            _require(getattr(self, name) is None or getattr(self, name) > 0, f"{where}: {name} must be > 0")
        unit = "" if spec.unit == "-" else f" {spec.unit}"
        for name in ("minimum", "maximum"):
            number = getattr(self, name)
            if number is not None:
                _require(spec.minimum <= number <= spec.maximum,
                         f"{where}: {name} {number:g}{unit} is outside {self.value}'s range "
                         f"{spec.minimum:g} to {spec.maximum:g}{unit}")
        least, most = self.limits()
        _require(least < most, f"{where}: minimum must be less than maximum")


@dataclass
class SolveGoalConfig:
    """What the state must be right after a labelled command."""

    command: str  # the label of a Mission Sequence command
    spacecraft: str  # whose state
    quantity: str  # one of GOAL_QUANTITY_NAMES, e.g. "radius_km"
    target: float  # the value it must have, in the quantity's unit
    tolerance: float  # met when within this of the target, in the quantity's unit; > 0

    def key(self) -> str:
        """``"radius_km@sat-1@coast"``: the goal's column in a solve's results."""
        return f"{self.quantity}@{self.spacecraft}@{self.command}"

    def validate(self, where: str, scenario) -> None:
        _require(self.quantity in GOAL_QUANTITY_NAMES,
                 f"{where}: quantity {self.quantity!r} must be one of {GOAL_QUANTITY_NAMES}")
        _require(_is_finite_number(self.target), f"{where}: target must be a finite number")
        _require(_is_finite_number(self.tolerance) and self.tolerance > 0, f"{where}: tolerance must be a number > 0")
        names = [sc.name for sc in scenario.spacecraft]
        _require(self.spacecraft in names, f"{where}: spacecraft {self.spacecraft!r} is not one of {names}")
        commands = labelled_commands(scenario.mission_sequence)
        _require(self.command in commands,
                 f"{where}: command {self.command!r} is not the label of a Mission Sequence command {sorted(commands)}")


@dataclass
class SolveConfig:
    """The solve: its variables, its goals and how it runs."""

    variables: list = field(default_factory=list)  # list[SolveVariableConfig], at least one
    goals: list = field(default_factory=list)  # list[SolveGoalConfig], at least one
    max_iterations: int = DEFAULT_MAX_ITERATIONS  # tries at most before it stops without a solution
    thread_count: int = 1  # processes a try's runs fly in, at most one per CPU is used

    def validate(self, scenario) -> None:
        _require(isinstance(self.variables, list) and bool(self.variables),
                 "solve.variables: give at least one variable")
        _require(isinstance(self.goals, list) and bool(self.goals), "solve.goals: give at least one goal")
        _require(len(self.variables) <= MAX_VARIABLES and len(self.goals) <= MAX_VARIABLES,
                 f"solve: at most {MAX_VARIABLES} variables and {MAX_VARIABLES} goals")
        _require(isinstance(self.max_iterations, int) and not isinstance(self.max_iterations, bool)
                 and 1 <= self.max_iterations <= MAX_ITERATIONS,
                 f"solve.max_iterations must be a whole number from 1 to {MAX_ITERATIONS}")
        _require(isinstance(self.thread_count, int) and not isinstance(self.thread_count, bool)
                 and self.thread_count >= 1, "solve.thread_count must be a whole number of at least 1")
        keys: list[str] = []
        for k, variable in enumerate(self.variables):
            where = f"solve.variables[{k}]"
            _require(isinstance(variable, SolveVariableConfig), f"{where} must be an object")
            variable.validate(where)
            _check_target(variable, scenario, where)
            _require(variable.key() not in keys, f"{where}: {variable.key()} is varied twice")
            keys.append(variable.key())
        goals: list[str] = []
        for k, goal in enumerate(self.goals):
            where = f"solve.goals[{k}]"
            _require(isinstance(goal, SolveGoalConfig), f"{where} must be an object")
            goal.validate(where, scenario)
            _require(goal.key() not in goals, f"{where}: {goal.key()} is a goal twice")
            goals.append(goal.key())


def rename(section: SolveConfig | None, scope: str, old: str, new: str) -> int:
    """A spacecraft or command label renamed: the variables and goals that name it follow; the count."""
    if section is None:
        return 0
    count = 0
    for variable in section.variables:
        spec = SWEEPABLE_VALUES.get(variable.value)
        if variable.target == old and spec is not None and spec.scope == scope:
            variable.target = new
            count += 1
    for goal in section.goals:
        if scope == "spacecraft" and goal.spacecraft == old:
            goal.spacecraft = new
            count += 1
        elif scope == "command" and goal.command == old:
            goal.command = new
            count += 1
    return count


def from_dict(data, where: str, record, records, fields_of) -> SolveConfig:
    """The section read from its JSON object, with the scenario loader's
    record builders (so every structural error reads the same)."""
    data = fields_of(data, where)
    data["variables"] = records(SolveVariableConfig, data.pop("variables", []), f"{where}.variables")
    data["goals"] = records(SolveGoalConfig, data.pop("goals", []), f"{where}.goals")
    return record(SolveConfig, data, where)


def compact(section: dict) -> dict:
    """The saved form of a section (``dataclasses.asdict``): values left at
    their defaults, and a variable's unused fields, left out."""
    out: dict = {"variables": [{key: value for key, value in variable.items() if value is not None}
                               for variable in section["variables"]],
                 "goals": list(section["goals"])}
    defaults = SolveConfig()
    for name in ("max_iterations", "thread_count"):
        if section[name] != getattr(defaults, name):
            out[name] = section[name]
    return out
