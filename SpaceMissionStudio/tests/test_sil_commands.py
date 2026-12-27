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

"""Commands to the flight software of a SIL run and events back (FSW review
slice SW-19, SIL contract version 3): the frames, the checks before the
run, and the C adapter, the C++ and the Python starter taking the same
commands at the same steps, in the loop and in the replay of the record."""

import json
import struct
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from spacemissionstudio.fsw_export.model import FswCapture
from spacemissionstudio.schema import ScenarioValidationError, load_scenario
from spacemissionstudio.schema.firmware import FirmwareConfig, SilCommand, SilSetup
from spacemissionstudio.sil import contract as c
from spacemissionstudio.sil.commands import CommandPlan, message_rows, report_lines
from spacemissionstudio.sil.contract import CommandSpec, ContractError, Hello, SilError

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
_TORQUE = "rwMotorTorque_rwMotorTorqueOutMsg"


def _scenario(*commands: SilCommand):
    scenario = load_scenario(next(_TEMPLATES.glob("07_*.json")))
    scenario.sim_settings.duration_days = 1.0 / 1440.0  # [day] one minute
    scenario.firmware = FirmwareConfig(sil=[SilSetup("sat-1", commands=list(commands))]) if commands else None
    return scenario


# -------------------------------------------------------------- the frames


def test_a_version_3_hello_carries_the_commands():
    """The commands come back with their number of values; an earlier
    version has no place for them and says so."""
    hello = Hello("a" * 32, "mine", c.UNKNOWN_DIGEST, 10, version=c.COMMAND_VERSION,
                  commands=[CommandSpec("set_mode", 1, "the pointing mode"), CommandSpec("safe", 0)])
    data = c.encode_hello(hello)
    assert c.decode_hello(data, c.COMMAND_VERSION) == hello
    with pytest.raises(ContractError, match="truncated"):
        c.decode_hello(data[:-1], c.COMMAND_VERSION)
    hello.version = c.CONTRACT_VERSION
    with pytest.raises(ContractError, match="version 3"):
        c.encode_hello(hello)


def test_command_acknowledgement_and_event_payloads():
    """Each payload reads back; a wrong size, status or severity is refused."""
    assert c.decode_command(c.encode_command("gain", [1.5, -2.0])) == ("gain", [1.5, -2.0])
    assert c.decode_command_ack(c.encode_command_ack(False, "too large")) == (False, "too large")
    assert c.decode_command_ack(c.encode_command_ack(True)) == (True, "")
    event = c.decode_event(2_500_000_000, c.encode_event("warning", "mode", "now 2"))
    assert event == c.Event(2.5, "warning", "mode", "now 2")
    for decode, data in ((c.decode_command, b"\x01a\x02" + bytes(8)), (c.decode_command, b"\x01a\x00zz"),
                         (c.decode_command_ack, b""), (c.decode_command_ack, b"\x07"),
                         (lambda payload: c.decode_event(0, payload), b"\x09\x01a")):
        with pytest.raises(ContractError):
            decode(data)
    with pytest.raises(ContractError, match="at most 16"):
        c.encode_command("many", [0.0] * 17)


def test_an_event_in_a_version_1_session_is_refused():
    """The new frame types belong to version 3 only."""
    frame = c.encode_frame(c.Frame(c.FrameType.EVENT, 1, 0, b"", c.CONTRACT_VERSION))
    with pytest.raises(ContractError, match="EVENT needs SIL contract version 3"):
        c.decode_header(frame[:c.HEADER_SIZE])


# ------------------------------------------------- the scenario and the plan


@pytest.mark.parametrize("command, message", [
    (SilCommand(-1.0, "a"), "inside the scenario"), (SilCommand(61.0, "a"), "inside the scenario"),
    (SilCommand(1.0, "2x"), "starting with a letter"), (SilCommand(1.0, "a b"), "starting with a letter"),
    (SilCommand(1.0, "a", [float("nan")]), "finite numbers"), (SilCommand(1.0, "a", [0.0] * 17), "at most 16")])
def test_a_command_that_cannot_be_sent_is_refused_with_the_scenario(command, message):
    """Outside the run, a name no program can declare, or bad numbers."""
    with pytest.raises(ScenarioValidationError, match=message):
        _scenario(command).validate()


