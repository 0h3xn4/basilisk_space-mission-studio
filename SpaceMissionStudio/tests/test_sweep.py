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
"""Parameter sweeps (UXR-S4, decisions PS-1 to PS-8): the ``sweep``
section, the values a sweep writes, the runner, ``sweep.json`` and the
``sweep`` command."""

import copy
import json
from pathlib import Path

import pytest

from spacemissionstudio import cli
from spacemissionstudio.engine import sweep, sweep_values
from spacemissionstudio.schema import GravityConfig, OrbitIC, Scenario, SpacecraftConfig
from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION
from spacemissionstudio.schema.command import Command
from spacemissionstudio.schema.scenario import (GroundStationConfig, MonteCarloRequirementConfig,
                                                ScenarioValidationError, SimSettings,
                                                load_scenario)
from spacemissionstudio.schema.sweep import SWEEPABLE_VALUES, SweepConfig, SweepVariableConfig

_ROOT = Path(__file__).resolve().parents[1]


def _scenario(variables=(), design="grid", **sweep_settings) -> Scenario:
    """A two-body 500 km orbit for a short orbit-only run, with a ground
    station, a labelled burn and, with ``variables``, a sweep of them."""
    sc = SpacecraftConfig(
        name="sat-1", dry_mass_kg=100.0,
        orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6878.1366, eccentricity=0.001,
                      inclination_deg=51.6, raan_deg=10.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0))
    scenario = Scenario(
        name="sweep test", epoch_utc="2030-01-01T00:00:00", simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=0), spacecraft=[sc],
        ground_stations=[GroundStationConfig(name="gs", latitude_deg=48.0, longitude_deg=11.0)],
        sim_settings=SimSettings(duration_days=0.02, dynamics_task_rate_s=30.0),
        mission_sequence=[Command("maneuver", label="burn", params={"spacecraft": "sat-1",
                                                                     "delta_v_m_s": [0.0, 1.0, 0.0],
                                                                     "frame": "vnb"}),
                          Command("propagate", label="coast", params={"duration_days": 0.02})])
    if variables:
        scenario.sweep = SweepConfig(variables=list(variables), design=design, **sweep_settings)
    return scenario


def _variable(value, target="sat-1", **kwargs):
    return SweepVariableConfig(value=value, target=target, **kwargs)


# -- the section --------------------------------------------------------------------------------------------------

def test_a_grid_takes_every_combination_and_a_paired_sweep_the_nth_values_together():
    """A grid of 3 x 2 values makes 6 points, the last variable changing
    fastest; a paired sweep of two variables of 3 values makes 3."""
    altitude = _variable("orbit.altitude_km", start=400.0, stop=600.0, count=3)
    mass = _variable("spacecraft.dry_mass_kg", values=[90.0, 110.0])
    grid = _scenario([altitude, mass]).sweep
    assert grid.point_count() == 6
    assert sweep.point_values(grid)[:3] == [
        {"orbit.altitude_km@sat-1": 400.0, "spacecraft.dry_mass_kg@sat-1": 90.0},
        {"orbit.altitude_km@sat-1": 400.0, "spacecraft.dry_mass_kg@sat-1": 110.0},
        {"orbit.altitude_km@sat-1": 500.0, "spacecraft.dry_mass_kg@sat-1": 90.0}]
    paired = _scenario([altitude, _variable("spacecraft.dry_mass_kg", values=[90.0, 100.0, 110.0])],
                       design="paired").sweep
    assert [list(p.values()) for p in sweep.point_values(paired)] == [[400.0, 90.0], [500.0, 100.0], [600.0, 110.0]]


