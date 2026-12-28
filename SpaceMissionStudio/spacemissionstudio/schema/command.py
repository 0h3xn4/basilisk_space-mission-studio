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

r"""
:class:`Command` -- the "Mission Sequence" half of a :class:`Scenario`,
alongside the resource fields (``gravity``, ``spacecraft``,
``ground_stations``, ...) that already existed before this module: a
scenario's ``mission_sequence`` is an ORDERED list of :class:`Command`,
walked in order by ``engine.mission_engine.MissionEngine``. This module
is the GUI/Basilisk-independent data model only, the same split
``schema/scenario.py`` uses.

Inspired by GMAT's Resources/Mission-Sequence split and FreeFlyer's
Objects/Mission-Sequence split, but deliberately NOT a port of either
tool's command set or object model -- see this project's own design
discussion for why: Basilisk's continuous feedback controllers
(``engine.orbit_maintenance``), message/recorder architecture, and native
event mechanism (``SimulationBaseClass.EventHandlerClass``) are each, in
their own area, a better fit than copying GMAT/FreeFlyer's shape wholesale
would be -- this schema only borrows the ORGANIZING idea (resources vs.
time-ordered sequence), not the object model underneath it.

One envelope dataclass, not one Python class per command kind
-----------------------------------------------------------------
:class:`Command` has a ``kind: str`` discriminator plus a loosely-typed
``params: dict``, exactly the same shape ``SpacecraftConfig`` already uses
for ``SensorConfig``/``ActuatorConfig`` (``kind`` + ``params``) and for
``fsw_params`` (mode-specific keys in one dict rather than one dataclass
per FSW mode) -- chosen for the same reason those were: command kinds need
very different parameter shapes, and a dataclass-per-kind would also need
a discriminated-union (de)serialization mechanism this schema doesn't have
anywhere else. ``Command.validate()`` is where each kind's specific shape
is actually enforced, matching how ``engine/fsw.py``'s per-mode builders
are where ``fsw_params``' shape is enforced today.

Minimum command set (per this project's current scope decision)
-------------------------------------------------------------------
``propagate``, ``maneuver`` (an impulsive delta-V, or a finite burn with
thrust and Isp: schema 38), ``lambert_transfer``
(solves for the impulsive delta-V that reaches a target position after a
given time of flight, via Basilisk's own ``lambertPlanner``/
``lambertSolver``/``lambertValidator`` chain, then applies it immediately
-- see ``engine.mission_engine``'s own docstring for exactly how),
``assignment``, ``report``, ``if``, ``while``, ``script_block``.
Targeting/optimization commands (GMAT's ``Target``/``Vary``/``Optimize``)
are explicitly NOT included -- interface design for those is future work,
not implemented here.

Collecting validation
----------------------
Unlike ``schema.scenario``'s existing ``validate()`` methods (raise on the
FIRST problem found, via ``_require`` -- preserved exactly as-is; nothing
in this module changes that), :meth:`Command.validate` returns a LIST of
every problem found in this command and its ``children`` subtree, each
prefixed with an item path -- the "report all errors at once, with item
paths" behavior requested for the mission-sequence layer specifically.
Cross-reference checks (does a ``"spacecraft"`` param actually name a real
spacecraft in this scenario?) are NOT done here -- exactly like
``DispersionConfig.validate()``/``PhasingKeepingConfig.validate()``
already don't check their own cross-references either, leaving that to
the scenario-level pass (see ``schema.validation.validate_all``) that has
the full spacecraft/ground-station name list to check against.
"""

from __future__ import annotations

import ast
import copy
import math
import operator
from dataclasses import dataclass, field
from typing import Any, TypeGuard

from .epochs import parse_epoch_utc

SUPPORTED_COMMAND_KINDS = (
    "propagate", "maneuver", "lambert_transfer", "assignment", "report", "if", "while", "script_block",
)

