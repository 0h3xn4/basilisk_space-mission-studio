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

"""Commands of a ground tool in a run: what each one does, the answers, the
record, and that a run which repeats the record is the same, bit for bit
(milestone M3 of docs/ground-link/GROUND_LINK_PLAN.md).

The workflow "SpaceMissionStudio C++" runs this on Linux and on Windows."""

from __future__ import annotations

import hashlib
import json
import os
import socket
import struct
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "tests"))

from ground_link_packets import CommandWriter, Reader  # noqa: E402 -- the folder is on the path only now
from ground_link_runs import TEMPLATES, GroundTool, apid, differences, fly, free_port, scenario  # noqa: E402

from spacemissionstudio import cli  # noqa: E402
from spacemissionstudio.engine import deep_trace, long_run  # noqa: E402
from spacemissionstudio.fsw_export.records import export_flight_software  # noqa: E402
from spacemissionstudio.ground_link import extension  # noqa: E402
from spacemissionstudio.ground_link.commands import ANSWER_APID, REASONS  # noqa: E402
from spacemissionstudio.ground_link.description import description_of  # noqa: E402
from spacemissionstudio.ground_link.events import LINK_STATUS_APID  # noqa: E402
from spacemissionstudio.ground_link.session import ADDRESS, GroundLinkError, GroundLinkSession, LinkSettings  # noqa: E402
from spacemissionstudio.ground_link.xtce import xtce  # noqa: E402
from spacemissionstudio.schema.ground_link import CommandArgumentConfig, GroundLinkConfig, ProgramCommandConfig  # noqa: E402
from spacemissionstudio.schema.scenario import SimSettings  # noqa: E402
from spacemissionstudio.sil.runner import SilOptions, run_sil  # noqa: E402

if not os.environ.get("SMS_GROUND_LINK_LIBRARY"):
    pytest.skip("SMS_GROUND_LINK_LIBRARY names no build of cpp/ground_link", allow_module_level=True)


@pytest.fixture(scope="module", autouse=True)
def _loaded():
    assert extension.extension() is not None


@pytest.fixture
def port() -> int:
    return free_port()


class Commander(GroundTool):
    """A ground tool that sends each of ``commands`` once it sees the packet
    LINK_STATUS of its step: ``(step, bytes)`` in the order of the steps."""

    def __init__(self, port: int, step_s: float, commands):
        self._waiting = [(round(step * step_s * 1e9), data) for step, data in commands]
        super().__init__(port, then=self._talk)

    def _talk(self, connection) -> None:
        looked = 0
        while self._waiting and (block := connection.recv(65536)):
            self.data += block
            while len(self.data) >= looked + 6:
                octets = struct.unpack_from(">H", self.data, looked + 4)[0] + 7
                if len(self.data) < looked + octets:
                    break
                packet, looked = self.data[looked:looked + octets], looked + octets
                now_ns = struct.unpack(">Q", packet[14:22])[0]
                while self._waiting and apid(packet) == LINK_STATUS_APID and now_ns >= self._waiting[0][0]:
                    connection.sendall(self._waiting.pop(0)[1])


def _described(flown):
    description = description_of(flown, flown.spacecraft[0].name)
    text = xtce(description)
    return description, CommandWriter(text), Reader(text)


def _commanded(flown, port, commands, **settings):
    """The results of a run with a ground tool that sends ``commands``, the answers and all packets it got, and the
    report of the link."""
    description, _, reader = _described(flown)
    tool = Commander(port, flown.sim_settings.dynamics_task_rate_s, commands)
    with GroundLinkSession(LinkSettings(port, interval_s=0.0, commands=True, **settings)) as session:
        result = fly(flown, session)
    packets = [reader.read(packet) for packet in tool.packets()]
    answers = [packet for packet in packets if packet["container"] == "COMMAND_ANSWER"]
    return result, answers, packets, session.reports()[0]


def _torques(packets, wheel: int) -> tuple[np.ndarray, np.ndarray]:
    """The times [ns] and the motor torques [N*m] of a wheel, as the ground tool saw them."""
    wheels = [packet for packet in packets if packet["container"] == "WHEELS"]
    return (np.array([packet["SIMULATION_TIME"] for packet in wheels]),
            np.array([packet[f"WHEELS__motor_torque_{wheel}"] for packet in wheels]))


def _repeated(flown, record: str):
    with GroundLinkSession(LinkSettings(None, repeat=((flown.spacecraft[0].name, record),))) as session:
        return fly(flown, session)


