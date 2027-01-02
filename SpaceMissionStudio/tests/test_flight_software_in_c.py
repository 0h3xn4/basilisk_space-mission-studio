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
"""The complete flight software in C (decisions CFT-1 to CFT-3): the
sensors that a program of the user's can read, the files that the app
writes for a spacecraft, and template 58 flown by them.

What the flight is judged by is the simulation's truth (the pointing
error against the orbit frame, the body rate), not the program's own
word for it."""

import copy
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.firmware import (CriterionConfig, FirmwareConfig, SilCommand, SilFault, SilSetup,
                                                cut_to_duration)

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
_SUN_SENSORS = [f"css_{k}_cssDataOutMsg" for k in range(1, 7)]
_SENSORS = ["st_1_sensorOutMsg", "imu_1_sensorOutMsg", *_SUN_SENSORS, "mag_1_tamDataOutMsg"]
needs_basilisk = pytest.mark.requires_basilisk


def _template(prefix: str):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _ports(scenario):
    from spacemissionstudio.fil.attitude import ports

    return ports(scenario, scenario.spacecraft[0].name)


def _complete(scenario):
    from spacemissionstudio.fil.starter import choices

    return next(choice for choice in choices(scenario) if choice.starter)


@pytest.fixture(scope="module")
def compiler():
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    return finding.selected


@pytest.fixture(scope="module")
def built(tmp_path_factory, compiler):
    """Template 58 with the files that the app writes for it, built: the
    scenario, its capture, the source folder, the build's result."""
    from spacemissionstudio.fil.attitude import build_attitude
    from spacemissionstudio.fil.starter import starter_files, write_starter

    folder = Path(tempfile.mkdtemp(prefix="smsf")) if sys.platform == "win32" else tmp_path_factory.mktemp("c58")
    scenario = _template("58")
    project = scenario.firmware.projects[0]
    capture = _ports(scenario)
    written, _kept = write_starter(folder / project.source.folder, starter_files(_complete(scenario), capture, scenario))
    assert "flight_software.c" in written
    result = build_attitude(scenario, project, folder / "s.json", compiler, root=folder / "b", capture=capture)
    return scenario, capture, folder / project.source.folder, result


@pytest.fixture(scope="module")
def flown(built):
    """The SIL run of template 58 and its report."""
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    scenario, _capture, _folder, result = built
    assert result.succeeded, result.error
    return run_sil(scenario, "sat-1", SilOptions(binary=str(next(iter(result.programs.values())))))


# ---- the sensors (CFT-1) -------------------------------------------------------------------------------------------

@needs_basilisk
def test_the_sensors_are_listed_apart_from_what_the_modules_read():
    """Each sensor of the satellite once, with where a Sun sensor looks. The
    inputs of the app's own modules are as before, and neither the truth
    nor the copies of the Sun sensors for the app's estimate are offered."""
    from spacemissionstudio.fsw_export.generate import with_sensors

    scenario = _template("58")
    capture = _ports(scenario)
    assert [port.name for port in capture.sensors] == _SENSORS
    assert not {port.name for port in capture.inputs} & set(_SENSORS)
    looks = [sensor.params["nHat_B"] for sensor in scenario.spacecraft[0].sensors if sensor.kind == "coarse_sun_sensor"]
    assert [port.facts["nHat_B"] for port in capture.sensors if port.name in _SUN_SENSORS] == [
        pytest.approx(look) for look in looks]
    joined = with_sensors(capture)
    assert [port.name for port in joined.inputs] == [port.name for port in capture.inputs] + _SENSORS
    assert joined.sensors == [] and len(capture.sensors) == len(_SENSORS), "the capture itself stays as it was"


@needs_basilisk
def test_the_exported_project_has_no_sensors_and_keeps_its_packet_identifiers(tmp_path):
    """An export carries the app's modules, so its adapter has their inputs
    only. In a program built in the app, the sensors' packets come after
    all others: their identifiers (APIDs) do not move."""
    from spacemissionstudio.fsw_export.generate import with_sensors
    from spacemissionstudio.fsw_export.packets import packets
    from spacemissionstudio.fsw_export.records import export_flight_software

    scenario = _template("58")
    export_flight_software(scenario, "sat-1", tmp_path / "export", steps=5)
    for path in (tmp_path / "export").rglob("*.[ch]"):
        assert "st_1_sensorOutMsg" not in path.read_text(encoding="utf-8", errors="replace"), path
    capture = _ports(scenario)
    before = {packet.port.name: packet.apid for packet in packets(capture)}
    joined = with_sensors(capture)
    joined.sensors = capture.sensors
    after = {packet.port.name: packet.apid for packet in packets(joined)}
    assert {name: after[name] for name in before} == before
    assert sorted(after[name] for name in _SENSORS) == list(range(max(before.values()) + 1,
                                                                  max(before.values()) + 1 + len(_SENSORS)))


