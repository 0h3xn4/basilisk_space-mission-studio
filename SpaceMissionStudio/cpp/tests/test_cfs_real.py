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

"""Runs with a NASA cFS (docs/cfs/CFS_PLAN.md, section 14). ``SMS_CFS``
names the folder of a built one with its program ``core-cpu1``, made as
``cpp/tests/build_cfs.sh`` does. It has the ports of the sample mission, so
one test runs at a time. Nothing of cFS is in the app."""

from __future__ import annotations

import collections
import contextlib
import importlib.util
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from cfs_stand_in import message_id, own_program, run_time, with_changes, with_plan
from ground_link_runs import differences, fly, scenario

from spacemissionstudio import api
from spacemissionstudio.cfs.files import SCHEDULE_COMMAND
from spacemissionstudio.cfs import record
from spacemissionstudio.cfs.session import ADDRESS, CfsLink, CfsSession
from spacemissionstudio.sil.runner import SilOptions, run_sil

ROOT = Path(__file__).resolve().parents[2]

if not os.environ.get("SMS_CFS") or not os.environ.get("SMS_GROUND_LINK_LIBRARY"):
    pytest.skip("SMS_CFS names no built cFS, or SMS_GROUND_LINK_LIBRARY no build of cpp/ground_link", allow_module_level=True)


class Cfs:
    """A cFS that runs."""

    def __init__(self, folder: Path, log: Path):
        self._log = log.open("wb")
        self._process = subprocess.Popen([folder / "core-cpu1"], cwd=folder, stdout=self._log, stderr=subprocess.STDOUT)
        end_s = time.monotonic() + 30.0
        while not (found := api.cfs_status(CfsLink(connect_s=1.0))).connected or found.apps < 10:
            assert self._process.poll() is None and time.monotonic() < end_s, log.read_text(errors="replace")[-3000:]

    def stop(self, how=signal.SIGINT) -> None:
        self._process.send_signal(how)
        with contextlib.suppress(subprocess.TimeoutExpired):
            self._process.wait(5.0)
        self._process.kill()
        self._process.wait()
        self._log.close()


@pytest.fixture
def cfs(tmp_path):
    running = Cfs(Path(os.environ["SMS_CFS"]).resolve(), tmp_path / "cfs.log")
    yield running
    running.stop()


def short(seconds: float, step_s: float = 0.1):
    flown = scenario("07", 1)
    flown.sim_settings.dynamics_task_rate_s = step_s  # [s]
    flown.sim_settings.duration_days = seconds / 86400.0  # [day]
    return flown


def repeats(flown, folder: Path, first) -> None:
    """A run from the record in ``folder``, without cFS, is ``first`` again."""
    begin_s = time.monotonic()
    again = api.run(flown, cfs=CfsLink(repeat=str(folder / record.MESSAGES_NAME)))
    print(f"repeated in {time.monotonic() - begin_s:.1f} s")
    assert differences(first, again) == []
    for name in ("commands", "events", "clock_ms", "changes", "accepted", "refused"):
        assert getattr(again.cfs, name) == getattr(first.cfs, name)
    # The test of the connection asks for the first ones, before the record starts.
    assert [each for each in again.cfs.received if each.id != 0x0800] == [each for each in first.cfs.received if each.id != 0x0800]


def test_each_message_comes_back_from_cfs_as_it_went(cfs):
    """Through CI_LAB, the Software Bus and TO_LAB, for each port of the flight software."""
    flown = short(10.0)
    ports = [port.id for port in api.cfs_description(flown).ports]
    went, came = collections.defaultdict(list), collections.defaultdict(list)
    for port in ports:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as copy:
            copy.bind((ADDRESS, 0))
            copy.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 22)
            result = api.run(flown, cfs=CfsLink(pace=False, wait_for=port, copy_port=copy.getsockname()[1]))
            copy.settimeout(0.2)
            with contextlib.suppress(TimeoutError):
                while True:  # the copy of each message that goes, then of the same one that comes back
                    message = copy.recv(65536)
                    if message_id(message) == port:
                        (came if len(came[port]) < len(went[port]) else went)[port].append(message)
        assert result.cfs.late_answers == 0 and result.cfs.wrong_messages == 0
        assert len(went[port]) == 101 and went[port] == came[port]


