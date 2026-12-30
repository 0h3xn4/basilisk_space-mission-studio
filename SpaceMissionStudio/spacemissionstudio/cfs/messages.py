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

"""The messages between a run and cFS: their IDs in the sample mission, and
the function codes of the adapter (``cpp/cfs/adapter.h``)."""

from __future__ import annotations

import struct

from ..schema.flight_software import MODE_SIGNALS
from .errors import CfsError

#: The message IDs of cFE and of the apps of the cFS bundle that the app uses (cFS at 015aaa3; cpp/cfs/cfs_ids.h).
ES_SEND_HOUSEKEEPING, ES_HOUSEKEEPING = 0x1808, 0x0800
TO_LAB_COMMANDS = 0x1880
TO_LAB_ADD_MESSAGE, TO_LAB_REMOVE_MESSAGE, TO_LAB_ENABLE_OUTPUT = 2, 3, 6  # function codes

TABLE_COMMANDS, SC_COMMANDS, LC_COMMANDS = 0x1804, 0x18A9, 0x18A4  # of cFE TBL and of the apps SC and LC
TABLE_LOAD, TABLE_VALIDATE, TABLE_ACTIVATE = 2, 4, 5  # function codes
SC_START, SC_STOP, SC_SWITCH, SC_ENABLE_GROUP = 2, 3, 8, 16
LC_SET_STATE, LC_SET_ACTIONPOINT, LC_RESET_ACTIONPOINT, LC_ACTIVE = 2, 3, 5, 1  # and the state of one that acts
SC_WAKEUP = 0x18AB  # SC sends what is due, once a second
LC_SAMPLE = 0x18A6  # LC looks at its actionpoints
LC_ALL = 0xFFFF  # all actionpoints
EVENTS = 0x0808  # of cFE EVS: one event of an app

TELEMETRY_BASE, COMMAND_BASE = 0x0A00, 0x1A00
HOUSEKEEPING, MONITOR, EVENT, PARAMETER = 0, 1, 2, 3  # from the telemetry base
FIRST_PORT = 0x10  # from the telemetry base
TELEMETRY_HEADER, COMMAND_HEADER = 16, 8  # [octets]
LARGEST = 768  # [octets] with the header: CI_LAB drops a longer message and says nothing

#: What the adapter takes: function code, name, its arguments as ``struct`` letters, and their names.
ADAPTER_COMMANDS = (
    (0, "NOOP", "", ()),
    (1, "RESET_COUNTERS", "", ()),
    (2, "RESET", "", ()),
    (3, "ENABLE", "", ()),
    (4, "DISABLE", "", ()),
    (5, "SET_PARAMETER", "I4xd", ("number", "value")),
    (6, "DUMP_PARAMETERS", "", ()),
    (7, "SET_MODE", "HH", ("mode", "from_mode")),
    (8, "SET_WHEEL_AVAILABLE", "HH", ("wheel", "available")),
    (9, "SET_DEVICE_POWER", "HH", ("device", "on")),
)
FIRST_PROGRAM_COMMAND, LAST_FUNCTION_CODE = 32, 127  # the commands of the user's own program, each argument a double
ANY_MODE = 0xFFFF
#: What the arguments mean, and their kinds as numpy writes them.
ARGUMENT_KINDS = {"I": "<u4", "H": "<u2", "d": "<f8"}
#: The messages of the link itself (``cpp/cfs/adapter.h``): number from the telemetry base, name, what it is, and its fields
#: as (name, kind, count, meaning) in the order of the C structure.
LINK_MESSAGES = (
    (HOUSEKEEPING, "SMS_HK", "The state of the link, once each second", (
        ("accepted", "<u4", 1, "Commands that acted"), ("refused", "<u4", 1, "Commands that did not act"),
        ("heartbeat", "<u4", 1, "How many times this message went out before"),
        ("mode", "<u2", 1, "The number of the attitude mode in force"),
        ("enabled", "|u1", 1, "1 while the outputs of the flight software reach the actuators"),
        ("last_code", "|u1", 1, "The function code of the last command"),
        ("last_result", "|u1", 1, "0 when the last command acted, else the number of the reason"),
        ("version", "|u1", 1, "The version of the adapter"), ("spare", "<u2", 1, "0"))),
    (MONITOR, "SMS_MONITOR", "What the mode changes look at, for the app LC. A run without modes does not send it", (
        *((name, "<f4", 1, f"[{signal.unit}] {signal.description}; no number when the run does not have it")
          for name, signal in MODE_SIGNALS.items()),
        ("mode", "<u4", 1, "The number of the attitude mode in force"))),
    (EVENT, "SMS_EVENT", "The answer to a command", (
        ("number", "<u4", 1, "How many events there were before"),
        ("kind", "<u4", 1, "2 for information, 3 for an error, as the event types of cFE"),
        ("text", "text", 104, "What the command was, and its result"))),
    (PARAMETER, "SMS_PARAMETER", "One parameter, after DUMP_PARAMETERS", (
        ("number", "<u4", 1, "The number of the parameter"), ("of", "<u4", 1, "How many parameters there are"),
        ("value", "<f8", 1, "Its value"))),
)
EVENT_KINDS = {1: "debug", 2: "information", 3: "error", 4: "critical"}  # of cFE EVS


def check_bases(telemetry: int, command: int) -> None:
    """The first message ID of each direction: version 1 of the cFS message ID, a telemetry and a command."""
    for base, bits, kind in ((telemetry, 0x0800, "telemetry"), (command, 0x1800, "commands")):
        if not bits <= base <= bits + 0x7FF - 0xFF or base % 0x100:
            raise CfsError(f"0x{base:04X} cannot be the first message ID of the {kind}: it must be between 0x{bits:04X} and "
                           f"0x{bits + 0x700:04X}, and end with 00")


def command_arguments(name: str, values: list[float]) -> tuple[int, bytes]:
    """The function code and the arguments of a command to the adapter. The
    ``name`` of a command of the user's own program is its function code."""
    if name.isdecimal():  # a command of the user's own program
        if not FIRST_PROGRAM_COMMAND <= int(name) <= LAST_FUNCTION_CODE:
            raise CfsError(f"the commands of a program have the function codes {FIRST_PROGRAM_COMMAND} to {LAST_FUNCTION_CODE}, "
                           f"not {name}")
        return int(name), struct.pack(f"<{len(values)}d", *values)
    found = next((entry for entry in ADAPTER_COMMANDS if entry[1] == name.upper()), None)
    if found is None:
        raise CfsError(f"the adapter has no command {name}. It has {', '.join(entry[1] for entry in ADAPTER_COMMANDS)}")
    code, name, layout, names = found
    if name == "SET_MODE" and len(values) == 1:
        values = [*values, ANY_MODE]
    if len(values) != len(names):
        raise CfsError(f"{name} takes {len(names)} argument(s)" + (f": {', '.join(names)}" if names else ""))
    letters = layout.replace("4x", "")
    try:
        return code, struct.pack("<" + layout, *(value if letter == "d" else int(value)
                                                 for letter, value in zip(letters, values)))
    except (struct.error, OverflowError, ValueError) as error:
        raise CfsError(f"{name}: these arguments do not fit: {error}") from None
