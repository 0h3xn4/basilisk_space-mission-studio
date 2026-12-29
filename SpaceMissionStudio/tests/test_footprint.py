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
"""engine.footprint and gui.ground_map_paths: the outline of what a camera
sees on the ground and the strip it covers (decisions FOV-1 to FOV-5), held
against plain geometry and the sight test of analyses.coverage."""

import math

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.analyses import coverage
from spacemissionstudio.engine import footprint, scene3d
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.schema import payloads

BODY = footprint.Ellipsoid(6378.1366, 6356.7519)  # [km]
BALL = footprint.Ellipsoid(6378.0, 6378.0)  # [km]
CAMERA = "43_3d_model_cylinders_spheres_and_mesh"


def _pointing(look) -> np.ndarray:
    """Body axes, as columns, with z along ``look``."""
    z = look / np.linalg.norm(look)
    x = np.cross(z, [1.0, 0.0, 0.0] if abs(z[0]) < 0.9 else [0.0, 1.0, 0.0])
    x /= np.linalg.norm(x)
    return np.column_stack([x, np.cross(z, x), z])


def _camera(fov_deg: float, points: int = footprint.CONE_POINTS) -> footprint.GroundLook:
    return footprint.GroundLook("camera", "camera", footprint.cone([0.0, 0.0, 1.0], fov_deg, points),
                                np.array([0.0, 0.0, 1.0]))


def _angle_deg(a, b) -> np.ndarray:
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b), axis=-1), np.sum(a * b, axis=-1)))


@pytest.mark.parametrize("fov_deg", [1.0, 20.0, 100.0])
def test_straight_down_on_a_ball_the_outline_is_the_textbook_circle(fov_deg):
    """The angle at the Earth's centre from the law of sines."""
    at = np.array([[0.0, 7000.0, 0.0]])
    (outline,) = footprint.outlines(_camera(fov_deg), at, _pointing(-at[0])[None], BALL)
    half = math.radians(fov_deg / 2.0)
    centre = math.degrees(math.asin(7000.0 / 6378.0 * math.sin(half)) - half)
    np.testing.assert_allclose(_angle_deg(outline, at[0]), centre, rtol=1e-9)
    np.testing.assert_allclose(np.linalg.norm(outline, axis=1), 6378.0, rtol=1e-12)


@pytest.mark.parametrize("tilt_deg, fov_deg", [(0.0, 5.0), (30.0, 20.0), (55.0, 40.0), (66.0, 30.0), (0.0, 170.0),
                                               (85.0, 90.0), (0.0, 270.0)])
def test_the_outline_is_the_edge_of_what_the_coverage_analysis_sees(tilt_deg, fov_deg):
    """Every point is on the ellipsoid and on the edge of the sight test of
    analyses.coverage (its margin is 0 there): in the cone, above the
    horizon and on the limit of one of the two; also where the camera looks
    past the horizon, and where it sees all of the ground."""
    at = np.array([4200.0, -3100.0, 4700.0])  # [km]
    down = -at / np.linalg.norm(at)
    aside = np.cross(down, [0.0, 0.0, 1.0])
    aside /= np.linalg.norm(aside)
    look = math.cos(math.radians(tilt_deg)) * down + math.sin(math.radians(tilt_deg)) * aside
    (outline,) = footprint.outlines(_camera(fov_deg), at[None], _pointing(look)[None], BODY)
    np.testing.assert_allclose(((outline / BODY.scale) ** 2).sum(axis=1), 1.0, rtol=1e-9)
    up = outline / BODY.scale ** 2
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    sight = coverage._Sight(1000.0 * outline, up, coverage.Look(0.0), math.radians(fov_deg / 2.0))
    count = np.arange(len(outline))
    margin = sight.margin(count, np.broadcast_to(1000.0 * at, (len(count), 1, 3)),
                          np.broadcast_to(look, (len(count), 1, 3)), None)
    assert np.abs(margin).max() < 1e-6


def test_the_places_seen_are_those_of_the_coverage_analysis():
    """Many places on the ground: the same answer but for the slivers
    between the round cone and its 48 straight edges."""
    rng = np.random.default_rng(3)
    at = np.array([4200.0, -3100.0, 4700.0])  # [km]
    way = rng.normal(size=(4000, 3)) + 6.0 * at / np.linalg.norm(at)
    site = way / np.sqrt(((way / BODY.scale) ** 2).sum(axis=1))[:, None]
    up = site / BODY.scale ** 2
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    look = -at / np.linalg.norm(at) + np.array([0.7, 0.0, 0.0])
    look /= np.linalg.norm(look)
    count = np.arange(len(site))
    margin = coverage._Sight(1000.0 * site, up, coverage.Look(0.0), math.radians(25.0)).margin(
        count, np.broadcast_to(1000.0 * at, (len(count), 1, 3)), np.broadcast_to(look, (len(count), 1, 3)), None)[:, 0]
    (seen,) = footprint.sees(_camera(50.0), at[None], _pointing(look)[None], site, up)
    assert 200 < seen.sum() < 3800
    assert (seen == (margin >= 0.0))[np.abs(margin) > 2e-3].all()


