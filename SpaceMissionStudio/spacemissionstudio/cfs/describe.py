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

"""What a user sees and does without a run: the list of messages and
commands, the test of the connection, and one command."""

from __future__ import annotations

import struct
from contextlib import contextmanager
from dataclasses import dataclass, replace

from ..fsw_export.packets import SCALARS
from . import control, flight_software, messages
from .control import CfsStatus
from .errors import CfsError
from .flight_software import FlightSoftware


def describe(scenario, spacecraft: str | None = None, model_base_dir: str | None = None,
             program: str | None = None) -> FlightSoftware:
    """What a run of ``scenario`` has for cFS. ``program``: the flight
    software program of a SIL run; it is started, asked which commands it
    takes, and ended."""
    from ..ground_link.description import built
    from .session import spacecraft_of

    name = spacecraft_of(scenario, spacecraft)
    service = built(scenario, model_base_dir, {name: str(program)} if program else None)
    return flight_software.read(service, name, flight_software.graph_of(service, name))


def lines(software: FlightSoftware) -> list[str]:
    """``software`` for a person."""
    found = [f"{software.spacecraft} on the Software Bus of cFS", "Messages to cFS:"]
    found += [f"  0x{software.telemetry_base + number:04X}  {name:<40} {text}" for number, name, text in (
        (messages.HOUSEKEEPING, "SMS_HK", "counters, mode"), (messages.MONITOR, "SMS_MONITOR", "what the mode changes look at, for the app LC"),
        (messages.EVENT, "SMS_EVENT", "the answer to a command"),
        (messages.PARAMETER, "SMS_PARAMETER", "the value of a parameter"))]
    found += [f"  0x{port.id:04X}  {port.name:<40} {port.message_type}, {port.octets} octets, {port.direction}"
              for port in software.ports]
    found += [f"  no message for {text}" for text in software.left_out]
    found.append(f"Commands from cFS, message ID 0x{software.command_base:04X}:")
    for code, name, _layout, arguments in software.commands:
        found.append(f"  {code}  {name:<20} {', '.join(arguments)}" + ("" if software.takes(name) else "  (not in this run)")
                     + ("  (of the program)" if code >= messages.FIRST_PROGRAM_COMMAND else ""))
    for title, names in (("Modes", software.modes), ("Devices", software.devices)):
        if names:
            found += [f"{title}:", *(f"  {number}  {name}" for number, name in enumerate(names))]
    if software.wheels:
        found.append(f"Wheels: 0 to {software.wheels - 1}")
    if software.parameters:
        found.append("Parameters:")
        found += [f"  {each.number}  {each.name:<40} {each.value:.10g} {each.unit}".rstrip()
                  + ("  (needs RESET after it)" if each.needs_reset else "") for each in software.parameters]
    return found


def status(link=None) -> CfsStatus:
    """Whether cFS answers. Raises :class:`CfsError` when its port is in use here."""
    from .session import CfsLink, open_bus

    link = link or CfsLink()
    bus = open_bus(link)
    try:
        return control.status(bus, link.command_port, link.telemetry_port, link.connect_s)
    finally:
        bus.close()


def send(command: str, arguments: list, link=None, command_base: int = messages.COMMAND_BASE) -> None:
    """One command to cFS. ``command``: the name of one of the adapter, for
    the run that is connected; or ``"0x1808:0"``, a message ID and a function
    code of any app, whose arguments are octets as hexadecimal digits; or
    ``"32"``, the function code of a command of the user's own program.
    ``command_base``: the message ID of the adapter, when the scenario has
    another one."""
    identifier, separator, function = command.partition(":")
    try:
        if separator:
            number, code, octets = int(identifier, 16), int(function), bytes.fromhex("".join(map(str, arguments)))
        else:
            number = command_base
            code, octets = messages.command_arguments(command, [float(argument) for argument in arguments])
    except ValueError as error:
        raise CfsError(f"{command}: {error}") from None
    if not 0x1800 <= number <= 0x1FFF or not 0 <= code <= 127:
        raise CfsError(f"{command}: a command has a message ID from 0x1800 to 0x1FFF and a function code from 0 to 127")
    with _sending(link) as bus:
        bus.command(number, code, octets.hex())


def start_plan(link=None) -> None:
    """The app SC loads the stored commands of the plan and starts them, for the run that is connected. It takes about
    3 s, and the events of the run say how it went."""
    with _sending(link) as bus:
        control.start_plan(bus)


@contextmanager
def _sending(link):
    """To cFS during a run, which has the port of the telemetry."""
    from .session import CfsLink, open_bus

    link = link or CfsLink()
    if control.port_state(link.command_port) == "free":
        raise CfsError(f"cFS does not answer at {control.ADDRESS}, port {link.command_port}. Start core-cpu1, then try again.")
    bus = open_bus(replace(link, copy_port=None), listen=False)
    try:
        yield bus
    finally:
        bus.close()


@dataclass(frozen=True)
class ValueSeen:
    """One number or text in a message, for a person."""

    name: str
    text: str
    unit: str
    description: str


def values(software: FlightSoftware, message_id: int, octets: bytes) -> list[ValueSeen]:
    """What a message of the link has; [] for a message of another app, or one that is too short."""
    fields = _fields_of(software, message_id)
    size = max((offset + _size(kind, count) for _, kind, count, offset, _, _ in fields), default=0)
    if not fields or len(octets) < size:
        return []
    found = []
    for name, kind, count, offset, unit, description in fields:
        if kind == "text":
            text = octets[offset:offset + count].split(b"\0")[0].decode("ascii", "replace")
            found.append(ValueSeen(name, text, "", description))
            continue
        numbers = struct.unpack_from(f"<{count}{SCALARS[kind][0]}", octets, offset)
        names = [name] if count == 1 else [f"{name}[{place}]" for place in range(count)]
        found += [ValueSeen(each, f"{number:.10g}", unit, description) for each, number in zip(names, numbers)]
    return found


def _size(kind: str, count: int) -> int:
    return count if kind == "text" else count * SCALARS[kind][1] // 8


def _fields_of(software: FlightSoftware, message_id: int) -> list[tuple]:
    """(name, kind, count, place in the message, unit, description) of each field."""
    for number, _name, _text, fields in messages.LINK_MESSAGES:
        if message_id == software.telemetry_base + number:
            found, at = [], messages.TELEMETRY_HEADER
            for name, kind, count, meaning in fields:
                found.append((name, kind, count, at, "", meaning))
                at += _size(kind, count)
            return found
    port = next((port for port in software.ports if port.id == message_id), None)
    if port is None:
        return []
    return [(each.field.name, each.field.kind, each.field.count, messages.TELEMETRY_HEADER + each.field.offset, each.unit,
             each.description) for each in port.fields]
