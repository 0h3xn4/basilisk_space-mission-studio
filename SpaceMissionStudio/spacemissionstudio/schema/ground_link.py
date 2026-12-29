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

"""What a spacecraft's ground link sends and what its flight software
program can be told (``SpacecraftConfig.ground_link``, schema 45, decision
GL-18).

* ``interval_s`` and ``packets``: how often each telemetry packet goes to
  the ground tool, and which do not go. ``ground-link describe`` lists the
  names of the packets of a scenario.
* ``commands``: names, units and ranges for the arguments of the commands
  that the flight software program of a SIL run takes. The program declares
  only the names of its commands and how many numbers each takes.

Whether a run has a ground link, and its port, belong to the run and are not
here: a scenario from another person never opens a port. Without this block
each packet goes once in each second of the simulation. It changes no result
of a run.

Pure data and checks, no Basilisk import. ``ground_link.description`` uses it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .base import _is_finite_number, _require
from .firmware import _COMMAND_NAME, MAX_COMMAND_ARGUMENTS

DEFAULT_INTERVAL_S = 1.0  # [s]
_LONGEST_INTERVAL_S = 1.0e7  # [s]
_IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")


@dataclass
class LinkPacketConfig:
    """How often one packet goes out, when not as the others."""

    packet: str  # the packet's name in the ground tool, such as WHEELS
    interval_s: float = DEFAULT_INTERVAL_S  # [s] of the simulation between two of them; 0: one in each step
    sent: bool = True  # False: the run does not send it, and the ground tool's file does not have it

    def validate(self, where: str) -> None:
        _require(isinstance(self.packet, str) and _IDENTIFIER.fullmatch(self.packet) is not None,
                 f"{where}.packet {self.packet!r} is no packet's name: 'ground-link describe' lists them")
        _require_interval(self.interval_s, where)
        _require(isinstance(self.sent, bool), f"{where}.sent must be true or false")


@dataclass
class CommandArgumentConfig:
    """One number that a command of the flight software program takes."""

    name: str  # its name in the ground tool: letters, digits and '_'
    unit: str = ""  # its unit in words, for the operator; empty: none
    minimum: float | None = None  # the lowest value the run accepts, in that unit; None: any
    maximum: float | None = None  # the highest value the run accepts, in that unit; None: any

    def validate(self, where: str) -> None:
        _require(isinstance(self.name, str) and _IDENTIFIER.fullmatch(self.name) is not None,
                 f"{where}.name {self.name!r} must be letters, digits and '_', starting with a letter, at most 64")
        _require(isinstance(self.unit, str) and len(self.unit) <= 32 and self.unit.isprintable(),
                 f"{where}.unit must be a text of at most 32 characters")
        for key in ("minimum", "maximum"):
            value = getattr(self, key)
            _require(value is None or _is_finite_number(value), f"{where}.{key} must be a finite number or null")
        _require(self.minimum is None or self.maximum is None or self.minimum <= self.maximum,
                 f"{where}: minimum {self.minimum} is over maximum {self.maximum}")


@dataclass
class ProgramCommandConfig:
    """A command of the flight software program: what its numbers are."""

    command: str  # its name in the program
    arguments: list = field(default_factory=list)  # CommandArgumentConfig: each number, in the program's order

    def validate(self, where: str) -> None:
        _require(isinstance(self.command, str) and _COMMAND_NAME.fullmatch(self.command) is not None,
                 f"{where}.command {self.command!r} must be letters, digits, '_' and '.', starting with a letter")
        _require(1 <= len(self.arguments) <= MAX_COMMAND_ARGUMENTS,
                 f"{where}.arguments must have 1 to {MAX_COMMAND_ARGUMENTS} entries, one for each number")
        for index, argument in enumerate(self.arguments):
            argument.validate(f"{where}.arguments[{index}]")
        _require_distinct([argument.name for argument in self.arguments], f"{where}.arguments")


@dataclass
class GroundLinkConfig:
    """A spacecraft's packets and command table (module docstring)."""

    interval_s: float = DEFAULT_INTERVAL_S  # [s] of the simulation between two packets of a kind; 0: one in each step
    packets: list = field(default_factory=list)  # LinkPacketConfig: the packets that differ from it
    commands: list = field(default_factory=list)  # ProgramCommandConfig: the flight software program's commands

    @property
    def empty(self) -> bool:
        return self.interval_s == DEFAULT_INTERVAL_S and not self.packets and not self.commands

    def validate(self, where: str) -> None:
        _require_interval(self.interval_s, where)
        for name, key in (("packets", "packet"), ("commands", "command")):
            entries = getattr(self, name)
            for index, entry in enumerate(entries):
                entry.validate(f"{where}.{name}[{index}]")
            _require_distinct([getattr(entry, key) for entry in entries], f"{where}.{name}")


def _require_interval(value, where: str) -> None:
    _require(_is_finite_number(value) and 0.0 <= value <= _LONGEST_INTERVAL_S,
             f"{where}.interval_s must be in [0, {_LONGEST_INTERVAL_S:g}] s")


def _require_distinct(names: list[str], where: str) -> None:
    twice = next((name for name in names if names.count(name) > 1), None)
    _require(twice is None, f"{where}: {twice} is there more than once")


def validate_spacecraft(sc) -> None:
    """Check ``sc``'s block, when it has one."""
    if sc.ground_link is not None:
        sc.ground_link.validate(f"{sc.name}: ground_link")


def from_dict(data, where: str, record, records, fields_of) -> GroundLinkConfig | None:
    """The block read from JSON, with the scenario reader's helpers."""
    if data is None:
        return None
    data = fields_of(data, where)
    data["packets"] = records(LinkPacketConfig, data.get("packets", []), f"{where}.packets")
    data["commands"] = records(ProgramCommandConfig, data.get("commands", []), f"{where}.commands")
    for index, command in enumerate(data["commands"]):
        command.arguments = records(CommandArgumentConfig, command.arguments, f"{where}.commands[{index}].arguments")
    return record(GroundLinkConfig, data, where)


def compact(section: dict) -> dict:
    """The block as saved: only what differs from its defaults."""
    out = {name: section[name] for name in ("packets", "commands") if section.get(name)}
    if section.get("interval_s", DEFAULT_INTERVAL_S) != DEFAULT_INTERVAL_S:
        out["interval_s"] = section["interval_s"]
    if "commands" in out:
        out["commands"] = [{"command": command["command"], "arguments": [
            {key: value for key, value in argument.items() if key == "name" or value not in (None, "")}
            for argument in command["arguments"]]} for command in out["commands"]]
    return out
