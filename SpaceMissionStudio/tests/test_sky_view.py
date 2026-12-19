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
"""The body-frame sky of a run (``analyses/sky_view.py``, idea I42-18) on
results built by hand: Hammer's projection is equal-area and turns back,
a cone across the map's back edge is cut there, the computed Sun and
Moon agree with the Astronomical Almanac's formulas, and the blinding
shares follow the model analysis's rule."""

import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.analyses import sky_view as sky
from spacemissionstudio.constants import ASTRONOMICAL_UNIT_M, EARTH_EQUATORIAL_RADIUS_M
from spacemissionstudio.engine import scene3d, time_system
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.schema import load_scenario

_TEMPLATE = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates" \
    / "32_smallsat_design_checks.json"
R = EARTH_EQUATORIAL_RADIUS_M  # [m]
H = 500.0e3  # [m] altitude


def _angle_deg(a, b) -> np.ndarray:
    a = np.atleast_2d(a) / np.linalg.norm(np.atleast_2d(a), axis=1)[:, None]
    b = np.atleast_2d(b) / np.linalg.norm(np.atleast_2d(b), axis=1)[:, None]
    # atan2, not arccos: arccos of a dot product one rounding step under 1
    # is already 1e-6 deg, so it cannot check small angles
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b), axis=1), np.sum(a * b, axis=1)))


# -- the projection ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("centre", list(sky.CENTRES))
def test_the_centre_is_in_the_middle_and_up_at_the_top(centre):
    """Each centre axis maps to the middle, its up axis to the top, and centre x up to the right."""
    forward, up = sky.CENTRES[centre]
    x, y = sky.hammer(np.array([forward, up]), centre)
    assert x == pytest.approx([0.0, 0.0], abs=1e-12)
    assert y == pytest.approx([0.0, sky.HAMMER_HALF_HEIGHT])
    right = np.cross(forward, up)  # seen from inside the sphere, forward x up is to the right
    x, y = sky.hammer(right[None, :], centre)
    assert x[0] > 0.0 and y[0] == pytest.approx(0.0, abs=1e-12)


def test_the_projection_is_equal_area_and_turns_back():
    """Directions spread evenly over the sphere spread evenly over the
    map's ellipse: the share in a box is the box's share of the ellipse's
    area. The inverse gives the directions back."""
    rng = np.random.default_rng(7)
    v = rng.normal(size=(200000, 3))
    v /= np.linalg.norm(v, axis=1)[:, None]
    x, y = sky.hammer(v, "+X")
    ellipse = math.pi * sky.HAMMER_HALF_WIDTH * sky.HAMMER_HALF_HEIGHT
    for x0, x1, y0, y1 in ((-0.5, 0.5, -0.5, 0.5), (1.0, 2.0, 0.2, 0.9), (-2.5, -2.0, -0.4, 0.4)):
        share = np.mean((x > x0) & (x < x1) & (y > y0) & (y < y1))
        assert share == pytest.approx((x1 - x0) * (y1 - y0) / ellipse, rel=0.03)
    back, inside = sky.inverse_hammer(x[:1000], y[:1000], "+X")
    assert inside.all()
    assert _angle_deg(back, v[:1000]).max() < 1e-6
    _direction, inside = sky.inverse_hammer(np.array([sky.HAMMER_HALF_WIDTH * 1.01]), np.array([0.0]))
    assert not inside[0]


def test_a_cone_across_the_back_edge_is_cut_there():
    """A cone about -X on a map centred on +X straddles the back edge: it
    comes in pieces, none with a step across the map; one about +X is one
    closed piece."""
    behind = sky.pieces(*sky.hammer(sky.cone([-1.0, 0.0, 0.0], math.radians(20.0)), "+X"))
    assert len(behind) >= 2
    for x, _y in behind:
        assert np.abs(np.diff(x)).max() < 0.5
    ahead = sky.pieces(*sky.hammer(sky.cone([1.0, 0.0, 0.0], math.radians(20.0)), "+X"))
    assert len(ahead) == 1 and len(ahead[0][0]) == 241
    # Near the map's pole a step across the back is short in x but still cut (no chord over the top).
    near_pole = sky.pieces(*sky.hammer(sky.cone([-0.2, 0.0, 1.0], math.radians(30.0)), "+X"))
    assert len(near_pole) >= 2
    for x, _y in near_pole:
        assert not np.any((np.sign(x[1:]) != np.sign(x[:-1])) & (np.abs(x[1:]) > 0.3))


