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

"""Runs with the ground link, and a ground tool of the test on a socket: the
packets hold the results, the results are those of a run without the link,
and what the ground tool does cannot stop a run (milestone M2 of
docs/ground-link/GROUND_LINK_PLAN.md).

The workflow "SpaceMissionStudio C++" runs this on Linux and on Windows."""

from __future__ import annotations

import copy
import json
import os
import socket
import statistics
import struct
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "tests"))

from ground_link_packets import Reader  # noqa: E402 -- the folder is on the path only now
from ground_link_runs import (  # noqa: E402
    GroundTool,
    apid,
    counts_are_complete,
    differences,
    fly,
    free_port,
    python_in_the_steps,
    scenario,
)

from spacemissionstudio import api, cli  # noqa: E402
from spacemissionstudio.config.registry import Configuration  # noqa: E402
from spacemissionstudio.engine import events, long_run, step_modules  # noqa: E402
from spacemissionstudio.engine.service import SimulationService  # noqa: E402
from spacemissionstudio.fsw_export.capture import capture  # noqa: E402
from spacemissionstudio.fsw_export.packets import SCALARS, Packet, PacketField  # noqa: E402
from spacemissionstudio.fsw_export.packets import packets as packets_of  # noqa: E402
from spacemissionstudio.fsw_export.records import export_flight_software  # noqa: E402
from spacemissionstudio.ground_link import extension  # noqa: E402
from spacemissionstudio.ground_link.description import description_of  # noqa: E402
from spacemissionstudio.ground_link.events import EVENT_APID, LINK_STATUS_APID  # noqa: E402
from spacemissionstudio.ground_link.report import LinkReport  # noqa: E402
from spacemissionstudio.ground_link.session import ADDRESS, GroundLinkError, GroundLinkSession, LinkSettings  # noqa: E402
from spacemissionstudio.ground_link.xtce import xtce  # noqa: E402
from spacemissionstudio.schema.ground_link import GroundLinkConfig, LinkPacketConfig  # noqa: E402
from spacemissionstudio.schema.scenario import SimSettings  # noqa: E402
from spacemissionstudio.sil.contract import SilError  # noqa: E402
from spacemissionstudio.sil.runner import SilOptions, run_sil  # noqa: E402
from spacemissionstudio.sil.telemetry_link import TelemetryLink, _NativeSender, _PythonSender  # noqa: E402

if not os.environ.get("SMS_GROUND_LINK_LIBRARY"):
    pytest.skip("SMS_GROUND_LINK_LIBRARY names no build of cpp/ground_link", allow_module_level=True)

_TEMPLATES = _ROOT / "spacemissionstudio" / "scenarios" / "templates"


_HOST = socket.gethostbyname(socket.gethostname())  # before a command of a test turns the network guard on


@pytest.fixture(scope="module", autouse=True)
def _loaded():
    assert extension.extension() is not None


@pytest.fixture
def port() -> int:
    """The first of two ports that nobody uses, for TCP and for UDP."""
    return free_port()


def test_free_port_skips_a_port_that_udp_may_not_use(monkeypatch):
    """Windows may refuse UDP a port that TCP may use (WinError 10013): ``free_port`` takes the next one."""
    refused = []
    real = socket.socket

    class Socket(real):
        def bind(self, address):
            if self.type == socket.SOCK_DGRAM and not refused:
                refused.append(address[1])
                raise PermissionError(10013, "forbidden by its access permissions")
            return super().bind(address)

    monkeypatch.setattr(socket, "socket", Socket)
    found = free_port(1)
    assert refused and found != refused[0]


def test_free_port_finds_as_many_ports_in_a_row_as_asked():
    """Each of the ports can be opened: a run with three spacecraft opens three."""
    first = free_port(3)
    sockets = [socket.socket() for _ in range(3)]
    try:
        for offset, opened in enumerate(sockets):
            opened.bind((ADDRESS, first + offset))
    finally:
        for opened in sockets:
            opened.close()


