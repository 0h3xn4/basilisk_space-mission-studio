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
"""The run's bus load from the power budget (``engine.power_modes``,
System Budget Studio merge phases 2 and 4, decisions B-27 to B-33): the
load of each system mode and hold power by hand, the run that draws them,
the Mission Sequence step that switches the mode, and what refuses or
warns."""

from __future__ import annotations

import copy

import numpy as np
import pytest

import budgets_fixtures as fx
from spacemissionstudio import api
from spacemissionstudio.analyses.energy_balance import energy_balance
from spacemissionstudio.engine import power_modes, series_names
from spacemissionstudio.engine.service import SimulationService, SimulationServiceError
from spacemissionstudio.schema.power_modes import modes_used, rename_mode
from spacemissionstudio.schema.scenario import Scenario, ScenarioValidationError

CHAIN = 0.9 * (1.0 - 0.02)  # [-] the converter's efficiency and the distribution loss of the fixture's section
NOMINAL_W = 4.0 / CHAIN  # [W] the OBC alone
IMAGING_W = (4.0 + 12.0 * 0.5) / CHAIN  # [W] the OBC, and the camera on half the time
IMAGING_MARGINED_W = (4.0 * 1.05 + 6.0 * 1.2) * 1.1 / CHAIN  # [W] unit margins 5 % and 20 %, system margin 10 %
HOLD_W = 3.0 / CHAIN  # [W]
POWER = {"panel_area_m2": 0.4, "panel_efficiency": 0.28, "panel_normal_b": [0.0, 0.0, 1.0], "bus_idle_power_w": 7.0,
         "battery_capacity_wh": 150.0, "battery_initial_soc": 0.5}
STEP_S = 30.0  # [s] the starter template's


def hold(mode: str, watts, source: str = "wheel data sheet") -> dict:
    return {"attitude_mode": mode, "power_w": fx.sourced(watts, source), "bus": "main"}


def data(run=None, *, minutes: float = 10.0, sequence=(), power=None, **changes) -> dict:
    """The starter template with a power system, the fixture's section and
    ``budgets.run`` ``run``, for ``minutes``."""
    section = fx.section(**changes)
    if run is not None:
        section["run"] = run
    scenario = fx.scenario_data(section)
    scenario["spacecraft"][0]["power"] = {**POWER, **(power or {})}
    scenario["simulation_mode"] = "full_attitude"
    scenario["sim_settings"]["duration_days"] = minutes / 1440.0
    scenario["mission_sequence"] = list(sequence)
    return scenario


def built(*args, **kwargs) -> Scenario:
    scenario = Scenario.from_dict(data(*args, **kwargs))
    scenario.validate()
    return scenario


def switch(name: str, mode) -> dict:
    return {"kind": "assignment", "params": {"target": f"{name}.power.mode", "value": mode}}


def coast(minutes: float) -> dict:
    return {"kind": "propagate", "params": {"stop_condition": "duration", "duration_days": minutes / 1440.0}}


def name_of(scenario) -> str:
    return scenario.spacecraft[0].name


# -- the loads by hand ---------------------------------------------------------------------------------------------

def test_the_load_of_a_mode_is_its_average_source_power():
    """Each item's average times its duty cycle, through the converter and
    the distribution, with the margins only when the run asks for them."""
    loads = power_modes.run_loads(built({"initial_mode": "nominal"}).spacecraft[0])
    assert loads.load_w("nominal") == pytest.approx(NOMINAL_W, rel=1e-12)
    assert loads.load_w("imaging") == pytest.approx(IMAGING_W, rel=1e-12)
    margined = power_modes.run_loads(built({"initial_mode": "nominal", "margins": True}).spacecraft[0])
    assert margined.load_w("imaging") == pytest.approx(IMAGING_MARGINED_W, rel=1e-12)


def test_a_hold_power_adds_to_the_mode_through_its_bus():
    """The hold power goes through the same converter and loss; with
    margins it gets the system margin alone."""
    run = {"initial_mode": "nominal", "pointing_loads": [hold("sunSafePoint", 3.0)]}
    loads = power_modes.run_loads(built(run).spacecraft[0])
    assert loads.load_w("nominal", "sunSafePoint") == pytest.approx(NOMINAL_W + HOLD_W, rel=1e-12)
    assert loads.load_w("nominal", "hillPoint") == loads.load_w("nominal", None) == pytest.approx(NOMINAL_W)
    loads = power_modes.run_loads(built({**run, "margins": True}).spacecraft[0])
    assert loads.holds["sunSafePoint"] == pytest.approx(HOLD_W * 1.1, rel=1e-12)


