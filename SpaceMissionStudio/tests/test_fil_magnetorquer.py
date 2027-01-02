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
"""The magnetorquer interface, its coil plant, its bench on Basilisk's
``MtbEffector`` and the cases MTB-01 to MTB-09 (slice FIL-30, decisions
MT-1 to MT-8)."""

import math
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil import codegen
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.fil.plants.mtb_drive import DRIVE_CURRENT, DRIVE_OFF, DRIVE_PWM, CoilDrive
from spacemissionstudio.schema.firmware import CaseConfig, CoilParameters, CriterionConfig, SegmentConfig
from spacemissionstudio.schema.scenario import ActuatorConfig

MTB = get("magnetorquer", 1)
_WINDOWS = sys.platform == "win32"
_RATE_NS = 20_000_000  # [ns] 50 Hz
_REFERENCE = Path(__file__).resolve().parent / "data" / "fil" / "mtb_reference" / "mtb_firmware.c"


def test_the_interface_has_the_signals_of_the_design_and_no_padding():
    """Design section 15.1 P2a: the dipole command, the field and the bus
    in; the duty and polarity or the current set point of each rod out;
    the structs are free of padding and the header names the modes."""
    assert (MTB.size("config"), MTB.size("inputs"), MTB.size("outputs"), MTB.size("telemetry")) == (56, 56, 44, 44)
    assert [s.name for s in MTB.outputs] == ["drive_mode", "duty", "polarity", "current_cmd_A", "status_flags"]
    assert {s.name for s in MTB.inputs} >= {"dipole_cmd_Am2", "field_meas_T", "bus_voltage_V", "coil_current_meas_A"}
    header = codegen.header(MTB)
    for macro in ("FIL_MTB_DRIVE_PWM 1u", "FIL_MTB_STATUS_SATURATION (1u << 0)", "FIL_MTB_RODS_MAX 3u"):
        assert f"#define {macro}" in header
    assert "float dipole_cmd_Am2[3];" in header


def test_the_coil_follows_the_pwm_average_and_its_resistance_follows_the_temperature():
    """The steady current is polarity * duty * V_bus / R(T); a hot coil
    carries less for the same duty; the dipole is k_m times the mean
    current, clamped at the rod's largest dipole."""
    coil = CoilParameters(dipole_per_amp_Am2_per_A=2.0)
    drive = CoilDrive(coil, 0.2)
    for _ in range(5):
        done = drive.step(DRIVE_PWM, 0.4, -1, 0.0, 0.02, 5.0, 20.0)
    assert done.current_A == pytest.approx(-0.4 * 5.0 / 40.0)
    assert done.dipole_Am2 == pytest.approx(2.0 * done.mean_current_A)
    for _ in range(5):
        hot = drive.step(DRIVE_PWM, 0.4, -1, 0.0, 0.02, 5.0, 70.0)
    assert hot.current_A == pytest.approx(-2.0 / (40.0 * (1.0 + 0.00393 * 50.0)))
    full = drive.step(DRIVE_PWM, 1.5, 1, 0.0, 0.02, 5.0, 20.0)
    assert set(full.limits) == {"duty", "current", "saturation"} and full.dipole_Am2 == 0.2
    assert drive.step(DRIVE_OFF, 1.0, 1, 0.0, 0.02, 5.0, 20.0).current_A == 0.0


def test_the_current_mode_follows_its_set_point_within_the_bus():
    """Drive mode 2 follows the set point at once (no lag), within the
    driver's limit and what the bus can push through the coil."""
    drive = CoilDrive(CoilParameters(current_max_A=0.5), 1.0)
    assert drive.step(DRIVE_CURRENT, 0.0, 0, 0.05, 0.02, 5.0, 20.0).current_A == pytest.approx(0.05)
    low = drive.step(DRIVE_CURRENT, 0.0, 0, 0.2, 0.02, 4.0, 20.0)
    assert low.current_A == pytest.approx(4.0 / 40.0) and low.limits == ("bus headroom",)
    with pytest.raises(ValueError, match="coil_resistance_ohm must be more than 0"):
        CoilDrive(CoilParameters(coil_resistance_ohm=0.0), 0.2)


