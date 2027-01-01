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
"""The heater control interface and its bench: the spacecraft's own
thermal model stepped with the firmware's duties, and the cases HTR-01
to HTR-08 (slice FIL-34, decisions HT-1 to HT-9)."""

import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil import codegen
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.schema.firmware import CaseConfig, CriterionConfig, HeaterParameters, SegmentConfig

HTR = get("heater", 1)
_WINDOWS = sys.platform == "win32"
_RATE_NS = 1_000_000_000  # [ns] 1 Hz
_REFERENCE = Path(__file__).resolve().parent / "data" / "fil" / "sensor_reference" / "heater_firmware.c"
_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"

_NAIVE = r"""
#include <string.h>
#include "fil_heater_v1.h"

static FilHtrConfig cfg;
static int on[FIL_HTR_HEATERS_MAX];

void fil_htr_init(void)
{
}

void fil_htr_reset(const FilHtrConfig *config, const FilHtrInputs *inputs)
{
    (void)inputs;
    cfg = *config;
    memset(on, 0, sizeof on);
}

void fil_htr_step(const FilHtrInputs *inputs, FilHtrOutputs *outputs, FilHtrTelemetry *telemetry)
{
    uint32_t i;

    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    for (i = 0u; i < cfg.num_heaters; ++i) {
        if (inputs->temperature_degC[i] < cfg.on_degC[i]) {
            on[i] = 1;
        } else if (inputs->temperature_degC[i] > cfg.off_degC[i]) {
            on[i] = 0;
        }
        outputs->duty[i] = on[i] ? 1.0f : 0.0f;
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
        root = Path(tempfile.mkdtemp(prefix="smsh")) if _WINDOWS else tmp_path_factory.mktemp(name)
        source = root / "src"
        source.mkdir()
        (source / "fw.c").write_text(text, encoding="utf-8")
        options = FlagOptions(warnings="embedded", warnings_as_errors=True, libraries=() if _WINDOWS else ("m",))
        result = build(device_spec(source, HTR, ("fw.c",), options=options, device="heaters", rate_ns=_RATE_NS),
                       finding.selected, root / "builds")
        assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
        built[name] = result.programs["fil_host"]
    return built


def _data(**project) -> dict:
    data = json.loads(next(_TEMPLATES.glob("23_*.json")).read_text(encoding="utf-8"))
    entry = {"id": "htr-fw", "name": "Heaters", "interface": {"kind": "heater", "version": 1},
             "spacecraft": "smallsat-1", "source": {"folder": "fw"}}
    entry.update(project)
    data["firmware"] = {"version": 1, "projects": [entry]}
    return data


def _check(data: dict):
    from spacemissionstudio.schema.scenario import parse_scenario_text

    scenario = parse_scenario_text(json.dumps(data), "test")
    scenario.validate()
    return scenario


def _heaters():
    from spacemissionstudio.fil.plants.thermal_bench import heaters_of

    return heaters_of(_check(_data()).spacecraft[0])


def _run(program: Path, case: CaseConfig, tmp_path: Path, parameters=None, heaters=None):
    from spacemissionstudio.fil.sensor_cases import run_sensor_case

    return run_sensor_case(case, program, HTR, heaters or _heaters(), "heaters", _RATE_NS,
                           parameters or HeaterParameters(), run_dir=tmp_path / case.id)


def _cases() -> dict:
    from spacemissionstudio.fil.library.heater import standard_cases

    return {c.id: c for c in standard_cases()}


def _hold(signal: str, value: float, start: float = 0.0) -> SegmentConfig:
    return SegmentConfig(signal, "hold", start_s=start, value=value)


def test_the_interface_has_the_signals_of_the_design_and_no_padding():
    """Design section 15.1 P2h: each heater's thermistor and current in,
    each heater's duty out, up to eight heaters."""
    assert (HTR.size("config"), HTR.size("inputs"), HTR.size("outputs"), HTR.size("telemetry")) == (232, 80, 36, 32)
    assert [s.name for s in HTR.outputs] == ["duty", "status_flags"]
    header = codegen.header(HTR)
    assert "#define FIL_HTR_STATUS_HEATER_FAULT (1u << 4)" in header and "float temperature_degC[8];" in header