# propagate.stop_condition
SUPPORTED_STOP_CONDITIONS = ("duration", "epoch", "event")
# propagate.stop_condition == "event": what ends it, checked every dynamics
# step (engine.stop_events; decisions SE-1 to SE-6). The apsides, the nodes on
# the inertial equator, a true anomaly; a height or a distance from the centre
# passed going up or down; a latitude passed northbound or southbound; the
# start and end of a pass and of an eclipse.
SUPPORTED_EVENT_KINDS = ("periapsis", "apoapsis", "pass_start", "pass_end", "ascending_node", "descending_node",
                         "true_anomaly", "altitude_rising", "altitude_falling", "distance_rising",
                         "distance_falling", "latitude_northbound", "latitude_southbound", "eclipse_start",
                         "eclipse_end")
# The event kinds that also need propagate.ground_station: the start or end
# of the next pass over that station (its groundLocation access turning on,
# or off). "pass_start" during a pass waits for the NEXT pass.
PASS_EVENT_KINDS = ("pass_start", "pass_end")
# The start or end of the next eclipse (any shading): the run needs the Sun.
ECLIPSE_EVENT_KINDS = ("eclipse_start", "eclipse_end")
# The event kinds that also need a value: the parameter that holds it, and its lowest and highest.
EVENT_VALUES = {
    "true_anomaly": ("true_anomaly_deg", -360.0, 360.0),
    "altitude_rising": ("altitude_km", -1.0e4, 1.0e9), "altitude_falling": ("altitude_km", -1.0e4, 1.0e9),
    "distance_rising": ("distance_km", 1.0e-3, 1.0e10), "distance_falling": ("distance_km", 1.0e-3, 1.0e10),
    "latitude_northbound": ("latitude_deg", -90.0, 90.0), "latitude_southbound": ("latitude_deg", -90.0, 90.0),
}

# maneuver.frame -- "inertial" applies delta_v_m_s directly in the N frame
# (matching Basilisk's own examples/scenarioOrbitManeuver.py exactly);
# "vnb"/"rtn" reuse engine.orbit_maintenance's ALREADY-WRITTEN, ALREADY
# -TESTED _vnb_basis/_rtn_basis pure-numpy frame helpers (built for
# ConstantThrustConfig) to rotate delta_v_m_s into the inertial frame
# before applying it -- engine.mission_engine's job, not this module's.
SUPPORTED_MANEUVER_FRAMES = ("inertial", "vnb", "rtn")
# maneuver.burn (schema 38, decisions FB-1 to FB-8): "impulsive" (the default)
# changes the velocity at once; "finite" pushes with maneuver.thrust_n at
# maneuver.isp_s for as long as the delta-V takes, or for maneuver.burn_time_s
# along the direction of delta_v_m_s, and the mission clock runs meanwhile.
SUPPORTED_BURNS = ("impulsive", "finite")
# maneuver.timing of a finite burn: it starts where the step comes, or its
# middle is there: the propagate just before the burn then stops half the burn
# time early.
SUPPORTED_BURN_TIMINGS = ("start", "centered")
# maneuver.steering of a finite burn: the thrust keeps its inertial direction,
# or turns with the orbit's frame ("vnb", "rtn").
SUPPORTED_BURN_STEERINGS = ("inertial", "frame")


