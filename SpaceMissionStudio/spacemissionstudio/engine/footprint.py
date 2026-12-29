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
"""Where a camera looks on the ground: the outline of its field of view on
the central body's ellipsoid, and the ground the outline has covered so far,
for Results › 3D View (decisions FOV-1 to FOV-5).

* **What looks** (:class:`GroundLook`): the edge of a field of view as a
  closed loop of unit directions in the body frame, so any shape of field
  of view is one. :func:`ground_looks` gives those of a spacecraft: the
  payloads that it carries, and the cone of each mounted camera with a
  boresight and a field of view.
* **The outline** (:func:`outlines`): each direction, turned by the run's
  attitude and by the Earth-fixed frame that the run used, cut with the
  WGS-84 ellipsoid (another body: its own). A direction that misses the
  ground gives a point of the horizon inside the field of view, so an
  oblique camera's outline is closed along the horizon. The method is
  plain geometry: the ellipsoid, scaled to a sphere of radius 1, keeps
  lines straight and the horizon a circle (algorithm SIGHT of Vallado,
  *Fundamentals of Astrodynamics and Applications*, scales the Earth the
  same way). The spacecraft is taken
  as a point, as in ``analyses.coverage`` (its cameras sit metres apart,
  the ground is hundreds of kilometres away).
* **The strip** (:func:`strip_standpoints`): the area that the outline has
  swept. Between two frames the spacecraft follows the cubic through both
  places and velocities and turns steadily; frames more than
  :data:`WIDEST_DEG` apart (an orbit seen in steps of 12 minutes, a fast
  slew) are not joined, so only what was seen at the frames is drawn.

The globe does the same in C++ (``cpp/view3d/footprint.cpp``) from the
frames it has; this module serves the 2D map and the tests, which hold the
two against each other and against ``analyses.coverage``. Nothing here runs
in a run's step (decision NP-1).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

CONE_POINTS = 48  # [-] directions on the edge of a round field of view
WIDEST_DEG = 45.0  # [deg] frames between which the spacecraft goes or turns further are not joined
STEP_DEG = 3.0  # [deg] between two frames the outline is worked out this often
_HALVINGS = 40  # [-] of the search for the horizon


@dataclass(frozen=True, eq=False)
class GroundLook:
    """The edge of one field of view, in the body frame."""

    name: str
    kind: str
    directions_b: np.ndarray  # (n, 3) [-] unit, a closed loop (the first not repeated), right-handed about the axis
    axis_b: np.ndarray  # (3,) [-] unit, inside the loop
    # [deg] None: the loop; else everything from where the spacecraft is at least so high above the horizon
    horizon_deg: float | None = None


@dataclass(frozen=True)
class Ellipsoid:
    """The central body's, in km."""

    equatorial_km: float
    polar_km: float

    @property
    def scale(self) -> np.ndarray:
        """What a point is divided by to put the ellipsoid on the unit sphere."""
        return np.array([self.equatorial_km, self.equatorial_km, self.polar_km])