def test_commands_are_saved_only_when_there_are_some(tmp_path):
    """A command comes back from the file; its empty list of numbers, and
    an entry's empty list of commands, are not written."""
    scenario = _scenario(SilCommand(10.0, "set_mode", [2.0]), SilCommand(20.0, "safe"))
    scenario.save(tmp_path / "s.json")
    entry = json.loads((tmp_path / "s.json").read_text())["firmware"]["sil"][0]
    assert entry["commands"] == [{"time_s": 10.0, "name": "set_mode", "arguments": [2.0]},
                                 {"time_s": 20.0, "name": "safe"}]
    assert load_scenario(tmp_path / "s.json").firmware == scenario.firmware


def _hello(version=c.COMMAND_VERSION, digest=c.UNKNOWN_DIGEST, commands=()):
    return Hello("a" * 32, "mine", digest, 10, version=version, commands=list(commands))


def test_the_plan_checks_the_commands_against_the_program_before_the_run():
    """An unknown command, a wrong number of values and a program without
    commands stop the run; for an export's own program the commands are
    left out with a warning."""
    commands = [SilCommand(5.0, "gain", [1.0])]
    assert CommandPlan(commands).check(_hello(commands=[CommandSpec("gain", 1)])) is None
    with pytest.raises(SilError, match="does not take the command gain .*it takes mode"):
        CommandPlan(commands).check(_hello(commands=[CommandSpec("mode", 1)]))
    with pytest.raises(SilError, match=r"takes 3 number\(s\), the scenario gives 1"):
        CommandPlan(commands).check(_hello(commands=[CommandSpec("gain", 3)]))
    with pytest.raises(SilError, match="the program takes none"):
        CommandPlan(commands).check(_hello(c.CONTRACT_VERSION))
    plan = CommandPlan(commands)
    assert "1 command(s) of the scenario not sent" in plan.check(_hello(c.CONTRACT_VERSION, "1" * 64))
    assert not plan.waiting
    assert CommandPlan().check(_hello(c.CONTRACT_VERSION)) is None


def test_the_plan_sends_each_command_before_the_first_step_at_or_after_its_time(tmp_path):
    """In the order of time, equal times in the scenario's order."""
    sent = []

    def command(time_ns, name, arguments):
        sent.append((time_ns, name, arguments))
        return name != "b", "no" if name == "b" else ""

    plan = CommandPlan([SilCommand(2.0, "b", [1.0]), SilCommand(0.5, "a"), SilCommand(2.0, "c")])
    for step in range(4):
        plan.send(SimpleNamespace(command=command), step * 1_000_000_000)
    assert sent == [(1_000_000_000, "a", []), (2_000_000_000, "b", [1.0]), (2_000_000_000, "c", [])]
    assert [row["accepted"] for row in plan.rows] == [True, False, True]
    plan.write(tmp_path)
    assert (tmp_path / "commands.txt").read_text() == "1000000000 a 0\n2000000000 b 1 1\n2000000000 c 0\n"
    events = [{"time_s": 2.0, "severity": "info", "name": "x", "text": "y"}]
    assert message_rows(plan.rows, events, 0)[1:] == [
        ("2", "Command", "b", "1", "Refused: no"), ("2", "Command", "c", "", "Taken"), ("2", "Event, info", "x", "", "y")]
    lines = report_lines(plan.rows, [{"time_s": 2.0, "severity": "info", "name": "x", "text": ""}], 3)
    assert "  command at 2 s: b 1 REFUSED: no" in lines and lines[-2:] == ["  event at 2 s: info x", "  ... and 3 more event(s)"]


# ----------------------------------------------------------------- in the loop


