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
"""How well an orbit can be known (``analyses.orbit_knowledge``, decisions
OK-1 to OK-9): against the closed solution of a circular orbit, against a
least-squares solution whose partials come from flown orbits, and the
page's texts and the command."""

import csv
import math

import numpy as np
import pytest

from spacemissionstudio import api, constants
from spacemissionstudio.analyses import orbit_knowledge as ok
from spacemissionstudio.cli import main
from spacemissionstudio.engine import geodesy
from spacemissionstudio.engine.mid_step import kepler_shift
from spacemissionstudio.engine.relative_motion import hill_dcm
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.engine.trajectory_difference import hermite_states, recorded_states
from spacemissionstudio.operations import geometry

MU = constants.EARTH_GM_M3_S2
A_M = 7.0e6
RATE = math.sqrt(MU / A_M ** 3)  # [rad/s]
QUIET = ok.Model(position_m=100.0, velocity_m_s=0.1, drag_pct=0.0, acceleration_m_s2=0.0)
GNSS_ONCE = ok.Tracking(range_m=None, range_rate_m_s=None, gnss_m=1.0e6, until_s=0.0)  # as good as nothing


@pytest.fixture
def two_body(monkeypatch):
    """Without J2, so that the closed solutions hold."""
    monkeypatch.setattr(constants, "EARTH_J2", 0.0)


def _start(inclination_deg: float = 60.0) -> tuple[np.ndarray, np.ndarray]:
    inc = math.radians(inclination_deg)
    return np.array([A_M, 0.0, 0.0]), A_M * RATE * np.array([0.0, math.cos(inc), math.sin(inc)])


def _run(hours: float, step_s: float = 60.0, start=None):
    """Template 22's scenario with a two-body orbit of ``hours`` as its run."""
    scenario = api.load(api.template("22_starter_first_leo_satellite"))
    scenario.spacecraft[0].enable_drag = False
    r0, v0 = start or _start()
    times = np.arange(0.0, hours * 3600.0 + 1.0, step_s)
    states = [kepler_shift(r0, v0, MU, t) for t in times]
    result, name = ResultSet(scenario.name), scenario.spacecraft[0].name
    result.add(TimeSeries(f"{name}.position_N", times, ("x", "y", "z"), np.array([s[0] for s in states]), "m"))
    result.add(TimeSeries(f"{name}.velocity_N", times, ("x", "y", "z"), np.array([s[1] for s in states]), "m/s"))
    return result, scenario


def _knowledge(result, scenario, *args) -> ok.Knowledge:
    return ok.knowledge(result, scenario, scenario.spacecraft[0].name, *args)


def _clohessy_wiltshire(t: float) -> np.ndarray:
    """(6, 6) the relative motion on the turning axes of a circular orbit:
    radial, along-track, cross-track (W. H. Clohessy and R. S. Wiltshire, 1960)."""
    n, s, c = RATE, math.sin(RATE * t), math.cos(RATE * t)
    return np.array([[4 - 3 * c, 0, 0, s / n, 2 * (1 - c) / n, 0],
                     [6 * (s - n * t), 1, 0, -2 * (1 - c) / n, (4 * s - 3 * n * t) / n, 0],
                     [0, 0, c, 0, 0, s / n],
                     [3 * n * s, 0, 0, c, 2 * s, 0],
                     [-6 * n * (1 - c), 0, 0, -2 * s, 4 * c - 3, 0],
                     [0, 0, -n * s, 0, 0, c]])


def test_an_orbit_without_tracking_is_known_as_the_closed_solution_says(two_body):
    """100 m and 0.1 m/s on each axis grow over four revolutions as the
    equations of Clohessy and Wiltshire say: the along-track one to
    kilometres, the others not."""
    result, scenario = _run(6.5)
    found = _knowledge(result, scenario, GNSS_ONCE, QUIET)
    # From inertial velocities to those on the turning axes: v' = v - w x r.
    to_turning = np.eye(6)
    to_turning[3, 1], to_turning[4, 0] = RATE, -RATE
    start = np.diag([100.0 ** 2] * 3 + [0.1 ** 2] * 3)
    start = to_turning @ start @ to_turning.T
    for k in (20, 97, 200, len(found.time_s) - 1):
        phi = _clohessy_wiltshire(found.time_s[k])
        expected = np.sqrt(np.diag(phi @ start @ phi.T)[:3])
        assert found.position_m[k] == pytest.approx(expected, rel=2e-4)
    assert found.position_m[-1][1] > 10.0 * found.position_m[-1][0]


