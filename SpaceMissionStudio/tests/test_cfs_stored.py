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

"""The stored commands of a plan and the mode changes as tables of the cFS
apps SC and LC (``cfs.stored``, docs/cfs/CFS_PLAN.md, section 8). The tables
compile here with stand-ins for the headers of cFS;
``cpp/tests/test_cfs_real.py`` flies them with a real one."""

from __future__ import annotations

import csv
import re
import shutil
import subprocess
from dataclasses import replace

import pytest

pytest.importorskip("Basilisk")

from spacemissionstudio import api, cli
from spacemissionstudio.cfs import describe, files, stored
from spacemissionstudio.cfs.errors import CfsError
from spacemissionstudio.operations.plan import Activity, Plan
from spacemissionstudio.schema.cfs import CfsLimitsConfig, limits_of, limits_problem
from spacemissionstudio.schema.operations import ActivityTypeConfig, HorizonConfig, OperationsConfig, SpacecraftPlanningConfig

_HEADERS = {"cfe.h": """#include <stdint.h>
typedef uint16_t uint16; typedef uint32_t uint32;
#define CompileTimeAssert(Condition, Message) typedef char Message[(Condition) ? 1 : -1]
typedef struct { unsigned char octets[8]; } CFE_MSG_CommandHeader_t;
#define CFE_MSG_CMD_HDR_INIT(id, size, code, sum) {{(id) >> 8, (id) & 0xFF, 0xC0, 0, 0, (size) - 7, code, sum}}
#define CFE_SB_MSGID_WRAP_VALUE(id) id
#define CFE_SB_MSGID_RESERVED 0
""", "cfe_tbl_filedef.h": "#define CFE_TBL_FILEDEF(object, name, text, file) const char *file_of_table = #name;\n",
            "sc_platform_cfg.h": "#define SC_ATS_BUFF_SIZE 8000\n#define SC_RTS_BUFF_SIZE 150\n#define SC_MAX_ATS_CMDS 1000\n"
                                 "#define SC_NUMBER_OF_RTS 4\n",
            "sc_tbl.h": """typedef struct { uint16 CmdNumber, Pad, TimeTag_MS, TimeTag_LS; } SC_AtsEntryHeader_t;
typedef struct { uint32 WakeupCount; } SC_RtsEntryHeader_t;
""", "cfe_evs_extern_typedefs.h": "#define CFE_EVS_EventType_INFORMATION 2\n",
            "lc_platform_cfg.h": "#define LC_MAX_WATCHPOINTS 176\n#define LC_MAX_ACTIONPOINTS 176\n",
            "lc_msgdefs.h": "enum { LC_RPN_AND = 0xFFFA, LC_RPN_EQUAL = 0xFFFE, LC_APSTATE_ACTIVE = 1, LC_APSTATE_NOT_USED = 0 };\n",
            "lc_tbl.h": """enum { LC_DATA_WATCH_NOT_USED, LC_DATA_WATCH_FLOAT_LE, LC_DATA_WATCH_UDWORD_LE, LC_OPER_NONE, LC_OPER_LT,
       LC_OPER_GT, LC_OPER_EQ, LC_BITMASK_NONE };
typedef struct { int DataType, OperatorID, MessageID, WatchpointOffset, BitMask, ResultAgeWhenStale;
                 union { float Float32; uint32 Unsigned32; } ComparisonValue; } LC_WDTEntry_t;
typedef struct { int DefaultState, MaxPassiveEvents, MaxPassFailEvents, MaxFailPassEvents, RTSId, MaxFailsBeforeRTS, EventType,
                 EventID; char EventText[32]; uint16 RPNEquation[20]; } LC_ADTEntry_t;
"""}


@pytest.fixture
def scenario():
    """Template 56: two modes and two mode changes."""
    return api.load(api.template("56_flight_software_modes_with_cfs"))


