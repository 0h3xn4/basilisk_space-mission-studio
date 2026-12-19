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
"""Tests for engine.libration: the libration points, Richardson's guess, the
differential correction and the rotating frame (idea I42-12). No Basilisk."""

import math

import numpy as np
import pytest

from spacemissionstudio.engine import libration as lib

_EM = lib.mass_ratio("earth_moon")
_SE = lib.mass_ratio("sun_earth")


def test_mass_ratios_and_point_positions_match_the_published_values():
    """mu and the collinear points as Szebehely's tables and every CR3BP text give them."""
    assert _EM == pytest.approx(0.0121506, rel=1e-5)
    assert _SE == pytest.approx(3.0404e-6, rel=1e-4)
    assert lib.point_x(_EM, "L1") == pytest.approx(0.836915, abs=2e-6)
    assert lib.point_x(_EM, "L2") == pytest.approx(1.155682, abs=2e-6)
    assert lib.point_x(_SE, "L1") == pytest.approx(0.989986, abs=2e-6)
    assert lib.point_x(_SE, "L2") == pytest.approx(1.010075, abs=2e-6)


@pytest.mark.parametrize("point", ["L1", "L2"])
def test_the_points_are_equilibria(point):
    """The CR3BP acceleration is zero at rest on L1 and L2."""
    for mu in (_EM, _SE):
        ax, ay, az, _, _ = lib._accel(lib.point_x(mu, point), 0.0, 0.0, 0.0, 0.0, mu)
        assert max(abs(ax), abs(ay), abs(az)) < 1e-12


@pytest.mark.parametrize("point", ["L1", "L2"])
def test_richardsons_series_follows_the_dynamics(point):
    """Over a quarter period the propagated series state stays within 4 % of
    gamma of the series itself: the series' axes are the barycentric ones."""
    g = lib.gamma(_EM, point)
    state, period = lib.richardson_halo(_EM, point, 0.2 * g, True)
    _, end = lib.propagate(state, period / 4, _EM)
    series, _ = lib.richardson_halo(_EM, point, 0.2 * g, True, math.pi / 2)
    assert np.linalg.norm(end[:3] - series[:3]) < 0.04 * g


def test_small_lyapunov_orbit_has_the_linear_period():
    """A very small planar orbit has the period of the linear in-plane mode, 2 pi / lambda."""
    g = lib.gamma(_EM, "L1")
    orbit = lib.periodic_orbit("earth_moon", "L1", "lyapunov", 0.005 * g * lib.MEAN_DISTANCE_M["earth_moon"] / 1e3)
    lam = lib._richardson_coefficients(_EM, "L1")["lam"]
    assert orbit.period == pytest.approx(2 * math.pi / lam, rel=1e-3)


@pytest.mark.parametrize("system, point, amplitude_km, branch", [
    ("earth_moon", "L1", 8000.0, "north"),
    ("earth_moon", "L2", 20000.0, "south"),
    ("sun_earth", "L2", 300000.0, "north"),
    ("sun_earth", "L1", 200000.0, "south"),
])
def test_halo_orbit_is_periodic_with_the_amplitude_asked_for(system, point, amplitude_km, branch):
    """The corrected halo crosses the x-z plane at right angles, closes after
    one period, keeps its Jacobi constant, has the amplitude asked for on the
    branch asked for, and is unstable (stability index well above 1)."""
    orbit = lib.periodic_orbit(system, point, "halo", amplitude_km, branch)
    length_km = lib.MEAN_DISTANCE_M[system] / 1e3
    x0, y0, z0, vx0, vy0, vz0 = orbit.state0
    assert y0 == 0.0 and vx0 == 0.0 and vz0 == 0.0
    assert orbit.z_amplitude * length_km == pytest.approx(amplitude_km, rel=1e-6)
    t_half, half = lib.propagate(orbit.state0, 10.0, orbit.mu, stop_at_y_crossing=True)
    assert t_half == pytest.approx(orbit.period / 2, rel=1e-9)
    assert abs(half[3]) < 1e-9 and abs(half[5]) < 1e-9
    _, end = lib.propagate(orbit.state0, orbit.period, orbit.mu)
    assert np.linalg.norm(end[:3] - np.array(orbit.state0[:3])) * length_km < 50.0  # [km] after a whole period
    assert lib.jacobi_constant(end, orbit.mu) == pytest.approx(orbit.jacobi, abs=1e-9)
    largest_z = max((z0, half[2]), key=abs)
    assert (largest_z > 0) == (branch == "north")
    assert orbit.stability_index > 10.0
    # Phase 0 is the crossing farther from the smaller primary.
    assert math.dist(orbit.state0[:3], (1 - orbit.mu, 0, 0)) >= math.dist(half[:3], (1 - orbit.mu, 0, 0))


def test_north_and_south_halos_mirror_each_other():
    """The southern halo is the northern one mirrored in the x-y plane."""
    north = lib.periodic_orbit("earth_moon", "L2", "halo", 12000.0, "north")
    south = lib.periodic_orbit("earth_moon", "L2", "halo", 12000.0, "south")
    assert south.state0 == pytest.approx((north.state0[0], 0.0, -north.state0[2], 0.0, north.state0[4], 0.0))
    assert south.period == pytest.approx(north.period)


def test_lyapunov_orbit_stays_in_the_plane_with_its_amplitude():
    """A planar Lyapunov orbit has z = 0 and the asked largest x distance from the point."""
    orbit = lib.periodic_orbit("sun_earth", "L2", "lyapunov", 250000.0)
    assert orbit.z_amplitude == 0.0
    assert orbit.x_amplitude * lib.MEAN_DISTANCE_M["sun_earth"] / 1e3 == pytest.approx(250000.0, rel=1e-6)
    assert 170.0 < orbit.period * orbit.time_unit_s() / 86400.0 < 190.0  # [day] about half a year