def _up(station) -> np.ndarray:
    """The station's local vertical, Earth-fixed."""
    lat, lon = math.radians(station.latitude_deg), math.radians(station.longitude_deg)
    return np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)])


def _measure(state: np.ndarray, t: float, dcm: np.ndarray, station) -> np.ndarray:
    """Range, range rate and the two angles (as directions) of a flown state, seen from a station."""
    site = dcm.T @ geodesy.geodetic_to_pcpf(math.radians(station.latitude_deg), math.radians(station.longitude_deg),
                                            station.altitude_m)
    moving = np.cross(dcm[2] * constants.EARTH_ROTATION_RAD_S, site)
    line = state[:3] - site
    distance = np.linalg.norm(line)
    return np.array([distance, line @ (state[3:] - moving) / distance, *(line / distance)])


def test_the_tracked_orbit_is_known_as_a_least_squares_solution_says(two_body):
    """The filter's covariance at the end of the tracking is that of one
    least-squares solution of all measurements. The partials of that one
    come from orbits flown with a changed start, not from the analysis."""
    result, scenario = _run(12.0)
    station = scenario.ground_stations[0]
    tracking = ok.Tracking(range_m=20.0, range_bias_m=30.0, range_rate_m_s=0.01, angle_deg=0.05, interval_s=30.0)
    found = _knowledge(result, scenario, tracking, QUIET)
    r0, v0 = _start()
    start = np.concatenate([r0, v0])
    dcm = geometry.earth_dcm(scenario.epoch_utc, found.time_s)

    def fly(state, t):
        return np.concatenate(kepler_shift(state[:3], state[3:], MU, t))

    steps = np.array([1.0] * 3 + [1e-3] * 3)  # [m], [m/s]
    information = np.diag(1.0 / np.array([100.0] * 3 + [0.1] * 3 + [30.0]) ** 2)
    counted = 0
    for k, t in enumerate(found.time_s):
        state = fly(start, t)
        line = _measure(state, t, dcm[k], station)[2:]
        if line @ (dcm[k].T @ _up(station)) < math.sin(math.radians(station.min_elevation_deg)):
            continue
        counted += 1
        h = np.zeros((5, 7))
        for j in range(6):
            change = np.zeros(6)
            change[j] = steps[j]
            h[:, j] = (_measure(fly(start + change, t), t, dcm[k], station)
                       - _measure(fly(start - change, t), t, dcm[k], station)) / (2.0 * steps[j])
        h[0, 6] = 1.0  # the bias
        weights = 1.0 / np.array([20.0, 0.01] + [math.radians(0.05)] * 3) ** 2
        information += (h.T * weights) @ h
    assert counted == found.sources[0].measurements > 30
    end = found.time_s[-1]
    phi = np.column_stack([(fly(start + np.eye(6)[j] * steps[j], end) - fly(start - np.eye(6)[j] * steps[j], end))
                           / (2.0 * steps[j]) for j in range(6)])
    covariance = phi @ np.linalg.inv(information)[:6, :6] @ phi.T
    axes = hill_dcm(*(part[None, :] for part in np.split(fly(start, end), 2)))[0]
    expected = np.sqrt(np.diag(axes @ covariance[:3, :3] @ axes.T))
    assert found.position_m[-1] == pytest.approx(expected, rel=2e-3)


