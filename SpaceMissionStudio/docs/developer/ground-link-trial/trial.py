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
"""The trial of the ground link: each part flies template 07 and writes what
it measured to ``<work>/results.json`` (README.md, "How to repeat it")."""

from __future__ import annotations

import argparse
import json
import os
import random
import socket
import struct
import subprocess
import sys
import threading
import time
from contextlib import nullcontext
from datetime import datetime, timedelta
from inspect import signature
from pathlib import Path

import ait_files
import numpy as np
import space_packet_parser as spp
from description import COMMAND_APID, STATE_FIELDS, Argument, CommandType, Description
from fly import SPACECRAFT, TEMPLATE, Link, Run, differences, scenario
from space_packet_parser.xtce.validation import validate_xtce
from trial_yamcs import Yamcs

from spacemissionstudio.fsw_export.packets import PRIMARY_HEADER, SCALARS

HERE = Path(__file__).resolve().parent
EPOCH = datetime.fromisoformat(json.loads(TEMPLATE.read_text())["epoch_utc"] + "+00:00")
WHOLE_RUN_S = 4320.0  # [s] of the template
NAMES = {f"/sat-1/{key}": value for key, value in {  # a parameter, and the app's own result: series, column
    "STATE__r_BN_N_0": ("sat-1.position_N", 0), "STATE__v_BN_N_2": ("sat-1.velocity_N", 2),
    "reactionWheels_rwSpeedOutMsg__wheelSpeeds_3": ("sat-1.rw_speeds", 3)}.items()}


def _since_start_s(text: str) -> float:
    return (datetime.fromisoformat(text) - EPOCH) / timedelta(seconds=1)


def _xtce(work: Path, run: Run) -> Path:
    path = work / "ground_link.xtce.xml"
    path.write_text(run.description.xtce(), encoding="utf-8")
    return path


def _capture_socket(port: int) -> socket.socket:
    found = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    found.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
    found.bind(("127.0.0.1", port))
    found.settimeout(0.5)
    return found


def _received(sock: socket.socket) -> list[bytes]:
    found = []
    try:
        while True:
            found.append(sock.recv(65536))
    except TimeoutError:
        return found


def _own_decoder(description: Description, data: bytes) -> dict:
    """Every value of a telemetry packet, read with the app's own table."""
    apid = PRIMARY_HEADER.unpack_from(data)[0] & 0x7FF
    simulation_ns, written = struct.unpack_from(">QB", data, 14)
    found: dict = {"SIMULATION_TIME": simulation_ns}
    packet = next((p for p in description.packets if p.apid == apid), None)
    fields = ([(f"STATE__{name}", "d", count) for name, count, _, _ in STATE_FIELDS] if packet is None else
              [(f"{packet.port.name}__{f.parameters[0].rsplit('_', 1)[0] if f.count > 1 else f.parameters[0]}",
                SCALARS[f.kind][0], f.count) for f in packet.fields])
    found["STATE__written" if packet is None else f"{packet.port.name}__written"] = written
    at = 23
    for name, code, count in fields:
        values = struct.unpack_from(f">{count}{code}", data, at)
        at += struct.calcsize(f">{count}{code}")
        found.update({name: values[0]} if count == 1 else {f"{name}_{i}": v for i, v in enumerate(values)})
    assert at == len(data)  # noqa: S101 -- a trial stops here
    return found


# ---------------------------------------------------------------- the parts


def today(args, yamcs: Yamcs) -> dict:
    """The app as it is: a SIL run with --telemetry-port, today's packets and XTCE file."""
    name = yamcs.new_run("today", args.export / "icd.xtce.xml", epoch=EPOCH.strftime("%Y-%m-%dT%H:%M:%SZ"))
    report = args.work / "today.json"
    subprocess.run([sys.executable, "-c", "from spacemissionstudio.cli import main; raise SystemExit(main())", "sil",  # noqa: S603
                    str(TEMPLATE), "--spacecraft", SPACECRAFT, "--binary", str(args.export / "build" / "fsw_host"),
                    "--telemetry-port", "10015", "--telemetry-interval", "0", "--report", str(report)],
                   check=True, capture_output=True)
    sent = json.loads(report.read_text())["telemetry_link"]
    arrived = yamcs.wait_for_packets(name, sent["packets"])
    history = yamcs.history(name, "/sat-1/simpleNav_attOutMsg__sigma_BN_0")
    yamcs.end_run(name)
    return {"packets_sent": sent["packets"], "not_sent": sent["not_sent"], "in_yamcs_archive": arrived,
            "history_rows": len(history), "history_last": history[-1]}


