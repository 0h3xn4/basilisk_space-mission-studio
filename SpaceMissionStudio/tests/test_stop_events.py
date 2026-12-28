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
"""Where a ``propagate`` step stops (``engine.stop_events``, decisions SE-1
to SE-6): the margins on known states, then each kind in a run."""

import math

import numpy as np
import pytest

from spacemissionstudio.constants import EARTH_GM_M3_S2
from spacemissionstudio.engine import stop_events
from spacemissionstudio.form_fields import step_fields, step_params
from spacemissionstudio.schema.command import ECLIPSE_EVENT_KINDS, EVENT_VALUES, PASS_EVENT_KINDS, \
    SUPPORTED_EVENT_KINDS, Command, eclipse_stops
from spacemissionstudio.schema.scenario import (GravityConfig, OrbitIC, Scenario, ScenarioValidationError, SimSettings,
                                                SpacecraftConfig)

RADIUS_M = 6378136.6  # [m]
A_M, E = 7.0e6, 0.01
STEP_S = 10.0
SPEED_M_S = 7700.0  # [m/s] nothing in this orbit moves faster


def _body():
    return stop_events.Body("earth", EARTH_GM_M3_S2, RADIUS_M, lambda: np.eye(3))


def _state(anomaly_deg: float, a_m: float = A_M, e: float = E, inc_deg: float = 60.0):
    """The state at a true anomaly of an orbit with its periapsis at the ascending node."""
    nu, inc = math.radians(anomaly_deg), math.radians(inc_deg)
    p = a_m * (1.0 - e * e)
    r = p / (1.0 + e * math.cos(nu)) * np.array([math.cos(nu), math.sin(nu), 0.0])
    v = math.sqrt(EARTH_GM_M3_S2 / p) * np.array([-math.sin(nu), e + math.cos(nu), 0.0])
    turn = np.array([[1.0, 0.0, 0.0], [0.0, math.cos(inc), -math.sin(inc)], [0.0, math.sin(inc), math.cos(inc)]])
    return turn @ r, turn @ v


def _stops_at(kind: str, params: dict | None = None, start_deg: float = 20.0, **orbit) -> float:
    """The true anomaly [deg] of the first state, a degree apart, at which ``kind`` stops."""
    crossing = stop_events.Crossing(kind, params or {}, _body())
    for k in range(800):
        if crossing.passed(*_state(start_deg + k, **orbit)):
            return (start_deg + k) % 360.0
    raise AssertionError(f"{kind} never came")


@pytest.mark.parametrize("kind, params, expected_deg", [
    ("periapsis", {}, 0.5), ("apoapsis", {}, 180.5), ("ascending_node", {}, 0.5), ("descending_node", {}, 180.5),
    ("true_anomaly", {"true_anomaly_deg": 120.0}, 120.5), ("true_anomaly", {"true_anomaly_deg": -90.0}, 270.5),
    ("true_anomaly", {"true_anomaly_deg": 10.0}, 10.5),
    # r = p / (1 + e cos nu) is the semi-latus rectum at 90 and 270 deg.
    ("distance_rising", {"distance_km": A_M * (1 - E * E) / 1000.0}, 90.5),
    ("distance_falling", {"distance_km": A_M * (1 - E * E) / 1000.0}, 270.5),
    ("altitude_rising", {"altitude_km": (A_M * (1 - E * E) - RADIUS_M) / 1000.0}, 90.5),
    ("altitude_falling", {"altitude_km": (A_M * (1 - E * E) - RADIUS_M) / 1000.0}, 270.5),
])
def test_each_event_stops_at_the_first_state_after_it(kind, params, expected_deg):
    """On an orbit sampled at half degrees, each event stops at the sample
    just after its place, and not at the same height or anomaly on the way
    in the other direction."""
    assert _stops_at(kind, params, start_deg=20.5) == expected_deg