def _is_number(value) -> TypeGuard[float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _collect(errors: list[str], path: str, condition: bool, message: str) -> None:
    if not condition:
        errors.append(f"{path}: {message}")


@dataclass
class Command:
    """One node in a scenario's ``mission_sequence`` tree.

    Args:
        kind: one of :data:`SUPPORTED_COMMAND_KINDS`.
        label: optional user-facing name (e.g. ``"Prop to Periapsis"``
            instead of an auto-numbered ``"Propagate3"``) -- purely
            cosmetic, never referenced by other commands/resources.
        params: kind-specific fields -- see :meth:`validate` for exactly
            what each kind requires/accepts.
        children: nested commands, meaningful ONLY for ``kind in
            ("if", "while")`` (the compound/control-block kinds) -- empty
            for every other kind. A plain ``list[Command]``, not a
            separate type, so the same tree-walking code (validation,
            reference-scanning, execution) recurses uniformly regardless
            of nesting depth.
        enabled: False leaves the command (and its children) out of the
            run, as if commented out; it is still validated, so enabling it
            again cannot break the scenario. Saved only when False
            (``Scenario.to_dict``), so older files load unchanged.
    """

    kind: str
    label: str | None = None
    params: dict = field(default_factory=dict)
    children: list[Command] = field(default_factory=list)
    enabled: bool = True

    def validate(self, path: str) -> list[str]:
        """Returns every problem found in this command (and, for
        ``if``/``while``, its ``children`` subtree), each a complete
        ``f"{item_path}: {message}"`` string -- never raises, so a caller
        walking a whole ``mission_sequence`` can collect everything wrong
        with it in one pass rather than fixing one error at a time.
        """
        errors: list[str] = []
        label_suffix = f" ({self.label!r})" if self.label else ""
        full_path = f"{path}{label_suffix}"

        _collect(errors, full_path, isinstance(self.enabled, bool),
                 f"enabled {self.enabled!r} must be true or false")
        if self.kind not in SUPPORTED_COMMAND_KINDS:
            errors.append(f"{full_path}: kind {self.kind!r} must be one of {SUPPORTED_COMMAND_KINDS}")
            return errors  # nothing else here is checkable without a known kind

        if self.kind == "propagate":
            self._validate_propagate(full_path, errors)
        elif self.kind == "maneuver":
            self._validate_maneuver(full_path, errors)
        elif self.kind == "lambert_transfer":
            self._validate_lambert_transfer(full_path, errors)
        elif self.kind == "assignment":
            self._validate_assignment(full_path, errors)
        elif self.kind == "report":
            self._validate_report(full_path, errors)
        elif self.kind in ("if", "while"):
            self._validate_conditional(full_path, errors)
        elif self.kind == "script_block":
            self._validate_script_block(full_path, errors)

        if self.kind not in ("if", "while"):
            _collect(errors, full_path, not self.children,
                      f"kind {self.kind!r} does not accept children (only 'if'/'while' do)")
        else:
            for i, child in enumerate(self.children):
                errors.extend(child.validate(f"{full_path}.children[{i}]"))

        return errors

    def _validate_propagate(self, path: str, errors: list[str]) -> None:
        stop_condition = self.params.get("stop_condition", "duration")
        _collect(errors, path, stop_condition in SUPPORTED_STOP_CONDITIONS,
                  f"propagate.stop_condition {stop_condition!r} must be one of {SUPPORTED_STOP_CONDITIONS}")
        if stop_condition == "duration":
            duration_days = self.params.get("duration_days")
            _collect(errors, path, isinstance(duration_days, (int, float)) and duration_days > 0,
                      "propagate.duration_days must be a number > 0 when stop_condition is 'duration'")
        elif stop_condition == "epoch":
            stop_epoch_utc = self.params.get("stop_epoch_utc")
            if not isinstance(stop_epoch_utc, str):
                errors.append(f"{path}: propagate.stop_epoch_utc must be a string when stop_condition is 'epoch'")
            else:
                try:
                    parse_epoch_utc(stop_epoch_utc)
                except ValueError:
                    errors.append(f"{path}: propagate.stop_epoch_utc {stop_epoch_utc!r} is not a valid ISO 8601 "
                                    "datetime")
        elif stop_condition == "event":
            event_kind = self.params.get("event_kind")
            _collect(errors, path, event_kind in SUPPORTED_EVENT_KINDS,
                      f"propagate.event_kind {event_kind!r} must be one of {SUPPORTED_EVENT_KINDS} when "
                      "stop_condition is 'event'")
            spacecraft = self.params.get("spacecraft")
            _collect(errors, path, isinstance(spacecraft, str) and bool(spacecraft),
                      "propagate.spacecraft must name the spacecraft this event is evaluated against when "
                      "stop_condition is 'event'")
            if event_kind in PASS_EVENT_KINDS:
                ground_station = self.params.get("ground_station")
                _collect(errors, path, isinstance(ground_station, str) and bool(ground_station),
                          f"propagate.ground_station must name the station whose pass ends this propagate "
                          f"when event_kind is {event_kind!r}")
            elif event_kind in EVENT_VALUES:
                key, low, high = EVENT_VALUES[event_kind]
                _collect(errors, path, _is_number(self.params.get(key)) and low <= self.params[key] <= high,
                          f"propagate.{key} must be a number from {low:g} to {high:g} when event_kind is "
                          f"{event_kind!r}")

    def _validate_maneuver(self, path: str, errors: list[str]) -> None:
        spacecraft = self.params.get("spacecraft")
        _collect(errors, path, isinstance(spacecraft, str) and bool(spacecraft),
                  "maneuver.spacecraft must be a non-empty spacecraft name")
        delta_v_m_s = self.params.get("delta_v_m_s")
        _collect(errors, path, isinstance(delta_v_m_s, list) and len(delta_v_m_s) == 3
                  and all(isinstance(v, (int, float)) for v in delta_v_m_s),
                  "maneuver.delta_v_m_s must be a 3-element [x, y, z] list of numbers [m/s]")
        frame = self.params.get("frame", "inertial")
        _collect(errors, path, frame in SUPPORTED_MANEUVER_FRAMES,
                  f"maneuver.frame {frame!r} must be one of {SUPPORTED_MANEUVER_FRAMES}")
        burn = self.params.get("burn", "impulsive")
        _collect(errors, path, burn in SUPPORTED_BURNS, f"maneuver.burn {burn!r} must be one of {SUPPORTED_BURNS}")
        if burn == "finite":
            self._validate_finite_burn(path, errors)

    def _validate_finite_burn(self, path: str, errors: list[str]) -> None:
        thrust_n, isp_s = self.params.get("thrust_n"), self.params.get("isp_s")
        _collect(errors, path, _is_number(thrust_n) and thrust_n > 0,
                  "maneuver.thrust_n must be a number > 0 [N] when burn is 'finite'")
        _collect(errors, path, _is_number(isp_s) and isp_s > 0,
                  "maneuver.isp_s must be a number > 0 [s] when burn is 'finite'")
        burn_time_s = self.params.get("burn_time_s")
        _collect(errors, path, burn_time_s is None or (_is_number(burn_time_s) and burn_time_s > 0),
                  "maneuver.burn_time_s must be a number > 0 [s], or left out for the time that delta_v_m_s takes")
        delta_v_m_s = self.params.get("delta_v_m_s")
        if isinstance(delta_v_m_s, list) and len(delta_v_m_s) == 3 and all(_is_number(v) for v in delta_v_m_s):
            _collect(errors, path, any(v != 0 for v in delta_v_m_s),
                      "maneuver.delta_v_m_s must not be zero when burn is 'finite': it gives the direction")
        timing, steering = self.params.get("timing", "start"), self.params.get("steering", "inertial")
        _collect(errors, path, timing in SUPPORTED_BURN_TIMINGS,
                  f"maneuver.timing {timing!r} must be one of {SUPPORTED_BURN_TIMINGS}")
        _collect(errors, path, steering in SUPPORTED_BURN_STEERINGS,
                  f"maneuver.steering {steering!r} must be one of {SUPPORTED_BURN_STEERINGS}")

    def _validate_lambert_transfer(self, path: str, errors: list[str]) -> None:
        spacecraft = self.params.get("spacecraft")
        _collect(errors, path, isinstance(spacecraft, str) and bool(spacecraft),
                  "lambert_transfer.spacecraft must be a non-empty spacecraft name")
        target_position_m = self.params.get("target_position_m")
        _collect(errors, path, isinstance(target_position_m, list) and len(target_position_m) == 3
                  and all(isinstance(v, (int, float)) for v in target_position_m),
                  "lambert_transfer.target_position_m must be a 3-element [x, y, z] list of numbers [m], "
                  "inertial frame, relative to the central body (same convention as engine.fsw's r_BN_N)")
        time_of_flight_s = self.params.get("time_of_flight_s")
        _collect(errors, path, isinstance(time_of_flight_s, (int, float)) and time_of_flight_s > 0,
                  "lambert_transfer.time_of_flight_s must be a number > 0 -- time from THIS command's own "
                  "execution until arrival at target_position_m; the burn itself is applied immediately "
                  "(like maneuver), not at a separately-delayed time")
        num_revolutions = self.params.get("num_revolutions", 0)
        _collect(errors, path, isinstance(num_revolutions, int) and num_revolutions >= 0,
                  "lambert_transfer.num_revolutions must be an integer >= 0")
        max_distance_target_m = self.params.get("max_distance_target_m", 1000.0)
        _collect(errors, path, isinstance(max_distance_target_m, (int, float)) and max_distance_target_m > 0,
                  "lambert_transfer.max_distance_target_m must be a number > 0 -- lambertValidator rejects "
                  "the solution (zero delta-V, no maneuver applied) if its own propagated miss distance at "
                  "arrival exceeds this")
        min_orbit_radius_m = self.params.get("min_orbit_radius_m", 0.0)
        _collect(errors, path, isinstance(min_orbit_radius_m, (int, float)) and min_orbit_radius_m >= 0,
                  "lambert_transfer.min_orbit_radius_m must be a number >= 0 -- lambertValidator rejects the "
                  "solution if the transfer trajectory dips below this radius from the central body (0 "
                  "disables the check; set it to the central body's own radius to avoid a transfer that "
                  "clips the surface)")

    def _validate_assignment(self, path: str, errors: list[str]) -> None:
        target = self.params.get("target")
        _collect(errors, path, isinstance(target, str) and "." in target,
                  "assignment.target must be a dotted path string, e.g. 'sat-1.station_keeping.thrust_n'")
        _collect(errors, path, "value" in self.params, "assignment.value is required")

    def _validate_report(self, path: str, errors: list[str]) -> None:
        series = self.params.get("series", [])
        _collect(errors, path, isinstance(series, list) and all(isinstance(s, str) for s in series),
                  "report.series must be a list of series-name strings (empty list means 'snapshot everything')")

    def _validate_conditional(self, path: str, errors: list[str]) -> None:
        condition = self.params.get("condition")
        _collect(errors, path, isinstance(condition, str) and bool(condition.strip()),
                  f"{self.kind}.condition must be a non-empty expression string")
        if isinstance(condition, str) and condition.strip():
            try:
                parse_condition(condition)
            except ConditionError as exc:
                errors.append(f"{path}: {self.kind}.condition: {exc}")

    def _validate_script_block(self, path: str, errors: list[str]) -> None:
        code = self.params.get("code")
        _collect(errors, path, isinstance(code, str) and bool(code.strip()),
                  "script_block.code must be a non-empty string")

    # -- (de)serialization -------------------------------------------------
    # to_dict() needs no custom implementation: Command is a plain
    # dataclass with only dataclass/dict/list/scalar fields, so
    # dataclasses.asdict() (already how Scenario.to_dict() works) recurses
    # through `children` correctly with zero extra code. from_dict() DOES
    # need one, matching every other nested dataclass in
    # Scenario.from_dict() -- plain dict->dataclass reconstruction isn't
    # automatic in either direction for a self-referential type.
    @staticmethod
    def from_dict(data: dict) -> Command:
        return Command(
            kind=data["kind"],
            label=data.get("label"),
            params=dict(data.get("params", {})),
            children=[Command.from_dict(c) for c in data.get("children", [])],
            enabled=data.get("enabled", True),
        )


def command_dict(command: Command) -> dict:
    """``command`` as saved: :func:`dataclasses.asdict`, with ``enabled``
    left out when it is True (the default), recursively."""
    data = {"kind": command.kind, "label": command.label, "params": copy.deepcopy(command.params),
            "children": [command_dict(child) for child in command.children]}
    if command.enabled is not True:
        data["enabled"] = command.enabled
    return data


def runs_sequence(commands: list[Command]) -> bool:
    """True when the run executes a mission sequence: at least one
    top-level command is enabled. A sequence whose commands are all
    disabled runs like an empty one (``sim_settings.duration_days``)."""
    return any(command.enabled for command in commands)


def report_before_propagate_errors(commands: list[Command], path: str = "mission_sequence") -> list[str]:
    """A top-level ``report`` that runs before any ``propagate`` has nothing
    recorded to snapshot: the engine fails on it at run time ("no recorded
    samples yet"). Flagged here instead, so the editor shows it before the
    run. Only certain cases are flagged: a report inside ``if``/``while``
    may never run, and a propagate anywhere in an earlier command (even
    nested) may have run, so neither is treated as an error -- the engine's
    own run-time message still covers them. Returns at most one error."""

    def has_propagate(command: Command) -> bool:
        return command.enabled and (command.kind == "propagate"
                                    or any(has_propagate(child) for child in command.children))

    for i, command in enumerate(commands):
        if not command.enabled:
            continue
        if has_propagate(command):
            return []
        if command.kind == "report":
            return [f"{path}[{i}]: this report runs before any propagate, so nothing has been recorded yet -- "
                    "add a propagate command before it"]
    return []


def is_finite_burn(command: Command) -> bool:
    """True for a ``maneuver`` flown with thrust over time (``burn`` "finite")."""
    # Not params.get(): a run records each default it reads that way, and an impulsive burn's record stays as it was.
    return command.kind == "maneuver" and "burn" in command.params and command.params["burn"] == "finite"


def is_centered_burn(command: Command) -> bool:
    """True for a finite burn whose middle, not its start, is where the step comes."""
    return is_finite_burn(command) and command.params.get("timing", "start") == "centered"


def finite_burn_spacecraft(commands: list[Command]) -> list[str]:
    """The spacecraft with an enabled finite burn in ``commands`` or their children, each once."""
    found: list[str] = []
    for command in commands:
        if not command.enabled:
            continue
        if is_finite_burn(command) and command.params.get("spacecraft"):
            found.append(str(command.params["spacecraft"]))
        found += finite_burn_spacecraft(command.children)
    return list(dict.fromkeys(found))


def centered_burn_errors(commands: list[Command], path: str = "mission_sequence") -> list[str]:
    """A centred burn needs the propagate just before it, which stops half
    the burn time early: one error per centred burn whose step before it is
    something else, or stops at a pass or an eclipse, whose time is known
    only when it comes (decision FB-4)."""
    errors: list[str] = []
    before: Command | None = None
    for i, command in enumerate(commands):
        if not command.enabled:
            continue
        item = f"{path}[{i}]" + (f" ({command.label!r})" if command.label else "")
        if is_centered_burn(command):
            if before is None or before.kind != "propagate":
                errors.append(f"{item}: a centered burn starts half its burn time early, so the step just before it "
                              "must be a propagate; use timing 'start' here")
            elif (before.params.get("stop_condition") == "event"
                  and before.params.get("event_kind") in PASS_EVENT_KINDS + ECLIPSE_EVENT_KINDS):
                errors.append(f"{item}: a centered burn cannot follow a propagate to {before.params['event_kind']}, "
                              "whose time is known only when it comes; use timing 'start' here")
        errors += centered_burn_errors(command.children, f"{path}[{i}].children")
        before = command
    return errors


def order_errors(commands: list[Command], path: str = "mission_sequence") -> list[str]:
    """What is wrong with the order of the steps, not with one step alone."""
    return report_before_propagate_errors(commands, path) + centered_burn_errors(commands, path)


def eclipse_stops(commands: list[Command]) -> bool:
    """True when an enabled propagate in ``commands`` or their children stops at an eclipse."""
    return any(command.enabled and (
        (command.kind == "propagate" and command.params.get("stop_condition") == "event"
         and command.params.get("event_kind") in ECLIPSE_EVENT_KINDS) or eclipse_stops(command.children))
        for command in commands)


def script_blocks(commands: list[Command], path: str = "mission_sequence") -> list[tuple[str, Command]]:
    """Every ``script_block`` in ``commands`` and their children, as
    ``(item path, command)`` in execution order. A ``script_block`` runs
    unrestricted Python, so the engine runs one only with the user's
    explicit consent (SRS-S-03; ``compliance/docs/security_analysis.md``):
    the CLI's ``--allow-scripts``, or the GUI's confirmation, which shows
    the code this function finds. Disabled commands are left out: they do
    not run."""
    found: list[tuple[str, Command]] = []
    for i, command in enumerate(commands):
        item = f"{path}[{i}]"
        if not command.enabled:
            continue
        if command.kind == "script_block":
            found.append((item, command))
        found += script_blocks(command.children, f"{item}.children")
    return found


# -- if/while conditions ---------------------------------------------------
#
# A condition comes from the scenario file, so it is evaluated by a small
# interpreter over a whitelist of expression nodes, not by eval(): eval()
# with empty builtins still lets a crafted condition reach any Python
# object through attribute access (security_analysis.md, finding S-02).
# Allowed: numbers, strings, True/False/None, the context's names (t_s,
# duration_days, spacecraft), subscripts (spacecraft['sat-1']['altitude_m'],
# r_BN_N[0]), arithmetic, comparisons, and/or/not, conditional expressions
# and tuple/list literals. Not allowed: attribute access, calls, lambdas,
# comprehensions -- nothing that can reach beyond the values given.

class ConditionError(ValueError):
    """A condition uses a construct outside the allowed set, or fails."""


_BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
           ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg, ast.Not: operator.not_}