def test_a_program_reads_the_sensors_it_asks_for_and_no_others():
    """The HELLO names the ports that the program reads: the offered ones
    among them join the inputs, in the program's order."""
    from spacemissionstudio.sil.contract import PortSpec
    from spacemissionstudio.sil.session import Expected

    nav, tracker, gyro, unknown = (PortSpec(name, "T", 8, "0" * 16) for name in ("nav", "st", "imu", "unknown"))
    expected = Expected([nav], [], [], 10**9, [tracker, gyro])
    expected.take_offered([nav, gyro, unknown])
    assert [each.name for each in expected.inputs] == ["nav", "imu"]


@pytest.mark.requires_c_toolchain
@needs_basilisk
def test_a_program_that_reads_no_sensor_flies_and_a_fault_on_one_is_named(compiler, tmp_path):
    """Programs from before the sensors keep their interface: the adapter
    asks for what it reads. Here its table of ports ends before the
    sensors. A program that asks for a sensor which the spacecraft does
    not have stops before the start, with the sensor's name."""
    from spacemissionstudio.fil.attitude import build_attitude
    from spacemissionstudio.fil.starter import choices, new_project, starter_files, write_starter
    from spacemissionstudio.sil.contract import SilError
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    scenario = _template("58")
    scenario.firmware = None
    scenario.sim_settings.duration_days = 20.0 / 86400.0
    craft = scenario.spacecraft[0]
    sensors, craft.sensors = craft.sensors, [sensor for sensor in craft.sensors if sensor.kind == "magnetometer"]
    path, choice = tmp_path / "s.json", choices(scenario)[0]
    capture = _ports(scenario)
    assert [port.name for port in capture.sensors] == ["mag_1_tamDataOutMsg"]
    write_starter(tmp_path / "fsw", starter_files(choice, capture, scenario))
    scenario.firmware, project = new_project(scenario, path, choice, tmp_path / "fsw")
    result = build_attitude(scenario, project, path, compiler, root=tmp_path / "b", capture=capture)
    assert result.succeeded, result.error
    options = SilOptions(binary=str(next(iter(result.programs.values()))))

    craft.sensors = sensors  # the spacecraft gets more sensors: the program does not read them
    scenario.firmware.sil = [SilSetup("sat-1", faults=[SilFault("dropped", "st_1_sensorOutMsg", 5.0, 10.0)])]
    _run, report = run_sil(scenario, "sat-1", options)
    assert any("st_1_sensorOutMsg does nothing: the program does not read this sensor" in w for w in report.warnings)

    craft.sensors = []
    scenario.firmware.sil = []
    with pytest.raises(SilError, match="it reads mag_1_tamDataOutMsg, which this spacecraft does not have"):
        run_sil(scenario, "sat-1", options)


# ---- the files (CFT-2) ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("drop, lacks", [
    ("star_tracker", ["a star tracker"]), ("imu", ["an IMU"]), ("reaction_wheel", ["3 reaction wheels or more"])])
def test_a_spacecraft_without_the_hardware_is_told_what_it_lacks(drop, lacks):
    """The complete flight software is offered only where it can fly."""
    from spacemissionstudio.fil.starter import choices, missing_for_complete

    scenario = _template("58")
    assert missing_for_complete(scenario, "sat-1") == []
    craft = scenario.spacecraft[0]
    craft.sensors = [sensor for sensor in craft.sensors if sensor.kind != drop]
    craft.actuators = [actuator for actuator in craft.actuators if actuator.kind != drop]
    assert missing_for_complete(scenario, "sat-1") == lacks
    assert not any(choice.starter for choice in choices(scenario))


@pytest.mark.requires_c_toolchain
@needs_basilisk
def test_the_files_build_without_a_warning(built):
    """With the strictest warnings of the app, and nothing left to fill in."""
    _scenario, _capture, folder, result = built
    assert result.succeeded, result.error
    assert [finding for finding in result.findings if finding.severity in ("warning", "error")] == []
    for path in folder.iterdir():
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"@[A-Z_]+@|TODO", text), path.name
    readme = (folder / "README.md").read_text(encoding="utf-8")
    assert "not qualified flight" in readme and "without any warranty" in readme and "## Sources" in readme