def test_a_latitude_is_geodetic_and_has_a_direction():
    """Northbound and southbound stop on the two sides of the orbit, at the
    WGS-84 latitude: 45 deg geodetic is 44.81 deg geocentric."""
    geocentric = math.degrees(math.atan((1.0 - 1.0 / 298.257223563) ** 2))  # at sea level, for 45 deg geodetic
    at_height = 45.0 - (45.0 - geocentric) * RADIUS_M / A_M  # about, for the height of this orbit
    north = math.degrees(math.asin(math.sin(math.radians(at_height)) / math.sin(math.radians(60.0))))
    assert _stops_at("latitude_northbound", {"latitude_deg": 45.0}) == pytest.approx(north, abs=1.0)
    assert _stops_at("latitude_southbound", {"latitude_deg": 45.0}) == pytest.approx(180.0 - north, abs=1.0)
    latitude = stop_events.latitude_rad(_state(north)[0], np.eye(3), _body()._ellipsoid)
    assert math.degrees(latitude) == pytest.approx(45.0, abs=0.01)


@pytest.mark.parametrize("kind, start_deg", [("periapsis", 0.0), ("apoapsis", 180.0), ("ascending_node", 0.0),
                                              ("descending_node", 180.0)])
def test_a_step_that_starts_at_its_event_goes_to_the_next_one(kind, start_deg):
    """The event under the start does not count, whatever the sign of its
    rounding: the run goes a whole revolution."""
    crossing = stop_events.Crossing(kind, {}, _body())
    stops = [k for k in range(362) if crossing.passed(*_state(start_deg + k))]
    assert stops and stops[0] in (360, 361)


def test_a_true_anomaly_on_the_jump_of_the_angle_does_not_stop_half_a_turn_away():
    """The margin of 0 deg goes from +180 to -180 deg at the apoapsis: that
    is no event."""
    assert _stops_at("true_anomaly", {"true_anomaly_deg": 0.0}, start_deg=20.5) == 0.5


def test_a_straight_fall_has_no_true_anomaly():
    """A rectilinear orbit has no periapsis direction."""
    r = np.array([7.0e6, 0.0, 0.0])
    assert math.isnan(stop_events.true_anomaly_rad(r, np.array([-10.0, 0.0, 0.0]), EARTH_GM_M3_S2))


def test_a_shifted_watch_looks_ahead():
    """A centred burn stops early: the watch sees the state that ``shift`` gives."""
    crossing = stop_events.Crossing("apoapsis", {}, _body(), lambda r, v: ahead)
    for k in range(200):
        ahead = _state(k + 30.5)
        if crossing.passed(*_state(k + 0.5)):
            break
    assert k + 0.5 == 150.5


def test_the_schema_names_the_kinds_that_the_engine_knows():
    """Every event kind is a state event of the engine, a pass or an eclipse."""
    assert set(SUPPORTED_EVENT_KINDS) == {*stop_events.KINDS, *PASS_EVENT_KINDS, *ECLIPSE_EVENT_KINDS}
    assert set(EVENT_VALUES) <= set(stop_events.KINDS)


def _scenario(*steps: Command, perturbers=()) -> Scenario:
    return Scenario(
        name="stops", epoch_utc="2026-06-01T00:00:00",
        gravity=GravityConfig(central_body="earth", central_body_degree=0, third_body_perturbers=list(perturbers)),
        spacecraft=[SpacecraftConfig(name="sat", orbit=OrbitIC(
            type="classical_elements", semi_major_axis_km=A_M / 1000.0, eccentricity=E, inclination_deg=51.0,
            raan_deg=30.0, arg_periapsis_deg=40.0, true_anomaly_deg=10.0))],
        sim_settings=SimSettings(duration_days=0.2, dynamics_task_rate_s=STEP_S, integrator="rkf78"),
        mission_sequence=list(steps))


def _to(kind: str, **value) -> Command:
    return Command("propagate", kind, {"stop_condition": "event", "event_kind": kind, "spacecraft": "sat", **value})


@pytest.mark.parametrize("kind, value, words", [
    ("true_anomaly", {}, "propagate.true_anomaly_deg must be a number from -360 to 360"),
    ("latitude_northbound", {"latitude_deg": 95.0}, "propagate.latitude_deg must be a number from -90 to 90"),
    ("altitude_rising", {"altitude_km": "high"}, "propagate.altitude_km must be a number"),
    ("distance_falling", {"distance_km": 0.0}, "propagate.distance_km must be a number"),
    ("eclipse_start", {}, "sun"),
])
def test_an_event_without_what_it_needs_is_refused(kind, value, words):
    """A value that is missing, not a number or out of range is named, and an
    eclipse needs the Sun in the run."""
    with pytest.raises(ScenarioValidationError, match=words):
        _scenario(_to(kind, **value)).validate()