@pytest.mark.parametrize("variable, design, message", [
    (_variable("orbit.colour"), "grid", "must be one of"),
    (_variable("run.duration_days", values=[1.0]), "grid", "belongs to the run; leave target empty"),
    (_variable("orbit.eccentricity", target=None, values=[0.1]), "grid", "needs a target: a spacecraft"),
    (_variable("orbit.eccentricity", target="sat-9", values=[0.1]), "grid", "is not one of this scenario's spacecraft"),
    (_variable("orbit.eccentricity", values=[0.1], start=0.0), "grid", "not both"),
    (_variable("orbit.eccentricity", start=0.0, stop=0.1), "grid", "missing count"),
    (_variable("orbit.eccentricity", start=0.0, stop=0.1, count=1), "grid", "count must be a whole number from 2"),
    (_variable("orbit.eccentricity", values=[0.1, 0.1]), "grid", "listed twice"),
    (_variable("orbit.eccentricity", values=[1.5]), "grid", "is outside 0 to 0.999"),
    (_variable("maneuver.delta_v_x_m_s", target="coast", values=[1.0]), "grid", "needs a maneuver command"),
    (_variable("lambert_transfer.time_of_flight_s", target="nowhere", values=[1.0]), "grid",
     "is not the label of a mission sequence command"),
    (_variable("ground_station.min_elevation_deg", target="sat-1", values=[5.0]), "grid",
     "is not one of this scenario's ground stations"),
    (_variable("environment.density_scale", target=None, values=[1.0]), "grid", "no spacecraft has drag"),
    (_variable("orbit.eccentricity", values=[0.1, 0.2]), "paired", None),
])
def test_a_sweep_that_cannot_be_flown_is_refused_with_its_reason(variable, design, message):
    """Each check of a variable names what is wrong (a paired sweep of one
    variable is fine)."""
    scenario = _scenario([variable], design=design)
    if message is None:
        scenario.validate()
        return
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_a_paired_sweep_needs_as_many_values_in_each_variable_and_the_point_limit_holds():
    """A paired sweep of 3 and 2 values is refused; a grid over the point
    limit is refused with the count it would make."""
    with pytest.raises(ScenarioValidationError, match=r"same number of values, got \[2, 3\]"):
        _scenario([_variable("orbit.eccentricity", values=[0.1, 0.2, 0.3]),
                   _variable("spacecraft.dry_mass_kg", values=[90.0, 110.0])], design="paired").validate()
    big = _scenario([_variable("orbit.altitude_km", start=400.0, stop=600.0, count=30),
                     _variable("spacecraft.dry_mass_kg", start=50.0, stop=150.0, count=20)])
    with pytest.raises(ScenarioValidationError, match="600 points is more than the point limit 400"):
        big.validate()
    big.sweep.point_limit = 600
    big.validate()


def test_the_section_saves_only_what_is_set_and_reads_back_the_same(tmp_path):
    """Without a sweep a scenario saves no ``sweep`` key; with one, the
    defaults and a variable's unused fields are left out, and loading
    gives the same section."""
    plain = _scenario()
    assert "sweep" not in plain.to_dict()
    scenario = _scenario([_variable("orbit.altitude_km", start=400.0, stop=600.0, count=3),
                          _variable("run.duration_days", target=None, values=[0.01, 0.02])], thread_count=2)
    saved = scenario.to_dict()["sweep"]
    assert saved == {"variables": [{"value": "orbit.altitude_km", "target": "sat-1", "start": 400.0, "stop": 600.0,
                                    "count": 3},
                                   {"value": "run.duration_days", "values": [0.01, 0.02]}], "thread_count": 2}
    path = tmp_path / "s.json"
    scenario.save(path)
    assert load_scenario(path).sweep == scenario.sweep


def test_a_version_28_file_opens_without_a_sweep_and_saves_as_the_current_version(tmp_path):
    """Schema 28 -> 29 only sets the version (decision PS-1)."""

    data = _scenario().to_dict()
    data["schema_version"] = 28
    path = tmp_path / "old.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    loaded = load_scenario(path)
    assert loaded.sweep is None and loaded.to_dict()["schema_version"] == CURRENT_SCHEMA_VERSION >= 29