def test_the_time_the_steps_and_the_results_at_real_time(cfs, tmp_path):
    """In a process of its own, as each run with cFS (docs/cfs/CFS_PLAN.md, section 3.3). The bounds are wide: the
    computer of a CI job does other work. The numbers of a quiet one are in docs/developer/cfs-trial/README.md."""
    flown = short(25.0)
    result = api.run(flown, tmp_path / "out", cfs=CfsLink(interval_s=0.0))
    report = result.cfs
    print("\n".join(report.summary_lines()), report.step_late, report.send_late, report.in_module, report.clock_ms, sep="\n")
    assert differences(fly(flown), result) == []
    assert report.time_is_set and report.step_late.count == 251 and report.step_late.median_ms < 2.0
    assert len(report.clock_ms) == 2 and max(abs(value) for _, value in report.clock_ms) < 5.0
    assert report.in_module.median_ms < 0.5
    assert any("1577923237" in event.text for event in report.events if event.app == "CFE_TIME")
    repeats(flown, tmp_path / "out", result)


def test_a_command_through_cfs_acts_in_the_run(cfs):
    sent_s = []

    def send() -> None:
        time.sleep(4.0)
        sent_s.append(time.monotonic())
        subprocess.run([sys.executable, "-m", "spacemissionstudio.cli", "cfs", "send", "SET_WHEEL_AVAILABLE", "1", "0"], check=True)

    sender = threading.Thread(target=send)
    sender.start()
    result = api.run(short(12.0), cfs=CfsLink())
    sender.join()
    assert [(each.text, each.result) for each in result.cfs.commands] == [("SET_WHEEL_AVAILABLE 1 0", "accepted")]
    speeds, acted_s = result.series["sat-1.rw_speeds"], result.cfs.commands[0].time_s
    after = speeds.data[speeds.time_s > acted_s + 0.15]
    assert len(after) > 5 and abs(after[:, 1] - after[0, 1]).max() < 1e-3 * abs(after[:, 0] - after[0, 0]).max()


def test_the_users_own_program_gets_its_command_from_cfs(cfs, tmp_path):
    """At real time: the command goes through CI_LAB and the Software Bus, the program takes it, and the actuators get
    what the program then says."""
    flown = short(12.0)
    name = flown.spacecraft[0].name
    program = own_program(flown, tmp_path / "export")
    sender = threading.Timer(6.0, lambda: api.cfs_send("32", 0.002))
    sender.start()
    link = CfsLink(interval_s=0.0)
    with CfsSession(link, flown) as session:
        result, report = run_sil(flown, name, SilOptions(program, cfs=session))
    sender.join()
    print("\n".join(result.cfs.summary_lines()), result.cfs.step_late, report.round_trip, sep="\n")
    (seen,) = result.cfs.commands
    assert (seen.text, seen.result) == ("program torque 0.002", "accepted")
    speeds = result.series["sat-1.rw_speeds"]
    first = speeds.data[:, 0]
    assert abs(first[speeds.time_s <= seen.time_s] - first[0]).max() < 1e-3 < abs(first[-1] - first[0])
    assert result.cfs.step_late.median_ms < 2.0


def test_when_cfs_is_killed_the_run_goes_on(cfs):
    flown = short(12.0)
    threading.Timer(6.0, lambda: cfs.stop(signal.SIGKILL)).start()
    result = api.run(flown, cfs=CfsLink())
    assert any("No message from cFS in the last" in note for note in result.cfs.notes), result.cfs.notes
    assert differences(fly(flown), result) == []


