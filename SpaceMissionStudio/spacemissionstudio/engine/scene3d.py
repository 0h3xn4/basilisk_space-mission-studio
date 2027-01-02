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
"""The 3D scene of a run: what the built-in 3D view (``gui.mission_view_widget``)
draws, computed from the run's own results. No new physics: positions and
attitudes are the run's series, sampled on one time grid; everything else
is geometry for display.

* **Frame:** the run's inertial frame N, centred on the central body, in
  kilometres.
* **The central body:** a sphere of its equatorial radius. For Earth it
  turns with the Earth rotation angle (IERS 2010, eq. 5.15, UT1 taken as
  UTC: a visual approximation, about 0.4 degrees from the true Earth-fixed
  frame in 2030 since precession is left out). Ground stations and the
  ground track turn with it. Another body turns as its IAU rotation model
  says (``engine.body_rotation``), and 433 Eros has its installed shape.
* **The Sun:** for Earth-centred runs, the direction from the Astronomical
  Almanac's low-precision solar position (about 0.01 degrees from 1950 to
  2050), used for the lighting; for a run around the Sun, the origin;
  around another body, from the planets' mean orbits (``engine.orrery``,
  within half a degree). A spacecraft is lit by the part of the Sun's
  light that the run's eclipse model lets through.
* **The Moon:** for Earth-centred runs, its position from the Astronomical
  Almanac's low-precision lunar formula (:func:`moon_position_eci`).
* **Spacecraft:** each one's ``position_N``, its attitude ``attitude_sigma_BN``
  when the run recorded one (else drawn aligned with N, or facing the
  body when it has wings on drives, and said so), its
  3D model's parts when it has one (else a 1 m cube) with normals for
  shading (:func:`mesh_normals`), its mounted equipment (fields of view,
  thruster plumes), its full path, its ground track, its altitude and
  speed.
* **Solar array drives** (decision SAD-11): the model parts carried by
  the joints that name a driven solar array turn, frame by frame, about
  the array's deploy direction through its hinge by the run's recorded
  ``drive_angle``; a two-axis array's parts first tip about its hinge
  line by the recorded ``drive_elevation`` (:func:`array_turns`,
  :func:`turned_vertices`). The model shows the array at drive angle 0
  (as ``normal_b``); its flexing is not drawn. Without such a joint, the
  parts that lie where the array is are found by their place
  (:func:`array_parts`, decision SAD-12).
* **Wings on drives in a run without attitude** (decision SAD-13): such a
  run moves the spacecraft as a point, and holds no array. A spacecraft
  whose model has a joint "<wing> drive" and a joint "<wing> hinge" is
  drawn as such a satellite flies (:func:`nominal_wings`): its cells'
  normal at drive angle 0 along the zenith, so its Earth side down, the
  drive's axis along the orbit normal (:func:`nominal_dcm`), and each
  wing turned so that its cells face the Sun as well as one axis can. This
  is a drawing, not a result of the run, and the note says so.
* **Arms and booms** (decision MB-37): each segment where its joints put
  it, frame by frame (``engine.scene_segments``).
* **Ground stations:** each one's line of sight to each spacecraft, frame
  by frame: the spacecraft's elevation above the station's horizon at or
  above the station's ``min_elevation_deg`` (:func:`elevation_deg`).

:func:`build_scene` is Basilisk-free and returns plain arrays, so the view
and the tests use the same numbers. It is :func:`empty_scene` (the body,
the spacecraft's models, the stations) plus :func:`extend_scene` (the
frames and what follows from them); a run shown live
(``engine.live_view``) is built the same way, its frames added as they
come.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np

from ..constants import CENTRAL_BODY_EQUATORIAL_RADIUS_KM
from . import footprint, scene_segments, scene_values
from .attitude import mrp_to_dcm  # scene3d.mrp_to_dcm, as the 3D view calls it
from ..schema.epochs import parse_epoch_utc

#: At most this many frames are kept for playback (spread evenly over the
#: run); the path line keeps up to ``MAX_PATH_POINTS``.
MAX_FRAMES = 1500  # [-]
MAX_PATH_POINTS = 4000  # [-]
ARRAY_MARGIN = 0.1  # [-] of a solar array's smaller side: how far a part may reach out of it (array_parts)
CREASE_DEG = 30.0  # [deg] faces meeting at a sharper angle than this keep a hard edge
_J2000_JD = 2451545.0  # [day] Julian date of J2000.0
_UNIX_EPOCH_JD = 2440587.5  # [day] Julian date of 1970-01-01T00:00:00
_DEFAULT_SIZE_M = 1.0  # [m] edge of the cube drawn for a spacecraft without a 3D model
_EARTH_RADIUS_KM = 6378.14  # [km] the Earth radius of the Almanac's lunar parallax
_DEFAULT_RGB = (176 / 255.0, 184 / 255.0, 196 / 255.0)  # [-] the cube's grey


@dataclass
class Craft:
    """One spacecraft as drawn."""

    name: str
    position_km: np.ndarray  # (n, 3) on the scene's frames
    path_km: np.ndarray  # (m, 3) the whole path, for the orbit line
    dcm_BN: np.ndarray | None  # (n, 3, 3), or None without an attitude
    vertices_km: np.ndarray  # (k, 3) body frame, true size
    triangles: np.ndarray  # (t, 3)
    face_colors: list[str]  # per triangle, "rgb(r,g,b)"
    size_km: float  # the model's largest extent
    notes: list[str] = field(default_factory=list)
    face_rgb: np.ndarray | None = None  # (t, 3) per triangle, 0 to 1
    velocity_km_s: np.ndarray | None = None  # (n, 3) on the scene's frames
    altitude_km: np.ndarray | None = None  # (n,) above the body's ellipsoid (Earth) or sphere
    ground_track_deg: np.ndarray | None = None  # (m, 2) geocentric latitude, longitude of the path's points
    equipment: list[dict] = field(default_factory=list)  # mounted items with a direction (body frame, km)
    part_names: list[str] = field(default_factory=list)  # the 3D model's visible parts, in the mesh's order
    part_of_triangle: np.ndarray | None = None  # (t,) index into part_names per triangle; -1: the cube (no model)
    path_times_s: np.ndarray | None = None  # (m,) [s] the time of each point of path_km and ground_track_deg
    turns: list[dict] = field(default_factory=list)  # driven solar arrays' parts and angles (array_turns)
    segments: list[dict] = field(default_factory=list)  # arms' and booms' segments (scene_segments.segments_of)
    # What the flight software believes (42 review I42-19), on the scene's frames: its attitude (n, 3, 3) [BN]
    # with navigation error, and its Sun heading (n, 3) in the body frame (a coarse sun sensor estimate, else
    # the navigation module's); None without one. A zero row: no Sun heading at that frame.
    believed_dcm_BN: np.ndarray | None = None
    # A run without attitude of a satellite with wings on drives (decision SAD-13): the body axes that are drawn
    # along the orbit normal and along the zenith (nominal_wings); None for any other spacecraft.
    nominal_axes: tuple[np.ndarray, np.ndarray] | None = None
    # (n,) [-] the part of the Sun's light that reaches it: 1 in full light, 0 in the umbra, as the run's eclipse
    # model has it (42 review I42-45); None in a run without the Sun. The spacecraft is lit by it.
    sunlight: np.ndarray | None = None
    estimated_sun_B: np.ndarray | None = None
    # (n, 3) [rad/s] the rate of B relative to N, in B; None in a run that did not record it
    omega_BN_B_rad_s: np.ndarray | None = None
    # (3, 3) [EN] of the frame E its orbit elements are given in, about the central body's equator at the epoch
    # (engine.body_frames), and what the 3D View calls E; None and "" for elements in EME2000.
    element_dcm_EN: np.ndarray | None = None
    element_frame: str = ""
    looks: list = field(default_factory=list)  # engine.footprint.GroundLook: what looks at the ground
    # For the card of values (engine.scene_values): what the scenario says about it, and the rows of the results
    value_hints: dict = field(default_factory=dict)
    value_rows: list = field(default_factory=list)
    live_rows: Callable[[dict], list] | None = None  # the rows of a live run's readings (scene_values.live_rows)


@dataclass
class Scene:
    """Everything the 3D view draws, on ``times_s`` (seconds from the epoch)."""

    epoch_utc: str
    times_s: np.ndarray  # (n,)
    body: str
    body_radius_km: float
    body_rotation_rad: np.ndarray | None  # (n,) angle of the body-fixed frame's x axis about N's z, or None
    crafts: list[Craft]
    stations: list[tuple[str, np.ndarray]]  # name, body-fixed position [km]
    sun_direction_N: np.ndarray | None  # (n, 3) unit vectors, or None
    extent_km: float  # half-width of a box holding the body and every path
    notes: list[str] = field(default_factory=list)
    moon_position_km: np.ndarray | None = None  # (n, 3) Earth-centred runs only
    station_min_elevation_deg: list[float] = field(default_factory=list)  # [deg] per station
    station_visible: np.ndarray | None = None  # (stations, crafts, n) line of sight
    station_up: list[np.ndarray] = field(default_factory=list)  # [-] each station's local vertical, body-fixed
    flattening: float = 0.0  # [-] of the central body's ellipsoid
    # (n, 3, 3) [FN] of the Earth-fixed frame the run flies in (earth_fixed_frames), or None: the ground
    # track, the stations' line of sight and the map's subpoints use it (audit 2026-12 SIM-12)
    body_dcm_FN: np.ndarray | None = None
    # (n, 3, 3) [PN] of another central body's IAU frame (engine.body_rotation), or None: how it is drawn turned.
    body_dcm_PN: np.ndarray | None = None
    # A small body's own shape in that frame, (k, 3) [km] and (t, 3), or None (a sphere, else an ellipsoid)
    body_shape: tuple[np.ndarray, np.ndarray] | None = None
    # The Sun-centred camera (42 review I42-21, engine.orrery), for a finished run: where the central body is
    # about the Sun [km] (n, 3), each planet's position (n, 3) and orbit (m, 3) [km], EME2000, and the half-width
    # [km] that shows them; None for a live run or a body the view does not place.
    body_helio_km: np.ndarray | None = None
    planets_km: dict = field(default_factory=dict)
    planet_orbits_km: dict = field(default_factory=dict)
    orrery_extent_km: float = 0.0
    mu_km3_s2: float = 0.0  # [km^3/s^2] the central body's GM as the run has it, for the orbit's elements; 0: not known
    live: bool = False  # the scene of a run that goes on, from its live samples (they have no body rate)


def julian_date(epoch: datetime, seconds: np.ndarray) -> np.ndarray:
    """Julian dates (UTC) of ``seconds`` after ``epoch`` (naive UTC)."""
    base = (epoch - datetime(1970, 1, 1)).total_seconds() / 86400.0 + _UNIX_EPOCH_JD
    return base + np.asarray(seconds, dtype=float) / 86400.0


def earth_rotation_angle(jd_ut1: np.ndarray) -> np.ndarray:
    """Earth rotation angle [rad], IERS Conventions 2010 eq. (5.15)."""
    du = np.asarray(jd_ut1, dtype=float) - _J2000_JD
    turns = 0.7790572732640 + 1.00273781191135448 * du
    return 2.0 * np.pi * np.mod(turns, 1.0)


def sun_direction_eci(jd: np.ndarray) -> np.ndarray:
    """Unit vectors to the Sun from the Earth in the J2000 frame: the
    Astronomical Almanac's low-precision formula, about 0.01 degrees from
    1950 to 2050, which is in the mean equator and equinox of the date,
    turned back by the precession since 2000 (0.37 degrees in 2026)."""
    n = np.asarray(jd, dtype=float) - _J2000_JD
    mean_longitude = np.radians(280.460 + 0.9856474 * n)
    anomaly = np.radians(357.528 + 0.9856003 * n)
    ecliptic_longitude = mean_longitude + np.radians(1.915) * np.sin(anomaly) + np.radians(0.020) * np.sin(
        2.0 * anomaly)
    obliquity = np.radians(23.439 - 0.0000004 * n)
    of_date = np.column_stack([np.cos(ecliptic_longitude), np.cos(obliquity) * np.sin(ecliptic_longitude),
                               np.sin(obliquity) * np.sin(ecliptic_longitude)])
    import erfa

    precession = erfa.pmat06(_J2000_JD, n)  # (n, 3, 3) [-] J2000 to the mean equator and equinox of the date
    return np.einsum("nji,nj->ni", precession, of_date)


@dataclass
class EarthFixedFrames:
    """The Earth's orientation and the Sun at a run's times."""

    dcm_FN: np.ndarray  # (n, 3, 3) [-] J2000 (N) to the Earth-fixed frame the run uses
    rotation_rad: np.ndarray  # (n,) [rad] the turn of that frame's x axis about N's z (the 3D view's globe)
    sun_direction_N: np.ndarray  # (n, 3) [-] unit vectors from the Earth to the Sun, J2000


def earth_fixed_frames(epoch_utc: str, times_s: np.ndarray) -> EarthFixedFrames:
    """The Earth-fixed frame a run flies in, at ``times_s`` [s] past
    ``epoch_utc``: ITRF93's rotation (ERFA IAU 2006/2000A, UT1 as UTC) when
    the IERS Earth orientation files cover the run, IAU_EARTH otherwise, as
    engine.service chooses (``operations.geometry.earth_dcm``); and the Sun
    in J2000 from ERFA (``operations.geometry.erfa_sun``).

    The map used to turn J2000 by the Earth rotation angle alone about
    J2000's z, which leaves out precession and nutation since 2000, and a
    Sun of date: up to 21 km off on the ground in 2030 (audit 2026-12
    SIM-12). Now within 30 m of the run's ITRF93 (0.4 km of UT1 - UTC at
    most), or of its IAU_EARTH."""
    from ..operations import geometry

    times_s = np.asarray(times_s, dtype=float)
    if not len(times_s):
        return EarthFixedFrames(np.zeros((0, 3, 3)), np.zeros(0), np.zeros((0, 3)))
    dcm = np.asarray(geometry.earth_dcm(epoch_utc, times_s), dtype=float).reshape(-1, 3, 3)
    sun = np.asarray(geometry.erfa_sun(epoch_utc, times_s), dtype=float)
    return EarthFixedFrames(dcm, np.arctan2(dcm[:, 0, 1], dcm[:, 0, 0]),
                            sun / np.linalg.norm(sun, axis=1, keepdims=True))


def to_body_fixed(vectors: np.ndarray, rotation) -> np.ndarray:
    """Each of ``vectors`` (n, 3, frame N) in the body-fixed frame:
    ``rotation`` is either the frame's DCMs ``[FN]`` (n, 3, 3) or its
    angles about N's z (n,) [rad]."""
    vectors = np.asarray(vectors, dtype=float)
    rotation = np.asarray(rotation, dtype=float)
    if rotation.ndim == 3:
        return np.einsum("nij,nj->ni", rotation, vectors)
    return rotate_z(vectors, -rotation)


