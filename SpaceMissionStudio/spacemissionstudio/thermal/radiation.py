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
"""Ray-traced radiation on the thermal facets (thermal review R8, decision
TW-10), opt-in through ``thermal.radiation``:

- **shading** (:func:`lit_fractions`): the part of each face's direct
  sunlight that other parts let through, per recorded time. Rays leave
  ``shading_samples`` points on the face (``raycast.Scene.face_samples``)
  toward the Sun; the lit fraction is the incidence-weighted share that
  meets no part. Sun directions in the body frame are grouped within
  :data:`DIRECTION_STEP_DEG`, so a turning spacecraft costs one ray cast
  per direction, not per time step. It multiplies the solar term in
  ``Environment.fluxes`` (the hook of decision T-06).
- **exchange** (:func:`view_factors`, :func:`apply_exchange`): the view
  factor from every outer face to every other and to space, by Monte
  Carlo ray tracing (``view_factor_rays`` cosine-distributed rays per
  face, a fixed seed so a model solves the same every time), then the
  grey diffuse exchange between them by Gebhart factors
  ``B = (I - F diag(1 - eps))^-1 F diag(eps)`` (Gebhart, Heat Transfer,
  1971; Gilmore, Spacecraft Thermal Control Handbook, ch. 5). A face
  radiates to space only its share ``B_space`` and the nodes whose faces
  see one another get radiative links ``eps_k A_k B_kl``, made symmetric.

- **planet shading** (:func:`planet_fractions`, version 11, decision
  RT-01): the part of the planet's disc each face sees past other parts.
  Rays leave sample points on the face toward directions spread evenly
  over the disc, weighted by their cosine on the face (a disc of even
  radiance); the visible share multiplies the face's albedo and planetary
  infrared. Nadir directions are grouped within
  :data:`PLANET_STEP_DEG`.

- **inner exchange** (:func:`inner_exchange`, version 11, decision
  RT-04): each part inside another (``geometry.enclosures``) exchanges
  heat with the inner wall of the part that holds it, and through the
  wall with the other parts inside it. The parts inside are taken as
  convex and seeing only the wall, the wall as one grey diffuse surface
  of the holder's area and ``inner_emissivity``. The radiosity network
  is then a star: each part's conductance ``eps_i A_i`` (surface and
  space resistance in one, view factor 1) and the wall's
  ``eps_w A_w / (1 - eps_w)`` meet at the wall's radiosity; eliminating
  that node gives a link ``g_a g_b / sum(g)`` between every two of them
  (Gilmore, ch. 5; Incropera, ch. 13, the small body in an enclosure for
  one part). The wall's link is spread over the holder's faces by area.

- **driven arrays** (:class:`Poses`, version 12, decisions MA-01 to
  MA-04): with ``driven_arrays`` each Sun-tracking array is in the scene
  at the drive angle and hinge angle the run recorded. The times are
  grouped by pose, the angles rounded to :data:`POSE_STEP_DEG` for the
  Sun and to :data:`PLANET_STEP_DEG` for the planet, and each pose gets a
  scene of its own. The exchange takes the view factors of each pose
  rounded to :data:`VIEW_POSE_STEP_DEG`, averaged by the share of the
  time the array spends there: the solver's radiative links stay fixed
  over a pass (MA-03).
- **drawn parts** (:func:`drawn_for`, decisions MA-04 and MA-05): the 3D
  model's parts drawn for a traced array leave the scene, and its panel
  stands for them. These are the parts a joint naming the array carries,
  and the parts that count toward no mass and overlap its panel.

Only the outer faces of the 3D model are ray traced: what lies inside
has typed radiative links, or inner exchange (RT-04). Flexible solar arrays are in the
ray-cast scene only with ``arrays`` (version 11, RT-02): each array
without a drive as a thin panel at its initial deflection, and with
``driven_arrays`` each driven one at its recorded pose. A driven array
without ``driven_arrays``, and every array without ``arrays``, shade
nothing, are not shaded and radiate to space as before (T-37). A ray that
meets a face that is in no node is taken as lost to space, like that
face's own heat (the model leaves the face out).
"""

from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field

import numpy as np

from ..model3d import raycast