def with_tables(tmp_path: Path, flown, plan=None) -> Path:
    """A cFS like that of the tests, with the tables that the app writes for ``flown``."""
    made, folder, files = Path(os.environ["SMS_CFS"]).resolve(), tmp_path / "cpu1", tmp_path / "files"
    shutil.copytree(made / "cf", folder / "cf")
    shutil.copy2(made / "core-cpu1", folder)
    api.cfs_files(flown, files, plan=plan)
    includes = [f"-I{include}" for include in sorted((made / "for_tests").glob("table_include_*"))]
    sources = sorted((files / "tables").glob("*.c"))
    for source in sources:
        built = tmp_path / f"{source.stem}.o"
        done = subprocess.run(["gcc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-c", source, "-o", built, *includes],
                              capture_output=True, text=True, timeout=60, check=False)
        assert done.returncode == 0, done.stderr
        subprocess.run([made / "for_tests" / "elf2cfetbl", built], cwd=folder / "cf", check=True, timeout=60, capture_output=True)
    assert sources and all((folder / "cf" / f"{source.stem}.tbl").stat().st_mtime >= source.stat().st_mtime for source in sources)
    return folder


def seconds(flown, duration_s: float):
    flown.sim_settings.duration_days = duration_s / 86400.0  # [day]
    return flown


