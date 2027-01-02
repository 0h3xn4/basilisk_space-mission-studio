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

"""The scene the built-in 3D view draws (``engine.scene3d``): the Earth's
rotation angle and the Sun's direction against published values, the
attitude from the run's MRPs, and a run's spacecraft, stations and frames
placed from its own series."""

import math
from datetime import datetime

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.constants import EARTH_EQUATORIAL_RADIUS_M
from spacemissionstudio.engine import scene3d
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.schema.scenario import GroundStationConfig

_RADIUS_M = 7000e3  # [m] circular orbit radius of the synthetic run
_PERIOD_S = 2.0 * math.pi * math.sqrt(_RADIUS_M ** 3 / 3.986004418e14)  # [s]


def test_the_earth_rotation_angle_at_j2000():
    """IERS 2010 eq. 5.15: at JD(UT1) 2451545.0 the angle is
    2 pi x 0.7790572732640, 280.4606 degrees; it gains one turn plus
    0.00273781191135448 of a turn a day."""
    era = scene3d.earth_rotation_angle(np.array([2451545.0, 2451546.0]))
    assert math.degrees(era[0]) == pytest.approx(280.46061837504, abs=1e-9)
    assert math.degrees(era[1] - era[0]) == pytest.approx(360.0 * 0.00273781191135448, abs=1e-6)


@pytest.mark.parametrize("moment,right_ascension_deg,declination_deg", [
    (datetime(2030, 3, 20, 13, 51), 0.0, 0.0),  # March equinox 2030 (US Naval Observatory)
    (datetime(2030, 6, 21, 7, 31), 90.0, 23.436),  # June solstice 2030
])
def test_the_sun_direction_at_an_equinox_and_a_solstice(moment, right_ascension_deg, declination_deg):
    """Within 0.05 degrees of the Sun's position at the 2030 equinox and
    solstice, which are defined in the equator and equinox of the date: the
    direction is in J2000's, 0.39 degrees away (validation EV-7)."""
    import erfa

    jd = scene3d.julian_date(moment, np.array([0.0]))
    direction = erfa.pmat06(float(jd[0]), 0.0) @ scene3d.sun_direction_eci(jd)[0]
    assert np.linalg.norm(direction) == pytest.approx(1.0)
    assert math.degrees(math.asin(direction[2])) == pytest.approx(declination_deg, abs=0.05)
    ra = math.degrees(math.atan2(direction[1], direction[0])) % 360.0
    assert min(abs(ra - right_ascension_deg), 360.0 - abs(ra - right_ascension_deg)) < 0.05


def test_the_attitude_matrix_from_mrps():
    """sigma = tan(phi/4) about z: [BN] is the rotation by phi about z; the
    same matrices the model analyses use."""
    from spacemissionstudio.analyses.run_geometry import mrp_to_dcm as analyses_dcm

    phi = math.radians(90.0)
    dcm = scene3d.mrp_to_dcm(np.array([[0.0, 0.0, math.tan(phi / 4.0)]]))[0]
    np.testing.assert_allclose(dcm, [[0, 1, 0], [-1, 0, 0], [0, 0, 1]], atol=1e-12)
    sigma = np.array([[0.1, -0.2, 0.3], [0.5, 0.4, -0.6]])
    np.testing.assert_allclose(scene3d.mrp_to_dcm(sigma), analyses_dcm(sigma), atol=1e-12)


def _run(with_attitude: bool, samples: int = 400):
    scenario = api.load(api.template("01_two_body_circular_orbit"))
    scenario.ground_stations = [GroundStationConfig(name="equator-gs", latitude_deg=0.0, longitude_deg=0.0)]
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, _PERIOD_S, samples)
    angle = 2.0 * math.pi * t / _PERIOD_S
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"),
                          np.column_stack([_RADIUS_M * np.cos(angle), _RADIUS_M * np.sin(angle), 0 * t]), units="m"))
    if with_attitude:
        sigma = np.column_stack([0 * t, 0 * t, np.tan(angle / 4.0)])  # B turns with the orbit about z
        result.add(TimeSeries(f"{name}.attitude_sigma_BN", t, ("s1", "s2", "s3"), sigma))
    return scenario, result, name