def test_a_camera_that_looks_away_has_no_outline_and_sees_nothing():
    """Also straight away, where a place is exactly behind it."""
    at = np.array([[7000.0, 0.0, 0.0]])
    away = _pointing(at[0])[None]
    assert np.isnan(footprint.outlines(_camera(30.0), at, away, BODY)).all()
    assert not footprint.sees(_camera(30.0), at, away, np.array([[BODY.equatorial_km, 0.0, 0.0]]),
                              np.array([[1.0, 0.0, 0.0]])).any()


def test_a_least_elevation_instead_of_a_cone():
    """``horizon_deg``: from every point of the edge the spacecraft is exactly so high."""
    at = np.array([[4200.0, -3100.0, 4700.0]])  # [km]
    look = footprint.GroundLook("antenna", "antenna", footprint.cone([0.0, 0.0, 1.0], 10.0), np.array([0.0, 0.0, 1.0]),
                                horizon_deg=10.0)
    (outline,) = footprint.outlines(look, at, _pointing(at[0])[None], BODY)
    up = outline / BODY.scale ** 2
    line = at - outline
    height = np.degrees(np.arcsin((line * up).sum(axis=1) / np.linalg.norm(line, axis=1) / np.linalg.norm(up, axis=1)))
    np.testing.assert_allclose(height, 10.0, atol=1e-6)


# -- a run's frames -------------------------------------------------------------------------------------------


def _scene(step_s: float):
    """Template 43's spacecraft with its mounted camera on a circular orbit, seen each ``step_s``."""
    scenario = api.load(api.template(CAMERA))
    name, radius, period = scenario.spacecraft[0].name, 7000e3, 5800.0  # [m], [s]
    t = np.arange(0.0, period, step_s)
    angle = 2.0 * math.pi * t / period
    result = ResultSet(scenario.name)
    out = np.column_stack([np.cos(angle), np.sin(angle), 0.0 * t])
    along = np.column_stack([-np.sin(angle), np.cos(angle), 0.0 * t])
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"), radius * out, "m"))
    result.add(TimeSeries(f"{name}.velocity_N", t, ("x", "y", "z"), radius * 2.0 * math.pi / period * along, "m/s"))
    result.add(TimeSeries(f"{name}.attitude_sigma_BN", t, ("s1", "s2", "s3"),
                          np.column_stack([0.0 * t, 0.0 * t, np.tan(angle / 4.0)])))
    return scene3d.build_scene(scenario, result)


def test_each_mounted_camera_of_a_spacecraft_looks_at_the_ground():
    """The cone is the camera's own; no camera, no recorded attitude: nothing."""
    scene = _scene(600.0)
    (look,) = scene.crafts[0].looks
    assert look.kind == "camera" and footprint.looks_down(scene, scene.crafts[0])
    np.testing.assert_allclose(look.directions_b @ look.axis_b, math.cos(math.radians(5.0)))  # 10 deg wide
    assert not scene3d.build_scene(*_plain()).crafts[0].looks
    scene.crafts[0].nominal_axes = "nadir"  # an attitude that is only drawn is not where a camera looks
    assert not footprint.looks_down(scene, scene.crafts[0])


def _plain():
    scenario = api.load(api.template("01_two_body_circular_orbit"))
    t = np.array([0.0, 60.0])
    result = ResultSet(scenario.name)
    result.add(TimeSeries(f"{scenario.spacecraft[0].name}.position_N", t, ("x", "y", "z"), np.full((2, 3), 5e6), "m"))
    return scenario, result


def test_between_two_frames_the_spacecraft_goes_on_its_orbit():
    """Frames 25 deg of the orbit apart are joined over places on the orbit
    (within a kilometre) that look straight down as at the frames; the strip
    in parts is the strip in one go."""
    scene = _scene(400.0)
    craft = scene.crafts[0]
    at, dcm, joined, time_s = footprint.strip_standpoints(scene, craft, 0, len(scene.times_s))
    assert not joined[0] and joined[1:].all() and (np.diff(time_s) > 0).all()
    assert len(at) >= 8 * (len(scene.times_s) - 1)  # 3 deg apart or less
    np.testing.assert_allclose(np.linalg.norm(at, axis=1), 7000.0, atol=1.0)
    np.testing.assert_allclose(dcm[:, :, 0], at / np.linalg.norm(at, axis=1)[:, None], atol=2e-3)
    parts = [footprint.strip_standpoints(scene, craft, start, start + 5) for start in range(0, 15, 5)]
    np.testing.assert_allclose(np.concatenate([part[0] for part in parts]), at[time_s <= scene.times_s[14]], atol=1e-9)


