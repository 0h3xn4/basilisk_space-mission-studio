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
"""The IMU interface on the sensor bench: Basilisk's ImuSensor, the
converters' counts, the exact calibration as the reference and the
cases IMU-01 to IMU-07 (slice FIL-32, decisions SN-16 to SN-19)."""

import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil import codegen
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.schema.firmware import CaseConfig, ImuParameters, SegmentConfig

IMU = get("imu", 1)
_WINDOWS = sys.platform == "win32"
_RATE_NS = 10_000_000  # [ns] 100 Hz
_REFERENCE = Path(__file__).resolve().parent / "data" / "fil" / "sensor_reference" / "imu_firmware.c"
_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"

# A naive IMU firmware: the counts times the steps, no bias, no rotation, always valid.
_NAIVE = r"""
#include <string.h>
#include "fil_imu_v1.h"

static FilImuConfig cfg;

void fil_imu_init(void)
{
}

void fil_imu_reset(const FilImuConfig *config, const FilImuInputs *inputs)
{
    (void)inputs;
    cfg = *config;
}

void fil_imu_step(const FilImuInputs *inputs, FilImuOutputs *outputs, FilImuTelemetry *telemetry)
{
    uint32_t i;
    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    for (i = 0u; i < 3u; ++i) {
        outputs->rate_B_rad_s[i] = (float)inputs->rate_counts[i] * cfg.rate_lsb_rad_s;
        outputs->accel_B_m_s2[i] = (float)inputs->accel_counts[i] * cfg.accel_lsb_m_s2;
    }
    outputs->valid = 1u;
}
"""


@pytest.fixture(scope="module")
def programs(tmp_path_factory):
    from spacemissionstudio.fil.build import build
    from spacemissionstudio.fil.compilers import find_compilers
    from spacemissionstudio.fil.device_build import device_spec
    from spacemissionstudio.fil.flags import FlagOptions

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    built = {}
    for name, text in (("reference", _REFERENCE.read_text(encoding="utf-8")), ("naive", _NAIVE)):
        root = Path(tempfile.mkdtemp(prefix="smsi")) if _WINDOWS else tmp_path_factory.mktemp(name)
        source = root / "src"
        source.mkdir()
        (source / "fw.c").write_text(text, encoding="utf-8")
        options = FlagOptions(warnings="embedded", warnings_as_errors=True)
        result = build(device_spec(source, IMU, ("fw.c",), options=options, device="imu1", rate_ns=_RATE_NS),
                       finding.selected, root / "builds")
        assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
        built[name] = result.programs["fil_host"]
    return built


def _data(**project) -> dict:
    data = json.loads(next(_TEMPLATES.glob("23_*.json")).read_text(encoding="utf-8"))
    entry = {"id": "imu-fw", "name": "IMU", "interface": {"kind": "imu", "version": 1},
             "spacecraft": "smallsat-1", "source": {"folder": "fw"}}
    entry.update(project)
    data["firmware"] = {"version": 1, "projects": [entry]}
    return data


def _check(data: dict):
    from spacemissionstudio.schema.scenario import parse_scenario_text

    scenario = parse_scenario_text(json.dumps(data), "test")
    scenario.validate()
    return scenario


def _imu():
    from spacemissionstudio.fil.sensor_bench import sensors_of

    return sensors_of("imu", 1, _check(_data()).spacecraft[0].sensors)


def _run(program: Path, case: CaseConfig, tmp_path: Path, parameters=None):
    from spacemissionstudio.fil.sensor_cases import run_sensor_case

    return run_sensor_case(case, program, IMU, _imu(), "imu1", _RATE_NS, parameters or ImuParameters(),
                           run_dir=tmp_path / case.id)


def _cases() -> dict:
    from spacemissionstudio.fil.library.imu import standard_cases

    return {c.id: c for c in standard_cases()}


def test_the_interface_has_the_signals_of_the_design_and_no_padding():
    """Design section 15.1 P2e: raw rate and acceleration counts in, the
    rate and the acceleration out; no padding."""
    assert (IMU.size("config"), IMU.size("inputs"), IMU.size("outputs"), IMU.size("telemetry")) == (88, 40, 32, 32)
    assert [s.name for s in IMU.outputs] == ["rate_B_rad_s", "accel_B_m_s2", "valid", "status_flags"]
    header = codegen.header(IMU)
    assert "#define FIL_IMU_DEVICE_GYRO_FAULT (1u << 0)" in header and "uint32_t stale_steps;" in header


