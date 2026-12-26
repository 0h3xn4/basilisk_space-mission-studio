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

"""The SIL transport contract, versions 1 to 3: frames and their payloads.

The normative description is ``SIL_CONTRACT.md`` (in
``fsw_export/templates/`` and in every export); this module and the C
harness (``generated/fsw_sil.c``) both implement it, and the tests check
each against the other. Pure Python, no Basilisk.

Every frame is a 28-byte little-endian header and a payload::

    offset  size  field
    0       4     magic "SMSL"
    4       2     contract version (1)
    6       2     frame type
    8       4     sequence number
    12      4     payload length in bytes (at most MAX_PAYLOAD)
    16      8     simulation time [ns]
    24      4     CRC-32 of the payload (as zlib.crc32)

Version 2 (slice FIL-43) adds variable-length ports to version 1: in
``HELLO`` each port has a flags byte after its layout hash (bit 0:
variable), and in a payload block a written variable port carries a
uint32 length and that many bytes. A program speaks the version of its
``HELLO``, and the simulation answers in it, so a version 1 program runs
as before.

Version 3 (FSW review slice SW-19) adds commands and events to version 2:
``HELLO`` ends with the commands the program takes, the simulation sends a
``COMMAND`` before the step it is due at and the program answers it with
``COMMAND_ACK``, and the program sends an ``EVENT`` whenever it has
something to say.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field
from enum import IntEnum
from collections.abc import Sequence

CONTRACT_VERSION = 1  # what a program without a variable-length port speaks
VARIABLE_VERSION = 2  # what a program with one speaks (slice FIL-43)
COMMAND_VERSION = 3  # what a program that takes commands or sends events speaks (slice SW-19)
CONTRACT_VERSIONS = (CONTRACT_VERSION, VARIABLE_VERSION, COMMAND_VERSION)
VARIABLE_FLAG = 1  # bit 0 of a port's flags in a version 2 HELLO
MAGIC = b"SMSL"
HEADER = struct.Struct("<4sHHIIQI")
HEADER_SIZE = HEADER.size  # 28 bytes
MAX_PAYLOAD = 16 * 1024 * 1024  # bytes
SESSION_VARIABLE = "SMS_SIL_TOKEN"  # the environment variable that carries the session token
TOKEN_LENGTH = 32  # hex characters
DIGEST_LENGTH = 64  # hex characters; all zeros when the flight software has no SpaceMissionStudio configuration
UNKNOWN_DIGEST = "0" * DIGEST_LENGTH
MAX_COMMANDS = 1024  # commands a program may declare
MAX_ARGUMENTS = 16  # numbers one command carries
SEVERITIES = ("debug", "info", "warning", "error")  # an event's, by its number


class FrameType(IntEnum):
    HELLO = 1  # flight software -> simulation: who it is and its ports
    HELLO_ACK = 2  # simulation -> flight software: the ports match
    RESET = 3  # simulation -> flight software: inputs written at reset; reset the flight software
    RESET_ACK = 4  # flight software -> simulation
    STEP = 5  # simulation -> flight software: this step's inputs; run one step
    OUTPUT = 6  # flight software -> simulation: the step's outputs and telemetry
    ERROR = 7  # either way: a message, then the sender closes
    BYE = 8  # simulation -> flight software, answered with BYE: the run is over
    COMMAND = 9  # simulation -> flight software, before a STEP: one command (version 3)
    COMMAND_ACK = 10  # flight software -> simulation: taken or refused (version 3)
    EVENT = 11  # flight software -> simulation, not answered: something happened (version 3)


class SilError(RuntimeError):
    """A SIL run cannot go on; the message says why."""


class ContractError(SilError):
    """A frame or handshake that does not follow the contract."""


@dataclass(frozen=True)
class Frame:
    type: FrameType
    seq: int
    time_ns: int
    payload: bytes = b""
    version: int = CONTRACT_VERSION


def encode_frame(frame: Frame) -> bytes:
    if len(frame.payload) > MAX_PAYLOAD:
        raise ContractError(f"payload of {len(frame.payload)} bytes is over the {MAX_PAYLOAD}-byte limit")
    return HEADER.pack(MAGIC, frame.version, int(frame.type), frame.seq & 0xFFFFFFFF, len(frame.payload),
                       frame.time_ns, zlib.crc32(frame.payload)) + frame.payload


def frame_version(header: bytes) -> int:
    """The contract version a frame's header names."""
    return struct.unpack_from("<H", header, 4)[0]


def _versions_text(versions: Sequence[int]) -> str:
    if len(versions) == 1:
        return f"version {versions[0]}"
    return "versions " + ", ".join(map(str, versions[:-1])) + f" and {versions[-1]}"