def readers(args, yamcs: Yamcs) -> dict:
    """One minute of packets, read by Yamcs, by space_packet_parser and by the app's own table: every value."""
    sock = _capture_socket(10016)
    run = Run(scenario(60.0), Link(port=10016))
    run.fly()
    data = _received(sock)
    sock.close()
    run.telemetry.close()
    path = _xtce(args.work, run)
    valid = validate_xtce(path, level="schema", allow_schema_download=False, print_results=False, raise_on_error=False)
    definition = spp.load_xtce(str(path))
    name = yamcs.new_run("readers", path)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as out:
        for one in data:
            out.sendto(one, ("127.0.0.1", 10015))
            time.sleep(0.001)  # without a pause Yamcs loses about half of them (UDP)
    arrived = yamcs.wait_for_packets(name, len(data))
    sent: dict[str, dict[int, object]] = {}
    values = wrong_library = wrong_yamcs = 0
    worst_time_s = 0.0
    for one in data:
        own, library = _own_decoder(run.description, one), definition.parse_bytes(one)
        for key, value in own.items():
            values += 1
            wrong_library += library[key] != value
            if key != "SIMULATION_TIME":
                sent.setdefault(key, {})[own["SIMULATION_TIME"]] = value
    for key, expected in sent.items():
        rows = yamcs.history(name, f"/sat-1/{key}")
        times = sorted(expected)
        wrong_yamcs += abs(len(rows) - len(times)) + sum(v != expected[t] for (_, v), t in zip(rows, times))
        worst_time_s = max([worst_time_s, *(abs(_since_start_s(at) - t / 1e9) for (at, _), t in zip(rows, times))])
    limits = yamcs.get(f"/mdb/{name}/parameters/sat-1/reactionWheels_rwSpeedOutMsg__wheelSpeeds_0")["type"]["defaultAlarm"]
    yamcs.end_run(name)
    return {"xtce_schema_valid": bool(valid.valid), "packets": len(data), "in_yamcs_archive": arrived, "values": values,
            "different_in_space_packet_parser": wrong_library, "different_in_yamcs": wrong_yamcs,
            "parameters_in_yamcs": len(sent), "largest_packet_time_error_ms": worst_time_s * 1e3,
            "wheel_speed_limits_in_yamcs": limits["staticAlarmRanges"]}


def ait(args) -> dict:
    """The packets of one minute in the server of AIT, with the files of a prototype writer."""
    folder, values = args.work / "ait", args.work / "ait_values.jsonl"
    values.unlink(missing_ok=True)
    sock = _capture_socket(10016)
    run = Run(scenario(60.0), Link(port=10016))
    run.fly()
    data = _received(sock)
    sock.close()
    run.telemetry.close()
    ait_files.write(run.description, folder, 10015)
    environment = {**os.environ, "AIT_CONFIG": str(folder / "config.yaml"), "AIT_ROOT": str(folder),
                   "TRIAL_VALUES": str(values), "PYTHONPATH": str(HERE / "ait")}
    with (args.work / "ait.log").open("w") as log:
        server = subprocess.Popen([str(args.ait / "bin" / "ait-server")], env=environment, stdout=log, stderr=log)  # noqa: S603
        time.sleep(4.0)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as out:
            for one in data:
                out.sendto(one, ("127.0.0.1", 10015))
                time.sleep(0.003)
        time.sleep(1.0)
        server.terminate()
        server.wait(20)
    rows = [json.loads(line) for line in values.read_text().splitlines()]
    sent, wrong = 0, 0
    found: dict = {}
    for row in rows:
        prefix = "STATE" if row["packet"] == "SPACECRAFT_STATE" else row["packet"]
        for key, value in row.items():
            for name, one in ([(f"{prefix}__{key}_{i}", v) for i, v in enumerate(value)] if isinstance(value, list) else
                              [(f"{prefix}__{key}", value)]):
                found[row["SIMULATION_TIME"], name] = one
    for one in data:
        own = _own_decoder(run.description, one)
        for key, value in own.items():
            if key != "SIMULATION_TIME":
                sent += 1
                wrong += found.get((own["SIMULATION_TIME"], key)) != value
    return {"packets": len(data), "decoded_by_ait": len(rows), "values": sent, "different_in_ait": wrong}