def test_the_velocity_change_of_a_step_is_the_acceleration_of_that_step():
    """The accumulated velocity adds the acceleration of the step's own
    time over the period, so the IMU's acceleration at a change is the
    new one."""
    from spacemissionstudio.fil.sensor_bench import Kinematics

    kinematics = Kinematics(lambda t: {"accel_m_s2[1]": 0.0 if t < 0.25 else 2.0})
    dv = [kinematics.at(0.1 * k, 0.1).dv_B[1] for k in range(5)]
    assert dv == pytest.approx([0.0, 0.0, 0.0, 0.2, 0.4])


def test_the_counts_follow_basilisks_imu(tmp_path, programs):
    """Each step's counts are Basilisk's platform-frame rate and
    acceleration over the converters' steps; the exact calibration lands
    within the gyro noise of the truth."""
    result = _run(programs["reference"], _cases()["IMU-02"], tmp_path)
    s = result.bench.series
    rate = np.stack([s[f"rate_counts[{i}]"] for i in range(3)], axis=1)
    assert np.all(rate == np.round(rate)) and np.all(rate[0] == 0.0)  # the first sample reads 0
    assert np.max(s["ref_rate_error_urad_s"][2:]) < 15.0 and np.max(s["ref_accel_error_mm_s2"][2:]) < 0.01
    assert np.max(np.abs(s["excess_rate_error_urad_s"][2:])) < 0.01


def test_each_setting_of_the_imu_reaches_the_sensor_and_the_firmware(programs, tmp_path):
    """With other biases, steps and a turned unit the calibrated rate and acceleration still are the truth, because the
    sensor and the firmware get the same values. A converter never counts past its range."""
    given = {"rate_lsb_rad_s": 4.0e-6, "accel_lsb_m_s2": 2.0e-5, "rate_bias_x_rad_s": -3.0e-3, "rate_bias_y_rad_s": 2.0e-3,
             "rate_bias_z_rad_s": 1.0e-3, "accel_bias_x_m_s2": 0.02, "accel_bias_y_m_s2": 0.03, "accel_bias_z_m_s2": -0.01,
             "mount_yaw_deg": 20.0, "mount_pitch_deg": 30.0, "mount_roll_deg": -40.0, "noise_scale": 0.5}
    s = _run(programs["reference"], _cases()["IMU-02"], tmp_path, ImuParameters(**given)).bench.series
    assert np.max(s["ref_rate_error_urad_s"][2:]) < 15.0 and np.max(s["ref_accel_error_mm_s2"][2:]) < 0.03
    rate = np.abs(np.stack([s[f"rate_counts[{i}]"] for i in range(3)]))
    accel = np.abs(np.stack([s[f"accel_counts[{i}]"] for i in range(3)]))
    low = ImuParameters(**given, rate_range_rad_s=0.5 * rate.max() * 4.0e-6, accel_range_m_s2=0.5 * accel.max() * 2.0e-5)
    s = _run(programs["reference"], _cases()["IMU-02"], tmp_path / "low", low).bench.series
    assert max(np.abs(s[f"rate_counts[{i}]"]).max() for i in range(3)) == low.rate_range_counts()
    assert max(np.abs(s[f"accel_counts[{i}]"]).max() for i in range(3)) == low.accel_range_counts()


def test_the_reference_firmware_passes_every_standard_case(programs, tmp_path):
    """IMU-01 to IMU-07 pass with their default limits on template 23's
    IMU (the reference firmware's promise)."""
    from spacemissionstudio.fil.library import standard_cases

    cases = standard_cases(IMU, None)
    assert [c.id for c in cases] == [f"IMU-{k:02d}" for k in range(1, 8)]
    for case in cases:
        result = _run(programs["reference"], case, tmp_path)
        # dropped_steps is judged on the host's timing (a deadline on a busy CI runner), as RW-11's is
        failed = [(c.criterion.metric, c.criterion.signal, c.value, c.limit) for c in result.criteria
                  if c.verdict != "passed" and c.criterion.metric != "dropped_steps"]
        assert result.error is None and failed == [], (case.id, result.error, failed)


def test_a_firmware_without_calibration_or_checks_fails_the_cases_that_say_so(programs, tmp_path):
    """Without the biases and the mount the errors are large; without
    checks a saturated, stale or faulty IMU stays valid."""
    cases = _cases()
    first = _run(programs["naive"], cases["IMU-01"], tmp_path)
    assert first.verdict == "failed" and first.criteria[0].value > 1000.0
    for case_id in ("IMU-03", "IMU-04", "IMU-06", "IMU-07"):
        assert _run(programs["naive"], cases[case_id], tmp_path).criteria[0].verdict == "no value", case_id


