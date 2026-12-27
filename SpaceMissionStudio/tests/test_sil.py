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

"""Software-in-the-loop runs (SRS-F-19), with Basilisk and a C toolchain:
the exported flight software flying the spacecraft through the SIL
contract reproduces a normal run exactly (over a Unix socket and over
TCP, with same-step actuation, the momentum-dumping priming reset and a
model between the modules), the adapter template runs and is reported as
writing nothing, and every failure is loud: a program for another
spacecraft, a program that exits, a deadline nobody meets, frames the C
harness refuses, and the CLI."""

import copy
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import load_scenario

pytestmark = [pytest.mark.requires_basilisk, pytest.mark.requires_c_toolchain]

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
_UNIX = "tcp" if sys.platform == "win32" else "unix"


def _template(prefix, minutes):
    scenario = load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))
    scenario.sim_settings.duration_days = minutes / 1440.0  # [day]
    return scenario


def _program(build: Path, name: str) -> Path:
    return next(p for p in build.rglob(f"{name}*") if p.is_file() and p.suffix in ("", ".exe"))


def _export_and_build(scenario, spacecraft, folder: Path, edit=None) -> Path:
    from spacemissionstudio.fsw_export.records import export_flight_software

    export_flight_software(scenario, spacecraft, folder / "export", steps=10)
    if edit is not None:
        edit(folder / "export")
    build = folder / "build"
    for args in (["-S", str(folder / "export"), "-B", str(build), "-DCMAKE_BUILD_TYPE=Release"],
                 ["--build", str(build), "--config", "Release", "-j", "4"]):
        done = subprocess.run(["cmake", *args], capture_output=True, text=True, timeout=1800)  # noqa: S603,S607
        assert done.returncode == 0, done.stdout + done.stderr
    return build


@pytest.fixture(scope="module")
def built_07(tmp_path_factory):
    folder = tmp_path_factory.mktemp("sil07")
    return _export_and_build(_template("07", 2), "sat-1", folder)


@pytest.mark.parametrize("prefix, transport", [("06", "tcp"), ("12", _UNIX), ("13", "tcp"), ("06", "pipe")])
def test_the_exported_flight_software_in_the_loop_reproduces_the_simulation_exactly(tmp_path, prefix, transport):
    """06 (the command is applied by a model right after the modules, in
    the same step), 12 (momentum dumping: the priming re-Reset) and 13
    (torque rods: models between the modules): flown by the exported
    fsw_host, every residual is zero and every result series equals the
    normal run's, bit for bit. 06 also over the pipe link (slice FIL-06)."""
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    scenario = _template(prefix, 5)
    build = _export_and_build(scenario, "sat-1", tmp_path)
    normal = SimulationService(copy.deepcopy(scenario)).run()
    result, report = run_sil(scenario, "sat-1", SilOptions(str(_program(build, "fsw_host")), transport=transport))
    assert report.completed and report.address_kind == transport and report.dropped_steps == 0
    assert report.steps == round(5 * 60 / scenario.sim_settings.dynamics_task_rate_s) + 1
    assert report.max_abs_error == 0.0 and report.signals_missing == 0
    assert report.fsw_config_digest == report.scenario_config_digest and not report.warnings
    assert set(result.series) == set(normal.series)
    for name, series in normal.series.items():
        assert np.array_equal(series.data, result.series[name].data, equal_nan=True), name


def test_a_spacecrafts_own_chain_flies_in_the_loop_exactly_and_modes_are_refused(tmp_path):
    """SW-22: the modules a user adds are part of the exported program and
    of the comparison; further pointing modes have no C code, so the run
    says so before it starts."""
    from spacemissionstudio.schema import flight_software as fs
    from spacemissionstudio.sil.runner import SilError, SilOptions, run_sil

    scenario = _template("07", 3)
    craft = scenario.spacecraft[0]
    craft.flight_software = fs.FlightSoftwareConfig(chain=[
        fs.FswModuleConfig("mrpSteering"), fs.FswModuleConfig("rateServoFullNonlinear"),
        fs.FswModuleConfig("lowPassFilterTorqueCommand", {"wc": 0.5})])
    program = str(_program(_export_and_build(scenario, craft.name, tmp_path), "fsw_host"))
    _result, report = run_sil(scenario, craft.name, SilOptions(program))
    assert report.completed and report.max_abs_error == 0.0 and report.signals_missing == 0 and not report.warnings
    craft.flight_software.modes = [fs.FswModeConfig("safe", "sunSafePoint")]
    craft.flight_software.transitions = [fs.ModeTransitionConfig("any", "safe", "time_s", "above", 60.0)]
    with pytest.raises(SilError, match="further pointing modes"):
        run_sil(scenario, craft.name, SilOptions(program))


def test_the_adapter_template_runs_and_is_reported_as_writing_nothing(built_07):
    """As generated, the adapter answers every step without commands: the
    run completes, the wheels get no motor torque, and every signal is
    listed as never written; the report names it as not exported."""
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    result, report = run_sil(_template("07", 2), "sat-1", SilOptions(str(_program(built_07, "fsw_adapter_host"))))
    assert report.completed and report.fsw_name == "adapter template"
    assert report.signals_missing == len(report.signals) > 0
    assert any("not exported from SpaceMissionStudio" in w for w in report.warnings)
    # No motor torque: the wheels only follow the body's motion (about 1e-5 rad/s here), while the
    # simulation's own modules asked for torques that would have spun them up by far more.
    assert np.max(np.abs(result.series["sat-1.rw_speeds"].data)) < 1e-3  # [rad/s]
    torque = next(s for s in report.signals if s.name == "rwMotorTorque_rwMotorTorqueOutMsg.motorTorque[0]")
    assert torque.max_abs_reference > 1e-3  # [N*m]