def _figures(times_ns) -> dict:
    times_us = np.asarray(times_ns) / 1e3
    return {"median": float(np.median(times_us)), "p99": float(np.percentile(times_us, 99)), "largest": float(times_us.max())}


def _whole_run(args, yamcs: Yamcs, tcp: bool, reference) -> dict:
    link = Link(tcp=tcp, wait_s=10.0 if tcp else 0.0)
    run = Run(scenario(WHOLE_RUN_S), link)
    name = yamcs.new_run("whole-tcp" if tcp else "whole-udp", _xtce(args.work, run), **({"tcp": "yes"} if tcp else {}))
    start = time.perf_counter()
    result = run.fly()
    took_s = time.perf_counter() - start
    sent, not_sent = run.telemetry.packets(), run.telemetry.notSent()
    arrived = yamcs.wait_for_packets(name, sent)
    mission_time = yamcs.get(f"/instances/{name}")["missionTime"]
    wrong = 0
    for parameter, (series, column) in NAMES.items():
        history = yamcs.history(name, parameter)
        expected = result.series[series]
        by_time = dict(zip(np.round(expected.time_s * 1e9).astype(int), expected.data[:, column]))
        if tcp:
            wrong += len(history) != len(by_time)
        wrong += sum(by_time.get(round(_since_start_s(at)) * 10**9) != value for at, value in history)
    yamcs.end_run(name)
    run.telemetry.close()
    return {"packets_sent": sent, "not_sent": not_sent, "in_yamcs_archive": arrived, "wrong_values_against_results": int(wrong),
            "yamcs_mission_time": mission_time, "simulated_s_per_s": WHOLE_RUN_S / took_s,
            "series_changed_by_the_link": differences(reference, result),
            "step_us": _figures(run.telemetry.stepTimes()), "of_which_encoding_us": _figures(run.telemetry.encodeTimes())}


def whole(args, yamcs: Yamcs) -> dict:
    """The whole template with 7 packets in each step, as fast as it goes: UDP, then TCP."""
    reference = Run(scenario(WHOLE_RUN_S), None).fly()
    return {"udp": _whole_run(args, yamcs, False, reference), "tcp": _whole_run(args, yamcs, True, reference)}


def _command_packet(description: Description, code: int, arguments, count: int = 0, identifier: int | None = None) -> bytes:
    data = struct.pack(f">IH{len(arguments)}d", description.identifier if identifier is None else identifier, code, *arguments)
    return PRIMARY_HEADER.pack(0x1000 | COMMAND_APID, 0xC000 | count, len(data) - 1) + data


def commands(args, yamcs: Yamcs) -> dict:
    """Two commands from Yamcs into a run and their replay, over each transport."""
    return {"udp": _commanded(args, yamcs, False), "tcp": _commanded(args, yamcs, True)}