def test_a_renamed_spacecraft_or_station_takes_its_sweep_variables_along():
    """``schema.sweep.rename`` follows a spacecraft or station rename, and
    leaves the other scope's variables alone."""
    from spacemissionstudio.schema import sweep as sweep_schema

    scenario = _scenario([_variable("orbit.eccentricity", values=[0.1]),
                          _variable("ground_station.min_elevation_deg", target="gs", values=[5.0])])
    sweep_schema.rename(scenario.sweep, "spacecraft", "sat-1", "sat-2")
    sweep_schema.rename(scenario.sweep, "spacecraft", "gs", "other")
    assert [v.target for v in scenario.sweep.variables] == ["sat-2", "gs"]


# -- the values ---------------------------------------------------------------------------------------------------

# A value of each sweepable value that the test scenario takes, and where the copy then holds it.
_WRITTEN = {
    "orbit.altitude_km": (600.0, lambda s, st: s.spacecraft[0].orbit.semi_major_axis_km == pytest.approx(6978.1366)),
    "orbit.semi_major_axis_km": (7000.0, lambda s, st: s.spacecraft[0].orbit.semi_major_axis_km == 7000.0),
    "orbit.eccentricity": (0.01, lambda s, st: s.spacecraft[0].orbit.eccentricity == 0.01),
    "orbit.inclination_deg": (97.0, lambda s, st: s.spacecraft[0].orbit.inclination_deg == 97.0),
    "orbit.raan_deg": (45.0, lambda s, st: s.spacecraft[0].orbit.raan_deg == 45.0),
    "orbit.arg_periapsis_deg": (30.0, lambda s, st: s.spacecraft[0].orbit.arg_periapsis_deg == 30.0),
    "orbit.anomaly_deg": (90.0, lambda s, st: s.spacecraft[0].orbit.true_anomaly_deg == 90.0),
    "spacecraft.dry_mass_kg": (120.0, lambda s, st: s.spacecraft[0].dry_mass_kg == 120.0),
    "spacecraft.propellant_kg": (0.8, lambda s, st: s.spacecraft[0].fuel_tank.propellant_mass_kg == 0.8),
    "spacecraft.drag_coeff": (2.4, lambda s, st: s.spacecraft[0].drag_coeff == 2.4),
    "spacecraft.drag_area_m2": (0.5, lambda s, st: s.spacecraft[0].drag_area_m2 == 0.5),
    "spacecraft.srp_coeff": (1.5, lambda s, st: s.spacecraft[0].srp_coeff == 1.5),
    "spacecraft.srp_area_m2": (0.4, lambda s, st: s.spacecraft[0].srp_area_m2 == 0.4),
    "power.battery_capacity_wh": (50.0, lambda s, st: s.spacecraft[0].power.battery_capacity_wh == 50.0),
    "power.panel_area_m2": (2.0, lambda s, st: s.spacecraft[0].power.panel_area_m2 == 2.0),
    "rf_link.tx_power_w": (5.0, lambda s, st: s.spacecraft[0].rf_link.tx_power_w == 5.0),
    "rf_link.tx_antenna_gain_dbi": (6.0, lambda s, st: s.spacecraft[0].rf_link.tx_antenna_gain_dbi == 6.0),
    "ground_station.min_elevation_deg": (5.0, lambda s, st: s.ground_stations[0].min_elevation_deg == 5.0),
    "maneuver.delta_v_x_m_s": (2.0, lambda s, st: s.mission_sequence[0].params["delta_v_m_s"] == [2.0, 1.0, 0.0]),
    "maneuver.delta_v_y_m_s": (3.0, lambda s, st: s.mission_sequence[0].params["delta_v_m_s"] == [0.0, 3.0, 0.0]),
    "maneuver.delta_v_z_m_s": (-1.0, lambda s, st: s.mission_sequence[0].params["delta_v_m_s"] == [0.0, 1.0, -1.0]),
    "maneuver.burn_time_s": (30.0, lambda s, st: s.mission_sequence[0].params["burn_time_s"] == 30.0),
    "propagate.duration_days": (0.01, lambda s, st: s.mission_sequence[1].params["duration_days"] == 0.01),
    "run.epoch_shift_days": (1.5, lambda s, st: s.epoch_utc == "2030-01-02T12:00:00"),
    "run.duration_days": (0.01, lambda s, st: s.sim_settings.duration_days == 0.01),
    "run.dynamics_step_s": (10.0, lambda s, st: s.sim_settings.dynamics_task_rate_s == 10.0),
    "environment.density_scale": (2.0, lambda s, st: st == {"density_scale": 2.0}),
}
_TARGETS = {"ground_station.min_elevation_deg": "gs", "maneuver.delta_v_x_m_s": "burn",
            "maneuver.delta_v_y_m_s": "burn", "maneuver.delta_v_z_m_s": "burn", "maneuver.burn_time_s": "burn",
            "propagate.duration_days": "coast",
            "lambert_transfer.time_of_flight_s": "transfer"}


