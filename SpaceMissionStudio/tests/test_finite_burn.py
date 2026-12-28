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
"""Finite burns of the Mission Sequence (``maneuver`` with ``burn``
"finite", decisions FB-1 to FB-8): the numbers of ``engine.finite_burn``,
the rules of the schema, and the burn that a run flies."""

import json
import math

import numpy as np
import pytest

from spacemissionstudio.constants import EARTH_GM_M3_S2
from spacemissionstudio.engine import finite_burn
from spacemissionstudio.form_fields import step_fields, step_params
from spacemissionstudio.schema import migrations
from spacemissionstudio.schema.command import Command, finite_burn_spacecraft
from spacemissionstudio.schema.scenario import (DispersionConfig, GravityConfig, OrbitIC, Scenario,
                                                ScenarioValidationError, SimSettings, SpacecraftConfig)

MASS_KG, THRUST_N, ISP_S, DELTA_V_M_S = 500.0, 100.0, 300.0, 100.0
A_M = 7.0e6
CIRCULAR_M_S = math.sqrt(EARTH_GM_M3_S2 / A_M)


def _along(r, v):
    return v / np.linalg.norm(v)


def test_the_rocket_equation_goes_both_ways():
    """100 m/s from 500 kg at 300 s: 500 (1 - exp(-100 / (9.80665 x 300))) =
    16.71 kg, which leaves at 100 / (9.80665 x 300) kg/s in 491.6 s. The
    burn time gives the delta-V back."""
    used = finite_burn.propellant_kg(DELTA_V_M_S, MASS_KG, ISP_S)
    time_s = finite_burn.burn_time_s(DELTA_V_M_S, MASS_KG, THRUST_N, ISP_S)
    assert used == pytest.approx(500.0 * (1.0 - math.exp(-100.0 / (9.80665 * 300.0))), rel=1e-12)
    assert time_s == pytest.approx(used * 9.80665 * 300.0 / 100.0, rel=1e-12) and round(time_s, 1) == 491.6
    assert finite_burn.delta_v_m_s(time_s, MASS_KG, THRUST_N, ISP_S) == pytest.approx(DELTA_V_M_S, rel=1e-12)
    assert finite_burn.delta_v_m_s(1.0e6, MASS_KG, THRUST_N, ISP_S) == math.inf


def test_a_burn_that_would_use_the_spacecraft_up_is_refused():
    """At most 95 % of the mass can be propellant."""
    finite_burn.check_mass(9.80665 * ISP_S * math.log(1.0 / 0.06), MASS_KG, ISP_S)
    for delta_v in (9.80665 * ISP_S * math.log(1.0 / 0.04), math.inf):
        with pytest.raises(finite_burn.FiniteBurnError, match="whole mass is 500 kg"):
            finite_burn.check_mass(delta_v, MASS_KG, ISP_S)


def _loss(thrust_n: float, centered: bool, direction) -> float:
    """The loss [m/s] of a burn on the circular orbit whose planned point is on the x axis."""
    r, v = np.array([A_M, 0.0, 0.0]), np.array([0.0, CIRCULAR_M_S, 0.0])
    back = 0.5 * finite_burn.burn_time_s(DELTA_V_M_S, MASS_KG, thrust_n, ISP_S) * CIRCULAR_M_S / A_M if centered else 0
    c, s = math.cos(back), math.sin(back)
    turn = np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])
    return finite_burn.gravity_loss_m_s(turn @ r, turn @ v, (r, v), EARTH_GM_M3_S2, DELTA_V_M_S, MASS_KG, thrust_n,
                                        ISP_S, direction)


def test_the_gravity_loss_of_a_held_centred_burn_is_that_of_the_literature():
    """A thrust held in inertial axes over a short arc of a circular orbit
    loses (w T)^2 / 24 of the delta-V (Robbins 1966), with w the rate of the
    orbit and T the burn time. Four times the thrust loses 16 times less."""
    held = np.array([0.0, 1.0, 0.0])
    losses = [_loss(thrust, True, lambda r, v: held) for thrust in (100.0, 400.0)]
    for thrust, loss in zip((100.0, 400.0), losses):
        arc = CIRCULAR_M_S / A_M * finite_burn.burn_time_s(DELTA_V_M_S, MASS_KG, thrust, ISP_S)  # [rad]
        assert loss == pytest.approx(DELTA_V_M_S * arc * arc / 24.0, rel=0.06)
    assert losses[0] / losses[1] == pytest.approx(16.0, rel=0.05)


def test_a_burn_that_follows_the_velocity_or_is_centred_loses_less():
    """Steering with the orbit saves most of the loss, and so does a burn
    centred on its point instead of started there."""
    held = np.array([0.0, 1.0, 0.0])
    assert 0.0 < _loss(100.0, True, _along) < 0.1 * _loss(100.0, True, lambda r, v: held)
    assert _loss(100.0, True, lambda r, v: held) < 0.4 * _loss(100.0, False, lambda r, v: held)