def test_each_setting_of_the_coil_reaches_the_firmware_or_the_coil():
    """With values of their own: what the firmware is told, and the resistance of a coil at 70 degC."""
    from spacemissionstudio.fil.mtb_bench import MtbBenchSetup, _config

    told = {"coil_resistance_ohm": 30.0, "coil_inductance_H": 0.02, "resistance_tempco_per_K": 0.005, "current_max_A": 0.3,
            "pwm_frequency_hz": 25000.0}
    coil = CoilParameters(dipole_per_amp_Am2_per_A=1.5, duty_max=0.8, **told)
    config = _config(MtbBenchSetup(Path("none"), MTB, _rods(), "mtb1", _RATE_NS, 1.0, coil=coil), _RATE_NS)
    assert {name: config[name] for name in told} == told
    assert config["dipole_per_amp_Am2_per_A"][:3] == [1.5] * 3
    drive = CoilDrive(coil, 1.0)
    for _ in range(5):
        hot = drive.step(DRIVE_PWM, 1.0, 1, 0.0, 0.02, 5.0, 70.0)
    assert hot.current_A == pytest.approx(0.8 * 5.0 / (30.0 * (1.0 + 0.005 * 50.0)))


def test_the_rods_come_from_the_scenario_and_their_number_is_checked():
    """One to three ``magnetic_torque_rod`` actuators, each with a unit
    axis and its largest dipole; none or a fourth is refused."""
    from spacemissionstudio.fil.mtb_bench import rods_of

    rods = rods_of([_rod("x", [2.0, 0.0, 0.0], 0.2), _rod("y", [0.0, 1.0, 0.0], 0.3),
                    ActuatorConfig(kind="reaction_wheel", name="rw", params={})])
    assert rods.axes == ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)) and rods.dipole_max_Am2 == (0.2, 0.3)
    with pytest.raises(ValueError, match="1 to 3 torque rods, not 0"):
        rods_of([])
    with pytest.raises(ValueError, match="not 4"):
        rods_of([_rod(str(i), [1.0, 0.0, 0.0], 0.1) for i in range(4)])


def test_a_dipole_scale_is_the_named_rods_and_the_wheel_scales_are_refused():
    """``dipole_max`` is the largest dipole of the rod the index names, or
    of the largest rod; ``torque_max`` has no meaning for the rods."""
    from spacemissionstudio.fil.mtb_bench import Rods
    from spacemissionstudio.fil.mtb_cases import scale_of

    rods = Rods(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)), (0.2, 0.3))
    coil = CoilParameters()
    assert scale_of("dipole_max", "dipole_Am2[1]", rods, coil) == 0.3
    assert scale_of("dipole_max", "torque_Nm[2]", rods, coil) == 0.3
    assert scale_of("current_max", "coil_current_A[0]", rods, coil) == coil.current_max_A
    with pytest.raises(ValueError, match="names rod 2, but the spacecraft has 2 rod"):
        scale_of("dipole_max", "dipole_cmd_Am2[2]", rods, coil)
    with pytest.raises(ValueError, match="has no torque max"):
        scale_of("torque_max", "dipole_Am2[0]", rods, coil)


def _rod(name: str, axis: list, dipole: float) -> ActuatorConfig:
    return ActuatorConfig(kind="magnetic_torque_rod", name=name, params={"gtHat_B": axis, "max_dipole_a_m2": dipole})


# ---- on the bench, with a compiler ----------------------------------------------------------------------------