def test_a_stale_count_needs_the_configured_steps(programs, tmp_path):
    """With ``stale_steps`` 5 the stale bit comes 5 steps after the
    counter stops, so IMU-04's 50 ms still holds and 30 ms does not."""
    from dataclasses import replace

    case = _cases()["IMU-04"]
    result = _run(programs["reference"], case, tmp_path, ImuParameters(stale_steps=5.0))
    assert result.criteria[0].value == pytest.approx(0.05)
    tight = replace(case, id="IMU-04b", criteria=[replace(case.criteria[0], limit=0.03)])
    assert _run(programs["reference"], tight, tmp_path, ImuParameters(stale_steps=5.0)).verdict == "failed"


def test_an_imu_project_is_checked_against_the_spacecraft():
    """The project reads the spacecraft's one IMU: no devices, plant values
    that fit the converters, a whole number of stale steps, faults on one
    of its three axes."""
    from spacemissionstudio.schema.base import ScenarioValidationError

    def case(**values) -> list:
        return [{"id": "C", "kind": "bench", "duration_s": 1.0, **values, "criteria": [
            {"metric": "max", "signal": "rate_error_urad_s", "comparator": "<=", "limit": 10.0}]}]

    project = _check(_data(plant={"rate_lsb_rad_s": 1e-5}, cases=case(profile=[
        {"signal": "accel_m_s2[2]", "kind": "hold", "value": 0.1}]))).firmware.projects[0]
    assert project.devices_on(None) == ["imu"] and project.plant_parameters().rate_range_counts() == 700000
    refused = [
        (_data(devices=["imu-1"]), "reads all the IMUs: no devices"),
        (_data(plant={"stale_steps": 1.5}), "stale_steps must be a whole number, 1 or more"),
        (_data(plant={"accel_lsb_m_s2": 0.0}), "accel_lsb_m_s2 must be more than 0"),
        (_data(cases=case(faults=[{"kind": "sensor_stuck", "unit": 3}])), "unit 3 is not an IMU axis of"),
    ]
    for data, reason in refused:
        with pytest.raises(ScenarioValidationError, match=re.escape(reason)):
            _check(data)


def test_the_wizard_offers_the_imu_by_its_name():
    """Template 23's spacecraft has one IMU, imu-1."""
    from spacemissionstudio.fil import starter

    scenario = _check(_data())
    scenario.firmware = None
    found = [c for c in starter.choices(scenario) if c.kind == "imu"]
    assert [c.label for c in found] == ["smallsat-1: IMU, version 1, imu-1"]
    _, project = starter.new_project(scenario, None, found[0], Path("fw"))
    assert project.id == "smallsat-1-imu"


def test_fil_test_runs_the_imu_cases_and_writes_their_evidence(programs, tmp_path, monkeypatch, capsys):
    """``fil test`` on an IMU project runs two standard cases and writes
    the report with the sensor and its plots."""
    from spacemissionstudio import cli

    root = Path(tempfile.mkdtemp(prefix="smsr")) if _WINDOWS else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "imu_firmware.c").write_text(_REFERENCE.read_text(encoding="utf-8"), encoding="utf-8")
    scenario = tmp_path / "imu.json"
    scenario.write_text(json.dumps(_data()), encoding="utf-8")
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(scenario), "--case", "IMU-01", "--case", "IMU-07", "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "built imu-fw for imu" in out and "IMU-07   PASSED" in out
    report = json.loads((out_dir / "fil_report.json").read_text(encoding="utf-8"))
    assert report["cases"][1]["sensors"] == {"kind": "imu", "names": ["imu-1"]}
    assert "Rate: error of the firmware and of the exact calibration" in (out_dir / "fil_report.html").read_text(
        encoding="utf-8")


def test_a_dispersed_imu_case_runs_its_monte_carlo(programs, tmp_path):
    """A spread gyro bias that the configuration also gives is calibrated
    out in every draw."""
    from spacemissionstudio.schema.firmware import CriterionConfig, DispersionSpec

    case = CaseConfig("D-1", "bench", 1.0, runs=3, seed=2,
                      profile=[SegmentConfig("rate_rad_s[1]", "hold", value=0.2)],
                      dispersions=[DispersionSpec("rate_bias_y_rad_s", "uniform", bounds=[-1e-3, 1e-3])],
                      criteria=[CriterionConfig("max", "rate_error_urad_s", "<=", 20.0, "[urad/s]",
                                                window=[0.02, 1.0])])
    result = _run(programs["reference"], case, tmp_path)
    assert result.verdict == "passed" and result.monte_carlo.passed_runs == 3 and result.monte_carlo.findings == []
