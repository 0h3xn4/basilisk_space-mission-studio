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
"""The power control interface and its bench: Basilisk's
simpleSolarPanel and simpleBattery, the bus voltage model, the cells and
the cases PWR-01 to PWR-08 (slice FIL-33, decisions PB-1 to PB-10)."""

import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil import codegen
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.schema.firmware import CaseConfig, CriterionConfig, PowerParameters, SegmentConfig

PCU = get("power", 1)
_WINDOWS = sys.platform == "win32"
_RATE_NS = 100_000_000  # [ns] 10 Hz
_REFERENCE = Path(__file__).resolve().parent / "data" / "fil" / "sensor_reference" / "power_firmware.c"
_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"

# A naive power firmware: always the largest charge current, every section on, no flags.
_NAIVE = r"""
#include <string.h>
#include "fil_power_v1.h"

static FilPcuConfig cfg;

void fil_pcu_init(void)
{
}

void fil_pcu_reset(const FilPcuConfig *config, const FilPcuInputs *inputs)
{
    (void)inputs;
    cfg = *config;
}

void fil_pcu_step(const FilPcuInputs *inputs, FilPcuOutputs *outputs, FilPcuTelemetry *telemetry)
{
    (void)inputs;
    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    outputs->charge_current_set_A = cfg.charge_current_max_A;
    outputs->array_switch = (1u << cfg.num_sections) - 1u;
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
        root = Path(tempfile.mkdtemp(prefix="smsp")) if _WINDOWS else tmp_path_factory.mktemp(name)
        source = root / "src"
        source.mkdir()
        (source / "fw.c").write_text(text, encoding="utf-8")
        options = FlagOptions(warnings="embedded", warnings_as_errors=True, libraries=() if _WINDOWS else ("m",))
        result = build(device_spec(source, PCU, ("fw.c",), options=options, device="pcu1", rate_ns=_RATE_NS),
                       finding.selected, root / "builds")
        assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
        built[name] = result.programs["fil_host"]
    return built


def _data(**project) -> dict:
    data = json.loads(next(_TEMPLATES.glob("23_*.json")).read_text(encoding="utf-8"))
    entry = {"id": "pcu-fw", "name": "Power", "interface": {"kind": "power", "version": 1},
             "spacecraft": "smallsat-1", "source": {"folder": "fw"}}
    entry.update(project)
    data["firmware"] = {"version": 1, "projects": [entry]}
    return data


def _check(data: dict):
    from spacemissionstudio.schema.scenario import parse_scenario_text

    scenario = parse_scenario_text(json.dumps(data), "test")
    scenario.validate()
    return scenario


def _power():
    from spacemissionstudio.fil.plants.power_bus import power_of

    return power_of(_check(_data()).spacecraft[0].power)


def _run(program: Path, case: CaseConfig, tmp_path: Path, parameters=None):
    from spacemissionstudio.fil.sensor_cases import run_sensor_case

    return run_sensor_case(case, program, PCU, _power(), "pcu1", _RATE_NS, parameters or PowerParameters(),
                           run_dir=tmp_path / case.id)


def _cases() -> dict:
    from spacemissionstudio.fil.library.power import standard_cases

    return {c.id: c for c in standard_cases()}


def test_the_interface_has_the_signals_of_the_design_and_no_padding():
    """Design section 15.1 P2g: the cells' voltages, the currents and the
    temperature in; the charge set point and the array's switches out."""
    assert (PCU.size("config"), PCU.size("inputs"), PCU.size("outputs"), PCU.size("telemetry")) == (48, 64, 12, 32)
    assert [s.name for s in PCU.outputs] == ["charge_current_set_A", "array_switch", "status_flags"]
    header = codegen.header(PCU)
    assert "#define FIL_PCU_STATUS_SENSOR_FAULT (1u << 6)" in header and "float cell_voltage_V[8];" in header


def test_a_cell_climbs_fast_once_full_and_the_small_cells_fill_first():
    """The open-circuit voltage follows the table up to full and climbs
    steeply past it; bottom-balanced, the smallest cell is the fullest."""
    from spacemissionstudio.fil.plants.power_bus import Bus, capacity_factors, open_circuit_V

    assert open_circuit_V(0.5) == pytest.approx(3.7) and open_circuit_V(1.05) == pytest.approx(4.3)
    assert capacity_factors(3, 0.04) == pytest.approx([0.98, 1.0, 1.02]) and capacity_factors(1, 0.5) == [1.0]
    bus = Bus(PowerParameters(cells=3.0), 100.0)
    socs = bus.cell_socs(0.98)
    assert socs[0] == pytest.approx(1.0) and socs[0] > socs[1] > socs[2]


