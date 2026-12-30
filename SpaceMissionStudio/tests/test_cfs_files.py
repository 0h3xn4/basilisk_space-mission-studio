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

"""The files that the app writes for a cFS (``cfs files``, docs/models/cfs.md):
C compiles the headers and finds each field where the run has it, the lists
have each command and parameter, each entry names its source, and no file
of the user is lost."""

import copy
import csv
import importlib.util
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from spacemissionstudio import api, cli
from spacemissionstudio.cfs import describe, files
from spacemissionstudio.cfs.errors import CfsError
from spacemissionstudio.cfs.flight_software import PortField, PortMessage
from spacemissionstudio.fsw_export.packets import PacketField
from spacemissionstudio.schema.cfs import CfsConfig, CfsMessageConfig, CfsMissionConfig

_ROOT = Path(__file__).resolve().parents[1]
_TEMPLATE = "07_attitude_pointing_with_adcs_hardware"
#: The two headers of cFE that sms_msgs.h needs, in short: the same names and sizes. cpp/tests/test_cfs_real.py has cFE's own.
_CFE = {"common_types.h": """#include <stdint.h>
typedef uint8_t uint8; typedef uint16_t uint16; typedef uint32_t uint32; typedef uint64_t uint64;
typedef int8_t int8; typedef int16_t int16; typedef int32_t int32; typedef int64_t int64;
#define CompileTimeAssert(Condition, Message) typedef char Message[(Condition) ? 1 : -1]
""", "cfe_msg_hdr.h": """typedef struct { uint8 octets[16]; } CFE_MSG_TelemetryHeader_t;
typedef struct { uint8 octets[8]; } CFE_MSG_CommandHeader_t;
"""}
_SCHEDULE = """SCH_LAB_ScheduleTable_t SCH_TBL_Structure =
{
    .TickRate = 10,
    .Config   = {
        {CFE_SB_MSGID_WRAP_VALUE(CFE_ES_SEND_HK_MID),     40, 0}, /* every 4.0 seconds */
        {CFE_SB_MSGID_WRAP_VALUE(CF_WAKE_UP_MID),         1,  0}, /* every 0.1 seconds (example of 10 Hz packet) */
        {CFE_SB_MSGID_WRAP_VALUE(SBN_CMD_MID),             2, SBN_SCH_WAKEUP_CC}, /* every 0.2 seconds */
    }
};
"""


@pytest.fixture(scope="module")
def scenario():
    return api.load(api.template(_TEMPLATE))


def _compiler() -> str:
    found = shutil.which("gcc") or shutil.which("cc")
    if found is None:
        pytest.skip("no C compiler on this computer")
    return found


def _compile(texts: dict[str, str], folder: Path) -> subprocess.CompletedProcess:
    for name, text in _CFE.items():
        (folder / name).write_text(text, encoding="utf-8")
    for name in (files.IDS_NAME, files.STRUCTURES_NAME):
        (folder / Path(name).name).write_text(texts[name], encoding="utf-8")
    source = folder / "app.c"
    source.write_text('#include "sms_msgids.h"\n#include "sms_msgs.h"\n'
                      "int size(void) { return (int) sizeof(SMS_HK_Tlm_t) + SMS_CMD_MID; }\n", encoding="utf-8")
    return subprocess.run([_compiler(), "-std=c99", "-Wall", "-Wextra", "-Wpedantic", "-Werror", "-c", str(source), "-o",
                           str(folder / "app.o")], capture_output=True, text=True, timeout=60, check=False)


@pytest.mark.parametrize("template", ["07", "12", "19", "52"])
def test_the_headers_compile_and_have_the_layout_of_the_run(template, tmp_path):
    """The checks inside the header stop the compiler when a field is not where the message has it."""
    path = next((_ROOT / "spacemissionstudio" / "scenarios" / "templates").glob(f"{template}_*.json"))
    flown = api.load(path)
    done = _compile(files.texts(flown, describe.describe(flown, model_base_dir=str(path.parent))), tmp_path)
    assert done.returncode == 0, done.stderr


def test_a_layout_with_gaps_gets_fields_for_them(scenario, tmp_path):
    """Two fields that the compiler would put closer together, and free octets at the end."""
    fields = tuple(PortField(PacketField(*each), "", "") for each in (("a", "|u1", 1, 0), ("b[0].c", "<f8", 1, 16),
                                                                      ("d", "<i4", 1, 24)))
    port = PortMessage(0x0A40, "made_up", "MadeUp", 48, "input", "nothing", 1.0, fields)
    software = describe.describe(scenario)
    changed = replace(software, ports=(*software.ports, port))
    texts = files.texts(scenario, changed)
    assert "uint8 gap_1[15];" in texts[files.STRUCTURES_NAME] and "uint8 gap_28[20];" in texts[files.STRUCTURES_NAME]
    done = _compile(texts, tmp_path)
    assert done.returncode == 0, done.stderr
    assert texts[files.XTCE_NAME].count('parameterRef="made_up__gap_') == 15 + 20