def decode_header(data: bytes, versions: Sequence[int] = CONTRACT_VERSIONS) -> tuple[FrameType, int, int, int, int]:
    """``(type, seq, length, time_ns, crc)``; raises :class:`ContractError`
    for a wrong magic, a contract version not in ``versions``, a wrong type
    or length."""
    magic, version, kind, seq, length, time_ns, crc = HEADER.unpack(data)
    if magic != MAGIC:
        raise ContractError(f"not a SIL frame (magic {magic!r}, expected {MAGIC!r})")
    if version not in versions:
        raise ContractError(f"the flight software speaks SIL contract version {version}; "
                            f"this SpaceMissionStudio speaks {_versions_text(versions)}")
    try:
        frame_type = FrameType(kind)
    except ValueError:
        raise ContractError(f"unknown frame type {kind}") from None
    if frame_type >= FrameType.COMMAND and version < COMMAND_VERSION:
        raise ContractError(f"{frame_type.name} needs SIL contract version {COMMAND_VERSION}, the session speaks "
                            f"version {version}")
    if length > MAX_PAYLOAD:
        raise ContractError(f"frame payload of {length} bytes is over the {MAX_PAYLOAD}-byte limit")
    return frame_type, seq, length, time_ns, crc


def check_crc(payload: bytes, crc: int) -> None:
    if zlib.crc32(payload) != crc:
        raise ContractError("frame payload fails its CRC-32")


# ----------------------------------------------------------------------------- HELLO


@dataclass(frozen=True)
class PortSpec:
    """One port as both sides describe it. A variable-length port (contract
    version 2) carries at most ``size`` bytes."""
    name: str
    message_type: str
    size: int  # bytes; a variable port's largest payload
    layout_hash: str  # 16 hex digits (fsw_export.model.layout_hash)
    variable: bool = False


@dataclass(frozen=True)
class CommandSpec:
    """A command the flight software takes (contract version 3)."""
    name: str
    arguments: int  # how many numbers it needs
    description: str = ""


@dataclass
class Hello:
    token: str  # what the simulation put in SESSION_VARIABLE
    name: str  # the flight software's own name
    config_digest: str  # 64 hex digits, or UNKNOWN_DIGEST
    rate_ns: int  # the step the flight software expects
    inputs: list[PortSpec] = field(default_factory=list)
    outputs: list[PortSpec] = field(default_factory=list)
    telemetry: list[PortSpec] = field(default_factory=list)
    version: int = CONTRACT_VERSION  # the contract version of its frame
    commands: list[CommandSpec] = field(default_factory=list)  # version 3


def needed_version(ports: Sequence[PortSpec]) -> int:
    """The contract version that ``ports`` need: 2 with a variable port."""
    return VARIABLE_VERSION if any(p.variable for p in ports) else CONTRACT_VERSION


def _short_text(text: str, what: str) -> bytes:
    data = text.encode("utf-8")
    if len(data) > 255:
        raise ContractError(f"{what} is longer than 255 bytes")
    return bytes([len(data)]) + data


def encode_hello(hello: Hello) -> bytes:
    if len(hello.token) != TOKEN_LENGTH or len(hello.config_digest) != DIGEST_LENGTH:
        raise ContractError("token or configuration digest has the wrong length")
    name = hello.name.encode("utf-8")
    if len(name) > 0xFFFF:
        raise ContractError("name is too long")
    out = bytearray(hello.token.encode("ascii") + struct.pack("<H", len(name)) + name)
    out += hello.config_digest.encode("ascii") + struct.pack("<QIII", hello.rate_ns, len(hello.inputs),
                                                             len(hello.outputs), len(hello.telemetry))
    for port in hello.inputs + hello.outputs + hello.telemetry:
        if len(port.layout_hash) != 16:
            raise ContractError(f"{port.name}: a layout hash has 16 hex digits")
        if port.variable and hello.version < VARIABLE_VERSION:
            raise ContractError(f"{port.name}: a variable-length port needs SIL contract version 2")
        out += _short_text(port.name, "a port name") + _short_text(port.message_type, "a message type")
        out += struct.pack("<I", port.size) + port.layout_hash.encode("ascii")
        if hello.version >= VARIABLE_VERSION:
            out += bytes([VARIABLE_FLAG if port.variable else 0])
    return bytes(out) + _encode_command_specs(hello)


def _encode_command_specs(hello: Hello) -> bytes:
    """The commands at the end of a version 3 ``HELLO``."""
    if hello.version < COMMAND_VERSION:
        if hello.commands:
            raise ContractError("commands need SIL contract version 3")
        return b""
    out = bytearray(struct.pack("<H", len(hello.commands)))
    for command in hello.commands:
        out += _short_text(command.name, "a command name") + bytes([command.arguments])
        out += _short_text(command.description, "a command's description")
    return bytes(out)