def test_a_tool_that_takes_one_number_gets_the_first_load():
    """The thermal model's "bus" heat and the firmware bench: the constant
    load, or the load the run starts with."""
    assert power_modes.constant_load_w(built().spacecraft[0]) == 7.0
    assert power_modes.constant_load_w(built({"initial_mode": "imaging"}).spacecraft[0]) == pytest.approx(IMAGING_W)


# -- the run -------------------------------------------------------------------------------------------------------

def test_without_the_choice_the_run_draws_the_constant_load():
    """A section without ``run`` changes nothing: the same series and
    battery as a spacecraft without budgets."""
    plain = data()
    del plain["spacecraft"][0]["budgets"]
    bare, with_section = api.run(Scenario.from_dict(plain)), api.run(built())
    assert set(bare.series) == set(with_section.series)
    name = f"{name_of(built())}.battery_charge"
    assert np.array_equal(bare.series[name].data, with_section.series[name].data)
    assert not any(".power." in series for series in bare.series)


def test_a_constant_mode_drains_the_battery_like_the_same_constant_load():
    """The run in one mode is bit for bit the run whose constant bus load is
    that mode's source power: only where the number comes from differs."""
    scenario = built({"initial_mode": "imaging"})
    name = name_of(scenario)
    followed = api.run(scenario)
    constant = api.run(built(power={"bus_idle_power_w": power_modes.constant_load_w(scenario.spacecraft[0])}))
    for part in ("battery_charge", "battery_net_power"):
        assert np.array_equal(followed.series[f"{name}.{part}"].data, constant.series[f"{name}.{part}"].data)
    assert np.allclose(followed.series[f"{name}.power.bus_load"].data, IMAGING_W, rtol=1e-12)
    assert set(followed.series) == set(series_names.expected_series_names(scenario))


def test_a_sequence_step_switches_the_mode_where_it_stands():
    """4 minutes nominal, 3 minutes imaging, 3 minutes nominal: the load and
    the mode change on the first step after the assignment, and the battery
    loses exactly the energy of the three loads (the panel sees no Sun
    difference between the runs, so the difference to a nominal run is the
    camera's energy)."""
    name = name_of(built())
    scenario = built({"initial_mode": "nominal"},
                     sequence=[coast(4), switch(name, "imaging"), coast(3), switch(name, "nominal"), coast(3)])
    assert modes_used(scenario, scenario.spacecraft[0]) == ["nominal", "imaging"]
    result = api.run(scenario)
    load, mode = result.series[f"{name}.power.bus_load"], result.series[f"{name}.power.mode"]
    imaging = (load.time_s >= 240.0 - 1e-6) & (load.time_s < 420.0 - 1e-6)
    assert np.allclose(load.data[imaging], IMAGING_W) and np.allclose(load.data[~imaging], NOMINAL_W)
    assert np.array_equal(mode.data[:, 0], imaging.astype(float))
    nominal = api.run(built({"initial_mode": "nominal"}, sequence=[coast(4), coast(3), coast(3)]))
    difference = (nominal.series[f"{name}.battery_charge"].data[-1, 0]
                  - result.series[f"{name}.battery_charge"].data[-1, 0])  # [W*h]
    assert difference == pytest.approx((IMAGING_W - NOMINAL_W) * 180.0 / 3600.0, rel=1e-9)
    balance = energy_balance(result, scenario.spacecraft[0])
    by_mode = {item.mode: item for item in balance.run_modes}
    assert by_mode["imaging"].time_s == pytest.approx(180.0) and by_mode["nominal"].time_s == pytest.approx(390.0, abs=31)
    assert by_mode["imaging"].energy_wh == pytest.approx(IMAGING_W * 180.0 / 3600.0, rel=1e-9)
    assert sum(item.share for item in balance.run_modes) == pytest.approx(1.0)


def test_the_generation_does_not_depend_on_the_mode():
    """The energy balance adds the recorded load back to the net power."""
    generation = [energy_balance(api.run(scenario), scenario.spacecraft[0]).whole_run().generation_w
                  for scenario in (built(), built({"initial_mode": "imaging"}))]
    assert generation[0] == pytest.approx(generation[1], rel=1e-9)