def to_inertial(vectors: np.ndarray, rotation) -> np.ndarray:
    """The inverse of :func:`to_body_fixed`: body-fixed ``vectors`` (n, 3) in N."""
    vectors = np.asarray(vectors, dtype=float)
    rotation = np.asarray(rotation, dtype=float)
    if rotation.ndim == 3:
        return np.einsum("nji,nj->ni", rotation, vectors)
    return rotate_z(vectors, rotation)


def moon_ecliptic(jd: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The Moon's geocentric ecliptic longitude [deg], latitude [deg] and
    distance [km], mean equinox of date: the Astronomical Almanac's
    low-precision formula (section D), about 0.3 degrees in longitude,
    0.2 degrees in latitude and 0.003 degrees in horizontal parallax
    (about 0.3 % of the distance) from 1950 to 2050."""
    t = (np.asarray(jd, dtype=float) - _J2000_JD) / 36525.0
    d = np.radians
    longitude = (218.32 + 481267.881 * t + 6.29 * np.sin(d(135.0 + 477198.87 * t))
                 - 1.27 * np.sin(d(259.3 - 413335.36 * t)) + 0.66 * np.sin(d(235.7 + 890534.22 * t))
                 + 0.21 * np.sin(d(269.9 + 954397.74 * t)) - 0.19 * np.sin(d(357.5 + 35999.05 * t))
                 - 0.11 * np.sin(d(186.5 + 966404.03 * t)))
    latitude = (5.13 * np.sin(d(93.3 + 483202.02 * t)) + 0.28 * np.sin(d(228.2 + 960400.89 * t))
                - 0.28 * np.sin(d(318.3 + 6003.15 * t)) - 0.17 * np.sin(d(217.6 - 407332.21 * t)))
    parallax = (0.9508 + 0.0518 * np.cos(d(135.0 + 477198.87 * t)) + 0.0095 * np.cos(d(259.3 - 413335.36 * t))
                + 0.0078 * np.cos(d(235.7 + 890534.22 * t)) + 0.0028 * np.cos(d(269.9 + 954397.74 * t)))
    return np.mod(longitude, 360.0), latitude, _EARTH_RADIUS_KM / np.sin(d(parallax))


def moon_position_eci(jd: np.ndarray) -> np.ndarray:
    """The Moon's position [km] from the Earth's centre, equatorial
    (equator and equinox of date, within the formula's accuracy of J2000
    for display): :func:`moon_ecliptic` turned by the mean obliquity."""
    longitude, latitude, distance = moon_ecliptic(jd)
    lam, beta = np.radians(longitude), np.radians(latitude)
    obliquity = np.radians(23.439 - 0.0000004 * (np.asarray(jd, dtype=float) - _J2000_JD))
    x = np.cos(beta) * np.cos(lam)
    y = np.cos(obliquity) * np.cos(beta) * np.sin(lam) - np.sin(obliquity) * np.sin(beta)
    z = np.sin(obliquity) * np.cos(beta) * np.sin(lam) + np.cos(obliquity) * np.sin(beta)
    return distance[:, None] * np.column_stack([x, y, z])


def rotate_z(vectors: np.ndarray, angle_rad: np.ndarray) -> np.ndarray:
    """Each of ``vectors`` (n, 3) turned by its ``angle_rad`` (n,) about z
    (a body-fixed vector to N, for the body's rotation angle)."""
    vectors = np.asarray(vectors, dtype=float)
    c, s = np.cos(angle_rad), np.sin(angle_rad)
    return np.column_stack([c * vectors[:, 0] - s * vectors[:, 1], s * vectors[:, 0] + c * vectors[:, 1],
                            vectors[:, 2]])


def mesh_normals(vertices: np.ndarray, triangles: np.ndarray,
                 crease_deg: float = CREASE_DEG) -> tuple[np.ndarray, np.ndarray]:
    """Per-corner ``(positions, normals)``, each (3 t, 3), of a triangle
    mesh, for shading: a corner's normal is the area-weighted mean of the
    normals of the faces at its vertex that meet its own face at less
    than ``crease_deg`` (smooth across a curved surface, a hard edge where
    a box turns a corner). A face without area gets its neighbours' or
    the +z normal."""
    vertices = np.asarray(vertices, dtype=float)
    triangles = np.asarray(triangles, dtype=int).reshape(-1, 3)
    corners = vertices[triangles]  # (t, 3, 3)
    weighted = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])  # twice the area
    area = np.linalg.norm(weighted, axis=1)
    unit = np.divide(weighted, area[:, None], out=np.zeros_like(weighted), where=area[:, None] > 0.0)
    cos_crease = math.cos(math.radians(crease_deg))
    faces_at: dict[int, list[int]] = {}
    for face, corner_vertices in enumerate(triangles):
        for vertex in corner_vertices:
            faces_at.setdefault(int(vertex), []).append(face)
    normals = np.zeros((len(triangles), 3, 3))
    for face, corner_vertices in enumerate(triangles):
        for corner, vertex in enumerate(corner_vertices):
            around = np.array(faces_at[int(vertex)])
            keep = around[unit[around] @ unit[face] >= cos_crease] if area[face] > 0.0 else around
            total = weighted[keep].sum(axis=0)
            length = np.linalg.norm(total)
            normals[face, corner] = total / length if length > 0.0 else (0.0, 0.0, 1.0)
    return corners.reshape(-1, 3), normals.reshape(-1, 3)


