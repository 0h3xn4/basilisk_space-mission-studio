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
"""Thermal review R7 (decisions TL-01 to TL-07): a dissipation's power
over time (table, eclipse, plan mode, ground contacts) and heater control
(thermostat on another node, backup thermostat, failed thermostat, duty
cycle, set points per mode), the section version they need, and the
heaters' power against the run's power budget. No Basilisk."""

from __future__ import annotations

import dataclasses
from types import SimpleNamespace as NS

import numpy as np
import pytest

from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.operations import execution
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.thermal import (PLAN_MODES, ThermalConfig, ThermalDissipationConfig,
                                               ThermalHeaterConfig, ThermalHeaterControlConfig, ThermalNodeConfig,
                                               ThermalProfileConfig, ThermalSolverConfig, compact)
from spacemissionstudio.thermal import network, schedules, solver
from spacemissionstudio.thermal.network import Heater, Network
from spacemissionstudio.thermal.solver import Loads

_K = network.ZERO_C_K


def test_the_plan_modes_are_the_executor_s():
    """The modes a profile and a set point name are those the flown plan
    records, in its order (``<sc>.plan.mode`` is an index into them)."""
    assert PLAN_MODES == execution.MODES


@pytest.mark.parametrize(("profile", "message"), [
    (ThermalProfileConfig("weekly"), "kind must be one of"),
    (ThermalProfileConfig("table", table=[[10.0, 1.0], [5.0, 0.0]]), "times must start at 0 s or later and increase"),
    (ThermalProfileConfig("table", table=[[0.0, 1.0], [600.0, 0.0]], repeat_s=300.0),
     "repeat_s must be longer than the table's last time"),
    (ThermalProfileConfig("eclipse", factors={"night": 0.0}), "'night' is not one of"),
    (ThermalProfileConfig("modes", factors={"nadir": -1.0}), "the factor of 'nadir' must be from 0"),
    (ThermalProfileConfig("contacts"), "give factors"),
])
def test_a_wrong_profile_is_refused_saying_why(profile, message):
    """A profile with an unknown kind or key, bad table times or a
    negative factor is refused, naming the dissipation."""
    item = ThermalDissipationConfig("payload", "bus", power_w=10.0, profile=profile)
    with pytest.raises(ScenarioValidationError, match=message):
        item.validate("sat: thermal")


@pytest.mark.parametrize(("control", "message"), [
    (ThermalHeaterControlConfig(failure="broken"), "failure must be one of"),
    (ThermalHeaterControlConfig(backup_c=[30.0, 20.0]), "backup_c must be \\[on, off\\]"),
    (ThermalHeaterControlConfig(duty=1.5), "duty"),
    (ThermalHeaterControlConfig(mode_c={"downlink": [0.0, 5.0]}), "'downlink' is not one of"),
])
def test_a_wrong_heater_control_is_refused_saying_why(control, message):
    """A heater control with an unknown failure or mode, a backup with on
    above off, or a duty above 1 is refused, naming the heater."""
    with pytest.raises(ScenarioValidationError, match=message):
        ThermalHeaterConfig("h", "bus", 5.0, 0.0, 5.0, control=control).validate("sat: thermal")


def test_a_profile_or_a_control_saves_as_version_8_and_none_as_before():
    """The saved form keeps only what is set; a profile or a control that
    sets anything makes it version 8, an empty control does not."""
    nodes = [ThermalNodeConfig("bus", capacitance_j_k=1000.0)]
    plain = ThermalConfig(nodes=nodes, heaters=[ThermalHeaterConfig("h", "bus", 5.0, 0.0, 5.0,
                                                                    control=ThermalHeaterControlConfig())])
    saved = compact(dataclasses.asdict(plain))
    assert saved["version"] == 1 and "control" not in saved["heaters"][0]
    profiled = dataclasses.replace(plain, dissipations=[ThermalDissipationConfig(
        "payload", "bus", power_w=10.0, profile=ThermalProfileConfig("eclipse", factors={"eclipse": 0.0}))])
    saved = compact(dataclasses.asdict(profiled))
    assert saved["version"] == 8 and saved["dissipations"][0]["profile"] == {"kind": "eclipse",
                                                                              "factors": {"eclipse": 0.0}}
    controlled = dataclasses.replace(plain, heaters=[ThermalHeaterConfig("h", "bus", 5.0, 0.0, 5.0,
                                                                         control=ThermalHeaterControlConfig(duty=0.5))])
    saved = compact(dataclasses.asdict(controlled))
    assert saved["version"] == 8 and saved["heaters"][0]["control"] == {"duty": 0.5}