def test_a_program_for_another_spacecraft_or_that_exits_fails_loudly(built_07, tmp_path):
    """07's flight software against 13's spacecraft: refused at HELLO,
    naming the step and ports that differ, and the program says why it was
    refused. A program that exits at once fails with its exit status."""
    from spacemissionstudio.sil.runner import SilOptions, SilRunError, run_sil
    from spacemissionstudio.sil.session import Timeouts

    with pytest.raises(SilRunError, match="does not match this spacecraft.*runs every 1 s") as refused:
        run_sil(_template("13", 1), "sat-1", SilOptions(str(_program(built_07, "fsw_host"))))
    assert "refused" in refused.value.report.log_tail
    if sys.platform == "win32":
        pytest.skip("needs a POSIX shell script")
    script = tmp_path / "exits.sh"
    script.write_text("#!/bin/sh\necho 'cannot open the star tracker' >&2\nexit 3\n")
    script.chmod(0o755)
    with pytest.raises(SilRunError, match="exited with status 3 \\(cannot open the star tracker\\)"):
        run_sil(_template("07", 1), "sat-1", SilOptions(str(script), timeouts=Timeouts(handshake_s=5.0)))


def test_an_error_in_a_module_reaches_the_simulation_and_stops_the_run(tmp_path):
    """An export whose mrpFeedback has its guidance input left unconnected
    (one line removed from fsw_connect()): the module's own Reset check
    calls _bskError; fsw_host sends it as ERROR before it exits, and the run
    stops naming it, the module's message in the program's output."""
    from spacemissionstudio.sil.runner import SilOptions, SilRunError, run_sil

    def disconnect_guidance(export: Path):
        config = export / "generated" / "fsw_config.c"
        lines = config.read_text().splitlines(keepends=True)
        kept = [line for line in lines if "Msg_C_subscribe(&fsw_modules.mrpFeedback.guidInMsg" not in line]
        assert len(kept) == len(lines) - 1
        config.write_text("".join(kept))

    scenario = _template("07", 1)
    build = _export_and_build(scenario, "sat-1", tmp_path, edit=disconnect_guidance)
    with pytest.raises(SilRunError, match="reported an error: Error: mrpFeedback.guidInMsg wasn't connected") as failed:
        run_sil(scenario, "sat-1", SilOptions(str(_program(build, "fsw_host"))))
    assert "BSK_ERROR: Error: mrpFeedback.guidInMsg wasn't connected" in failed.value.report.log_tail
    replay = subprocess.run([str(_program(build, "fsw_host")), "replay",  # noqa: S603
                             str(tmp_path / "export" / "tests" / "data" / "replay_inputs.trace"),
                             str(tmp_path / "out.trace")], capture_output=True, text=True, timeout=600)
    assert replay.returncode == 70 and "guidInMsg wasn't connected" in replay.stderr


def test_fsw_host_replay_refuses_options_it_cannot_honour(built_07, tmp_path):
    """``fsw_host replay`` with an option missing its value (``--expect``
    last), a tolerance that is not a number >= 0, or an input trace with no
    records exits 2 naming the problem, instead of skipping the comparison
    and reporting success; the recorded replay still matches."""
    host = _program(built_07, "fsw_host")
    data = built_07.parent / "export" / "tests" / "data"
    inputs, expected, out = data / "replay_inputs.trace", data / "replay_expected.trace", tmp_path / "out.trace"

    def replay(*extra):
        return subprocess.run([str(host), "replay", str(inputs), str(out), *extra],  # noqa: S603
                              capture_output=True, text=True, timeout=600)

    for extra, reason in ((["--expect"], "--expect needs a value"),
                          (["--expect", str(expected), "--rtol", "abc"], "--rtol abc is not a number >= 0"),
                          (["--atol", "-1"], "--atol -1 is not a number >= 0")):
        done = replay(*extra)
        assert done.returncode == 2 and reason in done.stderr, (extra, done.stdout, done.stderr)
    header = inputs.read_bytes()  # magic, kind, port count, record count, then 20 bytes per port
    port_count = int.from_bytes(header[12:16], "little")
    empty = tmp_path / "empty.trace"
    empty.write_bytes(header[:16] + bytes(4) + header[20:20 + 20 * port_count])  # the same ports, no records
    done = subprocess.run([str(host), "replay", str(empty), str(out)], capture_output=True, text=True,  # noqa: S603
                          timeout=600)
    assert done.returncode == 2 and "has no reset record" in done.stderr, done.stderr
    done = replay("--expect", str(expected), "--rtol", "1e-9")
    assert done.returncode == 0 and "all outputs match" in done.stdout, done.stdout + done.stderr


def test_a_deadline_no_step_meets_drops_every_step(built_07):
    """With a 100 ns deadline every answer is late: each step counts as
    dropped, the commands stay as they were, and the run still completes."""
    from spacemissionstudio.sil.runner import SilOptions, run_sil
    from spacemissionstudio.sil.session import Timeouts

    _, report = run_sil(_template("07", 1), "sat-1",
                        SilOptions(str(_program(built_07, "fsw_host")), Timeouts(deadline_s=1e-7)))
    assert report.completed and report.dropped_steps == report.steps == 61
    assert report.late_replies == report.dropped_steps and len(report.first_dropped_times_s) == 20