def ground_track_deg(position_km: np.ndarray, rotation_rad: np.ndarray) -> np.ndarray:
    """Geocentric latitude and longitude [deg] (n, 2), longitude in
    [-180, 180), of the points under ``position_km`` (n, 3, frame N) on a
    body whose orientation ``rotation_rad`` is its DCMs ``[FN]`` (n, 3, 3)
    or its angles about N's z (n,) [rad] (:func:`to_body_fixed`)."""
    fixed = to_body_fixed(position_km, rotation_rad)
    latitude = np.degrees(np.arctan2(fixed[:, 2], np.hypot(fixed[:, 0], fixed[:, 1])))
    longitude = np.mod(np.degrees(np.arctan2(fixed[:, 1], fixed[:, 0])) + 180.0, 360.0) - 180.0
    return np.column_stack([latitude, longitude])


def geodetic_up(latitude_deg: float, longitude_deg: float) -> np.ndarray:
    """The unit normal of the ellipsoid (the local vertical) at a geodetic
    latitude and longitude, body-fixed."""
    lat, lon = math.radians(latitude_deg), math.radians(longitude_deg)
    return np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)])


def elevation_deg(station_km: np.ndarray, up: np.ndarray, rotation_rad: np.ndarray,
                  position_km: np.ndarray) -> np.ndarray:
    """Elevation [deg] (n,) of ``position_km`` (n, 3, frame N) above the
    horizon of a station at body-fixed ``station_km`` with local vertical
    ``up``, the body's orientation ``rotation_rad`` its DCMs ``[FN]``
    (n, 3, 3) or its angles about N's z (n,) [rad]."""
    count = len(position_km)
    site = to_inertial(np.tile(station_km, (count, 1)), rotation_rad)
    vertical = to_inertial(np.tile(up, (count, 1)), rotation_rad)
    line = np.asarray(position_km, dtype=float) - site
    distance = np.linalg.norm(line, axis=1)
    sine = np.divide(np.einsum("ij,ij->i", line, vertical), distance, out=np.zeros(count), where=distance > 0.0)
    return np.degrees(np.arcsin(np.clip(sine, -1.0, 1.0)))