_PYTHON = f'''
import fsw_ports
import sms_sil


class FlightSoftware:
    COMMANDS = {{"torque": 1, "safe": 0}}

    def reset(self, inputs, time_s):
        self.torque = 0.0
        sms_sil.event("info", "reset")

    def step(self, inputs, outputs, time_s):
        outputs["{_TORQUE}"].motorTorque = [self.torque]
        if time_s == 30.0:
            sms_sil.event("warning", "half", "half the run")

    def command(self, name, arguments, time_s):
        if name == "torque" and abs(arguments[0]) > 0.01:
            return "over the limit"
        self.torque = arguments[0] if name == "torque" else 0.0
        sms_sil.event("info", "torque_set", f"{{self.torque:g}} at {{time_s:g}}")


if __name__ == "__main__":
    sms_sil.main(FlightSoftware, fsw_ports, name="mine")
'''
_C_STEP = f'''
static double torque = 0.0;
static const FswCommand commandList[] = {{{{"torque", 1, "first wheel [Nm]"}}, {{"safe", 0, NULL}}}};

static int onCommand(uint64_t timeNs, const char *name, const double *arguments, uint32_t count, char *reply,
                     size_t replySize)
{{
    char text[64];
    (void)count;
    if (strcmp(name, "torque") == 0 && (arguments[0] > 0.01 || arguments[0] < -0.01)) {{
        snprintf(reply, replySize, "over the limit");
        return 1;
    }}
    torque = strcmp(name, "torque") == 0 ? arguments[0] : 0.0;
    snprintf(text, sizeof text, "%g at %g", torque, (double)timeNs / 1e9);
    fsw_event(FSW_EVENT_INFO, "torque_set", text);
    return 0;
}}

void fsw_init(void)
{{
    fsw_adapter_clear();
    fsw_set_commands(commandList, 2, onCommand);
}}

void fsw_reset(uint64_t timeNs)
{{
    (void)timeNs;
    torque = 0.0;
    fsw_event(FSW_EVENT_INFO, "reset", NULL);
}}

void fsw_step(uint64_t timeNs)
{{
    fsw_adapter_outputs.{_TORQUE}.motorTorque[0] = torque;
    fsw_adapter_outputs_written.{_TORQUE} = 1;
    if (timeNs == 30000000000ULL) {{
        fsw_event(FSW_EVENT_WARNING, "half", "half the run");
    }}
}}
'''
_CPP = f'''#include "fsw_starter.hpp"

const char fsw_spacecraft_name[] = "C++ starter";
const uint64_t fsw_rate_ns = 1000000000ULL; // [ns]

class FlightSoftware : public fsw::FlightSoftware {{
public:
    FlightSoftware() {{ fsw::setCommands({{{{"torque", 1, "first wheel [Nm]"}}, {{"safe", 0, nullptr}}}}); }}
    void reset(double) override {{ fsw_event(FSW_EVENT_INFO, "reset", nullptr); }}
    void step(double time_s) override
    {{
        fsw::outputs.{_TORQUE}.motorTorque[0] = torque;
        fsw::outputsWritten.{_TORQUE} = 1;
        if (time_s == 30.0) fsw_event(FSW_EVENT_WARNING, "half", "half the run");
    }}
    std::string command(const std::string &name, const std::vector<double> &arguments, double time_s) override
    {{
        char text[64];
        if (name == "torque" && (arguments[0] > 0.01 || arguments[0] < -0.01)) return "over the limit";
        torque = name == "torque" ? arguments[0] : 0.0;
        std::snprintf(text, sizeof text, "%g at %g", torque, time_s);
        fsw_event(FSW_EVENT_INFO, "torque_set", text);
        return "";
    }}

private:
    double torque = 0.0;
}};

FSW_FLIGHT_SOFTWARE(FlightSoftware)
'''


@pytest.fixture(scope="module")
def export_07(tmp_path_factory):
    """Template 07's export whose three starters take the same commands."""
    from spacemissionstudio.fsw_export.records import export_flight_software

    folder = tmp_path_factory.mktemp("commands") / "export"
    export_flight_software(_scenario(), "sat-1", folder, steps=5)
    (folder / "python" / "fsw_starter.py").write_text(_PYTHON)
    (folder / "cpp" / "fsw_starter.cpp").write_text(_CPP)
    adapter = (folder / "adapter" / "fsw_adapter.c").read_text()
    body = adapter.index("void fsw_init(void)")
    (folder / "adapter" / "fsw_adapter.c").write_text(
        adapter[:body].replace("#include <string.h>", "#include <stdio.h>\n#include <string.h>") + _C_STEP)
    return folder


@pytest.fixture(scope="module")
def built_07(export_07, tmp_path_factory):
    """The C adapter, the C++ starter and the export's own program, built."""
    build = tmp_path_factory.mktemp("commands_build")
    for args in (["-S", str(export_07), "-B", str(build), "-DFSW_BUILD_CPP=ON"],
                 ["--build", str(build), "--config", "Release", "-j", "4"]):
        done = subprocess.run(["cmake", *args], capture_output=True, text=True, timeout=1800)  # noqa: S603,S607
        assert done.returncode == 0, done.stdout + done.stderr
    return build


def _built(build: Path, name: str) -> str:
    return str(next(p for p in build.rglob(f"{name}*") if p.is_file() and p.suffix in ("", ".exe")))


_COMMANDS = (SilCommand(9.5, "torque", [0.002]), SilCommand(20.0, "torque", [5.0]), SilCommand(40.0, "safe"))


