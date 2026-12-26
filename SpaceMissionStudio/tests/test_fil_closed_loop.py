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
"""The closed loop (slice FIL-19, decisions FCL-1 to FCL-7): the firmware
on the scenario's own wheels while the scenario flies, case RW-12."""

import copy
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil.cases import ERROR, PASSED, run_closed_loop_case
from spacemissionstudio.fil.closed_loop import (ClosedLoopError, ClosedLoopSetup, Firmware, estimate_run_time,
                                                pointing_error_deg, run_closed_loop, run_copy)
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.fil.library.reaction_wheel import closed_loop_case
from spacemissionstudio.fil.plants.wheel_drive import DriveParameters
from spacemissionstudio.schema.scenario import Scenario

RW = get("reaction_wheel", 1)
_WINDOWS = sys.platform == "win32"
_DATA = Path(__file__).resolve().parent / "data" / "fil"
_TEMPLATE = (Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
             / "07_attitude_pointing_with_adcs_hardware.json")
_RATE_NS = 10_000_000  # [ns] 100 Hz
_TIMEOUT_BIT = 1 << 4  # FIL_RW_STATUS_COMMAND_TIMEOUT (RW-10's bit 4)
_WHEELS = ("rw-1", "rw-2", "rw-3", "rw-4")


def _scenario(step_s: float = 0.1) -> Scenario:
    scenario = Scenario.from_dict(json.loads(_TEMPLATE.read_text(encoding="utf-8")))
    scenario.sim_settings.dynamics_task_rate_s = step_s
    return scenario


@pytest.fixture(scope="module")
def compiler():
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    return finding.selected


def _build(compiler, root: Path, device: str) -> Path:
    from spacemissionstudio.fil.build import build
    from spacemissionstudio.fil.device_build import device_spec
    from spacemissionstudio.fil.flags import FlagOptions

    source = root / device / "src"
    source.mkdir(parents=True)
    (source / "rw_firmware.c").write_text((_DATA / "rw_reference" / "rw_firmware.c").read_text(encoding="utf-8"))
    options = FlagOptions(libraries=() if _WINDOWS else ("m",))
    result = build(device_spec(source, RW, ("rw_firmware.c",), options=options, device=device, rate_ns=_RATE_NS),
                   compiler, root / device / "builds")
    assert result.succeeded, result.error
    return result.programs["fil_host"]


@pytest.fixture(scope="module")
def firmware(compiler, tmp_path_factory):
    root = Path(tempfile.mkdtemp(prefix="smscl")) if _WINDOWS else tmp_path_factory.mktemp("closedloop")
    return [Firmware(name, _build(compiler, root, name)) for name in _WHEELS]


def _setup(scenario, firmware, duration_s, tmp_path, **values) -> ClosedLoopSetup:
    return ClosedLoopSetup(scenario, "sat-1", firmware, RW, _RATE_NS, DriveParameters(), duration_s=duration_s,
                           run_dir=tmp_path / "run", **values)


def test_the_run_copy_takes_the_device_period_and_leaves_the_scenario_alone():
    """The run copy steps at the device period and records at the scenario's step; the scenario is unchanged."""
    scenario = _scenario(0.1)
    before = copy.deepcopy(scenario.to_dict())
    made = run_copy(scenario, _RATE_NS, 2.0)
    assert scenario.to_dict() == before
    settings = made.scenario.sim_settings
    assert settings.dynamics_task_rate_s == pytest.approx(0.01)
    assert settings.effective_record_interval_s() == pytest.approx(0.1)
    assert (made.hold_steps, made.steps, made.fsw_step_s) == (10, 200, pytest.approx(0.1))
    assert made.scenario.firmware is None and not made.scenario.monte_carlo.enabled


def test_a_step_that_is_no_whole_number_of_device_periods_is_refused():
    """The flight software's step must be a whole number of device steps; the reason names both."""
    with pytest.raises(ClosedLoopError, match="whole number of device steps"):
        run_copy(_scenario(0.015), _RATE_NS)


def test_the_helpers_give_the_angle_and_the_estimate():
    """The MRP's principal angle and the run-time estimate from the steps so far."""
    assert pointing_error_deg([0.0, 0.0, np.tan(np.radians(90.0) / 4.0)]) == pytest.approx(90.0)
    assert estimate_run_time(2.0, 100, 6000) == pytest.approx(120.0)
    assert estimate_run_time(0.0, 0, 6000) is None