def test_a_burn_across_the_velocity_has_no_gravity_loss_figure():
    """A plane change hardly changes the energy, so there is nothing to compare."""
    assert _loss(100.0, True, lambda r, v: np.array([0.0, 0.0, 1.0])) is None


# -- the scenario --------------------------------------------------------------------------------------------------


def _burn(label: str = "burn", **params) -> Command:
    return Command("maneuver", label, {"spacecraft": "sat", "delta_v_m_s": [DELTA_V_M_S, 0.0, 0.0], "frame": "vnb",
                                       "burn": "finite", "thrust_n": THRUST_N, "isp_s": ISP_S, **params})


def _coast(days: float = 0.01) -> Command:
    return Command("propagate", "coast", {"stop_condition": "duration", "duration_days": days})


def _scenario(*steps: Command, step_s: float = 10.0) -> Scenario:
    return Scenario(
        name="finite", epoch_utc="2026-06-01T00:00:00",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        spacecraft=[SpacecraftConfig(name="sat", dry_mass_kg=MASS_KG, orbit=OrbitIC(
            type="classical_elements", semi_major_axis_km=A_M / 1000.0, eccentricity=0.0, inclination_deg=51.0,
            raan_deg=30.0, arg_periapsis_deg=0.0, true_anomaly_deg=10.0))],
        sim_settings=SimSettings(duration_days=0.1, dynamics_task_rate_s=step_s, integrator="rkf78"),
        mission_sequence=list(steps))


@pytest.mark.parametrize("change, words", [
    ({"burn": "slow"}, "maneuver.burn 'slow' must be one of"),
    ({"thrust_n": 0.0}, "maneuver.thrust_n must be a number > 0"),
    ({"thrust_n": None}, "maneuver.thrust_n must be a number > 0"),
    ({"isp_s": "300"}, "maneuver.isp_s must be a number > 0"),
    ({"burn_time_s": -1.0}, "maneuver.burn_time_s must be a number > 0"),
    ({"delta_v_m_s": [0.0, 0.0, 0.0]}, "it gives the direction"),
    ({"timing": "end"}, "maneuver.timing 'end' must be one of"),
    ({"steering": "sun"}, "maneuver.steering 'sun' must be one of"),
])
def test_a_finite_burn_that_cannot_be_flown_is_refused(change, words):
    """Each wrong value is named with its field."""
    with pytest.raises(ScenarioValidationError, match=words):
        _scenario(_burn(**change)).validate()


@pytest.mark.parametrize("before, words", [
    ([], "must be a propagate"),
    ([_coast(), _burn("first")], "must be a propagate"),
    ([Command("propagate", None, {"stop_condition": "event", "event_kind": "pass_end", "spacecraft": "sat",
                                  "ground_station": "gs"})], "cannot follow a propagate to pass_end"),
])
def test_a_centred_burn_needs_a_propagate_whose_end_is_known(before, words):
    """The propagate before it stops early; a pass is known only when it comes."""
    with pytest.raises(ScenarioValidationError, match=words):
        _scenario(*before, _burn(timing="centered")).validate()


def test_a_step_that_is_off_does_not_stand_between_a_propagate_and_its_centred_burn():
    """The rule looks at the steps that run."""
    off = _burn("off")
    off.enabled = False
    scenario = _scenario(_coast(), off, _burn(timing="centered"))
    scenario.validate()
    assert finite_burn_spacecraft(scenario.mission_sequence) == ["sat"] and finite_burn_spacecraft([off]) == []


def test_a_version_37_file_reads_as_38_unchanged():
    """The new version only marks what older versions cannot read."""
    data = json.loads(json.dumps(_scenario(_coast()).to_dict()))
    data["schema_version"] = 37
    moved = migrations.migrate(json.loads(json.dumps(data)))
    assert moved.pop("schema_version") >= 38
    data.pop("schema_version")
    assert moved["mission_sequence"] == data["mission_sequence"]


# -- the run -------------------------------------------------------------------------------------------------------


def _fly(*steps: Command, **settings):
    from spacemissionstudio.engine.mission_engine import MissionEngine

    engine = MissionEngine(_scenario(*steps, **settings))
    result, summary = engine.run()
    return engine, result, summary