#: [deg] Sun directions in the body frame closer than this share one ray cast.
DIRECTION_STEP_DEG = 1.0
#: [deg] Nadir directions closer than this share one cast (the planet is a wide source, RT-01).
PLANET_STEP_DEG = 2.0
#: Directions over the planet's disc per sample point (RT-01).
PLANET_DIRECTIONS = 16
#: [deg] A driven array's angles closer than this share one scene for the Sun (MA-02).
POSE_STEP_DEG = 1.0
#: [deg] A driven array's poses for the view factors, averaged over the pass (MA-03).
VIEW_POSE_STEP_DEG = 30.0
#: [m] A traced array panel's thickness (RT-02): thin, but a solid the rays can meet.
ARRAY_THICKNESS_M = 0.002
#: The view factors' random seed: the same model gives the same factors.
SEED = 20261217
#: [m^2] a ray-traced link below this is left out.
_MIN_LINK_M2 = 1.0e-6
_OFFSET = 10.0  # rays start this many scene epsilons off the face


class RadiationError(ValueError):
    """The model cannot be ray traced, saying why."""


@dataclass
class ViewFactors:
    """Facet-to-facet view factors of a geometry: ``matrix[k, l]`` from
    facet ``k`` to facet ``l`` (indices of ``Geometry.facets``), the rest
    of each row to space; ``traced[k]`` False for a facet left out (a
    flexible array or a face the scene has no samples for)."""

    matrix: np.ndarray  # (f, f) [-]
    traced: np.ndarray  # (f,) bool
    rays: int  # per facet
    standard_error: float  # [-] largest over the rows, of the factor to space

    def to_space(self) -> np.ndarray:
        return np.clip(1.0 - self.matrix.sum(axis=1), 0.0, 1.0)


@dataclass
class Shading:
    """The lit fraction of each facet per recorded time and what it took."""

    lit: np.ndarray  # (n, f) [-] 1 where nothing blocks the Sun (and for untraced facets)
    directions: int  # distinct Sun directions cast
    samples: int  # per facet
    worst: dict = field(default_factory=dict)  # facet index -> largest blocked fraction while the face is lit


@dataclass(frozen=True)
class Poses:
    """The driven arrays' recorded poses on an environment's times
    (MA-01): per array, the drive angle about its deploy direction and the
    hinge angle (deflection, with a two-axis drive's tip) [rad]."""

    drive_rad: dict  # array name -> (n,) [rad]
    hinge_rad: dict  # array name -> (n,) [rad]

    def grouped(self, step_deg: float) -> tuple[np.ndarray, list[dict]]:
        """``(index, poses)``: ``index`` (n,) each time's pose, ``poses``
        the distinct ones (name -> (drive, hinge) [rad]), the angles
        rounded to ``step_deg``, a drive angle taken in [-180, 180) deg."""
        names = sorted(self.drive_rad)
        step = math.radians(step_deg)
        columns = []
        for name in names:
            drive = np.mod(np.asarray(self.drive_rad[name], float) + math.pi, 2.0 * math.pi) - math.pi
            columns += [np.round(drive / step), np.round(np.asarray(self.hinge_rad[name], float) / step)]
        keys = np.column_stack(columns).astype(np.int64)
        distinct, index = np.unique(keys, axis=0, return_inverse=True)
        found = [{name: (float(row[2 * k]) * step, float(row[2 * k + 1]) * step) for k, name in enumerate(names)}
                 for row in distinct]
        return index.ravel(), found


def _scene(model, geometry, arrays: bool = False, driven: bool = False):
    """The ray-cast scene of the model's parts, and with ``arrays`` its
    flexible arrays without a drive (RT-02), less the parts drawn for the
    traced arrays (:func:`drawn_for`, MA-05). ``driven``: the driven
    arrays will be added at each pose (MA-01), so the parts drawn for
    them leave too."""
    try:
        scene = raycast.scene_from_model(model, derived=geometry.derived)
    except (ValueError, KeyError, AttributeError) as exc:
        raise RadiationError(f"the 3D model cannot be ray traced: {exc}") from exc
    if not arrays:
        return scene
    found = list((getattr(geometry, "arrays", None) or {}).values())
    traced = [a for a in found if traced_array(a) or driven]
    if not traced:
        return scene
    hidden = drawn_for(model, traced, scene)
    extra = [array_scene_part(a) for a in traced if traced_array(a)]
    return raycast.Scene([p for p in scene.parts if p.name not in hidden] + extra)


def traced_array(array) -> bool:
    """Whether a flexible array goes in the scene with ``arrays`` at a
    fixed pose (RT-02): one without a drive. A driven array goes in only
    with ``driven_arrays``, at each recorded pose (MA-01)."""
    return getattr(array, "drive", "fixed") in ("", "fixed")