class _Reader:
    def __init__(self, data: bytes, what: str = "HELLO"):
        self.data, self.at, self.what = data, 0, what

    def take(self, n: int) -> bytes:
        if self.at + n > len(self.data):
            raise ContractError(f"{self.what} is truncated")
        chunk = self.data[self.at:self.at + n]
        self.at += n
        return chunk

    def unpack(self, fmt: str):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))

    def ascii(self, n: int) -> str:
        try:
            return self.take(n).decode("ascii")
        except UnicodeDecodeError:
            raise ContractError(f"{self.what} holds a non-ASCII token, digest or layout hash") from None

    def text(self, n: int) -> str:
        try:
            return self.take(n).decode("utf-8")
        except UnicodeDecodeError:
            raise ContractError(f"{self.what} holds a name that is not UTF-8") from None


def _decode_command_specs(r: _Reader) -> list[CommandSpec]:
    (count,) = r.unpack("<H")
    if count > MAX_COMMANDS:
        raise ContractError(f"HELLO declares more than {MAX_COMMANDS} commands")
    commands = []
    for _ in range(count):
        name = r.text(r.unpack("<B")[0])
        (arguments,) = r.unpack("<B")
        if arguments > MAX_ARGUMENTS:
            raise ContractError(f"HELLO: command {name} takes {arguments} numbers, at most {MAX_ARGUMENTS}")
        commands.append(CommandSpec(name, arguments, r.text(r.unpack("<B")[0])))
    return commands


def decode_hello(data: bytes, version: int = CONTRACT_VERSION) -> Hello:
    """The ``HELLO`` of a frame of contract ``version``."""
    r = _Reader(data)
    token = r.ascii(TOKEN_LENGTH)
    (name_length,) = r.unpack("<H")
    name = r.text(name_length)
    digest = r.ascii(DIGEST_LENGTH)
    rate_ns, n_in, n_out, n_tlm = r.unpack("<QIII")
    if n_in + n_out + n_tlm > 4096:
        raise ContractError("HELLO declares more than 4096 ports")
    ports = []
    for _ in range(n_in + n_out + n_tlm):
        (length,) = r.unpack("<B")
        port_name = r.text(length)
        (length,) = r.unpack("<B")
        message_type = r.text(length)
        (size,) = r.unpack("<I")
        layout = r.ascii(16)
        flags = r.unpack("<B")[0] if version >= VARIABLE_VERSION else 0
        if flags & ~VARIABLE_FLAG:
            raise ContractError(f"HELLO: port {port_name} has unknown flags {flags}")
        ports.append(PortSpec(port_name, message_type, size, layout, bool(flags & VARIABLE_FLAG)))
    commands = _decode_command_specs(r) if version >= COMMAND_VERSION else []
    if r.at != len(data):
        raise ContractError(f"HELLO has {len(data) - r.at} bytes after its last port")
    return Hello(token, name, digest, rate_ns, ports[:n_in], ports[n_in:n_in + n_out], ports[n_in + n_out:],
                 version, commands)


def port_mismatches(expected: Sequence[PortSpec], actual: Sequence[PortSpec], kind: str) -> list[str]:
    """Each way ``actual`` differs from ``expected`` (names, order, types,
    sizes, layout hashes), as sentences; empty when they match."""
    problems = []
    if len(actual) != len(expected):
        problems.append(f"{kind}: the flight software has {len(actual)} ports, the simulation {len(expected)}")
    for index, (want, got) in enumerate(zip(expected, actual)):
        if got.name != want.name:
            problems.append(f"{kind} {index}: named {got.name!r}, expected {want.name!r}")
        elif got.message_type != want.message_type:
            problems.append(f"{kind} {want.name}: carries {got.message_type}, expected {want.message_type}")
        elif got.size != want.size or got.layout_hash != want.layout_hash:
            problems.append(f"{kind} {want.name}: {want.message_type} payload of {got.size} bytes, layout "
                            f"{got.layout_hash}; the simulation's is {want.size} bytes, layout {want.layout_hash}")
        elif got.variable != want.variable:
            problems.append(f"{kind} {want.name}: {'a variable' if got.variable else 'a fixed'}-length port; the "
                            f"simulation's is {'variable' if want.variable else 'fixed'}-length")
    return problems


# ----------------------------------------------------------------------------- RESET, STEP, OUTPUT


def encode_payloads(ports: Sequence[PortSpec], payloads: Sequence[bytes | None]) -> bytes:
    """Per port, in order: a written flag (0 or 1), then the payload's
    bytes (zeros when not written). A variable port (version 2) carries,
    when written, a uint32 length and that many bytes."""
    out = bytearray()
    for port, payload in zip(ports, payloads):
        if port.variable:
            if payload is not None and len(payload) > port.size:
                raise ContractError(f"{port.name}: payload of {len(payload)} bytes, at most {port.size}")
            out += b"\x00" if payload is None else b"\x01" + struct.pack("<I", len(payload)) + payload
        elif payload is None:
            out += b"\x00" + bytes(port.size)
        else:
            if len(payload) != port.size:
                raise ContractError(f"{port.name}: payload of {len(payload)} bytes, expected {port.size}")
            out += b"\x01" + payload
    return bytes(out)


