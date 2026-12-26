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
"""Tests for spacemissionstudio.engine.relative_motion (I42-13): the
deputy's state in the chief's Hill frame, checked against the
Clohessy-Wiltshire solution of two independently integrated two-body
orbits and against Basilisk's own ``rv2hill``; the keep-out sphere, the
summary and the resampling of runs recorded at other times."""

import json
import math

import numpy as np
import pytest

from spacemissionstudio.engine import relative_motion as rm
from spacemissionstudio.engine.results import ResultSet, TimeSeries

MU = 3.986004418e14  # [m^3/s^2] Earth
SMA = 6878137.0  # [m] 500 km circular


def _two_body(r0, v0, t_end_s: float, step_s: float = 1.0):
    """Fixed-step RK4 of the two-body problem: times [s], positions [m], velocities [m/s]."""
    def accel(r):
        return -MU * r / np.linalg.norm(r) ** 3

    steps = int(round(t_end_s / step_s))
    r, v = np.array(r0, float), np.array(v0, float)
    rs, vs = [r.copy()], [v.copy()]
    for _ in range(steps):
        k1r, k1v = v, accel(r)
        k2r, k2v = v + 0.5 * step_s * k1v, accel(r + 0.5 * step_s * k1r)
        k3r, k3v = v + 0.5 * step_s * k2v, accel(r + 0.5 * step_s * k2r)
        k4r, k4v = v + step_s * k3v, accel(r + step_s * k3r)
        r = r + step_s / 6 * (k1r + 2 * k2r + 2 * k3r + k4r)
        v = v + step_s / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
        rs.append(r.copy())
        vs.append(v.copy())
    return np.arange(steps + 1) * step_s, np.array(rs), np.array(vs)


def _chief_state(inclination_deg: float = 51.6):
    """A circular chief at SMA, with its orbit inclined so no axis is trivial."""
    speed = math.sqrt(MU / SMA)  # [m/s]
    inc = math.radians(inclination_deg)
    return np.array([SMA, 0.0, 0.0]), np.array([0.0, speed * math.cos(inc), speed * math.sin(inc)])


def _result(series: dict[str, tuple]) -> ResultSet:
    result = ResultSet("test")
    for name, (t, data, units) in series.items():
        result.add(TimeSeries(name, t, ("x", "y", "z"), data, units=units))
    return result


def _pair_result(rho0, rho_dot0, t_end_s: float):
    """Two spacecraft integrated independently: the deputy starts at
    ``rho0`` / ``rho_dot0`` in the chief's Hill frame."""
    rc0, vc0 = _chief_state()
    dcm = rm.hill_dcm(rc0, vc0)[0]
    n = math.sqrt(MU / SMA ** 3)  # [rad/s]
    omega = np.array([0.0, 0.0, n])
    rd0 = rc0 + dcm.T @ np.asarray(rho0, float)
    vd0 = vc0 + dcm.T @ (np.asarray(rho_dot0, float) + np.cross(omega, rho0))
    t, rc, vc = _two_body(rc0, vc0, t_end_s)
    _, rd, vd = _two_body(rd0, vd0, t_end_s)
    return _result({"chief.position_N": (t, rc, "m"), "chief.velocity_N": (t, vc, "m/s"),
                    "deputy.position_N": (t, rd, "m"), "deputy.velocity_N": (t, vd, "m/s")}), n


def test_the_hill_frame_is_radial_along_track_and_orbit_normal():
    """[HN] is orthonormal: radial first, orbit normal last, along-track the way the chief flies."""
    rc, vc = _chief_state()
    dcm = rm.hill_dcm(rc, vc)[0]
    np.testing.assert_allclose(dcm @ dcm.T, np.eye(3), atol=1e-15)
    np.testing.assert_allclose(dcm[0], rc / np.linalg.norm(rc), atol=1e-15)
    np.testing.assert_allclose(dcm[2], np.cross(rc, vc) / np.linalg.norm(np.cross(rc, vc)), atol=1e-15)
    assert dcm[1] @ vc > 0.0  # along-track points the way the chief flies


def test_relative_states_follow_the_clohessy_wiltshire_solution():
    """A 100 m-class deputy over one orbit: the nonlinear two-body truth in
    the Hill frame matches CW to the order of rho^2 / a (millimetres)."""
    rho0, rho_dot0 = np.array([50.0, -120.0, 30.0]), np.array([0.02, -0.11, 0.05])  # [m], [m/s]
    result, n = _pair_result(rho0, rho_dot0, 2 * math.pi / math.sqrt(MU / SMA ** 3))
    motion = rm.relative_motion(result, "chief", "deputy")
    cw_r, cw_v = rm.clohessy_wiltshire(rho0, rho_dot0, n, motion.time_s)
    np.testing.assert_allclose(motion.position_H[0], rho0, atol=1e-6)
    np.testing.assert_allclose(motion.velocity_H[0], rho_dot0, atol=1e-9)
    assert np.max(np.abs(motion.position_H - cw_r)) < 0.05  # [m] of a 500 m-class orbit
    assert np.max(np.abs(motion.velocity_H - cw_v)) < 5e-5  # [m/s]


