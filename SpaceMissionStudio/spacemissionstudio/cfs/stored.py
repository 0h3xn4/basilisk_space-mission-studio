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

"""The stored commands and the limits of a scenario as tables of the cFS apps
SC (Stored Command) and LC (Limit Checker), and as entries for HK
(Housekeeping) and DS (Data Storage). docs/cfs/CFS_PLAN.md, section 8.

* The command schedule of a plan (``operations.exports.commands``) becomes an
  absolute time sequence (ATS), at most two of them.
* Each mode change becomes watchpoints and an actionpoint of LC, and a
  relative time sequence (RTS) of SC that sends ``SET_MODE``
  (``schema.cfs.limits_of``).

The tables are C source files, the form in which a cFS mission has its
tables. The build of cFS checks them. Each entry has a comment with the field
of the scenario, or the activity of the plan, that it comes from."""

from __future__ import annotations

import math
import re
import struct
from collections import Counter
from dataclasses import dataclass

from ..schema.cfs import Limit, limits_of, limits_problem
from ..schema.flight_software import MODE_SIGNAL_NAMES, NOMINAL
from . import messages
from .errors import CfsError
from .flight_software import FlightSoftware, config_of
from .report import FIRST_LIMIT_EVENT

_SEQUENCE_NAMES = ("tables/sc_ats1.c", "tables/sc_ats2_test.c")  # the second in the place of the example of the sample mission
_WATCHPOINTS_NAME, _ACTIONPOINTS_NAME, _ENTRIES_NAME = "tables/lc_def_wdt.c", "tables/lc_def_adt.c", "tables/hk_ds_entries.txt"
_MOST_COMMANDS, _SEQUENCE_OCTETS, _ENTRY_OCTETS = 1000, 16000, 20  # SC_MAX_ATS_CMDS, SC_ATS_BUFF_SIZE * 2, one command of ours
#: How many commands one sequence can have; the second one is started by a command of its own in the first.
CAPACITY = min(_MOST_COMMANDS, _SEQUENCE_OCTETS // _ENTRY_OCTETS)
_EACH_SECOND = 8  # SC_MAX_CMDS_PER_WAKEUP
_LC_ENTRIES = 176  # LC_MAX_WATCHPOINTS and LC_MAX_ACTIONPOINTS: LC takes only a whole table
_EVENT_TEXT = 31  # [octets] LC_MAX_ACTION_TEXT without its end
_HOUSEKEEPING_OCTETS = 24  # of SMS_HK after its header
#: The pointing of a plan, and the pointing mode of the flight software that does the same.
_FSW_MODES = {"sun": "sunSafePoint", "nadir": "hillPoint", "target": "locationPointing", "station": "locationPointing"}


@dataclass(frozen=True)
class StoredCommand:
    """One entry of a sequence."""

    time_s: int  # [s] of the run
    waits_s: float  # [s] after the time of the plan: SC knows whole seconds
    name: str  # of the command of the adapter
    first: int
    second: int
    source: str  # the activity and its request


@dataclass(frozen=True)
class Schedule:
    """The command schedule of a plan as sequences of SC."""

    sequences: tuple[tuple[StoredCommand, ...], ...] = ()
    left_out: tuple[str, ...] = ()  # requests that cFS does not get, and why

    @property
    def commands(self) -> list[StoredCommand]:
        return [command for sequence in self.sequences for command in sequence]


# -- a plan as sequences -------------------------------------------------------------------------------------------


def schedule_of(scenario, software: FlightSoftware, plan) -> Schedule:
    """What ``plan`` (``operations.plan.Plan``) tells the spacecraft of ``software``. Raises :class:`CfsError` when it is
    of another scenario or longer than SC can hold."""
    from ..operations import exports
    from ..operations.timebase import TimeBase

    if scenario.operations is None:
        raise CfsError("the scenario has no operations planning, so it has no command schedule")
    if TimeBase(plan.epoch_utc).epoch != TimeBase(scenario.epoch_utc).epoch:
        raise CfsError(f"the plan starts from {plan.epoch_utc} and the scenario from {scenario.epoch_utc}: make the plan again")
    craft = next(each for each in scenario.spacecraft if each.name == software.spacecraft)
    found, left_out = [], []
    for request in exports.commands(plan, scenario, TimeBase(scenario.epoch_utc)):
        if request["spacecraft"] != software.spacecraft:
            continue
        release_s, what = float(request["release_s"]), _request_text(request)
        command = _command_of(request, craft, software)
        if isinstance(command, str):
            left_out.append(f"{what}: {command}")
        elif release_s < 0.0:
            left_out.append(f"{what}: it is before the start of the run")
        else:
            time_s = math.ceil(release_s - 1e-6)
            found.append(StoredCommand(time_s, max(0.0, time_s - release_s), *command, what))
    return Schedule(_split(found), tuple(left_out))


def _request_text(request: dict) -> str:
    arguments = ", ".join(f"{name} {value}" for name, value in request["arguments"].items())
    return f"{request['activity']}, {request['command']} {arguments} at {request['release_s']:.1f} s"


def _command_of(request: dict, craft, software: FlightSoftware) -> tuple[str, int, int] | str:
    """The adapter's command for ``request``, or why there is none."""
    kind, arguments = request["command"], request["arguments"]
    if kind == "SET_POINTING":
        mode = _mode_of(arguments, craft, software)
        return ("SET_MODE", mode, messages.ANY_MODE) if mode is not None else "the flight software has no mode for it"
    if kind.startswith(("INSTRUMENT_", "TRANSMITTER_")):
        device = arguments.get("instrument", "transmitter")
        if device not in software.devices:
            return f"the flight software cannot switch {device}"
        return "SET_DEVICE_POWER", software.devices.index(device), int(kind.endswith("_ON"))
    if kind == "MANEUVER":
        return "the flight software has no command for a maneuver"
    return "it is a load of the activity, not a device of the spacecraft"


def _mode_of(arguments: dict, craft, software: FlightSoftware) -> int | None:
    """The mode with the name of the target, of the station or of the pointing; else the one that points in the same way."""
    if not software.modes:
        return None
    place = arguments.get("target") or arguments.get("station")
    for name in (place, arguments["mode"]):
        if name in software.modes:
            return software.modes.index(name)
    wanted = _FSW_MODES.get(arguments["mode"])
    known = [(NOMINAL, craft.fsw_mode, craft.fsw_params)] + [
        (mode.name, mode.fsw_mode, mode.fsw_params) for mode in craft.flight_software.modes]
    for name, fsw_mode, params in known:
        if fsw_mode == wanted and (wanted != "locationPointing" or (params or {}).get("target_ground_station") == place):
            return software.modes.index(name)
    return None


def _split(commands: list[StoredCommand]) -> tuple[tuple[StoredCommand, ...], ...]:
    if len(commands) <= CAPACITY:
        return (tuple(commands),) if commands else ()
    # SC leaves out the commands of the second sequence that are before its start, so it starts with a later second.
    end = next((place for place in range(CAPACITY - 1, 0, -1) if commands[place].time_s > commands[place - 1].time_s), 0)
    if end == 0 or len(commands) - end > CAPACITY:
        raise CfsError(f"the plan has {len(commands)} commands. The app SC of cFS holds two sequences of {CAPACITY}. Make a plan "
                       "for a shorter time")
    return tuple(commands[:end]), tuple(commands[end:])


def schedule_notes(schedule: Schedule) -> list[str]:
    """What SC does in another way than the plan."""
    crowded = [(time_s, count) for time_s, count in sorted(Counter(command.time_s for command in schedule.commands).items())
               if count > _EACH_SECOND]
    return [f"At {time_s} s there are {count} commands. SC sends {_EACH_SECOND} in a second, so the last ones are later."
            for time_s, count in crowded]


# -- C ----------------------------------------------------------------------------------------------------------------


def checksum(message_id: int, function: int, data: bytes) -> int:
    """The checksum of a command. It does not depend on the byte order of the target."""
    size = messages.COMMAND_HEADER + len(data)
    total = 0xFF
    for octet in (message_id >> 8, message_id & 0xFF, 0xC0, 0x00, (size - 7) >> 8, (size - 7) & 0xFF, function, *data):
        total ^= octet
    return total


def _header(message_id: int, function: int, data: bytes, kind: str) -> str:
    return f"CFE_MSG_CMD_HDR_INIT(0x{message_id:04X}, sizeof({kind}), {function}, 0x{checksum(message_id, function, data):02X})"


def _pair(message_id: int, function: int, first: int, second: int) -> str:
    """A command with two numbers of 16 bits. All the commands of the tables have this form."""
    return f"{{{_header(message_id, function, struct.pack('>2H', first, second), 'SMS_PairCmd_t')}, {first}, {second}}}"


def _text(words: str) -> str:
    """On one line and in ASCII, for a comment of C."""
    return re.sub(r"\s+", " ", words.replace("*/", "* /")).encode("ascii", "replace").decode("ascii").strip()


def _event_text(words: str) -> str:
    """LC gives it to printf."""
    return re.sub(r"[^A-Za-z0-9 _.,-]", "_", words)[:_EVENT_TEXT]


_ABOUT = """/* {what}
 * Written by SpaceMissionStudio for the spacecraft {spacecraft}. Write it again after a
 * change to the scenario or the plan. The numbers of the messages are those of the sample mission. */
#include "cfe.h"
#include "cfe_tbl_filedef.h"
{includes}

"""
_SC_INCLUDES = '#include "sc_platform_cfg.h"\n#include "sc_tbl.h"'
_LC_INCLUDES = '#include "cfe_evs_extern_typedefs.h"\n#include "lc_platform_cfg.h"\n#include "lc_msgdefs.h"\n#include "lc_tbl.h"'
_PAIR = """typedef struct
{
    CFE_MSG_CommandHeader_t Header;
    uint16                  First;
    uint16                  Second;
} SMS_PairCmd_t;

"""


def sequence_table(software: FlightSoftware, schedule: Schedule, number: int) -> str:
    """An absolute time sequence, ``number`` from 0. Its times count from the start of the run."""
    commands, more = schedule.sequences[number], number + 1 < len(schedule.sequences)
    codes = {name: code for code, name, *_ in messages.ADAPTER_COMMANDS}
    members, values = [], []
    for place, command in enumerate(commands, 1):
        waits = f", {command.waits_s:.2f} s after its time" if command.waits_s >= 0.005 else ""
        members += [f"    SC_AtsEntryHeader_t h{place};", f"    SMS_PairCmd_t       c{place};"]
        values += [f"    /* {_text(command.source)}{waits} */", f"    .ats.h{place} = {_tag(place, command.time_s)},",
                   f"    .ats.c{place} = {_pair(software.command_base, codes[command.name], command.first, command.second)},"]
    if more:
        place = len(commands) + 1
        members += [f"    SC_AtsEntryHeader_t     h{place};", f"    CFE_MSG_CommandHeader_t c{place};"]
        values += ["    /* The other sequence goes on with the plan. */", f"    .ats.h{place} = {_tag(place, commands[-1].time_s)},",
                   f"    .ats.c{place} = {_header(messages.SC_COMMANDS, messages.SC_SWITCH, b'', 'CFE_MSG_CommandHeader_t')},"]
    name = _SEQUENCE_NAMES[number].removeprefix("tables/").removesuffix(".c")
    return "\n".join([
        _ABOUT.format(what=f"The command schedule of the plan as absolute time sequence {number + 1}.",
                      spacecraft=_text(software.spacecraft), includes=_SC_INCLUDES) + _PAIR
        + f"#define SMS_START {software.start_s}u /* [s] the time of cFS at the start of the run */",
        "#define SMS_TIME(s) .TimeTag_MS = (SMS_START + (s)) >> 16, .TimeTag_LS = (SMS_START + (s)) & 0xFFFF", "",
        "typedef struct", "{", *members, "} SMS_Commands_t;", "",
        "CompileTimeAssert(sizeof(SMS_Commands_t) <= SC_ATS_BUFF_SIZE * sizeof(uint16), SMS_SC_ATS_BUFF_SIZE);",
        f"CompileTimeAssert({len(commands) + more} <= SC_MAX_ATS_CMDS, SMS_SC_MAX_ATS_CMDS);", "",
        "typedef union", "{", "    SMS_Commands_t ats;", "    uint16         buf[SC_ATS_BUFF_SIZE];", "} SMS_Sequence_t;", "",
        f"SMS_Sequence_t SMS_Ats{number + 1} = {{", *values, "};", "",
        f"CFE_TBL_FILEDEF(SMS_Ats{number + 1}, SC.ATS_TBL{number + 1}, SMS command schedule, {name}.tbl)", ""])


def _tag(place: int, time_s: int) -> str:
    return f"{{.CmdNumber = {place}, SMS_TIME({time_s})}}"


# -- the mode changes as limits --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Limits:
    """The mode changes of a scenario as cFS has them."""

    field: str  # spacecraft[<n>].flight_software.transitions
    modes: tuple[str, ...]
    changes: tuple  # schema.flight_software.ModeTransitionConfig
    limits: tuple[Limit, ...]
    sample_s: float
    problem: str = ""  # why there are no tables

    def text(self, limit: Limit) -> str:
        """In words."""
        return self.about(limit.transition, self.modes[limit.from_mode])

    def about(self, transition: int, from_mode: str = "") -> str:
        """The same of a change of the scenario."""
        change = self.changes[transition]
        held = f" for {change.hold_s:g} s" if change.hold_s else ""
        return f"{from_mode or change.from_mode} to {change.to_mode}: {change.signal} {change.test} {change.value:.9g}{held}"


def limits_in(scenario, spacecraft: str) -> Limits:
    """The limits of ``spacecraft``."""
    index, craft = next((number, each) for number, each in enumerate(scenario.spacecraft) if each.name == spacecraft)
    section, config = craft.flight_software, config_of(scenario, spacecraft).limits
    changes = tuple(section.transitions) if section is not None else ()
    return Limits(f"spacecraft[{index}].flight_software.transitions", tuple(section.mode_names()) if section is not None else (),
                  changes, tuple(limits_of(section, config)), config.sample_s, limits_problem(section, config) if changes else "")


def as_seen(value: float) -> float:
    """The value as LC compares it, in 32 bits."""
    return struct.unpack("<f", struct.pack("<f", value))[0]


def _float(value: float) -> str:
    text = f"{as_seen(value):.9g}"
    return f"{text}f" if any(one in text for one in ".e") else f"{text}.0f"


def _watch(message_id: int, at: int, kind: str, test: str, value: str) -> str:
    return (f"{{.DataType = LC_DATA_WATCH_{kind}, .OperatorID = {test}, .MessageID = CFE_SB_MSGID_WRAP_VALUE(0x{message_id:04X}),\n"
            f"           .WatchpointOffset = {at}, .BitMask = LC_BITMASK_NONE, .ResultAgeWhenStale = 2, .ComparisonValue.{value}}}")


def _modes_watched(limits: Limits) -> dict[int, int]:
    """Mode -> its watchpoint, after those of the changes."""
    return {mode: len(limits.changes) + place for place, mode in enumerate(sorted({limit.from_mode for limit in limits.limits}))}


def watchpoint_table(software: FlightSoftware, limits: Limits) -> str:
    """One watchpoint for the signal of each mode change, then one for each mode that a change starts from."""
    monitor, first = software.telemetry_base + messages.MONITOR, messages.TELEMETRY_HEADER
    rows = []
    for place, change in enumerate(limits.changes):
        seen = f", in 32 bits {as_seen(change.value):.9g}" if as_seen(change.value) != change.value else ""
        rows += [f"    /* {limits.field}[{place}]: {change.signal} {change.test} {change.value!r}{seen} */",
                 f"    [{place}] = " + _watch(monitor, first + 4 * MODE_SIGNAL_NAMES.index(change.signal), "FLOAT_LE",
                                              "LC_OPER_GT" if change.test == "above" else "LC_OPER_LT",
                                              f"Float32 = {_float(change.value)}") + ","]
    modes = _modes_watched(limits)
    for mode, place in modes.items():
        rows += [f"    /* the mode {_text(limits.modes[mode])} is in force */",
                 f"    [{place}] = " + _watch(monitor, first + 4 * len(MODE_SIGNAL_NAMES), "UDWORD_LE", "LC_OPER_EQ",
                                              f"Unsigned32 = {mode}") + ","]
    unused = ("{.DataType = LC_DATA_WATCH_NOT_USED, .OperatorID = LC_OPER_NONE, \\\n"
              "                .MessageID = CFE_SB_MSGID_RESERVED, .BitMask = LC_BITMASK_NONE}")
    return _limit_table(software, "What the mode changes look at, as watchpoints of LC.", unused, "LC_WDTEntry_t", "SMS_Wdt",
                        "LC_MAX_WATCHPOINTS", rows, len(limits.changes) + len(modes),
                        "LC.LC_WDT, SMS watchpoints, lc_def_wdt.tbl")


def actionpoint_table(software: FlightSoftware, limits: Limits) -> str:
    """One actionpoint for each mode change and each mode that it starts from."""
    rows, modes = [], _modes_watched(limits)
    for limit in limits.limits:
        change = limits.changes[limit.transition]
        words = _event_text(f"{limits.modes[limit.from_mode]} to {limits.modes[limit.to_mode]}")
        rows += [f"    /* {limits.field}[{limit.transition}]: {_text(limits.text(limit))}. hold_s {change.hold_s:g} s is "
                 f"{limit.count} looks, {limits.sample_s:g} s apart */",
                 f"    [{limit.number}] = {{.DefaultState = LC_APSTATE_ACTIVE, .MaxPassiveEvents = 1, .MaxPassFailEvents = 2, "
                 ".MaxFailPassEvents = 2,",
                 f"           .RTSId = {limit.number + 1}, .MaxFailsBeforeRTS = {limit.count}, "
                 f".EventType = CFE_EVS_EventType_INFORMATION, .EventID = {FIRST_LIMIT_EVENT + limit.number},",
                 f'           .EventText = "{words}", .RPNEquation = {{{limit.transition}, {modes[limit.from_mode]}, LC_RPN_AND, '
                 "LC_RPN_EQUAL}},"]
    unused = ('{.DefaultState = LC_APSTATE_NOT_USED, .EventType = CFE_EVS_EventType_INFORMATION, \\\n'
              '                .EventText = " ", .RPNEquation = {0, LC_RPN_EQUAL}}')
    return _limit_table(software, "The mode changes as actionpoints of LC.", unused, "LC_ADTEntry_t", "SMS_Adt",
                        "LC_MAX_ACTIONPOINTS", rows, len(limits.limits), "LC.LC_ADT, SMS actionpoints, lc_def_adt.tbl")


def _limit_table(software: FlightSoftware, what: str, unused: str, kind: str, name: str, most: str, rows: list[str], used: int,
                 definition: str) -> str:
    rest = [f"    [{place}] = UNUSED," for place in range(used, _LC_ENTRIES)]
    return "\n".join([
        _ABOUT.format(what=what, spacecraft=_text(software.spacecraft), includes=_LC_INCLUDES) + f"#define UNUSED {unused}", "",
        f"/* LC takes only a whole table. */\nCompileTimeAssert({most} == {_LC_ENTRIES}, SMS_{most});", "",
        f"{kind} {name}[{most}] = {{", *rows, *rest, "};", "", f"CFE_TBL_FILEDEF({name}, {definition})", ""])


def change_sequence(software: FlightSoftware, limits: Limits, limit: Limit) -> str:
    """The relative time sequence of one mode change. LC makes its actionpoint passive when it has acted. The second
    command arms it again, when the first message with the new mode has come."""
    code = next(code for code, name, *_ in messages.ADAPTER_COMMANDS if name == "SET_MODE")
    number, wait = limit.number + 1, math.ceil(limits.sample_s) + 1
    return "\n".join([
        _ABOUT.format(what=f"A mode change as relative time sequence {number}.", spacecraft=_text(software.spacecraft),
                      includes=_SC_INCLUDES) + _PAIR + "typedef struct", "{", "    SC_RtsEntryHeader_t h1;", "    SMS_PairCmd_t       c1;",
        "    SC_RtsEntryHeader_t h2;", "    SMS_PairCmd_t       c2;", "} SMS_Commands_t;", "",
        f"CompileTimeAssert({number} <= SC_NUMBER_OF_RTS, SMS_SC_NUMBER_OF_RTS);", "",
        "typedef union", "{", "    SMS_Commands_t rts;", "    uint16         buf[SC_RTS_BUFF_SIZE];", "} SMS_Sequence_t;", "",
        f"SMS_Sequence_t SMS_Rts{number} = {{",
        f"    /* {limits.field}[{limit.transition}].to_mode: SET_MODE {_text(limits.modes[limit.to_mode])}, only from "
        f"{_text(limits.modes[limit.from_mode])} */", "    .rts.h1 = {.WakeupCount = 0},",
        f"    .rts.c1 = {_pair(software.command_base, code, limit.to_mode, limit.from_mode)},",
        f"    /* {wait} s later LC looks at this change again */", f"    .rts.h2 = {{.WakeupCount = {wait}}},",
        f"    .rts.c2 = {_pair(messages.LC_COMMANDS, messages.LC_SET_ACTIONPOINT, limit.number, messages.LC_ACTIVE)},", "};", "",
        f"CFE_TBL_FILEDEF(SMS_Rts{number}, SC.RTS_TBL{number:03d}, SMS mode change, sc_rts{number:03d}.tbl)", ""])


# -- HK and DS ----------------------------------------------------------------------------------------------------------


def housekeeping_entries(software: FlightSoftware) -> str:
    """What a user adds to the tables of HK and DS. The tables of the sample mission have entries of other apps, so the
    app writes no whole table."""
    base, headers = software.telemetry_base, messages.TELEMETRY_HEADER
    unused = "{ DS_UNUSED, DS_UNUSED, DS_UNUSED, DS_UNUSED, DS_UNUSED }"
    listed = [(base + number, name) for number, name, *_ in messages.LINK_MESSAGES if number != messages.EVENT]
    listed += [(port.id, port.name) for port in software.ports]
    filters = "\n".join(
        f"      {{ CFE_SB_MSGID_WRAP_VALUE(0x{number:04X}), /* {_text(name)} */\n"
        f"        {{ {{ {'FILE_ALL_APP_HK_PKTS' if number == base else 'FILE_ALL_APP_TLM_PKTS'}, DS_BY_COUNT, 1, 1, 0 }},\n"
        f"          {unused},\n          {unused},\n          {unused} }} }}," for number, name in [
            (base + messages.EVENT, "SMS_EVENT"), *listed])
    return f"""Entries for the apps HK and DS of cFS. A run does not need them.

HK: the state of the link in the combined packet of the sample mission
Put this entry in place of an unused one in apps/hk/fsw/tables/hk_cpy_tbl.c.
Its fields are: message, from octet, combined packet, to octet, octets.

    /* SMS_HK */
    {{ CFE_SB_MSGID_WRAP_VALUE(0x{base:04X}), {headers}, CFE_SB_MSGID_WRAP_VALUE(HK_COMBINED_PKT1_MID), 32, {_HOUSEKEEPING_OCTETS} }},

DS: the messages of the run in the files of DS
Put the entries that you want in place of unused ones in
apps/ds/fsw/tables/ds_filter_tbl.c. DS writes nothing until its file table
has a file that is on, and until the command SET_APP_STATE turns DS on.

{filters}
"""


# -- all of them ----------------------------------------------------------------------------------------------------------


def tables(scenario, software: FlightSoftware, schedule: Schedule | None = None) -> dict[str, str]:
    """Each file's place in the folder and its text."""
    found = {_ENTRIES_NAME: housekeeping_entries(software)}
    for number in range(len(schedule.sequences) if schedule is not None else 0):
        found[_SEQUENCE_NAMES[number]] = sequence_table(software, schedule, number)
    limits = limits_in(scenario, software.spacecraft)
    if limits.limits and not limits.problem and software.modes:
        found |= {_WATCHPOINTS_NAME: watchpoint_table(software, limits), _ACTIONPOINTS_NAME: actionpoint_table(software, limits)}
        found |= {f"tables/sc_rts{limit.number + 1:03d}.c": change_sequence(software, limits, limit) for limit in limits.limits}
    return found
