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

"""How a spacecraft's flight software speaks to NASA cFS
(``SpacecraftConfig.cfs``, schema 47, decision CFS-19).

* ``interval_s`` and ``messages``: how often each port of the flight
  software goes to the Software Bus, with which message ID, and which do not
  go. ``cfs describe`` lists the names of the ports of a scenario.
* ``telemetry_base`` and ``command_base``: the first message IDs, as cFS
  writes them.
* ``limits``: whether the mode changes are decided by the app or by the Limit
  Checker app (LC) of cFS, and how often LC looks at them.
* ``mission``: how the user's cFS counts its time (its mission
  configuration), so that it shows the time of the scenario.

Whether a run is on a Software Bus, and its ports, belong to the run and are
not here: a scenario from another person never opens a port and never
commands a cFS. Without this block the values are those of the sample
mission of cFS. It changes no result of a run, with one exception: with
``limits.decided_by`` ``cfs``, a run needs a cFS, and its commands make the
mode changes.

Pure data and checks, no Basilisk import. ``cfs.flight_software`` and
``cfs.session`` use it.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime

from .base import ScenarioValidationError, _is_finite_number, _require
from .flight_software import ANY_MODE

DEFAULT_INTERVAL_S = 1.0  # [s]
LONGEST_INTERVAL_S = 1.0e7  # [s]
SAMPLE_EPOCH, SAMPLE_LEAP_SECONDS = "1980-01-01T00:00:00", 37  # of the sample mission of cFS
TIME_SCALES = ("TAI", "UTC")
DECIDERS = ("app", "cfs")  # who decides the mode changes
SAMPLE_SEQUENCES, MOST_SEQUENCES = 4, 176  # relative sequences of SC in the sample mission; actionpoints of LC
LARGEST_LIMIT = 3.4e38  # of a number of 32 bits
_HEX = re.compile(r"0x[0-9A-Fa-f]{4}")
_PORT = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}")
#: Version 1 of the cFS message ID: bit 0x0800 says that the message has a secondary header, bit 0x1000 a command.
_FIRST, _LAST = {"telemetry": 0x0800, "commands": 0x1800}, 0x7FF


@dataclass
class CfsMessageConfig:
    """One port of the flight software on the bus, when not as the others."""

    message: str  # the port's name, such as reactionWheels_rwSpeedOutMsg
    id: str | None = None  # its message ID in cFS, such as 0x0A13; None: the next free one
    interval_s: float | None = None  # [s] of the simulation between two of them; 0: one in each step; None: as the others
    sent: bool = True  # False: it does not go to cFS

    def validate(self, where: str) -> None:
        _require(isinstance(self.message, str) and _PORT.fullmatch(self.message) is not None,
                 f"{where}.message {self.message!r} is no port of a flight software: 'cfs describe' lists them")
        if self.id is not None:
            _require_id(self.id, "telemetry", f"{where}.id")
        if self.interval_s is not None:
            _require_interval(self.interval_s, where)
        _require(isinstance(self.sent, bool), f"{where}.sent must be true or false")


@dataclass
class CfsMissionConfig:
    """How the user's cFS counts its time."""

    epoch: str = SAMPLE_EPOCH  # the date and time at which its seconds are 0
    time_scale: str = "TAI"  # TAI or UTC: whether its seconds have the leap seconds in them
    leap_seconds: int = SAMPLE_LEAP_SECONDS  # [s] TAI - UTC in its configuration; not used with UTC

    def validate(self, where: str) -> None:
        try:
            told = isinstance(self.epoch, str) and datetime.fromisoformat(self.epoch).tzinfo is None
        except ValueError:
            told = False
        _require(told, f"{where}.epoch {self.epoch!r} must be a date and time such as {SAMPLE_EPOCH}")
        _require(self.time_scale in TIME_SCALES, f"{where}.time_scale must be one of {', '.join(TIME_SCALES)}")
        _require(isinstance(self.leap_seconds, int) and not isinstance(self.leap_seconds, bool) and 0 <= self.leap_seconds <= 100,
                 f"{where}.leap_seconds must be a whole number from 0 to 100")