def test_a_ground_tool_that_connects_to_itself_tries_again(monkeypatch):
    """The system may give an attempt the port it tries to reach as its own port, while nobody listens there:
    the attempt then connects to itself (TCP's simultaneous open). Such a connection is not the run's."""
    import ground_link_runs

    real = socket.create_connection
    with socket.socket() as listener:
        listener.bind((ADDRESS, 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        made = []

        def connection(address, timeout):
            assert timeout <= ground_link_runs.ATTEMPT_S  # one attempt that hangs does not use up the whole limit
            if made:
                return real(address, timeout=timeout)
            itself = socket.socket()
            itself.bind((ADDRESS, 0))
            try:
                itself.connect(itself.getsockname())
            except OSError:
                itself.close()
                pytest.skip("this system does not connect a socket to itself")
            made.append(itself)
            return itself

        monkeypatch.setattr(ground_link_runs.socket, "create_connection", connection)
        notes = []
        with ground_link_runs.connect(port, limit_s=5.0, notes=notes) as reached:
            assert reached.getpeername()[1] == port != reached.getsockname()[1]
        assert made and made[0].fileno() == -1 and "came back to itself" in notes[0]


@pytest.mark.parametrize("number", ["07", "15", "20", "32", "49"])
def test_the_link_changes_no_result_and_loses_no_packet(number):
    flown = scenario(number, 200)
    names = [spacecraft.name for spacecraft in flown.spacecraft]
    port = free_port(len(names))  # one per spacecraft
    tools = [GroundTool(port + k) for k in range(len(names))]
    with GroundLinkSession(LinkSettings(port, interval_s=0.0)) as session:
        try:
            result = fly(flown, session)
        except GroundLinkError as error:  # which tool did not come, and why (it failed once on Windows, for template 49)
            raise AssertionError(f"{error} The ground tools: {[tool.said() for tool in tools]}") from error
        assert all(session.connected().values())
    assert differences(fly(flown), result) == []
    for name, report, tool in zip(names, session.reports(), tools):
        packets = tool.packets()
        assert (report.spacecraft, report.packets_sent, report.packets_not_sent) == (name, len(packets), 0)
        assert (report.closed_slow, report.closed_invalid) == (0, 0)
        counts_are_complete(packets)
        reader = Reader(xtce(description_of(flown, name, str(_TEMPLATES))))
        states = [reader.read(packet) for packet in packets if apid(packet) == 0x200]
        position = result.series[f"{name}.position_N"]
        assert [state["SIMULATION_TIME"] for state in states] == [round(t * 1e9) for t in position.time_s]
        sent = np.array([[state[f"ORBIT_AND_ATTITUDE__position_{axis}"] for axis in range(3)] for state in states])
        assert sent.tobytes() == np.ascontiguousarray(position.data).tobytes()
        status = reader.read([packet for packet in packets if apid(packet) == LINK_STATUS_APID][-1])
        per_step = len({apid(packet) for packet in packets} - {EVENT_APID})
        of_events = sum(apid(packet) == EVENT_APID for packet in packets)
        # The counters are those before the packets of the last step.
        assert len(packets) - per_step - of_events <= status["LINK_STATUS__packets_sent"] <= len(packets) - per_step


def test_the_report_shows_the_packets_as_the_ground_tool_got_them(port):
    """The table of the window: how many of each packet, when the last one was, and its values."""
    flown = scenario("07", 100)
    name = flown.spacecraft[0].name
    tool = GroundTool(port)
    with GroundLinkSession(LinkSettings(port)) as session:
        result = fly(flown, session)
        assert session.reports()[0].state == "connected" and result.ground_link[0].state == "closed"
    packets = tool.packets()
    reader = Reader(xtce(description_of(flown, name)))
    (report,) = session.reports()
    assert (report.state, report.transport) == ("closed", "tcp")
    assert {seen.apid: seen.sent for seen in report.packets} == {
        seen.apid: sum(apid(packet) == seen.apid for packet in packets) for seen in report.packets}
    for seen in report.packets:
        last = next((reader.read(packet) for packet in reversed(packets) if apid(packet) == seen.apid), None)
        values = session.values(name, seen.apid)
        if last is None:
            assert (seen.last_s, values) == (None, [])
            continue
        assert seen.last_s == last["SIMULATION_TIME"] / 1e9
        for value, text in values:
            sent = last[f"{seen.name}__{value.name}"]
            assert text == (f"{sent:.9g}" if isinstance(sent, float) else str(sent))
    assert LinkReport.from_dict(json.loads(json.dumps(report.to_dict()))) == report


def test_the_interval_is_in_simulated_time(port):
    flown = scenario("07", 100)
    step_s = flown.sim_settings.dynamics_task_rate_s
    tool = GroundTool(port)
    with GroundLinkSession(LinkSettings(port, interval_s=7 * step_s)) as session:
        fly(flown, session)
    reader = Reader(xtce(description_of(flown, flown.spacecraft[0].name)))
    times = [reader.read(packet)["SIMULATION_TIME"] for packet in tool.packets() if apid(packet) == 0x200]
    assert times == [round(7 * k * step_s * 1e9) for k in range(15)]


def test_the_scenario_says_which_packets_go_out_and_how_often(port):
    """Its interval is that of each packet, but for the packets with their own; one that is not sent never comes."""
    flown = scenario("07", 100)
    step_s = flown.sim_settings.dynamics_task_rate_s
    flown.spacecraft[0].ground_link = GroundLinkConfig(7 * step_s, [LinkPacketConfig("WHEELS", 0.0),
                                                                     LinkPacketConfig("SUN", sent=False)])
    tool = GroundTool(port)
    with GroundLinkSession(LinkSettings(port)) as session:
        fly(flown, session)
    packets, numbers = tool.packets(), {p.name: p.apid for p in description_of(flown, flown.spacecraft[0].name).packets}
    counts = {name: sum(apid(packet) == number for packet in packets) for name, number in numbers.items()}
    assert (counts["ORBIT_AND_ATTITUDE"], counts["WHEELS"], counts["LINK_STATUS"]) == (15, 101, 15)
    assert "SUN" not in numbers and {apid(packet) for packet in packets} <= set(numbers.values())


def test_live_events_are_those_of_the_results(port):
    """An orbit with eclipses and contacts: each edge of the results' lists comes as an event, in the step after it."""
    flown = scenario("22", 2880)  # a day
    name, step_s = flown.spacecraft[0].name, flown.sim_settings.dynamics_task_rate_s
    tool = GroundTool(port)
    with GroundLinkSession(LinkSettings(port, interval_s=600.0)) as session:
        result = fly(flown, session)
    reader = Reader(xtce(description_of(flown, name)))
    live = [reader.read(packet) for packet in tool.packets() if apid(packet) == EVENT_APID]
    listed = [event for event in events.extract_events(result) if event.kind in (events.ECLIPSE, events.ACCESS)]
    end_s = float(result.series[f"{name}.position_N"].time_s[-1])
    for kind, label in ((events.ECLIPSE, "ECLIPSE"), (events.ACCESS, "CONTACT")):
        of_kind = [event for event in listed if event.kind == kind and event.spacecraft == name]
        starts = sorted(event.start_s for event in of_kind if event.start_s > 0.0)
        ends = sorted(event.end_s for event in of_kind if event.end_s < end_s)
        for state, edges in (("BEGINS", starts), ("ENDS", ends)):
            times = sorted(read["SIMULATION_TIME"] / 1e9 for read in live
                           if read["EVENT__kind"] == label and read["EVENT__state"] == state)
            assert len(times) == len(edges)
            assert all(0.0 <= time_s - edge <= step_s for time_s, edge in zip(times, edges)), (label, state)
    assert any(read["EVENT__text"] == "The eclipse begins" for read in live)
    assert all(read["EVENT__severity"] == "INFO" for read in live if read["EVENT__kind"] == "ECLIPSE")


def test_a_long_run_keeps_one_connection(port, monkeypatch):
    """Over its segments the counts, the time and the connection go on, and no step is sent twice."""
    flown = scenario("01", 300)
    step_s = flown.sim_settings.dynamics_task_rate_s
    monkeypatch.setattr(long_run, "SEGMENT_DAYS", 100 * step_s / 86400.0)  # [day]
    monkeypatch.setattr(SimSettings, "_MAX_SINGLE_RUN_DAYS", 100 * step_s / 86400.0)  # [day]
    built = []
    tool = GroundTool(port)
    with GroundLinkSession(LinkSettings(port, interval_s=0.0)) as session:
        attach = session.attach
        monkeypatch.setattr(session, "attach", lambda service: (built.append(service), attach(service)))
        fly(flown, session)
    packets = tool.packets()
    counts_are_complete(packets)
    assert len(built) == 3 and session.reports()[0].packets_sent == len(packets)
    times = [struct.unpack(">Q", packet[14:22])[0] for packet in packets if apid(packet) == 0x200]
    assert times == [round(k * step_s * 1e9) for k in range(301)]
    codes = [int.from_bytes(packet[7:14], "big") for packet in packets if apid(packet) == 0x200]
    assert np.diff(codes) == pytest.approx(step_s * 2**24, abs=1)


def test_udp_counts_what_went_out(port):
    """The sender's count and the receiver's sequence counts together give the packets on the way."""
    flown = scenario("07", 50)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
        receiver.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
        receiver.bind((ADDRESS, port))
        receiver.settimeout(0.5)
        with GroundLinkSession(LinkSettings(port, "udp", interval_s=0.0)) as session:
            fly(flown, session)
        packets = []
        while True:
            try:
                packets.append(receiver.recv(65536))
            except TimeoutError:
                break
    report = session.reports()[0]
    assert report.packets_not_sent == 0
    last = {apid(packet): struct.unpack(">H", packet[2:4])[0] & 0x3FFF for packet in packets}
    assert report.packets_sent >= sum(count + 1 for count in last.values()) >= len(packets) > 300


def test_a_run_waits_for_its_ground_tool_and_then_says_that_none_came(port):
    flown, asked = scenario("07", 20), []
    with pytest.raises(GroundLinkError, match=f"port {port}, in 0.2 s. Start it first"), \
            GroundLinkSession(LinkSettings(port, wait_s=0.2), on_waiting=lambda *a: asked.append(a)) as session:
        fly(flown, session)
    assert asked == [(flown.spacecraft[0].name, port)]


def test_a_run_that_does_not_wait_goes_without_a_ground_tool(port):
    """Its packets count as not sent."""
    with GroundLinkSession(LinkSettings(port, interval_s=0.0, wait_s=0.0)) as session:
        fly(scenario("07", 20), session)
        assert not any(session.connected().values())
    report = session.reports()[0]
    assert report.packets_sent == 0 and report.packets_not_sent > 100
    assert session.summary_lines() == [f"Ground link of {report.spacecraft} (TCP, 127.0.0.1, port {port}): 0 packets sent, "
                                       f"{report.packets_not_sent} not sent"]


def test_the_command_and_the_api_run_with_the_link(port, tmp_path, capsys):
    flown = scenario("07", 50)
    flown.save(tmp_path / "short.json")
    first = GroundTool(port)
    assert cli.main(["run", str(tmp_path / "short.json"), "--out-dir", str(tmp_path / "out"), "--ground-link",
                     f"tcp:{port}"]) == 0
    sent = len(first.packets())
    assert f"port {port}): {sent} packets sent, 0 not sent" in capsys.readouterr().out
    second = GroundTool(port)
    result = api.run(flown, ground_link=LinkSettings(port))
    assert [report.packets_sent for report in result.ground_link] == [sent] == [len(second.packets())]
    assert differences(api.run(flown), result) == []


def test_the_wait_ends_when_the_user_says_so(port):
    for how in ("cancel", "start"):
        session = GroundLinkSession(LinkSettings(port, wait_s=30.0), should_cancel=lambda how=how: how == "cancel")
        started_s = time.monotonic()
        with session:
            if how == "start":
                threading.Timer(0.2, session.start_now).start()
            fly(scenario("07", 5), session)
        assert time.monotonic() - started_s < 15.0


def test_a_ground_tool_that_does_not_read_cannot_stop_the_run(port):
    """After the limit the connection counts as broken, and the results are the same."""
    flown = scenario("07", 6000)
    flown.configuration = Configuration(overrides={"ground_link.send_limit_s": 0.3})  # [s]
    # The tool stays longer than any run here: a tool that leaves is another case, with no slow connection.
    deaf = GroundTool(port, then=lambda s: s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 2048), reads=False, stays_s=600.0)
    with GroundLinkSession(LinkSettings(port, interval_s=0.0)) as session:
        result = fly(flown, session)
    deaf.leave.set()
    report = session.reports()[0]
    assert report.closed_slow == 1 and report.packets_not_sent > 0
    assert differences(fly(flown), result) == []


def test_bytes_that_are_no_packet_end_the_connection(port):
    """A web browser on the port, for example; the next ground tool is served."""
    flown = scenario("07", 3000)
    second: list[GroundTool] = []

    def talk(connection) -> None:
        connection.sendall(b"GET / HTTP/1.1\r\n\r\n")
        second.append(GroundTool(port))

    first = GroundTool(port, then=talk)
    with GroundLinkSession(LinkSettings(port, interval_s=0.0)) as session:
        fly(flown, session)
    first._thread.join(30.0)
    report = session.reports()[0]
    assert report.closed_invalid == 1
    packets = second[0].packets()
    assert 0 < len(packets) < report.packets_sent + 1
    assert packets[-1][14:22] == struct.pack(">Q", round(3000 * flown.sim_settings.dynamics_task_rate_s * 1e9))


def test_a_port_in_use_is_said_before_the_run(port):
    with socket.socket() as other:
        other.bind((ADDRESS, port))
        other.listen()
        with pytest.raises(GroundLinkError, match=f"TCP port {port} is in use"), GroundLinkSession(LinkSettings(port)) as session:
            fly(scenario("07", 5), session)
    with pytest.raises(GroundLinkError, match="over 65535"), GroundLinkSession(LinkSettings(65535, "udp")) as session:
        fly(scenario("49", 5), session)


@pytest.mark.skipif(sys.platform != "linux" or os.geteuid() == 0, reason="needs Linux and a user who is no administrator")
def test_a_port_that_the_system_refuses_is_not_called_used():
    """Linux keeps the ports below 1024 for an administrator (end-to-end test 2027-01, E2E-30)."""
    if int(Path("/proc/sys/net/ipv4/ip_unprivileged_port_start").read_text(encoding="ascii")) <= 1:
        pytest.skip("this system gives every port to every user")
    with pytest.raises(GroundLinkError, match="the system refuses the TCP port 1:"), GroundLinkSession(LinkSettings(1)) as session:
        fly(scenario("07", 5), session)


def test_the_port_answers_on_this_computer_only(port):
    """TLM-2: the address is no input. Another address of this computer refuses."""
    host = _HOST
    link = extension.extension().GroundLink()
    link.open(True, port, 0, 1.0)
    try:
        socket.create_connection((ADDRESS, port), timeout=5.0).close()
        if not host.startswith("127."):
            with pytest.raises(OSError):
                socket.create_connection((host, port), timeout=1.0)
    finally:
        link.close()


def test_a_flight_software_program_is_seen_in_the_ground_tool(port, tmp_path, capsys):
    """``sil --ground-link``: the packets have what the program commanded, and the results are the same."""
    flown, torque = scenario("07", 120), "rwMotorTorque_rwMotorTorqueOutMsg"
    name = flown.spacecraft[0].name
    flown.save(tmp_path / "short.json")
    export_flight_software(flown, name, tmp_path / "export", steps=5)
    program = tmp_path / "export" / "python" / "fsw_starter.py"
    lines = program.read_text(encoding="utf-8").splitlines(keepends=True)
    marker = next(i for i, line in enumerate(lines) if "sms_sil.debug(\"name\", value)" in line)
    lines[marker] = f'        outputs["{torque}"].motorTorque = [0.002]\n'
    program.write_text("".join(lines), encoding="utf-8")
    tool = GroundTool(port)
    assert cli.main(["sil", str(tmp_path / "short.json"), "--spacecraft", name, "--binary", str(program),
                     "--ground-link", f"tcp:{port}"]) == 0
    packets = tool.packets()
    assert f"{len(packets)} packets sent, 0 not sent" in capsys.readouterr().out
    reader = Reader(xtce(description_of(flown, name)))
    commanded = [read for read in map(reader.read, packets) if f"{torque}__motorTorque_0" in read]
    assert len(commanded) == 121
    assert all(read[f"{torque}__motorTorque_0"] == 0.002 for read in commanded[1:])
    second = GroundTool(port)
    with GroundLinkSession(LinkSettings(port)) as session:
        with_link, _ = run_sil(copy.deepcopy(flown), name, SilOptions(str(program), ground_link=session))
    without, _ = run_sil(copy.deepcopy(flown), name, SilOptions(str(program)))
    assert len(second.packets()) == len(packets)
    assert differences(without, with_link) == []


def test_a_sil_run_without_its_ground_tool_ends_its_program(port, tmp_path):
    """The message is that of the ground link, and no program is left running."""
    flown = scenario("07", 10)
    export_flight_software(flown, flown.spacecraft[0].name, tmp_path / "export", steps=2)
    started = []
    with pytest.raises(SilError, match="no ground tool connected"), GroundLinkSession(LinkSettings(port, wait_s=0.2)) as session:
        run_sil(flown, flown.spacecraft[0].name, SilOptions(str(tmp_path / "export" / "python" / "fsw_starter.py"),
                                                            ground_link=session),
                on_started=lambda pid, _text: started.append(pid))
    assert len(started) == 1
    if sys.platform != "win32":  # os.kill(pid, 0) would end the process on Windows
        with pytest.raises(ProcessLookupError):
            os.kill(started[0], 0)


def test_the_packets_of_version_1_are_the_bytes_of_the_python_sender(port):
    """``sil --telemetry-port``: the ports of three chains, each kind of number, a port that is not written, a dropped
    step and an interval. The export's file for the ground tool describes these bytes, so none may change."""
    sets = []
    for number in ("07", "15", "32"):
        flown = scenario(number, 5)
        graph = capture(flown, flown.spacecraft[0].name, steps=2)
        sets.append([(packet, graph.message_types[packet.port.message_type].size) for packet in packets_of(graph)])
    every_kind = tuple(PacketField(f"field{i}", kind, 3, 24 * i) for i, kind in enumerate(SCALARS))
    sets.append([(Packet(0x7FF, "inputs", None, every_kind), 24 * len(SCALARS)), sets[0][0]])
    random = np.random.default_rng(1)
    for ports in sets:
        steps = [(k * 10**9, [random.bytes(size) for _, size in ports[:len(ports) - (k == 4)]]) for k in range(9)]
        steps[2][1][0] = None  # not written
        got = []
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
            receiver.bind((ADDRESS, port))
            receiver.settimeout(0.3)
            for sender in (_PythonSender, _NativeSender):
                link = sender(TelemetryLink(port, 2.0), ports)
                got.append([])
                for time_ns, payloads in steps:
                    if link.due(time_ns):
                        link.send(time_ns, payloads)
                        got[-1] += [receiver.recv(65535) for _ in payloads]
                assert link.close() == (len(got[-1]), 0)
        assert got[0] == got[1] and len(got[0]) == 5 * len(ports) - 1


def test_a_step_is_short(port):
    """The plan's limit: a median below 100 µs for the packets of a step, with a ground tool that reads."""
    flown = scenario("07", 10)
    tool = GroundTool(port)
    with GroundLinkSession(LinkSettings(port, interval_s=0.0)) as session:
        fly_service = SimulationService(copy.deepcopy(flown))
        fly_service.ground_link = session
        fly_service.run()
        module, times_ns = session._modules[-1], []
        for step in range(2000):
            start_ns = time.perf_counter_ns()
            module.UpdateState((11 + step) * 10**9)
            times_ns.append(time.perf_counter_ns() - start_ns)
    assert len(tool.packets()) > 2000
    assert statistics.median(times_ns) < 100_000


@pytest.mark.parametrize("number, commands", [("07", True), ("48", False), ("48", True)])
def test_the_link_runs_no_python_in_a_step(number, commands, port):
    """Decision NP-1. The app's own modules in Python, where an install has no cpp/step_modules, run as before. With
    commands, their data ledger reads one more message for each instrument that a command can switch, as it does for
    a plan."""
    in_python = step_modules.extension() is None
    flown = scenario(number, 200)
    without = python_in_the_steps(lambda: fly(flown), 200)
    if in_python:
        assert ("data_handling.py", "_PythonLedger.UpdateState") in without or number == "07"
        assert sum(without.values()) > 50 * 200  # the count sees Basilisk's thread
    GroundTool(port)
    with GroundLinkSession(LinkSettings(port, interval_s=0.0, commands=commands)) as session:
        linked = python_in_the_steps(lambda: fly(flown, session), 200)
    more = {function: count - without.get(function, 0) for function, count in linked.items()
            if count != without.get(function, 0)}
    assert without.keys() == linked.keys()
    if number == "48" and commands and in_python:
        assert {name for name, _ in more} == {"DataNodeUsageMsgPayload.py", "swig_common_model.py"}
    else:
        assert more == {}