def test_a_run_is_placed_from_its_own_series():
    """One time grid over the run; positions are the run's (km), the
    attitude its nearest MRP; no 3D model: a 1 m cube, said so in no note;
    the station on the Earth's surface; the scene holds every path."""
    scenario, result, name = _run(with_attitude=True)
    scenario.spacecraft[0].model = None  # template 01's stock 3D model taken off
    scene = scene3d.build_scene(scenario, result, max_frames=100)
    assert scene.body == "earth" and scene.body_radius_km == pytest.approx(EARTH_EQUATORIAL_RADIUS_M / 1000.0)
    assert len(scene.times_s) == 100 and scene.times_s[-1] == pytest.approx(_PERIOD_S)
    craft = scene.crafts[0]
    assert craft.name == name and craft.position_km.shape == (100, 3)
    np.testing.assert_allclose(np.linalg.norm(craft.position_km, axis=1), _RADIUS_M / 1000.0, rtol=1e-3)
    half_turn = np.argmin(np.abs(scene.times_s - _PERIOD_S / 2.0))
    np.testing.assert_allclose(craft.dcm_BN[half_turn], np.diag([-1.0, -1.0, 1.0]), atol=0.05)
    assert craft.vertices_km.shape == (8, 3) and craft.size_km == pytest.approx(0.001)
    assert len(craft.face_colors) == len(craft.triangles) == 12
    (station, point), = scene.stations
    assert station == "equator-gs" and np.linalg.norm(point) == pytest.approx(scene.body_radius_km, rel=1e-6)
    assert scene.extent_km == pytest.approx(1.1 * _RADIUS_M / 1000.0, rel=1e-6)
    assert scene.sun_direction_N.shape == (100, 3) and scene.body_rotation_rad.shape == (100,)
    assert scene.notes == []


def test_each_frame_is_at_a_recorded_time_and_shows_its_numbers():
    """Of 60 samples in 40 frames each frame is a sample of the run, once,
    from the first to the last (decision VAL-3): its distance is the
    orbit's own, not that of a point on the straight line between two
    samples, up to 9.9 km lower here."""
    scenario, result, name = _run(with_attitude=True, samples=60)
    scene = scene3d.build_scene(scenario, result, max_frames=40)
    recorded = result.series[f"{name}.position_N"]
    at = np.searchsorted(recorded.time_s, scene.times_s)
    assert at[0] == 0 and at[-1] == 59 and np.all(np.diff(at) > 0) and len(at) == 40
    np.testing.assert_array_equal(scene.times_s, recorded.time_s[at])
    np.testing.assert_allclose(scene.crafts[0].position_km, recorded.data[at] / 1000.0, rtol=1e-15)


def test_a_recording_of_one_sample_keeps_the_times_asked_for():
    """Fewer than two recorded times to choose from: the times stay."""
    wanted = np.array([0.0, 5.0, 10.0])  # [s]
    np.testing.assert_array_equal(scene3d.recorded_times([4.0], wanted), wanted)
    np.testing.assert_array_equal(scene3d.recorded_times([0.0, 4.0, 9.0, 10.0, 11.0], wanted), [0.0, 4.0, 10.0])


def test_the_scene_has_the_run_s_gm_and_never_the_earth_s_for_another_body():
    """The orbit's elements in the view use the GM of the run; for a run
    around Mars that did not record it there is none (0), not the Earth's."""
    from types import SimpleNamespace

    scenario, result, _name = _run(with_attitude=False)
    assert scene3d.build_scene(scenario, result, max_frames=5).mu_km3_s2 == pytest.approx(398600.4418, rel=1e-6)
    scenario.gravity.central_body = "mars barycenter"
    assert scene3d.build_scene(scenario, result, max_frames=5).mu_km3_s2 == 0.0
    result.provenance = SimpleNamespace(central_body_mu_m3_s2=4.2828373e13, frames={})
    assert scene3d.build_scene(scenario, result, max_frames=5).mu_km3_s2 == pytest.approx(42828.373)


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("body", ["mars barycenter", "moon", "eros"])
def test_the_axes_of_equator_elements_are_the_run_s(body):
    """A spacecraft whose elements are on its body's equator: the scene's
    axes for them, made without SPICE, are those the run records its
    elements in (``engine.body_frames``); EME2000 elements have none."""
    from spacemissionstudio.engine import body_frames

    scenario, _result, _name = _run(with_attitude=False)
    sc = scenario.spacecraft[0]
    assert scene3d.element_axes(sc, body, scenario.epoch_utc) == (None, "")
    sc.orbit.element_frame = "body_equator"
    axes, frame = scene3d.element_axes(sc, body, scenario.epoch_utc)
    assert frame == "equator of epoch"
    np.testing.assert_allclose(axes, body_frames.element_dcm(sc.orbit, body, scenario.epoch_utc).T, atol=1e-9)
    # A body whose pole the app does not have: the view says EME2000 and shows those.
    assert scene3d.element_axes(sc, "a body without a pole", scenario.epoch_utc) == (None, "")


def test_a_run_without_attitude_says_so():
    scenario, result, name = _run(with_attitude=False)
    scene = scene3d.build_scene(scenario, result)
    assert scene.crafts[0].dcm_BN is None
    assert any("no attitude" in note for note in scene.notes)
    assert len(scene.times_s) == 400  # fewer samples than the frame limit: one frame each


