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

"""What a run gives to cFS: the ports, parameters and modules of the flight
software, read from the built simulation (``fsw_export.capture``).

A port is a message between the flight software and the rest of the run. It
goes to cFS as it is in memory. A parameter is a number that the scenario
sets in a module (``fsw_export.traceability``); a command can change it.
"""

from __future__ import annotations

import ctypes
import math
import struct
from dataclasses import dataclass
from datetime import datetime

from ..fsw_export import cdecl, sources
from ..fsw_export.capture import CaptureError, read_graph
from ..fsw_export.catalog import MODULES
from ..fsw_export.documents import payload_descriptions, payload_units
from ..fsw_export.model import leaves
from ..fsw_export.packets import PacketField
from ..schema.cfs import CfsConfig, CfsMissionConfig
from .errors import CfsError
from .messages import (ADAPTER_COMMANDS, ANY_MODE, FIRST_PORT, FIRST_PROGRAM_COMMAND, LARGEST, LAST_FUNCTION_CODE, PARAMETER,
                       TELEMETRY_HEADER, check_bases)

_POINTER = 8  # [octets]
_LARGEST_TIME_S = 2 ** 32  # [s] cFS counts its seconds in 32 bits
#: The octets of the numbers that a module's settings can have. Only a "double" is a parameter here.
_OCTETS = {"double": 8, "uint64_t": 8, "int64_t": 8, "float": 4, "int": 4, "int32_t": 4, "uint32_t": 4, "boolean_t": 4}


@dataclass(frozen=True)
class PortField:
    """One field of a port's message: scalars of one kind, one after the other."""

    field: PacketField
    unit: str
    description: str


@dataclass(frozen=True)
class PortMessage:
    """One port of the flight software as a message of cFS."""

    id: int
    name: str
    message_type: str  # the Basilisk message, for example "AttGuid"
    octets: int  # of its data
    direction: str  # "input", "output" or "telemetry", seen from the flight software
    producer: str  # the module that writes it, with its message
    interval_s: float  # [s] of the simulation between two of them; 0: one in each step
    fields: tuple[PortField, ...] = ()
    payload: int = 0  # address in the built run
    written: int = 0  # address of the flag that says whether it has been written


@dataclass(frozen=True)
class Parameter:
    """One number that SET_PARAMETER can change."""

    number: int
    name: str  # "<module>.<field>" or "<module>.<field>[<index>]"
    unit: str
    description: str
    value: float
    scenario_path: str
    needs_reset: bool  # the module reads it only in its reset function
    address: int = 0


@dataclass(frozen=True)
class FlightSoftware:
    """What the flight software of one spacecraft has for cFS."""

    spacecraft: str
    ports: tuple[PortMessage, ...]
    left_out: tuple[str, ...]  # ports without a message, and why
    parameters: tuple[Parameter, ...]
    modes: tuple[str, ...]  # the number of a mode is its place
    wheels: int  # that a command can take away
    devices: tuple[str, ...]
    can_disable: bool
    telemetry_base: int  # the first message ID of the telemetry
    command_base: int  # the message ID of the commands
    program: tuple = ()  # the commands of the user's own program (sil.contract.CommandSpec), from function code 32 on
    start_s: int = 0  # [s] what the clock of cFS shows at the start of the run

    @property
    def commands(self) -> tuple[tuple[int, str, str, tuple[str, ...]], ...]:
        """All commands, as in :data:`~.messages.ADAPTER_COMMANDS`; each argument of the program's is a ``d``."""
        return ADAPTER_COMMANDS + tuple(
            (FIRST_PROGRAM_COMMAND + number, each.name, "d" * each.arguments,
             tuple(f"argument_{place + 1}" for place in range(each.arguments))) for number, each in enumerate(self.program))

    def takes(self, command: str) -> bool:
        """Whether this run has what the adapter's ``command`` is for."""
        return bool({"DISABLE": self.can_disable, "SET_PARAMETER": self.parameters, "DUMP_PARAMETERS": self.parameters,
                     "SET_MODE": self.modes, "SET_WHEEL_AVAILABLE": self.wheels, "SET_DEVICE_POWER": self.devices,
                     }.get(command, True))