def test_frames_far_apart_are_not_joined():
    """What lies between frames 62 deg of the orbit apart is not known: only the frames themselves."""
    scene = _scene(1000.0)
    at, _dcm, joined, time_s = footprint.strip_standpoints(scene, scene.crafts[0], 0, len(scene.times_s))
    assert not joined.any() and list(time_s) == list(scene.times_s) and len(at) == len(time_s)


# -- on the map --------------------------------------------------------------------------------------------------


def test_an_area_over_the_date_line_is_drawn_at_both_edges():
    """Once a turn further east and once further west; elsewhere once."""
    from spacemissionstudio.gui.ground_map_paths import closed_areas

    east, west = sorted(closed_areas([10.0, 10.0, -10.0, -10.0], [170.0, -170.0, -170.0, 170.0]),
                        key=lambda area: -area[:, 1].min())
    np.testing.assert_allclose([east[:, 1].min(), east[:, 1].max()], [170.0, 190.0])
    np.testing.assert_allclose([west[:, 1].min(), west[:, 1].max()], [-190.0, -170.0])
    assert len(closed_areas([1.0, 1.0, -1.0], [-1.0, 1.0, 0.0])) == 1


@pytest.mark.parametrize("pole_deg", [90.0, -90.0])
def test_an_area_around_a_pole_reaches_the_map_s_edge(pole_deg):
    """The loop goes all the way round, then along the pole's edge of the map."""
    from spacemissionstudio.gui.ground_map_paths import closed_areas

    lon = np.arange(0.0, 360.0, 30.0)
    areas = closed_areas(np.full(12, math.copysign(70.0, pole_deg)), (lon + 180.0) % 360.0 - 180.0)
    assert min(area[:, 1].min() for area in areas) <= -180.0 and max(area[:, 1].max() for area in areas) >= 180.0
    for area in areas:
        assert np.sum(area[:, 0] == pole_deg) == 2 and np.ptp(area[:, 1]) == pytest.approx(360.0)


# -- the payloads (decision PAY-31) ---------------------------------------------------------------------------


def _payload_looks():
    scenario = api.load(api.template("55_earth_observation_payloads"))
    return scenario, footprint.ground_looks(scenario.spacecraft[0], scenario)


def test_the_payloads_that_look_at_the_ground_have_their_own_field_of_view():
    """The camera, the radar, the infrared camera, the altimeter and the antenna of template 55. A receiver reaches to the
    horizon and would hide them, and the camera for debris looks away: they are not drawn."""
    _scenario, looks = _payload_looks()
    assert [look.name for look in looks] == ["camera", "radar", "infrared", "altimeter", "broadband"]
    assert {look.kind for look in looks} == {"payload"}
    for look in looks:
        np.testing.assert_allclose(np.linalg.norm(look.directions_b, axis=1), 1.0)
        around = np.cross(look.directions_b, np.roll(look.directions_b, -1, axis=0)) @ look.axis_b
        assert (around > 0.0).all(), look.name  # right-handed about the axis


def test_the_outline_of_a_payload_on_the_ground_is_as_wide_as_its_strip():
    """The camera of template 55, straight down from its orbit, against its design case. Along the flight it is the least
    that is drawn, because a line of pixels is only metres wide."""
    from spacemissionstudio.payloads import design, outline

    scenario, looks = _payload_looks()
    case = design.design_case(scenario, "camera")
    look, height = looks[0], case.value("Altitude")
    # axes of the body-fixed frame: x up, y along the flight, z to its left
    along, right, down = outline.axes(scenario.payloads.payload("camera"), scenario.spacecraft[0])
    dcm = np.array([-down, along, -right])
    (edge,) = footprint.outlines(look, [[BODY.equatorial_km + height, 0.0, 0.0]], [dcm], BODY)
    assert np.ptp(edge[:, 2]) == pytest.approx(case.value("Swath"), rel=0.01)
    assert np.ptp(edge[:, 1]) == pytest.approx(2.0 * height * math.tan(math.radians(outline.LEAST_DRAWN_DEG)), rel=0.01)


def test_a_payload_on_a_mounted_camera_takes_its_place():
    """One field of view for one instrument; a payload of another spacecraft, or one that cannot be placed, has none."""
    scenario = api.load(api.template(CAMERA))
    (camera,) = footprint.ground_looks(scenario.spacecraft[0], scenario)
    payload = payloads.PayloadConfig("scanner", "optical", equipment=camera.name, along_b=[0.1, 0.7, 0.4],
                                     optical=payloads.OpticalConfig(bands=[payloads.OpticalBandConfig("red")]))
    scenario.payloads = payloads.PayloadsConfig(items=[payload])
    (look,) = footprint.ground_looks(scenario.spacecraft[0], scenario)
    assert look.name == "scanner" and look.axis_b == pytest.approx(camera.axis_b)
    payload.spacecraft = ["another"]
    assert [look.name for look in footprint.ground_looks(scenario.spacecraft[0], scenario)] == [camera.name]
    payload.spacecraft, payload.equipment = [], "no such camera"
    assert [look.name for look in footprint.ground_looks(scenario.spacecraft[0], scenario)] == [camera.name]
