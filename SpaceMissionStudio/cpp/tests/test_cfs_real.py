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
import os
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from cfs_stand_in import message_id
from ground_link_runs import differences, fly, scenario

from spacemissionstudio import api
from spacemissionstudio.cfs.session import ADDRESS, CfsLink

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


def test_the_time_the_steps_and_the_results_at_real_time(cfs):
    """In a process of its own, as each run with cFS (docs/cfs/CFS_PLAN.md, section 3.3). The bounds are wide: the
    computer of a CI job does other work. The numbers of a quiet one are in docs/developer/cfs-trial/README.md."""
    flown = short(25.0)
    result = api.run(flown, cfs=CfsLink(interval_s=0.0))
    report = result.cfs
    print("\n".join(report.summary_lines()), report.step_late, report.send_late, report.in_module, report.clock_ms, sep="\n")
    assert differences(fly(flown), result) == []
    assert report.time_is_set and report.step_late.count == 251 and report.step_late.median_ms < 2.0
    assert len(report.clock_ms) == 2 and max(abs(value) for _, value in report.clock_ms) < 5.0
    assert report.in_module.median_ms < 0.5
    assert any("1577923237" in event.text for event in report.events if event.app == "CFE_TIME")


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


def test_when_cfs_is_killed_the_run_goes_on(cfs):
    flown = short(12.0)
    threading.Timer(6.0, lambda: cfs.stop(signal.SIGKILL)).start()
    result = api.run(flown, cfs=CfsLink())
    assert any("No message from cFS in the last" in note for note in result.cfs.notes), result.cfs.notes
    assert differences(fly(flown), result) == []


def test_the_housekeeping_of_the_run_is_on_the_bus(cfs):
    """Another program can subscribe to it: here TO_LAB does, for the link itself."""
    result = api.run(short(3.0), cfs=CfsLink(pace=False, wait_for=0x0A00, interval_s=0.0, wait_limit_s=0.05))
    (back,) = [each for each in result.cfs.received if each.name == "SMS_HK"]
    assert back.count == 4 and back.octets == 16 + struct.calcsize("<3IH4BH")
