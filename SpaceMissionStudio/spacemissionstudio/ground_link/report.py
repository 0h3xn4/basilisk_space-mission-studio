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
"""What the ground link of a run did, for a person: its packets and its
commands. The window shows it while the run goes on
(``GroundLinkSession.reports``) and after it, and the run store keeps it.

:func:`decode` reads the values out of a packet. The run does not wait for
it: the link in C++ keeps a copy of the last packet of each kind.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .commands import REASONS
from .model import CommandType, Description, Packet, Value

#: The bytes in front of a packet's values: header, time code, simulation time, and whether the messages are written.
_TIME_AT, _VALUES_AT = 14, 23
#: Over UDP nobody can know whether a ground tool receives; "repeating": no ground tool, only the commands of a record.
STATES = ("waiting", "connected", "sending", "repeating", "closed")


@dataclass(frozen=True)
class PacketSeen:
    """One kind of packet of a run."""

    apid: int
    name: str
    interval_s: float | None  # [s] of the simulation; 0: each step; None: when there is a reason
    sent: int
    last_s: float | None = None  # [s] from the start of the run: the last one, also when it did not go out


@dataclass(frozen=True)
class CommandSeen:
    """One command that came to a run, or that it repeated."""

    time_s: float  # [s] from the start of the run: the step that took it
    name: str
    arguments: tuple[str, ...]
    refused: str = ""  # why, for a person; "": it was accepted


@dataclass(frozen=True)
class LinkReport:
    """What the link of one spacecraft did."""

    spacecraft: str
    port: int | None
    packets_sent: int
    packets_not_sent: int
    closed_slow: int  # connections that ended because the ground tool was too slow
    closed_invalid: int  # and because it sent bytes that are no packet
    commands_accepted: int = 0
    commands_refused: int = 0
    commands_late: int = 0  # that came after the last step; known once the session is closed
    commands_not_reached: int = 0  # of the record that the run repeats, after its last step
    record: str = ""  # the commands that acted, a line each
    transport: str = ""
    state: str = "closed"  # one of STATES
    repeats: bool = False  # the run repeated the commands of a record
    packets: tuple[PacketSeen, ...] = ()
    commands: tuple[CommandSeen, ...] = ()  # the last of them (GroundLink::CommandsKept)

    @property
    def notes(self) -> list[str]:
        """What went another way than the user may expect, a sentence each."""
        found = [text.format(count) for count, text in (
            (self.closed_slow, "The link closed the connection {} time(s): the ground tool read more slowly than the run sends."),
            (self.closed_invalid, "The link closed the connection {} time(s): the ground tool sent bytes that are no space "
                                  "packet."),
            (self.commands_late, "{} command(s) came after the last step and did nothing."),
        ) if count]
        if self.transport == "udp":
            found.append("Over UDP the run cannot see whether a packet arrived: compare with the sequence counts in the "
                         "ground tool.")
        if self.repeats and self.commands_not_reached:
            found.append(f"{self.commands_not_reached} command(s) of the record are after the end of this run.")
        return found

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> LinkReport:
        """The report from JSON. Raises TypeError or ValueError when it is none."""
        packets = tuple(PacketSeen(**packet) for packet in data.get("packets", ()))
        commands = tuple(CommandSeen(**{**command, "arguments": tuple(map(str, command["arguments"]))})
                         for command in data.get("commands", ()))
        return cls(**{**data, "packets": packets, "commands": commands})


def packets_seen(description: Description, link, interval_s: float | None = None) -> tuple[PacketSeen, ...]:
    """The packets of ``description`` in ``link``, a ``GroundLink`` of the extension. ``interval_s``: of the run, when it
    is not that of the scenario."""
    return tuple(PacketSeen(packet.apid, packet.name,
                            packet.interval_s if interval_s is None or packet.interval_s is None else interval_s, link.packetsOf(packet.apid),
                            time_of(bytes.fromhex(link.lastPacketOf(packet.apid)))) for packet in description.packets)


def commands_seen(description: Description, text: str) -> tuple[CommandSeen, ...]:
    """The lines of ``GroundLink.lastCommands``."""
    types = dict(enumerate(description.commands, start=1))
    return tuple(_command(types, line) for line in text.splitlines())


def _command(types: dict[int, CommandType], line: str) -> CommandSeen:
    refusal, bad, code, time_ns, _name, _count, *numbers = line.split(" ")
    reason = REASONS[int(refusal)]
    kind = types.get(int(code)) if reason != "OTHER_DESCRIPTION" else None  # there the code can mean another command
    arguments = kind.arguments if kind is not None else ()
    shown = []
    for argument, text in zip(arguments, numbers):
        number = float(text)
        choices = argument.choices
        value = choices[int(number)] if choices and 0 <= number < len(choices) else f"{number:.10g}"
        shown.append(f"{argument.name} {value}{f' {argument.unit}' if argument.unit else ''}")
    return CommandSeen(int(time_ns) / 1e9, kind.name if kind is not None else "-" if reason == "NOT_A_COMMAND" else f"code {code}", tuple(shown),
                       _refused(reason, arguments, int(bad), numbers))


def _refused(reason: str, arguments, bad: int, numbers: list[str]) -> str:
    if reason == "NONE":
        return ""
    if reason == "OUT_OF_RANGE" and 0 < bad <= min(len(arguments), len(numbers)):
        argument = arguments[bad - 1]
        allowed = argument.choices or tuple(f"{bound:.10g}" for bound in argument.bounds)
        return f"{argument.name} is {float(numbers[bad - 1]):.10g}, allowed {allowed[0]} to {allowed[-1]}"
    return {
        "NOT_A_COMMAND": "It is no command packet of this link",
        "UNKNOWN_COMMAND": "This run has no such command",
        "WRONG_LENGTH": "Its length is not that of the command",
        "OUT_OF_RANGE": "An argument is out of its range",
        "OTHER_DESCRIPTION": "The ground tool has the files of another scenario. Write the files again and load them",
        "REFUSED_BY_THE_PROGRAM": "The flight software program refused it",
        "COMMANDS_OFF": "This run takes no commands",
    }[reason]


def time_of(data: bytes) -> float | None:
    """When a packet was made [s from the start of the run]; None for no packet."""
    return int.from_bytes(data[_TIME_AT:_TIME_AT + 8], "big") / 1e9 if len(data) >= _VALUES_AT else None


def decode(packet: Packet, data: bytes) -> list[tuple[Value, str]]:
    """Each value of ``packet`` in ``data``, as a ground tool shows it; ``-``
    for a value that no message has yet. ``[]`` for no packet."""
    if len(data) != _VALUES_AT + sum(value.octets for value in packet.values):
        return []
    written, at, found = data[_VALUES_AT - 1] == 1, _VALUES_AT, []
    for value in packet.values:
        found.append((value, _text(value, data[at:at + value.octets]) if written else "-"))
        at += value.octets
    return found


def _text(value: Value, data: bytes) -> str:
    if value.is_text:
        return data.rstrip(b"\0").decode("utf-8", "replace")
    number = np.frombuffer(data, dtype=np.dtype(value.kind).newbyteorder(">"))[0].item()
    if value.meanings:
        return value.meanings[number] if number < len(value.meanings) else str(number)
    return f"{number:.9g}" if isinstance(number, float) else str(number)