def _check_commanded_run(program: str, folder: Path) -> None:
    """The commands act at their steps, the refusal and the events are in
    the report and the test API, and the recorded run replays exactly."""
    from spacemissionstudio.sil.runner import SilOptions, run_sil
    from spacemissionstudio.sil.testing import SignalError, sil_run
    from spacemissionstudio.sil.trace import read_trace, replay_command

    scenario = _scenario(*_COMMANDS)
    result, report = run_sil(scenario, "sat-1", SilOptions(program, trace_dir=str(folder)))
    assert report.completed and report.contract_version == 3
    assert [(r["time_s"], r["name"], r["accepted"], r["text"]) for r in report.commands] == [
        (10.0, "torque", True, ""), (20.0, "torque", False, "over the limit"), (40.0, "safe", True, "")]
    assert [(e["time_s"], e["severity"], e["name"], e["text"]) for e in report.events] == [
        (0.0, "info", "reset", ""), (10.0, "info", "torque_set", "0.002 at 10"),
        (30.0, "warning", "half", "half the run"), (40.0, "info", "torque_set", "0 at 40")]
    capture = FswCapture.from_json((Path(folder).parent / "capture.json").read_text())
    index = [p.name for p in capture.outputs + capture.telemetry].index(_TORQUE)
    _, _, records = read_trace(folder / "outputs.trace")
    torque = {t // 1_000_000_000: struct.unpack_from("<d", payloads[index])[0] for t, payloads in records}
    assert [torque[t] for t in (9, 10, 39, 40)] == [0.0, 0.002, 0.002, 0.0]
    again = type(report).from_json(report.to_json())
    assert again.commands == report.commands and again.events == report.events
    run = sil_run(scenario, "sat-1", result, report)
    assert run.await_event("half", after_s=10.0, within_s=25.0) == 30.0
    run.assert_no_event(severity="error")
    with pytest.raises(SignalError, match="event warning half at t = 30 s: half the run"):
        run.assert_no_event(severity="warning")
    with pytest.raises(SignalError, match="no event half within 5 s"):
        run.await_event("half", within_s=5.0)
    command = replay_command(program, folder)
    assert command[-2] == "--commands"
    done = subprocess.run([*command, "--rtol", "0", "--atol", "0"], capture_output=True, text=True,  # noqa: S603
                          timeout=600)
    assert done.returncode == 0 and "all outputs match" in done.stdout, done.stdout + done.stderr
    assert "command at 20 s: torque refused: over the limit" in done.stdout
    assert "event warning half: half the run" in done.stdout


@pytest.fixture
def record_folder(export_07, tmp_path):
    """Where a run is recorded, beside the export's capture."""
    (tmp_path / "capture.json").write_bytes((export_07 / "capture.json").read_bytes())
    return tmp_path / "run"


@pytest.mark.requires_basilisk
def test_commands_and_events_with_the_python_starter(export_07, record_folder):
    """The Python class gets its commands and reports its events."""
    _check_commanded_run(str(export_07 / "python" / "fsw_starter.py"), record_folder)


@pytest.mark.requires_basilisk
@pytest.mark.requires_c_toolchain
@pytest.mark.parametrize("program", ["fsw_adapter_host", "fsw_cpp_host"])
def test_commands_and_events_in_c_and_cpp(built_07, record_folder, program):
    """The C adapter and the C++ class do the same, to the bit."""
    _check_commanded_run(_built(built_07, program), record_folder)


@pytest.mark.requires_basilisk
@pytest.mark.requires_c_toolchain
def test_the_exports_own_program_runs_without_the_commands(built_07):
    """fsw_host takes no commands and still speaks version 1: its run
    completes with zero residuals and a warning."""
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    _, report = run_sil(_scenario(*_COMMANDS), "sat-1", SilOptions(_built(built_07, "fsw_host")))
    assert report.completed and report.max_abs_error == 0.0 and report.contract_version == 1
    assert any("3 command(s) of the scenario not sent" in w for w in report.warnings)
    assert not report.commands and "commands" not in json.loads(report.to_json())


@pytest.mark.requires_basilisk
def test_a_command_the_program_does_not_take_stops_the_run_at_the_start(export_07):
    """The message names the command, its time and what there is."""
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    with pytest.raises(SilError, match=r"does not take the command mode \(at 5 s\); it takes safe, torque"):
        run_sil(_scenario(SilCommand(5.0, "mode", [1.0])), "sat-1",
                SilOptions(str(export_07 / "python" / "fsw_starter.py")))