def altitude_km(position_km: np.ndarray, equatorial_radius_km: float, flattening: float = 0.0) -> np.ndarray:
    """Height [km] (n,) of ``position_km`` (n, 3) above an ellipsoid of
    revolution about z (a sphere when ``flattening`` is 0); the frame's
    turn about z does not matter. Bowring's iteration, three steps
    (millimetres for orbits)."""
    position_km = np.asarray(position_km, dtype=float)
    a = float(equatorial_radius_km)
    e2 = flattening * (2.0 - flattening)
    p = np.hypot(position_km[:, 0], position_km[:, 1])
    z = position_km[:, 2]
    if e2 == 0.0:
        return np.hypot(p, z) - a
    latitude = np.arctan2(z, p * (1.0 - e2))
    for _ in range(3):
        n = a / np.sqrt(1.0 - e2 * np.sin(latitude) ** 2)
        height = np.where(np.abs(latitude) < np.pi / 4, p / np.cos(latitude) - n,
                          z / np.sin(np.where(latitude == 0.0, 1.0, latitude)) - n * (1.0 - e2))
        latitude = np.arctan2(z, p * (1.0 - e2 * n / (n + height)))
    n = a / np.sqrt(1.0 - e2 * np.sin(latitude) ** 2)
    return np.where(np.abs(latitude) < np.pi / 4, p / np.cos(latitude) - n,
                    z / np.sin(np.where(latitude == 0.0, 1.0, latitude)) - n * (1.0 - e2))


def _sample(series, times_s: np.ndarray) -> np.ndarray:
    """``series`` (a TimeSeries) at ``times_s``, linearly between samples."""
    return np.column_stack([np.interp(times_s, series.time_s, series.data[:, column])
                            for column in range(series.data.shape[1])])


def _attitude(series, times_s: np.ndarray) -> np.ndarray:
    """DCMs at ``times_s``: the nearest recorded attitude (an MRP switching
    to its shadow set cannot be interpolated component-wise)."""
    index = np.clip(np.searchsorted(series.time_s, times_s), 0, len(series.time_s) - 1)
    earlier = np.clip(index - 1, 0, len(series.time_s) - 1)
    nearer = np.where(np.abs(series.time_s[earlier] - times_s) < np.abs(series.time_s[index] - times_s),
                      earlier, index)
    return mrp_to_dcm(series.data[nearer, :3])


def _rgb(color) -> str:
    red, green, blue = (int(round(255 * max(0.0, min(1.0, c)))) for c in color[:3])
    return f"rgb({red},{green},{blue})"


def _rgb_floats(colors: list[str]) -> np.ndarray:
    """``"rgb(r,g,b)"`` strings as (t, 3) floats from 0 to 1."""
    if not colors:
        return np.zeros((0, 3))
    return np.array([[int(v) / 255.0 for v in c[c.index("(") + 1:c.index(")")].split(",")] for c in colors])


def _cube(size_m: float):
    h = size_m / 2.0
    vertices = np.array([[x, y, z] for x in (-h, h) for y in (-h, h) for z in (-h, h)])
    return vertices, scene_segments.BOX_TRIANGLES.copy()


def spacecraft_mesh(sc, base_dir=None) -> tuple[np.ndarray, np.ndarray, list[str], list[str]]:
    """Body-frame vertices [m], triangles, a colour per triangle and notes:
    the visible parts of the spacecraft's 3D model, or a 1 m cube."""
    return spacecraft_mesh_parts(sc, base_dir)[:4]


def spacecraft_mesh_parts(sc, base_dir=None) -> tuple[np.ndarray, np.ndarray, list[str], list[str], list[str],
                                                      np.ndarray]:
    """:func:`spacecraft_mesh` and which part each triangle belongs to
    (display data, for colouring a part by its thermal node's temperature):
    the visible parts' names and, per triangle, its part's index in them
    (-1 for every triangle of the cube drawn without a model)."""
    notes: list[str] = []
    model = getattr(sc, "model", None)
    if model is not None:
        try:
            from ..model3d.model import derive

            derived = derive(model, base_dir)
        except Exception as exc:  # noqa: BLE001 -- a model that cannot be built is drawn as a cube, with the reason
            notes.append(f"{sc.name}: its 3D model could not be built ({exc}); drawn as a 1 m cube")
        else:
            vertices, triangles, colors, names, owner = [], [], [], [], []
            offset = 0
            for part in derived.parts:
                if part.mesh is None or not part.visible or not len(part.mesh.triangles):
                    continue
                vertices.append(part.mesh.vertices)
                triangles.append(part.mesh.triangles + offset)
                colors += [_rgb(part.color)] * len(part.mesh.triangles)
                owner += [len(names)] * len(part.mesh.triangles)
                names.append(part.name)
                offset += len(part.mesh.vertices)
            if vertices:
                return np.vstack(vertices), np.vstack(triangles), colors, notes, names, np.array(owner, dtype=int)
            notes.append(f"{sc.name}: its 3D model has no visible part; drawn as a 1 m cube")
    vertices, triangles = _cube(_DEFAULT_SIZE_M)
    return vertices, triangles, [_rgb(_DEFAULT_RGB)] * len(triangles), notes, [], np.full(len(triangles), -1)


def _unit(vector) -> np.ndarray:
    vector = np.asarray(vector, dtype=float)
    return vector / np.linalg.norm(vector)


