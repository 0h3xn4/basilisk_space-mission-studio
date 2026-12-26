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

"""engine.libration's L3, L4 and L5 and its Lissajous orbits (follow-up FU-LP, decisions LP-15 to LP-17)."""

import math

import numpy as np
import pytest

from spacemissionstudio.engine import libration as lib
from spacemissionstudio.schema.scenario import (LIBRATION_FAMILY_POINTS, LIBRATION_MAX_AMPLITUDE_KM,
                                               OrbitIC, ScenarioValidationError)

_EM = lib.mass_ratio("earth_moon")
_SE = lib.mass_ratio("sun_earth")


def test_l3_l4_and_l5_are_where_every_cr3bp_text_puts_them():
    """L3 solves its quintic (Earth-Moon x = -1.005063, Szebehely's tables); L4 and L5 make equilateral
    triangles with the primaries."""
    assert lib.point_x(_EM, "L3") == pytest.approx(-1.005063, abs=2e-6)
    assert lib.point_position(_EM, "L4") == pytest.approx((0.5 - _EM, math.sqrt(3) / 2), abs=1e-15)
    assert lib.point_position(_SE, "L5") == pytest.approx((0.5 - _SE, -math.sqrt(3) / 2), abs=1e-15)
    for mu in (_EM, _SE):
        for point in ("L3", "L4", "L5"):
            x, y = lib.point_position(mu, point)
            ax, ay, az, _, _ = lib._accel(x, y, 0.0, 0.0, 0.0, mu)
            assert max(abs(ax), abs(ay), abs(az)) < 1e-12, (mu, point)


@pytest.mark.parametrize("system, amplitude_km", [("earth_moon", 20_000.0), ("sun_earth", 2_000_000.0)])
def test_an_l3_lyapunov_orbit_closes_with_the_amplitude_asked_for(system, amplitude_km):
    """An L3 planar Lyapunov orbit closes after one period, has the amplitude asked for and, when small, the
    linear period of a collinear point."""
    orbit = lib.periodic_orbit(system, "L3", "lyapunov", amplitude_km)
    _, end = lib.propagate(orbit.state0, orbit.period, orbit.mu)
    assert np.max(np.abs(end[:6] - np.array(orbit.state0))) < 1e-8
    assert orbit.x_amplitude * orbit.length_unit_m() / 1e3 == pytest.approx(amplitude_km, rel=1e-6)
    assert orbit.z_amplitude == 0.0
    # A small one has the linear period of a collinear point: c2 from L3's distance g from the larger
    # primary, lambda^2 = (2 - c2 + sqrt(9 c2^2 - 8 c2)) / 2.
    g, mu = lib.gamma(orbit.mu, "L3"), orbit.mu
    c2 = ((1 - mu) + mu * g**3 / (1 + g) ** 3) / g**3
    lam = math.sqrt((2 - c2 + math.sqrt(9 * c2**2 - 8 * c2)) / 2)
    assert orbit.period == pytest.approx(2 * math.pi / lam, rel=2e-3)


def test_l3_has_no_halo_and_l4_l5_only_short_period_orbits():
    """LP-15, LP-16: each point offers the families it has here, and the others are refused by name."""
    with pytest.raises(lib.LibrationError, match="L3 has no halo orbits"):
        lib.periodic_orbit("earth_moon", "L3", "halo", 10_000.0)
    with pytest.raises(lib.LibrationError, match="L4 has no planar lyapunov orbits"):
        lib.periodic_orbit("sun_earth", "L4", "lyapunov", 10_000.0)
    with pytest.raises(lib.LibrationError, match="no lissajous orbits"):
        lib.lissajous_orbit("earth_moon", "L3", 1000.0, 1000.0)
    assert lib.FAMILY_POINTS == LIBRATION_FAMILY_POINTS