def test_another_central_body_turns_and_is_lit():
    """Around Mars: the planet's own axes and the Sun's direction on every
    frame, none of the Earth's angles, and no note that light is missing
    (42 review I42-47). More frames of a live run bring theirs."""
    scenario, result, _name = _run(with_attitude=True)
    scenario.gravity.central_body = "mars barycenter"
    scene = scene3d.build_scene(scenario, result, max_frames=50)
    assert scene.body_dcm_PN.shape == (50, 3, 3) and scene.sun_direction_N.shape == (50, 3)
    assert scene.body_rotation_rad is None and scene.body_dcm_FN is None and scene.body_shape is None
    np.testing.assert_allclose(scene.body_dcm_PN @ scene.body_dcm_PN.transpose(0, 2, 1), np.eye(3)[None].repeat(50, 0),
                               atol=1e-12)
    spin = scene.body_dcm_PN[-1] @ scene.body_dcm_PN[0].T  # about the pole, 350.89 deg a day
    assert math.degrees(math.atan2(spin[0, 1], spin[0, 0])) == pytest.approx(350.89 * _PERIOD_S / 86400.0, abs=0.01)
    assert not [note for note in scene.notes if "Sun" in note]


def test_the_sunlight_is_the_run_s_own():
    """The eclipse model's illumination factor at each frame (42 review
    I42-45); a run without it says nothing about its light."""
    scenario, result, name = _run(with_attitude=True)
    assert scene3d.build_scene(scenario, result, max_frames=50).crafts[0].sunlight is None
    t = np.linspace(0.0, _PERIOD_S, 400)
    factor = (t < _PERIOD_S / 2.0).astype(float)  # the second half in the umbra
    result.add(TimeSeries(f"{name}.eclipse.illumination_factor", t, ("factor",), factor[:, None]))
    light = scene3d.build_scene(scenario, result, max_frames=50).crafts[0].sunlight
    assert light.shape == (50,) and light[0] == 1.0 and light[-1] == 0.0


def test_a_run_without_positions_cannot_be_shown():
    scenario, _result, _name = _run(with_attitude=False)
    with pytest.raises(ValueError, match="no spacecraft positions"):
        scene3d.build_scene(scenario, ResultSet(scenario_name=scenario.name))


def test_a_spacecraft_is_drawn_from_its_3d_model():
    """Template 28's octagonal bus: every visible part's triangles, each
    with its part's colour, in the body frame."""
    path = api.template("28_octagonal_bus_3d_model")
    scenario = api.load(path)
    vertices, triangles, colours, notes = scene3d.spacecraft_mesh(scenario.spacecraft[0], path.parent)
    assert notes == [] and len(vertices) > 8 and len(colours) == len(triangles)
    assert triangles.max() < len(vertices) and len(set(colours)) > 1
    assert np.ptp(vertices, axis=0).max() < 20.0  # [m] a spacecraft, in metres


def test_the_moon_against_meeus_example_47a():
    """Meeus, Astronomical Algorithms (2nd ed.), example 47.a, 1992-04-12
    0h TD (JD 2448724.5): longitude 133.162655 deg, latitude -3.229126 deg,
    distance 368409.7 km. The Almanac's low-precision formula is within its
    stated 0.3 deg, 0.2 deg and 0.3 % (it gives 133.257 deg, -3.307 deg,
    368077 km)."""
    longitude, latitude, distance = scene3d.moon_ecliptic(np.array([2448724.5]))
    assert longitude[0] == pytest.approx(133.162655, abs=0.3)
    assert latitude[0] == pytest.approx(-3.229126, abs=0.2)
    assert distance[0] == pytest.approx(368409.7, rel=0.003)
    position = scene3d.moon_position_eci(np.array([2448724.5]))[0]
    assert np.linalg.norm(position) == pytest.approx(distance[0])
    # Meeus 47.a also gives the apparent right ascension 134.688470 deg and
    # declination 13.768368 deg (true equator of date; nutation and
    # aberration, about 0.01 deg, are left out here).
    assert math.degrees(math.atan2(position[1], position[0])) == pytest.approx(134.688470, abs=0.35)
    assert math.degrees(math.asin(position[2] / np.linalg.norm(position))) == pytest.approx(13.768368, abs=0.25)


def test_mesh_normals_keep_hard_edges_and_smooth_gentle_ones():
    """A cube's corners take their own face's normal (90 degree edges);
    two faces meeting at 10 degrees share an averaged normal along their
    edge."""
    vertices, triangles = scene3d._cube(1.0)
    positions, normals = scene3d.mesh_normals(vertices, triangles)
    assert positions.shape == normals.shape == (36, 3)
    corners = vertices[triangles]
    faces = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    faces /= np.linalg.norm(faces, axis=1)[:, None]
    np.testing.assert_allclose(normals.reshape(12, 3, 3), np.repeat(faces[:, None, :], 3, axis=1), atol=1e-12)
    tilt = math.radians(10.0)
    vertices = np.array([[0, 0, 0], [0, 1, 0], [-1, 0, 0], [math.cos(tilt), 0, math.sin(tilt)]], float)
    _positions, normals = scene3d.mesh_normals(vertices, np.array([[0, 1, 2], [0, 3, 1]]))
    shared = normals[0]  # vertex 0, on the shared edge
    assert math.degrees(math.acos(shared @ np.array([0.0, 0.0, 1.0]))) == pytest.approx(5.0, abs=0.01)
    np.testing.assert_allclose(normals[2], [0.0, 0.0, 1.0], atol=1e-12)  # vertex 2: its face only