def seconds_at(mission: CfsMissionConfig, epoch_utc: str) -> int:
    """[s] what the clock of cFS shows at the start of a run."""
    seconds = (datetime.fromisoformat(epoch_utc.replace("Z", "")) - datetime.fromisoformat(mission.epoch)).total_seconds()
    seconds += mission.leap_seconds if mission.time_scale == "TAI" else 0
    if not 0 <= seconds < _LARGEST_TIME_S:
        raise CfsError(f"cFS has no time for {epoch_utc}: it counts from {mission.epoch} in 32 bits. Choose a later "
                       "epoch" if seconds < 0 else f"cFS has no time for {epoch_utc}: it is more than 136 years after "
                       f"{mission.epoch}")
    return round(seconds)


def config_of(scenario, spacecraft: str) -> CfsConfig:
    """What the scenario says about ``spacecraft`` and cFS; without a word, the values of the sample mission."""
    return next(each.cfs for each in scenario.spacecraft if each.name == spacecraft) or CfsConfig()


def read(service, spacecraft: str, graph) -> FlightSoftware:
    """The flight software in the run that ``service`` has built; ``graph`` is of :func:`graph_of`.

    The user's own program has its own commands. The modules of Basilisk then only show what it should do, so their
    parameters and modes and the wheels are no commands."""
    from ..ground_link.commands import devices, wheel_modules

    config = config_of(service.scenario, spacecraft)
    telemetry_base, command_base = int(config.telemetry_base, 16), int(config.command_base, 16)
    check_bases(telemetry_base, command_base)
    found, left_out = ports(graph, config)
    handle = service.spacecraft_handles[spacecraft]
    effector = handle.rw_state_effector
    wheels = len(effector.rwOutMsgs) if effector is not None and wheel_modules(service, spacecraft) else 0
    modes = tuple(handle.mode_manager.names) if handle.mode_manager is not None else ()
    values: tuple[Parameter, ...] = ()
    program: tuple = ()
    if spacecraft in service.sil_bridges:
        wheels, modes, program = 0, (), tuple(service.sil_bridges[spacecraft].declared)
        most = LAST_FUNCTION_CODE + 1 - FIRST_PROGRAM_COMMAND
        left_out += [f"the command {each.name} of the program: there are {most} function codes" for each in program[most:]]
        program = program[:most]
    else:
        values = tuple(parameters(graph))
    return FlightSoftware(spacecraft, tuple(found), tuple(left_out), values, modes, wheels,
                          tuple(name for name, _node, _power_w in devices(service, spacecraft)), can_disable(service, graph),
                          telemetry_base, command_base, program, seconds_at(config.mission, service.scenario.epoch_utc))


def graph_of(service, spacecraft: str):
    """The flight software of ``spacecraft`` in the run that ``service`` has built."""
    try:
        return read_graph(service, spacecraft, in_place=True)
    except CaptureError as error:
        raise CfsError(f"cFS cannot take part in this run: {error}") from None


