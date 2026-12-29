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

"""cFS before a run: whether it is there, which version, how quick, and the
commands that connect it with the run. Only the user's cFS decides what a
command does: these functions tell what it answered."""

from __future__ import annotations

import socket
import struct
import time
from dataclasses import dataclass

from . import messages
from .errors import CfsError

ADDRESS = "127.0.0.1"  # this computer only (decision CFS-17)
_ANSWER_S = 0.5  # [s] for one answer
SLOW_S = 0.1  # [s] over this, the schedule table of cFS has no entry for each tick
_PIPE_DEPTH = 16  # messages with one ID that TO_LAB keeps between two of its reads
#: The housekeeping of cFE ES after its header: the version of cFE, and two counts of apps. Before them are two sizes of
#: memory, in 64 or in 32 bits as the user's cFS has them.
_STATE_64, _STATE_32 = struct.Struct("<4x4B40x2I"), struct.Struct("<4x4B32x2I")
_HIGH_WORD_AT = messages.TELEMETRY_HEADER + 20  # of the first size: 0 in 64 bits; in 32 bits the second size, never 0
_MOST_APPS = 1000  # more: the numbers are in another byte order or layout


@dataclass(frozen=True)
class CfsStatus:
    """What a cFS answered."""

    version: str = ""  # of cFE
    apps: int = 0
    answer_s: float = 0.0  # [s] from a request to its answer
    problem: str = ""  # why there is no answer; "" when there is one

    @property
    def connected(self) -> bool:
        return not self.problem

    def text(self) -> str:
        """For a person."""
        if self.problem:
            return self.problem
        return f"Connected: cFE {self.version}, {self.apps} apps, answer in {self.answer_s * 1e3:.1f} ms"


def port_is_used(port: int) -> bool:
    """Whether a program of this computer takes datagrams at ``port``."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.bind((ADDRESS, port))
        except OSError:
            return True
    return False


def enable_output(bus) -> None:
    """TO_LAB sends its messages to this computer from now on."""
    bus.command(messages.TO_LAB_COMMANDS, messages.TO_LAB_ENABLE_OUTPUT, struct.pack("16s", ADDRESS.encode()).hex())


def add_message(bus, message_id: int) -> None:
    """TO_LAB also sends the messages with ``message_id``."""
    bus.command(messages.TO_LAB_COMMANDS, messages.TO_LAB_ADD_MESSAGE,
                struct.pack("<I2sBx", message_id, bytes(2), _PIPE_DEPTH).hex())


def status(bus, command_port: int, telemetry_port: int, limit_s: float) -> CfsStatus:
    """Turns the messages of cFS on, and asks cFE for its state until it answers or ``limit_s`` is over."""
    end_s = time.monotonic() + limit_s
    enable_output(bus)
    answer = b""
    while not answer:
        bus.command(messages.ES_SEND_HOUSEKEEPING, 0, "")
        answer = bytes.fromhex(bus.waitFor(messages.ES_HOUSEKEEPING, _ANSWER_S))
        if not answer and time.monotonic() >= end_s:
            return CfsStatus(problem=_silence(command_port, telemetry_port))
    asked_s = time.monotonic()  # again: the first answer includes the start of the telemetry
    bus.command(messages.ES_SEND_HOUSEKEEPING, 0, "")
    again = bytes.fromhex(bus.waitFor(messages.ES_HOUSEKEEPING, 2 * _ANSWER_S))
    version, apps = housekeeping(again or answer)
    return CfsStatus(version, apps, time.monotonic() - asked_s)


def _silence(command_port: int, telemetry_port: int) -> str:
    if port_is_used(command_port):
        return (f"cFS runs but sends nothing to port {telemetry_port}. Another tool may have taken its telemetry: TO_LAB "
                "sends to one address and one port only.")
    return f"cFS does not answer at {ADDRESS}, port {command_port}. Start core-cpu1, then try again."


def housekeeping(message: bytes) -> tuple[str, int]:
    """The version of cFE and the number of its apps in a housekeeping message of cFE ES."""
    if len(message) >= messages.TELEMETRY_HEADER + _STATE_64.size:
        layout = _STATE_32 if any(message[_HIGH_WORD_AT:_HIGH_WORD_AT + 4]) else _STATE_64
        major, minor, revision, _mission, core, external = layout.unpack_from(message, messages.TELEMETRY_HEADER)
        if 0 < core + external <= _MOST_APPS:
            return f"{major}.{minor}.{revision}", core + external
    raise CfsError(f"message 0x{messages.ES_HOUSEKEEPING:04X} of cFS has another layout than expected. This cFS has other "
                   "headers than the app was made for, or its processor has another byte order")