def _across(axis: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Two unit vectors across each unit ``axis`` (..., 3) and each other."""
    axis = np.asarray(axis, dtype=float)
    other = np.where(np.abs(axis[..., :1]) < 0.9, [1.0, 0.0, 0.0], [0.0, 1.0, 0.0])
    u = np.cross(axis, other)
    u = u / np.linalg.norm(u, axis=-1, keepdims=True)
    return u, np.cross(axis, u)


def cone(axis_b, full_angle_deg: float, points: int = CONE_POINTS) -> np.ndarray:
    """The edge (points, 3) of a round field of view of ``full_angle_deg`` about ``axis_b``."""
    axis = np.asarray(axis_b, dtype=float) / np.linalg.norm(axis_b)
    u, w = _across(axis)
    t = 2.0 * np.pi * np.arange(points) / points
    half = math.radians(min(full_angle_deg, 360.0) / 2.0)
    return (math.cos(half) * axis + math.sin(half) * (np.cos(t)[:, None] * u + np.sin(t)[:, None] * w))


def ground_looks(spacecraft, scenario=None) -> list[GroundLook]:
    """What looks at the ground from ``spacecraft``: each payload of
    ``scenario`` that it carries (decision PAY-31), and each mounted camera
    with a boresight and a field of view (``model3d.equipment``) that no
    payload stands for."""
    looks, taken = _payload_looks(spacecraft, scenario)
    return looks + [look for look in _camera_looks(spacecraft) if look.name not in taken]


def _payload_looks(spacecraft, scenario) -> tuple[list[GroundLook], set[str]]:
    """And the names of the mounted equipment whose look direction they use."""
    section = getattr(scenario, "payloads", None)
    if section is None:
        return [], set()
    from ..payloads.geometry import PayloadError
    from ..payloads.outline import drawn_b

    looks, taken = [], set()
    for payload in section.items:
        if spacecraft.name not in [carrier.name for carrier in payload.carriers(scenario)]:
            continue
        try:
            drawn = drawn_b(payload, spacecraft)
        except PayloadError:  # the page Payloads names what is wrong
            continue
        if drawn is not None:
            looks.append(GroundLook(payload.name, "payload", *drawn))
            taken.add(payload.equipment)
    return looks, taken


def _camera_looks(spacecraft) -> list[GroundLook]:
    try:
        from ..model3d.equipment import mounted_items

        items = [item for item in mounted_items(spacecraft) if item.kind == "camera" and item.boresight_b is not None]
    except Exception:  # noqa: BLE001 -- a camera that cannot be placed is not drawn; the run is not affected
        return []
    looks = []
    for item in items:
        axis = np.asarray(item.boresight_b, dtype=float)
        size = float(np.linalg.norm(axis))
        width = float(item.field_of_view_deg or 0.0)  # [deg]
        if math.isfinite(size) and size > 0.0 and width > 0.0:
            looks.append(GroundLook(item.name, item.kind, cone(axis, width), axis / size))
    return looks


# -- the outline -------------------------------------------------------------------


def _hits(eye: np.ndarray, way: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(point, whether there is one)``: where the rays from ``eye`` along
    ``way`` (both (..., 3)) first meet the unit sphere."""
    a = np.sum(way * way, axis=-1)
    b = np.sum(eye * way, axis=-1)
    under = b * b - a * (np.sum(eye * eye, axis=-1) - 1.0)
    found = (b < 0.0) & (under >= 0.0)
    far = (-b - np.sqrt(np.where(found, under, 0.0))) / a
    return eye + way * far[..., None], found


class _Inside:
    """Whether directions in the body frame are inside a look's loop: on a
    plane where the distance from the middle is the angle from the axis,
    the number of edges to one side."""

    def __init__(self, look: GroundLook) -> None:
        self._axis = np.asarray(look.axis_b, dtype=float)
        self._u, self._w = _across(self._axis)
        self._x, self._y = self._flat(np.asarray(look.directions_b, dtype=float))

    def _flat(self, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        x, y = d @ self._u, d @ self._w
        side = np.hypot(x, y)
        along = d @ self._axis
        scale = np.divide(np.arctan2(side, along), side, out=np.zeros_like(side), where=side > 0.0)
        behind = (side <= 0.0) & (along < 0.0)  # straight away from the axis: every way is the same
        return np.where(behind, np.pi, x * scale), y * scale

    def __call__(self, directions: np.ndarray) -> np.ndarray:
        x, y = (part[..., None] for part in self._flat(directions))
        x1, y1, x0, y0 = self._x, self._y, np.roll(self._x, 1), np.roll(self._y, 1)
        spans = (y1 > y) != (y0 > y)
        rise = np.where(y0 == y1, 1.0, y0 - y1)
        return np.sum(spans & (x < (x0 - x1) * (y - y1) / rise + x1), axis=-1) % 2 == 1


class _Horizon:
    """The horizon seen from each ``eye`` (m, 3), on the unit sphere."""

    def __init__(self, eye: np.ndarray) -> None:
        away = np.sum(eye * eye, axis=1)
        self._middle = eye / away[:, None]
        self._radius = np.sqrt(1.0 - 1.0 / away)
        self._u, self._w = _across(eye / np.sqrt(away)[:, None])

    def at(self, rows: np.ndarray, angle: np.ndarray) -> np.ndarray:
        side = np.cos(angle)[..., None] * self._u[rows] + np.sin(angle)[..., None] * self._w[rows]
        return self._middle[rows] + side * self._radius[rows][..., None]

    def angle(self, rows: np.ndarray, points: np.ndarray) -> np.ndarray:
        out = points - self._middle[rows]
        return np.arctan2(np.sum(out * self._w[rows], axis=-1), np.sum(out * self._u[rows], axis=-1))


def _vertical(points_km: np.ndarray, body: Ellipsoid) -> np.ndarray:
    up = points_km / body.scale ** 2
    return up / np.linalg.norm(up, axis=-1, keepdims=True)


def _elevation_circles(at_km: np.ndarray, elevation_deg: float, points: int, body: Ellipsoid) -> np.ndarray:
    """(m, points, 3): from inside each the spacecraft is at least ``elevation_deg`` high."""
    down = -at_km / np.linalg.norm(at_km, axis=1, keepdims=True)
    u, w = _across(down)
    t = 2.0 * np.pi * np.arange(points) / points
    side = np.cos(t)[None, :, None] * u[:, None] + np.sin(t)[None, :, None] * w[:, None]
    eye = (at_km / body.scale)[:, None]
    low, high = np.zeros(side.shape[:2]), np.full(side.shape[:2], np.pi / 2.0)
    best = np.broadcast_to(_hits(eye[:, 0], down / body.scale)[0][:, None], side.shape).copy()
    for _ in range(_HALVINGS):
        middle = 0.5 * (low + high)
        point, found = _hits(eye, (np.cos(middle)[..., None] * down[:, None] + np.sin(middle)[..., None] * side)
                             / body.scale)
        site = point * body.scale
        line = at_km[:, None] - site
        sine = np.sum(line * _vertical(site, body), axis=-1) / np.linalg.norm(line, axis=-1)
        good = found & (sine >= math.sin(math.radians(elevation_deg)))
        low, high = np.where(good, middle, low), np.where(good, high, middle)
        best[good] = point[good]
    return best * body.scale


def outlines(look: GroundLook, at_km: np.ndarray, dcm_FB: np.ndarray, body: Ellipsoid) -> np.ndarray:
    """``(m, n, 3)`` [km], body-fixed: the outline on the ground of what
    ``look`` sees from each place ``at_km`` (m, 3) with the turns ``dcm_FB``
    (m, 3, 3) from the spacecraft's axes to the body-fixed ones; NaN where
    it sees no ground."""
    at_km, dcm = np.asarray(at_km, dtype=float).reshape(-1, 3), np.asarray(dcm_FB, dtype=float).reshape(-1, 3, 3)
    loop = np.asarray(look.directions_b, dtype=float)
    count = len(loop)
    out = np.full((len(at_km), count, 3), np.nan)
    above = np.sum((at_km / body.scale) ** 2, axis=1) > 1.0
    if not above.any():
        return out
    if look.horizon_deg is not None:
        out[above] = _elevation_circles(at_km[above], look.horizon_deg, count, body)
        return out
    out[above] = _loop_outlines(look, loop, at_km[above], dcm[above], body)
    return out


def _loop_outlines(look, loop, at_km, dcm, body) -> np.ndarray:
    eye, count = at_km / body.scale, len(loop)
    inside, horizon = _Inside(look), _Horizon(eye)

    def ray(rows, directions):  # where the look's directions (k, 3) from the places `rows` (k,) meet the ground
        return _hits(eye[rows], np.einsum("kij,kj->ki", dcm[rows], directions) / body.scale)

    def seen(rows, points):  # whether points (k, 3) of the unit sphere are in the field of view from `rows`
        line = points * body.scale - at_km[rows]
        line = np.einsum("kji,kj->ki", dcm[rows], line / np.linalg.norm(line, axis=1, keepdims=True))
        return inside(line)

    point, hit = _hits(eye[:, None], np.einsum("mij,nj->mni", dcm, loop) / body.scale)
    found = hit.sum(axis=1)
    # No edge on the ground: all of it that can be seen, or nothing. The same for a loop around all but a hole.
    whole = found == 0
    if float(loop[0] @ look.axis_b) < 0.0:
        whole |= found == count
    rows = np.flatnonzero(whole)
    if len(rows):
        every = np.repeat(rows, count)
        rim = horizon.at(every, np.tile(2.0 * np.pi * np.arange(count) / count, len(rows)))
        all_seen = seen(every, rim).reshape(-1, count).all(axis=1) | (found[rows] == count)
        point[rows] = np.where(all_seen[:, None, None], rim.reshape(-1, count, 3), np.nan)
    mixed = ~whole & (found < count)
    if mixed.any():
        _close_along_horizon(point, hit, np.flatnonzero(mixed), loop, ray, seen, horizon)
    return point * body.scale


def _close_along_horizon(point, hit, rows, loop, ray, seen, horizon) -> None:
    """In place: the directions of ``rows`` that miss the ground get points
    of the horizon, from where the loop leaves the ground to where it comes back."""
    count = len(loop)
    leaves = hit[rows] & ~np.roll(hit[rows], -1, axis=1)
    where, last = np.nonzero(leaves)  # each gap: its row, and the last direction that hits
    row = rows[where]
    ahead = hit[row[:, None], (last[:, None] + 1 + np.arange(count)) % count]
    missed = np.argmax(ahead, axis=1)  # [-] the directions in the gap
    back = (last + 1 + missed) % count

    def meets(hitting, missing):
        low, high = loop[hitting], loop[missing]
        for _ in range(_HALVINGS):
            middle = low + high
            middle /= np.linalg.norm(middle, axis=1, keepdims=True)
            good = ray(row, middle)[1][:, None]
            low, high = np.where(good, middle, low), np.where(good, high, middle)
        return horizon.angle(row, ray(row, low)[0])

    start, end = meets(last, (last + 1) % count), meets(back, (back - 1) % count)
    way = np.remainder(end - start + np.pi, 2.0 * np.pi) - np.pi
    around = np.where(way > 0.0, way - 2.0 * np.pi, way + 2.0 * np.pi)
    other = ~seen(row, horizon.at(row, start + way / 2.0)) & seen(row, horizon.at(row, start + around / 2.0))
    way = np.where(other, around, way)
    gap = np.repeat(np.arange(len(row)), missed)
    index = np.arange(len(gap)) - np.repeat(np.cumsum(missed) - missed, missed)
    part = np.where(missed[gap] == 1, 0.5, index / np.maximum(missed[gap] - 1, 1))
    point[row[gap], (last[gap] + 1 + index) % count] = horizon.at(row[gap], start[gap] + way[gap] * part)


def sees(look: GroundLook, at_km: np.ndarray, dcm_FB: np.ndarray, site_km: np.ndarray, up: np.ndarray) -> np.ndarray:
    """``(m, k)``: whether ``look`` sees each place ``site_km`` (k, 3), whose
    unit verticals are ``up`` (k, 3), from each ``at_km`` (m, 3)."""
    at_km, dcm = np.asarray(at_km, dtype=float).reshape(-1, 3), np.asarray(dcm_FB, dtype=float).reshape(-1, 3, 3)
    line = np.asarray(site_km, dtype=float).reshape(-1, 3)[None] - at_km[:, None]
    line = line / np.linalg.norm(line, axis=2, keepdims=True)
    high = -np.einsum("mkj,kj->mk", line, np.asarray(up, dtype=float).reshape(-1, 3))
    visible = high >= math.sin(math.radians(max(look.horizon_deg or 0.0, 0.0)))
    if look.horizon_deg is not None or not visible.any():
        return visible
    body = np.einsum("mji,mkj->mki", dcm, line)
    visible[visible] = _Inside(look)(body[visible])
    return visible


# -- a run's frames ----------------------------------------------------------------


def ellipsoid(scene) -> Ellipsoid:
    """The central body's of a ``scene3d.Scene``."""
    return Ellipsoid(scene.body_radius_km, scene.body_radius_km * (1.0 - scene.flattening))


def looks_down(scene, craft) -> bool:
    """Whether the run says where ``craft`` points and how the Earth below it turns."""
    return bool(craft.looks) and craft.dcm_BN is not None and craft.nominal_axes is None \
        and scene.body_dcm_FN is not None and scene.body_radius_km > 0.0


def standpoints(scene, craft, frames) -> tuple[np.ndarray, np.ndarray]:
    """``(at [km] (m, 3), dcm_FB (m, 3, 3))`` of ``craft`` at ``frames``, in the Earth-fixed frame."""
    fixed = scene.body_dcm_FN[frames]
    return (np.einsum("mij,mj->mi", fixed, craft.position_km[frames]),
            np.einsum("mij,mkj->mik", fixed, craft.dcm_BN[frames]))


def _turned(dcm: np.ndarray, way: np.ndarray, part: np.ndarray) -> np.ndarray:
    """``dcm`` turned by ``part`` of the way ``way`` (both (m, 3, 3)), about its one axis."""
    twist = np.column_stack([way[:, 2, 1] - way[:, 1, 2], way[:, 0, 2] - way[:, 2, 0], way[:, 1, 0] - way[:, 0, 1]])
    size = np.linalg.norm(twist, axis=1)
    angle = np.arctan2(size, np.trace(way, axis1=1, axis2=2) - 1.0) * part
    x, y, z = (twist / np.where(size > 0.0, size, 1.0)[:, None]).T
    zero = np.zeros_like(x)
    cross = np.stack([zero, -z, y, z, zero, -x, -y, x, zero], axis=1).reshape(-1, 3, 3)
    turn = np.eye(3) + np.sin(angle)[:, None, None] * cross + (1.0 - np.cos(angle))[:, None, None] * (cross @ cross)
    return turn @ dcm


def strip_standpoints(scene, craft, start: int, stop: int,
                      step_deg: float = STEP_DEG) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """``(at [km], dcm_FB, joined, time [s])``: where ``craft`` was at the frames
    ``start`` to ``stop`` and between each and the one before, about every
    ``step_deg`` over the ground (module docstring). ``joined``: the outline
    swept from the one before to this one."""
    after = np.arange(max(start, 1), stop)
    before = after - 1
    at, dcm = standpoints(scene, craft, np.arange(start, stop))
    if not len(after):
        return at, dcm, np.zeros(len(at), dtype=bool), np.asarray(scene.times_s[start:stop], dtype=float)
    r0, r1 = craft.position_km[before], craft.position_km[after]
    v0, v1 = craft.velocity_km_s[before], craft.velocity_km_s[after]
    seconds = (scene.times_s[after] - scene.times_s[before])[:, None]
    body0 = np.swapaxes(craft.dcm_BN[before], 1, 2)
    turn = np.swapaxes(craft.dcm_BN[after], 1, 2) @ craft.dcm_BN[before]
    fixed0 = scene.body_dcm_FN[before]
    earth = scene.body_dcm_FN[after] @ np.swapaxes(fixed0, 1, 2)
    went = np.arctan2(np.linalg.norm(np.cross(r0, r1), axis=1), np.sum(r0 * r1, axis=1))
    turned = np.arccos(np.clip((np.trace(turn, axis1=1, axis2=2) - 1.0) / 2.0, -1.0, 1.0))
    widest = np.degrees(np.maximum(went, turned))
    joined = widest < WIDEST_DEG
    ground = np.degrees(np.maximum(went, turned * np.linalg.norm(r0, axis=1) / scene.body_radius_km))
    between = np.where(joined, np.maximum(np.ceil(ground / step_deg), 1.0).astype(int) - 1, 0)
    row = np.repeat(np.arange(len(after)), between)
    index = np.arange(len(row)) - np.repeat(np.cumsum(between) - between, between) + 1
    s = index / (between[row] + 1.0)
    t = s[:, None]
    place = (r0[row] * (2.0 * t ** 3 - 3.0 * t ** 2 + 1.0) + v0[row] * (t ** 3 - 2.0 * t ** 2 + t) * seconds[row]
             + r1[row] * (3.0 * t ** 2 - 2.0 * t ** 3) + v1[row] * (t ** 3 - t ** 2) * seconds[row])
    fixed = _turned(fixed0[row], earth[row], s)
    middle_at = np.einsum("mij,mj->mi", fixed, place)
    middle_dcm = fixed @ _turned(body0[row], turn[row], s)
    time_s = np.concatenate([scene.times_s[start:stop], scene.times_s[before[row]] + s * seconds[row, 0]])
    order = np.argsort(time_s, kind="stable")
    whole = np.zeros(stop - start, dtype=bool)
    whole[after - start] = joined
    return (np.concatenate([at, middle_at])[order], np.concatenate([dcm, middle_dcm])[order],
            np.concatenate([whole, np.ones(len(row), dtype=bool)])[order], time_s[order])


def latitude_longitude(points_km: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Geocentric latitude and longitude [deg] of body-fixed points (..., 3), as the ground track's."""
    x, y, z = np.moveaxis(np.asarray(points_km, dtype=float), -1, 0)
    return np.degrees(np.arctan2(z, np.sqrt(x * x + y * y))), np.degrees(np.arctan2(y, x))
