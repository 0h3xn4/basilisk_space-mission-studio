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

"""The files that the user of a cFS needs for a scenario (docs/cfs/CFS_PLAN.md,
section 8): the entry for its schedule table, the stored commands and limits
as tables of its apps SC and LC (:mod:`.stored`), two C headers with the message
IDs and the structures, the XTCE file for a ground tool, the lists of
commands and parameters, where each entry comes from, and the steps.

The app writes them into a folder that the user names. It never writes into
a cFS and never builds one."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from pathlib import Path

from ..fsw_export.packets import SCALARS, flat_name
from ..ground_link.files import write_texts, written_for
from ..schema.cfs import SAMPLE_SEQUENCES
from . import messages, stored
from .errors import CfsError
from .flight_software import FlightSoftware, PortMessage, config_of
from .session import COMMAND_PORT, TELEMETRY_PORT
from .xtce import FILE_NAME as XTCE_NAME
from .xtce import xtce

RECORD_NAME = "cfs_files.json"
ENTRY_NAME, IDS_NAME, STRUCTURES_NAME = "tables/sch_lab_entry.txt", "inc/sms_msgids.h", "inc/sms_msgs.h"
COMMANDS_NAME, PARAMETERS_NAME = "commands.csv", "parameters.csv"
SOURCES_NAME, STEPS_NAME = "SOURCES.md", "README.txt"
TESTED_COMMIT = "015aaa342a14c4737b507d67cc16f94dc2cf5f68"  # of github.com/nasa/cFS (cpp/tests/build_cfs.sh)
_C_TYPES = {"<f8": "double", "<f4": "float", "|i1": "int8", "|u1": "uint8", "<i2": "int16", "<u2": "uint16", "<i4": "int32",
            "<u4": "uint32", "<i8": "int64", "<u8": "uint64"}
_WORDS = {"number": "Number", "value": "Value", "mode": "Mode", "from_mode": "FromMode", "wheel": "Wheel",
          "available": "Available", "device": "Device", "on": "On"}
_MEANINGS = {
    "number": "number of the parameter (parameters.csv)", "value": "its new value", "mode": "number of the mode",
    "from_mode": "the mode that must be in force, or 65535 for any", "wheel": "number of the reaction wheel",
    "available": "1: the flight software can use it, 0: it cannot", "device": "number of the device", "on": "1: on, 0: off"}

#: Changes the schedule table of the sample mission: a tick of 10 ms in which CI_LAB reads, and each other rate as before.
SCHEDULE_COMMAND = (
    r"sed -i -E -e 's/(\.TickRate = )10,/\1100,/' -e 's/(\{CFE_SB_MSGID_WRAP_VALUE\(\w+\), *)([0-9]+)/\1\20/' "
    r"-e '/^ *\.Config   = \{/a\        {CFE_SB_MSGID_WRAP_VALUE(CI_LAB_READ_UPLINK_MID), 1, 0},' "
    "sample_defs/tables/sch_lab_table.c")


def write_files(scenario, folder, spacecraft: str | None = None, model_base_dir: str | None = None,
                program: str | None = None, plan=None) -> list[Path]:
    """Write the files for ``spacecraft`` (None: the only one) of ``scenario``
    into ``folder``; returns their paths. A file that an earlier call wrote
    is replaced. Any other file that is in the way stops the call before it
    writes anything. ``program``: as in :func:`~.describe.describe`.
    ``plan``: the ``operations.plan.Plan`` whose command schedule becomes
    stored commands."""
    from .describe import describe

    software = describe(scenario, spacecraft, model_base_dir, program)
    schedule = stored.schedule_of(scenario, software, plan) if plan is not None else None
    return write_texts(Path(folder).resolve(), texts(scenario, software, schedule),
                       what_for(scenario, software.spacecraft, program, plan), RECORD_NAME, CfsError, tidy=True)


def what_for(scenario, spacecraft: str, program: str | None = None, plan=None) -> dict:
    """What the files were written for: they fit a run while it is the same."""
    text = json.dumps(scenario.to_dict(), sort_keys=True)
    found = {"scenario": hashlib.sha256(text.encode("utf-8")).hexdigest(), "spacecraft": spacecraft}
    if program:
        found["program"] = str(program)
    if plan is not None:
        from ..operations.exports import plan_sha256

        found["plan"] = plan_sha256(plan)
    return found


def files_text(folder, scenario, spacecraft: str, program: str | None = None, plan=None) -> str:
    """Whether the files in ``folder`` are for this run, in words; "" when the app wrote none there."""
    written, made_for = written_for(folder, RECORD_NAME)
    if not written:
        return ""
    wanted = what_for(scenario, spacecraft, program, plan)
    if made_for == wanted:
        return f"Written {written}. They fit this scenario."
    if made_for.get("spacecraft") != spacecraft:
        return f"Written {written} for the spacecraft {made_for.get('spacecraft')}. Write them again."
    if made_for.get("program") != (str(program) if program else None):
        return f"Written {written} for another flight software: the program is a different one. Write them again."
    if made_for.get("scenario") == wanted["scenario"]:
        return (f"Written {written} for another plan. Write them again." if made_for.get("plan") else
                f"Written {written} without the plan. Write them again when cFS must fly it.")
    return f"Written {written} for an older version of the scenario. Write them again."


def texts(scenario, software: FlightSoftware, schedule: stored.Schedule | None = None) -> dict[str, str]:
    """Each file's place in the folder and its text."""
    return {ENTRY_NAME: schedule_entry(), IDS_NAME: message_ids(scenario, software), STRUCTURES_NAME: structures(software),
            XTCE_NAME: xtce(software), COMMANDS_NAME: commands(software), PARAMETERS_NAME: parameters(software),
            **stored.tables(scenario, software, schedule),
            SOURCES_NAME: sources(scenario, software, schedule), STEPS_NAME: steps(scenario, software, schedule)}