@dataclass
class CfsLimitsConfig:
    """The mode changes (``flight_software.transitions``) as limits of cFS."""

    decided_by: str = "app"  # app: the run decides the mode changes; cfs: the app LC of cFS does, so a run needs a cFS
    sample_s: float = 1.0  # [s] of the simulation between two looks of LC at the limits
    sequences: int = SAMPLE_SEQUENCES  # how many relative sequences the user's cFS has (SC_NUMBER_OF_RTS)

    def validate(self, where: str) -> None:
        _require(self.decided_by in DECIDERS, f"{where}.decided_by must be one of {', '.join(DECIDERS)}")
        _require(_is_finite_number(self.sample_s) and 0.0 < self.sample_s <= LONGEST_INTERVAL_S,
                 f"{where}.sample_s must be more than 0 s and at most {LONGEST_INTERVAL_S:g} s")
        _require(isinstance(self.sequences, int) and not isinstance(self.sequences, bool) and 1 <= self.sequences <= MOST_SEQUENCES,
                 f"{where}.sequences must be a whole number from 1 to {MOST_SEQUENCES}")


@dataclass
class CfsConfig:
    """A spacecraft on the Software Bus of cFS (module docstring)."""

    interval_s: float = DEFAULT_INTERVAL_S  # [s] of the simulation between two messages of a port; 0: one in each step
    telemetry_base: str = "0x0A00"  # the first message ID of the telemetry; the ports start 0x10 after it
    command_base: str = "0x1A00"  # the message ID of the commands to the flight software
    mission: CfsMissionConfig = field(default_factory=CfsMissionConfig)  # how the user's cFS counts its time
    messages: list = field(default_factory=list)  # CfsMessageConfig: the ports that differ
    limits: CfsLimitsConfig = field(default_factory=CfsLimitsConfig)  # the mode changes as limits of cFS

    @property
    def empty(self) -> bool:
        return self == CfsConfig()

    def validate(self, where: str) -> None:
        _require_interval(self.interval_s, where)
        for name, kind in (("telemetry_base", "telemetry"), ("command_base", "commands")):
            _require_id(getattr(self, name), kind, f"{where}.{name}")
            _require(getattr(self, name).endswith("00"), f"{where}.{name} must end with 00, for example "
                                                         f"0x{_FIRST[kind] + 0x200:04X}")
        self.mission.validate(f"{where}.mission")
        self.limits.validate(f"{where}.limits")
        for index, message in enumerate(self.messages):
            message.validate(f"{where}.messages[{index}]")
        for key in ("message", "id"):
            values = [str(getattr(message, key)).upper() for message in self.messages if getattr(message, key) is not None]
            twice = next((value for value in values if values.count(value) > 1), None)
            shown = next((getattr(message, key) for message in self.messages if str(getattr(message, key)).upper() == twice), None)
            _require(twice is None, f"{where}.messages: {shown} is there more than once")


def _require_id(value, kind: str, where: str) -> None:
    first = _FIRST[kind]
    _require(isinstance(value, str) and _HEX.fullmatch(value) is not None and first <= int(value, 16) <= first + _LAST,
             f"{where} {value!r} must be a message ID of cFS for {kind}, from 0x{first:04X} to 0x{first + _LAST:04X}")


def _require_interval(value, where: str) -> None:
    _require(_is_finite_number(value) and 0.0 <= value <= LONGEST_INTERVAL_S,
             f"{where}.interval_s must be in [0, {LONGEST_INTERVAL_S:g}] s")


def require_cfs(scenario) -> None:
    """Raise when a run without cFS would have no mode changes, because the scenario says that cFS decides them."""
    for sc in scenario.spacecraft:
        if sc.cfs is not None and sc.cfs.limits.decided_by == "cfs":
            raise ScenarioValidationError(f"{sc.name}: cFS decides the mode changes of this scenario (cfs.limits.decided_by), and "
                                          "this run has no cFS. Connect one, or set the field to app")


