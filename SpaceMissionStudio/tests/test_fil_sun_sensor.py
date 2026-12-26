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
"""The sensor bench (truth, faults, the case runner) and the Sun sensor
interface on it: Basilisk's coarseSunSensor cells, cssWlsEst as the
reference and the cases CSS-01 to CSS-07 (slice FIL-32, decisions SN-1
to SN-10)."""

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
from spacemissionstudio.schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig, SunSensorParameters

CSS = get("sun_sensor", 1)
_WINDOWS = sys.platform == "win32"
_RATE_NS = 200_000_000  # [ns] 5 Hz
_REFERENCE = Path(__file__).resolve().parent / "data" / "fil" / "sensor_reference" / "sun_firmware.c"
_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"

# A naive Sun sensor firmware: the currents times the normals, always valid, no flags.
_NAIVE = r"""
#include <math.h>
#include <string.h>
#include "fil_sun_sensor_v1.h"

static FilCssConfig cfg;

void fil_css_init(void)
{
}

void fil_css_reset(const FilCssConfig *config, const FilCssInputs *inputs)
{
    (void)inputs;
    cfg = *config;
}

void fil_css_step(const FilCssInputs *inputs, FilCssOutputs *outputs, FilCssTelemetry *telemetry)
{
    float s[3] = {0.0f, 0.0f, 0.0f};
    float norm;
    uint32_t cell, i;
    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    for (cell = 0u; cell < cfg.num_cells; ++cell) {
        for (i = 0u; i < 3u; ++i) {
            s[i] += inputs->cell_current_A[cell] * cfg.normal_B[3u * cell + i];
        }
    }
    norm = sqrtf(s[0] * s[0] + s[1] * s[1] + s[2] * s[2]);
    for (i = 0u; i < 3u; ++i) {
        outputs->sun_vector_B[i] = norm > 0.0f ? s[i] / norm : 0.0f;
    }
    outputs->valid = 1u;
    outputs->cells_used = cfg.num_cells;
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
        root = Path(tempfile.mkdtemp(prefix="smss")) if _WINDOWS else tmp_path_factory.mktemp(name)
        source = root / "src"
        source.mkdir()
        (source / "fw.c").write_text(text, encoding="utf-8")
        options = FlagOptions(warnings="embedded", warnings_as_errors=True)
        result = build(device_spec(source, CSS, ("fw.c",), options=options, device="css1", rate_ns=_RATE_NS),
                       finding.selected, root / "builds")
        assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
        built[name] = result.programs["fil_host"]
    return built


def _data(prefix: str = "23", **project) -> dict:
    data = json.loads(next(_TEMPLATES.glob(f"{prefix}_*.json")).read_text(encoding="utf-8"))
    sc = next(s for s in data["spacecraft"] if any(x["kind"] == "coarse_sun_sensor" for x in s["sensors"]))
    entry = {"id": "css-fw", "name": "Sun sensors", "interface": {"kind": "sun_sensor", "version": 1},
             "spacecraft": sc["name"], "source": {"folder": "fw"}}
    entry.update(project)
    data["firmware"] = {"version": 1, "projects": [entry]}
    return data


def _without_cells() -> dict:
    data = _data()
    sc = next(s for s in data["spacecraft"] if s["name"] == data["firmware"]["projects"][0]["spacecraft"])
    sc["sensors"] = [x for x in sc["sensors"] if x["kind"] != "coarse_sun_sensor"]
    return data


def _check(data: dict):
    from spacemissionstudio.schema.scenario import parse_scenario_text

    scenario = parse_scenario_text(json.dumps(data), "test")
    scenario.validate()
    return scenario


def _cells():
    from spacemissionstudio.fil.sensor_bench import sensors_of

    return sensors_of("coarse_sun_sensor", 8, _check(_data()).spacecraft[0].sensors)


def _run(program: Path, case: CaseConfig, tmp_path: Path):
    from spacemissionstudio.fil.sensor_cases import run_sensor_case

    return run_sensor_case(case, program, CSS, _cells(), "css1", _RATE_NS, SunSensorParameters(),
                           run_dir=tmp_path / case.id)


# ---- the shared sensor bench ----------------------------------------------------------------------------------

def test_the_truth_turns_exactly_at_the_body_rate():
    """A body turning at a constant rate for a whole turn comes back to
    where it started, and a quarter turn about z moves the inertial x
    axis to body -y; the accumulated velocity integrates the acceleration."""
    from spacemissionstudio.fil.sensor_bench import Kinematics, turned

    dcm = np.eye(3)
    for _ in range(100):
        dcm = turned(dcm, np.array([0.0, 0.0, 2.0 * math.pi]), 0.01)
    assert np.allclose(dcm, np.eye(3), atol=1e-12)
    quarter = turned(np.eye(3), np.array([0.0, 0.0, math.pi / 2.0]), 1.0)
    assert np.allclose(quarter @ [1.0, 0.0, 0.0], [0.0, -1.0, 0.0])
    kinematics = Kinematics(lambda t: {"accel_m_s2[0]": 0.5, "rate_rad_s[2]": 0.1})
    for k in range(11):
        truth = kinematics.at(0.1 * k, 0.1)
    assert truth.dv_B[0] == pytest.approx(0.5) and truth.sun_B @ [1.0, 0.0, 0.0] == pytest.approx(math.cos(0.1))


def test_the_sensor_faults_act_on_the_named_readings():
    """``sensor_off`` zeroes one element (or each), ``sensor_stuck`` keeps
    the values of its start, a bit flip hits one element for one step;
    the rows count the steps each acted."""
    from spacemissionstudio.fil.faults import SensorFaults

    faults = SensorFaults((BenchFault("sensor_off", start_s=0.1, end_s=0.3, unit=1), BenchFault("sensor_stuck", start_s=0.2),
                           BenchFault("bit_flip", start_s=0.0, signal="cell_current_A[2]", bit=31)), ("cell_current_A",))
    seen = [faults.inputs(0.1 * k, {"cell_current_A": [k, 2.0 * k, 3.0 * k]}, 0.1)["cell_current_A"] for k in range(5)]
    assert seen[0] == [0.0, 0.0, -0.0] and seen[1] == [1.0, 0.0, 3.0]
    assert seen[2] == [2.0, 0.0, 6.0] and seen[4] == [2.0, 0.0, 6.0]  # stuck from 0.2 s with rod 1 off then
    assert [row["steps_applied"] for row in faults.rows()] == [2, 3, 1]


def test_the_cells_come_from_the_scenario_and_their_number_is_checked():
    """One to eight ``coarse_sun_sensor`` sensors; none is refused."""
    from spacemissionstudio.fil.sensor_bench import sensors_of

    assert _cells().count == 6
    with pytest.raises(ValueError, match="1 to 8 coarse sun sensor"):
        sensors_of("coarse_sun_sensor", 8, [])


def test_a_sensor_scale_is_the_period_and_the_others_are_refused():
    """``period`` is the device period; an actuator's scale has no
    meaning for a sensor."""
    from spacemissionstudio.fil.sensor_cases import scale_of

    assert scale_of("period", _RATE_NS) == pytest.approx(0.2) and scale_of("", _RATE_NS) == 1.0
    with pytest.raises(ValueError, match="have no thrust max"):
        scale_of("thrust_max", _RATE_NS)


# ---- the Sun sensors --------------------------------------------------------------------------------------------

def test_the_interface_has_the_signals_of_the_design_and_no_padding():
    """Design section 15.1 P2c: the cell currents in; the Sun's direction
    and its validity out; the structs are free of padding."""
    assert (CSS.size("config"), CSS.size("inputs"), CSS.size("outputs"), CSS.size("telemetry")) == (144, 40, 24, 32)
    assert [s.name for s in CSS.outputs] == ["sun_vector_B", "valid", "cells_used", "status_flags"]
    header = codegen.header(CSS)
    assert "#define FIL_CSS_STATUS_NO_SUN (1u << 0)" in header and "float normal_B[24];" in header


def test_the_reference_firmware_passes_every_standard_case(programs, tmp_path):
    """CSS-01 to CSS-07 pass with their default limits on template 23's
    six cells (the reference firmware's promise)."""
    from spacemissionstudio.fil.library import standard_cases

    cases = standard_cases(CSS, None)
    assert [c.id for c in cases] == [f"CSS-{k:02d}" for k in range(1, 8)]
    for case in cases:
        result = _run(programs["reference"], case, tmp_path)
        # dropped_steps is judged on the host's timing (a deadline on a busy CI runner), as RW-11's is
        failed = [(c.criterion.metric, c.criterion.signal, c.value, c.limit, c.note) for c in result.criteria
                  if c.verdict != "passed" and c.criterion.metric != "dropped_steps"]
        assert result.error is None and failed == [], (case.id, result.error, failed)


def test_the_reference_firmware_agrees_with_cssWlsEst(programs, tmp_path):  # noqa: N802 -- Basilisk's name
    """On a slow tumble the reference firmware's direction is Basilisk's
    cssWlsEst's to within 0.01 degrees at each step."""
    from spacemissionstudio.fil.library.sun_sensor import standard_cases

    result = _run(programs["reference"], standard_cases()[1], tmp_path)
    s = result.bench.series
    assert result.verdict == "passed" and len(s["time_s"]) == 600
    assert np.max(np.abs(s["excess_error_deg"])) < 0.01
    assert np.max(s["wls_error_deg"]) > 10.0  # one cell near each face's normal: the geometry's error


def test_a_firmware_without_checks_fails_the_cases_that_say_so(programs, tmp_path):
    """The naive firmware stays valid in the shadow, never flags a lone
    cell, and follows a huge current to that cell's normal."""
    from spacemissionstudio.fil.library.sun_sensor import standard_cases

    cases = {c.id: c for c in standard_cases()}
    assert _run(programs["naive"], cases["CSS-01"], tmp_path).verdict == "passed"
    eclipse = _run(programs["naive"], cases["CSS-03"], tmp_path)
    assert [c.verdict for c in eclipse.criteria][:2] == ["no value", "failed"]
    assert _run(programs["naive"], cases["CSS-04"], tmp_path).criteria[0].verdict == "no value"
    flipped = _run(programs["naive"], cases["CSS-07"], tmp_path)
    assert flipped.criteria[1].verdict == "failed" and flipped.criteria[1].value > 40.0  # the flipped cell wins


def test_a_case_with_an_actuators_scale_or_fault_is_an_error_not_a_verdict(programs, tmp_path):
    """A limit scaled by a thrust, and a fault of the thrusters, end the
    case with an error before the program starts."""
    criterion = CriterionConfig("max", "sun_error_deg", "<=", 1.0, "[deg]", scale="thrust_max")
    scaled = _run(programs["reference"], CaseConfig("X-1", "bench", 1.0, criteria=[criterion]), tmp_path)
    assert scaled.verdict == "error" and "no thrust max" in scaled.error
    faulted = CaseConfig("X-2", "bench", 1.0, criteria=[CriterionConfig("max", "status_flags", "<=", 0.0)],
                         faults=[BenchFault("valve_stuck_open")])
    assert "valve_stuck_open is not a fault of the sensors" in _run(programs["reference"], faulted, tmp_path).error


def test_a_dispersed_sun_sensor_case_runs_its_monte_carlo(programs, tmp_path):
    """A case with a spread noise runs each draw through the shared Monte
    Carlo with its own seed: every run passes, and the state and
    determinism checks find nothing."""
    from spacemissionstudio.schema.firmware import DispersionSpec

    case = CaseConfig("D-1", "bench", 4.0, runs=3, seed=5,
                      profile=[SegmentConfig(f"sun_N[{i}]", "hold", value=1.0) for i in range(3)],
                      dispersions=[DispersionSpec("noise_scale", "uniform", bounds=[0.5, 2.0])],
                      criteria=[CriterionConfig("max", "sun_error_deg", "<=", 3.0, "[deg]")])
    result = _run(programs["reference"], case, tmp_path)
    mc = result.monte_carlo
    assert result.verdict == "passed" and len(mc.runs) == 3 and mc.passed_runs == 3 and mc.findings == []


# ---- the project, the wizard's choice and the command line ---------------------------------------------------------

def test_a_sun_sensor_project_is_checked_against_the_spacecraft():
    """A Sun sensor project reads all of its spacecraft's 1 to 8 cells: it
    names no devices, its plant holds the cells' values, its profile may
    set the truth, and its faults name a cell it has."""
    from spacemissionstudio.schema.base import ScenarioValidationError

    def case(**values) -> list:
        return [{"id": "C", "kind": "bench", "duration_s": 1.0, **values, "criteria": [
            {"metric": "max", "signal": "sun_error_deg", "comparator": "<=", "limit": 1.0}]}]

    project = _check(_data(plant={"noise_scale": 0.0}, cases=case(profile=[
        {"signal": "rate_rad_s[2]", "kind": "hold", "value": 0.1}]))).firmware.projects[0]
    assert project.devices_on(None) == ["sun_sensors"] and project.plant_parameters().noise_scale == 0.0
    refused = [
        (_data(devices=["css-1"]), "reads all the Sun sensor cells: no devices"),
        (_data(plant={"full_sun_current_A": 0.0}), "full_sun_current_A must be more than 0"),
        (_without_cells(), "1 to 8 Sun sensor cells; spacecraft"),
        (_data(cases=case(profile=[{"signal": "dipole_cmd_Am2[0]", "kind": "hold", "value": 1.0}])),
         "is not an input of the interface"),
        (_data(cases=case(faults=[{"kind": "sensor_off", "unit": 6}])), "unit 6 is not a Sun sensor cell of"),
        (_data(cases=case(faults=[{"kind": "coil_open"}])), "is not a fault of sun_sensor"),
    ]
    for data, reason in refused:
        with pytest.raises(ScenarioValidationError, match=re.escape(reason)):
            _check(data)


def test_the_wizard_offers_the_sun_sensors_and_names_their_project():
    """A spacecraft with six cells gets the Sun sensor choice."""
    from spacemissionstudio.fil import starter

    scenario = _check(_data())
    scenario.firmware = None
    found = [c for c in starter.choices(scenario) if c.kind == "sun_sensor"]
    assert [c.label for c in found] == ["smallsat-1: Sun sensors, version 1, 6 Sun sensor cells"]
    _, project = starter.new_project(scenario, None, found[0], Path("fw"))
    assert project.id == "smallsat-1-sun-sensors"


def test_fil_test_runs_the_sun_sensor_cases_and_writes_their_evidence(programs, tmp_path, monkeypatch, capsys):
    """``fil test`` on a Sun sensor project builds the firmware, runs two
    standard cases on template 23's cells and writes the report with
    the sensors and their plots."""
    from spacemissionstudio import cli

    root = Path(tempfile.mkdtemp(prefix="smsr")) if _WINDOWS else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "sun_firmware.c").write_text(_REFERENCE.read_text(encoding="utf-8"), encoding="utf-8")
    scenario = tmp_path / "cells.json"
    scenario.write_text(json.dumps(_data()), encoding="utf-8")
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(scenario), "--case", "CSS-01", "--case", "CSS-03", "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "built css-fw for sun_sensors" in out and "CSS-03   PASSED" in out
    report = json.loads((out_dir / "fil_report.json").read_text(encoding="utf-8"))
    assert report["cases"][1]["sensors"]["kind"] == "coarse_sun_sensor" and "wheel" not in report["cases"][1]
    page = (out_dir / "fil_report.html").read_text(encoding="utf-8")
    assert "Sun direction: error of the firmware and of cssWlsEst" in page