def _last(result, name: str) -> float:
    return float(np.asarray(result.series[f"sat.finite_burn.{name}"].data).ravel()[-1])


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("step_s, limit_m", [(10.0, 3.0), (2.0, 0.12)])
def test_the_flown_burn_is_the_two_body_burn(step_s, limit_m):
    """A burn held in inertial axes ends where an independent integration
    (RK4 with the exact mass at each stage) puts it. The difference falls
    with the square of the step."""
    from spacemissionstudio.engine.mid_step import kepler_shift

    engine, _result, summary = _fly(_burn(frame="inertial"), _coast(), step_s=step_s)
    _engine, plain, _summary = _fly(_coast(), step_s=step_s)
    mu, burn, state = engine.service.mu, summary.burns[0], summary.command_states["burn"]
    r0, v0 = (np.asarray(plain.series[f"sat.{name}_N"].data)[0] for name in ("position", "velocity"))
    axis = np.array([1.0, 0.0, 0.0])
    r, v = finite_burn.fly(r0, v0, mu, burn.burn_time_s, MASS_KG, THRUST_N, ISP_S, lambda _r, _v: axis)
    r, v = kepler_shift(r, v, mu, state.t_s - burn.burn_time_s)  # to the end of the burn's last step
    assert np.linalg.norm(state.position_m["sat"] - r) < limit_m
    assert np.linalg.norm(state.velocity_m_s["sat"] - v) < 0.01


@pytest.mark.requires_basilisk
def test_a_burn_gives_its_delta_v_its_propellant_and_its_event():
    """The series, the summary, the hub's mass and the Events tab agree on
    the rocket equation's numbers, and the delta-V of a burn with a burn
    time is the one that the time gives."""
    from spacemissionstudio.engine import events

    engine, result, summary = _fly(_coast(), _burn("raise"), _coast(), _burn("again", burn_time_s=60.0), _coast())
    first, second = summary.burns
    used = finite_burn.propellant_kg(DELTA_V_M_S, MASS_KG, ISP_S)
    assert (first.label, first.spacecraft, first.start_s) == ("raise", "sat", 860.0)  # the last step in 864 s
    assert first.delta_v_m_s == pytest.approx(DELTA_V_M_S) and first.propellant_kg == pytest.approx(used)
    assert second.burn_time_s == pytest.approx(60.0)
    assert second.propellant_kg == pytest.approx(60.0 * THRUST_N / (9.80665 * ISP_S), rel=1e-9)
    assert _last(result, "delta_v") == pytest.approx(first.delta_v_m_s + second.delta_v_m_s, abs=1e-9)
    assert _last(result, "propellant_used") == pytest.approx(first.propellant_kg + second.propellant_kg, abs=1e-9)
    assert _last(result, "gravity_loss") == pytest.approx(first.gravity_loss_m_s + second.gravity_loss_m_s)
    hub = engine.service.spacecraft_handles["sat"].sc_object.hub
    assert hub.mHub == pytest.approx(MASS_KG - first.propellant_kg - second.propellant_kg)
    burns = [event for event in events.extract_events(result) if event.kind == events.BURN]
    assert [round(event.quantity("delta_v"), 6) for event in burns] == [
        round(first.delta_v_m_s, 6), round(second.delta_v_m_s, 6)]
    assert burns[0].quantity("propellant") == pytest.approx(used) and burns[0].label == "finite burn"
    assert "100.000 m/s in 491.6 s, 16.71 kg of propellant, gravity loss" in first.text()


@pytest.mark.requires_basilisk
def test_a_centred_burn_has_its_middle_at_the_event():
    """The propagate to the apoapsis stops half the burn time before it, so
    the apoapsis of the orbit before the burn is in the middle of the arc."""
    to_apoapsis = Command("propagate", "to apoapsis", {"stop_condition": "event", "event_kind": "apoapsis",
                                                       "spacecraft": "sat"})
    kick = Command("maneuver", "kick", {"spacecraft": "sat", "delta_v_m_s": [50.0, 0.0, 0.0], "frame": "vnb"})
    _engine, _result, plain = _fly(kick, to_apoapsis)
    _engine, _result, centred = _fly(kick, to_apoapsis, _burn(timing="centered"))
    burn = centred.burns[0]
    middle_s = burn.start_s + 0.5 * burn.burn_time_s
    assert middle_s == pytest.approx(plain.command_states["to apoapsis"].t_s, abs=10.0)  # [s] one dynamics step


@pytest.mark.requires_basilisk
def test_a_centred_burn_with_no_time_to_start_early_is_refused():
    """Half of a 491.6 s burn does not fit into a propagate of 86 s."""
    from spacemissionstudio.engine.mission_engine import MissionEngineError

    with pytest.raises(MissionEngineError, match="would have to start 246 s before its end"):
        _fly(_coast(0.001), _burn(timing="centered"))
    with pytest.raises(MissionEngineError, match="whole mass is 500 kg"):
        _fly(_burn(delta_v_m_s=[20000.0, 0.0, 0.0]))