def ports(graph, config: CfsConfig) -> tuple[list[PortMessage], list[str]]:
    """The messages of the ports, and why any port has none."""
    base, own = int(config.telemetry_base, 16), {message.message: message for message in config.messages}
    found, left_out = [], []
    for number, (port, direction, address, octets, written) in enumerate(_places(graph)):
        wanted = own.pop(port.name, None)
        if wanted is not None and not wanted.sent:
            left_out.append(f"{port.name}: the scenario says so")
            continue
        if octets + TELEMETRY_HEADER > LARGEST:
            left_out.append(f"{port.name} ({octets} octets): CI_LAB takes {LARGEST - TELEMETRY_HEADER} at most")
            continue
        message_id = base + FIRST_PORT + number if wanted is None or wanted.id is None else int(wanted.id, 16)
        interval_s = config.interval_s if wanted is None or wanted.interval_s is None else wanted.interval_s
        found.append(PortMessage(message_id, port.name, port.message_type, octets, direction, port.producer, interval_s,
                                 _fields(graph, port.message_type), address, written))
    if own:
        names = ", ".join(port.name for port, *_ in _places(graph))
        raise CfsError(f"the flight software has no port {', '.join(own)}. Its ports are: {names or 'none'}")
    _check_ids(found, base)
    return found, left_out


def _check_ids(found: list[PortMessage], base: int) -> None:
    """Each message has an ID of its own, also against those of the link."""
    if len(found) and max(port.id for port in found) > 0x0FFF or len(found) > 0x100 - FIRST_PORT:
        raise CfsError(f"the flight software has {len(found)} ports, more than the message IDs after 0x{base:04X}")
    taken = {base + number: "the link itself" for number in range(PARAMETER + 1)}
    for port in found:
        if port.id in taken:
            raise CfsError(f"0x{port.id:04X} is the message ID of {taken[port.id]} and of {port.name}. Give one of them another")
        taken[port.id] = port.name


def _fields(graph, message_type: str) -> tuple[PortField, ...]:
    units, texts = payload_units(message_type), payload_descriptions(message_type)
    found = []
    for offset, count, kind, name in leaves(graph.message_types[message_type].layout):
        field = PacketField(name, kind, count, offset)
        found.append(PortField(field, units.get(field.top_level, ""), texts.get(field.top_level, "")))
    return tuple(found)


def _places(graph):
    for port in graph.inputs:
        container, address, octets = graph.input_container[port.name]
        yield port, "input", address, octets, _written_flag(int(container.headerPointer.this))
    for kind, group in (("output", graph.outputs), ("telemetry", graph.telemetry)):
        for port in group:
            address, octets = graph.output_sizes[port.producer]
            yield port, kind, address, octets, _written_flag(int(graph.output_container[port.producer].header.this))


def _written_flag(header: int) -> int:
    """``isWritten`` in a ``MsgHeader`` (msgHeader.h): the second of its 64-bit numbers."""
    return header + 8


def can_disable(service, graph) -> bool:
    """Whether zeros in the outputs at the end of a step reach every
    actuator: each reader of an output runs before the output's writer, so
    it reads the value of the step before."""
    from ..fsw_export.capture import execution_tags

    order = {tag: place for place, tag in enumerate(execution_tags(service))}
    names = {name: str(module.ModelTag) for module in graph.fsw_models for name in (graph.names[id(module)],)}
    return bool(graph.outputs) and all(
        order[consumer.rsplit(".", 1)[0]] < order[names[port.producer.split(".")[0]]]
        for port in graph.outputs for consumer in port.consumers)


def parameters(graph) -> list[Parameter]:
    """The parameters of the modules, in the order of the run. Each address
    is checked: what is written through Basilisk must be there."""
    found: list[Parameter] = []
    for module, instance in zip(graph.fsw_models, graph.modules, strict=True):
        entry = MODULES[instance.python_name]
        fields = cdecl.parse_struct(sources.read_text(entry.header), entry.config_struct)
        places = _places_of_fields(module, fields, graph)
        live = _read_after_reset(entry)
        for param in instance.params:
            if param.scenario_path is None or param.c_type != "double" or param.name not in places:
                continue
            values = _flat(param.value)
            if not _is_there(module, param.name, places[param.name], values):
                continue
            for index, value in enumerate(values):
                name = f"{instance.name}.{param.name}" + (f"[{index}]" if param.dims else "")
                found.append(Parameter(len(found), name, param.unit, param.description.lstrip("- ").strip(), value, param.scenario_path,
                                       param.name not in live, places[param.name] + 8 * index))
    return found