def test_the_c_harness_refuses_frames_that_break_the_contract(built_07):
    """The C side (fsw_sil.c) answers a STEP before RESET, and a frame of
    another contract version, with ERROR and exit status 5."""
    import os
    import secrets
    import struct

    from spacemissionstudio.sil import contract as c
    from spacemissionstudio.sil.transport import Listener

    program = _program(built_07, "fsw_host")
    info = subprocess.run([str(program), "info"], capture_output=True, text=True, timeout=600)  # noqa: S603
    assert "inputs (2)" in info.stdout
    for frame, reason in ((c.encode_frame(c.Frame(c.FrameType.STEP, 1, 0, b"")), "STEP before RESET"),
                          (None, "version 2")):
        listener = Listener("tcp")
        token = secrets.token_hex(16)
        process = subprocess.Popen([str(program), "sil", listener.address], env={**os.environ, c.SESSION_VARIABLE: token},  # noqa: S603
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            transport = listener.accept(10.0)
            frame_in = transport.receive(c.HEADER_SIZE, 10.0)
            kind, _, length, _, _ = c.decode_header(frame_in)
            hello = c.decode_hello(transport.receive(length, 10.0))
            assert kind == c.FrameType.HELLO and hello.token == token and hello.name == "sat-1"
            transport.send(c.encode_frame(c.Frame(c.FrameType.HELLO_ACK, 0, 0)))
            if frame is None:
                frame = bytearray(c.encode_frame(c.Frame(c.FrameType.RESET, 1, 0, b"")))
                frame[4:6] = struct.pack("<H", 2)
            transport.send(bytes(frame))
            kind, _, length, _, _ = c.decode_header(transport.receive(c.HEADER_SIZE, 10.0))
            assert kind == c.FrameType.ERROR and reason in transport.receive(length, 10.0).decode()
            assert process.wait(timeout=10.0) == 5
        finally:
            process.kill()
            process.wait()
            listener.close()


def test_the_cli_runs_sil_writes_the_report_and_gates_on_the_error(built_07, tmp_path, capsys):
    """``sil`` prints the summary and writes the JSON report and residual
    CSV; with --max-error it exits 5 (its check did not pass, ICD-02) when an
    output was never written."""
    from spacemissionstudio import cli
    from spacemissionstudio.sil.report import SilReport

    scenario_path = tmp_path / "s.json"
    scenario = _template("07", 1)
    scenario.save(scenario_path)
    report_path = tmp_path / "sil.json"
    assert cli.main(["sil", str(scenario_path), "--spacecraft", "sat-1", "--binary", str(_program(built_07, "fsw_host")),
                     "--report", str(report_path), "--residuals-csv", str(tmp_path / "r.csv"), "--max-error",
                     "0"]) == 0
    out = capsys.readouterr().out
    assert "61 steps, 0 dropped" in out and "largest |residual| 0 " in out
    assert SilReport.from_json(report_path.read_text()).completed and (tmp_path / "r.csv").is_file()
    assert cli.main(["sil", str(scenario_path), "--spacecraft", "sat-1", "--binary",
                     str(_program(built_07, "fsw_adapter_host")), "--max-error", "1"]) == cli.EXIT_CHECK_FAILED
    assert "never written" in capsys.readouterr().err


def test_the_scenarios_requirement_criteria_judge_the_sil_run(built_07, tmp_path, capsys):
    """FSW review slice SW-11: the scenario's SIL criteria are judged on the
    run. The pointing error comes from the guidance message of the run
    flown (template 07: the built-in guidance's reference answer); the
    verdicts go into the summary and the report, and a criterion that fails
    gives exit status 5."""
    import json

    from spacemissionstudio import cli
    from spacemissionstudio.fil.sil_checks import series
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    scenario = _template("07", 1)
    program = str(_program(built_07, "fsw_host"))
    result, report = run_sil(scenario, "sat-1", SilOptions(program))
    assert not any("guidance" in name for name in result.series)  # the run's series stay a normal run's
    data = series(result, report, scenario, "sat-1")
    assert data["time_s"].size == 61 and set(data) >= {"pointing_error_deg", "rate_error_deg_s",
                                                       "wheel_speed_rad_s", "wheel_speed_fraction",
                                                       "wheel_momentum_Nms", "control_torque_Nm"}
    assert report.guidance["source"] == "reference" and "guidance" not in json.loads(report.to_json())
    sigma = report.guidance["sigma_BR"][-1]
    assert data["pointing_error_deg"][-1] == pytest.approx(np.degrees(4.0 * np.arctan(np.linalg.norm(sigma))))
    worst = float(np.max(data["pointing_error_deg"]))
    assert 0.0 < worst < 180.0 and np.all(data["wheel_speed_fraction"] < 1.0)

    def criteria(limit):
        return {"version": 1, "sil": [{"spacecraft": "sat-1", "requirement": "ATT-REQ-3", "criteria": [
            {"metric": "max", "signal": "pointing_error_deg", "comparator": "<=", "limit": limit, "unit": "deg"},
            {"metric": "max", "signal": "wheel_speed_fraction", "comparator": "<", "limit": 1.0}]}]}

    scenario_path, report_path = tmp_path / "s.json", tmp_path / "sil.json"
    for limit, status in ((worst * 1.01, 0), (worst * 0.5, cli.EXIT_CHECK_FAILED)):
        data = scenario.to_dict()
        data["firmware"] = criteria(limit)
        scenario_path.write_text(json.dumps(data))
        assert cli.main(["sil", str(scenario_path), "--spacecraft", "sat-1", "--binary", program,
                         "--report", str(report_path)]) == status
        out = capsys.readouterr()
        verdict = "PASSED" if status == 0 else "FAILED"
        assert f"requirement criteria (ATT-REQ-3): {verdict}" in out.out
        saved = json.loads(report_path.read_text())["criteria"]
        assert saved["verdict"] == verdict.lower() and len(saved["rows"]) == 2
        assert saved["rows"][0]["value"] == pytest.approx(worst, rel=1e-9)
    assert "FAIL: 1 requirement criteria did not pass" in out.err


def _with_faults(scenario, *faults):
    """``scenario`` with SIL boundary faults for sat-1 (slice SW-14)."""
    from spacemissionstudio.schema.firmware import FirmwareConfig, SilFault, SilSetup

    run = copy.deepcopy(scenario)
    run.firmware = FirmwareConfig(sil=[SilSetup("sat-1", faults=[SilFault(**f) for f in faults])])
    run.validate()
    return run


def test_boundary_faults_act_on_their_schedule_and_the_report_says_where(built_07):
    """FSW review slice SW-14: a bias on one input element changes the
    program's answers only from its start; dropped steps are not sent and
    the plant keeps the last commands; a stuck command changes the flight
    while the program and the modules still agree; noise repeats with its
    seed. The report lists each fault and the steps it acted."""
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    scenario = _template("07", 1)
    options = SilOptions(str(_program(built_07, "fsw_host")))
    clean, clean_report = run_sil(scenario, "sat-1", options)
    assert clean_report.max_abs_error == 0.0 and not clean_report.faults

    biased = _with_faults(scenario, {"kind": "bias", "signal": "simpleNav_attOutMsg.omega_BN_B[0]", "value": 1e-3,
                                     "start_s": 30.0})
    _, report = run_sil(biased, "sat-1", options)
    assert report.max_abs_error > 0.0 and report.worst_signal.time_of_max_s >= 30.0
    assert report.faults[0]["steps_applied"] == 31 and "fault(s) at the boundary" in report.warnings[0]
    assert "fault bias simpleNav_attOutMsg.omega_BN_B[0] from 30 s to the end: acted at 31 steps" in \
        "\n".join(report.summary_lines())

    dropped = _with_faults(scenario, {"kind": "dropped_step", "start_s": 10.0, "end_s": 20.0})
    _, report = run_sil(dropped, "sat-1", options)
    assert report.faults[0]["steps_applied"] == 10 and report.steps == 51 and report.dropped_steps == 0

    stuck = _with_faults(scenario, {"kind": "stuck_command", "signal": "rwMotorTorque_rwMotorTorqueOutMsg",
                                    "start_s": 20.0})
    result, report = run_sil(stuck, "sat-1", options)
    assert report.max_abs_error == 0.0  # both sides read the same state: the command reached no plant
    speeds = result.series["sat-1.rw_speeds"].data
    assert not np.array_equal(speeds, clean.series["sat-1.rw_speeds"].data)

    noisy = _with_faults(scenario, {"kind": "noise", "signal": "simpleNav_attOutMsg.omega_BN_B",
                                    "value": 1e-3, "seed": 3})
    first, report = run_sil(noisy, "sat-1", options)
    again, _ = run_sil(noisy, "sat-1", options)
    assert report.max_abs_error > 0.0
    assert np.array_equal(first.series["sat-1.rw_speeds"].data, again.series["sat-1.rw_speeds"].data)


@pytest.mark.parametrize("fault", [
    {"kind": "frozen", "signal": "simpleNav_attOutMsg.omega_BN_B", "start_s": 5.0},
    {"kind": "delay", "signal": "simpleNav_attOutMsg", "steps": 3},
    {"kind": "dropped", "signal": "simpleNav_attOutMsg", "start_s": 50.0},
])
def test_frozen_delayed_and_dropped_inputs_change_the_answers(built_07, fault):
    """Each input fault reaches the program: its answers differ from the
    modules' once the fault acts, and the run completes."""
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    _, report = run_sil(_with_faults(_template("07", 1), fault), "sat-1", SilOptions(str(_program(built_07,
                                                                                                    "fsw_host"))))
    assert report.completed and report.faults[0]["steps_applied"] > 0
    assert report.max_abs_error > 0.0 or report.signals_missing


def test_a_fault_on_a_port_the_program_lacks_stops_before_the_start(built_07):
    """A fault that names no port of the run is refused with the ports
    there are, before the program starts."""
    from spacemissionstudio.sil.contract import SilError
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    faulty = _with_faults(_template("07", 1), {"kind": "frozen", "signal": "noSuchMsg.value"})
    with pytest.raises(SilError, match="no input port 'noSuchMsg'; the input ports are simpleNav_attOutMsg"):
        run_sil(faulty, "sat-1", SilOptions(str(_program(built_07, "fsw_host"))))


def test_the_test_api_runs_until_a_time_and_checks_signals(built_07):
    """FSW review slice SW-13: run_until stops at the time asked; the
    checks hold or fail with the time and value that broke them, and
    await_signal gives the first time a condition holds."""
    from spacemissionstudio.sil.testing import SignalError, run_until

    run = run_until(_template("07", 2), "sat-1", _program(built_07, "fsw_host"), until_s=30.0)
    assert run.report.steps == 31 and run.report.completed
    assert {"pointing_error_deg", "result:rw_speeds.wheel_0"} <= set(run.names())
    assert any(name.startswith("residual:") for name in run.names()) or not run.report.residuals
    t, error = run.signal("pointing_error_deg")
    run.assert_signal("pointing_error_deg", "<=", float(error.max()))
    run.assert_signal("pointing_error_deg", ">=", float(error[-1]), mode="final")
    with pytest.raises(SignalError, match=r"first broken at t = "):
        run.assert_signal("pointing_error_deg", "<", float(error.max()) * 0.5)
    level = float(error[10])
    first = run.await_signal("pointing_error_deg", "<=" if error[-1] < error[0] else ">=", level)
    assert t[0] <= first <= t[10]
    with pytest.raises(SignalError, match="did not reach"):
        run.await_signal("pointing_error_deg", ">", 1e6, within_s=10.0)
    with pytest.raises(SignalError, match="no signal 'pointing_eror'"):
        run.signal("pointing_eror")


_TEST_FILE = """
def test_the_run_has_every_step(sil):
    assert sil.report.steps == 61


def test_the_error_stays_tiny(sil):
    sil.assert_signal("pointing_error_deg", "<", 1e-9)


def test_a_broken_test(sil):
    raise RuntimeError("broken on purpose")
"""


def test_sil_runs_test_files_and_writes_junit_and_a_summary(built_07, tmp_path, capsys):
    """``sil --tests`` calls each test function with the run; ``--junit``
    and ``--summary-md`` hold one case per function (passed, failed,
    error), and a test that does not pass gives exit status 5."""
    import xml.etree.ElementTree as ET

    from spacemissionstudio import cli

    scenario_path, tests = tmp_path / "s.json", tmp_path / "checks.py"
    _template("07", 1).save(scenario_path)
    tests.write_text(_TEST_FILE)
    status = cli.main(["sil", str(scenario_path), "--spacecraft", "sat-1", "--binary",
                       str(_program(built_07, "fsw_host")), "--tests", str(tests), "--junit", str(tmp_path / "j.xml"),
                       "--summary-md", str(tmp_path / "s.md")])
    out = capsys.readouterr()
    assert status == cli.EXIT_CHECK_FAILED and "FAIL: 2 test(s) of --tests did not pass" in out.err
    assert "test PASSED  checks::test_the_run_has_every_step" in out.out
    suite = ET.parse(tmp_path / "j.xml").getroot().find("testsuite")
    assert (suite.get("tests"), suite.get("failures"), suite.get("errors")) == ("3", "1", "1")
    outcomes = {case.get("name"): [child.tag for child in case] for case in suite.iter("testcase")}
    assert outcomes["test_the_run_has_every_step"] == []
    assert outcomes["test_the_error_stays_tiny"][0] == "failure"
    assert outcomes["test_a_broken_test"][0] == "error"
    summary = (tmp_path / "s.md").read_text()
    assert summary.startswith("## SIL run of sat-1: FAILED") and "1 passed, 1 failed, 1 errors" in summary


def test_the_report_records_the_tool_the_scenario_and_the_run(built_07, tmp_path):
    """Transparency audit, Phase 2g: a SIL report gave the program's digests
    but not the tool's version, the scenario or the time. It now carries
    the scenario's record and the run's own: its integrator, seeds and data
    files."""
    import json

    from spacemissionstudio import __version__, cli, output_provenance

    scenario_path = tmp_path / "s.json"
    scenario = _template("07", 1)
    scenario.save(scenario_path)
    report_path = tmp_path / "sil.json"
    assert cli.main(["sil", str(scenario_path), "--spacecraft", "sat-1", "--binary", str(_program(built_07, "fsw_host")),
                     "--report", str(report_path)]) == 0
    provenance = json.loads(report_path.read_text())["provenance"]
    assert provenance["spacemissionstudio_version"] == __version__
    assert provenance["scenario_sha256"] == output_provenance.scenario_sha256(load_scenario(scenario_path))
    assert provenance["created_utc"]
    run = provenance["run"]
    assert run["integrator"] and run["rng_seeds"] and "spice:naif0012.tls" in run["data_files"]


@pytest.mark.requires_gui
def test_the_gui_worker_reports_the_comparison_then_the_result(built_07, qapp):
    """RunWorker with a SIL request: sil_report (the comparison) before
    finished_ok (the normal results); a refused program gives sil_report
    with the reason, then failed."""
    from spacemissionstudio.gui.run_worker import RunWorker
    from spacemissionstudio.sil.runner import SilOptions

    events = []
    worker = RunWorker(_template("07", 1), sil=("sat-1", SilOptions(str(_program(built_07, "fsw_host")))))
    worker.sil_report.connect(lambda report, failure: events.append(("report", report.steps, failure)))
    worker.finished_ok.connect(lambda result, summary: events.append(("finished", len(result.series) > 0)))
    worker.failed.connect(lambda message: events.append(("failed", message)))
    worker.run()  # on this thread: the signals are delivered at once
    assert events == [("report", 61, ""), ("finished", True)]
    events.clear()
    worker = RunWorker(_template("13", 1), sil=("sat-1", SilOptions(str(_program(built_07, "fsw_host")))))
    worker.sil_report.connect(lambda report, failure: events.append(("report", failure)))
    worker.failed.connect(lambda message: events.append(("failed", message)))
    worker.run()
    assert [e[0] for e in events] == ["report", "failed"] and "does not match" in events[1][1]


def test_the_gui_worker_runs_the_users_test_file_on_the_run(built_07, qapp, tmp_path):
    """Slice SW-13, app part: the SIL form's test file runs on the
    finished run, and the report carries each function's verdict. A file
    that cannot load is one error, and the run still stands."""
    from spacemissionstudio.gui.run_worker import RunWorker
    from spacemissionstudio.sil.runner import SilOptions

    checks = tmp_path / "checks.py"
    checks.write_text("def test_every_step(sil):\n    sil.assert_signal('pointing_error_deg', '>=', 0.0)\n\n"
                      "def test_too_strict(sil):\n    sil.assert_signal('rate_error_deg_s', '<', -1.0)\n")
    broken = tmp_path / "broken.py"
    broken.write_text("this is not python\n")
    reports = []
    for files in ((str(checks),), (str(broken),)):
        worker = RunWorker(_template("07", 1), sil=("sat-1", SilOptions(str(_program(built_07, "fsw_host")),
                                                                         test_files=files)))
        worker.sil_report.connect(lambda report, failure: reports.append(report))
        worker.run()
    assert [(row["name"], row["verdict"]) for row in reports[0].checks] == [("test_every_step", "passed"),
                                                                             ("test_too_strict", "failed")]
    assert "rate_error_deg_s" in reports[0].checks[1]["message"] and reports[0].checks[0]["file"] == "checks"
    assert [row["verdict"] for row in reports[1].checks] == ["error"] and reports[1].completed
    assert "checks" not in reports[0].to_json()


def test_a_paced_run_follows_the_clock_and_says_how_it_kept_up(built_07, tmp_path, capsys):
    """Idea I42-23: --pace 30 holds a 60 s run to about 2 s on the host's
    clock, with the same answers. The report and the summary give the
    pace and the late steps. A pace of 0 is refused."""
    import time

    from spacemissionstudio import cli
    from spacemissionstudio.sil.report import SilReport

    scenario_path, report_path = tmp_path / "s.json", tmp_path / "sil.json"
    _template("07", 1).save(scenario_path)
    args = ["sil", str(scenario_path), "--spacecraft", "sat-1", "--binary", str(_program(built_07, "fsw_host"))]
    started = time.perf_counter()
    assert cli.main([*args, "--pace", "30", "--report", str(report_path)]) == 0
    assert time.perf_counter() - started >= 1.9  # 60 s of simulation at 30x
    report = SilReport.from_json(report_path.read_text())
    assert report.max_abs_error == 0.0 and report.pacing["factor"] == 30.0
    assert report.pacing["steps"] == report.steps
    assert "paced at 30x real time:" in capsys.readouterr().out
    with pytest.raises(SystemExit) as refused:
        cli.main([*args, "--pace", "0"])
    assert refused.value.code == 2


def test_a_link_that_cannot_be_opened_is_a_sil_error(tmp_path, monkeypatch):
    """Audit L23: the listener was created outside the run's error handling,
    so a socket that could not be opened escaped as a raw OSError."""
    from spacemissionstudio.sil import runner
    from spacemissionstudio.sil.runner import SilError, SilOptions, run_sil

    def no_socket(kind):
        raise OSError(98, "Address already in use")

    script = tmp_path / "fsw.sh"
    script.write_text("#!/bin/sh\nexit 0\n")
    script.chmod(0o755)
    monkeypatch.setattr(runner, "Listener", no_socket)
    with pytest.raises(SilError, match="could not open the link for the flight software"):
        run_sil(_template("07", 1), "sat-1", SilOptions(str(script)))


def _crash_at_30_s(export: Path):
    """fsw_step writes through a null pointer from t = 30 s on."""
    scheduler = export / "generated" / "fsw_scheduler.c"
    text = scheduler.read_text()
    head = "void fsw_step(uint64_t timeNs)\n{\n"
    assert head in text
    scheduler.write_text(text.replace(head, head + "    if (timeNs >= 30000000000ULL) {\n"
                                                   "        *(volatile int *)0 = 0;\n    }\n"))


def test_a_crash_names_the_signal_the_step_and_its_inputs_and_the_cli_keeps_the_report(tmp_path, capsys):
    """FSW-UX-08: a crash said "status -11" and nothing else, and the CLI
    wrote no report. It now names the signal (or Windows exception), the
    time and step of the failure and the inputs sent then, keeps the
    program's whole output, and the CLI writes the partial report and
    residual CSV it was asked for."""
    from spacemissionstudio import cli
    from spacemissionstudio.sil.report import SilReport
    from spacemissionstudio.sil.runner import SilOptions, SilRunError, run_sil

    scenario = _template("07", 1)
    build = _export_and_build(scenario, "sat-1", tmp_path, edit=_crash_at_30_s)
    program = _program(build, "fsw_host")
    crash = "access violation \\(0xC0000005\\)" if sys.platform == "win32" else "segmentation fault \\(SIGSEGV, signal 11\\)"
    with pytest.raises(SilRunError, match=f"{crash}.*at t = 30 s, step 31") as failed:
        run_sil(scenario, "sat-1", SilOptions(str(program)))
    failure, report = failed.value.failure, failed.value.report
    assert failure.phase == "step" and failure.step == 31 and failure.time_s == 30.0
    time_tag = next(row for row in failure.last_inputs if row[0] == "simpleNav_attOutMsg.timeTag")
    assert time_tag[1] == pytest.approx(30.0) and time_tag[2] == "s"  # the navigation input of that step
    assert Path(failure.log_path).is_file()
    assert not report.completed and report.steps == 30
    assert report.failure is failure and failure.message == str(failed.value)  # the GUI reads it from the report

    scenario_path, report_path, csv_path = tmp_path / "s.json", tmp_path / "sil.json", tmp_path / "r.csv"
    scenario.save(scenario_path)
    assert cli.main(["sil", str(scenario_path), "--spacecraft", "sat-1", "--binary", str(program),
                     "--report", str(report_path), "--residuals-csv", str(csv_path)]) == 1
    captured = capsys.readouterr()
    assert "inputs sent at step 31:" in captured.err and "simpleNav_attOutMsg.timeTag" in captured.err
    assert "the program's whole output: " in captured.err
    assert "did not complete" in captured.out and "(partial: the run did not complete)" in captured.out
    written = SilReport.from_json(report_path.read_text())
    assert not written.completed and written.steps == 30 and written.warnings[0].startswith("failed: ")
    assert len(csv_path.read_text().splitlines()) == 31  # the header and the 30 steps answered


def _debug_values(export: Path):
    """fsw_step sends two debug values each step: its time and a constant under a name to clean."""
    scheduler = export / "generated" / "fsw_scheduler.c"
    text = scheduler.read_text()
    head = "void fsw_step(uint64_t timeNs)\n{\n"
    assert head in text
    scheduler.write_text(text.replace(head, head + '    fsw_debug("step.time_s", (double)timeNs * 1e-9);\n'
                                                   '    fsw_debug("odd name!", 2.5);\n'))


def test_the_programs_debug_values_are_plotted_with_the_run_and_leave_the_answers_alone(tmp_path):
    """Slice SW-12: fsw_debug(name, value) in the flight software becomes
    a series of the run, stamped with the step's time. The answers, the
    residuals and the Program output are as without it."""
    from spacemissionstudio.plot_categories import categorize, plot_group
    from spacemissionstudio.sil.report import SilReport
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    scenario = _template("07", 1)
    build = _export_and_build(scenario, "sat-1", tmp_path, edit=_debug_values)
    _, report = run_sil(scenario, "sat-1", SilOptions(str(_program(build, "fsw_host"))))
    assert report.completed and report.max_abs_error == 0.0
    series = report.debug["series"]
    assert sorted(series) == ["odd_name_", "step.time_s"]
    assert len(series["step.time_s"]["values"]) == report.steps
    assert series["step.time_s"]["values"] == pytest.approx(series["step.time_s"]["time_s"])
    assert set(series["odd_name_"]["values"]) == {2.5}
    assert "SMSDBG" not in report.log_tail
    assert any("debug telemetry: 2 series (odd_name_, step.time_s)" in line for line in report.summary_lines())

    plotted = report.to_result_set().series["sat-1.sil_debug.step.time_s"]
    assert plotted.data[:, 0] == pytest.approx(plotted.time_s)
    display = categorize("sat-1.sil_debug.step.time_s", plotted)
    assert display.title == "Debug value step.time_s" and plot_group("sat-1.sil_debug.step.time_s", plotted) == \
        "Flight software"
    again = SilReport.from_json(report.to_json())
    assert again.debug["series"]["odd_name_"]["values"][0] == 2.5


@pytest.mark.skipif(sys.platform == "win32", reason="the wrapper is a shell script")
def test_debug_mode_runs_the_program_through_a_wrapper_and_says_how_to_attach(built_07, tmp_path, capsys):
    """FSW-UX-16: with a wrapper (``gdb --args``, ``valgrind``) the program
    is started through it, without time limits, and the run says so; debug
    mode without one gives the process id and an attach command; a deadline
    is refused in debug mode."""
    from spacemissionstudio import cli
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    marker = tmp_path / "wrapped"
    wrapper = tmp_path / "wrap.sh"
    wrapper.write_text(f'#!/bin/sh\necho "$@" > {marker}\nexec "$@"\n')
    wrapper.chmod(0o755)
    program = _program(built_07, "fsw_host")
    started = []
    _, report = run_sil(_template("07", 1), "sat-1", SilOptions(str(program), wrapper=[str(wrapper)]),
                        on_started=lambda pid, text: started.append((pid, text)))
    assert report.completed and report.max_abs_error == 0.0
    assert marker.read_text().split()[:2] == [str(program), "sil"]
    assert started[0][0] > 0 and f"runs through {wrapper} as process {started[0][0]}" in started[0][1]
    assert any(w.startswith("debug mode: no handshake or step time limit") for w in report.warnings)

    scenario_path = tmp_path / "s.json"
    _template("07", 1).save(scenario_path)
    base = ["sil", str(scenario_path), "--spacecraft", "sat-1", "--binary", str(program)]
    assert cli.main(base + ["--debug"]) == 0
    assert "debug mode: the flight software is process " in capsys.readouterr().out
    assert cli.main(base + ["--debug", "--deadline-ms", "5"]) == 2
    assert "--deadline-ms cannot be used in debug mode" in capsys.readouterr().err


@pytest.mark.requires_gui
def test_the_gui_worker_names_the_debug_process_on_the_progress_strip(built_07, qapp):
    """FSW-UX-16 (slice SW-07): in debug mode the run's phase says which
    process to attach a debugger to, for the whole run."""
    from spacemissionstudio.gui.run_worker import RunWorker
    from spacemissionstudio.sil.runner import SilOptions

    phases = []
    worker = RunWorker(_template("07", 1), sil=("sat-1", SilOptions(str(_program(built_07, "fsw_host")), debug=True)))
    worker.phase.connect(phases.append)
    worker.run()  # on this thread: the signals are delivered at once
    debug = [p for p in phases if p.startswith("Debug mode: sat-1's flight software is process ")]
    assert debug and "attach with " in debug[0] and phases[-1].startswith(debug[0])


def _gain_off(export: Path):
    """The exported MRP feedback's K is 1 % higher than the simulation's."""
    import re

    config = export / "generated" / "fsw_config.c"
    text = config.read_text()
    match = re.search(r"config->K = ([0-9.eE+-]+);", text)
    assert match is not None
    config.write_text(text.replace(match.group(0), f"config->K = {float(match.group(1)) * 1.01!r};"))


def test_stop_above_ends_the_run_at_the_first_residual_over_the_limit_and_the_live_state_follows(tmp_path):
    """Review FSW-UX-15 (slice SW-15): a program whose gain is 1 % off.
    With "stop above" the run ends at the first step whose |residual| is
    over the limit, as a failed run naming the signal and the step, with
    that step's inputs, and its record (SW-08) holds the steps up to that
    one. Without it, the run completes. Each progress chunk
    gives the live state: steps, the largest residual so far and its
    signal, and the residuals and commands sampled so far."""
    from spacemissionstudio.sil.runner import SilOptions, SilRunError, run_sil

    scenario = _template("07", 2)
    build = _export_and_build(scenario, "sat-1", tmp_path, edit=_gain_off)
    program = str(_program(build, "fsw_host"))
    states = []
    _, report = run_sil(scenario, "sat-1", SilOptions(program), on_live=states.append)
    assert report.completed and report.max_abs_error > 0.0
    assert states and states[-1].steps == report.steps - report.dropped_steps
    last = states[-1]
    assert last.worst == pytest.approx(report.max_abs_error) and last.worst_signal == report.worst_signal.name
    assert last.stop_above is None and last.expected_steps == report.steps
    names = set(last.result.series)
    assert any(".sil_residual." in n for n in names) and any(".sil_command." in n for n in names)
    limit = report.max_abs_error / 10.0
    folder = tmp_path / "stopped"
    with pytest.raises(SilRunError, match=f"stopped at the first residual over {limit:g}") as stopped:
        run_sil(scenario, "sat-1", SilOptions(program, stop_above=limit, trace_dir=str(folder)))
    failure = stopped.value.failure
    assert failure.phase == "step" and failure.step is not None and failure.step < report.steps
    assert failure.last_inputs and not stopped.value.report.completed
    assert stopped.value.report.max_abs_error > limit
    # Recorded up to the step it stopped at (SW-08): the reset, then each step sent; the reason is in the report.
    from spacemissionstudio.sil import trace
    from spacemissionstudio.sil.report import SilReport

    assert len(trace.read_trace(folder / "inputs.trace")[2]) == failure.step + 1
    assert len(trace.read_trace(folder / "outputs.trace")[2]) == failure.step
    saved = SilReport.from_json((folder / "report.json").read_text())
    assert not saved.completed and saved.warnings[0].startswith("failed: stopped at the first residual")
    assert failure.log_path == str(folder / "fsw.log")


def test_a_recorded_run_replays_offline_with_the_same_answers(built_07, tmp_path, capsys):
    """Review FSW-UX-11 (slice SW-08): ``sil --trace-dir`` records the run
    in the export's trace format. The program replays inputs.trace offline
    and gives the same answers as in the run (outputs.trace) and as the
    modules (reference.trace). Without --trace-dir nothing is recorded."""
    from spacemissionstudio import cli
    from spacemissionstudio.sil import trace
    from spacemissionstudio.sil.report import SilReport

    scenario_path = tmp_path / "s.json"
    _template("07", 1).save(scenario_path)
    program = _program(built_07, "fsw_host")
    folder = tmp_path / "run"
    assert cli.main(["sil", str(scenario_path), "--spacecraft", "sat-1", "--binary", str(program),
                     "--trace-dir", str(folder)]) == 0
    assert f"recorded in: {folder}" in capsys.readouterr().out
    assert sorted(p.name for p in folder.iterdir()) == sorted(trace.FILES)
    report = SilReport.from_json((folder / "report.json").read_text())
    assert report.completed and report.steps == 61
    inputs = trace.read_trace(folder / "inputs.trace")
    assert inputs[0] == trace.KIND_INPUTS and len(inputs[2]) == report.steps + 1
    assert len(trace.read_trace(folder / "outputs.trace")[2]) == report.steps
    for expect in ("outputs.trace", "reference.trace"):
        command = trace.replay_command(str(program), folder)
        command[-1] = str(folder / expect)
        done = subprocess.run(command, capture_output=True, text=True, timeout=120)  # noqa: S603
        assert done.returncode == 0, done.stdout + done.stderr
        assert "replayed 61 steps" in done.stdout
    assert cli.main(["sil", str(scenario_path), "--spacecraft", "sat-1", "--binary", str(program)]) == 0
    assert "recorded in" not in capsys.readouterr().out
