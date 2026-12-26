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

"""The export's starters in Python and C++ (FSW review slice SW-17) and its
interfaces for other tools (slice SW-18), with Basilisk: a Python file
flies the spacecraft with no compiler, its commands arrive, its recorded
run replays, and an exception in it reaches the user; the C++ starter
builds and does the same; a reader that knows only icd.xtce.xml gets a
recorded payload's values back from its CCSDS packet."""

import ast
import json
import math
import socket
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio import cli, network
from spacemissionstudio.fsw_export.model import FswCapture, decode
from spacemissionstudio.fsw_export.packets import FIRST_APID, packets
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.sil.contract import SilError
from spacemissionstudio.sil.program import program_command
from spacemissionstudio.sil.runner import SilOptions, run_sil
from spacemissionstudio.sil.telemetry_link import TelemetryLink
from spacemissionstudio.sil.trace import read_trace, replay_command

pytestmark = pytest.mark.requires_basilisk

_TORQUE = "rwMotorTorque_rwMotorTorqueOutMsg"
_XTCE = "{http://www.omg.org/spec/XTCE/20180204}"
_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _template_07(minutes: float):
    scenario = load_scenario(next(_TEMPLATES.glob("07_*.json")))
    scenario.sim_settings.duration_days = minutes / 1440.0  # [day]
    return scenario


@pytest.fixture(scope="module")
def export_07(tmp_path_factory):
    """Template 07's export (reaction wheels), 10 recorded steps."""
    from spacemissionstudio.fsw_export.records import export_flight_software

    folder = tmp_path_factory.mktemp("starters") / "export"
    export_flight_software(_template_07(2), "sat-1", folder, steps=10)
    return folder


def _starter(export: Path, folder: Path, step: str) -> Path:
    """The export's Python starter in ``folder`` with ``step`` as the body
    of its step method."""
    folder.mkdir()
    for name in ("sms_sil.py", "fsw_ports.py"):
        (folder / name).write_bytes((export / "python" / name).read_bytes())
    text = (export / "python" / "fsw_starter.py").read_text()
    marker = '        # sms_sil.debug("name", value) plots a value of your own with the run.\n'
    assert marker in text
    program = folder / "fsw_starter.py"
    program.write_text(text.replace(marker, "".join(f"        {line}\n" for line in step.splitlines())))
    return program


@pytest.mark.parametrize("transport", ["tcp", "pipe"])
def test_the_python_starter_flies_as_generated_and_writes_nothing(export_07, transport):
    """The generated file runs without a build and without the executable
    bit: every step is answered, every signal is listed as never written,
    and the run leaves nothing in the export."""
    before = sorted(export_07.rglob("*"))
    _, report = run_sil(_template_07(2), "sat-1",
                        SilOptions(str(export_07 / "python" / "fsw_starter.py"), transport=transport))
    assert report.completed and report.fsw_name == "Python starter"
    assert report.signals_missing == len(report.signals) > 0
    assert sorted(export_07.rglob("*")) == before


def test_commands_set_in_python_reach_the_wheels_and_the_run_replays(export_07, tmp_path):
    """The class reads the wheel speeds and commands the first wheel: it
    spins up at torque / inertia, the debug value is a series of the run,
    and replaying the recorded inputs gives the recorded answers bit for
    bit."""
    program = _starter(export_07, tmp_path / "mine", "\n".join([
        'speeds = inputs["reactionWheels_rwSpeedOutMsg"].wheelSpeeds',
        'sms_sil.debug("first wheel", speeds[0])',
        f'outputs["{_TORQUE}"].motorTorque = [0.002]']))
    record = tmp_path / "run"
    result, report = run_sil(_template_07(2), "sat-1", SilOptions(str(program), trace_dir=str(record)))
    signal = next(s for s in report.signals if s.name == f"{_TORQUE}.motorTorque[0]")
    assert report.completed and signal.steps_missing == 0
    speeds = result.series["sat-1.rw_speeds"].data
    assert abs(speeds[-1, 0]) > 100.0 * np.max(np.abs(speeds[-1, 1:]))  # only the commanded wheel spins up
    assert "first_wheel" in report.debug["series"]
    done = subprocess.run([*replay_command(str(program), record), "--rtol", "0", "--atol", "0"],  # noqa: S603
                          capture_output=True, text=True, timeout=600)
    assert done.returncode == 0 and "all outputs match" in done.stdout, done.stdout + done.stderr