@pytest.mark.parametrize("number", ["07", "26", "48"])
def test_a_run_that_takes_commands_and_gets_none_is_the_same_run(number, port):
    """The messages for the commands say "available" and "on" then: with wheels, instruments, a transmitter, a battery."""
    flown = scenario(number, 200)
    GroundTool(port)
    with GroundLinkSession(LinkSettings(port, commands=True)) as session:
        result = fly(flown, session)
    assert differences(fly(flown), result) == []
    assert result.provenance.ground_commands == [] and "ground_commands" not in result.provenance.to_dict()


def test_a_wheel_can_be_taken_from_the_flight_software_and_the_run_repeats(port):
    """The torque of the wheel is 0 from the step of the command on. The record alone gives the same results again."""
    flown = scenario("07", 400)
    description, writer, _ = _described(flown)
    name, step_s = flown.spacecraft[0].name, flown.sim_settings.dynamics_task_rate_s
    result, answers, packets, report = _commanded(flown, port, [
        (100, writer.write("SET_WHEEL_AVAILABLE", WHEEL="WHEEL_1", AVAILABLE="NO")),
        (300, writer.write("SET_WHEEL_AVAILABLE", WHEEL="WHEEL_1", AVAILABLE="YES"))])
    assert [(a["COMMAND_ANSWER__command"], a["COMMAND_ANSWER__refused_because"]) for a in answers] == [
        ("SET_WHEEL_AVAILABLE", "NONE")] * 2
    off_ns, on_ns = (int(line.split()[0]) for line in report.record.splitlines())
    assert [a["SIMULATION_TIME"] for a in answers] == [off_ns, on_ns]  # the answer is in the step that took the command
    times_ns, torque = _torques(packets, 1)
    away = (times_ns > off_ns + 2 * step_s * 1e9) & (times_ns < on_ns)
    assert away.sum() > 100 and np.all(torque[away] == 0.0) and np.any(torque[~away] != 0.0)
    assert report.record.splitlines()[0] == f"{off_ns} SET_WHEEL_AVAILABLE 2 1 0"
    plain = fly(flown)
    assert differences(plain, result) != []
    again = _repeated(flown, report.record)
    assert differences(result, again) == []
    digest = hashlib.sha256(report.record.encode()).hexdigest()
    assert result.provenance.ground_commands == again.provenance.ground_commands == [
        {"spacecraft": name, "record": f"ground_commands_{name}.txt", "sha256": digest, "count": 2}]
    assert f"Live commands 2 for {name}, record SHA-256 {digest}" in result.provenance.summary_lines()
    with pytest.raises(deep_trace.DeepTraceError, match="commands of a ground tool"):
        deep_trace.plan(flown, result.provenance, result.series[f"{name}.position_N"], 10.0 * step_s)


def test_an_instrument_and_the_transmitter_can_be_switched(port):
    """Off, a camera makes no data and takes no power; the net power of the battery shows it."""
    flown = scenario("26", 300)
    name = flown.spacecraft[0].name
    _, writer, _ = _described(flown)
    camera_w = next(i.power_w for i in flown.spacecraft[0].data_handling.instruments if i.name == "camera")
    result, answers, packets, report = _commanded(flown, port, [
        (50, writer.write("SET_DEVICE_POWER", DEVICE="CAMERA", STATE="OFF")),
        (60, writer.write("SET_DEVICE_POWER", DEVICE="TRANSMITTER", STATE="OFF")),
        (200, writer.write("SET_DEVICE_POWER", DEVICE="CAMERA", STATE="ON"))])
    assert len(answers) == 3 and report.commands_accepted == 3
    plain = fly(flown)
    changed = differences(plain, result)
    assert changed and all("position" not in series and "velocity" not in series for series in changed)
    off_s, _, on_s = (int(line.split()[0]) / 1e9 for line in report.record.splitlines())
    net = {key: r.series[f"{name}.battery_net_power"] for key, r in (("plain", plain), ("off", result))}
    step_s = flown.sim_settings.dynamics_task_rate_s  # the results give a load the time of the start of its step
    during = (net["off"].time_s > off_s) & (net["off"].time_s < on_s - step_s)
    assert during.sum() > 100
    assert net["off"].data[during, 0] - net["plain"].data[during, 0] == pytest.approx(camera_w, abs=1e-9)
    before = net["off"].time_s < off_s - 1.5 * step_s
    assert before.sum() > 40 and np.array_equal(net["off"].data[before], net["plain"].data[before])
    assert differences(result, _repeated(flown, report.record)) == []