def validate_spacecraft(sc) -> None:
    """Check ``sc``'s block, when it has one."""
    if sc.cfs is None:
        return
    sc.cfs.validate(f"{sc.name}: cfs")
    if sc.cfs.limits.decided_by == "cfs":
        problem = limits_problem(sc.flight_software, sc.cfs.limits)
        _require(not problem, f"{sc.name}: cfs.limits.decided_by is cfs, but {problem}")


@dataclass(frozen=True)
class Limit:
    """One mode change from one mode, as cFS has it: an actionpoint of LC and a relative sequence of SC."""

    number: int  # of the actionpoint, from 0; that of its sequence is one more
    transition: int  # its place in flight_software.transitions
    from_mode: int  # the number of the mode in which it applies
    to_mode: int
    count: int  # LC decides when it has seen the signal past the value in so many looks, one after the other


def limits_of(section, config: CfsLimitsConfig) -> list[Limit]:
    """The mode changes of ``section`` (a ``FlightSoftwareConfig``). One that applies in any mode gives a limit for
    each mode that it can start from: LC then counts anew after another change, and SC cannot make a change that was
    decided in a mode that is over."""
    if section is None:
        return []
    names = section.mode_names()
    found: list[Limit] = []
    for place, change in enumerate(section.transitions):
        count = math.ceil(change.hold_s / config.sample_s - 1e-9) + 1
        for number, name in enumerate(names):
            if change.from_mode in (name, ANY_MODE) and name != change.to_mode:
                found.append(Limit(len(found), place, number, names.index(change.to_mode), count))
    return found


def limits_problem(section, config: CfsLimitsConfig) -> str:
    """Why cFS cannot decide the mode changes of ``section``; "" when it can."""
    found = limits_of(section, config)
    if not found:
        return "the flight software has no mode changes (flight_software.transitions)"
    if len(found) > config.sequences:
        return (f"its mode changes need {len(found)} relative sequences, one for each mode that a change can start from. "
                f"This cFS has {config.sequences} (cfs.limits.sequences). SC_NUMBER_OF_RTS in the configuration of its "
                "app SC gives more")
    if any(limit.count > 0xFFFF for limit in found):
        return "LC cannot count that far: make cfs.limits.sample_s larger or hold_s shorter"
    if any(abs(change.value) > LARGEST_LIMIT for change in section.transitions):
        return f"LC compares numbers of 32 bits, and a value is over {LARGEST_LIMIT:g}"
    return ""


def from_dict(data, where: str, record, records, fields_of) -> CfsConfig | None:
    """The block read from JSON, with the scenario reader's helpers."""
    if data is None:
        return None
    data = fields_of(data, where)
    data["mission"] = record(CfsMissionConfig, fields_of(data.get("mission") or {}, f"{where}.mission"), f"{where}.mission")
    data["limits"] = record(CfsLimitsConfig, fields_of(data.get("limits") or {}, f"{where}.limits"), f"{where}.limits")
    data["messages"] = records(CfsMessageConfig, data.get("messages", []), f"{where}.messages")
    return record(CfsConfig, data, where)


def compact(section: dict) -> dict:
    """The block as saved: only what differs from its defaults."""
    own = CfsConfig()
    out = {name: section[name] for name in ("interval_s", "telemetry_base", "command_base")
           if section.get(name, getattr(own, name)) != getattr(own, name)}
    for part, defaults in (("mission", own.mission), ("limits", own.limits)):
        differs = {name: value for name, value in (section.get(part) or {}).items() if value != getattr(defaults, name)}
        if differs:
            out[part] = differs
    if section.get("messages"):
        out["messages"] = [{key: value for key, value in message.items() if value is not None and (key, value) != ("sent", True)}
                           for message in section["messages"]]
    return out
