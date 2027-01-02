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
"""The star tracker interface on the sensor bench: Basilisk's
StarTracker, the frames, Basilisk's stComm as the reference and the
cases ST-01 to ST-07 (slice FIL-32, decisions SN-20 to SN-23)."""

import json
import math
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil import codegen
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.schema.firmware import CaseConfig, StarTrackerParameters

ST = get("star_tracker", 1)
_WINDOWS = sys.platform == "win32"
_RATE_NS = 200_000_000  # [ns] 5 Hz
_REFERENCE = Path(__file__).resolve().parent / "data" / "fil" / "sensor_reference" / "st_firmware.c"
_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"

# A naive star tracker firmware: the frame's quaternion as the body's, no checks, always valid.
_NAIVE = r"""
#include <string.h>
#include "fil_star_tracker_v1.h"

void fil_st_init(void)
{
}

void fil_st_reset(const FilStConfig *config, const FilStInputs *inputs)
{
    (void)config;
    (void)inputs;
}

void fil_st_step(const FilStInputs *inputs, FilStOutputs *outputs, FilStTelemetry *telemetry)
{
    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    memcpy(outputs->q_BN, inputs->q_case, sizeof outputs->q_BN);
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
        root = Path(tempfile.mkdtemp(prefix="smst")) if _WINDOWS else tmp_path_factory.mktemp(name)
        source = root / "src"
        source.mkdir()
        (source / "fw.c").write_text(text, encoding="utf-8")
        options = FlagOptions(warnings="embedded", warnings_as_errors=True, libraries=() if _WINDOWS else ("m",))
        result = build(device_spec(source, ST, ("fw.c",), options=options, device="st1", rate_ns=_RATE_NS),
                       finding.selected, root / "builds")
        assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
        built[name] = result.programs["fil_host"]
    return built


def _data(**project) -> dict:
    data = json.loads(next(_TEMPLATES.glob("23_*.json")).read_text(encoding="utf-8"))
    entry = {"id": "st-fw", "name": "Star tracker", "interface": {"kind": "star_tracker", "version": 1},
             "spacecraft": "smallsat-1", "source": {"folder": "fw"}}
    entry.update(project)
    data["firmware"] = {"version": 1, "projects": [entry]}
    return data


def _check(data: dict):
    from spacemissionstudio.schema.scenario import parse_scenario_text

    scenario = parse_scenario_text(json.dumps(data), "test")
    scenario.validate()
    return scenario


def _tracker():
    from spacemissionstudio.fil.sensor_bench import sensors_of

    return sensors_of("star_tracker", 1, _check(_data()).spacecraft[0].sensors)


def _run(program: Path, case: CaseConfig, tmp_path: Path, parameters=None):
    from spacemissionstudio.fil.sensor_cases import run_sensor_case

    return run_sensor_case(case, program, ST, _tracker(), "st1", _RATE_NS, parameters or StarTrackerParameters(),
                           run_dir=tmp_path / case.id)


def _cases() -> dict:
    from spacemissionstudio.fil.library.star_tracker import standard_cases

    return {c.id: c for c in standard_cases()}


def test_the_interface_has_the_signals_of_the_design_and_no_padding():
    """Design section 15.1 P2f: the frames' quaternion, time tag and status
    in, the checked attitude out; no padding."""
    assert (ST.size("config"), ST.size("inputs"), ST.size("outputs"), ST.size("telemetry")) == (40, 40, 24, 32)
    assert [s.name for s in ST.inputs] == ["time_ns", "frame_time_ns", "q_case", "frame_count", "st_status"]
    header = codegen.header(ST)
    assert "#define FIL_ST_STATUS_JUMP (1u << 3)" in header and "float q_BC[4];" in header


def test_the_angle_between_attitudes_ignores_the_sign():
    """A quaternion and its negative are the same attitude; a zero one is
    180 degrees off; a 1 degree turn is 3600 arcseconds."""
    from spacemissionstudio.fil.sensors.star_tracker import angle_arcsec, positive

    half = math.radians(0.5)
    turned = [math.cos(half), 0.0, 0.0, math.sin(half)]
    assert angle_arcsec([1, 0, 0, 0], [-1, 0, 0, 0]) == 0.0
    assert angle_arcsec([1, 0, 0, 0], turned) == pytest.approx(3600.0)
    assert angle_arcsec([0, 0, 0, 0], turned) == 648000.0 and positive([-0.5, 0.5, 0.5, 0.5])[0] == 0.5


def test_the_frames_follow_basilisks_star_tracker(tmp_path, programs):
    """Each frame is Basilisk's quaternion with its time tag and a counter
    one higher; stComm turns it into the body's attitude within the
    noise."""
    result = _run(programs["reference"], _cases()["ST-03"], tmp_path)
    s = result.bench.series
    assert np.array_equal(s["frame_count"], np.arange(1, 31)) and np.allclose(s["frame_time_ns"], s["time_s"] * 1e9, atol=1.0)
    flipped = (s["time_s"] >= 2.0) & (s["time_s"] < 4.0)
    assert np.all(s["q_case[0]"][flipped] < 0.0) and np.all(s["q_case[0]"][~flipped] > 0.0)
    assert np.max(s["ref_error_arcsec"]) < 60.0 and np.max(np.abs(s["excess_error_arcsec"])) < 1.0


def test_each_setting_of_the_star_tracker_reaches_the_sensor(programs, tmp_path):
    """A turned unit without noise still gives the true attitude."""
    given = StarTrackerParameters(mount_yaw_deg=-20.0, mount_pitch_deg=50.0, mount_roll_deg=70.0, noise_scale=0.0)
    s = _run(programs["reference"], _cases()["ST-03"], tmp_path, given).bench.series
    assert np.max(s["ref_error_arcsec"]) < 0.1 and np.max(np.abs(s["excess_error_arcsec"])) < 1.0


def test_the_reference_firmware_needs_the_maths_library(programs):
    """The reference firmware calls acosf, which GCC does not inline: it
    links with the maths library, as a project's build does (decision
    FC-2)."""
    assert "acosf" in _REFERENCE.read_text(encoding="utf-8") and programs["reference"].is_file()


def test_the_reference_firmware_passes_every_standard_case(programs, tmp_path):
    """ST-01 to ST-07 pass with their default limits on template 23's
    star tracker (the reference firmware's promise)."""
    from spacemissionstudio.fil.library import standard_cases

    cases = standard_cases(ST, None)
    assert [c.id for c in cases] == [f"ST-{k:02d}" for k in range(1, 8)]
    for case in cases:
        result = _run(programs["reference"], case, tmp_path)
        # dropped_steps is judged on the host's timing (a deadline on a busy CI runner), as RW-11's is
        failed = [(c.criterion.metric, c.criterion.signal, c.value, c.limit) for c in result.criteria
                  if c.verdict != "passed" and c.criterion.metric != "dropped_steps"]
        assert result.error is None and failed == [], (case.id, result.error, failed)


def test_a_firmware_without_the_mount_or_checks_fails_the_cases_that_say_so(programs, tmp_path):
    """Without the mount the error is the mount's turn; without the sign
    rule the scalar goes negative; without checks nothing is flagged."""
    cases = _cases()
    first = _run(programs["naive"], cases["ST-01"], tmp_path)
    assert first.verdict == "failed" and first.criteria[0].value > 100000.0
    straight = StarTrackerParameters(mount_yaw_deg=0.0, mount_pitch_deg=0.0)
    flipped = _run(programs["naive"], cases["ST-03"], tmp_path, straight)
    assert [c.verdict for c in flipped.criteria] == ["passed", "failed", "passed"]
    for case_id in ("ST-04", "ST-06", "ST-07"):
        assert _run(programs["naive"], cases[case_id], tmp_path).criteria[0].verdict == "no value", case_id


def test_a_jump_between_frames_is_flagged(programs, tmp_path):
    """With a jump limit below the tumble's turn per step every step after
    the first is a jump."""
    tight = StarTrackerParameters(max_jump_deg=0.1)
    result = _run(programs["reference"], _cases()["ST-03"], tmp_path, tight)
    flags = result.bench.series["status_flags"]
    assert flags[0] == 0 and np.all(flags[1:] == 8)


def test_a_star_tracker_project_is_checked_against_the_spacecraft():
    """The project reads the spacecraft's one star tracker: no devices,
    positive limits, faults on one of the four quaternion elements."""
    from spacemissionstudio.schema.base import ScenarioValidationError

    def case(**values) -> list:
        return [{"id": "C", "kind": "bench", "duration_s": 1.0, **values, "criteria": [
            {"metric": "max", "signal": "attitude_error_arcsec", "comparator": "<=", "limit": 10.0}]}]

    project = _check(_data(plant={"max_age_s": 1.0}, cases=case(faults=[
        {"kind": "sensor_off", "unit": 3}]))).firmware.projects[0]
    assert project.devices_on(None) == ["star_tracker"] and project.plant_parameters().max_age_s == 1.0
    refused = [
        (_data(devices=["st-1"]), "reads all the star trackers: no devices"),
        (_data(plant={"norm_tolerance": 0.0}), "norm_tolerance must be more than 0"),
        (_data(cases=case(faults=[{"kind": "sensor_off", "unit": 4}])), "unit 4 is not a quaternion element of"),
        (_data(cases=case(faults=[{"kind": "bit_flip", "signal": "cell_current_A[0]", "bit": 3}])),
         "is not an input of star_tracker"),
        (_data(cases=case(faults=[{"kind": "bit_flip", "signal": "frame_time_ns", "bit": 3}])),
         "signal 'frame_time_ns' must be one of"),
    ]
    for data, reason in refused:
        with pytest.raises(ScenarioValidationError, match=re.escape(reason)):
            _check(data)


def test_the_wizard_offers_the_star_tracker_by_its_name():
    """Template 23's spacecraft has one star tracker, st-1."""
    from spacemissionstudio.fil import starter

    scenario = _check(_data())
    scenario.firmware = None
    found = [c for c in starter.choices(scenario) if c.kind == "star_tracker"]
    assert [c.label for c in found] == ["smallsat-1: Star tracker, version 1, st-1"]
    _, project = starter.new_project(scenario, None, found[0], Path("fw"))
    assert project.id == "smallsat-1-star-tracker"


def test_fil_test_runs_the_star_tracker_cases_and_writes_their_evidence(programs, tmp_path, monkeypatch, capsys):
    """``fil test`` on a star tracker project runs two standard cases and
    writes the report with the sensor and its plots."""
    from spacemissionstudio import cli

    root = Path(tempfile.mkdtemp(prefix="smsr")) if _WINDOWS else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "st_firmware.c").write_text(_REFERENCE.read_text(encoding="utf-8"), encoding="utf-8")
    scenario = tmp_path / "st.json"
    scenario.write_text(json.dumps(_data()), encoding="utf-8")
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(scenario), "--case", "ST-03", "--case", "ST-07", "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "built st-fw for star_tracker" in out and "ST-07    PASSED" in out
    report = json.loads((out_dir / "fil_report.json").read_text(encoding="utf-8"))
    assert report["cases"][1]["sensors"] == {"kind": "star_tracker", "names": ["st-1"]}
    assert "Attitude: error of the firmware and of stComm" in (out_dir / "fil_report.html").read_text(
        encoding="utf-8")