# -- the table ---------------------------------------------------------------------------------------------------


def schedule_entry() -> str:
    """The one change to the schedule table of the sample mission."""
    return f"""The schedule table of cFS (sample_defs/tables/sch_lab_table.c)

CI_LAB takes the messages of the run when the scheduler tells it to, and else
each 500 ms. The table of the sample mission has no entry that tells it. With
this one CI_LAB reads each 10 ms, and a message is in cFS after about 5 ms.

Change three things in the table:

1. The tick is 10 ms:             .TickRate = 100,
2. Each other entry keeps its time, so its number gets 10 times larger.
3. The new entry is the first one:

        {{CFE_SB_MSGID_WRAP_VALUE(CI_LAB_READ_UPLINK_MID), 1, 0}},

This command, in the folder of cFS, does the three. Use it once:

{SCHEDULE_COMMAND}

Then build cFS again. "spacemissionstudio cfs status" shows how quick it is.
"""


# -- the C headers -----------------------------------------------------------------------------------------------


def _upper(text: str) -> str:
    return re.sub(r"\W+", "_", text).strip("_").upper()


def _names(prefix: str, texts_: list[str]) -> list[str]:
    """One C name for each text, each a different one."""
    found: list[str] = []
    for number, text in enumerate(texts_):
        name = f"{prefix}{_upper(text)}"
        found.append(name if name not in found else f"{name}_{number}")
    return found


def _head(software: FlightSoftware, guard: str, about: str) -> list[str]:
    return [f"/* {about}", f" * Written by SpaceMissionStudio for the spacecraft {_comment(software.spacecraft)}. Write it again after a",
            " * change to the scenario; SOURCES.md says where each entry comes from. */", f"#ifndef {guard}", f"#define {guard}", ""]


def _comment(text: str) -> str:
    """``text`` on one line, without the end of a C comment or a character that an old compiler cannot read."""
    return re.sub(r"\s+", " ", text.replace("*/", "* /")).encode("ascii", "replace").decode("ascii").strip()


def message_ids(scenario, software: FlightSoftware) -> str:
    """``sms_msgids.h``: the message IDs, the function codes, and the numbers that commands use."""
    lines = _head(software, "SMS_MSGIDS_H", "The message IDs, function codes and numbers of a run on the Software Bus.")
    rows = [(f"{name}_TLM_MID", f"0x{software.telemetry_base + number:04X}", text) for number, name, text, _ in messages.LINK_MESSAGES]
    rows += [(f"{name}_TLM_MID", f"0x{port.id:04X}", f"{port.message_type}, {port.direction}")
             for name, port in zip(_names("SMS_", [port.name for port in software.ports]), software.ports)]
    rows += [("SMS_CMD_MID", f"0x{software.command_base:04X}", "the commands to the flight software")]
    rows += [(f"SMS_{name}_CC", str(code), ", ".join(arguments) if software.takes(name) else "not in this scenario")
             for code, name, _, arguments in messages.ADAPTER_COMMANDS]
    rows += [(f"{name}_CC", str(messages.FIRST_PROGRAM_COMMAND + number), _of_program(each))
             for number, (name, each) in enumerate(zip(_program_names(software), software.program))]
    for prefix, names in (("SMS_MODE_", list(software.modes)), ("SMS_DEVICE_", list(software.devices)),
                          ("SMS_WHEEL_", _wheels(scenario, software)),
                          ("SMS_PARAMETER_", [parameter.name for parameter in software.parameters])):
        rows += [(define, str(number), name) for number, (define, name) in enumerate(zip(_names(prefix, names), names))]
    width = max(len(name) for name, _, _ in rows)
    lines += [f"#define {name:<{width}} {value:<6} /* {_comment(text)} */" if text else f"#define {name:<{width}} {value}"
              for name, value, text in rows]
    return "\n".join([*lines, "", "#endif", ""])