def _flat(value) -> list[float]:
    if isinstance(value, (list, tuple)):
        return [number for part in value for number in _flat(part)]
    return [float(value)]


def _places_of_fields(module, fields, graph) -> dict[str, int]:
    """The address of each field of the module's settings, by the rules of C.
    Basilisk gives the address of a message or a structure itself."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging

    start = int(module.getConfig().this)
    places, at = {}, start
    macros = cdecl.integer_macros(sources.read_text("architecture/utilities/macroDefinitions.h"))
    for field in fields:
        if field.pointer:
            octets, align, count = _POINTER, _POINTER, 1
        elif field.c_type in _OCTETS:
            octets = align = _OCTETS[field.c_type]
            count = math.prod(cdecl.array_shape(field.dims, macros)) if field.dims else 1
        else:
            value = getattr(module, field.name)
            if field.dims or not hasattr(value, "this"):
                return places  # what comes after it is not known
            kind = field.message_type if field.is_message else field.c_type.removesuffix("MsgPayload")
            payload = getattr(messaging, f"{kind}MsgPayload").__dtype__.itemsize
            at = int(value.this)
            # A message in C has 48 octets of header and pointers around its data.
            octets, align, count = payload + (48 if field.is_message else 0), _POINTER, 1
        at = (at + align - 1) // align * align
        places[field.name] = at
        at += octets * count
    return places


def _is_there(module, name: str, address: int, values: list[float]) -> bool:
    """Whether the field is at ``address``: its values are, and a new one arrives there. Nothing is changed."""
    if ctypes.string_at(address, 8 * len(values)) != struct.pack(f"={len(values)}d", *values):
        return False
    before = getattr(module, name)
    other = [value + 1.0 for value in values]
    shape = before if isinstance(before, (list, tuple)) else None
    try:
        setattr(module, name, other[0] if shape is None else _shaped(other, shape))
        return ctypes.string_at(address, 8 * len(values)) == struct.pack(f"={len(values)}d", *other)
    finally:
        setattr(module, name, before)


def _shaped(values: list[float], like) -> list:
    if like and isinstance(like[0], (list, tuple)):
        width = len(values) // len(like)
        return [values[i * width:(i + 1) * width] for i in range(len(like))]
    return values


def _read_after_reset(entry) -> set[str]:
    """The fields that the module's code reads outside its reset function."""
    import re

    text = sources.read_text(entry.header.removesuffix(".h") + ".c")
    start = re.search(r"^void\s+Reset_\w+\([^)]*\)\s*\{", text, re.MULTILINE)
    if start is not None:
        depth, end = 1, start.end()
        while depth and end < len(text):
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            end += 1
        text = text[:start.start()] + text[end:]
    return set(re.findall(r"->\s*(\w+)", text))


def meaning(command: str, software: FlightSoftware) -> str:
    """``"SET_MODE 1"`` with the names of the spacecraft: ``"SET_MODE charge"``."""
    name, *numbers = command.split()
    try:
        first = int(numbers[0])
        if name == "SET_MODE":
            found = f"{software.modes[first]}"
            before = int(numbers[1]) if len(numbers) > 1 else ANY_MODE
            return f"{name} {found}" + ("" if before == ANY_MODE else f", only from {software.modes[before]}")
        if name == "SET_PARAMETER":
            parameter = software.parameters[first]
            return f"{name} {parameter.name} = {numbers[1]} {parameter.unit}".rstrip()
        if name == "SET_DEVICE_POWER":
            return f"{name} {software.devices[first]} {'on' if int(numbers[1]) else 'off'}"
        if name == "SET_WHEEL_AVAILABLE":
            return f"{name} wheel {first}, {'available' if int(numbers[1]) else 'not available'}"
    except (IndexError, ValueError):  # it was refused for this, or it has no arguments
        pass
    return command