def test_lc_decides_the_mode_changes_when_the_app_would(tmp_path):
    """With the generated tables, LC finds each change in the sample in which the app finds it, and SC makes it within
    1.1 s (CFS-12)."""
    flown = seconds(with_changes(scenario("56", 1)), 24.0)
    running = Cfs(with_tables(tmp_path, flown), tmp_path / "cfs.log")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as copy:
            copy.bind((ADDRESS, 0))
            copy.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 22)
            result = api.run(flown, tmp_path / "out", cfs=CfsLink(copy_port=copy.getsockname()[1]))
            report = result.cfs
            copy.settimeout(0.2)
            decided_s = []
            with contextlib.suppress(TimeoutError):
                while True:
                    message = copy.recv(65536)
                    if message_id(message) == 0x0808 and message[16:19] == b"LC\0" and 1000 <= struct.unpack_from("<H", message, 36)[0]:
                        decided_s.append(run_time(message) - 1577923237.0)
    finally:
        running.stop()
    print("\n".join(report.summary_lines()), *report.changes, decided_s, sep="\n")
    assert len(report.changes) >= 4 and not any("mode change" in note for note in report.notes)
    assert [each.text.split(":")[0] for each in report.changes[:3]] == ["nominal to charge", "charge to nominal", "nominal to charge"]
    done = [each for each in report.changes if each.done_s is not None]
    assert len(done) >= 3 and all(each.done_s - each.cfs_s < 1.1 for each in done)
    for change, at in zip(report.changes, decided_s):
        sample = -(-round(change.app_s, 6) // 1.0)  # the first look of LC at or after the time of the app
        assert 0.0 <= at - sample < 0.1
    repeats(flown, tmp_path / "out", result)


def test_sc_flies_the_plan_from_its_stored_commands(tmp_path):
    """The command schedule as an absolute time sequence, started with the run: each command at its second."""
    flown = seconds(scenario("56", 1), 14.0)
    plan = with_plan(flown, [(2.0, 5.0), (7.4, 10.0)])
    running = Cfs(with_tables(tmp_path, flown, plan), tmp_path / "cfs.log")
    try:
        result = api.run(flown, tmp_path / "out", cfs=CfsLink(start_plan=True))
        report = result.cfs
        print("\n".join(report.summary_lines()), *report.commands, sep="\n")
        assert [(each.text, each.result) for each in report.commands] == [
            ("SET_MODE 1", "accepted"), ("SET_MODE 0", "accepted")] * 2
        assert all(-0.05 < each.time_s - at_s < 1.1 for each, at_s in zip(report.commands, (2.0, 5.0, 8.0, 10.0)))
        repeats(flown, tmp_path / "out", result)
        starter = threading.Timer(1.0, api.cfs_start_plan)  # during a run: SC leaves out what is past
        starter.start()
        report = api.run(flown, cfs=CfsLink()).cfs
        starter.join()
        assert [each.text for each in report.commands][-3:] == ["SET_MODE 0", "SET_MODE 1", "SET_MODE 0"]
        assert len(report.commands) == 3
    finally:
        running.stop()


def test_a_cfs_with_other_limits_is_named(cfs):
    """The sample mission has other limits: the run says that LC finds other things than the scenario."""
    report = api.run(seconds(with_changes(scenario("56", 1)), 12.0), cfs=CfsLink()).cfs
    assert any("cFS did not find 1 mode change(s) of the scenario" in note for note in report.notes), report.notes


def test_the_entries_for_hk_and_ds_compile_in_their_tables(tmp_path):
    api.cfs_files(scenario("56", 1), tmp_path / "out")
    text = (tmp_path / "out" / "tables" / "hk_ds_entries.txt").read_text(encoding="utf-8")
    entries = re.findall(r"^ +(?:\{ CFE_SB_MSGID_WRAP_VALUE|/\*).*?(?=\n\n|\Z)", text, re.MULTILINE | re.DOTALL)
    assert len(entries) == 2
    (tmp_path / "tables.c").write_text(f"""#include "cfe.h"
#include "hk_msgids.h"
#include "hk_tbl.h"
#include "ds_platform_cfg.h"
#include "ds_tbl.h"
enum {{ FILE_ALL_APP_HK_PKTS, FILE_ALL_APP_TLM_PKTS }};
HK_CopyTable_Array_t copies = {{ {entries[0]} }};
DS_PacketEntry_t packets[] = {{ {entries[1]} }};
""", encoding="utf-8")
    includes = [f"-I{folder}" for folder in sorted((Path(os.environ["SMS_CFS"]).resolve() / "for_tests").glob("table_include_*"))]
    done = subprocess.run(["gcc", "-std=c99", "-Wall", "-c", tmp_path / "tables.c", "-o", tmp_path / "tables.o", *includes],
                          capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr


def test_the_housekeeping_of_the_run_is_on_the_bus(cfs):
    """Another program can subscribe to it: here TO_LAB does, for the link itself."""
    result = api.run(short(3.0), cfs=CfsLink(pace=False, wait_for=0x0A00, interval_s=0.0, wait_limit_s=0.05))
    (back,) = [each for each in result.cfs.received if each.name == "SMS_HK"]
    assert back.count == 4 and back.octets == 16 + struct.calcsize("<3IH4BH")


def test_the_files_for_cfs_fit_cfs(tmp_path):
    """The headers compile with those of cFS as an app has them, and the command of the schedule changes
    the real table as build_cfs.sh did for the cFS of these tests."""
    beside = Path(os.environ["SMS_CFS"]).resolve() / "for_tests"
    api.cfs_files(scenario("07", 1), tmp_path / "out")
    (tmp_path / "app.c").write_text("""#include "cfe.h"
#include "sms_msgids.h"
#include "sms_msgs.h"
CFE_SB_MsgId_t wheels(void) { return CFE_SB_ValueToMsgId(SMS_REACTIONWHEELS_RWSPEEDOUTMSG_TLM_MID); }
double first(const CFE_SB_Buffer_t *Buffer) { return ((const SMS_reactionWheels_rwSpeedOutMsg_Tlm_t *) Buffer)->wheelSpeeds[0]; }
void name(SMS_SET_PARAMETER_Cmd_t *Command, size_t Size)
{ CFE_MSG_Init(CFE_MSG_PTR(Command->CommandHeader), CFE_SB_ValueToMsgId(SMS_CMD_MID), Size); }
""", encoding="utf-8")
    includes = [f"-I{folder}" for folder in sorted(beside.glob("include_*"))]
    done = subprocess.run(["gcc", "-std=c99", "-Wall", "-Werror", "-c", tmp_path / "app.c", "-o", tmp_path / "app.o",
                           f"-I{tmp_path / 'out' / 'inc'}", *includes], capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr
    table = tmp_path / "sample_defs" / "tables" / "sch_lab_table.c"
    table.parent.mkdir(parents=True)
    table.write_bytes((beside / "sch_lab_table.c").read_bytes())
    subprocess.run(["bash", "-c", SCHEDULE_COMMAND], cwd=tmp_path, check=True, timeout=60)
    spec = importlib.util.spec_from_file_location("cfs_tables", ROOT / "docs/developer/cfs-trial/cfs_tables.py")
    trial = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trial)
    assert table.read_text(encoding="utf-8") == trial.scheduled((beside / "sch_lab_table.c").read_text(encoding="utf-8"))