_COMPARE = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le,
            ast.Gt: operator.gt, ast.GtE: operator.ge, ast.In: lambda a, b: a in b,
            ast.NotIn: lambda a, b: a not in b}
_ALLOWED_NODES = (ast.Expression, ast.Constant, ast.Name, ast.Load, ast.Subscript, ast.Slice, ast.Tuple,
                  ast.List, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.And, ast.Or, ast.Compare, ast.IfExp,
                  *_BINARY, *_UNARY, *_COMPARE)
_MAX_POWER_EXPONENT = 1000  # [-] keeps a crafted ``10 ** 10 ** 10`` from hanging the run
_MAX_CONDITION_LENGTH = 2000  # characters: a condition is a line, not a program
_MAX_CONDITION_DEPTH = 50  # nesting levels: deeper ones exhaust the parser's and the evaluator's stack
_MAX_REPEAT = 1_000_000  # [-] the most a text or list may be repeated (``'x' * n``)
# The limits above are per operation; these bound what any operation may
# produce, so chaining them cannot build a huge value either (audit M2):
# ``('x' * 1000000) * 1000`` or ``((9 ** 999) ** 999) ** 999``.
_MAX_RESULT_LENGTH = 100_000  # [-] characters in a text, items in a list or tuple
_MAX_INTEGER_BITS = 4096  # [-] bits in an integer result (about 1233 decimal digits)