def test_every_sweepable_value_has_one_writer_and_is_in_the_manual():
    """The table, the writers and the User Manual list the same values."""
    assert sweep_values.WRITTEN == frozenset(SWEEPABLE_VALUES)
    manual = (_ROOT / "USER_MANUAL.md").read_text(encoding="utf-8")
    assert [value for value in SWEEPABLE_VALUES if f"| `{value}` |" not in manual] == []


@pytest.mark.parametrize("value", sorted(set(SWEEPABLE_VALUES) - {"lambert_transfer.time_of_flight_s"}))
def test_each_value_is_written_into_a_copy_and_the_scenario_is_not_changed(value):
    """A point's copy holds the value where the run reads it; the scenario
    the sweep belongs to keeps its own; the copy has no sweep section."""
    number, holds = _WRITTEN[value]
    spec = SWEEPABLE_VALUES[value]
    target = None if spec.scope == "run" else _TARGETS.get(value, "sat-1")
    scenario = _tank_scenario() if value == "spacecraft.propellant_kg" else \
        _comms_scenario() if value.split(".")[0] in ("power", "rf_link") else _scenario()
    if value == "environment.density_scale":
        scenario.spacecraft[0].enable_drag = True
    if value == "maneuver.burn_time_s":
        scenario.mission_sequence[0].params.update(burn="finite", thrust_n=1.0, isp_s=220.0, burn_time_s=10.0)
    variable = SweepVariableConfig(value=value, target=target, values=[number])
    scenario.sweep = SweepConfig(variables=[variable])
    before = copy.deepcopy(scenario)
    point, settings = sweep_values.point_scenario(scenario, [(variable, number)])
    assert holds(point, settings)
    assert point.sweep is None and scenario == before


def test_a_lambert_time_of_flight_is_written_into_the_labelled_transfer():
    """``lambert_transfer.time_of_flight_s`` writes the labelled command's
    time of flight."""
    scenario = _scenario()
    scenario.mission_sequence = [Command("lambert_transfer", label="transfer", params={
        "spacecraft": "sat-1", "target_position_m": [-6.9e6, 1.0e6, 0.0], "time_of_flight_s": 2000.0})]
    variable = SweepVariableConfig(value="lambert_transfer.time_of_flight_s", target="transfer", values=[2500.0])
    scenario.sweep = SweepConfig(variables=[variable])
    point, _settings = sweep_values.point_scenario(scenario, [(variable, 2500.0)])
    assert point.mission_sequence[0].params["time_of_flight_s"] == 2500.0


def _comms_scenario() -> Scenario:
    """Template 19 with its spacecraft named sat-1: power and a downlink."""
    scenario = load_scenario(_ROOT / "spacemissionstudio" / "scenarios" / "templates" / "19_sun_pointing_comms_link.json")
    scenario.spacecraft[0].name = "sat-1"
    scenario.sweep = None
    return scenario


def _tank_scenario() -> Scenario:
    """Template 17: a spacecraft with a fuel tank of 1 kg holding 0.5 kg."""
    return load_scenario(_ROOT / "spacemissionstudio" / "scenarios" / "templates" / "17_fuel_tank_depletion.json")