def test_the_ground_track_and_a_station_s_line_of_sight():
    """The point under a spacecraft on the x axis is at 0 deg, 0 deg; a
    quarter turn of the Earth later it is at -90 deg longitude. A station
    at 0 deg, 0 deg sees a spacecraft straight above at 90 deg elevation
    and one a quarter of the way round below its horizon."""
    above = np.array([[7000.0, 0.0, 0.0], [7000.0, 0.0, 0.0], [0.0, 0.0, 7000.0]])
    track = scene3d.ground_track_deg(above, np.array([0.0, math.pi / 2.0, 0.0]))
    np.testing.assert_allclose(track, [[0.0, 0.0], [0.0, -90.0], [90.0, 0.0]], atol=1e-9)
    station = np.array([6378.137, 0.0, 0.0])
    up = scene3d.geodetic_up(0.0, 0.0)
    elevation = scene3d.elevation_deg(station, up, np.zeros(2), np.array([[7000.0, 0.0, 0.0], [0.0, 7000.0, 0.0]]))
    assert elevation[0] == pytest.approx(90.0) and elevation[1] < 0.0
    turned = scene3d.elevation_deg(station, up, np.array([math.pi / 2.0]), np.array([[0.0, 7000.0, 0.0]]))
    assert turned[0] == pytest.approx(90.0)


def test_altitude_above_the_ellipsoid():
    """WGS-84: 621.863 km above the equator at 7000 km, 643.248 km above
    the pole (polar radius 6356.752 km); a sphere: the radius subtracted."""
    flattening = 1.0 / 298.257223563
    heights = scene3d.altitude_km(np.array([[7000.0, 0.0, 0.0], [0.0, 0.0, 7000.0]]), 6378.137, flattening)
    np.testing.assert_allclose(heights, [621.863, 7000.0 - 6356.752314], atol=1e-6)
    assert scene3d.altitude_km(np.array([[0.0, 3000.0, 4000.0]]), 3396.2)[0] == pytest.approx(5000.0 - 3396.2)


def test_the_scene_carries_what_the_page_draws():
    """Velocity (the path's derivative without a velocity series), speed
    and altitude, the ground track, the Moon, and each station's line of
    sight: visible exactly when the elevation is at or above the station's
    minimum elevation (10 deg by default)."""
    scenario, result, _name = _run(with_attitude=True)
    scene = scene3d.build_scene(scenario, result, max_frames=200)
    craft = scene.crafts[0]
    speed = math.sqrt(3.986004418e14 / _RADIUS_M) / 1000.0  # [km/s]
    np.testing.assert_allclose(np.linalg.norm(craft.velocity_km_s[5:-5], axis=1), speed, rtol=1e-3)
    np.testing.assert_allclose(craft.altitude_km, _RADIUS_M / 1000.0 - EARTH_EQUATORIAL_RADIUS_M / 1000.0,
                               atol=0.5)  # an equatorial orbit; frames between samples are on chords
    assert craft.ground_track_deg.shape == (len(craft.path_km), 2)
    # J2000's equator, not the Earth's: precession tilts it by about 0.17 deg by 2030 (audit 2026-12 SIM-12)
    np.testing.assert_allclose(craft.ground_track_deg[:, 0], 0.0, atol=0.2)
    assert craft.face_rgb.shape == (len(craft.triangles), 3) and craft.equipment == []  # template 01's stock model
    assert scene.moon_position_km.shape == (200, 3)
    assert 356000.0 < np.linalg.norm(scene.moon_position_km[0]) < 407000.0  # [km] perigee to apogee
    assert scene.station_min_elevation_deg == [10.0] and scene.station_visible.shape == (1, 1, 200)
    (_station, point), = scene.stations
    elevation = scene3d.elevation_deg(point, scene3d.geodetic_up(0.0, 0.0), scene.body_dcm_FN,
                                      craft.position_km)
    np.testing.assert_array_equal(scene.station_visible[0, 0], elevation >= 10.0)
    assert scene.station_visible.any() and not scene.station_visible.all()


