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
"""What the 3D View's card of values takes from a scenario and its run
(engine.scene_values, decision VAL-10): whom a spacecraft flies with, what
its attitude is held to, and the rows of the recorded series."""

import dataclasses

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.engine import scene_values
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.schema.docking import DockingConfig
from spacemissionstudio.schema.links import LinkConfig

_TIMES_S = np.array([0.0, 50.0, 100.0])


def _pair():
    """Two spacecraft that have nothing to do with each other."""
    scenario = api.load(api.template("01_two_body_circular_orbit"))
    first = scenario.spacecraft[0]
    scenario.spacecraft.append(dataclasses.replace(first, name="other"))
    return scenario, first


def _run(name: str, **series) -> ResultSet:
    """A run of 100 s with ``series`` of the spacecraft ``name``, each (times, rows of columns)."""
    result = ResultSet(scenario_name="test")
    for leaf, (times_s, data) in series.items():
        data = np.asarray(data, dtype=float).reshape(len(times_s), -1)
        labels = tuple(str(column) for column in range(data.shape[1]))
        result.add(TimeSeries(f"{name}.{leaf.replace('__', '.')}", np.asarray(times_s, dtype=float), labels, data, units="-"))
    return result


def _rows(sc, aim="", **series) -> dict:
    """The rows by name that such a run gives."""
    return {row.name: row for row in scene_values.rows(_run(sc.name, **series), sc, _TIMES_S, aim)}


def test_two_spacecraft_without_a_common_task_are_no_partners():
    """The distance is only shown where the scenario is about it."""
    scenario, first = _pair()
    assert scene_values.hints(scenario, first)["partner"] == ""


@pytest.mark.parametrize("own", [0, 1])
def test_partners_of_a_docking_and_of_a_link(own):
    """Each end has the other one; a link to a ground station has none."""
    names = [spacecraft.name for spacecraft in _pair()[0].spacecraft]
    for told in ({"dockings": [DockingConfig(name="d", spacecraft_1=names[0], spacecraft_2=names[1])]},
                 {"links": [LinkConfig(name="l", transmitter=names[1], receiver=names[0])]}):
        scenario = dataclasses.replace(_pair()[0], **told)
        assert scene_values.hints(scenario, scenario.spacecraft[own])["partner"] == names[1 - own]
    scenario = dataclasses.replace(_pair()[0], links=[LinkConfig(name="l", transmitter=names[own], receiver="a station")])
    assert scene_values.hints(scenario, scenario.spacecraft[own])["partner"] == ""


def test_a_follower_has_its_chief_and_the_chief_its_follower():
    """Template 29 flies a formation; any scenario with one says it the same way."""
    scenario = api.load(api.template("29_roe_formation_helix"))
    follower = next(sc for sc in scenario.spacecraft if sc.roe_formation)
    chief = next(sc for sc in scenario.spacecraft if sc.name == follower.roe_formation.chief_spacecraft)
    assert scene_values.hints(scenario, follower)["partner"] == chief.name
    assert scene_values.hints(scenario, chief)["partner"] in [sc.name for sc in scenario.spacecraft if sc.roe_formation]


@pytest.mark.parametrize("mode, aim, along", [("hillPoint", "orbit", True), ("velocityPoint", "velocity", True),
                                              ("inertial3D", "inertial", False), ("sunSafePoint", "sun", False),
                                              ("momentumBias", "", True), (None, "", False)])
def test_the_aim_is_the_pointing_mode_of_the_scenario(mode, aim, along):
    """What the attitude is held to says what the error is from, and which axes suit the angles."""
    scenario, first = _pair()
    first.fsw_mode, first.enable_gravity_gradient = mode, False
    told = scene_values.hints(scenario, first, _run(first.name))
    assert (told["aim"], told["along_orbit"], told["controlled"]) == (aim, along, mode is not None)


def test_a_mode_that_changes_during_the_run_is_no_aim():
    """With a flown plan the mode of the scenario is not the attitude's any more."""
    scenario, first = _pair()
    first.fsw_mode = "hillPoint"
    assert scene_values.hints(scenario, first, _run(first.name, plan__mode=([0.0], [[1.0]])))["aim"] == ""


