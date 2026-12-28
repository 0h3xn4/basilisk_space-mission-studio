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
"""The thermal analysis on a real run (thermal.analysis, api.thermal, the
record and the CLI): template 32's 300 kg spacecraft with a thermal model
generated from its 3D model, run for 0.15 days. The run records what the
fluxes need; the three presets are ordered hot above nominal above cold;
the orbit-periodic start converges; the energy balance and the step check
hold; limit violations become Timeline events and findings; heaters are
sized; the record and the CSV tables carry their provenance; the CLI
generates a model and solves it."""

from pathlib import Path
import copy
import json
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from spacemissionstudio import api, cli
from spacemissionstudio.engine.events import THERMAL_LIMIT
from spacemissionstudio.schema.scenario import scenario_text
from spacemissionstudio.schema.thermal import (ThermalDissipationConfig, ThermalFaceConfig, ThermalHeaterConfig,
                                               ThermalHeatPipeConfig)
from spacemissionstudio.thermal import generate, records

pytestmark = pytest.mark.requires_basilisk

_ARRAYS = ("array +y", "array -y")
# Template 32 as it was before the detailed satellites: six parts.
_SIMPLE = Path(__file__).resolve().parent / "data" / "simple_satellites" / "32_smallsat_design_checks.json"


def _scenario():
    scenario = api.load(_SIMPLE)
    scenario.sim_settings.duration_days = 0.15
    sc = scenario.spacecraft[0]
    sc.model_analyses = None
    thermal = generate.generate(sc).thermal  # lumped: api.thermal_model always meshes (TM-09)
    thermal.faces = [ThermalFaceConfig(p.name, coating="white_paint_z93") for p in sc.model.parts
                     if p.name not in _ARRAYS]
    for array in _ARRAYS:
        thermal.faces += [ThermalFaceConfig(array, "+z", coating="solar_cell_triple_junction"),
                          ThermalFaceConfig(array, "-z", coating="black_paint_z306")]
    battery = next(n for n in thermal.nodes if n.name == "battery")
    battery.operating_c = [0.0, 30.0]
    thermal.dissipations = [ThermalDissipationConfig("battery-loss", "battery", power_w=5.0)]
    thermal.heaters = [ThermalHeaterConfig("battery-heater", "battery", 10.0, 5.0, 8.0)]
    thermal.heat_pipes = [ThermalHeatPipeConfig("hp", "battery", "bus", 2.0, [-60.0, 60.0], 0.01)]
    sc.thermal = thermal
    scenario.validate()
    return scenario


@pytest.fixture(scope="module")
def solved():
    scenario = _scenario()
    result = api.run(scenario)
    return scenario, result, api.thermal(scenario, result, size_heaters=False)


def test_the_run_records_what_the_fluxes_need(solved):
    _scenario_, result, _analysis = solved
    for name in ("ephemeris.earth.position_N", "ephemeris.earth.dcm_PN", "ephemeris.sun.position_N"):
        assert name in result.series


def test_hot_above_nominal_above_cold_and_the_solve_holds(solved):
    """The arrays' hottest temperature and the bus's mean order with the
    presets; every case converges, closes its energy balance to 1e-3 and
    changes by less than 0.5 K with half the step."""
    _scenario_, _result, analysis = solved
    by = {c.name: c for c in analysis.cases}
    assert list(by) == ["nominal", "hot", "cold"]
    hottest = {name: max(n.max_c for n in c.summary if n.name in _ARRAYS) for name, c in by.items()}
    assert hottest["hot"] > hottest["nominal"] > hottest["cold"]
    mean = {name: next(n.mean_c for n in c.summary if n.name == "bus") for name, c in by.items()}
    assert mean["hot"] > mean["nominal"] > mean["cold"]
    for case in analysis.cases:
        sol = case.solution
        assert sol.periodic.converged and sol.periodic.residual_k < 0.01
        assert abs(sol.energy_residual_j) < 1.0e-3 * sol.energy_throughput_j
        assert sol.step_check_k < 0.5
        assert "NASA/TM-2001-211221" in case.notes[0]