def test_a_cw_drift_free_ellipse_stays_closed():
    """vy0 = -2 n x0: no secular along-track drift, so after one orbit the
    deputy is back where it started (a standard proximity-operations check)."""
    n = math.sqrt(MU / SMA ** 3)  # [rad/s]
    rho0, rho_dot0 = np.array([100.0, 0.0, 0.0]), np.array([0.0, -2 * n * 100.0, 0.0])
    result, _ = _pair_result(rho0, rho_dot0, 2 * math.pi / n)
    motion = rm.relative_motion(result, "chief", "deputy")
    assert np.linalg.norm(motion.position_H[-1] - rho0) < 0.5  # [m]
    assert np.ptp(motion.position_H[:, 1]) == pytest.approx(400.0, rel=2e-3)  # [m] 2:1 ellipse, 4 x0 along-track


@pytest.mark.requires_basilisk
def test_hill_states_match_basilisks_rv2hill():
    """The vectorised Hill states equal Basilisk's rv2hill for one state."""
    from Basilisk.utilities import orbitalMotion

    rc, vc = _chief_state()
    rd, vd = rc + np.array([120.0, -40.0, 75.0]), vc + np.array([0.3, -0.2, 0.1])
    rho, rho_dot = rm.hill_states(rc, vc, rd, vd)
    rho_b, rho_dot_b = orbitalMotion.rv2hill(rc, vc, rd, vd)
    np.testing.assert_allclose(rho[0], rho_b, atol=1e-9)
    np.testing.assert_allclose(rho_dot[0], rho_dot_b, atol=1e-12)


def _straight_pass():
    """A deputy flying past the chief on a straight line (a made-up run)."""
    t = np.arange(0.0, 101.0)  # [s]
    rho = np.stack([np.full_like(t, 30.0), t - 50.0, np.zeros_like(t)], axis=1) * 10.0  # [m]
    return rm.RelativeMotion("a", "b", t, rho, np.tile([0.0, 10.0, 0.0], (len(t), 1)))


def test_closest_approach_keep_out_passes_and_range_rate():
    """A straight fly-by: the closest approach, the one pass through the
    keep-out sphere, the sign of the range rate and the summary values."""
    motion = _straight_pass()
    assert motion.closest_approach() == (50.0, 300.0)
    passes = motion.keep_out_passes(500.0)  # |rho| < 500 m while |y| < 400 m
    assert len(passes) == 1
    assert (passes[0].start_s, passes[0].end_s, passes[0].min_range_m) == (11.0, 89.0, 300.0)
    assert motion.keep_out_passes(250.0) == []
    rate = motion.range_rate_mps
    assert rate[0] < 0.0 < rate[-1] and rate[50] == 0.0  # closing, then opening
    summary = dict((name, value) for name, value, _unit in motion.summary(500.0))
    assert summary["Keep-out entries"] == 1.0 and summary["Time inside keep-out"] == 78.0
    assert summary["Along-track span"] == 1000.0


def test_series_are_named_after_the_pair_and_carry_units():
    """The series of a pair are named relative.<chief>.<deputy>.* and carry SI units."""
    names = {s.name: s.units for s in _straight_pass().series()}
    assert names == {"relative.a.b.position_H": "m", "relative.a.b.velocity_H": "m/s",
                     "relative.a.b.range": "m", "relative.a.b.range_rate": "m/s"}


def test_other_sample_times_are_interpolated_and_said():
    """A deputy recorded at other times is interpolated onto the chief's
    samples where both exist, and the result says so."""
    t = np.arange(0.0, 11.0)
    t_other = np.arange(0.5, 12.5)
    rc = np.stack([np.full_like(t, SMA), 7600.0 * t, np.zeros_like(t)], axis=1)
    vc = np.tile([0.0, 7600.0, 0.0], (len(t), 1))
    rd = np.stack([np.full_like(t_other, SMA), 7600.0 * t_other, np.zeros_like(t_other)], axis=1)
    rd *= (1.0 + 10.0 / np.linalg.norm(rd, axis=1))[:, None]  # [m] 10 m above the chief's own path
    vd = np.tile([0.0, 7600.0, 0.0], (len(t_other), 1))
    result = _result({"a.position_N": (t, rc, "m"), "a.velocity_N": (t, vc, "m/s"),
                      "b.position_N": (t_other, rd, "m"), "b.velocity_N": (t_other, vd, "m/s")})
    motion = rm.relative_motion(result, "a", "b")
    assert motion.resampled and motion.notes
    np.testing.assert_array_equal(motion.time_s, np.arange(1.0, 11.0))  # where both exist
    np.testing.assert_allclose(motion.position_H[:, 0], 10.0, atol=1e-3)  # [m] linear interpolation of a curved line
    np.testing.assert_allclose(motion.position_H[:, 1], 0.0, atol=1e-3)  # [m]