# A naive driver: the duty from the nominal resistance and a fixed 5 V bus, no timeout.
_NAIVE = r"""
#include <string.h>
#include "fil_magnetorquer_v1.h"

static FilMtbConfig cfg;

void fil_mtb_init(void)
{
}

void fil_mtb_reset(const FilMtbConfig *config, const FilMtbInputs *inputs)
{
    (void)inputs;
    cfg = *config;
}

void fil_mtb_step(const FilMtbInputs *inputs, FilMtbOutputs *outputs, FilMtbTelemetry *telemetry)
{
    uint32_t rod;
    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    outputs->drive_mode = FIL_MTB_DRIVE_PWM;
    for (rod = 0u; rod < cfg.num_rods; ++rod) {
        float current = inputs->dipole_cmd_Am2[rod] / cfg.dipole_per_amp_Am2_per_A[rod];
        outputs->polarity[rod] = current >= 0.0f ? 1 : -1;
        outputs->duty[rod] = (current >= 0.0f ? current : -current) * cfg.coil_resistance_ohm / 5.0f;
    }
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
        result = build(device_spec(source, MTB, ("fw.c",), options=options, device="mtb1", rate_ns=_RATE_NS),
                       finding.selected, root / "builds")
        assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
        built[name] = result.programs["fil_host"]
    return built


def _rods():
    from spacemissionstudio.fil.mtb_bench import rods_of

    return rods_of([_rod("x", [1.0, 0.0, 0.0], 0.2), _rod("y", [0.0, 1.0, 0.0], 0.2), _rod("z", [0.0, 0.0, 1.0], 0.2)])


def _run(program: Path, case: CaseConfig, tmp_path: Path):
    from spacemissionstudio.fil.mtb_cases import run_mtb_case

    return run_mtb_case(case, program, MTB, _rods(), "mtb1", _RATE_NS, CoilParameters(), run_dir=tmp_path / case.id)


def test_the_reference_firmware_passes_every_standard_case(programs, tmp_path):
    """MTB-01 to MTB-09 pass with their default limits on the default coil
    and three rods of 0.2 A*m^2 (the reference firmware's promise)."""
    from spacemissionstudio.fil.library import standard_cases

    cases = standard_cases(MTB, None)
    assert [c.id for c in cases] == [f"MTB-{k:02d}" for k in range(1, 13)]
    for case in cases:
        result = _run(programs["reference"], case, tmp_path)
        # dropped_steps is judged on the host's timing (a deadline on a busy CI runner), as RW-11's is
        failed = [(c.criterion.metric, c.criterion.signal, c.value, c.limit, c.note) for c in result.criteria
                  if c.verdict != "passed" and c.criterion.metric != "dropped_steps"]
        assert result.error is None and failed == [], (case.id, result.error, failed)


def test_a_driver_that_ignores_the_bus_and_the_temperature_fails_their_cases(programs, tmp_path):
    """The naive driver makes 30 % too little dipole on a 3.5 V bus and
    16 % too little in hot rods, and never opens its bridges on a lost
    command: MTB-06, MTB-07 and MTB-08 fail on the criteria that say so."""
    from spacemissionstudio.fil.library.magnetorquer import standard_cases

    cases = {c.id: c for c in standard_cases()}
    bus = _run(programs["naive"], cases["MTB-06"], tmp_path)
    assert [c.verdict for c in bus.criteria][:2] == ["failed", "passed"]
    assert bus.criteria[0].value == pytest.approx(0.2 * 0.5 * 3.5 / 5.0, rel=1e-4)
    hot = _run(programs["naive"], cases["MTB-07"], tmp_path)
    assert hot.criteria[0].verdict == "failed" and hot.criteria[0].value == pytest.approx(
        100.0 * (1.0 - 1.0 / (1.0 + 0.00393 * 50.0)), rel=1e-3)
    timeout = _run(programs["naive"], cases["MTB-08"], tmp_path)
    assert [c.verdict for c in timeout.criteria] == ["failed", "no value"]


def test_the_current_loop_of_a_rod_has_its_lag_and_its_sensor_its_noise_and_step(programs, tmp_path):
    """With a lag the current is 1 - 1/e of its set point after that time; the sensor adds its noise and rounds to its
    step; a case without a temperature has the coil's."""
    from spacemissionstudio.fil.mtb_bench import MtbBenchSetup, run_mtb_bench

    coil = CoilParameters(current_lag_s=0.1, current_noise_A=0.002, current_step_A=0.0005, temperature_degC=70.0)
    drive = CoilDrive(coil, 1.0)
    for _ in range(5):
        done = drive.step(DRIVE_CURRENT, 0.0, 0, 0.05, 0.02, 5.0, 20.0)
    assert done.current_A == pytest.approx(0.05 * (1.0 - np.exp(-1.0)))
    assert drive.measured_current(1.0) == pytest.approx(round((done.current_A + 0.002) / 0.0005) * 0.0005)
    result = run_mtb_bench(MtbBenchSetup(programs["reference"], MTB, _rods(), "mtb1", _RATE_NS, 0.5, coil=coil,
                                         run_dir=tmp_path / "run"))
    assert result.ok and np.all(result.series["temperature_degC"] == 70.0)


def test_the_torque_is_mtbeffectors_dipole_cross_field(programs, tmp_path):
    """Each step's torque, read from ``MtbEffector``, is the sum of each
    rod's axis times its dipole, crossed with the field of that step."""
    from spacemissionstudio.fil.mtb_bench import MtbBenchSetup, run_mtb_bench

    def commands(t):
        return {"dipole_cmd_Am2[0]": 0.1, "dipole_cmd_Am2[1]": -0.05 * t, "dipole_cmd_Am2[2]": 0.15,
                "field_meas_T[0]": 1.0e-5, "field_meas_T[1]": -2.0e-5 + 1.0e-5 * t, "field_meas_T[2]": 3.0e-5}

    rods = _rods()
    result = run_mtb_bench(MtbBenchSetup(programs["reference"], MTB, rods, "mtb1", _RATE_NS, 1.0, commands=commands,
                                         run_dir=tmp_path / "run"))
    assert result.ok and result.steps == 51
    s = result.series
    dipole = sum(np.outer(s[f"dipole_Am2[{i}]"], rods.axes[i]) for i in range(3))
    field = np.column_stack([s[f"field_meas_T[{i}]"] for i in range(3)])
    torque = np.column_stack([s[f"torque_Nm[{i}]"] for i in range(3)])
    assert np.allclose(torque, np.cross(dipole, field), rtol=1e-6, atol=1e-12)
    assert np.abs(torque).max() > 1e-6


def test_a_case_with_a_wheel_scale_or_faults_is_an_error_not_a_verdict(programs, tmp_path):
    """A limit scaled by the wheel's torque, and a fault of the wheel,
    end the case with an error before the program starts."""
    from spacemissionstudio.schema.firmware import BenchFault

    criterion = CriterionConfig("max_abs", "dipole_Am2[0]", "<=", 1.0, "[A*m^2]", scale="torque_max")
    scaled = _run(programs["reference"], CaseConfig("X-1", "bench", 1.0, criteria=[criterion]), tmp_path)
    assert scaled.verdict == "error" and "no torque max" in scaled.error
    faulted = CaseConfig("X-2", "bench", 1.0, criteria=[CriterionConfig("max", "status_flags", "<=", 0.0)],
                         profile=[SegmentConfig("dipole_cmd_Am2[0]", "hold", value=0.1)],
                         faults=[BenchFault("encoder_off", start_s=0.5)])
    assert re.search("encoder_off is not a fault of the rods", _run(programs["reference"], faulted, tmp_path).error)
    assert math.isclose(CoilParameters().resistance_ohm(70.0), 40.0 * 1.1965)
    assert CoilParameters().dipole_per_amp(15.0) == pytest.approx(15.0 / (0.8 * 0.12))


# ---- the project, the wizard's choice and the command line (no compiler needed for the first three) -----------

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def _rods_data(prefix: str = "23", **project) -> dict:
    import json

    data = json.loads(next(_TEMPLATES.glob(f"{prefix}_*.json")).read_text(encoding="utf-8"))
    sc = next(s for s in data["spacecraft"] if any(a["kind"] == "magnetic_torque_rod" for a in s["actuators"]))
    entry = {"id": "rods-fw", "name": "Rod driver", "interface": {"kind": "magnetorquer", "version": 1},
             "spacecraft": sc["name"], "source": {"folder": "fw"}}
    entry.update(project)
    data["firmware"] = {"version": 1, "projects": [entry]}
    return data


def _check(data: dict):
    import json

    from spacemissionstudio.schema.scenario import parse_scenario_text

    scenario = parse_scenario_text(json.dumps(data), "test")
    scenario.validate()
    return scenario


def test_a_rods_project_is_checked_against_the_spacecraft_and_the_coil():
    """A magnetorquer project drives all of its spacecraft's 1 to 3 rods:
    it names no devices, its plant holds coil values, its cases run on
    the bench, and a spacecraft with four rods is refused."""
    from spacemissionstudio.schema.base import ScenarioValidationError

    project = _check(_rods_data(plant={"coil_resistance_ohm": 30.0})).firmware.projects[0]
    assert project.devices_on(None) == ["torque_rods"] and project.plant_parameters().coil_resistance_ohm == 30.0
    refused = [
        (_rods_data(devices=["mtb-1"]), "drives all the torque rods: no devices"),
        (_rods_data(plant={"kt_Nm_per_A": 0.02}), "plant.kt_Nm_per_A is not a plant parameter"),
        (_rods_data(plant={"current_max_A": 0.0}), "current_max_A must be more than 0"),
        (_rods_data("13"), "1 to 3 torque rods; spacecraft 'sat-1' has 4"),
        (_rods_data(cases=[{"id": "C", "kind": "closed_loop", "duration_s": 1.0, "criteria": [
            {"metric": "max", "signal": "status_flags", "comparator": "<=", "limit": 0.0}]}]), "bench cases only"),
        (_rods_data(cases=[{"id": "C", "kind": "bench", "duration_s": 1.0,
                            "profile": [{"signal": "dipole_cmd_Am2[3]", "kind": "hold", "value": 1.0}],
                            "criteria": [{"metric": "max", "signal": "status_flags", "comparator": "<=",
                                          "limit": 0.0}]}]), "is not an input of the interface"),
    ]
    for data, reason in refused:
        with pytest.raises(ScenarioValidationError, match=re.escape(reason)):
            _check(data)


def test_the_saved_form_leaves_out_the_coils_defaults():
    """Plant values equal to the coil's defaults are not written; the
    others are (as for the wheel's drive)."""
    from spacemissionstudio.schema.scenario import scenario_text

    data = _rods_data(plant={"coil_resistance_ohm": 40.0, "bus_voltage_V": 3.3})
    text = scenario_text(_check(data))
    assert '"bus_voltage_V": 3.3' in text and '"coil_resistance_ohm"' not in text


def test_the_wizard_offers_the_rods_and_names_their_project():
    """A spacecraft with three rods gets the magnetorquer choice; its new
    project is checked as the scenario checks it."""
    from spacemissionstudio.fil import starter

    scenario = _check(_rods_data())
    scenario.firmware = None
    found = [c for c in starter.choices(scenario) if c.kind == "magnetorquer"]
    assert [c.label for c in found] == ["smallsat-1: Magnetorquer, version 1, 3 torque rods"]
    _, project = starter.new_project(scenario, None, found[0], Path("fw"))
    assert project.id == "smallsat-1-torque-rods" and project.devices == []
    files = starter.starter_files(found[0])
    assert "fil_magnetorquer_v1.h" in files and "fil_magnetorquer_stub.c" in files


def test_fil_test_runs_the_rods_cases_and_writes_their_evidence(programs, tmp_path, monkeypatch, capsys):
    """``fil test`` on a magnetorquer project builds the firmware for the
    rods, runs two standard cases on template 23's rods (15 A*m^2) and
    writes the report with the rods, their limits and their plots."""
    import json

    from spacemissionstudio import cli

    root = Path(tempfile.mkdtemp(prefix="smsr")) if _WINDOWS else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "mtb_firmware.c").write_text(_REFERENCE.read_text(encoding="utf-8"), encoding="utf-8")
    scenario = tmp_path / "rods.json"
    scenario.write_text(json.dumps(_rods_data()), encoding="utf-8")
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(scenario), "--case", "MTB-02", "--case", "MTB-05", "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "built rods-fw for torque_rods" in out and "MTB-05   PASSED" in out
    report = json.loads((out_dir / "fil_report.json").read_text(encoding="utf-8"))
    case = report["cases"][1]
    assert case["rods"]["dipole_max_Am2"] == [15.0, 15.0, 15.0] and "wheel" not in case
    assert case["limits_applied"]["rod 0 saturation"] > 0
    page = (out_dir / "fil_report.html").read_text(encoding="utf-8")
    assert "Rod 0: dipole command and dipole" in page and "Torque on the hub, z" in page