def test_limit_violations_become_events_and_findings(solved):
    _scenario_, _result, analysis = solved
    events = analysis.events()
    assert events and {e.kind for e in events} == {THERMAL_LIMIT}
    assert all(e.label.startswith("battery below operating") for e in events)
    rules = {getattr(f, "rule_id", None) for f in analysis.findings()}
    assert {"thermal.shading", "thermal.limit"} <= rules


def test_heat_flows_balance_each_node(solved):
    """Per node, the orbit-average heat flows in add up to the heat stored
    over the orbit (near zero for a periodic orbit)."""
    _scenario_, _result, analysis = solved
    kinds = ("solar", "albedo", "infrared", "emitted", "conduction", "heat pipes", "radiation", "dissipation",
             "heater")
    for case in analysis.cases:
        for node, average in case.orbit_average.items():
            total = sum(average[k] for k in kinds)
            scale = sum(abs(average[k]) for k in kinds) or 1.0
            assert abs(total) < 0.02 * scale, (case.name, node, average)


def test_a_heater_is_sized_for_its_setpoint(solved):
    """Sized for the cold case, the heater holds the battery at its 5 degC
    setpoint over the orbit: solved again with that power, its coldest
    temperature is at the setpoint (within the resolution)."""
    from spacemissionstudio.schema.thermal import ThermalCaseConfig
    from spacemissionstudio.thermal import analysis as thermal_analysis

    scenario, result, _analysis = solved
    prepared = thermal_analysis.prepare(scenario, result, "smallsat-1")
    cold = thermal_analysis.solve_case(prepared, ThermalCaseConfig("cold", "cold"), size_heaters=True,
                                       step_check=False)
    sized = cold.heaters[0].sized_w
    assert sized > 10.0
    import copy

    held = copy.deepcopy(scenario.spacecraft[0].thermal)
    held.heaters[0].power_w = sized
    held.heaters[0].on_c, held.heaters[0].off_c = 1000.0, 1001.0  # always below "on": a constant power
    check = thermal_analysis.solve_case(prepared, ThermalCaseConfig("cold", "cold"), size_heaters=False,
                                        step_check=False, thermal=held)
    coldest = next(n.min_c for n in check.summary if n.name == "battery")
    assert coldest == pytest.approx(5.0, abs=0.2)


def test_the_record_and_tables_carry_provenance(solved, tmp_path):
    scenario, result, analysis = solved
    record = records.record(scenario, analysis, result)
    path = tmp_path / "thermal.json"
    from spacemissionstudio.engine import analysis_records

    analysis_records.write(path, record)
    loaded = json.loads(path.read_text())
    assert loaded["kind"] == "thermal_analysis" and loaded["provenance"]["scenario_sha256"]
    assert [c["name"] for c in loaded["results"]["cases"]] == ["nominal", "hot", "cold"]
    written = records.write_tables(analysis, tmp_path / "tables", record)
    names = {p.name for p in written}
    assert {"thermal_summary.csv", "thermal_heat_flows.csv", "thermal_nominal_temperature.csv"} <= names
    assert all(p.with_suffix(p.suffix + ".provenance.json").exists() or
               (p.parent / (p.name + ".provenance.json")).exists() for p in written)
    plotted = records.write_plots(analysis, tmp_path / "plots", record)
    assert len(plotted) == 3 * (1 + len(analysis.cases[0].network.names))
    for path in plotted:
        root = ET.fromstring(path.read_text(encoding="utf-8"))
        assert root.tag.endswith("svg") and root.findall(".//{http://www.w3.org/2000/svg}polyline")
        assert (path.parent / (path.name + ".provenance.json")).exists()
    assert "battery operating" not in (tmp_path / "plots" / "thermal_cold_temperature.svg").read_text()