def test_two_flown_orbits_part_as_the_motion_model_says():
    """Runs of template 22 in the app's full gravity field that start 10 m
    higher or 100 m to the side: the variational equations with the central
    term and J2 about the Earth's true pole give their distance half a day
    later. With J2 about the inertial axis the second was 1.6 m off."""
    scenario = api.load(api.template("22_starter_first_leo_satellite"))
    scenario.sim_settings.duration_days = 0.5
    name = scenario.spacecraft[0].name

    def fly(start=None):
        if start is not None:
            orbit = scenario.spacecraft[0].orbit
            orbit.type = "cartesian"
            orbit.position_km, orbit.velocity_km_s = (part.tolist() for part in np.split(start / 1000.0, 2))
        return recorded_states(api.run(scenario), name, "earth")

    t, r, v = fly()
    t, r, v = fly(np.concatenate([r[0], v[0]]))  # from the same form as the others
    axes, end_axes = hill_dcm(r[:1], v[:1])[0], hill_dcm(r[-1:], v[-1:])[0]
    pole = geometry.earth_dcm(scenario.epoch_utc, t[:1])[0, 2]
    nodes = np.linspace(0.0, t[-1], 1441)
    steps = ok._transitions(nodes, lambda at: (hermite_states(at, t, r, v)[0], np.zeros((len(at), 3))), pole)
    for offset, near in (([10.0, 0.0, 0.0], 5.0), ([0.0, 0.0, 100.0], 0.6)):
        flown = fly(np.concatenate([r[0] + axes.T @ offset, v[0]]))[1][-1] - r[-1]
        state = np.concatenate([axes.T @ offset, np.zeros(4)])
        for step in steps:
            state = step @ state
        assert end_axes @ state[:3] == pytest.approx(end_axes @ flown, abs=near)
    assert abs((end_axes @ flown)[1]) < 0.3 < 50.0 < abs((end_axes @ flown)[2])


def test_a_receiver_and_the_prediction_after_it(two_body):
    """Each GNSS position narrows the orbit, the time after the last one
    widens it, and the drag error and the unmodelled acceleration only add."""
    result, scenario = _run(12.0)
    tracking = ok.Tracking(stations=(), range_m=None, range_rate_m_s=None, gnss_m=10.0, until_s=6 * 3600.0)
    quiet = _knowledge(result, scenario, tracking, QUIET)
    assert quiet.sources == [ok.Source("GNSS", 0, 361)] and quiet.until_s == 6 * 3600.0
    until = int(np.searchsorted(quiet.time_s, 6 * 3600.0))
    assert quiet.distance_m[until] < 5.0 < quiet.distance_m[1]
    assert quiet.distance_m[-1] > 2.0 * quiet.distance_m[until]
    pushed = _knowledge(result, scenario, tracking, ok.Model(100.0, 0.1, 0.0, 1.0e-6))
    assert np.all(pushed.distance_m[1:] >= quiet.distance_m[1:] - 1e-9)
    assert pushed.distance_m[-1] > 2.0 * quiet.distance_m[-1]
    assert [span.tracked for span in quiet.spans] == [True] * 6 + [False] * 6
    assert quiet.spans[5].end_position_m == pytest.approx(3.0 * quiet.distance_m[until])
    assert "is known within" in ok.summary(quiet) and "0.2 days later" in ok.summary(quiet)


def test_an_unmodelled_acceleration_grows_the_velocity_as_a_random_walk(two_body):
    """White noise of the density 2 sigma^2 tau, over a time short beside
    the orbit: the velocity gains sigma sqrt(2 tau t) and the position
    that times t / sqrt(3)."""
    result, scenario = _run(0.1)
    found = _knowledge(result, scenario, GNSS_ONCE, ok.Model(1e-3, 1e-6, 0.0, 1.0e-4))
    k = 1
    grown = 1.0e-4 * math.sqrt(2.0 * ok.ACCELERATION_TIME_S * found.time_s[k])
    assert found.velocity_m_s[k] == pytest.approx([grown] * 3, rel=0.01)
    assert found.position_m[k] == pytest.approx([grown * found.time_s[k] / math.sqrt(3.0)] * 3, rel=0.01)