@pytest.mark.parametrize("system, point, amplitude_km", [("earth_moon", "L4", 5_000.0), ("sun_earth", "L5", 1e6)])
def test_a_short_period_orbit_around_a_triangular_point_is_stable_periodic_and_sized(system, point, amplitude_km):
    """It closes after one period near the linear one (Szebehely 5.8), its largest distance from the
    point is the amplitude asked for, it starts there (phase 0), and it is stable (index 1)."""
    orbit = lib.periodic_orbit(system, point, "short_period", amplitude_km)
    _, end = lib.propagate(orbit.state0, orbit.period, orbit.mu)
    assert np.max(np.abs(end[:6] - np.array(orbit.state0))) < 1e-8
    xl, yl = lib.point_position(orbit.mu, point)
    samples = orbit.sample(361)
    distance = np.hypot(samples[:, 0] - xl, samples[:, 1] - yl) * orbit.length_unit_m() / 1e3
    assert distance.max() == pytest.approx(amplitude_km, rel=1e-4)
    assert distance[0] == pytest.approx(distance.max(), rel=1e-4)
    s_short = math.sqrt((1 + math.sqrt(1 - 27 * orbit.mu * (1 - orbit.mu))) / 2)  # [-] linear frequency
    assert orbit.period == pytest.approx(2 * math.pi / s_short, rel=1e-3)
    assert orbit.stability_index == pytest.approx(1.0, abs=1e-6)
    assert orbit.z_amplitude == 0.0


def test_the_rotating_offset_of_l4_is_measured_from_the_point_itself():
    """At rest on L4 the offset from L4 is zero: y counts too (it did not for L1 and L2)."""
    d = lib.MEAN_DISTANCE_M["earth_moon"]
    larger, smaller = np.array([[-_EM * d, 0, 0, 0, 0, 0.0]]), np.array([[(1 - _EM) * d, 0, 0, 0, 0, 0.0]])
    x, y = lib.point_position(_EM, "L4")
    bary = larger[0, :3] + _EM * (smaller[0, :3] - larger[0, :3])
    r = bary + np.array([x, y, 0.0]) * d
    # Give the smaller primary its circular velocity so the frame has an angular momentum (z up).
    n = math.sqrt((lib.GM_EARTH + lib.GM_MOON) / d**3)
    smaller[0, 4], larger[0, 4] = (1 - _EM) * d * n, -_EM * d * n
    assert lib.rotating_offset_m(r, _EM, "L4", larger, smaller)[0] == pytest.approx([0.0, 0.0, 0.0], abs=1e-3)


@pytest.mark.parametrize("system, point, ay_km, az_km", [("sun_earth", "L2", 250_000.0, 150_000.0),
                                                         ("earth_moon", "L1", 5_000.0, 3_000.0)])
def test_a_lissajous_orbit_is_continuous_with_about_the_amplitudes_and_phases_asked_for(system, point, ay_km,
                                                                                       az_km):
    """LP-17: the multiple shooting makes the four revolutions continuous in the CR3BP; the extents stay
    within 12 % of the linear amplitudes; at in-plane phase 0 and out-of-plane phase 90 deg the start is
    near the x axis (y about 0) and in the plane (z about 0)."""
    orbit = lib.lissajous_orbit(system, point, ay_km, az_km, 0.0, 90.0)
    step = orbit.period / 4
    for start, following in zip(orbit.patches[:-1], orbit.patches[1:], strict=True):
        _, end = lib.propagate(np.array(start), step, orbit.mu)
        assert np.max(np.abs(end[:6] - np.array(following))) < 1e-9
    unit = orbit.length_unit_m() / 1e3  # [km]
    assert orbit.y_amplitude * unit == pytest.approx(ay_km, rel=0.12)
    assert orbit.z_amplitude * unit == pytest.approx(az_km, rel=0.12)
    assert abs(orbit.state0[1]) * unit < 0.1 * ay_km and abs(orbit.state0[2]) * unit < 0.1 * az_km
    assert orbit.span == pytest.approx(4 * orbit.period)
    assert orbit.vertical_period > orbit.period  # the out-of-plane motion is slower: no halo's single period
    assert lib.lissajous_orbit(system, point, ay_km, az_km, 0.0, 90.0) is orbit  # cached