def test_the_mounted_equipment_is_placed_in_the_body_frame():
    """Template 32: the star tracker's 20 deg field of view and the
    thruster's 15 deg plume, each with a unit boresight, in kilometres."""
    scenario = api.load(api.template("32_smallsat_design_checks"))
    items = {item["name"]: item for item in scene3d.equipment(scenario.spacecraft[0])}
    assert items["st-1"]["fov_deg"] == 20.0 and items["sk thruster"]["plume_half_deg"] == 15.0
    for item in items.values():
        assert np.linalg.norm(item["boresight"]) == pytest.approx(1.0)
        assert np.all(np.abs(item["position_km"]) < 0.01)  # [km] on a small satellite


# The geocentric latitude and longitude [deg] under r_N = (4000, 3000, 5000)
# km and the Sun's subpoint, from SPICE: pxform("J2000", "ITRF93") with
# earth_latest_high_prec.bpc and naif0012.tls, and spkezr("SUN", ...,
# "J2000", "NONE", "EARTH") with de430.bsp, at 2026-02-11 00:00 UTC + t.
_SPICE_TRACK = (  # t [s], lat, lon, Sun lat, Sun lon
    (0.0, 45.1179, -103.7818, -14.0900, -176.4512),
    (21600.0, 45.1181, 165.9719, -14.0077, 93.5490),
    (43200.0, 45.1181, 75.7253, -13.9254, 3.5491),
)


def _angle_gap_deg(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


def test_the_ground_track_and_the_sun_are_in_the_runs_earth_fixed_frame(monkeypatch):
    """The ground map and the 3D track turn J2000 into the Earth-fixed
    frame the run uses (ITRF93 with the IERS files: precession, nutation
    and the Earth rotation angle), and take the Sun in J2000. Turning by
    the Earth rotation angle alone about J2000's z put the map up to 21 km
    off in 2030 (audit 2026-12 SIM-12); here 0.12 deg in 2026."""
    import os
    from pathlib import Path

    from spacemissionstudio.engine import earth_orientation

    # this user's files ('earth-orientation --fetch', as CI runs it); conftest hides them from other tests
    real = Path(os.path.expanduser("~")) / ".cache" / "SpaceMissionStudio" / "earth_orientation"
    if not earth_orientation.covering(earth_orientation.installed(real), datetime(2026, 2, 11),
                                      datetime(2026, 2, 11, 12)):
        pytest.skip("the IERS Earth orientation files (earth-orientation --fetch) are not installed")
    monkeypatch.setattr(earth_orientation, "DEFAULT_DIR", real)
    times = np.array([row[0] for row in _SPICE_TRACK])
    frames = scene3d.earth_fixed_frames("2026-02-11T00:00:00", times)
    track = scene3d.ground_track_deg(np.tile([4000.0, 3000.0, 5000.0], (len(times), 1)), frames.dcm_FN)
    sun = scene3d.ground_track_deg(frames.sun_direction_N, frames.dcm_FN)
    for k, (_t, lat, lon, sun_lat, sun_lon) in enumerate(_SPICE_TRACK):
        assert track[k, 0] == pytest.approx(lat, abs=0.005) and _angle_gap_deg(track[k, 1], lon) < 0.005, k
        assert sun[k, 0] == pytest.approx(sun_lat, abs=0.005) and _angle_gap_deg(sun[k, 1], sun_lon) < 0.005, k


def test_the_earth_fixed_frame_is_the_one_a_run_flies_in():
    """The scene's frame is operations.geometry.earth_dcm (ITRS with the
    IERS files, IAU_EARTH without them, as engine.service chooses), and the
    3D view's rotation angle is the turn of its x axis about N's z."""
    from spacemissionstudio.operations import geometry

    times = np.array([0.0, 600.0, 7200.0])
    frames = scene3d.earth_fixed_frames("2030-01-01T00:00:00", times)
    np.testing.assert_allclose(frames.dcm_FN, geometry.earth_dcm("2030-01-01T00:00:00", times), atol=1e-12)
    np.testing.assert_allclose(np.cos(frames.rotation_rad), frames.dcm_FN[:, 0, 0]
                               / np.hypot(frames.dcm_FN[:, 0, 0], frames.dcm_FN[:, 0, 1]), atol=1e-12)
    np.testing.assert_allclose(np.linalg.norm(frames.sun_direction_N, axis=1), 1.0)


def _driven_run():
    """Template 51 with a short synthetic run: wing-1 turned 0 to 90 deg
    by its drive, wing-2 (two axes) turned to -30 deg and tipped to 20 deg."""
    scenario = api.load(api.template("51_sun_tracking_solar_arrays"))
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 100.0, 11)
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"),
                          np.column_stack([_RADIUS_M + 0 * t, 7.5e3 * t, 0 * t]), units="m"))
    result.add(TimeSeries(f"{name}.solar_array.wing-1.drive_angle", t, ("drive_angle",),
                          np.radians(0.9 * t), units="rad"))
    result.add(TimeSeries(f"{name}.solar_array.wing-2.drive_angle", t, ("drive_angle",),
                          np.radians(-0.3 * t), units="rad"))
    result.add(TimeSeries(f"{name}.solar_array.wing-2.drive_elevation", t, ("drive_elevation",),
                          np.radians(0.2 * t), units="rad"))
    return scenario, result


