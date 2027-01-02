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

"""The exchange with a flight software program in C++ (``cpp/sil``, decision
NP-1) against the one in Python (``sil/bridge.py``), which an installation
without the extension has: every number, record and packet of a run is the
same. A run with a program has no Python in a step beside the app's own
models and the program itself."""

from __future__ import annotations

import collections
import copy
import json
import math
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from ground_link_runs import differences, fly, python_in_the_steps, scenario

from spacemissionstudio.fsw_export.records import export_flight_software
from spacemissionstudio.ground_link import extension
from spacemissionstudio.schema.firmware import FirmwareConfig, SilCommand, SilFault, SilSetup
from spacemissionstudio.sil import native
from spacemissionstudio.sil.runner import SilCancelled, SilOptions, SilRunError, run_sil
from spacemissionstudio.sil.session import Timeouts
from spacemissionstudio.sil.telemetry_link import ADDRESS, TelemetryLink
from spacemissionstudio.sil.transport import SilLinkClosed, SilTimeout

if not os.environ.get("SMS_GROUND_LINK_LIBRARY"):
    pytest.skip("SMS_GROUND_LINK_LIBRARY names no build of cpp/ground_link", allow_module_level=True)

STEPS, STEP_S = 200, 0.1
#: A program that is nearly the flight software of template 07, so that no residual is 0. SLOW_S, EVENTS and END are for the tests.
_PROGRAM = '''
import os, time
import fsw_ports
import sms_sil


class FlightSoftware:
    COMMANDS = {"torque": 1, "safe": 0}

    def reset(self, inputs, time_s):
        self.torque = None
        sms_sil.event("info", "reset", "")

    def step(self, inputs, outputs, time_s):
        if time_s >= float(os.environ.get("END", "inf")):
            os._exit(7)
        time.sleep(float(os.environ.get("SLOW_S", "0")))
        for k in range(int(os.environ.get("EVENTS", "0"))):
            sms_sil.event("debug", "many", str(k))
        nav = inputs["simpleNav_attOutMsg"]
        if nav is None or 3.0 <= time_s < 4.0:
            return
        torque = [0.03 * s + 0.5 * w for s, w in zip(nav.sigma_BN, nav.omega_BN_B)]
        if self.torque is not None:
            torque[0] = self.torque
        if time_s == 5.0:
            torque += [0.0] * 5 + [float("nan")]  # of a wheel that this spacecraft does not have
        outputs["rwMotorTorque_rwMotorTorqueOutMsg"].motorTorque = torque

    def command(self, name, arguments, time_s):
        if name == "torque" and abs(arguments[0]) > 0.01:
            return "over the limit"
        self.torque = arguments[0] if name == "torque" else None
        sms_sil.event("warning", "torque_set", f"{self.torque} at {time_s:g}")


if __name__ == "__main__":
    sms_sil.main(FlightSoftware, fsw_ports, name="mine")
'''
_FAULTS = [SilFault("frozen", "simpleNav_attOutMsg.sigma_BN", start_s=1.0, end_s=1.5),
           SilFault("bias", "simpleNav_attOutMsg.omega_BN_B[2]", start_s=2.0, value=1e-3),
           SilFault("noise", "simpleNav_attOutMsg.omega_BN_B", start_s=2.5, end_s=6.0, value=1e-4, seed=5),
           SilFault("delay", "simpleNav_attOutMsg", start_s=6.0, end_s=7.0, steps=3),
           SilFault("dropped", "simpleNav_attOutMsg", start_s=8.0, end_s=8.5),
           SilFault("dropped_step", start_s=9.0, end_s=9.3),
           SilFault("stuck_command", "rwMotorTorque_rwMotorTorqueOutMsg.motorTorque[1]", start_s=12.0, end_s=13.0)]
_COMMANDS = [SilCommand(7.5, "torque", [0.002]), SilCommand(7.5, "torque", [5.0]), SilCommand(11.03, "safe")]


@pytest.fixture(scope="module", autouse=True)
def _loaded():
    assert extension.extension() is not None


@pytest.fixture(scope="module")
def program(tmp_path_factory) -> str:
    folder = tmp_path_factory.mktemp("program") / "export"
    export_flight_software(_flown(), "sat-1", folder, steps=5)
    path = folder / "python" / "fsw_starter.py"
    path.write_text(_PROGRAM, encoding="utf-8")
    return str(path)