def test_the_hold_power_follows_comms_pointing():
    """Template 19 points at the Sun and, during a pass, at the station: the
    bus load is the mode's plus the hold power of the pointing in force,
    one dynamics step after the switch (as the comms load)."""
    scenario = api.load(api.template("19_sun_pointing_comms_link")).to_dict()
    scenario["sim_settings"].update(dynamics_task_rate_s=1.0, integrator="rk2")
    scenario["spacecraft"][0]["budgets"] = fx.section(
        run={"initial_mode": "nominal", "pointing_loads": [hold("sun", 1.0), hold("station", 3.0)]})
    scenario = Scenario.from_dict(scenario)
    scenario.validate()
    result, name = api.run(scenario), name_of(scenario)
    load, pointing = result.series[f"{name}.power.bus_load"], result.series[f"{name}.comms_pointing.active_mode"]
    station = np.interp(load.time_s, pointing.time_s, pointing.data[:, 0])
    settled = (station == 0.0) | (station == 1.0)
    steps = np.flatnonzero(np.diff(station))
    for k in steps:
        settled[max(0, k - 2):k + 4] = False
    assert len(steps) >= 1 and np.any(station[settled] == 1.0)
    assert np.allclose(load.data[settled, 0], np.where(station[settled] == 1.0, NOMINAL_W + 3.0 / CHAIN,
                                                       NOMINAL_W + 1.0 / CHAIN))


# -- what refuses and what warns -----------------------------------------------------------------------------------

def refused(match: str, *args, **kwargs) -> None:
    with pytest.raises(ScenarioValidationError, match=match):
        built(*args, **kwargs)


def test_a_wrong_choice_is_refused():
    """An unknown mode, a mode step without ``budgets.run``, two hold powers
    for one attitude mode, and a run without a power system are refused."""
    name = name_of(built())
    refused("initial_mode 'safe' is not a system mode", {"initial_mode": "safe"})
    refused("does not follow its power budget", sequence=[switch(name, "imaging")])
    refused("'safe' is not a system mode", {"initial_mode": "nominal"}, sequence=[switch(name, "safe")])
    refused("pointing load", {"initial_mode": "nominal", "pointing_loads": [hold("sun", 1.0), hold("sun", 2.0)]})
    without_power = data({"initial_mode": "nominal"})
    without_power["spacecraft"][0]["power"] = None
    with pytest.raises(ScenarioValidationError, match="needs a power system"):
        Scenario.from_dict(without_power).validate()


def test_an_unknown_load_a_run_needs_stops_it_and_is_never_zero():
    """A TBD in the imaging mode: a run that stays nominal flies, a run that
    switches to imaging does not start, and the check says so before."""
    equipment = copy.deepcopy(fx.SECTION["equipment"])
    equipment[1]["power_modes"][0]["average_w"] = fx.sourced(None, "TBD")
    name = name_of(built())
    nominal = built({"initial_mode": "nominal"}, equipment=equipment)
    assert not [f for f in power_modes.findings(nominal) if f.rule_id == "budget.run_unknown_load"]
    api.run(nominal)
    switching = built({"initial_mode": "nominal"}, equipment=equipment, sequence=[coast(4), switch(name, "imaging")])
    assert "system mode imaging" in next(
        str(f) for f in power_modes.findings(switching) if f.rule_id == "budget.run_unknown_load")
    with pytest.raises(SimulationServiceError, match="the load of system mode 'imaging' is unknown"):
        SimulationService(switching).build()


def test_the_checks_warn_of_a_load_counted_twice_and_a_missing_hold_power():
    """The findings name a load the run draws besides the system mode, and an
    attitude mode without a hold power when another mode has one."""
    scenario = api.load(api.template("19_sun_pointing_comms_link")).to_dict()
    scenario["spacecraft"][0]["budgets"] = fx.section(
        run={"initial_mode": "nominal", "pointing_loads": [hold("station", 3.0)]})
    found = {f.rule_id: str(f) for f in power_modes.findings(Scenario.from_dict(scenario))}
    assert "comms pointing (15 W" in found["budget.run_counted_twice"]
    assert "no hold power for sun" in found["budget.run_no_hold_power"]


def test_renaming_a_mode_renames_the_steps_that_set_it():
    """A renamed system mode is renamed in the steps of its own spacecraft
    and not in those of another."""
    name = name_of(built())
    scenario = built({"initial_mode": "nominal"}, sequence=[coast(4), switch(name, "imaging")])
    assert rename_mode(scenario.mission_sequence, name, "imaging", "observing") == 1
    assert scenario.mission_sequence[1].params["value"] == "observing"
    assert rename_mode(scenario.mission_sequence, "another", "observing", "x") == 0


def test_the_section_saves_its_run_and_loads_it_back():
    """``budgets.run`` saves without its defaults and loads back equal."""
    run = {"initial_mode": "nominal", "pointing_loads": [hold("sunSafePoint", 3.0)]}
    scenario = built(run)
    saved = scenario.to_dict()["spacecraft"][0]["budgets"]["run"]
    assert saved == run  # margins false is left out
    assert Scenario.from_dict(scenario.to_dict()).spacecraft[0].budgets == scenario.spacecraft[0].budgets