def _array_axes(array) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The unit deploy direction, hinge line (deploy direction x cell
    normal) and cell normal of ``array``, in the body frame."""
    e = _unit(array.deploy_direction_b)
    n = np.asarray(array.normal_b, dtype=float)
    n = _unit(n - e * float(e @ n))
    return e, np.cross(e, n), n


def array_parts(array, corners_m: dict[int, np.ndarray]) -> list[int]:
    """The parts (keys of ``corners_m``, each with its corners (n, 3) [m]
    in the body frame) that are ``array`` by their place: every corner
    lies in the array's panel, from its hinge to its tip and over its
    width, with :data:`ARRAY_MARGIN` of its size to spare and as much out
    of its plane. Empty unless they cover half the panel's length and
    width, so that a bracket at the hinge is not taken for the array."""
    axes = np.column_stack(_array_axes(array))
    margin = ARRAY_MARGIN * min(array.span_m, array.width_m)  # [m]
    low = np.array([-margin, -0.5 * array.width_m - margin, -margin])
    high = np.array([array.span_m + margin, 0.5 * array.width_m + margin, margin])
    hinge = np.asarray(array.hinge_position_b, dtype=float)
    inside = {k: placed for k, corners in corners_m.items() if len(corners)
              for placed in [(corners - hinge) @ axes] if np.all((placed >= low) & (placed <= high))}
    if not inside:
        return []
    covered = np.ptp(np.concatenate(list(inside.values())), axis=0)
    return sorted(inside) if covered[0] >= 0.5 * array.span_m and covered[1] >= 0.5 * array.width_m else []


def _on_drive_axis(joint, array) -> bool:
    """Whether ``joint`` turns about ``array``'s deploy direction, its drive's axis."""
    return abs(float(_unit(joint.axis_b) @ _unit(array.deploy_direction_b))) > 0.999  # [-] within 2.6 deg


def array_turns(sc, part_names: list[str], corners_m: dict[int, np.ndarray]) -> tuple[list[dict], list[str]]:
    """The driven solar arrays of ``sc`` whose parts turn in the view
    (decision SAD-11), and notes. Each: ``array`` (its name), ``parts``
    (indices into ``part_names``: the visible parts the joints naming it
    carry; without such a joint, those of :func:`array_parts` in
    ``corners_m`` that no other array's joint carries), ``origin_km`` (its hinge), ``axis`` (its deploy direction, the
    drive's axis), ``tip_axis`` (a two-axis drive's hinge line, deploy
    direction x cell normal, else None), ``initial_deg`` and
    ``initial_tip_deg`` (the drive's start), and ``angle_deg`` and
    ``tip_deg`` (per frame, from :func:`build_scene`; None until then).
    A two-axis array has a second entry, without a tip, for the parts that
    only a joint along the drive's axis carries (its shaft, the boom), when
    another joint carries the wing (decision SM-11). A driven array without a part in the model is drawn as built, with a
    note."""
    model = getattr(sc, "model", None)
    if model is None or not part_names:
        return [], []
    index = {name: k for k, name in enumerate(part_names)}
    turns, notes = [], []
    named: dict[str, set[int]] = {}  # the parts of each array that a joint names
    on_hinge: dict[str, set[int]] = {}  # those of them that a joint off the drive's axis carries
    arrays = {array.name: array for array in getattr(sc, "solar_arrays", None) or []}
    for joint in getattr(model, "joints", None) or []:
        if joint.solar_array:
            carried = {index[name] for name in model.joint_parts(joint) if name in index}
            named.setdefault(joint.solar_array, set()).update(carried)
            if joint.solar_array in arrays and not _on_drive_axis(joint, arrays[joint.solar_array]):
                on_hinge.setdefault(joint.solar_array, set()).update(carried)
    taken = set().union(*named.values())
    for array in getattr(sc, "solar_arrays", None) or []:
        if not array.has_drive:
            continue
        parts = sorted(named.get(array.name, ()))
        if not parts:
            parts = array_parts(array, {k: corners for k, corners in corners_m.items() if k not in taken})
            taken.update(parts)
        if not parts:
            notes.append(f"{sc.name}: solar array {array.name} turns with its drive, but the 3D model has no part "
                         "where it is, and no joint names it: the model is drawn as built")
            continue
        e, hinge_line, _n = _array_axes(array)
        two_axis = array.drive == "sun_tracking_two_axis"
        turn = {"array": array.name, "origin_km": np.asarray(array.hinge_position_b, dtype=float) / 1000.0, "axis": e,
                "tip_axis": None, "initial_deg": float(array.drive_initial_angle_deg), "initial_tip_deg": 0.0,
                "angle_deg": None, "tip_deg": None}
        tipped = sorted(on_hinge.get(array.name, ())) or parts
        if two_axis:
            turns.append({**turn, "parts": tipped, "tip_axis": hinge_line,
                          "initial_tip_deg": float(array.drive_initial_elevation_deg)})
            parts = sorted(set(parts) - set(tipped))  # the drive's own: they turn and do not tip
        if parts:
            turns.append({**turn, "parts": parts})
    return turns, notes


def nominal_wings(sc, part_names: list[str]) -> tuple[list[dict], tuple[np.ndarray, np.ndarray] | None]:
    """The wings on drives of ``sc`` in a run without attitude (decision
    SAD-13): the turns (as :func:`array_turns`) of each pair of joints
    "<wing> drive" and "<wing> hinge" of its model, and the first pair's
    drive axis and cell normal, unit vectors in the body frame. The cells'
    normal at angle 0 is the hinge line x the drive's axis. ``([], None)``
    without such a pair. A spacecraft with solar arrays of its own has
    their recorded angles instead (:func:`array_turns`)."""
    model = getattr(sc, "model", None)
    index = {name: k for k, name in enumerate(part_names)}
    if model is None:
        return [], None
    joints = {joint.name: joint for joint in getattr(model, "joints", None) or []}
    turns, axes = [], None
    for name, drive in joints.items():
        wing = name.removesuffix(" drive")
        hinge = joints.get(f"{wing} hinge")
        if wing == name or hinge is None:
            continue
        e, line = _unit(drive.axis_b), _unit(hinge.axis_b)
        carried = set(model.joint_parts(drive))
        parts = sorted(index[part] for part in carried if part in index)
        if not parts or abs(float(e @ line)) > 0.001 or not set(model.joint_parts(hinge)) <= carried:
            continue  # another mechanism that has such a name
        normal = np.cross(line, e)
        axes = axes or (e, normal)
        turns.append({"array": wing, "parts": parts, "origin_km": np.asarray(drive.origin_b_m, dtype=float) / 1000.0,
                      "axis": e, "tip_axis": None, "initial_deg": 0.0, "initial_tip_deg": 0.0, "angle_deg": None,
                      "tip_deg": None, "normal": normal})
    return turns, axes


def nominal_dcm(axes: tuple[np.ndarray, np.ndarray], position: np.ndarray, velocity: np.ndarray) -> np.ndarray:
    """``[BN]`` (n, 3, 3) of a body whose second axis of ``axes`` points to
    the zenith and whose first one lies along the orbit normal, on states
    (n, 3) of any one unit each."""
    zenith = position / np.linalg.norm(position, axis=1, keepdims=True)
    normal = np.cross(position, velocity)
    size = np.linalg.norm(normal, axis=1, keepdims=True)
    # A state without an orbit plane (at rest, or straight up): any direction across the zenith.
    aside = np.cross(zenith, np.where(np.abs(zenith[:, 2:]) < 0.9, [[0.0, 0.0, 1.0]], [[1.0, 0.0, 0.0]]))
    plane = size > 1.0e-9 * np.linalg.norm(position, axis=1, keepdims=True)
    normal = np.where(plane, normal / np.where(size > 0.0, size, 1.0),
                      aside / np.linalg.norm(aside, axis=1, keepdims=True))
    e, up = axes
    along = np.cross(normal, zenith)
    return (np.einsum("i,nj->nij", e, normal) + np.einsum("i,nj->nij", up, zenith)
            + np.einsum("i,nj->nij", np.cross(e, up), along))


def _nominal_frames(craft: Craft, axes: tuple[np.ndarray, np.ndarray], position: np.ndarray, velocity: np.ndarray,
                    sun_N: np.ndarray | None) -> np.ndarray:
    """``craft`` (``axes``: its :attr:`Craft.nominal_axes`) on more frames: its DCMs,
    and its wings' angles [deg] added (the turns are new ones: a live
    scene's copy keeps its own). Without a Sun direction the wings stay."""
    dcm = nominal_dcm(axes, position, velocity)
    turns = []
    for turn in craft.turns:
        angle = np.full(len(dcm), turn["initial_deg"])
        if sun_N is not None and len(sun_N) == len(dcm):
            sun = np.einsum("nij,nj->ni", dcm, sun_N)
            angle = np.degrees(np.arctan2(sun @ np.cross(turn["axis"], turn["normal"]), sun @ turn["normal"]))
        before = np.zeros(0) if turn["angle_deg"] is None else turn["angle_deg"]
        turns.append({**turn, "angle_deg": np.concatenate([before, angle])})
    craft.turns = turns
    return dcm


def _recorded_turns(craft: Craft, result, times_s: np.ndarray) -> list[str]:
    """Each of ``craft``'s array turns given its recorded drive angle (and
    elevation) [deg] on ``times_s``, unwrapped before it is interpolated;
    an angle not recorded keeps the drive's start, said in a note."""
    notes = []
    for turn in craft.turns if craft.nominal_axes is None else ():
        prefix = f"{craft.name}.solar_array.{turn['array']}"
        for key, series_name, initial in (("angle_deg", "drive_angle", "initial_deg"),
                                          ("tip_deg", "drive_elevation", "initial_tip_deg")):
            if key == "tip_deg" and turn["tip_axis"] is None:
                continue
            series = result.series.get(f"{prefix}.{series_name}")
            if series is None or not len(series.time_s):
                turn[key] = np.full(len(times_s), turn[initial])
                notes.append(f"{craft.name}: solar array {turn['array']}'s {series_name.replace('_', ' ')} was not "
                             "recorded: drawn at its start")
                continue
            angle = np.unwrap(np.asarray(series.data, dtype=float).reshape(-1))
            turn[key] = np.degrees(np.interp(times_s, np.asarray(series.time_s, dtype=float), angle))
    return notes


def _axis_turn(axis, angle_deg: float) -> np.ndarray:
    """The rotation by ``angle_deg`` about the unit ``axis`` (right hand)."""
    angle = math.radians(angle_deg)
    cross = np.array([[0.0, -axis[2], axis[1]], [axis[2], 0.0, -axis[0]], [-axis[1], axis[0], 0.0]])
    return np.eye(3) + math.sin(angle) * cross + (1.0 - math.cos(angle)) * (cross @ cross)


def turned_vertices(craft: Craft, frame: int) -> tuple[np.ndarray, np.ndarray]:
    """Per-corner ``(positions, normals)`` (as :func:`mesh_normals`) of
    ``craft`` at ``frame``, its driven arrays turned (:func:`array_turns`)
    and its arms and booms moved (:func:`scene_segments.segments_of`):
    what the page draws (``MV.turnArrays``), for the tests."""
    positions, normals = mesh_normals(craft.vertices_km, craft.triangles)
    owner = np.repeat(np.asarray(craft.part_of_triangle, dtype=int), 3)
    for turn in craft.turns:
        angle = turn["initial_deg"] if turn["angle_deg"] is None else float(turn["angle_deg"][frame])
        rotation = _axis_turn(turn["axis"], angle)
        if turn["tip_axis"] is not None:
            tip = turn["initial_tip_deg"] if turn["tip_deg"] is None else float(turn["tip_deg"][frame])
            rotation = rotation @ _axis_turn(turn["tip_axis"], tip)
        moved = np.isin(owner, turn["parts"])
        origin = turn["origin_km"]
        positions[moved] = (positions[moved] - origin) @ rotation.T + origin
        normals[moved] = normals[moved] @ rotation.T
    for segment in craft.segments:
        poses = scene_segments.poses_of(segment)
        pose = poses[min(frame, len(poses) - 1)]
        rotation = pose[:9].reshape(3, 3)
        moved = np.isin(owner, segment["parts"])
        positions[moved] = positions[moved] @ rotation.T + pose[9:]
        normals[moved] = normals[moved] @ rotation.T
    return positions, normals


def equipment(sc) -> list[dict]:
    """The mounted items of ``sc`` that point somewhere (``model3d.equipment``):
    name, kind, position [km] and unit boresight in the body frame, the
    full field-of-view angle [deg] (or None) and the plume half-angle
    [deg] (or None). An item without a position sits at point B."""
    try:
        from ..model3d.equipment import mounted_items

        items = mounted_items(sc)
    except Exception:  # noqa: BLE001 -- equipment that cannot be placed is not drawn; the run is not affected
        return []
    found = []
    for item in items:
        if item.boresight_b is None:
            continue
        boresight = np.asarray(item.boresight_b, dtype=float)
        if not np.all(np.isfinite(boresight)) or np.linalg.norm(boresight) == 0.0:
            continue
        position = np.zeros(3) if item.position_b_m is None else np.asarray(item.position_b_m, dtype=float)
        found.append({"name": item.name, "kind": item.kind, "position_km": position / 1000.0,
                      "boresight": boresight / np.linalg.norm(boresight),
                      "fov_deg": None if item.field_of_view_deg is None else float(item.field_of_view_deg),
                      "plume_half_deg": None if item.plume_half_angle_deg is None
                      else float(item.plume_half_angle_deg)})
    return found


def _naive_epoch(epoch_utc: str) -> datetime:
    epoch = parse_epoch_utc(epoch_utc)
    return epoch.replace(tzinfo=None) if epoch.tzinfo else epoch


def _small_body_shape(central: str) -> tuple[np.ndarray, np.ndarray] | None:
    """The installed shape of the small body ``central`` (:attr:`Scene.body_shape`), else None."""
    from . import small_bodies

    body = small_bodies.body(central)
    path = None if body is None else small_bodies.shape_path(body)
    return None if path is None else _shape(path)


@functools.lru_cache(maxsize=2)
def _shape(path) -> tuple[np.ndarray, np.ndarray]:
    from . import polyhedron

    shape = polyhedron.load(path)
    return shape.vertices / 1000.0, shape.facets  # [km]


def _body_frames(central: str, epoch_utc: str, times_s: np.ndarray):
    """The central body's Earth-fixed frames (:class:`EarthFixedFrames`,
    Earth only, else None) and the Moon's position [km] (Earth-centred runs
    only, else None) at ``times_s``."""
    if central != "earth":
        return None, None
    jd = julian_date(parse_epoch_utc(epoch_utc), times_s)
    return earth_fixed_frames(epoch_utc, times_s), moon_position_eci(jd)


def element_axes(sc, central: str, epoch_utc: str) -> tuple[np.ndarray | None, str]:
    """``[EN]`` (3, 3) and the short name of the frame E that ``sc``'s orbit
    elements are given in and recorded in (audit 2026-12 SIM-07); ``None``
    and ``""`` for EME2000. The pole comes from ``engine.body_rotation``,
    not from SPICE: a live run uses SPICE while its scene is made."""
    from . import body_frames, body_rotation

    if sc.orbit.type != "classical_elements" or getattr(sc.orbit, "element_frame", "") != "body_equator":
        return None, ""
    turned = body_rotation.body_dcm(central, epoch_utc, [0.0])
    if turned is None:
        return None, ""
    try:
        return body_frames.frame_from_pole(turned[0][2]).T, "equator of epoch"
    except body_frames.BodyFrameError:
        return None, ""


def empty_scene(scenario, crafts: list[tuple[object, bool]], *, base_dir=None) -> Scene:
    """The scene of ``scenario`` without a frame: its central body,
    stations, notes and ``crafts`` (each a spacecraft config and whether
    the run records its attitude), with their models and equipment.
    :func:`extend_scene` adds the frames."""
    from .geodesy import ellipsoid_for, geodetic_to_pcpf

    central = scenario.gravity.central_body
    radius_km = float(CENTRAL_BODY_EQUATORIAL_RADIUS_KM.get(central, 0.0))
    ellipsoid = ellipsoid_for(central, radius_km * 1000.0)
    earth = central == "earth"
    notes: list[str] = []
    built: list[Craft] = []
    for sc, has_attitude in crafts:
        vertices_m, triangles, colors, craft_notes, part_names, part_of_triangle = spacecraft_mesh_parts(sc, base_dir)
        owner = np.asarray(part_of_triangle)
        turns, turn_notes = array_turns(sc, part_names, {
            k: vertices_m[np.unique(np.asarray(triangles)[owner == k])] for k in range(len(part_names))})
        axes = None
        if not has_attitude and central != "sun" and not getattr(sc, "solar_arrays", None):
            wings, axes = nominal_wings(sc, part_names)
            turns, turn_notes = (turns, turn_notes) if axes is None else (wings, [])
        if not has_attitude:
            drawn = ("aligned with the inertial axes" if axes is None
                     else f"facing the {central.split()[0].title()}, its wings turned to the Sun")
            craft_notes.append(f"{sc.name}: no attitude in this run; drawn {drawn}")
        segments, boxes, segment_notes = scene_segments.segments_of(
            sc, part_names, {part for turn in turns for part in turn["parts"]})
        for name, corners_m, faces in boxes:
            triangles = np.vstack([triangles, faces + len(vertices_m)])
            vertices_m = np.vstack([vertices_m, corners_m])
            colors = colors + [scene_segments.BOX_COLOR] * len(faces)
            part_of_triangle = np.concatenate([part_of_triangle, np.full(len(faces), len(part_names))])
            part_names = [*part_names, name]
        size_km = float(np.max(np.ptp(vertices_m, axis=0))) / 1000.0
        craft_notes += turn_notes + segment_notes
        element_dcm, element_frame = element_axes(sc, central, scenario.epoch_utc)
        built.append(Craft(
            name=sc.name, position_km=np.zeros((0, 3)), path_km=np.zeros((0, 3)),
            dcm_BN=np.zeros((0, 3, 3)) if has_attitude or axes is not None else None, nominal_axes=axes,
            vertices_km=vertices_m / 1000.0, triangles=triangles, face_colors=colors, size_km=max(size_km, 1e-6), notes=craft_notes,
            face_rgb=_rgb_floats(colors), velocity_km_s=np.zeros((0, 3)),
            altitude_km=np.zeros(0) if radius_km > 0.0 else None,
            ground_track_deg=np.zeros((0, 2)) if earth else None, equipment=equipment(sc), part_names=part_names,
            part_of_triangle=part_of_triangle, path_times_s=np.zeros(0), turns=turns,
            segments=segments,
            element_dcm_EN=element_dcm, element_frame=element_frame, looks=footprint.ground_looks(sc, scenario),
            value_hints=scene_values.hints(scenario, sc), live_rows=functools.partial(scene_values.live_rows, sc)))
        notes += craft_notes

    stations, ups, minimum = [], [], []
    if earth and radius_km > 0.0:
        for station in getattr(scenario, "ground_stations", None) or []:
            point = geodetic_to_pcpf(math.radians(station.latitude_deg), math.radians(station.longitude_deg),
                                     station.altitude_m, ellipsoid) / 1000.0
            stations.append((station.name, point))
            ups.append(geodetic_up(station.latitude_deg, station.longitude_deg))
            minimum.append(float(station.min_elevation_deg))
    if central == "sun":
        notes.append("The Sun is the central body, at the origin")
    return Scene(epoch_utc=scenario.epoch_utc, times_s=np.zeros(0), body=central, body_radius_km=radius_km,
                 body_rotation_rad=np.zeros(0) if earth else None, crafts=built, stations=stations,
                 sun_direction_N=None if central == "sun" else np.zeros((0, 3)), extent_km=1.1 * radius_km,
                 notes=notes, body_shape=_small_body_shape(central),
                 moon_position_km=np.zeros((0, 3)) if earth else None, station_min_elevation_deg=minimum,
                 station_visible=np.zeros((len(stations), len(built), 0), dtype=bool), station_up=ups,
                 flattening=ellipsoid.flattening, body_dcm_FN=np.zeros((0, 3, 3)) if earth else None)


def _extend_body(scene: Scene, times_s: np.ndarray) -> None:
    """Another central body than the Earth on more frames: how it is turned
    (engine.body_rotation), and where the Sun is (engine.orrery)."""
    from . import body_rotation, orrery

    turned = body_rotation.body_dcm(scene.body, scene.epoch_utc, times_s)
    if turned is not None:
        scene.body_dcm_PN = turned if scene.body_dcm_PN is None else np.concatenate([scene.body_dcm_PN, turned])
    sun = orrery.sun_direction(scene.body, _naive_epoch(scene.epoch_utc), times_s)
    if sun is not None:
        scene.sun_direction_N = np.concatenate([scene.sun_direction_N, sun])


def extend_scene(scene: Scene, times_s: np.ndarray, position_km: np.ndarray, velocity_km_s: np.ndarray,
                 dcm_BN: list, *, grow_path: bool = True) -> Scene:
    """Add frames at ``times_s`` (n,) to ``scene``, in place: each
    spacecraft's position [km] and velocity [km/s] (n, k, 3) and DCM
    ``[BN]`` (a (n, 3, 3) array per spacecraft, None for one without an
    attitude, which is drawn as :func:`nominal_dcm` says when it has wings
    on drives); from them, as for a whole run, the body's rotation, the Sun,
    the Moon, the altitudes and the stations' line of sight; with
    ``grow_path``, the frames' positions also extend each path and ground
    track (a live run: its path is its frames). Returns ``scene``."""
    times_s = np.asarray(times_s, dtype=float)
    position_km = np.asarray(position_km, dtype=float).reshape(len(times_s), len(scene.crafts), 3)
    velocity_km_s = np.asarray(velocity_km_s, dtype=float).reshape(len(times_s), len(scene.crafts), 3)
    earth, moon = _body_frames(scene.body, scene.epoch_utc, times_s)
    rotation = None if earth is None else earth.dcm_FN
    scene.times_s = np.concatenate([scene.times_s, times_s])
    if earth is not None:
        scene.body_rotation_rad = np.concatenate([scene.body_rotation_rad, earth.rotation_rad])
        scene.body_dcm_FN = np.concatenate([scene.body_dcm_FN if scene.body_dcm_FN is not None
                                            else np.zeros((0, 3, 3)), earth.dcm_FN])
        scene.sun_direction_N = np.concatenate([scene.sun_direction_N, earth.sun_direction_N])
        scene.moon_position_km = np.concatenate([scene.moon_position_km, moon])
    else:
        _extend_body(scene, times_s)
    extent = scene.extent_km / 1.1  # [km]
    sun_N = None if scene.sun_direction_N is None else scene.sun_direction_N[len(scene.times_s) - len(times_s):]
    for k, craft in enumerate(scene.crafts):
        position = position_km[:, k]
        craft.position_km = np.concatenate([craft.position_km, position])
        craft.velocity_km_s = np.concatenate([craft.velocity_km_s, velocity_km_s[:, k]])
        if craft.nominal_axes is not None:
            craft.dcm_BN = np.concatenate([craft.dcm_BN, _nominal_frames(craft, craft.nominal_axes, position, velocity_km_s[:, k], sun_N)])
        elif craft.dcm_BN is not None:
            craft.dcm_BN = np.concatenate([craft.dcm_BN, np.asarray(dcm_BN[k], dtype=float).reshape(-1, 3, 3)])
        if craft.altitude_km is not None:
            craft.altitude_km = np.concatenate([craft.altitude_km, altitude_km(position, scene.body_radius_km,
                                                                                 scene.flattening)])
        if grow_path:
            craft.path_km = np.concatenate([craft.path_km, position])
            if craft.path_times_s is not None:
                craft.path_times_s = np.concatenate([craft.path_times_s, times_s])
            if craft.ground_track_deg is not None and rotation is not None:
                craft.ground_track_deg = np.concatenate([craft.ground_track_deg, ground_track_deg(position, rotation)])
            if len(position):
                extent = max(extent, float(np.max(np.linalg.norm(position, axis=1))))
    scene.extent_km = 1.1 * extent
    visible = [[elevation_deg(point, up, rotation, position_km[:, k]) >= minimum for k in range(len(scene.crafts))]
               for (_name, point), up, minimum in zip(scene.stations, scene.station_up,
                                                      scene.station_min_elevation_deg)]
    scene.station_visible = np.concatenate([scene.station_visible, np.array(visible, dtype=bool).reshape(
        len(scene.stations), len(scene.crafts), len(times_s))], axis=2)
    return scene


def recorded_times(recorded_s, wanted_s: np.ndarray) -> np.ndarray:
    """The times [s] in ``recorded_s`` (rising) nearest to each of ``wanted_s``,
    each once. A frame at a recorded time shows the run's own numbers; one
    between two of them would show a point of the straight line there, which
    is inside the orbit (decision VAL-3). ``wanted_s`` itself where fewer than
    two of the recorded ones are in its span."""
    recorded = np.asarray(recorded_s, dtype=float)
    recorded = recorded[(recorded >= wanted_s[0]) & (recorded <= wanted_s[-1])]
    if len(recorded) < 2:
        return wanted_s
    after = np.clip(np.searchsorted(recorded, wanted_s), 1, len(recorded) - 1)
    nearest = after - (wanted_s - recorded[after - 1] <= recorded[after] - wanted_s)
    return np.unique(recorded[nearest])


def build_scene(scenario, result, *, base_dir=None, max_frames: int = MAX_FRAMES) -> Scene:
    """The scene of ``result`` (a ResultSet of ``scenario``)."""
    from . import orbit_number

    notes: list[str] = []
    crafts_series = []
    for sc in scenario.spacecraft:
        position = result.series.get(f"{sc.name}.position_N")
        if position is None or not len(position.time_s):
            notes.append(f"{sc.name}: no positions in this run")
            continue
        crafts_series.append((sc, position))
    if not crafts_series:
        raise ValueError("the run recorded no spacecraft positions to show")

    start = max(float(p.time_s[0]) for _, p in crafts_series)
    end = min(float(p.time_s[-1]) for _, p in crafts_series)
    if end < start:
        end = start
    count = int(min(max_frames, max(len(p.time_s) for _, p in crafts_series)))
    times = recorded_times(crafts_series[0][1].time_s, np.linspace(start, end, max(count, 1)))

    attitudes = [result.series.get(f"{sc.name}.attitude_sigma_BN") for sc, _ in crafts_series]
    scene = empty_scene(scenario, [(sc, attitude is not None) for (sc, _), attitude in zip(crafts_series, attitudes)],
                        base_dir=base_dir)
    scene.notes = notes + scene.notes
    mu_m3_s2, source = orbit_number.central_body_mu_and_source(result)
    if scene.body == "earth" or not source.startswith("constant: EARTH"):  # never Earth's GM for another body
        scene.mu_km3_s2 = mu_m3_s2 / 1e9
    positions, velocities = [], []
    for sc, position in crafts_series:
        position_km = _sample(position, times)[:, :3] / 1000.0
        velocity = result.series.get(f"{sc.name}.velocity_N")
        if velocity is not None and len(velocity.time_s):
            velocity_km_s = _sample(velocity, times)[:, :3] / 1000.0
        elif len(times) > 1 and times[-1] > times[0]:
            velocity_km_s = np.gradient(position_km, times, axis=0)
        else:
            velocity_km_s = np.zeros_like(position_km)
        positions.append(position_km)
        velocities.append(velocity_km_s)
    extend_scene(scene, times, np.stack(positions, axis=1), np.stack(velocities, axis=1),
                 [None if attitude is None else _attitude(attitude, times) for attitude in attitudes], grow_path=False)
    for craft in scene.crafts:
        scene.notes += _recorded_turns(craft, result, times) + scene_segments.record(craft, result, times)

    extent = scene.body_radius_km  # [km]
    for craft, (_sc, position) in zip(scene.crafts, crafts_series):
        stride = max(1, len(position.time_s) // MAX_PATH_POINTS)
        craft.path_km = position.data[::stride, :3] / 1000.0
        craft.path_times_s = np.asarray(position.time_s[::stride], dtype=float)
        if scene.body_rotation_rad is not None:
            frames = earth_fixed_frames(scenario.epoch_utc, craft.path_times_s)
            craft.ground_track_deg = ground_track_deg(craft.path_km, frames.dcm_FN)
        extent = max(extent, float(np.max(np.linalg.norm(craft.path_km, axis=1))))
    scene.extent_km = 1.1 * extent
    for craft, (sc, _position) in zip(scene.crafts, crafts_series):
        add_estimates(craft, result, sc.name, times)
        craft.value_hints = scene_values.hints(scenario, sc, result)
        craft.value_rows = scene_values.rows(result, sc, times, craft.value_hints["aim"])
        light = result.series.get(f"{sc.name}.eclipse.illumination_factor")
        if light is not None and len(light.time_s):
            craft.sunlight = _sample(light, times)[:, 0]
        rate = result.series.get(f"{sc.name}.body_rate_omega_BN_B")
        if craft.dcm_BN is not None and rate is not None and len(rate.time_s):
            craft.omega_BN_B_rad_s = _sample(rate, times)[:, :3]
    add_orrery(scene)
    return scene


def add_orrery(scene: Scene) -> None:
    """The planets and the central body about the Sun on the scene's
    frames, for the Sun-centred camera (engine.orrery)."""
    from . import orrery

    epoch = _naive_epoch(scene.epoch_utc)
    body = orrery.body_position_km(scene.body, epoch, scene.times_s)
    if body is None or not len(scene.times_s):
        return
    scene.body_helio_km = body
    scene.planets_km = {planet: orrery.position_km(planet, epoch, scene.times_s) for planet in orrery.PLANETS}
    scene.planet_orbits_km = {planet: orrery.orbit_km(planet, epoch) for planet in orrery.PLANETS}
    reach = float(np.max(np.linalg.norm(body, axis=1)))
    for craft in scene.crafts:
        reach = max(reach, float(np.max(np.linalg.norm(craft.path_km, axis=1))) if scene.body == "sun" else 0.0)
    scene.orrery_extent_km = max(1.7 * orrery.AU_KM, 1.25 * reach)


def add_estimates(craft: Craft, result, name: str, times_s: np.ndarray) -> None:
    """``craft``'s on-board estimates from ``result`` (42 review I42-19):
    the believed attitude a run with navigation error records, and the
    estimated Sun heading (a coarse sun sensor estimate, else the
    navigation module's when it differs from the truth)."""
    believed = result.series.get(f"{name}.navigation_error.believed_attitude_sigma_BN")
    if believed is not None and len(believed.time_s):
        craft.believed_dcm_BN = _attitude(believed, times_s)
    sun = result.series.get(f"{name}.sun_heading_body_estimated")
    if sun is None or not len(sun.time_s):
        sun = result.series.get(f"{name}.navigation_error.believed_sun_heading_body")
    if sun is not None and len(sun.time_s):
        heading = _sample(sun, times_s)[:, :3]
        norms = np.linalg.norm(heading, axis=1, keepdims=True)
        craft.estimated_sun_B = np.divide(heading, norms, out=np.zeros_like(heading), where=norms > 1e-9)