def test_a_value_the_scenario_cannot_take_refuses_the_point_with_the_validations_reason():
    """More propellant than the tank holds, and an altitude around a body
    whose radius is not known, refuse the point."""
    tank = SweepVariableConfig(value="spacecraft.propellant_kg", target="sat-1", values=[2.0])
    with pytest.raises(ScenarioValidationError, match="propellant"):
        sweep_values.point_scenario(_tank_scenario(), [(tank, 2.0)])
    scenario = _scenario()
    scenario.gravity.central_body = "eros"
    altitude = SweepVariableConfig(value="orbit.altitude_km", target="sat-1", values=[10.0])
    with pytest.raises(sweep_values.SweepValueError, match="radius, which is not known for eros"):
        sweep_values.point_scenario(scenario, [(altitude, 10.0)])


def test_a_point_meets_a_requirement_or_not_and_a_missing_outcome_is_not_evaluated():
    """``judge``: the point's value against each limit; no verdict for a
    point that did not fly."""
    requirements = [MonteCarloRequirementConfig("R-ALT", "sat-1", "lowest_altitude", at_least=450.0, confidence=0.9),
                    MonteCarloRequirementConfig("R-DV", "sat-1", "delta_v", at_most=5.0, confidence=0.9)]
    point = sweep.SweepPoint(0, {}, status=sweep.OK, outcomes={"sat-1.lowest_altitude": 500.0})
    sweep.judge(point, requirements)
    assert point.requirements == {"R-ALT": sweep.MET, "R-DV": sweep.NOT_EVALUATED}
    assert point.verdict == sweep.NOT_EVALUATED
    point.outcomes["sat-1.delta_v"] = 7.0
    sweep.judge(point, requirements)
    assert point.verdict == sweep.NO and point.requirements["R-DV"] == sweep.NOT_MET
    failed = sweep.SweepPoint(1, {}, status=sweep.FAILED)
    sweep.judge(failed, requirements)
    assert failed.verdict == "" and failed.requirements == {}


def test_a_sweep_folder_must_be_new_empty_or_an_earlier_sweep_to_overwrite(tmp_path):
    """``check_folder``: another folder's files are never written over."""
    sweep.check_folder(tmp_path / "new", overwrite=False)
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "notes.txt").write_text("mine")
    with pytest.raises(sweep.SweepError, match="not empty and holds no sweep"):
        sweep.check_folder(tmp_path / "other", overwrite=True)
    (tmp_path / "old").mkdir()
    (tmp_path / "old" / sweep.SWEEP_FILE).write_text("{}")
    with pytest.raises(sweep.SweepError, match="holds an earlier sweep"):
        sweep.check_folder(tmp_path / "old", overwrite=False)
    sweep.check_folder(tmp_path / "old", overwrite=True)


# -- running ------------------------------------------------------------------------------------------------------

