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
"""The magnetometer interface on the sensor bench: Basilisk's
Magnetometer (TAM), the converter's counts, the exact calibration as the
reference and the cases TAM-01 to TAM-07 (slice FIL-32, decisions SN-11
to SN-15)."""

import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil import codegen
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.schema.firmware import BenchFault, CaseConfig, CriterionConfig, MagnetometerParameters

TAM = get("magnetometer", 1)
_WINDOWS = sys.platform == "win32"
_RATE_NS = 100_000_000  # [ns] 10 Hz
_REFERENCE = Path(__file__).resolve().parent / "data" / "fil" / "sensor_reference" / "tam_firmware.c"
_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"

# A naive magnetometer firmware: the counts times the scale, no offset, no rotation, always valid.
_NAIVE = r"""
#include <string.h>
#include "fil_magnetometer_v1.h"

static FilTamConfig cfg;

void fil_tam_init(void)
{
}

void fil_tam_reset(const FilTamConfig *config, const FilTamInputs *inputs)
{
    (void)inputs;
    cfg = *config;
}

void fil_tam_step(const FilTamInputs *inputs, FilTamOutputs *outputs, FilTamTelemetry *telemetry)
{
    uint32_t i;
    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    for (i = 0u; i < 3u; ++i) {
        outputs->field_B_T[i] = (float)inputs->field_counts[i] * cfg.lsb_T[i];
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
        root = Path(tempfile.mkdtemp(prefix="smsm")) if _WINDOWS else tmp_path_factory.mktemp(name)
        source = root / "src"
        source.mkdir()
        (source / "fw.c").write_text(text, encoding="utf-8")
        options = FlagOptions(warnings="embedded", warnings_as_errors=True)
        result = build(device_spec(source, TAM, ("fw.c",), options=options, device="tam1", rate_ns=_RATE_NS),
                       finding.selected, root / "builds")
        assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
        built[name] = result.programs["fil_host"]
    return built


def _data(**project) -> dict:
    data = json.loads(next(_TEMPLATES.glob("23_*.json")).read_text(encoding="utf-8"))
    entry = {"id": "tam-fw", "name": "Magnetometer", "interface": {"kind": "magnetometer", "version": 1},
             "spacecraft": "smallsat-1", "source": {"folder": "fw"}}
    entry.update(project)
    data["firmware"] = {"version": 1, "projects": [entry]}
    return data


def _with_sensors(change) -> dict:
    data = _data()
    sc = next(s for s in data["spacecraft"] if s["name"] == "smallsat-1")
    sc["sensors"] = change(sc["sensors"])
    return data


def _check(data: dict):
    from spacemissionstudio.schema.scenario import parse_scenario_text

    scenario = parse_scenario_text(json.dumps(data), "test")
    scenario.validate()
    return scenario


def _magnetometer():
    from spacemissionstudio.fil.sensor_bench import sensors_of

    return sensors_of("magnetometer", 1, _check(_data()).spacecraft[0].sensors)


def _run(program: Path, case: CaseConfig, tmp_path: Path, parameters=None):
    from spacemissionstudio.fil.sensor_cases import run_sensor_case

    return run_sensor_case(case, program, TAM, _magnetometer(), "tam1", _RATE_NS,
                           parameters or MagnetometerParameters(), run_dir=tmp_path / case.id)


def _cases() -> dict:
    from spacemissionstudio.fil.library.magnetometer import standard_cases

    return {c.id: c for c in standard_cases()}


def test_the_interface_has_the_signals_of_the_design_and_no_padding():
    """Design section 15.1 P2d: raw counts in, the calibrated field out;
    the calibration is in the configuration; no padding."""
    assert (TAM.size("config"), TAM.size("inputs"), TAM.size("outputs"), TAM.size("telemetry")) == (80, 24, 20, 32)
    assert [s.name for s in TAM.inputs] == ["time_ns", "field_counts", "sample_count"]
    header = codegen.header(TAM)
    assert "int32_t field_counts[3];" in header and "#define FIL_TAM_STATUS_STALE (1u << 2)" in header


def test_a_bit_flip_of_a_signed_count_stays_a_signed_count():
    """Bit 31 of an int32 count makes it negative; a sample counter's
    flip stays unsigned."""
    from spacemissionstudio.fil.faults import flip_bit

    assert flip_bit("field_counts[1]", 5, 31) == 5 - 2**31
    assert flip_bit("field_counts[0]", -1, 0) == -2
    assert flip_bit("sample_count", 0, 31) == 2**31


def test_a_fault_on_one_axis_leaves_the_sample_counter_alone():
    """``sensor_off`` with a ``unit`` zeroes that axis only; without one
    it zeroes each axis and the counter, and ``sensor_stuck`` holds
    both."""
    from spacemissionstudio.fil.faults import SensorFaults

    readings = ("field_counts", "sample_count")
    one = SensorFaults((BenchFault("sensor_off", start_s=0.0, unit=2),), readings)
    assert one.inputs(0.0, {"field_counts": [1, 2, 3], "sample_count": 7}, 0.1) == {"field_counts": [1, 2, 0],
                                                                                      "sample_count": 7}
    every = SensorFaults((BenchFault("sensor_stuck", start_s=0.0),), readings)
    every.inputs(0.0, {"field_counts": [1, 2, 3], "sample_count": 7}, 0.1)
    assert every.inputs(0.1, {"field_counts": [4, 5, 6], "sample_count": 8}, 0.1) == {"field_counts": [1, 2, 3],
                                                                                        "sample_count": 7}


def test_the_counts_follow_basilisks_magnetometer(tmp_path, programs):
    """Each step's counts are Basilisk's sensor-frame field over the
    converter's step: the reference calibration then lands within the
    noise of the truth, turned by the mount."""
    result = _run(programs["reference"], _cases()["TAM-02"], tmp_path)
    s = result.bench.series
    counts = np.stack([s[f"field_counts[{i}]"] for i in range(3)], axis=1)
    p = MagnetometerParameters()
    assert np.all(counts == np.round(counts)) and np.max(np.abs(counts)) < p.range_counts()
    true_B = np.stack([s[f"field_true_B_T[{i}]"] for i in range(3)], axis=1)
    assert np.linalg.norm(true_B, axis=1) == pytest.approx(np.linalg.norm([2e-5, -3e-5, 1e-5]))
    assert np.max(s["ref_error_nT"]) < 10.0 and np.max(np.abs(s["excess_error_nT"])) < 0.01


def test_each_setting_of_the_magnetometer_reaches_the_sensor_and_the_firmware(programs, tmp_path):
    """With another step, other offsets and a turned unit the calibrated field still is the truth, within a step of the
    converter without noise. A converter never counts past its range, and the limits of a likely field are told."""
    from spacemissionstudio.fil.sensors.magnetometer import MagnetometerKit

    given = {"lsb_T": 2.0e-8, "offset_x_T": -1.0e-6, "offset_y_T": 3.0e-6, "offset_z_T": 2.0e-6, "mount_yaw_deg": 10.0,
             "mount_pitch_deg": 25.0, "mount_roll_deg": -50.0, "noise_scale": 0.0, "field_min_T": 1.0e-5, "field_max_T": 9.0e-5}
    s = _run(programs["reference"], _cases()["TAM-02"], tmp_path, MagnetometerParameters(**given)).bench.series
    assert np.max(s["ref_error_nT"]) < 20.0 and np.max(np.abs(s["excess_error_nT"])) < 0.01
    config = MagnetometerKit(_magnetometer(), MagnetometerParameters(**given), 1).config(_RATE_NS)
    assert (config["lsb_T"], config["field_min_T"], config["field_max_T"]) == ([2.0e-8] * 3, 1.0e-5, 9.0e-5)
    low = MagnetometerParameters(**given, range_T=1.0e-5)
    s = _run(programs["reference"], _cases()["TAM-02"], tmp_path / "low", low).bench.series
    assert max(np.abs(s[f"field_counts[{i}]"]).max() for i in range(3)) == low.range_counts() == 500


def test_the_reference_firmware_passes_every_standard_case(programs, tmp_path):
    """TAM-01 to TAM-07 pass with their default limits on template 23's
    magnetometer (the reference firmware's promise)."""
    from spacemissionstudio.fil.library import standard_cases

    cases = standard_cases(TAM, None)
    assert [c.id for c in cases] == [f"TAM-{k:02d}" for k in range(1, 8)]
    for case in cases:
        result = _run(programs["reference"], case, tmp_path)
        # dropped_steps is judged on the host's timing (a deadline on a busy CI runner), as RW-11's is
        failed = [(c.criterion.metric, c.criterion.signal, c.value, c.limit) for c in result.criteria
                  if c.verdict != "passed" and c.criterion.metric != "dropped_steps"]
        assert result.error is None and failed == [], (case.id, result.error, failed)


def test_a_firmware_without_calibration_or_checks_fails_the_cases_that_say_so(programs, tmp_path):
    """Without the offset and the mount the error is microteslas; without
    checks a saturated, weak or stale field stays valid."""
    cases = _cases()
    first = _run(programs["naive"], cases["TAM-01"], tmp_path)
    assert first.verdict == "failed" and first.criteria[0].value > 1000.0
    for case_id in ("TAM-03", "TAM-04", "TAM-06", "TAM-07"):
        assert _run(programs["naive"], cases[case_id], tmp_path).criteria[0].verdict == "no value", case_id


def test_the_mount_and_offset_reach_the_firmware(programs, tmp_path):
    """A magnetometer mounted straight with no offset gives the naive
    firmware a field within its limit: the reference's numbers come from
    the configuration, not from fixed values."""
    straight = MagnetometerParameters(offset_x_T=0.0, offset_y_T=0.0, offset_z_T=0.0, mount_yaw_deg=0.0,
                                      mount_roll_deg=0.0)
    assert _run(programs["naive"], _cases()["TAM-01"], tmp_path, straight).verdict == "passed"
    assert _run(programs["reference"], _cases()["TAM-02"], tmp_path, straight).verdict == "passed"


def test_a_magnetometer_project_is_checked_against_the_spacecraft():
    """The project reads the spacecraft's one magnetometer: no devices,
    plausible plant values, faults on one of its three axes."""
    from spacemissionstudio.schema.base import ScenarioValidationError

    def case(**values) -> list:
        return [{"id": "C", "kind": "bench", "duration_s": 1.0, **values, "criteria": [
            {"metric": "max", "signal": "field_error_nT", "comparator": "<=", "limit": 10.0}]}]

    project = _check(_data(plant={"lsb_T": 1e-8}, cases=case(faults=[
        {"kind": "sensor_off", "unit": 2}]))).firmware.projects[0]
    assert project.devices_on(None) == ["magnetometer"] and project.plant_parameters().range_counts() == 80000
    twice = _with_sensors(lambda sensors: sensors + [dict(next(s for s in sensors if s["kind"] == "magnetometer"),
                                                          name="mag-2")])
    refused = [
        (_data(devices=["mag-1"]), "reads all the magnetometers: no devices"),
        (_data(plant={"field_min_T": 1e-4}), "field_min_T must be 0 or more and less than field_max_T"),
        (_data(plant={"lsb_T": 1e-15}), "range_T must be more than 0 and less than 2^31 counts"),
        (twice, "reads one magnetometer; spacecraft 'smallsat-1' has 2"),
        (_data(cases=case(faults=[{"kind": "sensor_off", "unit": 3}])), "unit 3 is not a magnetometer axis of"),
        (_data(cases=case(faults=[{"kind": "bit_flip", "signal": "cell_current_A[0]", "bit": 3}])),
         "is not an input of magnetometer"),
    ]
    for data, reason in refused:
        with pytest.raises(ScenarioValidationError, match=re.escape(reason)):
            _check(data)


def test_the_wizard_offers_the_magnetometer_by_its_name():
    """Template 23's spacecraft has one magnetometer, mag-1."""
    from spacemissionstudio.fil import starter

    scenario = _check(_data())
    scenario.firmware = None
    found = [c for c in starter.choices(scenario) if c.kind == "magnetometer"]
    assert [c.label for c in found] == ["smallsat-1: Magnetometer, version 1, mag-1"]
    _, project = starter.new_project(scenario, None, found[0], Path("fw"))
    assert project.id == "smallsat-1-magnetometer"


def test_fil_test_runs_the_magnetometer_cases_and_writes_their_evidence(programs, tmp_path, monkeypatch, capsys):
    """``fil test`` on a magnetometer project runs two standard cases and
    writes the report with the sensor and its plots."""
    from spacemissionstudio import cli

    root = Path(tempfile.mkdtemp(prefix="smsr")) if _WINDOWS else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "tam_firmware.c").write_text(_REFERENCE.read_text(encoding="utf-8"), encoding="utf-8")
    scenario = tmp_path / "tam.json"
    scenario.write_text(json.dumps(_data()), encoding="utf-8")
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(scenario), "--case", "TAM-01", "--case", "TAM-06", "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "built tam-fw for magnetometer" in out and "TAM-06   PASSED" in out
    report = json.loads((out_dir / "fil_report.json").read_text(encoding="utf-8"))
    assert report["cases"][1]["sensors"] == {"kind": "magnetometer", "names": ["mag-1"]}
    assert "Field: error of the firmware and of the exact calibration" in (out_dir / "fil_report.html").read_text(
        encoding="utf-8")


def test_a_criterion_scaled_by_a_thrust_is_an_error(programs, tmp_path):
    """The magnetometer, like every sensor, has only the period as a
    scale."""
    criterion = CriterionConfig("max", "field_error_nT", "<=", 1.0, "[nT]", scale="thrust_max")
    result = _run(programs["reference"], CaseConfig("X-1", "bench", 1.0, criteria=[criterion]), tmp_path)
    assert result.verdict == "error" and "no thrust max" in result.error