def test_each_profile_kind_gives_its_factor_over_time():
    """A table repeats and interpolates, an eclipse profile follows the
    eclipse factor through the penumbra, a mode profile takes "other"
    outside the plan, a contact profile follows the access; on a case's
    own pass, modes and contacts take the run's mean."""
    t = np.array([0.0, 50.0, 100.0, 150.0, 250.0])
    table = ThermalProfileConfig("table", table=[[0.0, 0.0], [100.0, 2.0]], repeat_s=200.0)
    assert schedules.factor(table, t, None, None, None)[0] == pytest.approx([0.0, 1.0, 2.0, 2.0, 1.0])
    eclipse = ThermalProfileConfig("eclipse", factors={"sunlight": 1.0, "eclipse": 0.2})
    assert schedules.factor(eclipse, t, np.array([1.0, 0.5, 0.0, 0.0, 1.0]), None, None)[0] == pytest.approx(
        [1.0, 0.6, 0.2, 0.2, 1.0])
    modes = ThermalProfileConfig("modes", factors={"target": 3.0, "other": 0.5})
    mode = np.array([np.nan, 2.0, 1.0, 2.0, 2.0])
    assert schedules.factor(modes, t, None, mode, None)[0] == pytest.approx([0.5, 3.0, 1.0, 3.0, 3.0])
    assert schedules.factor(modes, t, None, None, None)[0] == pytest.approx([0.5] * 5)
    own = schedules.factor(modes, t, None, None, None, own_pass=True, run_mode=mode)
    assert own[0] == pytest.approx([2.1] * 5) and "own pass" in own[1]
    contacts = ThermalProfileConfig("contacts", factors={"contact": 4.0, "other": 0.0})
    assert schedules.factor(contacts, t, None, None, np.array([0, 1, 1, 0, 0.0]))[0] == pytest.approx(
        [0.0, 4.0, 4.0, 0.0, 0.0])


def _run(mode=None, access=None) -> ResultSet:
    result = ResultSet("synthetic")
    t = np.array([0.0, 100.0, 200.0, 300.0])
    if mode is not None:
        result.add(TimeSeries("sat.plan.mode", t, ("mode",), np.asarray(mode, float)[:, None], "-"))
    if access is not None:
        result.add(TimeSeries("kiruna.access_to_sat.has_access", t, ("has_access",),
                              np.asarray(access, float)[:, None], "-"))
        result.add(TimeSeries("svalbard.access_to_other.has_access", t, ("has_access",), np.ones((4, 1)), "-"))
    return result


def test_the_plan_mode_and_the_contacts_are_read_from_the_run():
    """The plan's mode holds from sample to sample (NaN before the plan);
    the contacts are this spacecraft's stations only."""
    at = np.array([-10.0, 0.0, 150.0, 300.0, 400.0])
    assert schedules.plan_mode(_run(mode=[1, 2, 2, 0]), "sat", at) == pytest.approx(
        [np.nan, 1.0, 2.0, 0.0, 0.0], nan_ok=True)
    assert schedules.plan_mode(_run(), "sat", at) is None
    assert schedules.in_contact(_run(access=[0, 1, 0, 0]), "sat", at) == pytest.approx([0, 0, 1, 0, 0])
    assert schedules.in_contact(_run(), "sat", at) is None


def _net(heaters, scheduled=(), m=1) -> Network:
    names = ["bus", "panel"][:m]
    return Network(names, np.full(m, 2000.0), ["given"] * m, [], [], [], [], np.zeros(m), [], list(heaters),
                   [None] * m, [None] * m, np.full(m, np.nan), scheduled=list(scheduled))


def _loads(m=1, span_s=40000.0, mode=None) -> Loads:
    t = np.array([0.0, span_s / 2.0, span_s])
    zero = np.zeros((3, m))
    return Loads(t, zero, zero, zero, np.full(m, 0.02 * solver.SIGMA), mode=mode)


def _solve(net, loads, start_c=20.0):
    times = solver.grid(0.0, float(loads.time_s[-1]), 30.0, loads.breaks_s)
    return solver.integrate(net, loads, times, np.full(len(net.names), start_c + _K))