def _flown(faults=(), commands=(), steps: int = STEPS):
    found = scenario("07", steps)
    found.sim_settings.dynamics_task_rate_s = STEP_S
    found.sim_settings.duration_days = steps * STEP_S / 86400.0  # [day]
    if faults or commands:
        found.firmware = FirmwareConfig(sil=[SilSetup("sat-1", faults=list(faults), commands=list(commands))])
    return found


@pytest.fixture
def in_python(monkeypatch):
    """The bridge of an installation without the extension, for the next run."""
    def use(on: bool) -> None:
        monkeypatch.setattr(native, "there", lambda: not on)

    return use


class _Receiver:
    """The packets that a run sends to a port of this computer."""

    def __init__(self):
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
        self._socket.bind((ADDRESS, 0))
        self.port = self._socket.getsockname()[1]

    def packets(self) -> list[bytes]:
        found = []
        self._socket.settimeout(0.5)
        with self._socket:
            while True:
                try:
                    found.append(self._socket.recv(65535))
                except TimeoutError:
                    return found


def _comparable(report) -> dict:
    """The report without what the clock and the paths make different."""
    found = json.loads(report.to_json())
    for name in ("round_trip", "execution", "histograms", "trace_dir", "provenance", "telemetry_link", "debug", "binary"):
        found.pop(name, None)
    return found


# -- the same run --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("transport", ["auto", "tcp"])
def test_the_run_is_the_same_in_c_and_in_python(program, tmp_path, in_python, transport):
    """With every kind of fault, commands, a step without an answer, a NaN, traces and packets."""
    found = {}
    for kind in ("python", "native"):
        in_python(kind == "python")
        receiver = _Receiver()
        result, report = run_sil(_flown(_FAULTS, _COMMANDS), "sat-1", SilOptions(
            program, transport=transport, trace_dir=str(tmp_path / kind), telemetry=TelemetryLink(receiver.port, 1.0)))
        found[kind] = (result, report, receiver.packets())
    (result, report, packets), (ours, our_report, our_packets) = found["python"], found["native"]
    assert differences(result, ours) == []
    assert _comparable(report) == _comparable(our_report)
    assert [s.time_of_max_s for s in report.signals] == [s.time_of_max_s for s in our_report.signals]
    assert report.max_abs_error == math.inf and report.steps == STEPS + 1 - 3
    assert [row["steps_applied"] for row in our_report.faults] == [5, 178, 35, 10, 5, 3, 10]
    assert [row["accepted"] for row in our_report.commands] == [True, False, True] and len(our_report.events) == 3
    for name in ("time_s", "sigma_BR", "omega_BR_B"):
        assert np.array_equal(report.guidance[name], our_report.guidance[name])
    assert len(packets) > 50 and packets == our_packets
    for name in ("inputs.trace", "outputs.trace", "reference.trace", "commands.txt"):
        assert (tmp_path / "python" / name).read_bytes() == (tmp_path / "native" / name).read_bytes(), name


def test_the_sensors_that_a_program_reads_are_the_same_in_c_and_in_python(tmp_path, in_python):
    """Template 58's C program reads the spacecraft's sensors beside the
    inputs of the app's own modules (decision CFT-1): the same readings,
    faults on them, packets and flight."""
    from spacemissionstudio.fil.attitude import build_attitude, ports
    from spacemissionstudio.fil.compilers import find_compilers
    from spacemissionstudio.fil.starter import choices, starter_files, write_starter

    if (compiler := find_compilers(chosen="").selected) is None:
        pytest.skip("no usable C compiler")
    flown = scenario("58", STEPS)
    flown.firmware.sil = [SilSetup("sat-1", faults=[
        SilFault("bias", "imu_1_sensorOutMsg.AngVelPlatform[1]", start_s=5.0, value=1e-3),
        SilFault("dropped", "st_1_sensorOutMsg", start_s=20.0, end_s=30.0),
        SilFault("noise", "css_2_cssDataOutMsg.OutputData", start_s=10.0, value=1e-2, seed=3)])]
    project, capture = flown.firmware.projects[0], ports(flown, "sat-1")
    files = starter_files(next(choice for choice in choices(flown) if choice.starter), capture, flown)
    folder = Path(tempfile.mkdtemp(prefix="smsf")) if sys.platform == "win32" else tmp_path  # a short path to build in
    write_starter(folder / project.source.folder, files)
    result = build_attitude(flown, project, folder / "s.json", compiler, root=folder / "b", capture=capture)
    assert result.succeeded, result.error
    program = str(next(iter(result.programs.values())))
    found = {}
    for kind in ("python", "native"):
        in_python(kind == "python")
        receiver = _Receiver()
        found[kind] = (*run_sil(copy.deepcopy(flown), "sat-1", SilOptions(
            program, trace_dir=str(tmp_path / kind), telemetry=TelemetryLink(receiver.port, 1.0))), receiver.packets())
    (result, report, packets), (ours, our_report, our_packets) = found["python"], found["native"]
    assert differences(result, ours) == []
    assert _comparable(report) == _comparable(our_report)
    assert all(row["steps_applied"] > 0 for row in our_report.faults)
    assert len(packets) > 50 and packets == our_packets
    for name in ("inputs.trace", "outputs.trace", "reference.trace"):
        assert (tmp_path / "python" / name).read_bytes() == (tmp_path / "native" / name).read_bytes(), name