def test_a_setup_that_cannot_fly_is_refused(firmware, tmp_path):
    """No wheel named, a wheel the spacecraft lacks, and a spacecraft without wheels are refused with the reason."""
    pytest.importorskip("Basilisk")
    with pytest.raises(ClosedLoopError, match="no wheel runs firmware"):
        run_closed_loop(_setup(_scenario(), [], 1.0, tmp_path))
    with pytest.raises(ClosedLoopError, match="has no wheel 'rw-9'"):
        run_closed_loop(_setup(_scenario(), [Firmware("rw-9", firmware[0].program)], 1.0, tmp_path))
    bare = _scenario()
    bare.spacecraft[0].actuators = [a for a in bare.spacecraft[0].actuators if a.kind != "reaction_wheel"]
    with pytest.raises(ClosedLoopError, match="has no reaction wheels"):
        run_closed_loop(_setup(bare, firmware, 1.0, tmp_path))


def test_the_reference_run_equals_a_plain_run(tmp_path):
    """With no firmware the model only passes the command on: the wheel speeds equal a plain run's, bit for bit."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.service import SimulationService

    scenario = _scenario(0.1)
    reference = run_closed_loop(_setup(scenario, [], 5.0, tmp_path, reference=True))
    assert reference.ok, reference.error
    plain = SimulationService(run_copy(scenario, 100_000_000, 5.0).scenario).run()
    np.testing.assert_array_equal(reference.result.series["sat-1.rw_speeds"].data,
                                  plain.series["sat-1.rw_speeds"].data)
    assert np.isfinite(reference.series["pointing_error_deg"][1:]).all()


def test_the_reference_firmware_on_every_wheel_passes_rw_12(firmware, tmp_path):
    """Case RW-12 with the reference firmware on all four wheels: it passes, each flight-software step brings a
    new command, and the run's provenance names what the copy changed."""
    pytest.importorskip("Basilisk")
    case = closed_loop_case(20.0)
    result = run_closed_loop_case(case, _scenario(0.1), "sat-1", firmware, RW, _RATE_NS, DriveParameters(),
                                  run_dir=tmp_path / "rw12")
    assert result.error is None, result.error
    assert [(c.criterion.metric, c.verdict) for c in result.criteria] == [("ratio_to_reference", PASSED),
                                                                           ("max_abs", PASSED)]
    series = result.bench.series
    assert result.bench.steps == 2001
    assert np.nanmax(series["status_flags"]) == 0.0
    seq = series["cmd_seq.rw-1"]
    assert seq[10] == seq[1] and seq[11] - seq[1] == 1.0 and seq[21] - seq[1] == 2.0  # a new one every 10 steps
    assert result.bench.dropped_steps == 0 and result.bench.unwritten_steps == 0


def test_flight_software_slower_than_the_firmware_timeout_shows(firmware, tmp_path):
    """At the scenario's 1 s step the command comes every 100 device steps: the reference firmware's 0.2 s command
    timeout acts, as it would on the spacecraft."""
    pytest.importorskip("Basilisk")
    result = run_closed_loop(_setup(_scenario(1.0), firmware[:1], 3.0, tmp_path))
    assert result.ok, result.error
    assert result.copy.hold_steps == 100
    flags = result.series["status_flags.rw-1"].astype(int)
    assert (flags & _TIMEOUT_BIT).any()
    assert result.provenance["firmware"]["flight_software_period_steps"] == 100


def test_a_firmware_for_another_wheel_ends_the_case_with_the_reason(firmware, tmp_path):
    """A program built for rw-2 on rw-1 fails the case with the HELLO's reason, not an exception."""
    pytest.importorskip("Basilisk")
    wrong = [Firmware("rw-1", firmware[1].program)]
    result = run_closed_loop_case(closed_loop_case(2.0), _scenario(0.1), "sat-1", wrong, RW, _RATE_NS,
                                  DriveParameters(), run_dir=tmp_path / "wrong")
    assert result.verdict == ERROR
    assert "names its device 'rw-2'" in result.error