# ---- faults and dispersed runs on the rods' bench ---------------------------------------------------------------

def test_the_rods_faults_change_what_the_firmware_reads_and_not_the_truth(programs, tmp_path):
    """A stuck magnetometer keeps its field for the firmware while the true
    field moves on (``MtbEffector`` gets the truth); a bias reaches only
    the named rod's measured current; a bit flip hits one element for one
    step; the report rows count the steps each fault acted."""
    from spacemissionstudio.fil.mtb_bench import MtbBenchSetup, run_mtb_bench
    from spacemissionstudio.schema.firmware import BenchFault

    faults = (BenchFault("magnetometer_stuck", start_s=0.5, end_s=1.0), BenchFault("current_bias", value=0.01, unit=2),
              BenchFault("bit_flip", start_s=0.2, signal="dipole_cmd_Am2[1]", bit=31))

    def commands(t):
        return {"field_meas_T[1]": 1.0e-5 + 2.0e-5 * t, "dipole_cmd_Am2[1]": 0.1}

    result = run_mtb_bench(MtbBenchSetup(programs["reference"], MTB, _rods(), "mtb1", _RATE_NS, 1.0, commands=commands,
                                         run_dir=tmp_path / "run", faults=faults))
    assert result.ok
    s = result.series
    held = (s["time_s"] >= 0.5 - 1e-9) & (s["time_s"] < 1.0 - 1e-9)
    assert np.all(s["field_meas_T[1]"][held] == s["field_meas_T[1]"][held][0])
    assert np.allclose(s["field_T[1]"], 1.0e-5 + 2.0e-5 * s["time_s"])
    assert np.all(s["coil_current_meas_A[2]"] >= 0.0095) and np.all(np.abs(s["coil_current_meas_A[0]"]) < 0.001)
    flipped = np.flatnonzero(s["dipole_cmd_Am2[1]"] < 0.0)
    assert s["time_s"][flipped].tolist() == pytest.approx([0.2])  # the sign bit, for one step
    assert [row["steps_applied"] for row in result.faults] == [25, 51, 1] and result.faults[1]["unit"] == 2