def test_the_bus_feeds_the_loads_first_and_the_shunt_last():
    """Two of four sections of 170 W each give 10 A; a load of 5 A takes
    its share, the set point lets 3 A into the battery, and the shunt
    burns the other 2 A at the bus voltage. In the shadow the battery feeds the
    load."""
    from spacemissionstudio.fil.plants.power_bus import Bus, open_circuit_V

    bus = Bus(PowerParameters(cells=8.0, cell_resistance_ohm=0.0, capacity_spread=0.0), 300.0)
    ocv = 8 * open_circuit_V(0.5)
    state = bus.period(0.5, 680.0, 0b0101, 3.0, 5.0 * ocv)
    assert state.array_A == pytest.approx(2 * 170.0 / 34.0) and state.load_A == pytest.approx(5.0)
    assert state.battery_A == pytest.approx(3.0) and state.shunt_W == pytest.approx(2.0 * ocv)
    dark = bus.period(0.5, 0.0, 0b1111, 3.0, 5.0 * ocv)
    assert dark.battery_A == pytest.approx(-5.0) and dark.shunt_W == 0.0


def test_each_setting_of_the_bench_reaches_the_firmware_and_the_bus():
    """With a value of its own, each setting of the power bench is in what the firmware is told; a section's current is its
    power over the array's voltage."""
    from spacemissionstudio.fil.plants.power_bus import Bus, PowerKit

    told = {"charge_current_max_A": 2.0, "cell_v_max_V": 4.1, "cell_v_min_V": 3.1, "charge_temp_min_degC": 5.0,
            "charge_temp_max_degC": 40.0, "imbalance_max_V": 0.05, "shunt_power_max_W": 150.0}
    parameters = PowerParameters(cells=6.0, sections=5.0, section_voltage_V=30.0, **told)
    config = PowerKit(_power(), parameters, 1).config(_RATE_NS)
    assert {name: config[name] for name in told} == told
    assert (config["num_cells"], config["num_sections"]) == (6, 5)
    assert Bus(parameters, 300.0).section_A(600.0) == pytest.approx(600.0 / 5 / 30.0)


def test_the_panel_power_and_the_stored_energy_are_basilisks(programs, tmp_path):
    """simpleSolarPanel gives the panel's power at the case's Sun angle and
    none in the shadow; simpleBattery stores the battery's power over each
    period."""
    case = CaseConfig("X-1", "bench", 20.0, profile=[
        SegmentConfig("initial_soc", "hold", value=0.5), SegmentConfig("sun_angle_deg", "hold", value=60.0),
        SegmentConfig("illumination", "hold", start_s=10.0, value=0.0)],
        criteria=[CriterionConfig("max", "status_flags", "<=", 0.0)])
    s = _run(programs["reference"], case, tmp_path).bench.series
    full = 1.0 * 0.29 * 1361.0  # template 23's panel
    assert s["array_power_W"][5] == pytest.approx(full * 0.5, rel=1e-4) and s["array_power_W"][150] == 0.0
    stored = np.cumsum(s["battery_power_W"][1:]) * 0.1 / (300.0 * 3600.0)  # each row: the period that ends then
    assert s["soc_mean"][1:] - 0.5 == pytest.approx(stored, abs=1e-9)


def test_the_reference_firmware_passes_every_standard_case(programs, tmp_path):
    """PWR-01 to PWR-08 pass with their default limits on template 23's
    power section (the reference firmware's promise)."""
    from spacemissionstudio.fil.library import standard_cases

    cases = standard_cases(PCU, None)
    assert [c.id for c in cases] == [f"PWR-{k:02d}" for k in range(1, 9)]
    for case in cases:
        result = _run(programs["reference"], case, tmp_path)
        # dropped_steps is judged on the host's timing (a deadline on a busy CI runner), as RW-11's is
        failed = [(c.criterion.metric, c.criterion.signal, c.value, c.limit) for c in result.criteria
                  if c.verdict != "passed" and c.criterion.metric != "dropped_steps"]
        assert result.error is None and failed == [], (case.id, result.error, failed)