@pytest.mark.requires_basilisk
def test_a_sweep_flies_each_point_keeps_its_outcomes_and_a_point_flies_again_the_same(tmp_path):
    """Three points of altitude and eccentricity (the first with its
    perigee below the surface: invalid, kept with its reason) on two
    processes: the lowest altitude follows the value, the
    requirement is met above 450 km, ``sweep.json`` reads back, and the
    kept point flown again gives the outcomes the sweep kept."""
    scenario = _scenario([_variable("orbit.altitude_km", values=[400.0, 400.0, 600.0]),
                          _variable("orbit.eccentricity", values=[0.2, 0.0, 0.0])], thread_count=2)
    scenario.sweep.design = "paired"
    scenario.mission_sequence = []
    scenario.monte_carlo.requirements = [MonteCarloRequirementConfig("R-ALT", "sat-1", "lowest_altitude",
                                                                     at_least=450.0, confidence=0.9)]
    seen = []
    run = sweep.run_sweep(scenario, tmp_path / "sw", on_point=lambda point, done, total: seen.append((done, total)))
    statuses = [point.status for point in run.points]
    assert statuses == [sweep.INVALID, sweep.OK, sweep.OK] and not run.cancelled
    assert "semi_major_axis_km" in run.points[0].reason or "surface" in run.points[0].reason
    assert sorted(seen) == [(1, 3), (2, 3), (3, 3)]
    low, high = (run.points[k].outcomes["sat-1.lowest_altitude"] for k in (1, 2))
    assert low == pytest.approx(400.0, abs=15.0) and high == pytest.approx(600.0, abs=15.0)
    assert [run.points[k].verdict for k in (1, 2)] == [sweep.NO, sweep.YES]

    kept = sweep.load(tmp_path / "sw")
    assert [point.status for point in kept.points] == statuses
    assert kept.outcome_units["sat-1.lowest_altitude"] == "km" and kept.provenance["finished"] is True
    assert kept.scenario.sweep == scenario.sweep and kept.variables[0]["key"] == "orbit.altitude_km@sat-1"
    again, settings = sweep.point_from_file(kept, 2)
    _result, _summary, outcomes, _units = sweep.fly(again, settings)
    assert outcomes["sat-1.lowest_altitude"] == pytest.approx(kept.points[2].outcomes["sat-1.lowest_altitude"], rel=1e-9)


@pytest.mark.requires_basilisk
def test_a_cancelled_sweep_ends_its_processes_and_keeps_the_points_it_finished(tmp_path):
    """Cancel as the first point ends: the points not flown are kept as
    cancelled, and no child process is left."""
    import multiprocessing

    scenario = _scenario([_variable("run.duration_days", target=None, values=[0.005, 0.5, 0.6, 0.7])],
                         thread_count=1)
    scenario.mission_sequence = []
    ended = []
    run = sweep.run_sweep(scenario, tmp_path / "sw", on_point=lambda point, done, total: ended.append(point.index),
                          should_cancel=lambda: bool(ended))
    assert run.cancelled and run.points[0].status == sweep.OK
    assert {point.status for point in run.points[1:]} == {sweep.CANCELLED}
    assert multiprocessing.active_children() == []
    assert sweep.load(tmp_path / "sw").provenance["cancelled"] is True


@pytest.mark.requires_basilisk
def test_the_sweep_command_exits_5_for_a_requirement_not_met_and_summarizes_and_flies_a_point(tmp_path, capsys):
    """``sweep``: the points table and the CSV; status 5 when a point does
    not meet a requirement; ``--summarize`` again; ``--point`` writes what
    ``run --out-dir`` writes; usage errors are status 2."""
    scenario = _scenario([_variable("orbit.altitude_km", values=[400.0, 600.0])])
    scenario.mission_sequence = []
    scenario.monte_carlo.requirements = [MonteCarloRequirementConfig("R-ALT", "sat-1", "lowest_altitude",
                                                                     at_least=450.0, confidence=0.9)]
    path = tmp_path / "s.json"
    scenario.save(path)
    out, table = tmp_path / "sw", tmp_path / "points.csv"
    assert cli.main(["sweep", str(path), "--out", str(out), "--csv", str(table)]) == 5
    printed = capsys.readouterr()
    assert "Points: 2 ok" in printed.out and "do not meet every requirement: [0]" in printed.err
    assert table.read_text(encoding="utf-8").splitlines()[0].startswith("point,orbit.altitude_km@sat-1 [km],")
    assert (tmp_path / "points.csv.provenance.json").exists()
    assert cli.main(["sweep", str(path), "--out", str(out)]) == 1  # an earlier sweep, without --overwrite
    assert cli.main(["sweep", "--summarize", str(out)]) == 5
    assert cli.main(["sweep", "--summarize", str(out), "--point", "1", "--out-dir", str(tmp_path / "p1")]) == 0
    assert (tmp_path / "p1" / "provenance.json").exists()
    assert cli.main(["sweep", str(path), "--summarize", str(out)]) == 2
    assert cli.main(["sweep", str(path), "--point", "1"]) == 2