def test_an_open_coil_is_found_by_the_reference_and_missed_by_the_naive_driver(programs, tmp_path):
    """MTB-10: the reference firmware flags its internal fault within
    0.2 s and leaves the rod off after the coil heals; the naive driver
    never flags it and drives the rod again."""
    from spacemissionstudio.fil.library.magnetorquer import fault_cases

    case = fault_cases()[0]
    naive = _run(programs["naive"], case, tmp_path / "naive")
    assert [c.verdict for c in naive.criteria] == ["no value", "failed", "passed"]
    reference = _run(programs["reference"], case, tmp_path / "reference")
    assert reference.verdict == "passed" and reference.criteria[0].value <= 0.1
    assert reference.bench.faults[0]["steps_applied"] == 25


def test_a_dispersed_rods_case_runs_its_monte_carlo(programs, tmp_path):
    """A case with a spread coil resistance runs each draw through the
    shared Monte Carlo, with a second reset between runs: every run
    passes, and the state and determinism checks find nothing."""
    from spacemissionstudio.schema.firmware import DispersionSpec

    case = CaseConfig("D-1", "bench", 2.0, runs=4, seed=3, between_runs="reset",
                      profile=[SegmentConfig("dipole_cmd_Am2[0]", "hold", start_s=0.5, value=0.5, scale="dipole_max")],
                      dispersions=[DispersionSpec("coil_resistance_ohm", "normal", std_deviation=2.0)],
                      criteria=[CriterionConfig("steady_state_error", "dipole_Am2[0]", "<=", 2.0, "[%]",
                                                window=[0.4, 2.0], options={"percent": 1})])
    result = _run(programs["reference"], case, tmp_path)
    mc = result.monte_carlo
    assert result.verdict == "passed" and len(mc.runs) == 4 and mc.passed_runs == 4 and mc.findings == []
    assert len({round(d["coil_resistance_ohm"], 9) for d in mc.draws}) == 4