def test_a_driven_array_s_parts_turn_with_its_recorded_drive():
    """Decision SAD-11: the model parts of the joints that name a driven
    array turn, frame by frame, about the array's deploy direction through
    its hinge by the recorded drive angle, and a two-axis array's also tip
    about its hinge line by the recorded elevation; the other parts do not
    turn. Template 51's joints name both wings. Its two-axis wing hangs
    on a boom, which turns with the first axis and does not tip (decision
    SM-11)."""
    scenario, result = _driven_run()
    scene = scene3d.build_scene(scenario, result, max_frames=11)
    craft = scene.crafts[0]
    one, two, boom = craft.turns
    assert (one["array"], two["array"], boom["array"]) == ("wing-1", "wing-2", "wing-2")
    parts = [{craft.part_names[k] for k in turn["parts"]} for turn in (one, two, boom)]
    for turn, names in zip((one, two), parts[:2], strict=True):
        assert {turn["array"], f"{turn['array']} cells 1a"} <= names
        assert all(name.startswith(turn["array"]) for name in names)
        assert not any("housing" in name or "stand" in name for name in names)  # they stay on the bus
    assert {"wing-1 drive shaft", "wing-1 yoke 1", "wing-1 yoke 2"} <= parts[0]
    assert parts[2] == {"wing-2 drive shaft", "wing-2 boom", "wing-2 boom head", "wing-2 elevation drive"}
    assert not parts[1] & parts[2] and boom["tip_axis"] is None and boom["tip_deg"] is None
    np.testing.assert_allclose(boom["angle_deg"], two["angle_deg"])
    np.testing.assert_allclose(one["origin_km"], [0.0, 0.0, 1.2e-3])
    np.testing.assert_allclose(one["axis"], [0.0, 0.0, 1.0])
    assert one["tip_axis"] is None and one["tip_deg"] is None
    np.testing.assert_allclose(one["angle_deg"], 0.9 * scene.times_s, atol=1e-9)
    np.testing.assert_allclose(two["axis"], [0.0, 0.0, -1.0])
    np.testing.assert_allclose(two["tip_axis"], np.cross([0.0, 0.0, -1.0], [1.0, 0.0, 0.0]))
    np.testing.assert_allclose(two["angle_deg"][-1], -30.0)
    np.testing.assert_allclose(two["tip_deg"][-1], 20.0)
    assert not any("drive" in note for note in scene.notes)


def test_turning_a_driven_array_moves_its_triangles_only():
    """turned_vertices: at the drive's angle, the array's corners turn
    about its hinge and the bus stays; a positive tip turns the tip
    toward the cell side."""
    scenario, result = _driven_run()
    craft = scene3d.build_scene(scenario, result, max_frames=11).crafts[0]
    corners, _normals = scene3d.mesh_normals(craft.vertices_km, craft.triangles)
    turned, _ = scene3d.turned_vertices(craft, 10)
    own = np.repeat(craft.part_of_triangle, 3)
    bus = own == craft.part_names.index("bus")
    np.testing.assert_array_equal(turned[bus], corners[bus])
    wing = own == craft.part_names.index("wing-1")
    hinge = np.array([0.0, 0.0, 1.2e-3])
    quarter = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])  # 90 deg about +z
    np.testing.assert_allclose(turned[wing], (corners[wing] - hinge) @ quarter.T + hinge, atol=1e-12)
    tip = own == craft.part_names.index("wing-2")
    assert np.mean(turned[tip] - corners[tip], axis=0) @ np.array([1.0, 0.0, 0.0]) > 0.0
    boom = own == craft.part_names.index("wing-2 boom")  # turned by -30 deg about -z, not tipped
    c, s = np.cos(np.radians(30.0)), np.sin(np.radians(30.0))
    np.testing.assert_allclose(turned[boom], corners[boom] @ np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]).T,
                               atol=1e-12)


def test_a_two_axis_array_with_its_drive_joint_alone_tips_whole():
    """A joint along the drive's axis that is the array's only one carries
    the wing itself: its parts turn and tip, as before decision SM-11."""
    scenario, result = _driven_run()
    model = scenario.spacecraft[0].model
    model.joints = [joint for joint in model.joints if joint.name == "wing-2 drive"]
    turns = [turn for turn in scene3d.build_scene(scenario, result, max_frames=11).crafts[0].turns
             if turn["array"] == "wing-2"]
    assert len(turns) == 1 and turns[0]["tip_axis"] is not None


