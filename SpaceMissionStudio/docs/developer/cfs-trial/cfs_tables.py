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
"""Prepares a clone of nasa/cFS for the trial (README.md, "Repeat it"):

    python cfs_tables.py /path/to/cFS [--start 1577923237]

It changes the schedule table (one more entry, 100 ticks each second), and
writes the tables of the sequence test: two stored commands at absolute
times, one watchpoint, one actionpoint and one relative sequence. A table
that SMS writes is plain C: numbers, the types of cFS by name, and the
scenario field of each entry in a comment."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

MONITOR, ADAPTER = 0x0A01, 0x1A00  # message IDs of the trial
START_S = 1577923237  # [s] 2030-01-01 00:00:00 UTC in TAI from 1980-01-01, with 37 leap seconds
WHEEL_OFF, NOOP = 2, 0  # function codes of the trial's commands
LIMIT_DEG, SAMPLES = 60.0, 3  # the transition: a pointing error under 60 deg for 3 samples


def checksum(message_id: int, function: int, data: bytes) -> int:
    """The checksum of a command. It does not depend on the byte order of
    the target, so that the C file can give the values as numbers."""
    size = 8 + len(data)
    total = 0xFF
    for octet in (message_id >> 8, message_id & 0xFF, 0xC0, 0x00, (size - 7) >> 8, (size - 7) & 0xFF, function, *data):
        total ^= octet
    return total


def scheduled(source: str) -> str:
    """The schedule table with CI_LAB read at each tick of 10 ms, and every other rate as before."""
    if "CI_LAB_READ_UPLINK_MID" in source:
        return source
    source = source.replace(".TickRate = 10,", ".TickRate = 100,")
    source = re.sub(r"(\{CFE_SB_MSGID_WRAP_VALUE\(\w+\),\s*)(\d+)(,)", lambda m: f"{m[1]}{int(m[2]) * 10}{m[3]}", source)
    return source.replace(".Config   = {\n", ".Config   = {\n"
                          "        {CFE_SB_MSGID_WRAP_VALUE(CI_LAB_READ_UPLINK_MID), 1, 0},\n", 1)


HEAD = """/* Written by SpaceMissionStudio (trial). {what} */
#include "cfe.h"
#include "cfe_tbl_filedef.h"
{includes}
"""
UNUSED_REST = "".join(f"    [{i}] = UNUSED,\n" for i in range(1, 176))  # LC takes only a whole table; 176 is its default size
COMMAND = """typedef struct
{
    CFE_MSG_CommandHeader_t Header;
    uint32                  Value;
} SMS_ValueCmd_t;