def test_the_plant_steps_the_spacecrafts_thermal_model():
    """Stepped period by period, the plant gives the thermal solver's own
    answer over the same times, with the heater's power on its node; the
    Sun along a face's normal loads that face's node with flux times
    absorptance times area."""
    from spacemissionstudio.fil.plants.thermal_bench import ThermalPlant
    from spacemissionstudio.thermal import solver

    spacecraft = _check(_data()).spacecraft[0]
    plant = ThermalPlant(spacecraft, None, 10.0)
    plant.start(5.0)
    start = plant.temperature_k.copy()
    sun = np.array([0.0, 0.0, 1.0])
    solar = plant.solar_w(sun, 1.0)
    for _ in range(30):
        plant.step(20.0, solar, {"battery heater A": 8.0, "battery heater B": 0.0}, 1.0)
    m = len(plant.net.names)
    loads = solver.Loads(np.array([0.0, 600.0]), np.vstack([solar, solar]), np.zeros((2, m)), np.zeros((2, m)),
                         plant.emission)
    whole = solver.integrate(plant.net, loads, solver.grid(0.0, 600.0, 10.0), start,
                             fixed_heaters={"battery heater A": 8.0, "battery heater B": 0.0})
    assert plant.temperature_k == pytest.approx(whole.temperature_k[-1], abs=1e-9)
    battery = plant.net.names.index("battery")
    assert plant.temperature_k[battery] > start[battery] + 0.4  # about 8 W * 600 s / 8000 J/K
    lit = [f for f in plant.net.facets if np.allclose(plant.normals[f.facet], sun)]
    expected = np.zeros(m)
    for f in lit:
        expected[f.node] += plant.flux * f.absorptance * f.area_m2
    assert lit and solar == pytest.approx(expected) and not plant.solar_w(sun, 0.0).any()


@pytest.mark.parametrize("case_id", [f"HTR-{k:02d}" for k in range(1, 9)])
def test_the_reference_firmware_passes_every_standard_case(programs, tmp_path, case_id):
    """HTR-01 to HTR-08 pass with their default limits on template 23's
    battery heaters (the reference firmware's promise)."""
    from spacemissionstudio.fil.library import standard_cases

    cases = {c.id: c for c in standard_cases(HTR, None)}
    assert list(cases) == [f"HTR-{k:02d}" for k in range(1, 9)]
    result = _run(programs["reference"], cases[case_id], tmp_path)
    failed = [(c.criterion.metric, c.criterion.signal, c.value, c.limit) for c in result.criteria
              if c.verdict != "passed"]
    assert result.verdict == "passed", (case_id, result.error, failed)


def test_the_reference_hands_a_broken_heaters_demand_to_its_twin(programs, tmp_path):
    """Heater 0 breaks open while on: its current falls to nothing, the
    firmware flags it and heater 1 on the same node heats in its place."""
    case = CaseConfig("X-1", "bench", 900.0, profile=[_hold("start_degC", 11.0), _hold("dissipation_scale", 0.0),
                                                     _hold("illumination", 0.0), _hold("heater_open", 1.0, 300.0)],
                      criteria=[CriterionConfig("max", "status_flags", "<=", 100.0)])
    s = _run(programs["reference"], case, tmp_path).bench.series
    before, after = s["time_s"] < 300.0, s["time_s"] >= 302.0
    assert np.all(s["heater_power_W[0]"][before] == 8.0) and np.all(s["heater_current_A[0]"][after] == 0.0)
    assert np.all(s["heater_power_W[1]"][after] == 8.0) and np.all(s["duty[0]"][after] == 0.0)
    assert np.all(s["status_flags"][after].astype(int) & 16)


def test_a_plain_thermostat_fails_the_cases_that_say_so(programs, tmp_path):
    """A thermostat on each heater's own thermistor overdraws the bus,
    sets no flag, and lets the battery fall to the backup's 10 degC when
    the main heater breaks."""
    cases = _cases()
    budget = _run(programs["naive"], cases["HTR-03"], tmp_path)
    assert budget.criteria[0].verdict == "failed" and budget.criteria[0].value == pytest.approx(6.0)
    assert _run(programs["naive"], cases["HTR-04"], tmp_path).criteria[0].verdict == "no value"
    broken = _run(programs["naive"], cases["HTR-08"], tmp_path)
    assert broken.criteria[0].verdict == "no value" and broken.criteria[1].value < 10.3


def test_a_thermal_model_that_cannot_be_built_ends_the_case_with_its_reason(programs, tmp_path):
    """A face without absorptance and emissivity stops the thermal model:
    the case reports the thermal model's own words, without a crash."""
    from spacemissionstudio.fil.plants.thermal_bench import heaters_of

    data = _data()
    thermal = data["spacecraft"][0]["thermal"]
    thermal["faces"] = [f for f in thermal["faces"] if f["part"] != "bus"]
    data["spacecraft"][0]["model"].pop("materials", None)
    for part in data["spacecraft"][0]["model"]["parts"]:
        part.pop("material", None)
    result = _run(programs["reference"], _cases()["HTR-04"], tmp_path, heaters=heaters_of(_check(data).spacecraft[0]))
    assert result.verdict != "passed" and "faces without absorptance and emissivity" in result.error