def decode_payloads(ports: Sequence[PortSpec], data: bytes, what: str) -> list[bytes | None]:
    if not any(p.variable for p in ports):
        expected = sum(1 + p.size for p in ports)
        if len(data) != expected:
            raise ContractError(f"{what} carries {len(data)} bytes of payloads, the ports need {expected}")
    out, at = [], 0
    for port in ports:
        if at >= len(data):
            raise ContractError(f"{what} ends before its port {port.name}")
        flag = data[at]
        if flag not in (0, 1):
            raise ContractError(f"{what}: {port.name} has written flag {flag}")
        if not port.variable:
            out.append(data[at + 1:at + 1 + port.size] if flag else None)
            at += 1 + port.size
            continue
        if not flag:
            out.append(None)
            at += 1
            continue
        (length,) = struct.unpack_from("<I", data, at + 1) if at + 5 <= len(data) else (port.size + 1,)
        if length > port.size or at + 5 + length > len(data):
            raise ContractError(f"{what}: {port.name} carries a length beyond its {port.size} bytes or the frame")
        out.append(data[at + 5:at + 5 + length])
        at += 5 + length
    if at != len(data):
        raise ContractError(f"{what} has {len(data) - at} bytes after its last port")
    return out


OUTPUT_PREFIX = struct.Struct("<Q")  # the flight software's own step execution time [ns]


def encode_output(execution_ns: int, ports: Sequence[PortSpec], payloads: Sequence[bytes | None]) -> bytes:
    return OUTPUT_PREFIX.pack(execution_ns) + encode_payloads(ports, payloads)


def decode_output(ports: Sequence[PortSpec], data: bytes) -> tuple[int, list[bytes | None]]:
    if len(data) < OUTPUT_PREFIX.size:
        raise ContractError("OUTPUT is shorter than its execution-time field")
    (execution_ns,) = OUTPUT_PREFIX.unpack_from(data)
    return execution_ns, decode_payloads(ports, data[OUTPUT_PREFIX.size:], "OUTPUT")


# ----------------------------------------------------------------------------- COMMAND, COMMAND_ACK, EVENT


@dataclass(frozen=True)
class Event:
    """What the flight software reported: at ``time_s`` of the simulation,
    its severity (one of :data:`SEVERITIES`), its name and a text."""
    time_s: float  # [s]
    severity: str
    name: str
    text: str = ""


def encode_command(name: str, arguments: Sequence[float]) -> bytes:
    """A command's payload: its name, then a count and that many doubles."""
    if len(arguments) > MAX_ARGUMENTS:
        raise ContractError(f"command {name}: {len(arguments)} numbers, at most {MAX_ARGUMENTS}")
    return _short_text(name, "a command name") + struct.pack(f"<B{len(arguments)}d", len(arguments), *arguments)


def decode_command(payload: bytes) -> tuple[str, list[float]]:
    r = _Reader(payload, "COMMAND")
    name = r.text(r.unpack("<B")[0])
    (count,) = r.unpack("<B")
    arguments = list(r.unpack(f"<{count}d"))
    if r.at != len(payload):
        raise ContractError("COMMAND has bytes after its last number")
    return name, arguments


def encode_command_ack(accepted: bool, text: str = "") -> bytes:
    return bytes([0 if accepted else 1]) + text.encode("utf-8")


def decode_command_ack(payload: bytes) -> tuple[bool, str]:
    """``(taken, the program's text)``."""
    if not payload or payload[0] > 1:
        raise ContractError("COMMAND_ACK has no status of 0 (taken) or 1 (refused)")
    return payload[0] == 0, error_text(payload[1:])


def encode_event(severity: str, name: str, text: str = "") -> bytes:
    return bytes([SEVERITIES.index(severity)]) + _short_text(name, "an event name") + text.encode("utf-8")


def decode_event(time_ns: int, payload: bytes) -> Event:
    r = _Reader(payload, "EVENT")
    (severity,) = r.unpack("<B")
    if severity >= len(SEVERITIES):
        raise ContractError(f"EVENT has severity {severity}, the largest is {len(SEVERITIES) - 1}")
    name = r.text(r.unpack("<B")[0])
    return Event(time_ns / 1e9, SEVERITIES[severity], name, error_text(payload[r.at:]))


def error_text(payload: bytes) -> str:
    return payload.decode("utf-8", "replace")[:2000]