def test_the_cli_generates_a_model_and_solves_a_case(tmp_path, capsys):
    scenario = _scenario()
    raw = tmp_path / "in.json"
    sc = scenario.spacecraft[0]
    saved_thermal, sc.thermal = sc.thermal, None
    raw.write_text(scenario_text(scenario), encoding="utf-8")
    generated = tmp_path / "generated.json"
    assert cli.main(["thermal", str(raw), "--generate", str(generated)]) == 0
    assert "smallsat-1: 6 nodes, 3 conductors" in capsys.readouterr().out
    sc.thermal = saved_thermal
    full = tmp_path / "full.json"
    full.write_text(scenario_text(scenario), encoding="utf-8")
    out = tmp_path / "record.json"
    assert cli.main(["thermal", str(full), "--case", "cold", "--no-sizing", "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "case cold: periodic after" in printed and "battery:" in printed
    assert json.loads(out.read_text())["results"]["cases"][0]["name"] == "cold"
    assert cli.main(["thermal", str(raw)]) == 1


def test_the_cli_writes_each_case_s_network_for_other_tools(tmp_path, capsys):
    """``thermal --network DIR`` writes the CSV files and both decks of
    the case solved (thermal review R11)."""
    full = tmp_path / "full.json"
    full.write_text(scenario_text(_scenario()), encoding="utf-8")
    folder = tmp_path / "network"
    assert cli.main(["thermal", str(full), "--case", "cold", "--no-sizing", "--network", str(folder)]) == 0
    assert f"wrote the thermal network of 1 case(s) as 5 file(s) to {folder}" in capsys.readouterr().out
    assert sorted(p.name for p in folder.iterdir()) == [
        "thermal_network_cold.d", "thermal_network_cold.sinda", "thermal_network_cold_conductors.csv",
        "thermal_network_cold_loads.csv", "thermal_network_cold_nodes.csv"]


def test_the_exported_conductors_solve_as_the_model_s_own(solved, tmp_path):
    """The conductors written for another tool, read back as given
    conductances in place of the model's own, solve the cold case to the
    same temperatures: the export holds what the solver used."""
    from spacemissionstudio.thermal import exchange

    scenario, result, analysis = solved
    case = analysis.case("cold")
    paths = exchange.write_network(case, tmp_path, formats=("csv",))
    found = exchange.read_network_csv(paths[0], paths[1])
    assert {n.name: n.capacitance_j_k for n in found.nodes} == pytest.approx(
        dict(zip(case.network.names, case.network.capacitance_j_k, strict=True)), rel=1e-5)
    scenario = copy.deepcopy(scenario)  # the module's run stays as it was
    sc = scenario.spacecraft[0]
    pipes = {p.name for p in sc.thermal.heat_pipes}
    sc.thermal.conductors = [c for c in found.conductors if c.name not in pipes]
    assert {c.kind for c in sc.thermal.conductors} == {"value"}
    again = api.thermal(scenario, result, size_heaters=False, cases=["cold"]).case("cold")
    assert again.solution.temperature_c == pytest.approx(case.solution.temperature_c, abs=1e-3)


def _battery(analysis, power_w: float):
    """The battery's summary row in the cold case at a battery loss of ``power_w`` [W]."""
    from spacemissionstudio.schema.thermal import ThermalCaseConfig
    from spacemissionstudio.thermal import sweeps

    summary = sweeps._solve(analysis.prepared, ThermalCaseConfig("cold", "cold"),
                            {"dissipations[battery-loss].power_w": power_w}).summary
    return next(n for n in summary if n.name == "battery")


def test_goal_seek_finds_the_battery_heat_for_a_temperature(solved):
    """Goal seek on the run (thermal review R12): the battery dissipation
    at which the battery's mean temperature in the cold case is 2 K above
    its mean at 5 W, found within 0.1 K, and the case solved at that value
    gives it."""
    from spacemissionstudio.schema.thermal import ThermalCaseConfig
    from spacemissionstudio.thermal import goal_seek

    analysis = solved[2]
    target = _battery(analysis, 5.0).mean_c + 2.0
    found = goal_seek.seek(analysis.prepared, ThermalCaseConfig("cold", "cold"), "dissipations[battery-loss].power_w",
                           "battery", "mean", target, 0.0, 40.0)
    assert found.converged and abs(found.error_k) <= 0.1 and 5.0 < found.value < 40.0
    assert _battery(analysis, found.value).mean_c == pytest.approx(found.achieved_c, abs=1e-9)


def test_the_cli_seeks_a_goal(solved, tmp_path, capsys):
    """``thermal --seek PATH=LOW,HIGH --goal NODE:QUANTITY=DEGC`` prints
    each solve and the value found; a goal without a seek is refused."""
    target = 0.5 * (_battery(solved[2], 0.0).max_c + _battery(solved[2], 40.0).max_c)
    full = tmp_path / "full.json"
    full.write_text(scenario_text(_scenario()), encoding="utf-8")
    assert cli.main(["thermal", str(full), "--case", "cold", "--no-sizing", "--seek",
                     "dissipations[battery-loss].power_w=0,40", "--goal", f"battery:max={target:.3f}"]) == 0
    printed = capsys.readouterr().out
    assert f"goal seek in case cold: battery max {float(f'{target:.3f}'):g} degC" in printed
    assert "    found: dissipations[battery-loss].power_w = " in printed
    assert cli.main(["thermal", str(full), "--goal", "battery:max=0"]) == 2
    assert "--seek and --goal go together" in capsys.readouterr().err


def _synthetic_measurements(analysis, path, power_w: float) -> str:
    """CSV of the battery and bus as the cold case predicts them at a
    battery loss of ``power_w`` [W]: a test where the truth is known."""
    from spacemissionstudio.schema.thermal import ThermalCaseConfig
    from spacemissionstudio.thermal import sweeps

    case = sweeps._solve(analysis.prepared, ThermalCaseConfig("cold", "cold"),
                         {"dissipations[battery-loss].power_w": power_w})
    times = case.time_s[:: max(1, len(case.time_s) // 25)]
    rows = ["time_s,battery,bus [K]"]
    for t in times:
        rows.append(f"{t:.3f},{np.interp(t, case.time_s, case.temperature_c('battery')):.6f},"
                    f"{np.interp(t, case.time_s, case.temperature_c('bus')) + 273.15:.6f}")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def test_correlation_fits_the_battery_heat_of_a_synthetic_test(solved, tmp_path):
    """Correlation on the run (thermal review R13): measurements made by
    the case itself at a battery loss of 12 W; the comparison at the
    model's own value shows a difference, the fit of the battery loss
    finds 12 W and brings the RMS near zero."""
    from spacemissionstudio.schema.thermal import ThermalCaseConfig
    from spacemissionstudio.thermal import correlation

    analysis = solved[2]
    measured = correlation.read_measurements(_synthetic_measurements(analysis, tmp_path / "tvac.csv", 12.0))
    fitted = correlation.fit(analysis.prepared, ThermalCaseConfig("cold", "cold"), measured,
                             [correlation.FitParameter("dissipations[battery-loss].power_w", 0.0, 40.0)])
    assert fitted.before.rms_k > 0.5 and [row.name for row in fitted.before.rows] == ["battery", "bus"]
    assert fitted.converged and fitted.values[0] == pytest.approx(12.0, abs=0.1)
    assert fitted.after.rms_k < 0.05


def test_the_cli_compares_and_fits_measured_temperatures(solved, tmp_path, capsys):
    """``thermal --measured CSV`` prints each column's differences;
    with ``--fit`` it prints the values before and after; a fit without
    measurements is refused."""
    measured = _synthetic_measurements(solved[2], tmp_path / "tvac.csv", 12.0)
    full = tmp_path / "full.json"
    full.write_text(scenario_text(_scenario()), encoding="utf-8")
    assert cli.main(["thermal", str(full), "--case", "cold", "--no-sizing", "--measured", str(measured)]) == 0
    printed = capsys.readouterr().out
    assert "case cold against tvac.csv: RMS" in printed and "    battery (battery): mean" in printed
    assert cli.main(["thermal", str(full), "--case", "cold", "--no-sizing", "--measured", str(measured),
                     "--fit", "dissipations[battery-loss].power_w=0,40"]) == 0
    printed = capsys.readouterr().out
    assert "after the fit: RMS" in printed and "    dissipations[battery-loss].power_w: " in printed
    assert cli.main(["thermal", str(full), "--fit", "dissipations[battery-loss].power_w=0,40"]) == 2
    assert "--fit needs --measured" in capsys.readouterr().err


def test_a_stored_solve_shows_again_as_it_was_solved(solved, tmp_path):
    """A solve stored with its run (thermal coherence review S6) and
    replayed on the run gives every case's summary, notes, flows and
    events as the solve gave them, without solving again."""
    from datetime import datetime

    from spacemissionstudio.engine import run_store
    from spacemissionstudio.thermal import saved_solves, solver

    scenario, result, analysis = solved
    saved = run_store.save(tmp_path, 1, scenario.to_dict(), result, scenario.epoch_utc, datetime(2026, 12, 25, 6))
    record, arrays = saved_solves.capture(analysis, "a" * 64)
    run_store.save_thermal(tmp_path, saved.run_id, analysis.spacecraft, record, arrays)
    record, arrays = run_store.load_thermal(tmp_path, saved.run_id, analysis.spacecraft)
    calls = []
    original = solver.solve
    solver.solve = lambda *a, **k: calls.append(1) or original(*a, **k)
    try:
        again = saved_solves.replay(record, arrays, run_store.load_result(tmp_path, saved), analysis.spacecraft)
    finally:
        solver.solve = original
    assert calls == [] and [c.name for c in again.cases] == [c.name for c in analysis.cases]
    for before, after in zip(analysis.cases, again.cases):
        assert after.summary == before.summary and after.notes == before.notes
        assert after.events == before.events and after.heaters == before.heaters
        for node, flows in before.flows.items():
            for kind, series in flows.items():
                assert np.allclose(after.flows[node][kind], series)
    assert saved_solves.out_of_date(record, "a" * 64, "a" * 64) == []


def test_a_stored_solve_that_does_not_fit_its_network_is_refused(solved):
    """Temperatures stored for another network (a node fewer) are refused
    with the case's name, never shown."""
    from spacemissionstudio.thermal import saved_solves

    _scenario_, result, analysis = solved
    record, arrays = saved_solves.capture(analysis)
    arrays = dict(arrays, c0_temperature_k=arrays["c0_temperature_k"][:, :-1])
    with pytest.raises(saved_solves.StoredSolveError, match="do not fit the network"):
        saved_solves.replay(record, arrays, result, analysis.spacecraft)


# -- the traces (TR-R1b-05) ---------------------------------------------------------------------------------------

def _thermal_recomputed(trace):
    """A thermal summary value from its trace's inputs alone (None: a
    search's result, which the trace names)."""
    from spacemissionstudio.engine import equations

    entry = trace.equation_id
    assert entry in equations.EQUATIONS, trace.quantity
    if entry == "thermal.extreme":
        return trace.input("T_k")
    if entry == "thermal.mean":
        return trace.input("S") / trace.input("N")
    if entry == "thermal.cold_margin":
        return trace.input("T_min") - trace.input("T_op,min")
    if entry == "thermal.hot_margin":
        return trace.input("T_op,max") - trace.input("T_max")
    if entry == "thermal.limit_status":
        symbols = {q.symbol for q in trace.inputs}
        low, high = trace.input("T_min"), trace.input("T_max")
        for kind, short in (("survival", "sv"), ("operating", "op")):
            if f"T_{short},min" not in symbols:
                continue
            if low < trace.input(f"T_{short},min"):
                return f"below {kind}"
            if high > trace.input(f"T_{short},max"):
                return f"above {kind}"
        return "within" if len(symbols) > 2 else "none"
    if entry == "thermal.orbit_average":
        return trace.input("J") / trace.input("T_w")
    if entry == "thermal.heater_duty":
        return trace.input("t_on") / trace.input("T_run")
    if entry == "thermal.heater_energy":
        return trace.input("t_on") * trace.input("P") / 3600.0
    if entry == "thermal.heater_sized":
        return None
    if entry == "thermal.radiator_absorbed":
        return (trace.input("f_vis") * (trace.input("Q_sol") + trace.input("Q_alb"))
                + trace.input("f_ir") * trace.input("Q_ir"))
    if entry == "thermal.radiator_rejected":
        return trace.input("Q_e") - trace.input("Q_a")
    raise AssertionError(f"{trace.quantity}: no check for {entry}")


def _summary_values(case) -> dict:
    """Every summary value of ``case``, by its trace key."""
    from spacemissionstudio.thermal.results import limit_status

    values = {}
    for node in case.summary:
        base = f"node/{node.name}/"
        values.update({base + "min_c": node.min_c, base + "max_c": node.max_c, base + "mean_c": node.mean_c,
                       base + "status": limit_status(node)})
        if node.operating_c is not None:
            values.update({base + "cold_margin_k": node.cold_margin_k, base + "hot_margin_k": node.hot_margin_k})
        for kind, value in case.orbit_average[node.name].items():
            values[f"flow/{node.name}/{kind}"] = value
    for heater in case.heaters:
        base = f"heater/{heater.name}/"
        values.update({base + "duty": heater.duty, base + "energy_wh": heater.energy_wh,
                       base + "orbit_average_w": heater.orbit_average_w})
        if heater.sized_w is not None:
            values[base + "sized_w"] = heater.sized_w
    for radiator in case.radiators:
        base = f"radiator/{radiator.node}/"
        values.update({base + "emitted_w": radiator.emitted_w, base + "absorbed_w": radiator.absorbed_w,
                       base + "rejected_w": radiator.rejected_w})
    return values


def test_every_thermal_summary_value_is_recomputed_from_its_trace(solved):
    """TR-R1b-05: in each case, each node's extremes, mean, margins and
    limit status, its orbit-average heat flows, and each heater's duty,
    energy and orbit-average power have a trace whose value is the value,
    and the trace's equation gives it again from the trace's inputs
    alone. The battery is below its operating range, and the trace says
    so."""
    _scenario_, _result, analysis = solved
    reached = set()
    for case in analysis.cases:
        values = _summary_values(case)
        assert set(case.traces) == set(values), case.name
        for key, value in values.items():
            trace = case.traces[key]
            assert trace.value == value, (case.name, key)
            assert trace.id == f"thermal/{analysis.spacecraft}/{case.name}/{key}"
            expected = _thermal_recomputed(trace)
            if isinstance(expected, str):
                assert trace.value == expected, (case.name, key)
            elif expected is not None:
                assert trace.value == pytest.approx(expected, rel=1e-9, abs=1e-9), (case.name, key)
            assert trace.code.module == "spacemissionstudio.thermal.results", key
            reached.add(trace.equation_id)
        battery = case.traces["node/battery/status"]
        assert battery.value == "below operating"
        assert {q.source for q in battery.inputs} >= {"scenario: thermal.nodes[battery].operating_c"}
        heater = case.traces["heater/battery-heater/energy_wh"]
        assert heater.inputs[1].source == "scenario: thermal.heaters[battery-heater].power_w"
    assert {"thermal.extreme", "thermal.mean", "thermal.cold_margin", "thermal.hot_margin", "thermal.limit_status",
            "thermal.orbit_average", "thermal.heater_duty", "thermal.heater_energy"} <= reached


def test_a_radiator_and_a_sized_heater_are_traced(solved):
    """A face marked as a radiator gives its node's emitted, absorbed and
    rejected heat their traces, each computed again from its inputs; a
    sized heater's power names the search that found it."""
    import copy

    from spacemissionstudio.schema.thermal import ThermalCaseConfig
    from spacemissionstudio.thermal import analysis as thermal_analysis

    scenario, result, _analysis = solved
    thermal = copy.deepcopy(scenario.spacecraft[0].thermal)
    face = next(f for f in thermal.faces if f.part == "bus") if any(f.part == "bus" for f in thermal.faces) \
        else thermal.faces[0]
    face.radiator = True
    prepared = thermal_analysis.prepare(scenario, result, "smallsat-1")
    case = thermal_analysis.solve_case(prepared, ThermalCaseConfig("cold", "cold"), size_heaters=True,
                                       step_check=False, thermal=thermal)
    assert case.radiators
    values = _summary_values(case)
    assert set(case.traces) == set(values)
    for radiator in case.radiators:
        for key in ("emitted_w", "absorbed_w", "rejected_w"):
            trace = case.traces[f"radiator/{radiator.node}/{key}"]
            assert trace.value == pytest.approx(_thermal_recomputed(trace), rel=1e-9, abs=1e-9), key
    sized = case.traces["heater/battery-heater/sized_w"]
    assert sized.value == case.heaters[0].sized_w and sized.equation_id == "thermal.heater_sized"