def test_state_at_phase_follows_the_orbit():
    """Phase 180 deg is the other plane crossing; phase 360 deg is the start."""
    orbit = lib.periodic_orbit("earth_moon", "L1", "halo", 8000.0, "north")
    half = orbit.state_at(180.0)
    assert abs(half[1]) < 1e-9
    assert orbit.state_at(360.0) == pytest.approx(np.array(orbit.state0))


def test_amplitudes_out_of_range_are_refused():
    """Zero, negative and too large amplitudes give a LibrationError."""
    for amplitude in (0.0, -10.0, float("nan"), 60_000.0):
        with pytest.raises(lib.LibrationError):
            lib.periodic_orbit("earth_moon", "L1", "halo", amplitude)
    with pytest.raises(lib.LibrationError):
        lib.periodic_orbit("earth_moon", "L3", "halo", 1000.0)


def _circular_primaries(system, t_s):
    """The larger and smaller primaries on circles about their barycentre at the mean distance, in a
    plane tilted 23 deg about x: (larger, smaller) states relative to the Earth for times t_s."""
    gm = lib.GM_SUN + lib.GM_EARTH + lib.GM_MOON if system == "sun_earth" else lib.GM_EARTH + lib.GM_MOON
    d = lib.MEAN_DISTANCE_M[system]
    n = math.sqrt(gm / d**3)
    mu = lib.mass_ratio(system)
    tilt = math.radians(23.0)
    rot = np.array([[1, 0, 0], [0, math.cos(tilt), -math.sin(tilt)], [0, math.sin(tilt), math.cos(tilt)]])
    rows_l, rows_s = [], []
    for t in np.atleast_1d(t_s):
        u = np.array([math.cos(n * t), math.sin(n * t), 0.0])
        du = n * np.array([-math.sin(n * t), math.cos(n * t), 0.0])
        larger = np.concatenate([rot @ (-mu * d * u), rot @ (-mu * d * du)])
        smaller = np.concatenate([rot @ ((1 - mu) * d * u), rot @ ((1 - mu) * d * du)])
        rows_l.append(larger)
        rows_s.append(smaller)
    # Relative to the smaller primary (the Earth here), as the ephemeris gives them.
    larger, smaller = np.array(rows_l), np.array(rows_s)
    return larger - smaller, smaller - smaller, n


def test_to_inertial_and_back_on_circular_primaries():
    """On primaries that really move on circles, the inertial state of a
    rotating state moves as the CR3BP says: its rotating offset after an hour
    is the propagated rotating state's, and its inertial velocity is the time
    derivative of its inertial position."""
    system, point = "earth_moon", "L2"
    orbit = lib.periodic_orbit(system, point, "halo", 15000.0)
    t = np.array([0.0, 3600.0])
    larger, smaller, n = _circular_primaries(system, t)
    r0, v0 = lib.to_inertial(orbit.state0, orbit.mu, larger[0], smaller[0])
    offset0 = lib.rotating_offset_m(r0, orbit.mu, point, larger[:1], smaller[:1])[0]
    d = lib.MEAN_DISTANCE_M[system]
    expected0 = (np.array(orbit.state0[:3]) - [lib.point_x(orbit.mu, point), 0, 0]) * d
    assert offset0 == pytest.approx(expected0, abs=1e-3)
    # The inertial velocity is the central difference of the inertial positions an hour later, and the
    # rotating offset then is the propagated rotating state's.
    h = 10.0  # [s]
    positions = []
    for t_s in (3600.0 - h, 3600.0, 3600.0 + h):
        _, state = lib.propagate(orbit.state0, n * t_s, orbit.mu)
        lg, sm, _ = _circular_primaries(system, [t_s])
        positions.append(lib.to_inertial(state, orbit.mu, lg[0], sm[0]))
        if t_s == 3600.0:
            later = state
    (r_before, _), (r1, v1), (r_after, _) = positions
    assert (r_after - r_before) / (2 * h) == pytest.approx(v1, rel=1e-7, abs=1e-6)
    offset1 = lib.rotating_offset_m(r1, orbit.mu, point, larger[1:], smaller[1:])[0]
    assert offset1 == pytest.approx((later[:3] - [lib.point_x(orbit.mu, point), 0, 0]) * d, abs=1e-3)
    assert np.linalg.norm(v0) > 0.0


def test_sun_earth_secondary_is_the_earth_moon_barycentre():
    """The Sun-Earth system's smaller primary sits at the Earth-Moon barycentre."""
    moon = np.array([3.844e8, 0, 0, 0, 1022.0, 0])
    sun = np.array([-1.496e11, 0, 0, 0, -29780.0, 0])
    larger, smaller = lib.system_primaries("sun_earth", sun, moon)
    assert smaller[0] == pytest.approx(3.844e8 * lib.GM_MOON / (lib.GM_EARTH + lib.GM_MOON))
    assert np.array_equal(larger, sun)
    larger, smaller = lib.system_primaries("earth_moon", sun, moon)
    assert not larger.any() and np.array_equal(smaller, moon)


def test_periodic_orbits_are_cached():
    """The same inputs give the same object without a new computation."""
    first = lib.periodic_orbit("earth_moon", "L1", "halo", 8000.0)
    assert lib.periodic_orbit("earth_moon", "L1", "halo", 8000.0) is first