@pytest.mark.requires_c_toolchain
@needs_basilisk
def test_only_the_adapter_knows_the_simulation(built, compiler, tmp_path):
    """The flight software moves to a computer of its own: every other file
    compiles without a header of the app, and none takes memory."""
    _scenario, _capture, folder, _result = built
    for source in sorted(folder.glob("*.c")):
        text = source.read_text(encoding="utf-8")
        assert not re.search(r"\b(malloc|calloc|realloc|free)\s*\(", text), source.name
        if source.name != "fsw_adapter.c":
            assert "fsw_adapter" not in text.replace("fsw_adapter.c", ""), source.name
            if not compiler.msvc_style:
                done = subprocess.run([*compiler.command, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(folder),
                                       "-c", str(source), "-o", str(tmp_path / "one.o")], capture_output=True, text=True, timeout=60)  # [s]
                assert done.returncode == 0, done.stderr


@pytest.mark.requires_c_toolchain
@needs_basilisk
def test_a_spacecraft_with_little_hardware_gets_files_that_build_and_fly(compiler, tmp_path):
    """No Sun sensors, no magnetometer, no torque rods, three wheels: the
    wheels alone stop a slow turn and the satellite points at the Earth."""
    from spacemissionstudio.fil.attitude import build_attitude
    from spacemissionstudio.fil.starter import new_project, starter_files, write_starter
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    scenario = _template("58")
    craft = scenario.spacecraft[0]
    craft.sensors = [sensor for sensor in craft.sensors if sensor.kind in ("star_tracker", "imu")]
    wheels = [actuator for actuator in craft.actuators if actuator.kind == "reaction_wheel"]
    craft.actuators = wheels[:3]
    craft.magnetic_momentum_management = None
    craft.omega_bn_b_init_rad_s = [0.001, -0.002, 0.001]  # [rad/s]
    scenario.firmware = None
    scenario.sim_settings.duration_days = 900.0 / 86400.0
    path = tmp_path / "s.json"
    choice = _complete(scenario)
    capture = _ports(scenario)
    write_starter(tmp_path / "fsw", starter_files(choice, capture, scenario))
    scenario.firmware, project = new_project(scenario, path, choice, tmp_path / "fsw")
    result = build_attitude(scenario, project, path, compiler, root=tmp_path / "b", capture=capture)
    assert result.succeeded, result.error
    assert [finding for finding in result.findings if finding.severity in ("warning", "error")] == []
    scenario.firmware.sil = [SilSetup("sat-1", commands=[SilCommand(120.0, "set_mode", [2.0])])]
    run, report = run_sil(scenario, "sat-1", SilOptions(binary=str(next(iter(result.programs.values())))))
    assert report.commands[0]["accepted"], report.commands
    assert _nadir_error_deg(run)[-1] < 0.1  # [deg]


# ---- the flight of template 58 -------------------------------------------------------------------------------------

def _at(run, name: str, time_s: float):
    series = run.series[f"sat-1.{name}"]
    return np.asarray(series.data)[int(np.argmin(np.abs(np.asarray(series.time_s) - time_s)))]


def _nadir_error_deg(run) -> np.ndarray:
    """Between the body's -X axis and the centre of the Earth, from the
    simulation's true attitude and position."""
    from spacemissionstudio.engine.attitude import mrp_to_dcm_one

    sigma, position = (np.asarray(run.series[f"sat-1.{name}"].data) for name in ("attitude_sigma_BN", "position_N"))
    axis = np.array([-(np.asarray(mrp_to_dcm_one(each)).T)[:, 0] for each in sigma])
    down = -position / np.linalg.norm(position, axis=1)[:, None]
    return np.degrees(np.arccos(np.clip((axis * down).sum(axis=1), -1.0, 1.0)))


@pytest.mark.requires_c_toolchain
@needs_basilisk
def test_template_58_flies_through_its_modes_and_meets_its_criteria(built, flown):
    """What its description says: detumble until 39 min, the Sun, the Earth
    at 60 min, the Sun again after the star tracker has failed, the Earth
    at 120 min; its three criteria pass."""
    from spacemissionstudio.fil import sil_checks

    scenario = built[0]
    run, report = flown
    modes = [(event["time_s"], event["text"]) for event in report.events if event["name"] == "mode_changed"]
    assert [text.split(":")[0] for _time, text in modes] == [
        "DETUMBLE to SAFE", "SAFE to EARTH", "EARTH to SAFE", "SAFE to EARTH"]
    assert [round(time_s / 60.0) for time_s, _text in modes] == [39, 60, 91, 120]  # [min]
    assert [command["accepted"] for command in report.commands] == [True, True]
    judged = copy.deepcopy(report)
    sil_checks.apply(judged, scenario, run)
    lines = judged.criteria_lines()
    assert sum("PASSED" in line for line in lines[1:]) == 3 and not any("FAILED" in line for line in lines), lines