def array_scene_part(array, drive_rad: float | None = None, hinge_rad: float | None = None) -> raycast.ScenePart:
    """A flexible array as a thin panel (RT-02): local y along the span,
    local z (its +z face) the cells' normal; turned about its deploy
    direction by ``drive_rad`` and about its hinge by ``hinge_rad``, by
    default its initial drive angle and its initial hinge angle."""
    from . import geometry as geometry_module

    e, n = geometry_module.array_axes(array, drive_rad)
    theta = math.radians(geometry_module.hinge_angle_deg(array)) if hinge_rad is None else float(hinge_rad)
    tip = math.cos(theta) * e + math.sin(theta) * n
    normal = math.cos(theta) * n - math.sin(theta) * e
    rotation = np.column_stack([np.cross(tip, normal), tip, normal])
    centre = np.asarray(array.hinge_position_b, dtype=float) + 0.5 * float(array.span_m) * tip
    dims = {"width": float(array.width_m), "length": float(array.span_m), "thickness": ARRAY_THICKNESS_M}
    return raycast.ScenePart(geometry_module.array_part(array.name), "panel", dims, rotation, centre)


#: A traced array's faces in the scene (RT-02): the thermal facet's name -> the panel's face.
_ARRAY_FACES = {"cells": "+z", "back": "-z"}


#: Sample points per element of a meshed model (TM-07): fewer than per whole face, as elements are small.
ELEMENT_SAMPLES = 8


def _element_samples(scene, facets, count: int) -> dict:
    """facet index -> (points, normals, weights) for the element facets of
    a meshed model (TM-07): the samples of each whole face, about
    ``count`` per element, each given to the element whose centroid is
    nearest."""
    found = {}
    by_face: dict = {}
    names = set(scene.names)
    for index, facet in enumerate(facets):
        if facet.element >= 0 and facet.part in names and (not facet.array or facet.face in _ARRAY_FACES):
            face = _ARRAY_FACES[facet.face] if facet.array else facet.face  # a traced array's (RT-02)
            by_face.setdefault((facet.part, face), []).append(index)
    for (part, face), members in by_face.items():
        try:
            points, normals, weights = scene.face_samples(part, face, count * len(members))
        except (ValueError, KeyError, IndexError):
            continue
        points, normals, weights = (np.asarray(points, float), np.asarray(normals, float),
                                    np.asarray(weights, float))
        if not len(points):
            continue
        centres = np.array([facets[k].centroid_b for k in members])
        nearest = np.argmin(((points[:, None, :] - centres[None, :, :]) ** 2).sum(axis=2), axis=1)
        for j, k in enumerate(members):
            mine = nearest == j
            if mine.any() and float(weights[mine].sum()) > 0.0:
                found[k] = (points[mine], normals[mine], weights[mine])
    return found