def test_each_setting_of_the_bench_reaches_the_firmware_or_the_plant():
    """With a value of its own, each setting of the heater bench is in what the firmware is told, in what it reads, or in
    the steps of the thermal model."""
    from types import SimpleNamespace

    from spacemissionstudio.fil.plants.thermal_bench import HeaterKit

    told = {"plausible_min_degC": -50.0, "plausible_max_degC": 80.0, "max_rate_degC_s": 0.2, "fail_safe_duty": 0.3,
            "current_fault_fraction": 0.7, "duty_min": 0.05, "stuck_steps": 30}
    kit = HeaterKit(_heaters(), HeaterParameters(noise_degC=0.0, bus_voltage_V=24.0, power_available_W=33.0, step_max_s=2.5,
                                                 **told), 1)
    config = kit.config(_RATE_NS)
    assert {name: config[name] for name in told} == told
    kit.applied_W = [6.0] * len(kit.heaters)
    read = kit.inputs(0, SimpleNamespace(wanted={}))
    assert read["bus_voltage_V"] == 24.0 and read["power_available_W"] == 33.0
    assert read["heater_current_A"][:len(kit.heaters)] == pytest.approx([6.0 / 24.0] * len(kit.heaters))
    assert read["temperature_degC"][:len(kit.heaters)] == pytest.approx(kit._true_degC())  # no noise
    assert kit.plant.step_max_s == 2.5


def test_a_heater_project_is_checked_against_the_spacecraft():
    """The project drives the thermal model's enabled heaters: no devices,
    plant values that can run, faults on one of its two thermistors, and
    the heater bench's own truth signals."""
    from spacemissionstudio.fil.plants.thermal_bench import heaters_of
    from spacemissionstudio.schema.base import ScenarioValidationError

    def case(**values) -> list:
        return [{"id": "C", "kind": "bench", "duration_s": 1.0, **values, "criteria": [
            {"metric": "max", "signal": "true_temp_degC[0]", "comparator": "<=", "limit": 30.0}]}]

    project = _check(_data(plant={"noise_degC": 0.1}, cases=case(profile=[
        {"signal": "start_degC", "kind": "hold", "value": 5.0}]))).firmware.projects[0]
    assert project.devices_on(None) == ["heaters"] and project.plant_parameters().noise_degC == 0.1
    without = _data()
    for heater in without["spacecraft"][0]["thermal"]["heaters"]:
        heater["enabled"] = False
    refused = [
        (_data(devices=["battery heater A"]), "drives all the heaters: no devices"),
        (_data(plant={"stuck_steps": 2.5}), "stuck_steps must be a whole number"),
        (_data(plant={"plausible_min_degC": 100.0}), "plausible_min_degC must be less than plausible_max_degC"),
        (without, "spacecraft 'smallsat-1' has 0"),
        (_data(cases=case(faults=[{"kind": "sensor_off", "unit": 2}])), "unit 2 is not a heater's thermistor of 'smallsat-1'"),
        (_data(cases=case(profile=[{"signal": "sun_angle_deg", "kind": "hold", "value": 1.0}])),
         "is not an input of the interface"),
    ]
    for data, reason in refused:
        with pytest.raises(ScenarioValidationError, match=re.escape(reason)):
            _check(data)
    no_model = _check(_data()).spacecraft[0]
    no_model.model = None
    with pytest.raises(ValueError, match="no 3D model"):
        heaters_of(no_model)


def test_the_wizard_offers_the_heater_control():
    """Template 23's thermal model has two enabled heaters."""
    from spacemissionstudio.fil import starter

    scenario = _check(_data())
    scenario.firmware = None
    found = [c for c in starter.choices(scenario) if c.kind == "heater"]
    assert [c.label for c in found] == ["smallsat-1: Heater control, version 1, 2 heaters"]
    _, project = starter.new_project(scenario, None, found[0], Path("fw"))
    assert project.id == "smallsat-1-heaters"


def test_fil_test_runs_the_heater_cases_and_writes_their_evidence(programs, tmp_path, monkeypatch, capsys):
    """``fil test`` on a heater project runs two standard cases and writes
    the report with the heaters' names and a plot line for each heater."""
    from spacemissionstudio import cli

    root = Path(tempfile.mkdtemp(prefix="smsr")) if _WINDOWS else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "heater_firmware.c").write_text(_REFERENCE.read_text(encoding="utf-8"), encoding="utf-8")
    scenario = tmp_path / "htr.json"
    scenario.write_text(json.dumps(_data()), encoding="utf-8")
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(scenario), "--case", "HTR-03", "--case", "HTR-04", "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "built htr-fw for heaters" in out and "HTR-04   PASSED" in out
    report = json.loads((out_dir / "fil_report.json").read_text(encoding="utf-8"))
    assert report["cases"][1]["sensors"] == {"kind": "heater", "names": ["battery heater A", "battery heater B"]}
    html = (out_dir / "fil_report.html").read_text(encoding="utf-8")
    assert "Each heater&#x27;s duty" in html or "Each heater's duty" in html
    assert "duty[1]" in html and "duty[2]" not in html