def test_each_refusal_has_its_reason_and_changes_nothing(port):
    flown = scenario("07", 200)
    description, writer, _ = _described(flown)
    good = writer.write("SET_WHEEL_AVAILABLE", WHEEL="WHEEL_1", AVAILABLE="NO")
    bad = [good[:1] + b"\x01" + good[2:],  # another APID
           good[:6] + b"\0\0\0\1" + good[10:],  # another description
           good[:10] + b"\0\x63" + good[12:],  # no such code
           good[:4] + struct.pack(">H", 8) + good[6:] + b"\0",
           good[:-1] + b"\x02",  # neither NO nor YES
           good[:-2] + b"\x7f\0"]  # no such wheel
    good = writer.write("LINK_TEST")
    numbered = [data[:2] + struct.pack(">H", 0xC000 | 7 + k) + data[4:] for k, data in enumerate([*bad, good])]
    result, answers, packets, report = _commanded(flown, port, [(20 * k, data) for k, data in enumerate(numbered, start=1)])
    assert [a["COMMAND_ANSWER__refused_because"] for a in answers] == [
        "NOT_A_COMMAND", "OTHER_DESCRIPTION", "UNKNOWN_COMMAND", "WRONG_LENGTH", "OUT_OF_RANGE", "OUT_OF_RANGE", "NONE"]
    assert [a["COMMAND_ANSWER__bad_argument"] for a in answers] == [0, 0, 0, 0, 2, 1, 0]
    assert [a["COMMAND_ANSWER__sequence_count"] for a in answers] == list(range(7, 14))
    assert (answers[-1]["COMMAND_ANSWER__accepted"], answers[-1]["COMMAND_ANSWER__refused"]) == (1, 6)
    assert (report.commands_accepted, report.commands_refused) == (1, 6) and report.record.count("\n") == 1
    step_s = flown.sim_settings.dynamics_task_rate_s
    assert [seen.time_s for seen in report.commands] == pytest.approx([a["SIMULATION_TIME"] / 1e9 for a in answers])
    assert report.commands[0].time_s >= 20 * step_s
    assert [(seen.name, seen.arguments, seen.refused) for seen in report.commands] == [
        ("-", (), "It is no command packet of this link"),
        ("code 2", (), "The ground tool has the files of another scenario. Write the files again and load them"),
        ("code 99", (), "This run has no such command"),
        ("SET_WHEEL_AVAILABLE", (), "Its length is not that of the command"),
        ("SET_WHEEL_AVAILABLE", ("WHEEL WHEEL_1", "AVAILABLE 2"), "AVAILABLE is 2, allowed NO to YES"),
        ("SET_WHEEL_AVAILABLE", ("WHEEL 127",), "WHEEL is 127, allowed WHEEL_0 to WHEEL_3"),
        ("LINK_TEST", (), "")]
    assert differences(fly(flown), result) == []


def test_a_run_without_permission_refuses_commands(port):
    """Telemetry only, the default: nothing of the run is open to the ground tool."""
    flown = scenario("07", 100)
    _, writer, reader = _described(flown)
    tool = Commander(port, flown.sim_settings.dynamics_task_rate_s, [(10, writer.write("LINK_TEST"))])
    with GroundLinkSession(LinkSettings(port, interval_s=0.0)) as session:
        fly(flown, session)
    (answer,) = [reader.read(packet) for packet in tool.packets() if apid(packet) == ANSWER_APID]
    assert answer["COMMAND_ANSWER__refused_because"] == REASONS[-1] == "COMMANDS_OFF"
    assert session.reports()[0].record == ""


def test_commands_over_udp_come_to_their_own_port(port):
    flown = scenario("07", 3000)
    _, writer, reader = _described(flown)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tool:
        tool.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
        tool.bind((ADDRESS, port))
        tool.settimeout(5.0)
        with GroundLinkSession(LinkSettings(port, "udp", commands=True, command_port=port + 1)) as session:
            attach = session.attach

            def then_send(service) -> None:
                attach(service)
                tool.sendto(writer.write("LINK_TEST"), (ADDRESS, port + 1))
                time.sleep(0.2)

            session.attach = then_send
            fly(flown, session)
        found = {}
        while "COMMAND_ANSWER__command" not in found:
            found = reader.read(tool.recv(65535))
    assert found["COMMAND_ANSWER__command"] == "LINK_TEST" and session.reports()[0].commands_accepted == 1