def test_pieces_leave_out_hidden_points():
    """Points with ``keep`` False split a line and are left out; a piece needs two points."""
    x = np.linspace(-1.0, 1.0, 10)
    keep = np.array([True, True, True, False, True, True, False, False, True, True])
    assert [len(px) for px, _py in sky.pieces(x, np.zeros(10), keep)] == [3, 2, 2]


def test_display_indices_keep_the_ends():
    """A short run keeps every sample; a long one at most the limit, with its first and last."""
    assert list(sky.display_indices(5, most=10)) == [0, 1, 2, 3, 4]
    shown = sky.display_indices(100000, most=3000)
    assert shown[0] == 0 and shown[-1] == 99999 and len(shown) <= 3000


# -- the computed bodies -------------------------------------------------------------------------------------------


def test_the_computed_sun_and_moon_agree_with_the_almanac():
    """At J2000 (where the Almanac's mean-of-date formulas are J2000): the
    Sun within 0.02 degrees, the Moon within 0.5 degrees and 1 % in distance."""
    epoch = "2000-01-01T12:00:00"
    t = np.linspace(0.0, 27.0 * 86400.0, 40)  # [s]
    jd = 2451545.0 + (time_system.tdb_seconds_past_j2000(epoch) + t) / 86400.0  # [day]
    sun = sky.computed_sun_m("earth", epoch, t)
    assert _angle_deg(sun, scene3d.sun_direction_eci(jd)).max() < 0.02
    assert np.linalg.norm(sun, axis=1) == pytest.approx(ASTRONOMICAL_UNIT_M, rel=0.02)
    moon = sky.computed_moon_m(epoch, t)
    almanac = scene3d.moon_position_eci(jd) * 1000.0  # [m]
    assert _angle_deg(moon, almanac).max() < 0.5
    assert np.linalg.norm(moon, axis=1) == pytest.approx(np.linalg.norm(almanac, axis=1), rel=0.01)
    mars = sky.computed_sun_m("mars barycenter", epoch, t[:2])
    assert np.linalg.norm(mars, axis=1) == pytest.approx(1.38 * ASTRONOMICAL_UNIT_M, rel=0.05)
    assert sky.computed_sun_m("eros", epoch, t[:2]) is None


# -- a run's sky ---------------------------------------------------------------------------------------------------


def _scenario(**exclusions):
    scenario = load_scenario(_TEMPLATE)
    sc = scenario.spacecraft[0]
    tracker = next(sensor for sensor in sc.sensors if sensor.kind == "star_tracker")
    for name in ("exclusion_sun_deg", "exclusion_earth_deg", "exclusion_moon_deg", "earth_atmosphere_km"):
        setattr(tracker.mount, name, None)  # the template's own angles off: each test sets its own
    for name, value in exclusions.items():
        setattr(tracker.mount, name, value)
    return scenario


def _boresight(scenario, name="st-1"):
    return next(item for item in sky.sky_items(scenario.spacecraft[0]) if item.name == name).boresight_b


def _result(scenario, sun_b=None, n=11, sunlight=None, record_sun=True):
    """A spacecraft H above (R, 0, 0), attitude identity (body = inertial);
    the Sun 1 AU away along ``sun_b`` (n, 3) when recorded."""
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 600.0, n)  # [s]
    position = np.tile([R + H, 0.0, 0.0], (n, 1))  # [m]
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"), position, units="m"))
    result.add(TimeSeries(f"{name}.attitude_sigma_BN", t, ("s1", "s2", "s3"), np.zeros((n, 3)), units="-"))
    if record_sun:
        result.add(TimeSeries("ephemeris.sun.position_N", t, ("x", "y", "z"),
                              position + ASTRONOMICAL_UNIT_M * np.asarray(sun_b, float), units="m"))
    if sunlight is not None:
        result.add(TimeSeries(f"{name}.eclipse.illumination_factor", t, ("illumination_factor",),
                              np.asarray(sunlight, float)[:, None], units="-"))
    return result