def test_a_lissajous_orbit_out_of_range_is_refused():
    """A Lissajous orbit with a zero, negative, missing or too large amplitude is refused."""
    for ay, az in ((0.0, 1000.0), (1000.0, -1.0), (1000.0, float("nan")), (60_000.0, 1000.0)):
        with pytest.raises(lib.LibrationError):
            lib.lissajous_orbit("earth_moon", "L1", ay, az)


def _orbit(**fields):
    values = dict(type="libration_point", libration_system="earth_moon", libration_point="L2",
                  libration_family="lissajous", libration_amplitude_km=8000.0, libration_y_amplitude_km=15000.0)
    values.update(fields)
    return OrbitIC(**values)


def test_the_schema_takes_the_new_points_and_families_and_refuses_what_a_point_has_not():
    """L3, L4, L5 and the Lissajous family validate; a family a point does not have, or a bad amplitude or
    phase, is refused naming it."""
    _orbit().validate()
    _orbit(libration_point="L4", libration_family="short_period", libration_y_amplitude_km=None).validate()
    _orbit(libration_point="L3", libration_family="lyapunov", libration_amplitude_km=90_000.0).validate()
    for bad, message in (({"libration_point": "L3", "libration_family": "halo"}, "L3 has no halo orbits"),
                         ({"libration_point": "L5", "libration_family": "lissajous"}, "L5 has no lissajous"),
                         ({"libration_y_amplitude_km": None}, "libration_y_amplitude_km must be > 0"),
                         ({"libration_y_amplitude_km": 60_000.0}, "libration_y_amplitude_km must be > 0"),
                         ({"libration_z_phase_deg": float("inf")}, "libration_z_phase_deg must be a finite"),
                         ({"libration_point": "L4", "libration_family": "short_period",
                           "libration_amplitude_km": LIBRATION_MAX_AMPLITUDE_KM[("earth_moon", "L4")] + 1.0},
                          "libration_amplitude_km must be > 0")):
        with pytest.raises(ScenarioValidationError, match=message):
            _orbit(**bad).validate()


def test_the_lissajous_fields_are_written_only_for_a_lissajous_orbit():
    """Every other libration-point orbit saves, and hashes, as before (LP-17)."""
    from spacemissionstudio.schema.scenario import _drop_unset_libration_fields

    halo = {"type": "libration_point", "libration_family": "halo", "libration_y_amplitude_km": None,
            "libration_z_phase_deg": 0.0, "libration_amplitude_km": 1.0}
    _drop_unset_libration_fields(halo)
    assert "libration_y_amplitude_km" not in halo and "libration_z_phase_deg" not in halo
    lissajous = {"type": "libration_point", "libration_family": "lissajous", "libration_y_amplitude_km": 2.0,
                 "libration_z_phase_deg": 30.0}
    _drop_unset_libration_fields(lissajous)
    assert lissajous["libration_y_amplitude_km"] == 2.0 and lissajous["libration_z_phase_deg"] == 30.0


def test_orbit_of_and_the_description_name_each_family():
    """Each family builds its own orbit object and is described in words."""
    from spacemissionstudio.engine.libration_series import describe

    assert isinstance(lib.orbit_of(_orbit()), lib.LissajousOrbit)
    assert describe(_orbit()) == "Earth-Moon L2 Lissajous orbit"
    short = _orbit(libration_point="L5", libration_family="short_period", libration_amplitude_km=5000.0)
    assert isinstance(lib.orbit_of(short), lib.PeriodicOrbit)
    assert describe(short) == "Earth-Moon L5 short-period planar orbit"
    assert describe(_orbit(libration_point="L3", libration_family="lyapunov")) == \
        "Earth-Moon L3 planar Lyapunov orbit"