"""


def value_command(function: int, value: int) -> str:
    total = checksum(ADAPTER, function, value.to_bytes(4, "big"))
    return (f"{{CFE_MSG_CMD_HDR_INIT(0x{ADAPTER:04X}, sizeof(SMS_ValueCmd_t), {function}, 0x{total:02X}), {value}}}")


def absolute_sequence(entries: list[tuple[int, int, int, str]]) -> str:
    """``entries``: time [s], function code, value, and where it comes from."""
    members = "".join(f"    SC_AtsEntryHeader_t h{i};\n    SMS_ValueCmd_t      c{i};\n" for i in range(1, len(entries) + 1))
    values = "".join(
        f"    /* {source} */\n    .ats.h{i} = {{.CmdNumber = {i}, .TimeTag_MS = 0x{time >> 16:04X}, "
        f".TimeTag_LS = 0x{time & 0xFFFF:04X}}},\n    .ats.c{i} = {value_command(function, value)},\n"
        for i, (time, function, value, source) in enumerate(entries, 1))
    return (HEAD.format(what="The command schedule as absolute time sequence 1.", includes='#include "sc_tbl.h"\n#include "sc_platform_cfg.h"')
            + COMMAND + "typedef struct\n{\n" + members + "} SMS_Ats_t;\n\ntypedef union\n{\n    SMS_Ats_t ats;\n"
            "    uint16    buf[SC_ATS_BUFF_SIZE];\n} SMS_AtsTable_t;\n\nSMS_AtsTable_t SMS_Ats1 = {\n" + values
            + "};\n\nCFE_TBL_FILEDEF(SMS_Ats1, SC.ATS_TBL1, SMS command schedule, sc_ats1.tbl)\n")


def relative_sequence(function: int, value: int, source: str) -> str:
    return (HEAD.format(what="Relative time sequence 1.", includes='#include "sc_tbl.h"\n#include "sc_platform_cfg.h"') + COMMAND
            + "typedef struct\n{\n    SC_RtsEntryHeader_t h1;\n    SMS_ValueCmd_t      c1;\n} SMS_Rts_t;\n\n"
            "typedef union\n{\n    SMS_Rts_t rts;\n    uint16    buf[SC_RTS_BUFF_SIZE];\n} SMS_RtsTable_t;\n\n"
            f"SMS_RtsTable_t SMS_Rts1 = {{\n    /* {source} */\n    .rts.h1 = {{.WakeupCount = 0}},\n"
            f"    .rts.c1 = {value_command(function, value)},\n}};\n\n"
            "CFE_TBL_FILEDEF(SMS_Rts1, SC.RTS_TBL001, SMS relative sequence, sc_rts001.tbl)\n")


def watchpoints(limit: float, source: str) -> str:
    return (HEAD.format(what="The limits of the scenario as watchpoints.", includes='#include "lc_platform_cfg.h"\n#include "lc_msgdefs.h"\n#include "lc_tbl.h"')
            + "#define UNUSED {.DataType = LC_DATA_WATCH_NOT_USED, .OperatorID = LC_OPER_NONE, \\\n"
            "                .MessageID = CFE_SB_MSGID_RESERVED, .BitMask = LC_BITMASK_NONE}\n\n"
            "LC_WDTEntry_t SMS_Wdt[LC_MAX_WATCHPOINTS] = {\n"
            f"    /* {source} */\n"
            "    [0] = {.DataType = LC_DATA_WATCH_FLOAT_LE, .OperatorID = LC_OPER_LT,\n"
            f"           .MessageID = CFE_SB_MSGID_WRAP_VALUE(0x{MONITOR:04X}), .WatchpointOffset = 16,\n"
            f"           .BitMask = LC_BITMASK_NONE, .ResultAgeWhenStale = 2, .ComparisonValue.Float32 = {limit}f}},\n"
            + UNUSED_REST + "};\n\n"
            "CFE_TBL_FILEDEF(SMS_Wdt, LC.LC_WDT, SMS watchpoints, lc_def_wdt.tbl)\n")


def actionpoints(samples: int, source: str) -> str:
    return (HEAD.format(what="The mode changes of the scenario as actionpoints.",
                        includes='#include "cfe_evs_extern_typedefs.h"\n#include "lc_platform_cfg.h"\n#include "lc_msgdefs.h"\n#include "lc_tbl.h"')
            + "#define UNUSED {.DefaultState = LC_APSTATE_NOT_USED, .EventType = CFE_EVS_EventType_INFORMATION, \\\n"
            "                .EventText = \" \", .RPNEquation = {0, LC_RPN_EQUAL}}\n\n"
            "LC_ADTEntry_t SMS_Adt[LC_MAX_ACTIONPOINTS] = {\n"
            f"    /* {source} */\n"
            "    [0] = {.DefaultState = LC_APSTATE_ACTIVE, .MaxPassiveEvents = 2, .MaxPassFailEvents = 2, .MaxFailPassEvents = 2,\n"
            f"           .RTSId = 1, .MaxFailsBeforeRTS = {samples}, .EventType = CFE_EVS_EventType_INFORMATION, .EventID = 1000,\n"
            '           .EventText = "pointing error under limit", .RPNEquation = {0, LC_RPN_EQUAL}},\n'
            + UNUSED_REST + "};\n\n"
            "CFE_TBL_FILEDEF(SMS_Adt, LC.LC_ADT, SMS actionpoints, lc_def_adt.tbl)\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cfs", type=Path, help="a clone of nasa/cFS that may be changed")
    parser.add_argument("--start", type=int, default=START_S, help="time of cFS at the start of the scenario [s]")
    options = parser.parse_args()
    folder = options.cfs / "sample_defs" / "tables"
    schedule = folder / "sch_lab_table.c"
    schedule.write_text(scheduled(schedule.read_text(encoding="utf-8")), encoding="utf-8")
    transition = "spacecraft[0].flight_software.transitions[0]"
    for name, text in (
            ("sc_ats1.c", absolute_sequence([
                (options.start + 12, NOOP, 1, "operations.plan[0]"), (options.start + 15, WHEEL_OFF, 2, "operations.plan[1]")])),
            ("sc_rts001.c", relative_sequence(WHEEL_OFF, 1, f"{transition}.to_mode")),
            ("lc_def_wdt.c", watchpoints(LIMIT_DEG, f"{transition}: pointing_error_deg below {LIMIT_DEG}")),
            ("lc_def_adt.c", actionpoints(SAMPLES, f"{transition}: hold_s is {SAMPLES} samples"))):
        (folder / name).write_text(text, encoding="utf-8")
        print(folder / name)


if __name__ == "__main__":
    main()