def test_a_driven_array_is_found_in_the_model_without_a_joint():
    """Decision SAD-12: with no joint in the model, each driven array's
    parts are those that lie in its panel, and they turn as with the
    joints; the yoke and the drive's shaft stay as built, as they lie
    outside the panel, and the elevation drive in the root of wing-2 turns
    and tips with it; the bus, and a small part at the hinge alone, are no array."""
    scenario, result = _driven_run()
    with_joints = scene3d.build_scene(scenario, result, max_frames=11).crafts[0].turns[:2]
    scenario.spacecraft[0].model.joints = []
    scene = scene3d.build_scene(scenario, result, max_frames=11)
    turns = scene.crafts[0].turns
    names = scene.crafts[0].part_names
    for turn, with_joint in zip(turns, with_joints, strict=True):
        beside = {names[k] for k in set(turn["parts"]) - set(with_joint["parts"])}
        assert beside == ({"wing-2 boom head", "wing-2 elevation drive"} if turn["array"] == "wing-2" else set())
        assert {turn["array"], f"{turn['array']} cells 1a", f"{turn['array']} fold line 1"} <= {
            names[k] for k in turn["parts"]}
    np.testing.assert_allclose(turns[0]["angle_deg"], 0.9 * scene.times_s, atol=1e-9)
    assert not any("drive" in note for note in scene.notes)
    array = scenario.spacecraft[0].solar_arrays[0]
    hinge = np.asarray(array.hinge_position_b)
    bracket = hinge + 0.02 * np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
    assert scene3d.array_parts(array, {4: bracket}) == []


def test_an_array_drive_without_a_part_or_a_recording_is_said_so():
    """A driven array that no joint names and no part of the model shows
    is drawn as built, and an array whose drive angle was not recorded
    keeps its initial angle: both said in a note."""
    scenario, result = _driven_run()
    craft = scenario.spacecraft[0]
    craft.model.joints = [joint for joint in craft.model.joints if joint.solar_array != "wing-2"]
    craft.solar_arrays[1].hinge_position_b = [3.0, 0.0, 0.0]  # [m] away from the wing the model shows
    del result.series[f"{scenario.spacecraft[0].name}.solar_array.wing-1.drive_angle"]
    scene = scene3d.build_scene(scenario, result, max_frames=11)
    (one,) = scene.crafts[0].turns
    np.testing.assert_allclose(one["angle_deg"], 0.0)
    assert any("wing-2" in note and "no part where it is" in note for note in scene.notes)
    assert any("wing-1" in note and "not recorded" in note for note in scene.notes)


def _geostationary_run(central: str = "earth"):
    """Template 03's satellite on a synthetic day of a circular orbit inclined by 20 deg: no attitude."""
    scenario = api.load(api.template("03_geo_station_keeping"))
    scenario.gravity.central_body = central
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 86164.0, 25)  # [s]
    angle, tilt = 2.0 * math.pi * t / t[-1], math.radians(20.0)  # [rad]
    first, second = np.array([1.0, 0.0, 0.0]), np.array([0.0, math.cos(tilt), math.sin(tilt)])
    result = ResultSet(scenario_name=scenario.name)
    radius_m, speed_m_s = 42164.0e3, 3075.0  # [m], [m/s]
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"), radius_m * (
        np.outer(np.cos(angle), first) + np.outer(np.sin(angle), second)), units="m"))
    result.add(TimeSeries(f"{name}.velocity_N", t, ("x", "y", "z"), speed_m_s * (
        np.outer(-np.sin(angle), first) + np.outer(np.cos(angle), second)), units="m/s"))
    return scenario, result, np.cross(first, second)


def test_wings_on_drives_face_the_sun_in_a_run_without_attitude():
    """Decision SAD-13: a run without attitude of a satellite whose model
    has wings on drives is drawn with the Earth side (+z of template 03's
    satellite) down and the drives' axes along the orbit normal, and each
    wing's cells face the Sun as well as a turn about that axis can. The
    note says that this is how it is drawn."""
    scenario, result, normal_N = _geostationary_run()
    scene = scene3d.build_scene(scenario, result)
    craft = scene.crafts[0]
    down = -craft.position_km / np.linalg.norm(craft.position_km, axis=1, keepdims=True)
    np.testing.assert_allclose(np.einsum("nij,nj->ni", craft.dcm_BN, down), np.tile([0.0, 0.0, 1.0], (25, 1)),
                               atol=1e-9)
    np.testing.assert_allclose(craft.dcm_BN @ normal_N, np.tile([0.0, -1.0, 0.0], (25, 1)), atol=1e-6)
    np.testing.assert_allclose(np.linalg.det(craft.dcm_BN), 1.0, atol=1e-9)
    assert [turn["array"] for turn in craft.turns] == ["wing -y", "wing +y"]
    sun_B = np.einsum("nij,nj->ni", craft.dcm_BN, scene.sun_direction_N)
    names = np.array(craft.part_names)
    for turn in craft.turns:
        parts = set(names[turn["parts"]])
        assert f"{turn['array']} drive shaft" in parts and f"{turn['array']} panel 1" in parts
        assert not any("housing" in part or "stand" in part for part in parts)  # they stay on the bus
        cells = [names.tolist().index(part) for part in parts if "cells" in part]
        corners = np.repeat(np.isin(craft.part_of_triangle, cells), 3)
        for frame in (0, 7, 19):
            _positions, turned = scene3d.turned_vertices(craft, frame)
            facing = float(np.max(turned[corners] @ sun_B[frame]))  # [-] the cells' side to the Sun
            best = math.sqrt(1.0 - float(sun_B[frame] @ turn["axis"]) ** 2)  # [-] a turn cannot tip the wing
            assert facing == pytest.approx(best, abs=1e-6) and best > 0.8
    assert any("no attitude" in note and "facing the Earth" in note for note in scene.notes)
    assert not any("was not recorded" in note for note in scene.notes)