@pytest.mark.requires_basilisk
def test_steering_with_the_orbit_raises_it_more():
    """With the thrust along the velocity all the way, the same delta-V loses
    much less. The loss in the report is that of the orbit flown: 100 m/s
    less the instant burn that gives its energy."""
    for steering, most in (("inertial", 5.0), ("frame", 0.2)):
        engine, _result, summary = _fly(_burn(steering=steering))
        mu, state = engine.service.mu, summary.command_states["burn"]
        r, v = state.position_m["sat"], state.velocity_m_s["sat"]
        energy = 0.5 * v @ v - mu / np.linalg.norm(r)  # [J/kg]
        instant_m_s = math.sqrt(2.0 * (energy + mu / A_M)) - math.sqrt(mu / A_M)  # that gives the same energy
        assert 0.0 < summary.burns[0].gravity_loss_m_s < most
        assert summary.burns[0].gravity_loss_m_s == pytest.approx(DELTA_V_M_S - instant_m_s, abs=2e-3)


@pytest.mark.requires_basilisk
def test_an_impulsive_burn_runs_as_before():
    """Without a finite burn a run has no controller, no series and no burn report."""
    engine, result, summary = _fly(Command("maneuver", "kick", {"spacecraft": "sat", "frame": "vnb",
                                                               "delta_v_m_s": [1.0, 0.0, 0.0]}), _coast())
    assert engine.service.spacecraft_handles["sat"].finite_burn_controller is None
    assert summary.burns == [] and not any("finite_burn" in name for name in result.series)


@pytest.mark.requires_basilisk
def test_a_drawn_burn_error_scales_a_finite_burn(tmp_path):
    """A Monte Carlo magnitude error of +10 % gives 110 m/s over a longer
    burn: the thrust stays, and more propellant leaves."""
    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    scenario = _scenario(_coast(0.001), _burn(), _coast(0.001))
    scenario.monte_carlo.enabled, scenario.monte_carlo.num_runs = True, 1
    scenario.monte_carlo.dispersions = [DispersionConfig("sat", "burn_magnitude_error", "uniform",
                                                         bounds=[10.0, 10.0])]
    scenario.validate()
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / "batch") == []
    batch = mcr.load(tmp_path / "batch")
    _engine, larger, _summary = _fly(_coast(0.001), _burn(delta_v_m_s=[110.0, 0.0, 0.0]), _coast(0.001))
    times = np.asarray(batch.time_s)
    flown = larger.series["sat.position_N"]
    at = [int(np.argmin(np.abs(np.asarray(flown.time_s) - t))) for t in times]
    assert np.max(np.abs(np.asarray(flown.data)[at] - batch.positions["sat"][0])) < 1e-3  # [m]


@pytest.mark.requires_basilisk
def test_the_exported_script_builds_the_burns_controller():
    """``build_basilisk()`` of a script has the controller and matches the app's build."""
    from spacemissionstudio.engine import script_calls, script_export

    text = script_export.export(_scenario(_coast(), _burn()))
    namespace: dict = {}
    exec(compile(text.replace('if __name__ == "__main__":', "if False:"), "script.py", "exec"), namespace)
    report = script_calls.check_build(namespace["build_basilisk"](), namespace["scenario_from_values"](), None)
    assert "finite_burn_controller.build(" in text and report.ok, report.differences


@pytest.mark.requires_basilisk
def test_the_command_line_prints_each_burn(tmp_path, capsys):
    """``run`` has a line with the numbers of the burn."""
    from spacemissionstudio.cli import main

    path = tmp_path / "burn.json"
    _scenario(_burn("raise")).save(path)
    assert main(["run", str(path), "--out-dir", str(tmp_path / "out")]) == 0
    printed = capsys.readouterr().out
    assert "sat: finite burn (raise): 100.000 m/s in 491.6 s" in printed and finite_burn.LIMITS in printed


def test_the_form_gives_back_what_the_step_has():
    """The fields of the form (``form_fields``, also behind the C++ page)
    give the same step again. An impulsive burn stays without the fields of
    a finite one, and a burn time of 0 is none."""
    impulsive = {"spacecraft": "sat-1", "delta_v_m_s": [0.0, 2.0, 0.0], "frame": "rtn"}
    finite = impulsive | {"burn": "finite", "thrust_n": 0.5, "isp_s": 230.0, "timing": "centered", "steering": "frame"}
    for params in (impulsive, finite, finite | {"burn_time_s": 120.0}):
        fields = step_fields(Command("maneuver", None, params), ["sat-1"], [])
        assert step_params("maneuver", fields) == params
    without = step_fields(Command("maneuver", None, finite | {"burn_time_s": None}), ["sat-1"], [])
    assert step_params("maneuver", without) == finite