def test_the_lists_have_each_command_and_parameter(scenario):
    """Template 07 has wheels and parameters, but no modes and no devices."""
    software = describe.describe(scenario)
    texts = files.texts(scenario, software)
    commands = list(csv.DictReader(texts[files.COMMANDS_NAME].splitlines()))
    assert {row["command"] for row in commands} == {"NOOP", "RESET_COUNTERS", "RESET", "ENABLE", "DISABLE", "SET_PARAMETER",
                                                    "DUMP_PARAMETERS", "SET_WHEEL_AVAILABLE"}
    wheel = next(row for row in commands if row["argument"] == "wheel")
    assert (wheel["message_id"], wheel["function_code"], wheel["type"], wheel["minimum"], wheel["maximum"]) == (
        "0x1A00", "8", "uint16", "0", "3")
    parameters = list(csv.DictReader(texts[files.PARAMETERS_NAME].splitlines()))
    assert [row["parameter"] for row in parameters] == [each.name for each in software.parameters]
    assert float(parameters[5]["value"]) == software.parameters[5].value
    sources = texts[files.SOURCES_NAME]
    assert "| 5 | mrpFeedback.K | spacecraft[0].control_params.K |" in sources and "| 7 | SET_MODE | no, it has none |" in sources
    assert "#define SMS_WHEEL_RW_1 " in texts[files.IDS_NAME]


def test_the_files_have_what_the_scenario_says(scenario):
    """Other message IDs, an interval, a port that does not go, and the time of another mission."""
    flown = copy.deepcopy(scenario)
    flown.spacecraft[0].cfs = CfsConfig(2.0, "0x0B00", "0x1B00", CfsMissionConfig("2000-01-01T00:00:00", "UTC"), [
        CfsMessageConfig("reactionWheels_rwSpeedOutMsg", "0x0C05", 0.0), CfsMessageConfig("simpleNav_attOutMsg", sent=False)])
    texts = files.texts(flown, describe.describe(flown))
    sources, ids = texts[files.SOURCES_NAME], texts[files.IDS_NAME]
    assert "| 0x0C05 | reactionWheels_rwSpeedOutMsg | step |" in sources and "spacecraft[0].cfs.messages[0]" in sources
    assert "simpleNav_attOutMsg: the scenario says so | - | not sent | spacecraft[0].cfs.messages[1] |" in sources
    assert "cFS counts UTC from 2000-01-01T00:00:00" in sources
    assert "0x0C05" in ids and "0x1B00" in ids and "0x0B12" in ids and "SIMPLENAV" not in ids


@pytest.mark.skipif(sys.platform == "win32" or shutil.which("sed") is None, reason="cFS and the command run on Linux")
def test_the_command_changes_the_schedule_as_the_trial_did(tmp_path):
    """The command of sch_lab_entry.txt gives the table that cpp/tests/build_cfs.sh builds for the tests with the real cFS."""
    spec = importlib.util.spec_from_file_location("cfs_tables", _ROOT / "docs/developer/cfs-trial/cfs_tables.py")
    trial = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trial)
    table = tmp_path / "sample_defs/tables/sch_lab_table.c"
    table.parent.mkdir(parents=True)
    table.write_text(_SCHEDULE, encoding="utf-8")
    command = next(line for line in files.schedule_entry().splitlines() if line.startswith("sed "))
    subprocess.run(["bash", "-c", command], cwd=tmp_path, check=True, timeout=60)
    assert table.read_text(encoding="utf-8") == trial.scheduled(_SCHEDULE)


def test_the_command_writes_the_files_and_loses_none_of_the_user(tmp_path, capsys):
    """A second call replaces the app's own files, and stops before one that the user changed."""
    out = tmp_path / "for_cfs"
    arguments = ["cfs", "files", str(api.template(_TEMPLATE)), "--out", str(out)]
    assert cli.main(arguments) == 0 and cli.main(arguments) == 0
    assert "README.txt has the steps." in capsys.readouterr().out
    assert sorted(path.relative_to(out).as_posix() for path in out.rglob("*") if path.is_file()) == sorted([
        files.ENTRY_NAME, files.IDS_NAME, files.STRUCTURES_NAME, files.XTCE_NAME, files.COMMANDS_NAME, files.PARAMETERS_NAME,
        files.SOURCES_NAME, files.STEPS_NAME, files.RECORD_NAME, "tables/hk_ds_entries.txt"])
    (out / files.IDS_NAME).write_text("mine", encoding="utf-8")
    assert cli.main(arguments) == 3
    assert "inc/sms_msgids.h. Move them" in capsys.readouterr().err
    assert (out / files.IDS_NAME).read_text(encoding="utf-8") == "mine"
    with pytest.raises(CfsError, match="inc/sms_msgids.h"):
        api.cfs_files(api.load(api.template(_TEMPLATE)), out)