def test_the_reference_holds_the_highest_cell_and_tapers_the_current(programs, tmp_path):
    """In PWR-02 the highest cell reaches 4.15 V and stays there while the
    current falls, and the firmware drops to one section."""
    s = _run(programs["reference"], _cases()["PWR-02"], tmp_path).bench.series
    late = s["time_s"] >= 600.0
    assert np.all(np.abs(s["cell_v_max_V"][late] - 4.15) < 0.002)
    assert s["battery_current_A"][-1] < s["battery_current_A"][6000] < 1.5 and s["array_switch"][-1] == 1


def test_a_firmware_without_control_fails_the_cases_that_say_so(programs, tmp_path):
    """Every section on burns more than the shunt may; charging at full
    current overcharges the smallest cell; no flag is ever set."""
    cases = _cases()
    first = _run(programs["naive"], cases["PWR-01"], tmp_path)
    assert first.criteria[2].verdict == "failed" and first.criteria[2].value > 150.0
    top = _run(programs["naive"], cases["PWR-02"], tmp_path)
    assert top.criteria[0].verdict == "failed" and top.criteria[0].value > 4.2
    for case_id in ("PWR-04", "PWR-05", "PWR-07"):
        assert _run(programs["naive"], cases[case_id], tmp_path).criteria[0].verdict == "no value", case_id


def test_a_power_project_is_checked_against_the_spacecraft():
    """The project controls the spacecraft's power section: no devices,
    plant values that can run, faults on one of up to eight cells."""
    from spacemissionstudio.schema.base import ScenarioValidationError

    def case(**values) -> list:
        return [{"id": "C", "kind": "bench", "duration_s": 1.0, **values, "criteria": [
            {"metric": "max", "signal": "battery_current_A", "comparator": "<=", "limit": 3.0}]}]

    project = _check(_data(plant={"cells": 8}, cases=case(profile=[
        {"signal": "sun_angle_deg", "kind": "hold", "value": 30.0}]))).firmware.projects[0]
    assert project.devices_on(None) == ["power"] and project.plant_parameters().cells == 8
    without = _data()
    without["spacecraft"][0]["power"] = None
    without["spacecraft"][0].pop("thermal", None)  # its dissipations name the power section's loads
    refused = [
        (_data(devices=["battery"]), "drives all the power sections: no devices"),
        (_data(plant={"cells": 9}), "cells must be a whole number, 1 to 8"),
        (_data(plant={"cell_v_min_V": 4.2}), "cell_v_min_V must be less than cell_v_max_V"),
        (without, "drives one power section; spacecraft 'smallsat-1' has 0"),
        (_data(cases=case(faults=[{"kind": "sensor_off", "unit": 8}])), "unit must be 0 to 7"),
        (_data(cases=case(profile=[{"signal": "sun_N[0]", "kind": "hold", "value": 1.0}])),
         "is not an input of the interface"),
    ]
    for data, reason in refused:
        with pytest.raises(ScenarioValidationError, match=re.escape(reason)):
            _check(data)


def test_the_wizard_offers_the_power_control():
    """Template 23's spacecraft has a power section."""
    from spacemissionstudio.fil import starter

    scenario = _check(_data())
    scenario.firmware = None
    found = [c for c in starter.choices(scenario) if c.kind == "power"]
    assert [c.label for c in found] == ["smallsat-1: Power control, version 1, battery and solar array"]
    _, project = starter.new_project(scenario, None, found[0], Path("fw"))
    assert project.id == "smallsat-1-power"


def test_fil_test_runs_the_power_cases_and_writes_their_evidence(programs, tmp_path, monkeypatch, capsys):
    """``fil test`` on a power project runs two standard cases and writes
    the report with the power section and its plots."""
    from spacemissionstudio import cli

    root = Path(tempfile.mkdtemp(prefix="smsr")) if _WINDOWS else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "power_firmware.c").write_text(_REFERENCE.read_text(encoding="utf-8"), encoding="utf-8")
    scenario = tmp_path / "pcu.json"
    scenario.write_text(json.dumps(_data()), encoding="utf-8")
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(scenario), "--case", "PWR-04", "--case", "PWR-05", "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "built pcu-fw for power" in out and "PWR-05   PASSED" in out
    report = json.loads((out_dir / "fil_report.json").read_text(encoding="utf-8"))
    assert report["cases"][1]["sensors"] == {"kind": "power", "names": ["power"]}
    assert "Battery current and the charge set point" in (out_dir / "fil_report.html").read_text(encoding="utf-8")