def test_the_live_state_is_the_same_while_the_run_goes_on(program, in_python):
    """What the panel of the window shows (slice SW-15)."""
    shown = {}
    for kind in ("python", "native"):
        in_python(kind == "python")
        states = shown[kind] = []
        run_sil(_flown(_FAULTS), "sat-1", SilOptions(program), on_progress=lambda *_: None, on_live=lambda state, to=states: to.append(
            (state.steps, state.time_s, state.worst, state.worst_signal, state.worst_time_s, state.worst_unit,
             {name: series.data.tobytes() for name, series in state.result.series.items()})))
    assert shown["python"] == shown["native"] and shown["native"][-1][6]


def test_the_first_residual_over_the_limit_stops_both_with_the_same_words(program, in_python):
    words = []
    for on in (True, False):
        in_python(on)
        with pytest.raises(SilRunError) as stopped:
            run_sil(_flown(), "sat-1", SilOptions(program, stop_above=1e-3))
        words.append((str(stopped.value), stopped.value.failure.step, stopped.value.failure.last_inputs, stopped.value.report.steps))
    assert words[0] == words[1] and "stopped at the first residual over 0.001" in words[0][0]


# -- the clock ---------------------------------------------------------------------------------------------------------------


def test_a_run_with_a_program_has_no_python_in_the_exchange(program):
    """Decision NP-1. The app's own models run as in a run without the program."""
    flown = _flown()
    without = python_in_the_steps(lambda: fly(flown), STEPS)
    linked = python_in_the_steps(lambda: run_sil(flown, "sat-1", SilOptions(program)), STEPS)
    more = {name: count for name, count in linked.items() if count > without.get(name, 0) + STEPS / 2}
    assert not [name for name, _ in more if name in {"bridge.py", "session.py", "contract.py", "transport.py", "pacing.py",
                                                     "commands.py", "faults.py", "report.py", "trace.py", "telemetry_link.py"}]
    assert more == {}


def test_the_pace_holds_each_step_and_counts_the_late_ones(program):
    flown = _flown(steps=20)
    began = time.monotonic()
    _, report = run_sil(flown, "sat-1", SilOptions(program, pace=2.0))
    duration_s = flown.sim_settings.duration_days * 86400.0
    assert time.monotonic() - began >= duration_s / 2.0
    assert report.pacing["steps"] == 21 and report.pacing["factor"] == 2.0 and report.pacing["max_lag_s"] < 0.5


def test_steps_past_their_deadline_are_dropped_and_the_program_goes_on(program, monkeypatch):
    monkeypatch.setenv("SLOW_S", "0.02")
    _, report = run_sil(_flown(steps=20), "sat-1", SilOptions(program, Timeouts(deadline_s=0.002)))
    assert report.completed and report.dropped_steps == report.steps == 21 and report.late_replies == 21
    assert len(report.first_dropped_times_s) == 20


def test_a_program_that_says_nothing_fails_the_run_at_the_limit(program, monkeypatch):
    monkeypatch.setenv("SLOW_S", "30")
    with pytest.raises(SilRunError, match=r"did not answer for 0\.\d+ s \(step at t = 0 s"):
        run_sil(_flown(steps=5), "sat-1", SilOptions(program, Timeouts(step_s=0.3)))