def _depth(tree: ast.AST) -> int:
    deepest, todo = 0, [(tree, 1)]
    while todo:
        node, level = todo.pop()
        deepest = max(deepest, level)
        todo += [(child, level + 1) for child in ast.iter_child_nodes(node)]
    return deepest


def parse_condition(expression: str) -> ast.Expression:
    """Parse ``expression`` and check every node is allowed, and that it is
    no longer and no deeper than a condition needs (security analysis S-12)."""
    text = expression.strip()
    if len(text) > _MAX_CONDITION_LENGTH:
        raise ConditionError(f"longer than {_MAX_CONDITION_LENGTH} characters")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise ConditionError(f"not a valid expression ({exc.msg})") from exc
    except (RecursionError, MemoryError):
        raise ConditionError(f"nested more than {_MAX_CONDITION_DEPTH} levels deep") from None
    if _depth(tree) > _MAX_CONDITION_DEPTH:
        raise ConditionError(f"nested more than {_MAX_CONDITION_DEPTH} levels deep")
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_NODES):
            raise ConditionError(f"{type(node).__name__} is not allowed in a condition (only names, numbers, "
                                 "subscripts, arithmetic, comparisons and and/or/not)")
    return tree


def evaluate_condition(expression: str, context: dict[str, Any]) -> Any:
    """Value of ``expression`` with the names in ``context``."""
    return _evaluate(parse_condition(expression).body, context)