def test_an_error_of_the_drag_moves_the_orbit_along_the_track():
    """Template 22 with its drag: 15 % of the drag moves the spacecraft
    along the track as far as a run with more drag does, a little less as
    the error changes in a day. Without the density there is a note."""
    scenario = api.load(api.template("22_starter_first_leo_satellite"))
    scenario.sim_settings.duration_days = 0.5
    craft = scenario.spacecraft[0]
    craft.enable_drag = True
    result = api.run(scenario)
    without, with_drag = (_knowledge(result, scenario, GNSS_ONCE, ok.Model(1e-3, 1e-6, pct, 0.0)) for pct in (0.0, 15.0))
    added = np.sqrt(with_drag.position_m ** 2 - without.position_m ** 2)[-1]
    # The same run with 10 % more drag moves by two thirds of that.
    end = result.series[f"{craft.name}.position_N"].data[-1]
    speed = result.series[f"{craft.name}.velocity_N"].data[-1]
    craft.drag_coeff *= 1.1
    moved = api.run(scenario).series[f"{craft.name}.position_N"].data[-1] - end
    along = float(moved @ speed / np.linalg.norm(speed))
    assert along > 5.0
    # The error changes with a time of a day: over half a day it moves the orbit 0.94 times as far as a constant one.
    assert added[1] == pytest.approx(1.5 * along * 0.94, rel=0.1)
    assert added[1] > 20.0 * added[2]
    scenario.space_weather.source = "file"
    scenario.space_weather.local_file_path = "missing.csv"
    missing = _knowledge(result, scenario, GNSS_ONCE, ok.Model(1e-3, 1e-6, 15.0, 0.0))
    assert missing.position_m[-1] == pytest.approx(without.position_m[-1])
    assert "error of the drag is not in the numbers" in missing.notes[0]


def test_what_cannot_be_answered_says_why(two_body):
    """A choice without an answer gives the reason, and a station that sees nothing is named."""
    result, scenario = _run(2.0)
    for tracking, model, words in (
            (ok.Tracking(range_m=0.0), QUIET, "range noise must be above 0"),
            (ok.Tracking(range_bias_m=-1.0), QUIET, "range bias must be 0 or more"),
            (ok.Tracking(stations=("nowhere",)), QUIET, "no ground station 'nowhere'"),
            (ok.Tracking(stations=()), QUIET, "nothing measures the orbit"),
            (ok.Tracking(range_m=None, range_rate_m_s=None), QUIET, "nothing measures the orbit"),
            (ok.Tracking(interval_s=0.01), QUIET, "too many"),
            (ok.Tracking(), ok.Model(position_m=0.0), "position at the start must be above 0")):
        with pytest.raises(ok.OrbitKnowledgeError, match=words):
            _knowledge(result, scenario, tracking, model)
    with pytest.raises(ok.OrbitKnowledgeError, match="cancelled"):
        ok.knowledge(result, scenario, scenario.spacecraft[0].name, cancelled=lambda: True)
    with pytest.raises(ok.OrbitKnowledgeError, match="recorded no position"):
        ok.knowledge(result, scenario, "other")
    scenario.gravity.central_body = "mars"
    with pytest.raises(ok.OrbitKnowledgeError, match="around the Earth"):
        _knowledge(result, scenario)
    scenario.gravity.central_body = "earth"
    scenario.ground_stations[0].min_elevation_deg = 89.9
    found = _knowledge(result, scenario)
    assert found.sources[0].measurements == 0 and "does not see the spacecraft" in found.notes[0]


def test_the_file_and_the_command(tmp_path, capsys):
    """``orbit-knowledge`` runs the scenario, prints the table and the
    limits and writes the CSV file; a wrong choice stops it before the run."""
    scenario = api.load(api.template("22_starter_first_leo_satellite"))
    scenario.sim_settings.duration_days = 0.25
    path, out = tmp_path / "scenario.json", tmp_path / "known.csv"
    scenario.save(path)
    assert main(["orbit-knowledge", str(path), "--gnss-m", "10", "--range-m", "none", "--until-day", "0.125",
                 "--csv", str(out)]) == 0
    text = capsys.readouterr().out
    assert "GNSS" in text and "Predicted" in text and ok.LIMITS in text
    with open(out, encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert rows[0]["time_utc"].endswith("Z") and float(rows[-1]["time_s"]) == pytest.approx(21600.0, abs=60.0)
    assert {row["tracked"] for row in rows} == {"0", "1"}
    assert main(["orbit-knowledge", str(path), "--stations"]) == 1
    printed = capsys.readouterr()
    assert "nothing measures the orbit" in printed.err and "Running" not in printed.out