def test_errors_and_the_spacecraft_offered():
    """Only spacecraft with position and velocity are offered (no body, no
    station); a pair of one spacecraft or a missing velocity is refused."""
    t = np.arange(3.0)
    state = np.zeros((3, 3)) + [SMA, 0.0, 0.0]
    result = _result({"a.position_N": (t, state, "m"), "a.velocity_N": (t, state, "m/s"),
                      "b.position_N": (t, state, "m"),
                      "ephemeris.sun.position_N": (t, state, "m"), "gs.station.position_N": (t, state, "m")})
    assert rm.spacecraft_with_states(result) == ["a"]
    assert rm.spacecraft_with_states(None) == []
    with pytest.raises(rm.RelativeMotionError, match="two different"):
        rm.relative_motion(result, "a", "a")
    with pytest.raises(rm.RelativeMotionError, match="velocity_N for 'b'"):
        rm.relative_motion(result, "a", "b")


@pytest.mark.requires_basilisk
def test_a_real_formation_run_gives_its_relative_states():
    """Template 05 for an hour: the follower's states in the chief's frame
    are the run's own position difference, turned into H; the run itself
    gets no new series (decision PX-1)."""
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema.scenario import Scenario
    from spacemissionstudio import api

    data = json.loads(api.template("05_formation_flying_phasing").read_text(encoding="utf-8"))
    data["sim_settings"]["duration_days"] = 3600.0 / 86400.0
    scenario = Scenario.from_dict(data)
    scenario.validate()
    result = SimulationService(scenario).run()
    before = set(result.series)
    chief, deputy = (sc.name for sc in scenario.spacecraft)
    assert rm.spacecraft_with_states(result) == [chief, deputy]
    motion = rm.relative_motion(result, chief, deputy)
    assert set(result.series) == before
    rc = result.series[f"{chief}.position_N"].data
    rd = result.series[f"{deputy}.position_N"].data
    np.testing.assert_allclose(motion.range_m, np.linalg.norm(rd - rc, axis=1), rtol=1e-12)
    assert not motion.resampled
    assert motion.range_m.min() > 1000.0  # [m] template 05's follower trails by tens of km


def test_the_approach_ellipsoid_and_the_corridor_count_their_entries():
    """The straight fly-by (radial 300 m, along-track -500 to +500 m) enters
    an ellipsoid of 400 m radial by 600 m along-track once; a corridor about
    -V-bar of 40 deg holds it inside a 500 m keep-out sphere only while it
    is behind the chief by at least 300 m / tan(40 deg) = 357.5 m, so the
    samples ahead and the near ones behind are violations (PX-9)."""
    motion = _straight_pass()
    ellipsoid = rm.ApproachEllipsoid(400.0, 600.0, 100.0)
    inside = motion.ellipsoid_passes(ellipsoid)
    # (30/40)^2 + (y/60)^2 < 1 while |y| < 39.69 (tens of metres): t = 11..89
    assert [(p.start_s, p.end_s) for p in inside] == [(11.0, 89.0)]
    corridor = rm.ApproachCorridor("-vbar", 40.0)
    assert corridor.within(np.array([[0.0, -100.0, 0.0], [0.0, 100.0, 0.0], [83.0, -100.0, 0.0],
                                     [85.0, -100.0, 0.0], [0.0, 0.0, 0.0]])).tolist() == \
        [True, False, True, False, True]
    violations = motion.corridor_violations(500.0, corridor)
    # inside the sphere from t = 11; inside the cone while y <= -357.5 m (t <= 14)
    assert [(p.start_s, p.end_s) for p in violations] == [(15.0, 89.0)]
    rows = {name: value for name, value, _unit in motion.summary(500.0, ellipsoid, corridor)}
    assert rows["Approach ellipsoid entries"] == 1.0 and rows["Time inside approach ellipsoid"] == 78.0
    assert rows["Corridor violations"] == 1.0 and rows["Time outside the corridor"] == 74.0
    assert "Corridor violations" not in {name for name, _v, _u in motion.summary(500.0)}
    with pytest.raises(rm.RelativeMotionError, match="semi-axis"):
        rm.ApproachEllipsoid(0.0, 1.0, 1.0)
    with pytest.raises(rm.RelativeMotionError, match="half-angle"):
        rm.ApproachCorridor("+rbar", 90.0)