def test_an_error_in_the_python_flight_software_stops_the_run_with_its_text(export_07, tmp_path):
    """The simulation names the exception; a misspelt field names the
    fields there are."""
    program = _starter(export_07, tmp_path / "mine", f'outputs["{_TORQUE}"].torque = [1.0]')
    with pytest.raises(SilError, match="has no field 'torque'; it has motorTorque"):
        run_sil(_template_07(2), "sat-1", SilOptions(str(program)))


def test_the_replay_reports_a_flight_software_that_answers_otherwise(export_07, tmp_path):
    """Against the recorded Basilisk run, a starter that commands nothing
    is a mismatch (exit status 1), and a trace of other ports is refused."""
    command = [*program_command(export_07 / "python" / "fsw_starter.py"), "replay"]
    data = export_07 / "tests" / "data"
    done = subprocess.run([*command, str(data / "replay_inputs.trace"), str(tmp_path / "out.trace"),  # noqa: S603
                           "--expect", str(data / "replay_expected.trace")], capture_output=True, text=True, timeout=600)
    assert done.returncode == 1 and "MISMATCH" in done.stdout and "not written at 10 steps" in done.stdout
    done = subprocess.run([*command, str(data / "replay_expected.trace"), str(tmp_path / "out.trace")],  # noqa: S603
                          capture_output=True, text=True, timeout=600)
    assert done.returncode == 1 and "recorded with other ports" in done.stderr


@pytest.mark.requires_c_toolchain
def test_the_cpp_starter_builds_and_flies(export_07, tmp_path):
    """With FSW_BUILD_CPP the class in cpp/ builds; its torque reaches the
    wheels, and an exception it throws stops the run with its text."""
    source = tmp_path / "src"
    for path in export_07.rglob("*"):
        if path.is_file():
            (source / path.relative_to(export_07)).parent.mkdir(parents=True, exist_ok=True)
            (source / path.relative_to(export_07)).write_bytes(path.read_bytes())
    starter = source / "cpp" / "fsw_starter.cpp"
    text = starter.read_text().replace("    void step(double /*time_s*/) override\n    {\n", "\n".join([
        "    void step(double time_s) override", "    {",
        "        if (time_s > 60.5) throw std::runtime_error(\"sixty seconds are enough\");",
        f"        fsw::outputs.{_TORQUE}.motorTorque[0] = 0.002;",
        f"        fsw::outputsWritten.{_TORQUE} = 1;", ""]))
    starter.write_text(text.replace('#include "fsw_starter.hpp"', '#include <stdexcept>\n#include "fsw_starter.hpp"'))
    build = tmp_path / "build"
    for args in (["-S", str(source), "-B", str(build), "-DFSW_BUILD_CPP=ON"],
                 ["--build", str(build), "--config", "Release", "--target", "fsw_cpp_host"]):
        done = subprocess.run(["cmake", *args], capture_output=True, text=True, timeout=1800)  # noqa: S603,S607
        assert done.returncode == 0, done.stdout + done.stderr
    program = next(p for p in build.rglob("fsw_cpp_host*") if p.is_file() and p.suffix in ("", ".exe"))
    result, report = run_sil(_template_07(1), "sat-1", SilOptions(str(program)))
    assert report.completed and report.fsw_name == "C++ starter"
    speeds = result.series["sat-1.rw_speeds"].data
    assert abs(speeds[-1, 0]) > 100.0 * np.max(np.abs(speeds[-1, 1:]))
    with pytest.raises(SilError, match="sixty seconds are enough"):
        run_sil(_template_07(2), "sat-1", SilOptions(str(program)))


def test_a_spacecraft_name_cannot_put_code_into_the_python_files(tmp_path):
    """A name that closes a string or starts a line stays inside a comment
    (security analysis S-14)."""
    from spacemissionstudio.fsw_export import starters
    from spacemissionstudio.fsw_export.records import export_flight_software

    folder = tmp_path / "export"
    export_flight_software(_template_07(2), "sat-1", folder, steps=2)
    capture = FswCapture.from_json((folder / "capture.json").read_text())
    capture.spacecraft = capture.scenario_name = '"""\nraise SystemExit(1)\n"""'
    for path, text in starters.starter_files(capture, "/* licence */").items():
        assert "\nraise SystemExit(1)" not in text, path
        if path.endswith(".py"):
            assert not [n for n in ast.parse(text).body if isinstance(n, ast.Raise)], path