_PROGRAM = '''
import fsw_ports
import sms_sil


class FlightSoftware:
    COMMANDS = {"torque": 1, "mode.safe": 0}

    def reset(self, inputs, time_s):
        self.torque = 0.0

    def step(self, inputs, outputs, time_s):
        outputs["rwMotorTorque_rwMotorTorqueOutMsg"].motorTorque = [self.torque]

    def command(self, name, arguments, time_s):
        if name == "torque" and abs(arguments[0]) > 0.01:
            return "over the limit"
        self.torque = arguments[0] if name == "torque" else 0.0
        sms_sil.event("warning", "torque_set", f"{self.torque:g} at {time_s:g}")


if __name__ == "__main__":
    sms_sil.main(FlightSoftware, fsw_ports, name="mine")
'''


def test_commands_reach_a_flight_software_program_and_its_events_come_back(port, tmp_path, capsys):
    """sil --ground-commands: the files name the program's commands, it can refuse one, its record is that of the
    ground link and of the SIL run, and both kinds of repeat give the same bits."""
    flown = scenario("07", 300)
    name, step_s = flown.spacecraft[0].name, flown.sim_settings.dynamics_task_rate_s
    flown.spacecraft[0].ground_link = GroundLinkConfig(commands=[ProgramCommandConfig(
        "torque", [CommandArgumentConfig("MOTOR_TORQUE", "N*m", -1.0, 1.0)])])
    flown.save(tmp_path / "short.json")
    export_flight_software(flown, name, tmp_path / "export", steps=5)
    program = tmp_path / "export" / "python" / "fsw_starter.py"
    program.write_text(_PROGRAM, encoding="utf-8")
    assert cli.main(["ground-link", "files", str(tmp_path / "short.json"), "--out", str(tmp_path / "files"),
                     "--sil", f"{name}={program}"]) == 0
    text = (tmp_path / "files" / name / "ground_link.xtce.xml").read_text(encoding="utf-8")
    writer, reader = CommandWriter(text), Reader(text)
    assert set(writer.commands) == {"CCSDS_COMMAND", "LINK_TEST", "torque", "mode_safe"}
    tool = Commander(port, step_s, [(50, writer.write("torque", MOTOR_TORQUE=0.002)), (100, writer.write("torque", MOTOR_TORQUE=0.5)),
                                    (120, writer.write("torque", MOTOR_TORQUE=5.0)),
                                    (150, writer.write("mode_safe"))])
    assert cli.main(["sil", str(tmp_path / "short.json"), "--spacecraft", name, "--binary", str(program), "--ground-link",
                     f"tcp:{port}", "--ground-commands", "--trace-dir", str(tmp_path / "trace")]) == 0
    assert "2 command(s) accepted, 2 refused" in capsys.readouterr().out
    packets = [reader.read(packet) for packet in tool.packets()]
    assert [(p["COMMAND_ANSWER__command"], p["COMMAND_ANSWER__refused_because"]) for p in packets
            if p["container"] == "COMMAND_ANSWER"] == [
        ("torque", "NONE"), ("torque", "REFUSED_BY_THE_PROGRAM"), ("torque", "OUT_OF_RANGE"), ("mode_safe", "NONE")]
    record = (tmp_path / "trace" / f"ground_commands_{name}.txt").read_bytes()
    assert record == (tmp_path / "trace" / "commands.txt").read_bytes()
    on_s = int(record.split()[0]) / 1e9
    (first, _) = [p for p in packets if p["container"] == "EVENT" and p["EVENT__kind"] == "PROGRAM"]
    assert (first["EVENT__severity"], first["EVENT__text"]) == ("WARNING", f"torque_set: 0.002 at {on_s:g}")
    assert first["SIMULATION_TIME"] == round(on_s * 1e9)

    second = Commander(port, step_s, [(50, writer.write("torque", MOTOR_TORQUE=0.002))])
    with GroundLinkSession(LinkSettings(port, commands=True)) as session:
        commanded, _ = run_sil(flown, name, SilOptions(str(program), ground_link=session))
    second.packets()
    with GroundLinkSession(LinkSettings(None, repeat=((name, session.reports()[0].record),))) as again:
        repeated, report = run_sil(flown, name, SilOptions(str(program), ground_link=again))
    assert differences(commanded, repeated) == [] and len(report.commands) == 1
    plain, _ = run_sil(flown, name, SilOptions(str(program)))
    assert differences(commanded, plain) != []