def test_a_live_run_without_attitude_draws_its_wings_the_same_way():
    """Frames added one batch at a time give the scene of the whole run,
    and the scene before keeps its own angles (a live view's snapshot)."""
    from spacemissionstudio.gui.live_scene import snapshot

    scenario, result, _normal = _geostationary_run()
    whole = scene3d.build_scene(scenario, result)
    craft = whole.crafts[0]
    scene = scene3d.empty_scene(scenario, [(scenario.spacecraft[0], False)])
    for part in (slice(0, 10), slice(10, 25)):
        before = scene
        scene = scene3d.extend_scene(snapshot(before), whole.times_s[part], craft.position_km[part],
                                     craft.velocity_km_s[part], [None])
    assert len(before.crafts[0].turns[0]["angle_deg"]) == 10
    np.testing.assert_allclose(scene.crafts[0].dcm_BN, craft.dcm_BN)
    for live, turn in zip(scene.crafts[0].turns, craft.turns, strict=True):
        np.testing.assert_allclose(live["angle_deg"], turn["angle_deg"])


def test_the_nominal_attitude_needs_wings_on_drives_and_a_planet():
    """Another satellite without attitude stays along the inertial axes, as
    does one around the Sun; a joint alone or with a hinge line along the
    drive's axis is not a wing on a drive; a state without an orbit plane
    still gives a rotation."""
    scenario, result, _normal = _geostationary_run("sun")
    assert scene3d.build_scene(scenario, result).crafts[0].nominal_axes is None
    sc = scenario.spacecraft[0]
    names = [part.name for part in sc.model.parts]
    assert len(scene3d.nominal_wings(sc, names)[0]) == 2
    sc.model.joints[1].axis_b = list(sc.model.joints[0].axis_b)
    sc.model.joints[3].name = "something else"
    assert scene3d.nominal_wings(sc, names) == ([], None)
    axes = (np.array([0.0, -1.0, 0.0]), np.array([0.0, 0.0, -1.0]))
    for position in ([7000.0, 0.0, 0.0], [0.0, 0.0, 7000.0]):
        dcm = scene3d.nominal_dcm(axes, np.array([position]), np.zeros((1, 3)))[0]
        np.testing.assert_allclose(dcm @ dcm.T, np.eye(3), atol=1e-12)
        assert np.linalg.det(dcm) == pytest.approx(1.0)


def test_the_planets_are_where_the_mean_orbits_put_them():
    """``engine.orrery`` (42 review I42-21): the Earth-Moon barycentre at
    J2000 is 0.983 AU from the Sun at ecliptic longitude 100.4 deg, in the
    ecliptic, and Mars was about 0.42 AU from it at its 2020 opposition."""
    import math
    from datetime import datetime

    from spacemissionstudio.engine import orrery

    earth = orrery.position_km("earth", datetime(2000, 1, 1, 12), [0.0])[0] / orrery.AU_KM
    tilt = math.radians(23.43928)
    ecliptic = [earth[0], math.cos(tilt) * earth[1] + math.sin(tilt) * earth[2],
                -math.sin(tilt) * earth[1] + math.cos(tilt) * earth[2]]
    assert np.linalg.norm(earth) == pytest.approx(0.9833, abs=1e-3)
    assert math.degrees(math.atan2(ecliptic[1], ecliptic[0])) == pytest.approx(100.38, abs=0.1)
    assert abs(ecliptic[2]) < 1e-5
    when = datetime(2020, 10, 13)
    gap = orrery.position_km("mars", when, [0.0])[0] - orrery.position_km("earth", when, [0.0])[0]
    assert np.linalg.norm(gap) / orrery.AU_KM == pytest.approx(0.42, abs=0.01)
    orbit = orrery.orbit_km("venus", when)
    assert np.allclose(orbit[0], orbit[-1])  # closed
    assert orrery.body_position_km("eros", when, [0.0]) is None
    assert not orrery.body_position_km("sun", when, [0.0, 1.0]).any()
