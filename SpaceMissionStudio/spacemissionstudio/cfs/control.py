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
_EVENT = struct.Struct("<20sHH8x122s")  # of cFE EVS after its header: app, number, kind, (two IDs), text
_ERROR = 3  # the kind from which on an event is a failure
TABLE_WAIT_S = 0.5  # [s] for one step with a table when nothing tells its end
_EVENT_S = 3.0  # [s] for an app of cFS to say what it did
#: The tables of SC with the stored commands of a plan, and their files (cfs/stored.py).
PLAN_TABLES = (("SC.ATS_TBL1", "/cf/sc_ats1.tbl"), ("SC.ATS_TBL2", "/cf/sc_ats2_test.tbl"))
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


def port_state(port: int) -> str:
    """``"free"``: no program of this computer takes datagrams at ``port``; ``"used"``: one does; ``"refused"``: the
    system does not let this program try, so nobody knows. Windows does that with the ports that it keeps for itself and
    with those of another user's program, Linux with the ports below 1024."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.bind((ADDRESS, port))
        except PermissionError:  # EACCES, and WSAEACCES (10013) on Windows
            return "refused"
        except OSError:
            return "used"
    return "free"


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


def _ask(bus, command: tuple[int, int, bytes], app: str, words: str, purpose: str) -> None:
    """Send ``command`` and wait until ``app`` says ``words`` in an event. Raises :class:`CfsError` when it, or SC about its
    tables, says that this failed, or says nothing."""
    while bus.waitFor(messages.EVENTS, 0.0):
        pass  # what was said before
    message_id, function, octets = command
    bus.command(message_id, function, octets.hex())
    end_s = time.monotonic() + _EVENT_S
    while (left_s := end_s - time.monotonic()) > 0.0:
        message = bytes.fromhex(bus.waitFor(messages.EVENTS, left_s))[messages.TELEMETRY_HEADER:]
        if len(message) < _EVENT.size:
            continue
        name, _number, kind, text = (part.split(b"\0")[0].decode("ascii", "replace") if isinstance(part, bytes) else part
                                     for part in _EVENT.unpack_from(message))
        if name == app and words in text:
            return
        if kind >= _ERROR and name in (app, "SC"):
            raise CfsError(f"cFS cannot {purpose}. {name} says: {text}")
    raise CfsError(f"cFS cannot {purpose}: its app {app} did not answer")


def arm_limits(bus, sequences: int) -> None:
    """LC and SC decide the mode changes from now on. Both are off when cFS starts."""
    purpose = "decide the mode changes"
    _ask(bus, (messages.SC_COMMANDS, messages.SC_ENABLE_GROUP, struct.pack("<2H", 1, sequences)), "SC", "Enable RTS group", purpose)
    _ask(bus, (messages.LC_COMMANDS, messages.LC_SET_STATE, struct.pack("<2H", messages.LC_ACTIVE, 0)), "LC", "Set LC state", purpose)
    _ask(bus, (messages.LC_COMMANDS, messages.LC_RESET_ACTIONPOINT, struct.pack("<2H", messages.LC_ALL, 0)), "LC", "Reset AP stats",
         purpose)
    _ask(bus, (messages.LC_COMMANDS, messages.LC_SET_ACTIONPOINT, struct.pack("<2H", messages.LC_ALL, messages.LC_ACTIVE)), "LC",
         "Set AP state", purpose)


def _table_commands(table: str, file: str) -> tuple[tuple[int, bytes], ...]:
    """Load, validate, activate: function code and arguments."""
    return ((messages.TABLE_LOAD, struct.pack("64s", file.encode())),
            (messages.TABLE_VALIDATE, struct.pack("<H40s", 0, table.encode())),
            (messages.TABLE_ACTIVATE, struct.pack("40s", table.encode())))


def load_plan(bus) -> None:
    """SC has the stored commands of the plan, and none runs. The second table is not there when one is enough."""
    purpose = "load the stored commands of the plan"
    bus.command(messages.SC_COMMANDS, messages.SC_STOP, "")
    for place, (table, file) in enumerate(PLAN_TABLES):
        said = "Successful load", "validation successful", "Successfully Updated"
        for (function, octets), words in zip(_table_commands(table, file), said):
            try:
                _ask(bus, (messages.TABLE_COMMANDS, function, octets), "CFE_TBL", words, purpose)
            except CfsError as problem:
                if place == 0:
                    raise CfsError(f"{problem}. Build cFS with the tables that 'cfs files --plan' writes") from None
                return


def start_plan(bus) -> None:
    """The same for a run that has started, and SC starts them. Nothing comes back here: the run has the port. SC leaves
    out what is past."""
    bus.command(messages.SC_COMMANDS, messages.SC_STOP, "")
    for table, file in PLAN_TABLES:
        for function, octets in _table_commands(table, file):
            bus.command(messages.TABLE_COMMANDS, function, octets.hex())
            time.sleep(TABLE_WAIT_S)
    bus.command(messages.SC_COMMANDS, messages.SC_START, struct.pack("<2H", 1, 0).hex())


def _silence(command_port: int, telemetry_port: int) -> str:
    state = port_state(command_port)
    if state == "refused":
        return (f"cFS does not answer at {ADDRESS}, port {command_port}, and the system refuses this port to the app. Windows "
                "keeps some ports for itself ('netsh int ipv4 show excludedportrange protocol=udp' lists them), and Linux "
                "those below 1024. If cFS does not run, start core-cpu1. If it cannot open the port, give it another one.")
    if state == "used":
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
