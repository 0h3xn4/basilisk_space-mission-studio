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

Only the outer faces of the 3D model are traced: the typed radiative links
still model what lies inside. Flexible solar arrays are not in the
ray-cast scene (T-37): they shade nothing, are not shaded and radiate to
space as before. Albedo and planetary infrared are not shaded. A ray that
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


def _scene(model, geometry):
    try:
        return raycast.scene_from_model(model, derived=geometry.derived)
    except (ValueError, KeyError, AttributeError) as exc:
        raise RadiationError(f"the 3D model cannot be ray traced: {exc}") from exc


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
        if facet.element >= 0 and not facet.array and facet.part in names:
            by_face.setdefault((facet.part, facet.face), []).append(index)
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
    """facet index -> (points, normals, weights) for every traced facet."""
    if any(f.element >= 0 for f in facets):
        return _element_samples(scene, facets, max(ELEMENT_SAMPLES, count // 8))
    found = {}
    names = set(scene.names)
    for index, facet in enumerate(facets):
        if facet.array or facet.part not in names:
            continue
        try:
            points, normals, weights = scene.face_samples(facet.part, facet.face, count)
        except (ValueError, KeyError, IndexError):
            continue
        if len(points) and float(np.sum(weights)) > 0.0:
            found[index] = (np.asarray(points, float), np.asarray(normals, float), np.asarray(weights, float))
    return found


def _direction_keys(directions: np.ndarray) -> np.ndarray:
    """A key per unit direction: the cell of a grid of about
    :data:`DIRECTION_STEP_DEG` on each axis."""
    scale = 1.0 / math.radians(DIRECTION_STEP_DEG)
    return np.round(directions * scale).astype(np.int64)


def lit_fractions(model, geometry, sun_b: np.ndarray, sunlit: np.ndarray, samples: int = 64) -> Shading:
    """The :class:`Shading` of ``geometry``'s facets (of 3D model ``model``) for Sun directions
    ``sun_b`` ((n, 3) unit, body frame) at the times where ``sunlit`` (n,)
    is positive (in eclipse the lit fraction stays 1: there is no direct
    sunlight to shade)."""
    facets = geometry.facets
    n = len(sun_b)
    lit = np.ones((n, len(facets)))
    scene = _scene(model, geometry)
    if len(scene.parts) < 2:
        return Shading(lit, 0, samples)
    sampled = _samples(scene, facets, samples)
    order = list(sampled)
    if not order:
        return Shading(lit, 0, samples)
    points = np.concatenate([sampled[k][0] for k in order])
    normals = np.concatenate([sampled[k][1] for k in order])
    weights = np.concatenate([sampled[k][2] for k in order])
    owner = np.concatenate([np.full(len(sampled[k][0]), j) for j, k in enumerate(order)])
    own_part = np.array([scene.index(facets[k].part) for k in order])[owner]
    convex = np.array([scene.parts[scene.index(facets[k].part)].shape != "mesh" for k in order])[owner]
    start_base = points + normals * (_OFFSET * scene.epsilon_m)
    sun = np.asarray(sun_b, float)
    sun = sun / np.linalg.norm(sun, axis=1)[:, None]
    lit_times = np.nonzero(np.asarray(sunlit, float) > 0.0)[0]
    worst: dict = {}
    if not len(lit_times):
        return Shading(lit, 0, samples)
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
    return Shading(lit, len(group), samples, worst)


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


def view_factors(model, geometry, rays: int = 4000, seed: int = SEED) -> ViewFactors:
    """The facet-to-facet :class:`ViewFactors` of ``geometry`` (of 3D
    model ``model``) with about
    ``rays`` rays per facet (module docstring)."""
    facets = geometry.facets
    if getattr(geometry, "mesh", None) is not None:
        raise RadiationError("ray-traced exchange works on whole faces: it is not available for a meshed model "
                             "(turn exchange off, or make the nodes lumped); ray-traced shading works per element")
    f = len(facets)
    matrix = np.zeros((f, f))
    traced = np.zeros(f, dtype=bool)
    scene = _scene(model, geometry)
    rng = np.random.default_rng(seed)
    per_point = 4
    sampled = _samples(scene, facets, max(16, rays // per_point))
    if not sampled:
        return ViewFactors(matrix, traced, rays, 0.0)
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
    return ViewFactors(matrix, traced, rays, worst_error)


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