def _of_program(command) -> str:
    """What a command of the program is, with the words of the program if it has any."""
    text = _plain(command.description)
    return f"a command of the program: {text}" if text else "a command of the program"


def _program_names(software: FlightSoftware) -> list[str]:
    return _names("SMS_PROGRAM_", [each.name for each in software.program])


def _wheels(scenario, software: FlightSoftware) -> list[str]:
    craft = next(each for each in scenario.spacecraft if each.name == software.spacecraft)
    names = [actuator.name for actuator in craft.actuators if actuator.kind == "reaction_wheel"]
    return [names[number] if number < len(names) else str(number) for number in range(software.wheels)]


def structures(software: FlightSoftware) -> str:
    """``sms_msgs.h``: the C structure of each message and command. The
    compiler of cFS checks the size and the places of the fields."""
    lines = _head(software, "SMS_MSGS_H", "The messages of a run on the Software Bus, as C structures.")
    lines += ["#include <stddef.h>", "", '#include "common_types.h"', '#include "cfe_msg_hdr.h"', "",
              "/* The data of a port are the Basilisk message as it is in the memory: a quaternion has its scalar first.",
              " * The names and the comments of these fields are those of Basilisk (ISC licence, copyright 2016 Autonomous Vehicle",
              " * Systems Lab, University of Colorado at Boulder). */", ""]
    checks = ["CompileTimeAssert(sizeof(CFE_MSG_TelemetryHeader_t) == 16, SMS_TELEMETRY_HEADER_SIZE);",
              "CompileTimeAssert(sizeof(CFE_MSG_CommandHeader_t) == 8, SMS_COMMAND_HEADER_SIZE);"]
    for _, name, text, fields in messages.LINK_MESSAGES:
        lines += [f"/* {text} */", "typedef struct", "{", "    CFE_MSG_TelemetryHeader_t TelemetryHeader;"]
        lines += [f"    {'char' if kind == 'text' else _C_TYPES[kind]} {field}{f'[{count}]' if count > 1 else ''}; /* {meaning} */"
                  for field, kind, count, meaning in fields]
        lines += [f"}} {name}_Tlm_t;", ""]
        size = sum(count * (1 if kind == "text" else SCALARS[kind][1] // 8) for _, kind, count, _ in fields)
        checks.append(f"CompileTimeAssert(sizeof({name}_Tlm_t) == {messages.TELEMETRY_HEADER + size}, {name}_SIZE);")
    for port in software.ports:
        lines += _port_structure(port)
        checks.append(f"CompileTimeAssert(sizeof(SMS_{port.name}_Tlm_t) == {messages.TELEMETRY_HEADER + port.octets}, "
                      f"SMS_{port.name}_SIZE);")
        checks += [f"CompileTimeAssert(offsetof(SMS_{port.name}_Tlm_t, {flat_name(each.field.name)}) == "
                   f"{messages.TELEMETRY_HEADER + each.field.offset}, SMS_{port.name}_{flat_name(each.field.name)});"
                   for each in port.fields]
    lines += ["/* A command without arguments */", "typedef struct", "{", "    CFE_MSG_CommandHeader_t CommandHeader;",
              "} SMS_NoArgs_Cmd_t;", ""]
    for code, name, layout, arguments in messages.ADAPTER_COMMANDS:
        if arguments:
            lines += [f"/* Function code {code}: {name} */", "typedef struct", "{", "    CFE_MSG_CommandHeader_t CommandHeader;",
                      *_arguments(layout, arguments), f"}} SMS_{name}_Cmd_t;", ""]
    for name, each in zip(_program_names(software), software.program):
        if each.arguments:
            lines += [f"/* {_comment(f'{each.name}, {_of_program(each)}')} */", "typedef struct", "{",
                      "    CFE_MSG_CommandHeader_t CommandHeader;", f"    double Arguments[{each.arguments}];", f"}} {name}_Cmd_t;", ""]
    return "\n".join([*lines, "/* The compiler stops here when its structures differ from the messages of the run. */", *checks, "",
                      "#endif", ""])


def _port_structure(port: PortMessage) -> list[str]:
    lines = [f"/* {port.name}: {port.message_type}, {port.direction} */", "typedef struct", "{",
             "    CFE_MSG_TelemetryHeader_t TelemetryHeader;"]
    end = 0
    for each in port.fields:
        size = SCALARS[each.field.kind][1] // 8
        lines += _gap(end, each.field.offset, size)
        text = _comment(" ".join(filter(None, (f"[{each.unit}]" if each.unit else "", each.description))))
        array = f"[{each.field.count}]" if each.field.count > 1 else ""
        lines.append(f"    {_C_TYPES[each.field.kind]} {flat_name(each.field.name)}{array};" + (f" /* {text} */" if text else ""))
        end = each.field.offset + each.field.count * size
    largest = max((SCALARS[each.field.kind][1] // 8 for each in port.fields), default=1)
    return [*lines, *_gap(end, port.octets, largest), f"}} SMS_{port.name}_Tlm_t;", ""]


def _gap(end: int, start: int, alignment: int) -> list[str]:
    """Octets that the compiler would not leave free by itself."""
    if -(-end // alignment) * alignment == start:
        return []
    return [f"    uint8 gap_{end}[{start - end}];"]


def _arguments(layout: str, arguments: tuple[str, ...]) -> list[str]:
    lines, names = [], iter(arguments)
    for part in re.findall(r"4x|\w", layout):
        lines.append("    uint32 Spare;" if part == "4x" else f"    {_C_TYPES[messages.ARGUMENT_KINDS[part]]} {_WORDS[next(names)]};")
    return lines


# -- the lists ---------------------------------------------------------------------------------------------------


def _table(head: tuple[str, ...], rows: list[tuple]) -> str:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([head, *rows])
    return out.getvalue()


def commands(software: FlightSoftware) -> str:
    """``commands.csv``: one line for each argument of each command that this scenario takes."""
    highest = {"number": len(software.parameters) - 1, "mode": len(software.modes) - 1, "from_mode": messages.ANY_MODE,
               "wheel": software.wheels - 1, "device": len(software.devices) - 1, "available": 1, "on": 1}
    meanings = {messages.FIRST_PROGRAM_COMMAND + number: _of_program(each)
                for number, each in enumerate(software.program)}
    rows = []
    for code, name, layout, arguments in software.commands:
        if not software.takes(name):
            continue
        start = (name, f"0x{software.command_base:04X}", code)
        kinds = [_C_TYPES[messages.ARGUMENT_KINDS[letter]] for letter in layout.replace("4x", "")]
        rows += [(*start, argument, kind, 0 if argument in highest else "", highest.get(argument, ""), meanings.get(code) or _MEANINGS[argument])
                 for argument, kind in zip(arguments, kinds)] or [(*start, "", "", "", "", meanings.get(code, ""))]
    return _table(("command", "message_id", "function_code", "argument", "type", "minimum", "maximum", "meaning"), rows)


def parameters(software: FlightSoftware) -> str:
    """``parameters.csv``: the numbers that SET_PARAMETER can change."""
    return _table(("number", "parameter", "value", "unit", "needs_reset", "meaning"), [
        (each.number, each.name, repr(each.value), each.unit, "yes" if each.needs_reset else "no", _plain(each.description))
        for each in software.parameters])


def _plain(text: str) -> str:
    return text.lstrip("- ").strip()


def sources(scenario, software: FlightSoftware, schedule: stored.Schedule | None = None) -> str:
    """``SOURCES.md``: where each entry comes from."""
    index = next(number for number, each in enumerate(scenario.spacecraft) if each.name == software.spacecraft)
    craft, config = f"spacecraft[{index}]", config_of(scenario, software.spacecraft)
    own = {message.message: f"{craft}.cfs.messages[{number}]" for number, message in enumerate(config.messages)}
    lines = [f"# Where each entry comes from: {software.spacecraft} in {scenario.name}", "",
             "A field is a place in the scenario file. The other entries are the same for each scenario.", "",
             "## Messages", "", "| ID | Message | Every | Comes from | Field |", "|---|---|---|---|---|"]
    lines += [f"| 0x{software.telemetry_base + number:04X} | {name} | - | the link | {craft}.cfs.telemetry_base |"
              for number, name, *_ in messages.LINK_MESSAGES]
    lines += [f"| 0x{port.id:04X} | {port.name} | {f'{port.interval_s:g} s' if port.interval_s else 'step'} | {_cell(port.producer)} | "
              f"{own.get(port.name, f'{craft}.cfs')} |" for port in software.ports]
    lines += [f"| - | {_cell(text)} | - | not sent | {own.get(text.split(':')[0].split(' ')[0], '-')} |" for text in software.left_out]
    lines += ["", "## Commands", "", f"Message ID 0x{software.command_base:04X} ({craft}.cfs.command_base).", "",
              "| Code | Command | In this scenario because of |", "|---|---|---|"]
    lines += [f"| {code} | {name} | {_because(name, craft) if software.takes(name) else 'no, it has none'} |"
              for code, name, *_ in messages.ADAPTER_COMMANDS]
    lines += [f"| {messages.FIRST_PROGRAM_COMMAND + number} | {_cell(each.name)} | the flight software program declares it |"
              for number, each in enumerate(software.program)]
    for title, names, field in (("Modes", software.modes, "flight_software.modes"), ("Wheels", _wheels(scenario, software), "actuators"),
                                ("Devices", software.devices, "instruments and rf_link")):
        if names:
            lines += ["", f"## {title}", "", f"From {craft}.{field}.", "", "| Number | Name |", "|---|---|",
                      *(f"| {number} | {_cell(name)} |" for number, name in enumerate(names))]
    if software.parameters:
        lines += ["", "## Parameters", "", "| Number | Parameter | Field |", "|---|---|---|"]
        lines += [f"| {each.number} | {each.name} | {f'{craft}.{each.scenario_path}' if each.scenario_path else 'the default of the module'} |"
                  for each in software.parameters]
    lines += _limit_sources(scenario, software) + (_command_sources(schedule) if schedule is not None else [])
    mission = config.mission
    lines += ["", "## Time", "", f"The run starts at {scenario.epoch_utc} UTC (epoch_utc). cFS counts {mission.time_scale} from "
              f"{mission.epoch}, with {mission.leap_seconds} leap seconds ({craft}.cfs.mission).", ""]
    return "\n".join(lines)


def _limit_sources(scenario, software: FlightSoftware) -> list[str]:
    """The mode changes as cFS has them."""
    limits = stored.limits_in(scenario, software.spacecraft)
    if not limits.changes:
        return []
    lines = ["", "## Mode changes as limits", ""]
    if limits.problem or not software.modes:
        return [*lines, f"No tables: {limits.problem or 'the program of a SIL run has the modes'}."]
    lines += ["| Actionpoint of LC | Sequence of SC | Mode change | LC compares with | Looks | Field |", "|---|---|---|---|---|---|"]
    for limit in limits.limits:
        value = limits.changes[limit.transition].value
        lines.append(f"| {limit.number} | {limit.number + 1} | {_cell(limits.text(limit))} | {stored.as_seen(value):.9g} | {limit.count} | "
                     f"{limits.field}[{limit.transition}] |")
    return [*lines, "", f"LC looks each {limits.sample_s:g} s of the simulation (cfs.limits.sample_s)."]


def _command_sources(schedule: stored.Schedule) -> list[str]:
    """The commands of the plan."""
    lines = ["", "## Stored commands", "", "| Sequence | Number | Time [s] | After the plan [s] | Command | Activity and request |",
             "|---|---|---|---|---|---|"]
    lines += [f"| {place} | {number} | {command.time_s} | {command.waits_s:.2f} | {command.name} {command.first} "
              f"{'any' if command.second == messages.ANY_MODE else command.second} | {_cell(command.source)} |"
              for place, sequence in enumerate(schedule.sequences, 1) for number, command in enumerate(sequence, 1)]
    for title, texts_ in (("Not in the sequences:", schedule.left_out), ("SC is later than the plan:", stored.schedule_notes(schedule))):
        if texts_:
            lines += ["", title, "", *(f"- {_cell(text)}" for text in texts_)]
    return lines


def _because(name: str, craft: str) -> str:
    return {"SET_PARAMETER": "the modules of the flight software", "DUMP_PARAMETERS": "the modules of the flight software",
            "SET_MODE": f"{craft}.flight_software.modes", "SET_WHEEL_AVAILABLE": f"{craft}.actuators",
            "SET_DEVICE_POWER": f"{craft}.instruments and rf_link"}.get(name, "each scenario has it")


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _table_steps(scenario, software: FlightSoftware, schedule: stored.Schedule | None) -> tuple[str, str, list[tuple[str, str]]]:
    """What the tables of SC and LC add to the second step and to the last one, and to the list of files."""
    names = [name for name in stored.tables(scenario, software, schedule) if name.endswith(".c")]
    if not names:
        return "", "", []
    build = ("   Copy each file that ends with .c from the folder tables into\n   sample_defs/tables. They take the place of the "
             "examples there.\n")
    more = [name.removeprefix("tables/") for name in names if re.search(r"sc_rts\d+", name) and int(name[-5:-2]) > SAMPLE_SEQUENCES]
    if more:
        build += (f"   The app SC of the sample mission has {SAMPLE_SEQUENCES} relative sequences. Set\n   SC_NUMBER_OF_RTS to more, and "
                  "add to sample_defs/cpu1/install_custom.cmake:\n" + "".join(f"     add_cfe_tables(sc {name})\n" for name in more))
    listed, run = [], ""
    if schedule is not None and schedule.sequences:
        listed.append(("tables/sc_ats*.c", "the plan as stored commands of SC"))
        run += ('   With "--cfs-plan" SC loads the stored commands of the plan and starts them\n   with the run. Later, in a second '
                "terminal, this does the same. SC then leaves\n   out what is past:\n     spacemissionstudio cfs start-plan"
                + (" --sequences 2" if len(schedule.sequences) > 1 else "") + "\n")
    if any("lc_def" in name for name in names):
        listed += [("tables/lc_def_*.c", "the mode changes as limits of LC"), ("tables/sc_rts*.c", "what SC does when LC finds one")]
        decides = config_of(scenario, software.spacecraft).limits.decided_by == "cfs"
        run += ("   LC decides the mode changes of this scenario (cfs.limits.decided_by).\n" if decides else
                "   The app decides the mode changes. LC does, when cfs.limits.decided_by is cfs.\n")
    return build, run, listed


def steps(scenario, software: FlightSoftware, schedule: stored.Schedule | None = None) -> str:
    """``README.txt``: what to do with the files."""
    build, run, tables_listed = _table_steps(scenario, software, schedule)
    listed = "\n".join(f"  {name:<25} {text}" for name, text in (
        (ENTRY_NAME, "the change of the schedule table"), *tables_listed,
        ("tables/hk_ds_entries.txt", "entries for the apps HK and DS, if you use them"),
        (IDS_NAME, "message IDs, function codes and numbers, for C"),
        (STRUCTURES_NAME, "the messages as C structures"),
        (XTCE_NAME, 'the messages in XTCE 1.2, for a ground tool. "--cfs-copy PORT"'),
        ("", "sends it a copy of each message"),
        (COMMANDS_NAME, "the commands with their arguments"),
        (PARAMETERS_NAME, "the parameters with their numbers"),
        (SOURCES_NAME, "the field of the scenario behind each entry")))
    return f"""cFS and the spacecraft {software.spacecraft} of the scenario {scenario.name}

cFS runs on Linux. Do these steps on the computer that has SpaceMissionStudio.
The app was tested with the commit {TESTED_COMMIT[:12]} of cFS.

READ THIS FIRST: the cFS of the sample mission takes commands from each
network of the computer, without a password. Close UDP port {COMMAND_PORT} in the
firewall, or use a computer without a network.

1. Get cFS:
     git clone https://github.com/nasa/cFS.git
     cd cFS
     git checkout {TESTED_COMMIT}
     git submodule update --init --recursive
2. Change the schedule table as {ENTRY_NAME} says.
{build}3. For an app of your own that uses the messages, copy the two headers of the
   folder inc into sample_defs/inc. A run needs no such app.
4. Build:
     make native_std.prep
     make native_std.install
5. Start cFS, and leave it running:
     cd build-native_std/exe/cpu1
     ./core-cpu1
   When it stops at once with an error about a queue:
     sudo sysctl -w fs.mqueue.msg_max=1000
6. Test the connection, in a second terminal:
     spacemissionstudio cfs status
7. Start the run. It takes as long as its simulated time:
     spacemissionstudio run SCENARIO.json --out-dir out --cfs 127.0.0.1:{COMMAND_PORT}:{TELEMETRY_PORT}
{run}
The files:
{listed}

Write the files again after a change to the scenario.
"""