@pytest.mark.requires_c_toolchain
@needs_basilisk
def test_template_58_points_where_its_modes_say_by_the_true_attitude(flown):
    """The truth of the simulation, not the program's estimate: the tumble
    of 2.7 deg/s is gone, the cells see the Sun in SAFE, and -X is at the
    centre of the Earth in EARTH. The position error of its navigation
    gives a part of the error."""
    run, _report = flown
    rate = np.degrees(np.linalg.norm(run.series["sat-1.body_rate_omega_BN_B"].data, axis=1))  # [deg/s]
    assert rate[0] == pytest.approx(2.69, abs=0.01) and np.degrees(np.linalg.norm(_at(run, "body_rate_omega_BN_B", 2341.0))) < 0.25
    for time_s in (3500.0, 7000.0):  # [s] SAFE
        assert np.degrees(np.arccos(_at(run, "sun_heading_body", time_s)[2])) < 6.0  # [deg]
    error, time_s = _nadir_error_deg(run), np.asarray(run.series["sat-1.position_N"].time_s)
    for start, end in ((4500.0, 5400.0), (8100.0, 9000.0)):  # [s] EARTH
        assert error[(time_s >= start) & (time_s <= end)].max() < 0.02  # [deg]
    assert np.abs(run.series["sat-1.rw_speeds"].data).max() * 30.0 / np.pi == pytest.approx(62.0, abs=3.0)  # [RPM]


@pytest.mark.requires_c_toolchain
@needs_basilisk
def test_the_attitude_filter_finds_the_gyros_bias(built, flown):
    """The bias of the scenario, 4.1, -3.1 and 2.1 deg/h, within 0.1 deg/h."""
    scenario = built[0]
    _run, report = flown
    bias = next(s for s in scenario.spacecraft[0].sensors if s.kind == "imu").params["gyro_bias_rad_s"]  # [rad/s]
    for axis, true in zip("xyz", bias):
        found = report.debug["series"][f"gyro_bias_{axis}_deg_h"]["values"][-1]
        assert found == pytest.approx(np.degrees(true) * 3600.0, abs=0.1)  # [deg/h]


@pytest.mark.requires_c_toolchain
@needs_basilisk
def test_a_command_that_the_modes_do_not_allow_is_refused_with_the_reason(built):
    """EARTH while the body still tumbles, and a mode that does not exist."""
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    scenario, _capture, _folder, result = built
    scenario = copy.deepcopy(scenario)
    scenario.sim_settings.duration_days = 60.0 / 86400.0
    scenario.firmware.sil = [SilSetup("sat-1", commands=[SilCommand(20.0, "set_mode", [2.0]),
                                                         SilCommand(40.0, "set_mode", [7.0])])]
    _run, report = run_sil(scenario, "sat-1", SilOptions(binary=str(next(iter(result.programs.values())))))
    assert [command["accepted"] for command in report.commands] == [False, False]
    assert "turns too fast" in report.commands[0]["text"] and report.commands[1]["text"]
    assert any("its estimates and commands are its own" in warning for warning in report.warnings)


# ---- a shorter copy of a scenario ----------------------------------------------------------------------------------

def test_a_shorter_copy_leaves_out_the_checks_past_its_end():
    """A copy for a capture or a shorter study keeps what fits in it. Before,
    a criterion over a window past the new end stopped the capture of any
    scenario that had one."""
    scenario = _template("01")
    scenario.sim_settings.duration_days = 100.0 / 86400.0
    whole = CriterionConfig("max_abs", "pointing_error_deg", "<=", 0.1, unit="deg")
    early = CriterionConfig("max_abs", "pointing_error_deg", "<=", 0.1, unit="deg", window=[0.0, 100.0])
    late = CriterionConfig("max_abs", "pointing_error_deg", "<=", 0.1, unit="deg", window=[50.0, 101.0])
    scenario.firmware = FirmwareConfig(sil=[
        SilSetup("a", [whole, early, late], "kept", [SilFault("dropped", "x", 99.0, None), SilFault("dropped", "x", 100.0, None)],
                 [SilCommand(100.0, "go"), SilCommand(101.0, "go")]),
        SilSetup("b", [late])])
    given = scenario.firmware
    cut_to_duration(scenario)
    [kept] = scenario.firmware.sil
    assert (kept.spacecraft, kept.criteria, kept.requirement) == ("a", [whole, early], "kept")
    assert [fault.start_s for fault in kept.faults] == [99.0] and [command.time_s for command in kept.commands] == [100.0]
    assert len(given.sil) == 2 and len(given.sil[0].criteria) == 3, "the section it was copied from stays as it was"
    scenario.firmware = None
    cut_to_duration(scenario)
    assert scenario.firmware is None