def test_the_rods_faults_are_checked_against_the_device():
    """A wheel's fault on the rods, a rods' fault on a wheel, a rod the
    spacecraft lacks, a unit past every array and a bit flip of the wheel's input are refused."""
    from spacemissionstudio.schema.base import ScenarioValidationError

    def case(fault: dict) -> list:
        return [{"id": "F", "kind": "bench", "duration_s": 1.0, "faults": [fault], "criteria": [
            {"metric": "max", "signal": "status_flags", "comparator": "<=", "limit": 0.0}]}]

    assert _check(_rods_data(cases=case({"kind": "coil_open", "unit": 2}))).firmware.projects[0].cases[0].faults[0].unit == 2
    for fault, reason in (({"kind": "encoder_off"}, "is not a fault of magnetorquer"),
                          ({"kind": "bit_flip", "signal": "cmd_torque_Nm", "bit": 3}, "is not an input of magnetorquer"),
                          ({"kind": "coil_open", "unit": 3}, "unit 3 is not a torque rod of"),
                          ({"kind": "coil_open", "unit": 8}, "unit must be 0 to 7"),
                          ({"kind": "seized", "unit": 0}, "unit is for current_bias, coil_open")):
        with pytest.raises(ScenarioValidationError, match=re.escape(reason)):
            _check(_rods_data(cases=case(fault)))