def _commanded(args, yamcs: Yamcs, tcp: bool) -> dict:
    """The commands of one run; over UDP also packets that must be refused."""
    record = args.work / "commands.txt"
    run = Run(scenario(WHOLE_RUN_S), Link(tcp=tcp, wait_s=10.0 if tcp else 0.0, commands=True,
                                          command_port=0 if tcp else 10025, record=record))
    name = yamcs.new_run("commands-tcp" if tcp else "commands", _xtce(args.work, run), **({"tcp": "yes"} if tcp else {}))
    issue = f"/processors/{name}/realtime/commands/sat-1/SET_WHEEL_AVAILABLE"
    issued: list[dict] = []
    refused_by_yamcs: list[str] = []
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    d = run.description
    bad = [_command_packet(d, 9, []), _command_packet(d, 1, [2.0]), _command_packet(d, 1, [5.0, 1.0]),
           _command_packet(d, 1, [float("nan"), 1.0]), _command_packet(d, 1, [2.0, 0.0], identifier=1), b"not a packet"]

    def operator() -> None:  # beside the run, as a person would be
        time.sleep(0.3)
        issued.append(yamcs.post(issue, {"args": {"WHEEL": 2, "AVAILABLE": 0}}))
        for one in [] if tcp else bad:
            out.sendto(one, ("127.0.0.1", 10025))
        time.sleep(0.4)
        issued.append(yamcs.post(issue, {"args": {"WHEEL": 2, "AVAILABLE": 1}}))
        try:
            yamcs.post(issue, {"args": {"WHEEL": 7, "AVAILABLE": 1}})
        except OSError as exc:
            refused_by_yamcs.append(json.loads(str(exc).split(" ", 2)[2])["msg"])

    thread = threading.Thread(target=operator)
    run.link.before_run.append(lambda _run: thread.start())
    live = run.fly()
    thread.join()
    yamcs.wait_for_packets(name, run.telemetry.packets())
    answers = list(zip(*[[v for _, v in yamcs.history(name, f"/sat-1/ANSWER__{key}")] for key in
                         ("CODE", "REFUSED_BECAUSE", "BAD_ARGUMENT", "ACCEPTED_COUNT", "REFUSED_COUNT")]))
    acknowledged = []
    for one in issued:
        entry = yamcs.get(f"/archive/{name}/commands/{one['id']}")
        acknowledged.append({a["name"]: a["value"].get("stringValue") for a in entry["attr"] if a["name"].endswith("_Status")})
    yamcs.end_run(name)
    run.telemetry.close()

    replay = Run(scenario(WHOLE_RUN_S), Link(port=10017, commands=True, replay=record))
    repeated = replay.fly()
    replay.telemetry.close()
    reference = Run(scenario(WHOLE_RUN_S), None).fly()
    return {"record": record.read_text().splitlines(), "accepted": run.commands.accepted(),
            "refused": run.commands.refused(), "answers_in_yamcs": answers, "yamcs_acknowledgements": acknowledged,
            "refused_by_yamcs": refused_by_yamcs, "series": len(live.series),
            "series_changed_by_the_commands": len(differences(reference, live)),
            "series_different_in_the_replay": differences(live, repeated)}


def replays(args) -> dict:
    """Many short runs with commands at random moments of the computer's clock, each replayed."""
    dice = random.Random(1)  # noqa: S311 -- not for security
    different = count = steps = changed = 0
    reference = Run(scenario(120.0), None).fly()
    record = args.work / "random_commands.txt"
    for _ in range(args.replays):
        run = Run(scenario(120.0), Link(commands=True, command_port=10025, record=record))
        out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        def operator(run=run, out=out) -> None:
            for k in range(12):
                time.sleep(dice.uniform(0.0, 0.012))
                one = _command_packet(run.description, 1, [float(dice.randint(1, 4)), float(dice.randint(0, 1))], k)
                out.sendto(one, ("127.0.0.1", 10025))

        thread = threading.Thread(target=operator)
        run.link.before_run.append(lambda _run, thread=thread: thread.start())
        live = run.fly()
        thread.join()
        run.telemetry.close()
        again = Run(scenario(120.0), Link(port=10017, commands=True, replay=record))
        different += bool(differences(live, again.fly()))
        changed += bool(differences(live, reference))
        again.telemetry.close()
        lines = record.read_text().splitlines()
        count += len(lines)
        steps += len({line.split()[0] for line in lines})
    return {"runs": args.replays, "commands": count, "steps_with_commands": steps, "runs_that_the_commands_changed": changed,
            "replays_that_differ": different}