def _with_plan(flown, times_s: list[tuple[float, float]], pointing: str = "sun") -> Plan:
    name, start = flown.spacecraft[0].name, "2030-01-01T00:00:00Z"
    flown.epoch_utc = start
    flown.operations = OperationsConfig(
        horizon=HorizonConfig(start, "2030-01-02T00:00:00Z"),
        activity_types=[ActivityTypeConfig("bask", "calibration", pointing, duration_s=1.0, power_w=5.0)],
        spacecraft=[SpacecraftPlanningConfig(name, default_pointing="nadir")])
    return Plan(start, 0.0, 86400.0, activities=[
        Activity(f"bask-{number}", name, "bask", "calibration", first, last, pointing=pointing)
        for number, (first, last) in enumerate(times_s, 1)])


def _compile(texts: dict[str, str], folder) -> None:
    compiler = shutil.which("gcc") or shutil.which("cc")
    if compiler is None:
        pytest.skip("no C compiler")
    for name, text in _HEADERS.items():
        (folder / name).write_text(text, encoding="utf-8")
    tables = {name: text for name, text in texts.items() if name.endswith(".c")}
    assert tables
    for name, text in tables.items():
        path = folder / name.removeprefix("tables/")
        path.write_text(text, encoding="utf-8")
        done = subprocess.run([compiler, "-std=c11", "-Wall", "-Werror", f"-I{folder}", "-c", str(path), "-o", str(path) + ".o"],
                              capture_output=True, text=True, timeout=60, check=False)
        assert done.returncode == 0, done.stderr


def test_the_tables_compile_and_have_the_times_of_the_plan(scenario, tmp_path):
    """SC knows whole seconds, so a command between two of them goes with the next one. What cFS cannot do is named."""
    plan = _with_plan(scenario, [(60.0, 90.25), (200.0, 260.0)])
    software = describe.describe(scenario)
    schedule = stored.schedule_of(scenario, software, plan)
    assert [(each.time_s, each.first, round(each.waits_s, 2)) for each in schedule.commands] == [
        (60, 1, 0.0), (91, 0, 0.75), (200, 1, 0.0), (260, 0, 0.0)]
    assert len(schedule.left_out) == 4 and "it is a load of the activity" in schedule.left_out[0]
    texts = files.texts(scenario, software, schedule)
    _compile(texts, tmp_path)
    table = texts["tables/sc_ats1.c"]
    assert "#define SMS_START 1577923237u" in table and table.count("SMS_TIME(") == 5
    assert "bask-1, SET_POINTING mode nadir at 90.2 s, 0.75 s after its time" in table
    sources = texts[files.SOURCES_NAME]
    assert "| 1 | 2 | 91 | 0.75 | SET_MODE 0 any | bask-1" in sources and "Not in the sequences:" in sources
    assert "--cfs-plan" in texts[files.STEPS_NAME] and "tables/sc_ats*.c" in texts[files.STEPS_NAME]


def test_a_long_plan_becomes_two_sequences(scenario):
    """The first ends with the command that starts the second, which begins at a later second. More is refused."""
    software = describe.describe(scenario)
    plan = _with_plan(scenario, [(10.0 * place, 10.0 * place + 5.0) for place in range(1, 501)])
    schedule = stored.schedule_of(scenario, software, plan)
    first, second = schedule.sequences
    assert len(first) < stored.CAPACITY and len(first) + len(second) == 1000 and second[0].time_s > first[-1].time_s
    texts = stored.tables(scenario, software, schedule)
    assert "The other sequence goes on with the plan." in texts["tables/sc_ats1.c"] and "SC.ATS_TBL2" in texts["tables/sc_ats2_test.c"]
    longer = _with_plan(scenario, [(10.0 * place, 10.0 * place + 5.0) for place in range(1, 1001)])
    with pytest.raises(CfsError, match="holds two sequences of 800"):
        stored.schedule_of(scenario, software, longer)
    many = replace(schedule, sequences=(tuple(replace(first[0], time_s=7) for _ in range(9)),))
    assert stored.schedule_notes(many) == ["At 7 s there are 9 commands. SC sends 8 in a second, so the last ones are later."]