# ------------------------------------------------------------------- SW-18


def test_icd_json_places_every_field_of_every_port(export_07):
    """Each field's offset, type and count read the recorded payload to
    the values the capture decodes, and carry the header's unit."""
    icd = json.loads((export_07 / "icd.json").read_text(encoding="utf-8"))
    capture = FswCapture.from_json((export_07 / "capture.json").read_text())
    assert icd["format"] == "sms-fsw-icd/1" and icd["rate_ns"] == capture.rate_ns
    assert icd["config_digest"] == capture.config_digest
    names = {group: [p["name"] for p in ports] for group, ports in icd["ports"].items()}
    assert names == {group: [p.name for p in getattr(capture, group)] for group in ("inputs", "outputs", "telemetry")}
    port = icd["ports"]["inputs"][0]
    mtype = icd["message_types"][port["message_type"]]
    data = bytes.fromhex(capture.input_trace[3][port["name"]])
    expected = decode(capture.message_types[port["message_type"]].layout, data)
    for field in mtype["fields"]:
        found = np.frombuffer(data, field["type"], field["count"], field["offset_bytes"]).tolist()
        assert (found if field["shape"] else found[0]) == expected[field["name"]]
    assert {f["name"]: f["unit"] for f in mtype["fields"]}["omega_BN_B"] == "r/s"
    assert {m["name"] for m in icd["modules"]} == {m.name for m in capture.modules}