def _name(node, context):
    if node.id not in context:
        raise ConditionError(f"unknown name {node.id!r} (available: {', '.join(sorted(context))})")
    return context[node.id]


def _slice(node, context):
    return slice(*(None if part is None else _evaluate(part, context) for part in (node.lower, node.upper, node.step)))


def _sequence(node, context):
    values = [_evaluate(element, context) for element in node.elts]
    return tuple(values) if isinstance(node, ast.Tuple) else values


def _is_integer(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_result_size(op, left, right) -> None:
    """Refuse an operation whose result would be too large, before it is
    computed: computing it is what takes the time and memory."""
    if isinstance(op, ast.Pow) and _is_integer(left) and _is_integer(right) and right > 0 and abs(left) > 1:
        if left.bit_length() * right > _MAX_INTEGER_BITS:
            raise ConditionError(f"the result would have more than {_MAX_INTEGER_BITS} bits")
    if isinstance(op, ast.Mult):
        if _is_integer(left) and _is_integer(right) and left.bit_length() + right.bit_length() > _MAX_INTEGER_BITS:
            raise ConditionError(f"the result would have more than {_MAX_INTEGER_BITS} bits")
        for sequence, count in ((left, right), (right, left)):
            if isinstance(sequence, (str, list, tuple)) and _is_integer(count) and len(sequence) * count > _MAX_RESULT_LENGTH:
                raise ConditionError(f"the result would be longer than {_MAX_RESULT_LENGTH} characters or items")
    if isinstance(op, ast.Mod) and isinstance(left, (str, bytes)):
        # Formatting, not a remainder: a field width ('%01000000000d' % 0)
        # builds any length, and a condition never needs it.
        raise ConditionError("% formatting of text is not allowed in a condition (% is the remainder of numbers)")
    if isinstance(op, ast.Add) and isinstance(left, (str, list, tuple)) and isinstance(right, (str, list, tuple)):
        if len(left) + len(right) > _MAX_RESULT_LENGTH:
            raise ConditionError(f"the result would be longer than {_MAX_RESULT_LENGTH} characters or items")


def _binary(node, context):
    left, right = _evaluate(node.left, context), _evaluate(node.right, context)
    if isinstance(node.op, ast.Pow) and abs(right) > _MAX_POWER_EXPONENT:
        raise ConditionError(f"exponent {right} is too large")
    if isinstance(node.op, ast.Mult):
        for sequence, count in ((left, right), (right, left)):
            if isinstance(sequence, (str, list, tuple)) and isinstance(count, int) and count > _MAX_REPEAT:
                raise ConditionError(f"repeats a text or list more than {_MAX_REPEAT} times")
    _check_result_size(node.op, left, right)
    return _BINARY[type(node.op)](left, right)


def _boolean(node, context):
    is_and = isinstance(node.op, ast.And)
    value = None
    for operand in node.values:
        value = _evaluate(operand, context)
        if bool(value) != is_and:
            return value
    return value


def _compare(node, context):
    left = _evaluate(node.left, context)
    for op, comparator in zip(node.ops, node.comparators):
        right = _evaluate(comparator, context)
        if not _COMPARE[type(op)](left, right):
            return False
        left = right
    return True


_EVALUATORS = {
    ast.Constant: lambda node, context: node.value,
    ast.Name: _name,
    ast.Subscript: lambda node, context: _evaluate(node.value, context)[_evaluate(node.slice, context)],
    ast.Slice: _slice,
    ast.Tuple: _sequence,
    ast.List: _sequence,
    ast.BinOp: _binary,
    ast.UnaryOp: lambda node, context: _UNARY[type(node.op)](_evaluate(node.operand, context)),
    ast.BoolOp: _boolean,
    ast.Compare: _compare,
    ast.IfExp: lambda node, context: _evaluate(node.body if _evaluate(node.test, context) else node.orelse, context),
}


def _evaluate(node: ast.AST, context: dict[str, Any]) -> Any:
    evaluator = _EVALUATORS.get(type(node))
    if evaluator is None:  # unreachable after parse_condition
        raise ConditionError(f"{type(node).__name__} is not allowed in a condition")
    return evaluator(node, context)