def test_the_two_impulse_plan_reaches_its_target_and_stops_there():
    """Flown on the Clohessy-Wiltshire solution, the first burn takes the
    deputy to the target after the transfer time and the second burn leaves
    it at rest there; the textbook case of a deputy 1 km behind on V-bar
    going to 100 m behind in half an orbit needs no cross-track burn, and
    the two burns of a transfer from rest to rest are equal in size."""
    n = math.sqrt(MU / SMA ** 3)  # [rad/s]
    period = 2 * math.pi / n  # [s]
    rho0, v0, target = np.array([20.0, -1000.0, 50.0]), np.array([0.1, 0.05, -0.02]), np.array([0.0, -100.0, 0.0])
    plan = rm.plan_two_impulse(rho0, v0, target, n, 0.3 * period, start_s=500.0)
    end, v_end = rm.clohessy_wiltshire(rho0, v0 + plan.first_burn_H, n, [plan.transfer_s])
    assert end[0] == pytest.approx(target, abs=1e-6)
    assert v_end[0] + plan.second_burn_H == pytest.approx(np.zeros(3), abs=1e-9)
    assert plan.time_s[0] == 500.0 and plan.time_s[-1] == pytest.approx(500.0 + 0.3 * period)
    assert plan.position_H[0] == pytest.approx(rho0) and plan.position_H[-1] == pytest.approx(target, abs=1e-6)
    rest = rm.plan_two_impulse([0.0, -1000.0, 0.0], np.zeros(3), target, n, 0.5 * period)
    assert rest.first_burn_H[2] == 0.0 and rest.second_burn_H[2] == 0.0
    # half an orbit from rest on V-bar: a radial burn of n * dy / 4 down (a lower orbit is faster)
    assert np.linalg.norm(rest.first_burn_H) == pytest.approx(np.linalg.norm(rest.second_burn_H), rel=1e-9)
    assert rest.first_burn_H[0] == pytest.approx(-n * 900.0 / 4.0, rel=1e-9)
    assert rest.first_burn_H[1] == pytest.approx(0.0, abs=1e-12)
    assert rest.total_delta_v == pytest.approx(2 * n * 900.0 / 4.0, rel=1e-9)
    with pytest.raises(rm.RelativeMotionError, match="whole number of orbits"):
        rm.plan_two_impulse(rho0, v0, target, n, period)
    with pytest.raises(rm.RelativeMotionError, match="half orbits"):
        rm.plan_two_impulse(rho0, v0, [0.0, -100.0, 30.0], n, 1.5 * period)
    with pytest.raises(rm.RelativeMotionError, match="transfer time"):
        rm.plan_two_impulse(rho0, v0, target, n, 0.0)


def test_a_plan_from_a_run_reaches_its_target_in_two_body_flight():
    """Planned from a run's states (two independently integrated orbits),
    the first burn flown on the full two-body equations brings the deputy
    within 1 % of the transfer's length of the target: the planner's
    circular, close-deputy assumption holds at a kilometre."""
    result, n = _pair_result([0.0, -2000.0, 0.0], [0.0, 0.0, 0.0], 600.0)
    motion = rm.relative_motion(result, "chief", "deputy")
    assert motion.frame_rate == pytest.approx(np.full(len(motion.time_s), n), rel=1e-9)
    target = np.array([0.0, -200.0, 0.0])
    plan = motion.plan_rendezvous(300.0, 2400.0, target)
    assert plan.start_s == 300.0 and plan.mean_motion == pytest.approx(n, rel=1e-9)
    # fly it: both orbits from t = 300 s, the deputy with the first burn added
    at = int(np.searchsorted(motion.time_s, 300.0))
    rc0 = result.series["chief.position_N"].data[at]
    vc0 = result.series["chief.velocity_N"].data[at]
    rd0 = result.series["deputy.position_N"].data[at]
    vd0 = result.series["deputy.velocity_N"].data[at] + rm.hill_dcm(rc0, vc0)[0].T @ plan.first_burn_H
    _t, rc, vc = _two_body(rc0, vc0, 2400.0)
    _t, rd, vd = _two_body(rd0, vd0, 2400.0)
    arrived, _rate = rm.hill_states(rc[-1], vc[-1], rd[-1], vd[-1])
    assert np.linalg.norm(arrived[0] - target) < 0.01 * 1800.0