def test_the_attitude_program_and_the_wheel_firmware_fly_in_one_run(firmware, compiler, tmp_path, monkeypatch):
    """Owner answer Q4: the exported attitude flight software, as a SIL program, and the wheel firmware on all four
    wheels fly together. The program steps at the scenario's 0.1 s, each wheel at 10 ms, and its commands reach the
    wheels at each program step."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.fil.closed_loop import run_with_flight_software
    from spacemissionstudio.fil.export_build import build_export
    from spacemissionstudio.fsw_export.records import export_flight_software
    from spacemissionstudio.sil.runner import SilOptions

    scenario = _scenario(0.1)
    export = (Path(tempfile.mkdtemp(prefix="smsx")) if _WINDOWS else tmp_path) / "export"
    if _WINDOWS:  # the export's build folder, short: cl.exe opens no path over 260 characters (FB-11)
        builds = Path(tempfile.mkdtemp(prefix="smsb"))
        monkeypatch.setattr("spacemissionstudio.fil.export_build.data_dir", lambda: builds)
    export_flight_software(scenario, "sat-1", export, steps=10)
    built = build_export(export, compiler)
    assert built.succeeded, built.error
    result, report = run_with_flight_software(_setup(scenario, firmware, 3.0, tmp_path),
                                              SilOptions(binary=str(built.programs["fsw_host"]), transport="pipe"))
    assert result.ok, result.error
    assert report.completed and report.rate_ns == 100_000_000 and report.dropped_steps == 0
    assert result.steps == 301
    seq = result.series["cmd_seq.rw-1"]
    assert seq[11] - seq[1] == 1.0 and seq[21] - seq[1] == 2.0
    assert np.isfinite(result.series["pointing_error_deg"][1:]).all()


def test_the_run_records_the_firmware_and_its_series_say_who_made_them(firmware, tmp_path):
    """Slice FIL-23: the closed-loop run's provenance has the firmware block, and the firmware's outputs have the
    producer external_program with the program's SHA-256; the drive's series are the app's own module."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.fil.lineage import series_lineage
    from spacemissionstudio.hashing import file_sha256

    result = run_closed_loop(_setup(_scenario(0.1), firmware[:1], 1.0, tmp_path))
    assert result.ok, result.error
    block = result.result.provenance.to_dict()["firmware"]
    sha = file_sha256(firmware[0].program)
    assert block["programs"]["rw-1"]["sha256"] == sha and block["dynamics_step_s"] == pytest.approx(0.01)
    assert block["interface"] == {"kind": "reaction_wheel", "version": 1} and block["isolation"]
    found = series_lineage(result.series, RW, sha, "rw-1", closed_loop=True)
    assert found["status_flags.rw-1"]["producer"] == "external_program"
    assert found["status_flags.rw-1"]["program_sha256"] == sha
    assert found["motor_torque_Nm.rw-1"]["module_class"] == "fil.plants.wheel_drive.MotorDrive"
    assert found["wheel_speed_rad_s.rw-1"]["producer"] == "basilisk_message"
    assert "program_sha256" not in found["pointing_error_deg"]


def test_the_run_journals_the_drive_and_marks_the_firmware_as_an_external_program(firmware, tmp_path):
    """FT23-5: the closed-loop run's build journal names each drive parameter with its source (the project's plant
    field or the drive's default) and each wheel's program; its pipeline record marks the firmware model as a node
    of external programs, which the text and DOT show."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine import pipeline_export
    from spacemissionstudio.fil.closed_loop import build_key_of
    from spacemissionstudio.hashing import file_sha256

    setup = ClosedLoopSetup(_scenario(0.1), "sat-1", firmware[:1], RW, _RATE_NS,
                            DriveParameters(encoder_counts_per_rev=2048), duration_s=0.5, run_dir=tmp_path / "run",
                            plant_path="firmware.projects[0].plant", plant_keys=("encoder_counts_per_rev",))
    result = run_closed_loop(setup)
    assert result.ok, result.error
    record = result.result.pipeline
    assert pipeline_export.problems(record) == []
    entries = {(e["module"], e["attribute"]): e for e in record["journal"]}
    clicks = next(e for (module, attribute), e in entries.items() if attribute == "clicksPerRotation"
                  and module.endswith("_filEncoder"))
    assert (clicks["value"], clicks["source"], clicks["detail"]) == (
        2048, "field", "firmware.projects[0].plant.encoder_counts_per_rev")
    model = next(m for m in record["modules"] if m["tag"].endswith("_wheelFirmware"))
    resistance = entries[(model["tag"], "drive.winding_resistance_ohm")]
    assert (resistance["value"], resistance["source"]) == (2.0, "engine_default")
    sha = file_sha256(firmware[0].program)
    assert entries[(model["tag"], "programs[rw-1]")]["value"] == sha
    assert model["external_programs"] == [{"wheel": "rw-1", "program_sha256": sha,
                                           "build_key": build_key_of(firmware[0].program),
                                           "interface": "reaction_wheel v1"}]
    assert build_key_of(firmware[0].program)
    assert "External programs (1):" in pipeline_export.text(record)
    assert "shape=component" in pipeline_export.dot(record)