def test_the_asked_attitude_is_a_turn_from_the_inertial_axes():
    """An MRP of tan(90 deg / 4) about z is a quarter turn: x of the reference is the inertial y."""
    scenario, first = _pair()
    first.fsw_mode, first.fsw_params = "inertial3D", {"sigma_R0N": [0.0, 0.0, np.tan(np.pi / 8.0)]}
    np.testing.assert_allclose(scene_values.hints(scenario, first)["asked"], [[0, 1, 0], [-1, 0, 0], [0, 0, 1]], atol=1e-12)


def test_a_run_without_these_series_has_no_rows():
    """Nothing is estimated: no series, no row."""
    assert _rows(_pair()[1]) == {}


def test_the_pointing_error_is_the_recorded_one_or_from_the_sun_heading():
    """The recorded error is taken as it is; for Sun pointing the angle of the true heading to the commanded body axis."""
    _, first = _pair()
    assert _rows(first, comms_pointing__pointing_error_deg=([0, 100], [2.0, 4.0]))["Pointing error"].values.tolist() == [2, 3, 4]
    first.fsw_mode, first.fsw_params = "sunSafePoint", {"sHatBdyCmd": [0.0, 1.0, 0.0]}
    heading = {"sun_heading_body": ([0, 50, 100], [[0, 1, 0], [0, 1, 1], [1, 0, 0]])}
    np.testing.assert_allclose(_rows(first, "sun", **heading)["Pointing error"].values, [0.0, 45.0, 90.0], atol=1e-12)
    assert "Pointing error" not in _rows(first, **heading)


def test_the_battery_is_a_part_of_its_capacity():
    """[W h] recorded, the closed card says percent; without a power system there is neither."""
    scenario = api.load(api.template("26_earth_observation_data_downlink"))
    sc = scenario.spacecraft[0]
    full = sc.power.battery_capacity_wh
    found = _rows(sc, battery_charge=([0, 100], [full, full / 2.0]), data_handling__stored=([0, 100], [0.0, 4e9]))
    np.testing.assert_allclose(found["Battery"].values, [100.0, 75.0, 50.0])
    assert found["Battery energy"].rank is None and found["Battery"].unit == "%"
    np.testing.assert_allclose(found["Stored data"].values, [0.0, 2.0, 4.0])


def test_the_delta_v_is_of_impulses_and_of_controllers():
    """An impulse counts from its own time on, a controller by its running sum."""
    _, first = _pair()
    found = _rows(first, impulsive_burn__delta_v_N=([50, 90], [[3, 4, 0], [0, 0, 2]]),
                  station_keeping__delta_v=([0, 60], [0.0, 1.0]), station_keeping__propellant_remaining=([0, 60], [9.0, 8.5]))
    assert found["Delta-V used"].values.tolist() == [0.0, 5.0, 8.0]
    assert found["Propellant left"].values.tolist() == [9.0, 9.0, 8.5]


def test_the_attitude_mode_is_said_in_a_word():
    """The recorded number of the mode is a place in its words."""
    row = _rows(_pair()[1], comms_pointing__active_mode=([0, 60], [0.0, 1.0]))["Attitude mode"]
    assert [row.words[int(value)] for value in row.values] == ["sun", "sun", "station"]


def test_a_long_navigation_error_is_in_kilometres():
    """The length is the fourth column of the recorded error."""
    _, first = _pair()
    near = _rows(first, optical_navigation__position_error=([0, 100], [[0, 0, 0, 10.0], [0, 0, 0, 30.0]]))
    far = _rows(first, optical_navigation__position_error=([0, 100], [[0, 0, 0, 1e4], [0, 0, 0, 3e4]]))
    assert (near["Navigation error"].unit, near["Navigation error"].values[1]) == ("m", 20.0)
    assert (far["Navigation error"].unit, far["Navigation error"].values[1]) == ("km", 20.0)


def test_the_payload_has_no_number_where_the_run_has_none():
    """JSON has no NaN: the view gets null and draws a dash."""
    told = scene_values.Row("systems", "x", "deg", np.array([1.23456, np.nan]), 1, 0).payload()
    assert told["v"] == [1.235, None] and told["rank"] == -1.0