def test_a_plan_that_does_not_fit_is_refused(scenario):
    """A pointing without a mode is left out with its reason; a plan with another start is an error."""
    software = describe.describe(scenario)
    plan = _with_plan(scenario, [(60.0, 90.0)], pointing="inertial")
    assert "the flight software has no mode for it" in stored.schedule_of(scenario, software, plan).left_out[0]
    plan.epoch_utc = "2030-01-03T00:00:00Z"
    with pytest.raises(CfsError, match="make the plan again"):
        stored.schedule_of(scenario, software, plan)
    scenario.operations = None
    with pytest.raises(CfsError, match="no operations planning"):
        stored.schedule_of(scenario, software, plan)


def test_the_mode_changes_are_limits_with_their_sequences(scenario, tmp_path):
    """A change from any mode is a limit for each mode that it can start from; LC compares 32 bits."""
    craft = scenario.spacecraft[0]
    craft.flight_software.transitions[0].from_mode = "any"
    limits = limits_of(craft.flight_software, craft.cfs.limits)
    assert [(each.number, each.transition, each.from_mode, each.to_mode, each.count) for each in limits] == [
        (0, 0, 0, 1, 6), (1, 1, 1, 0, 6)]
    texts = files.texts(scenario, describe.describe(scenario))
    _compile(texts, tmp_path)
    watch, action = texts["tables/lc_def_wdt.c"], texts["tables/lc_def_adt.c"]
    assert "above 0.52, in 32 bits 0.519999981" in watch and ".ComparisonValue.Float32 = 0.519999981f" in watch
    assert ".RTSId = 2, .MaxFailsBeforeRTS = 6" in action and ".RPNEquation = {1, 3, LC_RPN_AND, LC_RPN_EQUAL}" in action
    assert watch.count("= UNUSED,") == 172 and action.count("= UNUSED,") == 174
    assert re.search(r"SET_MODE nominal, only from charge.*?, 0, 1\}", texts["tables/sc_rts002.c"], re.DOTALL)
    craft.flight_software.transitions[0].hold_s = 1.0e6  # [s]
    assert "LC cannot count that far" in limits_problem(craft.flight_software, CfsLimitsConfig())
    assert "need 2 relative sequences" in limits_problem(craft.flight_software, CfsLimitsConfig(sequences=1))


def test_the_command_writes_the_tables_and_takes_away_those_of_another_plan(scenario, tmp_path, capsys):
    """Files of the app that are not written any more go away: a build of cFS would take them. The state says what fits."""
    plan = _with_plan(scenario, [(60.0, 90.0)])
    paths = [str(path) for path in (scenario.save(tmp_path / "mission.json") or tmp_path / "mission.json",
                                    plan.save(tmp_path / "plan.json"))]
    out = tmp_path / "out"
    assert cli.main(["cfs", "files", paths[0], "--out", str(out), "--plan", paths[1]]) == 0, capsys.readouterr().err
    assert (out / "tables" / "sc_ats1.c").exists()
    loaded, craft = api.load(paths[0]), scenario.spacecraft[0].name
    assert "They fit" in files.files_text(out, loaded, craft, plan=Plan.load(paths[1]))
    assert "without the plan" not in files.files_text(out, loaded, craft) and "for another plan" in files.files_text(out, loaded, craft)
    assert cli.main(["cfs", "files", paths[0], "--out", str(out)]) == 0
    assert not (out / "tables" / "sc_ats1.c").exists() and (out / "tables" / "sc_rts001.c").exists()
    assert "without the plan" in files.files_text(out, loaded, craft, plan=plan)
    assert cli.main(["cfs", "files", paths[0], "--out", str(out), "--plan", paths[0]]) == 3
    assert "is not a plan" in capsys.readouterr().err
    with (out / files.COMMANDS_NAME).open(encoding="utf-8") as stream:
        assert any(row["command"] == "SET_MODE" for row in csv.DictReader(stream))