def test_a_long_run_repeats_over_its_segments(port, monkeypatch):
    """What a command has set stays in the next segment, and a command at the seam acts in the same step again."""
    flown = scenario("07", 300)
    step_s = flown.sim_settings.dynamics_task_rate_s
    monkeypatch.setattr(long_run, "SEGMENT_DAYS", 100 * step_s / 86400.0)  # [day]
    monkeypatch.setattr(SimSettings, "_MAX_SINGLE_RUN_DAYS", 100 * step_s / 86400.0)  # [day]
    _, writer, _ = _described(flown)
    result, answers, packets, report = _commanded(flown, port, [
        (50, writer.write("SET_WHEEL_AVAILABLE", WHEEL="WHEEL_0", AVAILABLE="NO")),
        (99, writer.write("LINK_TEST")), (100, writer.write("SET_WHEEL_AVAILABLE", WHEEL="WHEEL_2", AVAILABLE="NO")),
        (250, writer.write("SET_WHEEL_AVAILABLE", WHEEL="WHEEL_0", AVAILABLE="YES"))])
    assert len(answers) == 4
    for wheel in (0, 2):
        times_ns, torque = _torques(packets, wheel)
        second = (times_ns > 110 * step_s * 1e9) & (times_ns < 200 * step_s * 1e9)
        assert second.sum() > 50 and np.all(torque[second] == 0.0)
    assert result.provenance.ground_commands[0]["count"] == 4
    assert differences(result, _repeated(flown, report.record)) == []
    # The first step of a segment is the last one of the segment before: such a command is in one of them only.
    seam = f"{round(100 * step_s * 1e9)} SET_WHEEL_AVAILABLE 2 1 0\n"
    assert differences(_repeated(flown, seam), _repeated(flown, seam)) == []


def test_a_record_that_does_not_fit_is_refused(port):
    flown = scenario("07", 5)
    name = flown.spacecraft[0].name
    for record in ("5 NO_SUCH_COMMAND 0", "5 LINK_TEST 1 0", "5 SET_WHEEL_AVAILABLE 2 1 7", "x LINK_TEST 0",
                   "5 LINK_TEST 0\n4 LINK_TEST 0", "5 SET_WHEEL_AVAILABLE 2 1", "5 SET_WHEEL_AVAILABLE 2 1 nan"):
        with pytest.raises(GroundLinkError, match=f"{name}: ground link: line . of the record is no command"):
            _repeated(flown, record)
    with pytest.raises(GroundLinkError, match="for sat-9, which is not in this scenario"), \
            GroundLinkSession(LinkSettings(None, repeat=(("sat-9", ""),))) as session:
        fly(flown, session)
    late = replace(LinkSettings(None, repeat=((name, "900000000000 LINK_TEST 0\r\n"),)))
    with GroundLinkSession(late) as session:
        fly(flown, session)
    assert session.summary_lines() == [f"Commands of {name} repeated: 0; 1 are after the end of this run"]


def test_the_command_line_records_and_repeats(port, tmp_path, capsys):
    """run --ground-commands writes the record, run --repeat-commands reads it; the files of both runs are the same."""
    flown = scenario("07", 200)
    flown.save(tmp_path / "short.json")
    _, writer, _ = _described(flown)
    off = writer.write("SET_WHEEL_AVAILABLE", WHEEL="WHEEL_1", AVAILABLE="NO")
    Commander(port, flown.sim_settings.dynamics_task_rate_s, [(40, off)])
    first, second = tmp_path / "first", tmp_path / "second"
    assert cli.main(["run", str(tmp_path / "short.json"), "--out-dir", str(first), "--ground-link", f"tcp:{port}",
                     "--ground-commands"]) == 0
    assert "1 command(s) accepted, 0 refused" in capsys.readouterr().out
    record = first / f"ground_commands_{flown.spacecraft[0].name}.txt"
    assert record.read_text().split()[1:] == ["SET_WHEEL_AVAILABLE", "2", "1", "0"]
    assert cli.main(["run", str(tmp_path / "short.json"), "--out-dir", str(second), "--repeat-commands", str(record)]) == 0
    assert "repeated: 1" in capsys.readouterr().out
    tables = sorted(path.name for path in first.glob("*.csv"))
    assert len(tables) > 5
    for name in tables:
        assert (first / name).read_bytes() == (second / name).read_bytes(), name
    recorded = json.loads((second / "provenance.json").read_text())["ground_commands"]
    assert recorded[0]["sha256"] == hashlib.sha256(record.read_bytes()).hexdigest()
    for wrong, text in ((["--ground-commands"], "needs --ground-link"), (["--repeat-commands", "nowhere.txt"], "cannot be read"),
                        (["--ground-link", f"udp:{port}", "--ground-commands"], "need a second port")):
        assert cli.main(["run", str(tmp_path / "short.json"), "--out-dir", str(second), *wrong]) == 3
        assert text in capsys.readouterr().err
    assert TEMPLATES.is_dir()
