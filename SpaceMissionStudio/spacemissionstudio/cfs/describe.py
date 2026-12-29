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

import copy
from dataclasses import replace

from . import control, flight_software, messages
from .control import CfsStatus
from .errors import CfsError
from .flight_software import FlightSoftware


def describe(scenario, spacecraft: str | None = None, model_base_dir: str | None = None,
             telemetry_base: int = messages.TELEMETRY_BASE) -> FlightSoftware:
    """What a run of ``scenario`` has for cFS."""
    from ..engine.service import SimulationService
    from .session import spacecraft_of

    name = spacecraft_of(scenario, spacecraft)
    service = SimulationService(copy.deepcopy(scenario), model_base_dir=model_base_dir)
    service.build(initialize=False)
    return flight_software.read(service, name, flight_software.graph_of(service, name), telemetry_base)


def lines(software: FlightSoftware, command_base: int = messages.COMMAND_BASE,
          telemetry_base: int = messages.TELEMETRY_BASE) -> list[str]:
    """``software`` for a person."""
    found = [f"{software.spacecraft} on the Software Bus of cFS", "Messages to cFS:"]
    found += [f"  0x{telemetry_base + number:04X}  {name:<40} {text}" for number, name, text in (
        (messages.HOUSEKEEPING, "SMS_HK", "counters, mode"), (messages.EVENT, "SMS_EVENT", "the answer to a command"),
        (messages.PARAMETER, "SMS_PARAMETER", "the value of a parameter"))]
    found += [f"  0x{port.id:04X}  {port.name:<40} {port.message_type}, {port.octets} octets, {port.direction}"
              for port in software.ports]
    found += [f"  no message for {text}" for text in software.left_out]
    found.append(f"Commands from cFS, message ID 0x{command_base:04X}:")
    for code, name, _layout, arguments in messages.ADAPTER_COMMANDS:
        found.append(f"  {code}  {name:<20} {', '.join(arguments)}" + ("" if software.takes(name) else "  (not in this run)"))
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


def send(command: str, arguments: list, link=None) -> None:
    """One command to cFS. ``command``: the name of one of the adapter, for
    the run that is connected; or ``"0x1808:0"``, a message ID and a function
    code of any app, whose arguments are octets as hexadecimal digits."""
    from .session import CfsLink, open_bus

    link = link or CfsLink()
    identifier, separator, function = command.partition(":")
    try:
        if separator:
            number, code, octets = int(identifier, 16), int(function), bytes.fromhex("".join(map(str, arguments)))
        else:
            number = link.command_base
            code, octets = messages.command_arguments(command, [float(argument) for argument in arguments])
    except ValueError as error:
        raise CfsError(f"{command}: {error}") from None
    if not 0x1800 <= number <= 0x1FFF or not 0 <= code <= 127:
        raise CfsError(f"{command}: a command has a message ID from 0x1800 to 0x1FFF and a function code from 0 to 127")
    if not control.port_is_used(link.command_port):
        raise CfsError(f"cFS does not answer at {control.ADDRESS}, port {link.command_port}. Start core-cpu1, then try again.")
    bus = open_bus(replace(link, copy_port=None), listen=False)  # the run has the port of the telemetry
    try:
        bus.command(number, code, octets.hex())
    finally:
        bus.close()