def test_a_backup_thermostat_holds_a_stuck_closed_heater():
    """A stuck-closed thermostat keeps a 20 W heater on: the node climbs
    far past the set points. A backup thermostat in series at 40/45 degC
    holds it there; stuck open, the heater never comes on."""
    heater = Heater("h", 0, 20.0, 0.0 + _K, 5.0 + _K)
    stuck = _solve(_net([dataclasses.replace(heater, failure="stuck_closed")]), _loads())
    assert stuck.heater_on.all() and stuck.temperature_k[-1, 0] - _K > 60.0
    held = _solve(_net([dataclasses.replace(heater, failure="stuck_closed", backup_k=(40.0 + _K, 45.0 + _K))]),
                  _loads())
    late = held.temperature_k[len(held.time_s) // 2:, 0] - _K
    assert late.max() < 46.0 and late.min() > 39.0 and not held.heater_on.all()
    off = _solve(_net([dataclasses.replace(heater, failure="stuck_open")]), _loads())
    assert not off.heater_on.any()


def test_a_thermostat_on_another_node_and_set_points_by_mode():
    """The thermostat reads its sensor node: a heater on a node of its own
    stays on while the cold sensor node is below its set point. Set
    points by plan mode take over while the plan is in that mode."""
    sensor = Heater("h", 0, 5.0, 0.0 + _K, 5.0 + _K, sensed=(1,), sensed_weights=(1.0,))
    run = _solve(_net([sensor], m=2), _loads(m=2), start_c=-20.0)
    assert run.heater_on[1:].all()  # the panel has no heater and stays cold
    by_mode = Heater("h", 0, 30.0, -10.0 + _K, -5.0 + _K, mode_k=((PLAN_MODES.index("target"), 30.0 + _K,
                                                                   35.0 + _K),))
    plain = _solve(_net([by_mode]), _loads(), start_c=0.0)
    targeted = _solve(_net([by_mode]), _loads(mode=np.array([2.0, 2.0, 2.0])), start_c=0.0)
    assert plain.temperature_k[-1, 0] - _K < 0.0 < 29.0 < targeted.temperature_k[-1, 0] - _K < 36.0


def test_network_build_takes_profiles_and_control():
    """A profiled dissipation leaves the constant part and is listed with
    its profile; a heater's duty scales its power, its sensor node and its
    backup reach the network."""
    sc = NS(name="sat", model=None)
    thermal = ThermalConfig(
        nodes=[ThermalNodeConfig("bus", capacitance_j_k=1000.0), ThermalNodeConfig("tank", capacitance_j_k=500.0)],
        dissipations=[ThermalDissipationConfig("obc", "bus", power_w=4.0),
                      ThermalDissipationConfig("payload", "bus", power_w=10.0,
                                               profile=ThermalProfileConfig("eclipse", factors={"eclipse": 0.0}))],
        heaters=[ThermalHeaterConfig("h", "bus", 8.0, 0.0, 5.0, control=ThermalHeaterControlConfig(
            sensor_node="tank", duty=0.25, backup_c=[30.0, 35.0], mode_c={"sun": [10.0, 15.0]}))])
    net = network.build(sc, thermal, NS(facets=[], contacts=[], parts={}))
    assert net.dissipation_w == pytest.approx([4.0, 0.0])
    assert [d[3] for d in net.dissipations] == ["given", "given, profile eclipse"]
    (name, weights, profile), = net.scheduled
    assert name == "payload" and weights == pytest.approx([10.0, 0.0]) and profile.kind == "eclipse"
    heater = net.heaters[0]
    assert heater.power_w == pytest.approx(2.0) and heater.sensed == (1,)
    assert heater.backup_k == pytest.approx((30.0 + _K, 35.0 + _K))
    assert heater.set_points(0.0) == pytest.approx((10.0 + _K, 15.0 + _K))
    assert heater.set_points(None) == heater.set_points(1.0) == pytest.approx((0.0 + _K, 5.0 + _K))
    internal, mode, notes = schedules.scheduled_loads(net, "sat", None, np.array([0.0, 10.0]), np.array([1.0, 0.0]))
    assert np.allclose(internal, [[10.0, 0.0], [0.0, 0.0]]) and mode is None
    assert "dissipation payload: eclipse profile" in notes[0] and "heater h: the run flew no plan" in notes[1]


def test_the_heaters_are_set_against_the_power_budget():
    """The heaters' orbit-average power and energy per orbit are noted
    beside the run's mean power surplus; more than the surplus is a
    finding."""
    case = NS(name="cold", heaters=[NS(orbit_average_w=6.0), NS(orbit_average_w=3.0)])
    result = ResultSet("synthetic")
    result.add(TimeSeries("sat.battery_net_power", np.array([0.0, 1.0]), ("net_power",),
                          np.array([[4.0], [10.0]]), "W"))
    note, finding = schedules.heater_budget(case, "sat", result, 6000.0)
    assert note == "heaters: 9 W orbit average (15 Wh per orbit); the run's power budget, without them, has a mean " \
                   "surplus of 7 W"
    assert finding.rule_id == "thermal.heater_power" and "more than the power budget's mean surplus of 7 W" in finding
    assert schedules.heater_budget(NS(name="cold", heaters=[NS(orbit_average_w=0.0)]), "sat", result, 6000.0) == (
        None, None)
    assert schedules.heater_budget(case, "sat", ResultSet("x"), 6000.0)[0].endswith("no power budget to compare with")


def test_a_profile_reaches_the_solver_as_internal_heat():
    """The solver takes a profiled dissipation's heat (internal loads)
    where the constant part used to be: a node with a 10 W unit on only
    half the time ends where a 5 W unit would."""
    profile = ThermalProfileConfig("table", table=[[0.0, 1.0], [299.0, 1.0], [300.0, 0.0], [599.0, 0.0]],
                                   repeat_s=600.0)
    net = _net([], scheduled=[("unit", np.array([10.0]), profile)])
    loads = _loads(span_s=60000.0)
    t = solver.grid(0.0, 60000.0, 30.0, loads.breaks_s)
    loads = Loads(t, np.zeros((len(t), 1)), np.zeros((len(t), 1)), np.zeros((len(t), 1)), loads.emission_w_k4)
    loads.internal_w, _mode, _notes = schedules.scheduled_loads(net, "sat", None, t, np.ones(len(t)))
    steady = solver.steady_state(net, np.array([5.0]), loads.emission_w_k4)
    sol = solver.solve(net, loads, ThermalSolverConfig(start="steady"), period_s=600.0)
    assert float(np.mean(sol.temperature_c[-40:, 0])) == pytest.approx(float(steady[0]) - _K, abs=1.0)


@pytest.mark.requires_basilisk
def test_a_profile_and_a_failed_thermostat_solve_on_a_run():
    """Template 33 on a short run: the avionics switched off in eclipse
    dissipate their bus power in sunlight only; heater A stuck closed is on
    all the time; the case notes both and the heaters against the power
    budget."""
    from spacemissionstudio import api

    path = api.template("33_microsat_thermal")
    scenario = api.load(path)
    scenario.sim_settings.duration_days = 0.07
    sc = scenario.spacecraft[0]
    sc.thermal.dissipations[0].profile = ThermalProfileConfig("eclipse", factors={"eclipse": 0.0})
    sc.thermal.heaters[0].control = ThermalHeaterControlConfig(failure="stuck_closed")
    result = api.run(scenario)
    case = api.thermal(scenario, result, base_dir=path.parent, cases=["cold"], size_heaters=False).case("cold")
    notes = "\n".join(case.notes)
    assert "dissipation avionics: eclipse profile, x1 in sunlight, x0 in eclipse" in notes
    assert "heaters: " in notes and "W orbit average" in notes
    heater = next(h for h in case.heaters if h.name == "battery heater A")
    assert heater.duty == pytest.approx(1.0) and heater.orbit_average_w == pytest.approx(8.0)
    flow = case.flows["avionics"]["dissipation"]
    light = np.interp(case.time_s, case.sunlight[0], case.sunlight[1])
    bus = float(sc.power.bus_idle_power_w)
    assert float(np.max(flow)) == pytest.approx(bus) and float(np.min(flow)) == pytest.approx(0.0, abs=1e-9)
    assert float(np.median(flow[light > 0.99])) == pytest.approx(bus)
    assert float(np.median(flow[light < 0.01])) == pytest.approx(0.0, abs=1e-9)