def _samples(scene, facets, count: int) -> dict:
    """facet index -> (points, normals, weights) for every traced facet
    (an array's only when the scene holds it, RT-02)."""
    if any(f.element >= 0 for f in facets):
        found = _element_samples(scene, facets, max(ELEMENT_SAMPLES, count // 8))
        found.update(_whole_face_samples({k: f for k, f in enumerate(facets) if f.array and f.element < 0}, scene,
                                         count))
        return found
    return _whole_face_samples(dict(enumerate(facets)), scene, count)


def _whole_face_samples(chosen: dict, scene, count: int) -> dict:
    """facet index -> (points, normals, weights) of the ``chosen`` facets
    (index -> facet), each a whole face of a part in the scene."""
    found = {}
    names = set(scene.names)
    for index, facet in chosen.items():
        if facet.part not in names or (facet.array and facet.face not in _ARRAY_FACES):
            continue
        face = _ARRAY_FACES[facet.face] if facet.array else facet.face
        try:
            points, normals, weights = scene.face_samples(facet.part, face, count)
        except (ValueError, KeyError, IndexError):
            continue
        if len(points) and float(np.sum(weights)) > 0.0:
            found[index] = (np.asarray(points, float), np.asarray(normals, float), np.asarray(weights, float))
    return found


def drawn_for(model, arrays, scene=None) -> set:
    """The 3D model's parts drawn for the flexible ``arrays``, which the
    traced panels take the place of (MA-04, MA-05): those a joint naming
    one of them carries, and, given the model's ``scene``, each part that
    does not count toward the mass and overlaps an array's panel at its
    initial pose (a wing drawn without a joint). Left in, they would hide
    the panel inside them and shade where the array is not."""
    names = {a.name for a in arrays}
    found: set = set()
    for joint in getattr(model, "joints", None) or ():
        if getattr(joint, "solar_array", "") in names:
            found |= model.joint_parts(joint)
    uncounted = {p.name for p in getattr(model, "parts", ()) if not getattr(p, "counts_toward_mass", True)}
    if scene is None or not uncounted or not arrays:
        return found
    panels = raycast.Scene([array_scene_part(a) for a in arrays]).parts
    margin = ARRAY_THICKNESS_M
    for part in scene.parts:
        if part.name in uncounted and any(np.all(part.bounds_min <= panel.bounds_max + margin)
                                          and np.all(panel.bounds_min <= part.bounds_max + margin) for panel in panels):
            found.add(part.name)
    return found


def _posed(base, geometry, pose: dict):
    """``base`` (the scene with ``arrays``, the parts drawn for the arrays
    left out) with each driven array of ``pose`` added at its pose
    (MA-01)."""
    found = getattr(geometry, "arrays", None) or {}
    extra = [array_scene_part(found[name], drive, hinge) for name, (drive, hinge) in pose.items() if name in found]
    return raycast.Scene(list(base.parts) + extra)


def _posed_samples(base_sampled: dict, scene, facets, count: int, names) -> dict:
    """The samples of ``base_sampled`` (of the scene without the driven
    arrays) with those of the driven arrays ``names`` from ``scene``."""
    sampled = dict(base_sampled)
    sampled.update(_whole_face_samples({k: f for k, f in enumerate(facets) if f.array in names}, scene, count))
    return sampled


def _cast_arrays(scene, facets, sampled: dict) -> tuple:
    """``(order, normals, weights, owner, own part, convex, ray starts)``
    of the sampled facets in ``scene``, per sample point: the facet it
    belongs to (an index of ``order``), its part and whether that part is
    convex."""
    order = list(sampled)
    points = np.concatenate([sampled[k][0] for k in order])
    normals = np.concatenate([sampled[k][1] for k in order])
    weights = np.concatenate([sampled[k][2] for k in order])
    owner = np.concatenate([np.full(len(sampled[k][0]), j) for j, k in enumerate(order)])
    own_part = np.array([scene.index(facets[k].part) for k in order])[owner]
    convex = np.array([scene.parts[scene.index(facets[k].part)].shape != "mesh" for k in order])[owner]
    start_base = points + normals * (_OFFSET * scene.epsilon_m)
    return order, normals, weights, owner, own_part, convex, start_base


def _direction_keys(directions: np.ndarray) -> np.ndarray:
    """A key per unit direction: the cell of a grid of about
    :data:`DIRECTION_STEP_DEG` on each axis."""
    scale = 1.0 / math.radians(DIRECTION_STEP_DEG)
    return np.round(directions * scale).astype(np.int64)


def lit_fractions(model, geometry, sun_b: np.ndarray, sunlit: np.ndarray, samples: int = 64,
                  arrays: bool = False, poses: Poses | None = None) -> Shading:
    """The :class:`Shading` of ``geometry``'s facets (of 3D model ``model``) for Sun directions
    ``sun_b`` ((n, 3) unit, body frame) at the times where ``sunlit`` (n,)
    is positive (in eclipse the lit fraction stays 1: there is no direct
    sunlight to shade). ``arrays``: the flexible arrays without a drive
    are in the scene (RT-02); ``poses``: the driven arrays too, at their
    recorded poses (MA-01)."""
    facets = geometry.facets
    n = len(sun_b)
    lit = np.ones((n, len(facets)))
    posed = arrays and poses is not None and bool(poses.drive_rad)
    scene = _scene(model, geometry, arrays, posed)
    if len(scene.parts) < 2 and not posed:
        return Shading(lit, 0, samples)
    sampled = _samples(scene, facets, samples)
    sun = np.asarray(sun_b, float)
    sun = sun / np.linalg.norm(sun, axis=1)[:, None]
    lit_times = np.nonzero(np.asarray(sunlit, float) > 0.0)[0]
    worst: dict = {}
    if not len(lit_times):
        return Shading(lit, 0, samples)
    if not posed:
        if not sampled:
            return Shading(lit, 0, samples)
        directions = _shade(scene, facets, sampled, sun, lit_times, lit, worst)
        return Shading(lit, directions, samples, worst)
    index, found = poses.grouped(POSE_STEP_DEG)
    directions = 0
    for p, pose in enumerate(found):
        times = lit_times[index[lit_times] == p]
        posed = _posed(scene, geometry, pose)
        posed_sampled = _posed_samples(sampled, posed, facets, samples, set(pose))
        if len(times) and posed_sampled:
            directions += _shade(posed, facets, posed_sampled, sun, times, lit, worst)
    return Shading(lit, directions, samples, worst)


def _shade(scene, facets, sampled: dict, sun: np.ndarray, lit_times: np.ndarray, lit: np.ndarray,
           worst: dict) -> int:
    """Fill ``lit`` and ``worst`` at ``lit_times`` (:func:`lit_fractions`)
    by casting from ``sampled`` in ``scene``; the number of Sun directions
    cast."""
    order, normals, weights, owner, own_part, convex, start_base = _cast_arrays(scene, facets, sampled)
    keys = _direction_keys(sun[lit_times])
    _, group, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.ravel()
    for g, first in enumerate(group):
        s = sun[lit_times[first]]
        cos = normals @ s
        facing = cos > 0.0
        if not facing.any():
            continue
        start = start_base[facing]
        _, which = scene.nearest(start, np.broadcast_to(s, start.shape))
        blocked = which >= 0
        # A convex part cannot shade its own lit side: a hit on it is a grazing ray's rounding, not a shadow.
        blocked &= ~(convex[facing] & (which == own_part[facing]))
        light = weights[facing] * cos[facing]
        total = np.bincount(owner[facing], weights=light, minlength=len(order))
        shaded = np.bincount(owner[facing], weights=light * blocked, minlength=len(order))
        fraction = np.ones(len(order))
        has = total > 0.0
        fraction[has] = 1.0 - shaded[has] / total[has]
        times = lit_times[inverse == g]
        for j, k in enumerate(order):
            if has[j]:
                lit[times, k] = fraction[j]
                if fraction[j] < 1.0:
                    worst[k] = max(worst.get(k, 0.0), 1.0 - float(fraction[j]))
    return len(group)


def planet_fractions(model, geometry, nadir_b: np.ndarray, half_angle_rad: np.ndarray, samples: int = 64,
                     arrays: bool = False, poses: Poses | None = None) -> Shading:
    """The part of the planet's disc each of ``geometry``'s facets sees
    past other parts (RT-01), per recorded time: ``nadir_b`` (n, 3) the
    unit direction to the planet's centre in the body frame,
    ``half_angle_rad`` (n,) its angular radius. Each sample point casts
    :data:`PLANET_DIRECTIONS` rays spread evenly over the disc; a ray
    counts by its cosine on the face. 1 where nothing hides the planet
    (and for a face that does not see it). ``poses``: the driven arrays at
    their recorded poses, to :data:`PLANET_STEP_DEG` (MA-01)."""
    facets = geometry.facets
    n = len(nadir_b)
    visible = np.ones((n, len(facets)))
    posed = arrays and poses is not None and bool(poses.drive_rad)
    scene = _scene(model, geometry, arrays, posed)
    count = max(8, samples // 4)  # fewer points than for the Sun: each casts PLANET_DIRECTIONS rays
    if (len(scene.parts) < 2 and not posed) or not n:
        return Shading(visible, 0, count)
    sampled = _samples(scene, facets, count)
    nadir = np.asarray(nadir_b, float)
    nadir = nadir / np.linalg.norm(nadir, axis=1)[:, None]
    half = np.asarray(half_angle_rad, float)
    worst: dict = {}
    if not posed:
        if not sampled:
            return Shading(visible, 0, count)
        directions = _hide(scene, facets, sampled, nadir, half, np.arange(n), visible, worst)
        return Shading(visible, directions, count, worst)
    index, found = poses.grouped(PLANET_STEP_DEG)
    directions = 0
    for p, pose in enumerate(found):
        times = np.nonzero(index == p)[0]
        scene_p = _posed(scene, geometry, pose)
        sampled_p = _posed_samples(sampled, scene_p, facets, count, set(pose))
        if len(times) and sampled_p:
            directions += _hide(scene_p, facets, sampled_p, nadir, half, times, visible, worst)
    return Shading(visible, directions, count, worst)


def _hide(scene, facets, sampled: dict, nadir: np.ndarray, half: np.ndarray, times_in: np.ndarray,
          visible: np.ndarray, worst: dict) -> int:
    """Fill ``visible`` and ``worst`` at ``times_in``
    (:func:`planet_fractions`) by casting from ``sampled`` in ``scene``;
    the number of nadir directions cast."""
    order, normals, weights, owner, own_part, convex, start_base = _cast_arrays(scene, facets, sampled)
    keys = np.round(nadir[times_in] / math.radians(PLANET_STEP_DEG)).astype(np.int64)
    _, group, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.ravel()
    for g, first in enumerate(group):
        total = np.zeros(len(order))
        shaded = np.zeros(len(order))
        at = times_in[first]
        for d in raycast.cone_directions(nadir[at], float(half[at]), PLANET_DIRECTIONS):
            cos = normals @ d
            facing = cos > 0.0
            if not facing.any():
                continue
            start = start_base[facing]
            _, which = scene.nearest(start, np.broadcast_to(d, start.shape))
            blocked = (which >= 0) & ~(convex[facing] & (which == own_part[facing]))
            light = weights[facing] * cos[facing]
            total += np.bincount(owner[facing], weights=light, minlength=len(order))
            shaded += np.bincount(owner[facing], weights=light * blocked, minlength=len(order))
        has = total > 0.0
        fraction = np.ones(len(order))
        fraction[has] = 1.0 - shaded[has] / total[has]
        times = times_in[inverse == g]
        for j, k in enumerate(order):
            if has[j]:
                visible[times, k] = fraction[j]
                if fraction[j] < 1.0:
                    worst[k] = max(worst.get(k, 0.0), 1.0 - float(fraction[j]))
    return len(group)


def _cosine_directions(normals: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """One cosine-distributed direction about each unit normal (Malley's
    method: uniform on the disk, lifted to the hemisphere)."""
    count = len(normals)
    r = np.sqrt(rng.random(count))
    phi = 2.0 * math.pi * rng.random(count)
    x, y = r * np.cos(phi), r * np.sin(phi)
    z = np.sqrt(np.clip(1.0 - x * x - y * y, 0.0, None))
    helper = np.where(np.abs(normals[:, :1]) < 0.9, np.array([[1.0, 0.0, 0.0]]), np.array([[0.0, 1.0, 0.0]]))
    u = np.cross(normals, helper)
    u /= np.linalg.norm(u, axis=1)[:, None]
    v = np.cross(normals, u)
    return x[:, None] * u + y[:, None] * v + z[:, None] * normals


def _hit_facets(hits: np.ndarray, part_samples: tuple) -> np.ndarray:
    """The facet each hit point on one part lies on: the facet of the
    nearest of that part's sample points."""
    points, owners = part_samples
    out = np.empty(len(hits), dtype=np.int64)
    chunk = max(1, 2_000_000 // max(len(points), 1))
    for start in range(0, len(hits), chunk):
        block = hits[start:start + chunk]
        d2 = ((block[:, None, :] - points[None, :, :]) ** 2).sum(axis=2)
        out[start:start + chunk] = owners[np.argmin(d2, axis=1)]
    return out


def view_factors(model, geometry, rays: int = 4000, seed: int = SEED, arrays: bool = False,
                 poses: Poses | None = None) -> ViewFactors:
    """The facet-to-facet :class:`ViewFactors` of ``geometry`` (of 3D
    model ``model``) with about
    ``rays`` rays per facet (module docstring); ``arrays`` as for
    :func:`lit_fractions`. ``poses``: the driven arrays too, the factors
    of each pose (to :data:`VIEW_POSE_STEP_DEG`) averaged by the share of
    the recorded times the arrays spend there (MA-03)."""
    facets = geometry.facets
    if getattr(geometry, "mesh", None) is not None:
        raise RadiationError("ray-traced exchange works on whole faces: it is not available for a meshed model "
                             "(turn exchange off, or make the nodes lumped); ray-traced shading works per element")
    f = len(facets)
    posed = arrays and poses is not None and bool(poses.drive_rad)
    scene = _scene(model, geometry, arrays, posed)
    count = max(16, rays // _PER_POINT)
    sampled = _samples(scene, facets, count)
    if not posed:
        if not sampled:
            return ViewFactors(np.zeros((f, f)), np.zeros(f, dtype=bool), rays, 0.0)
        matrix, traced, error = _factors(scene, facets, sampled, np.random.default_rng(seed))
        return ViewFactors(matrix, traced, rays, error)
    index, found = poses.grouped(VIEW_POSE_STEP_DEG)
    share = np.bincount(index, minlength=len(found)) / max(len(index), 1)
    matrix, traced, error = np.zeros((f, f)), np.zeros(f, dtype=bool), 0.0
    for p, pose in enumerate(found):
        scene_p = _posed(scene, geometry, pose)
        sampled_p = _posed_samples(sampled, scene_p, facets, count, set(pose))
        if not sampled_p or share[p] <= 0.0:
            continue
        m, t, e = _factors(scene_p, facets, sampled_p, np.random.default_rng(seed))
        matrix += share[p] * m
        traced |= t
        error = max(error, e)
    return ViewFactors(matrix, traced, rays, error)


_PER_POINT = 4  # view-factor rays per sample point


def _factors(scene, facets, sampled: dict, rng: np.random.Generator) -> tuple:
    """``(matrix, traced, standard error)`` of the view factors from the
    ``sampled`` facets in ``scene`` (:func:`view_factors`)."""
    f = len(facets)
    matrix = np.zeros((f, f))
    traced = np.zeros(f, dtype=bool)
    per_point = _PER_POINT
    by_part: dict = {}
    for k, (points, _normals, _weights) in sampled.items():
        by_part.setdefault(scene.index(facets[k].part), []).append((points, np.full(len(points), k)))
    part_samples = {p: (np.concatenate([a for a, _ in items]), np.concatenate([b for _, b in items]))
                    for p, items in by_part.items()}
    worst_error = 0.0
    for k, (points, normals, weights) in sampled.items():
        traced[k] = True
        origins = np.repeat(points + normals * (_OFFSET * scene.epsilon_m), per_point, axis=0)
        normal_rays = np.repeat(normals, per_point, axis=0)
        share = np.repeat(weights / weights.sum(), per_point) / per_point
        directions = _cosine_directions(normal_rays, rng)
        part = scene.parts[scene.index(facets[k].part)]
        exclude = () if part.shape == "mesh" else (part.name,)
        distance, which = scene.nearest(origins, directions, exclude)
        hit = which >= 0
        for p in np.unique(which[hit]):
            mask = which == p
            if p not in part_samples:
                continue  # a part with no traced faces: lost to space
            ends = origins[mask] + directions[mask] * distance[mask][:, None]
            targets = _hit_facets(ends, part_samples[p])
            np.add.at(matrix[k], targets, share[mask])
        space = 1.0 - float(matrix[k].sum())
        worst_error = max(worst_error, math.sqrt(max(space * (1.0 - space), 0.0) / len(origins)))
    return matrix, traced, worst_error


@dataclass
class Exchange:
    """What the exchange did to a network: each node's share of its
    emission that reaches space, the links it added."""

    space_share: dict  # node name -> [-]
    links: list  # (node a, node b, eA [m^2])


def apply_exchange(network, factors: ViewFactors):
    """``(network, Exchange)``: ``network`` with each facet's emission to
    space cut to its Gebhart share ``B_space`` and a radiative link between
    every two nodes whose faces exchange heat (module docstring)."""
    from .network import Link

    facets = network.facets
    if not facets:
        return network, Exchange({}, [])
    geo = np.array([fo.facet for fo in facets])
    traced = factors.traced[geo]
    eps = np.array([fo.emissivity for fo in facets])
    area = np.array([fo.area_m2 for fo in facets])
    f_matrix = factors.matrix[np.ix_(geo, geo)]
    f_matrix[~traced, :] = 0.0
    f_space = np.clip(1.0 - f_matrix.sum(axis=1), 0.0, 1.0)
    reflect = 1.0 - eps
    system = np.eye(len(facets)) - f_matrix * reflect[None, :]
    rhs = np.column_stack([f_matrix * eps[None, :], f_space])
    try:
        gebhart = np.linalg.solve(system, rhs)
    except np.linalg.LinAlgError as exc:
        raise RadiationError(f"the exchange between faces could not be solved: {exc}") from exc
    b_faces, b_space = gebhart[:, :-1], np.clip(gebhart[:, -1], 0.0, 1.0)
    new_facets = [dataclasses.replace(fo, space_view=float(b_space[k])) for k, fo in enumerate(facets)]
    m = len(network.names)
    node_of = np.array([fo.node for fo in facets])
    coupling = np.zeros((m, m))
    exchange_area = (eps * area)[:, None] * b_faces
    np.add.at(coupling, (node_of[:, None].repeat(len(facets), 1), node_of[None, :].repeat(len(facets), 0)),
              exchange_area)
    links, added = list(network.links), []
    for i in range(m):
        for j in range(i + 1, m):
            value = 0.5 * (coupling[i, j] + coupling[j, i])
            if value > _MIN_LINK_M2:
                name_i, name_j = network.names[i], network.names[j]
                links.append(Link(f"view {name_i}-{name_j}", i, j, float(value), "ray-traced view factors"))
                added.append((name_i, name_j, float(value)))
    emitted = np.zeros(m)
    to_space = np.zeros(m)
    np.add.at(emitted, node_of, eps * area)
    np.add.at(to_space, node_of, eps * area * b_space)
    share = {network.names[i]: float(to_space[i] / emitted[i]) for i in range(m) if emitted[i] > 0.0}
    return dataclasses.replace(network, facets=new_facets, links=links), Exchange(share, added)


@dataclass(frozen=True)
class Inner:
    """What :func:`inner_exchange` added: per holder, the parts inside it
    and the links ``(a, b, eA [m^2])``; parts left out, with why."""

    holders: dict = field(default_factory=dict)  # holder part -> [parts inside]
    links: list = field(default_factory=list)
    left_out: list = field(default_factory=list)  # (part, why)
    assumed: list = field(default_factory=list)  # parts given the wall's emissivity


def _part_area_m2(geometry, name: str) -> float:
    derived = next((p for p in geometry.derived.parts if p.name == name), None)
    if derived is None or derived.mesh is None or not len(derived.mesh.triangles):
        return 0.0
    a, b, c = derived.mesh.corners()
    return float(0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1).sum())


def _star_links(inside: list, wall: dict, emissivity: float) -> dict:
    """``{(i, j): eA [m^2]}`` of one holder's radiosity star (module
    docstring): ``inside`` ``[(part, node, eps A)]``, ``wall`` ``{node:
    area}`` of the holder's faces, ``emissivity`` the wall's."""
    wall_area = sum(wall.values())
    g_wall = math.inf if emissivity >= 1.0 else emissivity * wall_area / (1.0 - emissivity)
    total = sum(g for _p, _i, g in inside) + g_wall
    pairs: dict[tuple[int, int], float] = {}

    def add(i: int, j: int, value: float) -> None:
        if i != j:
            key = (min(i, j), max(i, j))
            pairs[key] = pairs.get(key, 0.0) + value

    for k, (_p, i, g) in enumerate(inside):
        to_wall = g if math.isinf(g_wall) else g * g_wall / total
        for j, a in wall.items():
            add(i, j, to_wall * a / wall_area)
        if not math.isinf(g_wall):
            for _q, i2, g2 in inside[k + 1:]:
                add(i, i2, g * g2 / total)
    return pairs


def inner_exchange(network, spacecraft, thermal, geometry, emissivity: float, materials=()):
    """``(network, Inner)``: ``network`` with radiative links between the
    parts inside each holder, and from each to the holder's faces, for an
    inner wall of ``emissivity`` (module docstring). A part inside takes
    its 3D-model material's emissivity, else the wall's."""
    from . import library
    from .geometry import enclosures
    from .network import Link

    model = spacecraft.model
    if model is None:
        return network, Inner()
    held: dict[str, list[str]] = {}
    for part, holder in enclosures(model, geometry).items():
        held.setdefault(holder, []).append(part)
    node_of_part = {part: node.name for node in thermal.nodes for part in node.parts}
    parts = {p.name: p for p in model.parts}
    links, added, left_out, assumed, holders = list(network.links), [], [], [], {}
    faces_of: dict[str, dict[int, float]] = {}
    for fo in network.facets:
        owner = geometry.facets[fo.facet].part
        faces_of.setdefault(owner, {})
        faces_of[owner][fo.node] = faces_of[owner].get(fo.node, 0.0) + fo.area_m2
    for holder in sorted(held):
        wall = faces_of.get(holder)
        if not wall:
            left_out.extend((part, f"its holder {holder} has no faces in a node") for part in held[holder])
            continue
        inside = []  # (part, node index, conductance eps A)
        for part in sorted(held[holder]):
            node = node_of_part.get(part)
            area = _part_area_m2(geometry, part)
            if node is None or node not in network.names or area <= 0.0:
                left_out.append((part, "it is in no node" if node is None or node not in network.names
                                 else "it has no surface in the 3D model"))
                continue
            found = library.emissivity(parts[part].material, materials) if parts[part].material else None
            if found is None:
                assumed.append(part)
            inside.append((part, network.index(node), (emissivity if found is None else float(found.value)) * area))
        if not inside:
            continue
        holders[holder] = [p for p, _i, _g in inside]
        for (i, j), value in sorted(_star_links(inside, wall, emissivity).items()):
            if value > _MIN_LINK_M2:
                a, b = network.names[i], network.names[j]
                links.append(Link(f"inner {a}-{b}", i, j, float(value), "inner exchange"))
                added.append((a, b, float(value)))
    return dataclasses.replace(network, links=links), Inner(holders, added, left_out, assumed)