def _read_packet(xtce: ET.Element, packet: bytes) -> dict:
    """The parameters of ``packet`` by the XTCE file alone: the header's
    container, then the one whose restriction fits its APID."""
    types = {}
    for element in xtce.iter():
        if element.tag in (f"{_XTCE}IntegerParameterType", f"{_XTCE}FloatParameterType"):
            types[element.get("name")] = (element.tag.endswith("FloatParameterType"), element.get("signed") == "true",
                                          int(element.get("sizeInBits")))
    type_of = {p.get("name"): types[p.get("parameterTypeRef")] for p in xtce.iter(f"{_XTCE}Parameter")}
    containers = {c.get("name"): c for c in xtce.iter(f"{_XTCE}SequenceContainer")}
    bits, at, values = int.from_bytes(packet, "big"), 0, {}

    def read(container):
        nonlocal at
        for entry in container.iter(f"{_XTCE}ParameterRefEntry"):
            name = entry.get("parameterRef")
            is_float, signed, size = type_of[name]
            raw = (bits >> (8 * len(packet) - at - size)) & ((1 << size) - 1)
            at += size
            if is_float:
                values[name] = float(np.frombuffer(raw.to_bytes(size // 8, "big"), f">f{size // 8}")[0])
            else:
                values[name] = raw - (1 << size) if signed and raw >> (size - 1) else raw

    read(containers["CCSDSPacket"])
    fits = [c for c in containers.values() if (rule := c.find(f".//{_XTCE}Comparison")) is not None
            and int(rule.get("value")) == values["CCSDS_APID"]]
    assert len(fits) == 1
    read(fits[0])
    assert at == 8 * len(packet) and values["CCSDS_DATA_LENGTH"] == len(packet) - 7
    return {"container": fits[0].get("name"), **values}


def test_the_xtce_file_reads_every_ports_packet(export_07):
    """Every port has one container and one identifier. A packet of the
    recorded payload, read by the XTCE file alone, gives its time, its
    written flag and its values."""
    xtce = ET.parse(export_07 / "icd.xtce.xml").getroot()  # noqa: S314 (written by the export above)
    capture = FswCapture.from_json((export_07 / "capture.json").read_text())
    found = packets(capture)
    assert [p.apid for p in found] == list(range(FIRST_APID, FIRST_APID + len(found)))
    packet = next(p for p in found if p.port.message_type == "NavAtt")
    data = bytes.fromhex(capture.input_trace[4][packet.port.name])
    expected = decode(capture.message_types["NavAtt"].layout, data)
    values = _read_packet(xtce, packet.encode(capture.times_ns[4], data, count=4))
    assert values["container"] == packet.port.name and values["SIMULATION_TIME"] == capture.times_ns[4]
    assert values["CCSDS_SEQUENCE_COUNT"] == 4 and values[f"{packet.port.name}__written"] == 1
    assert [values[f"{packet.port.name}__sigma_BN_{i}"] for i in range(3)] == expected["sigma_BN"]
    assert values[f"{packet.port.name}__timeTag"] == expected["timeTag"]
    for other in found:
        blank = _read_packet(xtce, other.encode(0, None, count=0))
        assert blank["container"] == other.port.name and blank[f"{other.port.name}__written"] == 0
        assert all(v == 0 or math.isfinite(v) for k, v in blank.items() if k != "container")
    units = {u.text for u in xtce.iter(f"{_XTCE}Unit")}
    assert {"ns", "Nm", "r/s"} <= units


def test_a_runs_packets_reach_ground_software_on_this_computer(export_07, tmp_path, monkeypatch, capsys):
    """``--telemetry-port`` (slice SW-21): the packets that arrive, read by
    the XTCE file alone, hold the recorded inputs and commands of their
    step, one set per 10 s of simulation time, with the guard on. Without a
    receiver, and without the option, the results are the same."""
    monkeypatch.setitem(network._guard, "active", True)
    network._register()
    program = _starter(export_07, tmp_path / "mine", f'outputs["{_TORQUE}"].motorTorque = [0.002]')
    scenario_file, report_file, record = tmp_path / "s.json", tmp_path / "sil.json", tmp_path / "run"
    _template_07(2).save(scenario_file)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
        receiver.bind(("127.0.0.1", 0))
        receiver.settimeout(5.0)
        port = receiver.getsockname()[1]
        assert cli.main(["sil", str(scenario_file), "--spacecraft", "sat-1", "--binary", str(program),
                         "--telemetry-port", str(port), "--telemetry-interval", "10", "--report", str(report_file),
                         "--trace-dir", str(record)]) == 0
        link = json.loads(report_file.read_text())["telemetry_link"]
        assert (link["address"], link["interval_s"], link["not_sent"]) == (f"127.0.0.1:{port}", 10.0, 0)
        assert f"{link['packets']} telemetry packets sent" in capsys.readouterr().out
        received = [receiver.recv(65535) for _ in range(link["packets"])]
    xtce = ET.parse(export_07 / "icd.xtce.xml").getroot()  # noqa: S314 (written by the export above)
    capture = FswCapture.from_json((export_07 / "capture.json").read_text())
    assert len(received) == 13 * len(packets(capture))  # 0, 10, ... 120 s
    navigation = next(k for k, p in enumerate(capture.inputs) if p.message_type == "NavAtt")
    _, _, inputs = read_trace(record / "inputs.trace")
    steps = dict(inputs[1:])  # after the reset
    layout = capture.message_types["NavAtt"].layout
    name, times = capture.inputs[navigation].name, []
    for data in received:
        values = _read_packet(xtce, data)
        if values["container"] == name:
            times.append(values["SIMULATION_TIME"])
            sigma = decode(layout, steps[times[-1]][navigation])["sigma_BN"]
            assert [values[f"{name}__sigma_BN_{i}"] for i in range(3)] == sigma
        elif values["container"] == _TORQUE:
            assert values[f"{_TORQUE}__written"] == 1 and values[f"{_TORQUE}__motorTorque_0"] == 0.002
    assert times == [k * 10 * 10**9 for k in range(13)]
    with_link, _ = run_sil(_template_07(2), "sat-1", SilOptions(str(program), telemetry=TelemetryLink(port, 0.0)))
    without, report = run_sil(_template_07(2), "sat-1", SilOptions(str(program)))
    assert "telemetry_link" not in json.loads(report.to_json())
    for series, data in without.series.items():
        assert np.array_equal(data.data, with_link.series[series].data, equal_nan=True), series


def test_each_program_of_a_run_has_a_port_of_its_own():
    """Their packets have the same identifiers, so the ports tell them apart."""
    link = TelemetryLink(65534, 2.0)
    assert link.of_spacecraft(1) == TelemetryLink(65535, 2.0)
    with pytest.raises(SilError, match="choose a lower port"):
        link.of_spacecraft(2)
    with pytest.raises(ValueError, match="out of range"):
        TelemetryLink(0)


def test_a_python_file_starts_with_the_apps_own_python(tmp_path):
    """A .py program is started with this Python, any other as it is."""
    assert program_command(tmp_path / "fsw.py") == [sys.executable, "-u", "-B", str(tmp_path / "fsw.py")]
    assert program_command(tmp_path / "fsw_host") == [str(tmp_path / "fsw_host")]