def test_a_program_that_ends_in_the_middle_is_named_with_its_status(program, monkeypatch):
    monkeypatch.setenv("END", "4.0")
    with pytest.raises(SilRunError, match="status 7") as failed:
        run_sil(_flown(), "sat-1", SilOptions(program))
    assert failed.value.failure.time_s == 4.0 and failed.value.report.steps > 10


def test_a_run_that_waits_for_a_breakpoint_can_be_stopped(program, monkeypatch):
    monkeypatch.setenv("SLOW_S", "1000")
    began = time.monotonic()
    with pytest.raises((SilRunError, SilCancelled), match="stopped|cancelled"):
        run_sil(_flown(), "sat-1", SilOptions(program, debug=True), should_cancel=lambda: time.monotonic() - began > 3.0)
    assert time.monotonic() - began < 30.0


def test_more_events_than_a_report_keeps_are_counted(program, monkeypatch):
    monkeypatch.setenv("EVENTS", "100")
    _, report = run_sil(_flown(), "sat-1", SilOptions(program))
    assert len(report.events) == 10_000 and report.events_left_out == 1 + 100 * (STEPS + 1) - 10_000


# -- the link ------------------------------------------------------------------------------------------------------------------


def _pair(kind: str) -> tuple[native.NativeTransport, object, object]:
    """The link in C++, and what the other side reads and writes."""
    if kind == "tcp":
        with socket.create_server((ADDRESS, 0)) as listener:
            there = socket.create_connection(listener.getsockname())
            here, _ = listener.accept()
        return native.NativeTransport.of_socket(here), there.makefile("rb", 0), there.makefile("wb", 0)
    to_read, our_write = os.pipe()
    our_read, to_write = os.pipe()
    return native.NativeTransport.of_pipes(our_read, our_write), os.fdopen(to_read, "rb", 0), os.fdopen(to_write, "wb", 0)


@pytest.mark.parametrize("kind", ["tcp", "pipe"])
def test_what_has_arrived_is_kept_when_the_time_is_over(kind):
    link, reads, writes = _pair(kind)
    writes.write(b"abc")
    with pytest.raises(SilTimeout, match="waited 0.05 s"):
        link.receive(5, 0.05)
    threading.Timer(0.1, writes.write, [b"defg"]).start()
    assert link.receive(5, 5.0) == b"abcde" and link.receive(2, 5.0) == b"fg"
    link.send(b"hello", 1.0)
    assert reads.read(5) == b"hello"
    writes.close()
    reads.close()
    with pytest.raises(SilLinkClosed, match="the flight software closed the link|failed"):
        link.receive(1, 5.0)
    link.close()
    link.close()


@pytest.mark.parametrize("kind", ["tcp", "pipe"])
def test_a_program_that_waits_to_write_does_not_hold_up_a_send(kind):
    """Both sides send 8 MB before they read: each would wait for the other for ever."""
    link, reads, writes = _pair(kind)
    block, got = bytes(range(256)) * 32768, collections.deque()

    def other_side() -> None:
        for at in range(0, len(block), 65536):
            part = block[at:at + 65536]
            while part:
                part = part[writes.write(part):]
        while sum(map(len, got)) < len(block):
            got.append(reads.read(65536))

    thread = threading.Thread(target=other_side, daemon=True)
    thread.start()
    link.send(block, 20.0)
    assert link.receive(len(block), 20.0) == block
    thread.join(20.0)
    assert b"".join(got) == block
    link.close()


@pytest.mark.parametrize("kind", ["tcp", "pipe"])
def test_a_program_that_takes_nothing_ends_a_send_at_the_limit(kind):
    link, _reads, _writes = _pair(kind)
    with pytest.raises(SilTimeout, match="took nothing for 0.2 s"):
        link.send(bytes(64 << 20), 0.2)
    link.close()


def test_a_number_or_port_that_is_not_there_is_an_error_and_no_crash():
    from Basilisk.architecture.bskLogging import BasiliskError

    exchange = extension.extension().SilExchange()
    exchange.addInput("in", 1, 8)
    for call in (lambda: exchange.addNumbers(0, 1, "f8"), lambda: exchange.setFaultNoise([]) or exchange.addFault("other", 0, 1, 0, 0),
                 lambda: exchange.commandName(0), lambda: exchange.compared(0, 0, 0), lambda: exchange.setKept(True, 0, [4], "f8"),
                 lambda: exchange.setKept(True, 1, [0], "f8"), lambda: exchange.counter(99)):
        with pytest.raises(BasiliskError, match="SIL"):
            call()