def test_the_sky_has_the_bodies_and_the_blinding_of_each_item():
    """The Sun on the star tracker's boresight for the first six samples,
    opposite it after: blinded by the Sun 6 of 11 samples (the model
    analysis's rule), never by the Earth (90 degrees off, more than 20
    plus the Earth's 65.6 degrees); the Moon is computed and named."""
    scenario = _scenario(exclusion_sun_deg=30.0, exclusion_earth_deg=20.0, exclusion_moon_deg=10.0)
    b = _boresight(scenario)
    sun_b = np.array([b] * 6 + [-b] * 5)
    view = sky.sky_view(_result(scenario, sun_b), scenario, "smallsat-1")
    assert [body.key for body in view.bodies] == ["sun", "central", "moon"]
    assert [body.label for body in view.bodies] == ["Sun", "Earth", "Moon"]
    assert not view.body("sun").computed and view.body("moon").computed
    assert any("did not record the Moon" in note for note in view.notes)
    earth = view.body("central")
    assert earth.direction_b[0] == pytest.approx([-1.0, 0.0, 0.0])
    assert math.degrees(earth.angular_radius_rad[0]) == pytest.approx(math.degrees(math.asin(R / (R + H))))
    tracker = next(item for item in view.items if item.name == "st-1")
    assert tracker.exclusions_deg == {"sun": 30.0, "central": 20.0, "moon": 10.0}
    assert tracker.blinded_share["sun"] == pytest.approx(6 / 11)
    assert tracker.blinded_share["central"] == 0.0 and tracker.blinded_share["any"] == pytest.approx(6 / 11)
    assert view.blinded_at(tracker, 0) == ["sun"] and view.blinded_at(tracker, 10) == []
    assert tracker.sun_in_view_share == pytest.approx(6 / 11)  # its 20-degree field of view holds the Sun too
    assert {item.name for item in view.items} == {"st-1", "css-1", "antenna"}  # no thruster, no solar cells
    assert view.index_at(None) == 10 and view.index_at(130.0) == 2


def test_the_sun_in_umbra_blinds_nothing():
    """The Sun on the boresight blinds only while the spacecraft is lit; its path is hidden in umbra."""
    scenario = _scenario(exclusion_sun_deg=30.0)
    b = _boresight(scenario)
    view = sky.sky_view(_result(scenario, [b] * 11, sunlight=[0.0] * 5 + [1.0] * 6), scenario, "smallsat-1")
    tracker = next(item for item in view.items if item.name == "st-1")
    assert tracker.blinded_share["sun"] == pytest.approx(6 / 11)
    assert list(view.body("sun").shown) == [False] * 5 + [True] * 6


def test_a_sun_the_run_did_not_record_is_computed():
    """Without the Sun in the run, the view computes it (ERFA) and says so; no exclusion angles, no blinding."""
    scenario = _scenario()
    view = sky.sky_view(_result(scenario, record_sun=False), scenario, "smallsat-1")
    sun = view.body("sun")
    assert sun.computed and any("did not record the Sun" in note for note in view.notes)
    expected = sky.computed_sun_m("earth", scenario.epoch_utc, view.time_s) - np.array([R + H, 0.0, 0.0])
    assert _angle_deg(sun.direction_b, expected).max() < 1e-5  # [deg] arccos rounding near 1
    assert any("No item has exclusion angles" in note for note in view.notes)
    assert all(item.blinded is None and not item.blinded_share for item in view.items)


def test_which_runs_have_a_sky():
    """A sky needs a spacecraft with a sky-looking item and a recorded attitude."""
    scenario = _scenario()
    result = _result(scenario, record_sun=False)
    assert sky.has_sky(scenario, result) and sky.spacecraft_names(scenario, result) == ["smallsat-1"]
    del result.series["smallsat-1.attitude_sigma_BN"]
    assert not sky.has_sky(scenario, result)
    assert sky.sky_view(result, scenario, "smallsat-1") is None
    assert not sky.has_sky(None, result) and not sky.has_sky(scenario, None)


def test_the_default_centre_is_the_axis_nearest_the_first_item_with_exclusions():
    """The map starts centred on the body axis nearest the first item with exclusion angles."""
    scenario = _scenario(exclusion_sun_deg=30.0)
    view = sky.sky_view(_result(scenario, record_sun=False), scenario, "smallsat-1")
    b = _boresight(scenario)
    assert np.dot(sky.CENTRES[sky.default_centre(view)][0], b) == pytest.approx(np.abs(b).max())
    assert sky.body_label("mars barycenter") == "Mars"