def test_an_eclipse_stop_is_found_inside_a_loop_but_not_when_off():
    """Only a step that runs asks for the Sun."""
    step = _to("eclipse_end")
    assert eclipse_stops([Command("while", None, {"condition": "t_s < 1"}, [step])])
    step.enabled = False
    assert not eclipse_stops([step])


@pytest.mark.requires_basilisk
def test_a_run_stops_within_one_step_after_each_event():
    """One run flies to eight events after one another. The state at the end
    of each step is past the event, by no more than one dynamics step."""
    from spacemissionstudio.engine.mission_engine import MissionEngine

    steps = [_to("ascending_node"), _to("latitude_northbound", latitude_deg=30.0),
             _to("true_anomaly", true_anomaly_deg=120.0), _to("altitude_rising", altitude_km=650.0),
             _to("descending_node"), _to("latitude_southbound", latitude_deg=-20.0),
             _to("altitude_falling", altitude_km=600.0), _to("distance_rising", distance_km=7000.0)]
    engine = MissionEngine(_scenario(*steps))
    _result, summary = engine.run()
    states = summary.command_states
    reach = SPEED_M_S * STEP_S  # [m] the most one step moves
    height = {name: np.linalg.norm(state.position_m["sat"]) for name, state in states.items()}
    r, v = (lambda name: states[name].position_m["sat"]), (lambda name: states[name].velocity_m_s["sat"])
    times = [states[step.label].t_s for step in steps]
    assert times == sorted(times) and len(set(times)) == len(times)
    assert 0.0 <= r("ascending_node")[2] < reach and -reach < r("descending_node")[2] <= 0.0
    anomaly = math.degrees(stop_events.true_anomaly_rad(r("true_anomaly"), v("true_anomaly"), engine.service.mu))
    assert 120.0 <= anomaly < 120.0 + 0.7  # [deg] 10 s of an orbit of 97 min
    radius_m = engine.service.central_radius_m
    assert 0.0 <= height["altitude_rising"] - radius_m - 650e3 < 1000.0  # it climbs at up to 75 m/s
    assert -1000.0 < height["altitude_falling"] - radius_m - 600e3 <= 0.0
    assert 0.0 <= height["distance_rising"] - 7000e3 < 1000.0
    for name, target, sign in (("latitude_northbound", 30.0, 1.0), ("latitude_southbound", -20.0, -1.0)):
        geocentric = math.degrees(math.asin(r(name)[2] / height[name]))
        assert abs(geocentric - target) < 1.0 and sign * v(name)[2] > 0.0


@pytest.mark.requires_basilisk
def test_a_run_stops_at_the_start_and_the_end_of_an_eclipse():
    """The last sample is the first one with shade, then the first one in
    full sunlight; an eclipse under way at the start is not its start."""
    from spacemissionstudio.engine.mission_engine import MissionEngine

    names = ("eclipse_start", "eclipse_end")
    again = Command("propagate", "again", _to("eclipse_start").params)
    result, summary = MissionEngine(_scenario(*(_to(name) for name in names), again, perturbers=("sun",))).run()
    light = result.series["sat.eclipse.illumination_factor"]
    lit = np.asarray(light.data).reshape(len(light.time_s), -1)[:, 0]
    start, end, second = (int(np.searchsorted(light.time_s, summary.command_states[name].t_s, side="right")) - 1
                          for name in (*names, "again"))
    assert lit[start] < 1.0 and np.all(lit[:start] == 1.0)
    assert lit[end] == 1.0 and np.all(lit[start:end] < 1.0)
    assert np.all(lit[end:second] == 1.0) and lit[second] < 1.0


@pytest.mark.parametrize("kind", SUPPORTED_EVENT_KINDS)
def test_the_form_gives_back_what_the_step_has(kind):
    """The fields of the form (``form_fields``, also behind the C++ page)
    give the same step again: the event's own value, and no other one's."""
    params = {"stop_condition": "event", "event_kind": kind, "spacecraft": "sat-2"}
    if kind in PASS_EVENT_KINDS:
        params["ground_station"] = "kiruna"
    elif kind in EVENT_VALUES:
        params[EVENT_VALUES[kind][0]] = 12.5
    fields = step_fields(Command("propagate", None, params), ["sat-1", "sat-2"], ["berlin", "kiruna"])
    assert step_params("propagate", fields) == params