def sil(args) -> dict:
    """A command to a flight software program in the loop: C++ receives it and gives it its step, the app's bridge
    gives it on. Then the program's replay, and the same run with the record as the scenario's commands."""
    import groundLink

    from spacemissionstudio.schema.firmware import FirmwareConfig, SilCommand, SilSetup
    from spacemissionstudio.sil.commands import CommandPlan
    from spacemissionstudio.sil.runner import SilLoop, SilOptions
    from spacemissionstudio.sil.trace import replay_command

    os.environ["FSW_PYTHON"] = str(args.export / "python")
    torque = CommandType(2, "SET_WHEEL_TORQUE", tuple(
        Argument(f"TORQUE_{i}", -0.01, 0.01, f"Torque of wheel {i} in N*m") for i in range(1, 5)), "Sets the torques")
    module, link = groundLink.GroundCommands(), groundLink.GroundTelemetry()
    module.ModelTag = "groundCommands"

    class LivePlan(CommandPlan):
        def send(self, session, time_ns: int) -> None:
            for line in module.taken().splitlines():
                at, name, _, *numbers = line.split()
                assert int(at) == time_ns  # noqa: S101 -- a trial stops here
                arguments = [float(n) for n in numbers]
                accepted, text = session.command(time_ns, name, arguments)
                self.rows.append({"time_s": time_ns / 1e9, "name": name, "arguments": arguments, "accepted": accepted,
                                  "text": text})
                self.lines.append(line)

    class Loop(SilLoop):
        def service(self, *a, **settings):
            service = super().service(*a, **settings)
            base, first = service._simulation_class, f"{SPACECRAFT}_sunSafePoint"  # noqa: SLF001 -- a trial

            class Simulation(base):
                def AddModelToTask(self, TaskName, NewModel, ModelData=None, ModelPriority=-1):  # noqa: N802,N803
                    if str(getattr(NewModel, "ModelTag", "")) == first:
                        super().AddModelToTask(TaskName, module, ModelData if isinstance(ModelData, int) else ModelPriority)
                    super().AddModelToTask(TaskName, NewModel, ModelData, ModelPriority)

            service._simulation_class = Simulation  # noqa: SLF001
            return service

    from spacemissionstudio.fsw_export.capture import capture

    description = Description(capture(scenario(60.0), SPACECRAFT, steps=2), (torque,))
    description.configure_commands(module, link)
    link.open(False, 10015, 10025, 0)
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    folder = args.work / "sil-trace"
    options = SilOptions(str(HERE / "commanded_program.py"), trace_dir=str(folder))

    def flown(loop_class, run_scenario, live: bool):
        loop = loop_class(run_scenario, SPACECRAFT, options if live else SilOptions(options.binary))
        service = loop.service()
        service.build(initialize=False)
        loop.built(service)
        sent = []

        def progress(_partial, fraction) -> None:
            loop.flights[0].bridge.commands.__class__ = LivePlan if live else CommandPlan
            if live and fraction > 0.3 and not sent:
                sent.append(1)
                threading.Timer(0.02, out.sendto, (_command_packet(description, 2, [1e-3, -2e-3, 1 / 3e3, 0.0]),
                                                   ("127.0.0.1", 10025))).start()

        return loop.fly(service, progress)

    live, report = flown(Loop, scenario(600.0), True)
    link.close()
    command = replay_command(options.binary, folder)
    program = subprocess.run([*command, "--rtol", "0", "--atol", "0"], capture_output=True, text=True)  # noqa: S603
    again = scenario(600.0)
    again.firmware = FirmwareConfig(sil=[SilSetup(SPACECRAFT, commands=[
        SilCommand(int(line.split()[0]) / 1e9, line.split()[1], [float(a) for a in line.split()[3:]])
        for line in (folder / "commands.txt").read_text().splitlines()])])
    repeated, _ = flown(SilLoop, again, False)
    return {"commands": report.commands, "events": report.events, "record": (folder / "commands.txt").read_text(),
            "program_replay": program.stdout.strip().splitlines()[-1:] or program.stderr,
            "series_different_in_the_repeated_run": differences(live, repeated)}


def repeated(args, yamcs: Yamcs) -> dict:
    """Two runs with the same epoch: in one Yamcs instance, and in an instance each."""
    def fly(name: str) -> int:
        run = Run(scenario(60.0), Link(interval_s=1.0))
        if name not in created:
            created.append(yamcs.new_run(name, _xtce(args.work, run)))
        run.fly()
        run.telemetry.close()
        time.sleep(0.5)
        return run.telemetry.packets()

    created: list[str] = []
    both = [fly("both"), fly("both")]
    in_one = yamcs.packet_count("both")
    yamcs.end_run("both")
    each = {}
    for name in ("first", "second"):
        sent = fly(name)
        each[name] = {"sent": sent, "in_yamcs_archive": yamcs.packet_count(name)}
        yamcs.end_run(name)
    return {"one_instance": {"sent": sum(both), "in_yamcs_archive": in_one}, "an_instance_each": each}


def robustness(args) -> dict:
    """A port in use, no ground tool, one that goes away, and one that does not read."""
    from Basilisk.architecture.bskLogging import BasiliskError

    found: dict = {}
    taken = _capture_socket(10025)
    try:
        Run(scenario(10.0), Link(commands=True, command_port=10025))
    except BasiliskError as exc:
        found["port_in_use"] = str(exc)
    taken.close()

    def read_a_little(tool) -> None:
        octets = 0
        while octets < 2_000_000:  # about a quarter of the run
            octets += len(tool.recv(65536))
        tool.close()

    reference = Run(scenario(WHOLE_RUN_S), None).fly()
    for label, behaviour in (("nobody_listens", None), ("goes_away", "close"), ("does_not_read", "hold")):
        run = Run(scenario(WHOLE_RUN_S), Link(tcp=True, port=10018))
        tool = socket.socket()
        tool.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)

        def connect(run, tool=tool, behaviour=behaviour) -> None:
            if behaviour:
                tool.connect(("127.0.0.1", 10018))
                run.telemetry.waitForGroundTool(5.0)
            if behaviour == "close":
                threading.Thread(target=read_a_little, args=(tool,)).start()

        run.link.before_run.append(connect)
        start = time.perf_counter()
        result = run.fly()
        found[label] = {"sent": run.telemetry.packets(), "not_sent": run.telemetry.notSent(),
                        "run_s": time.perf_counter() - start, "series_changed": differences(reference, result)}
        tool.close()
        run.telemetry.close()
    return found


def python_in_the_step(args) -> dict:
    """The Python functions called while Basilisk steps, without and with the link; and the time of today's Python
    sender for the same six packets."""
    def calls(link: Link | None) -> int:
        run = Run(scenario(600.0), link)
        run.service.initialize()
        count = 0

        def hook(_frame, event, _arg) -> None:
            nonlocal count
            count += event == "call"

        sys.setprofile(hook)
        run.service.scSim.ExecuteSimulation()
        sys.setprofile(None)
        if link is not None:
            run.telemetry.close()
        return count

    from types import SimpleNamespace

    from spacemissionstudio.fsw_export.capture import capture
    from spacemissionstudio.sil.telemetry_link import PacketTap, TelemetryLink

    graph = capture(scenario(60.0), SPACECRAFT, steps=2)
    ports = [*graph.inputs, *graph.outputs, *graph.telemetry]
    payloads = [bytes(graph.message_types[p.message_type].size) for p in ports]
    tap = PacketTap(SimpleNamespace(step=lambda *_: None), TelemetryLink(10019, 0.0), graph)
    reply = SimpleNamespace(outputs=payloads[len(graph.inputs):], telemetry=[])
    times = []
    for k in range(4321):
        start = time.perf_counter_ns()
        tap.step(k * 10**9, payloads[:len(graph.inputs)], reply, None)
        times.append(time.perf_counter_ns() - start)
    run = Run(scenario(WHOLE_RUN_S), Link(port=10019))  # nobody listens, as for the Python sender
    run.fly()
    run.telemetry.close()
    return {"python_calls_without_link": calls(None),
            "python_calls_with_link": calls(Link(commands=True, command_port=10025)),
            "python_sender_of_today_6_packets_us": _figures(times),
            "cpp_sender_7_packets_us": _figures(run.telemetry.stepTimes()),
            "cpp_only_encoding_us": _figures(run.telemetry.encodeTimes())}


PARTS = {f.__name__: f for f in (today, readers, ait, whole, commands, replays, sil, repeated, robustness, python_in_the_step)}


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--yamcs", required=True, type=Path, help="the unpacked package of Yamcs 5.14.3")
    parser.add_argument("--export", required=True, type=Path, help="an export of template 07, built in its folder build/")
    parser.add_argument("--work", required=True, type=Path, help="a folder for the results")
    parser.add_argument("--ait", type=Path, help="an environment of Python 3.11 with ait-core 3.1.2; without it, no AIT")
    parser.add_argument("--replays", type=int, default=20)
    parser.add_argument("parts", nargs="*", choices=[*PARTS, []], help="default: all")
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    args.export, args.work = args.export.resolve(), args.work.resolve()
    file = args.work / "results.json"
    results = json.loads(file.read_text()) if file.exists() else {}
    chosen = args.parts or [name for name in PARTS if name != "ait" or args.ait]
    needs_yamcs = {name for name, part in PARTS.items() if "yamcs" in signature(part).parameters}
    with Yamcs(args.yamcs, args.work) if needs_yamcs & set(chosen) else nullcontext() as yamcs:
        for name in chosen:
            results[name] = PARTS[name](args, *([yamcs] if name in needs_yamcs else []))
            print(name, json.dumps(results[name], indent=1), flush=True)
            file.write_text(json.dumps(results, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
