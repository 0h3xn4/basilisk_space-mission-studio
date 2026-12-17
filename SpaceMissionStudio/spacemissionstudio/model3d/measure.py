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

"""Measuring and checking a derived model (model editor review slice S6,
finding ME-06's "overlap and inward facets are not checked").

- :func:`distance`: the shortest distance between two parts' surfaces,
  with the two closest points: exact for triangle meshes (every vertex
  against every triangle, both ways, and every edge against every edge).
- :func:`bounding_box`: the extent of the whole model or of one part.
- :func:`check`: warnings for parts that overlap (one part's surface
  passes through the other's, or reaches into a closed other), for a part
  inside another whose faces still count as facets (an inner part is
  fine otherwise: a tank in the bus), and for closed mesh parts wound inside out (their facet normals point
  inward, so drag and solar pressure would push the wrong way).

Pure ``numpy``. The checks only warn: they change no derived value. The
work grows with the product of the two parts' triangle counts, so very
detailed pairs are measured from their vertices only, and said to be
(:attr:`Distance.exact` False; :data:`MAX_PAIR_WORK`).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .geometry import Mesh

# Pairs of (element, element) one exact measurement may test. Above it the
# distance comes from the vertices alone (a 389k-triangle CAD export against
# a box is still exact: 389k x 12).
MAX_PAIR_WORK = 20_000_000
# Pairs tested per numpy step: bounds the memory of one step (~0.5 GB at worst).
_CHUNK = 400_000
# Vertices of each mesh whose nearest pair bounds a distance from above, before the exact measurement.
_BOUND_SAMPLES = 1000
# Parts closer than this touch, they do not overlap (a panel against the bus face).
TOUCH_TOLERANCE_M = 1.0e-6  # [m]


@dataclass(frozen=True)
class Distance:
    """The shortest distance between two surfaces [m], a closest point on
    each (body frame) and whether it is exact (False: from the vertices
    only, see :data:`MAX_PAIR_WORK`)."""

    distance_m: float
    point_a: tuple[float, float, float]
    point_b: tuple[float, float, float]
    exact: bool = True

    @property
    def delta_m(self) -> tuple[float, float, float]:
        """``point_b - point_a`` [m], per body axis."""
        return tuple(float(b - a) for a, b in zip(self.point_a, self.point_b))


@dataclass(frozen=True)
class Box:
    """An axis-aligned box in the body frame: its two corners [m]."""

    low: tuple[float, float, float]
    high: tuple[float, float, float]

    @property
    def size_m(self) -> tuple[float, float, float]:
        return tuple(float(h - lo) for lo, h in zip(self.low, self.high))

    @property
    def center_m(self) -> tuple[float, float, float]:
        return tuple(float(0.5 * (h + lo)) for lo, h in zip(self.low, self.high))


def _closest_on_triangles(p: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Per row, the point of triangle ``(a, b, c)`` closest to ``p`` (all
    (N, 3)): Ericson, Real-Time Collision Detection, 5.1.5, vectorised."""
    ab, ac, ap = b - a, c - a, p - a
    d1 = np.einsum("ij,ij->i", ab, ap)
    d2 = np.einsum("ij,ij->i", ac, ap)
    bp = p - b
    d3 = np.einsum("ij,ij->i", ab, bp)
    d4 = np.einsum("ij,ij->i", ac, bp)
    cp = p - c
    d5 = np.einsum("ij,ij->i", ab, cp)
    d6 = np.einsum("ij,ij->i", ac, cp)
    va = d3 * d6 - d5 * d4
    vb = d5 * d2 - d1 * d6
    vc = d1 * d4 - d3 * d2
    with np.errstate(divide="ignore", invalid="ignore"):
        denom = va + vb + vc
        v = np.where(denom != 0.0, vb / denom, 0.0)
        w = np.where(denom != 0.0, vc / denom, 0.0)
        result = a + ab * v[:, None] + ac * w[:, None]  # inside the face
        # Edge regions, then vertex regions (later assignments win, as in Ericson's order reversed).
        t_bc = np.clip((d4 - d3) / ((d4 - d3) + (d5 - d6)), 0.0, 1.0)
        on_bc = (va <= 0.0) & ((d4 - d3) >= 0.0) & ((d5 - d6) >= 0.0)
        result = np.where(on_bc[:, None], b + (c - b) * t_bc[:, None], result)
        t_ac = np.clip(d2 / (d2 - d6), 0.0, 1.0)
        on_ac = (vb <= 0.0) & (d2 >= 0.0) & (d6 <= 0.0)
        result = np.where(on_ac[:, None], a + ac * t_ac[:, None], result)
        t_ab = np.clip(d1 / (d1 - d3), 0.0, 1.0)
        on_ab = (vc <= 0.0) & (d1 >= 0.0) & (d3 <= 0.0)
        result = np.where(on_ab[:, None], a + ab * t_ab[:, None], result)
    result = np.where(((d6 >= 0.0) & (d5 <= d6))[:, None], c, result)
    result = np.where(((d3 >= 0.0) & (d4 <= d3))[:, None], b, result)
    result = np.where(((d1 <= 0.0) & (d2 <= 0.0))[:, None], a, result)
    return result


def _closest_between_segments(p1, q1, p2, q2):
    """Per row, the closest points of segments ``p1-q1`` and ``p2-q2``
    (Ericson 5.1.9, vectorised): ``(points on the first, on the second)``."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a = np.einsum("ij,ij->i", d1, d1)
    e = np.einsum("ij,ij->i", d2, d2)
    f = np.einsum("ij,ij->i", d2, r)
    c = np.einsum("ij,ij->i", d1, r)
    b = np.einsum("ij,ij->i", d1, d2)
    with np.errstate(divide="ignore", invalid="ignore"):
        denom = a * e - b * b
        s = np.where(denom > 1.0e-30, np.clip((b * f - c * e) / denom, 0.0, 1.0), 0.0)
        s = np.where(a > 1.0e-30, s, 0.0)
        t = np.where(e > 1.0e-30, (b * s + f) / e, 0.0)
        below, above = t < 0.0, t > 1.0
        t = np.clip(t, 0.0, 1.0)
        s = np.where(below & (a > 1.0e-30), np.clip(-c / a, 0.0, 1.0), s)
        s = np.where(above & (a > 1.0e-30), np.clip((b - c) / a, 0.0, 1.0), s)
    return p1 + d1 * s[:, None], p2 + d2 * t[:, None]


def _edges(mesh: Mesh) -> np.ndarray:
    """Each undirected edge once: (E, 2) vertex indices."""
    t = mesh.triangles
    edges = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    return np.unique(edges, axis=0)


def _pairs(n: int, m: int):
    """Index pairs (i, j) for every i < n and j < m, in chunks of about
    :data:`_CHUNK` pairs."""
    rows = max(1, _CHUNK // max(m, 1))
    for start in range(0, n, rows):
        i = np.repeat(np.arange(start, min(n, start + rows)), m)
        j = np.tile(np.arange(m), min(n, start + rows) - start)
        yield i, j


def _best(best, points_a, points_b):
    d = np.einsum("ij,ij->i", points_b - points_a, points_b - points_a)
    k = int(np.argmin(d))
    if best is None or d[k] < best[0]:
        return float(d[k]), points_a[k], points_b[k]
    return best


def _vertices_to_triangles(points: np.ndarray, mesh: Mesh, best, flip: bool):
    a, b, c = mesh.corners()
    for i, j in _pairs(len(points), len(a)):
        closest = _closest_on_triangles(points[i], a[j], b[j], c[j])
        best = _best(best, closest, points[i]) if flip else _best(best, points[i], closest)
    return best


def distance(mesh_a: Mesh, mesh_b: Mesh) -> Distance:
    """The shortest distance between the surfaces of ``mesh_a`` and
    ``mesh_b`` (body frame), see the module docstring. Two surfaces that
    cross or touch are 0 apart; one part inside another is the distance
    between their surfaces, not 0 (:func:`check` reports it)."""
    if len(mesh_a.triangles) == 0 or len(mesh_b.triangles) == 0:
        raise ValueError("a part with no surface has no distance")
    mesh_a, mesh_b = _near_parts(mesh_a, mesh_b)
    va, vb = mesh_a.vertices, mesh_b.vertices
    ea, eb = _edges(mesh_a), _edges(mesh_b)
    work = len(va) * len(mesh_b.triangles) + len(vb) * len(mesh_a.triangles) + len(ea) * len(eb)
    if work > MAX_PAIR_WORK:
        best = None
        step = max(1, int(np.ceil(np.sqrt(len(va) * len(vb) / MAX_PAIR_WORK))))
        sample_a, sample_b = va[::step], vb[::step]
        for i, j in _pairs(len(sample_a), len(sample_b)):
            best = _best(best, sample_a[i], sample_b[j])
        return Distance(float(np.sqrt(best[0])), tuple(map(float, best[1])), tuple(map(float, best[2])), False)
    if _surfaces_cross(mesh_a, mesh_b):
        point = _crossing_point(mesh_a, mesh_b)
        return Distance(0.0, point, point)
    best = _vertices_to_triangles(va, mesh_b, None, flip=False)
    best = _vertices_to_triangles(vb, mesh_a, best, flip=True)
    for i, j in _pairs(len(ea), len(eb)):
        on_a, on_b = _closest_between_segments(va[ea[i, 0]], va[ea[i, 1]], vb[eb[j, 0]], vb[eb[j, 1]])
        best = _best(best, on_a, on_b)
    return Distance(float(np.sqrt(best[0])), tuple(map(float, best[1])), tuple(map(float, best[2])))


def _near_parts(mesh_a: Mesh, mesh_b: Mesh) -> tuple[Mesh, Mesh]:
    """Each mesh cut down to the triangles that can hold its closest point
    to the other (review ME-10: a 192 720-triangle hull against a 12-triangle
    cap took 4 s). Two vertices, one of each, bound the distance from
    above by ``bound``; a closest point, or a crossing, lies in a triangle
    whose box comes within ``bound`` of the other mesh's box, so the rest
    can go and the measurement stays exact. A mesh that keeps every
    triangle is returned as it is."""
    corners_a, corners_b = mesh_a.triangles.reshape(-1), mesh_b.triangles.reshape(-1)  # on the surfaces
    sample_a = mesh_a.vertices[corners_a[::max(1, len(corners_a) // _BOUND_SAMPLES)]]
    sample_b = mesh_b.vertices[corners_b[::max(1, len(corners_b) // _BOUND_SAMPLES)]]
    best = None
    for i, j in _pairs(len(sample_a), len(sample_b)):
        best = _best(best, sample_a[i], sample_b[j])
    bound = float(np.sqrt(best[0])) * (1.0 + 1.0e-9) + TOUCH_TOLERANCE_M  # [m]
    box_a, box_b = bounding_box([mesh_a]), bounding_box([mesh_b])
    return _within(mesh_a, box_b, bound), _within(mesh_b, box_a, bound)


def _within(mesh: Mesh, box: Box, margin_m: float) -> Mesh:
    """``mesh``'s triangles whose boxes come within ``margin_m`` of ``box``,
    with only the vertices they use."""
    a, b, c = mesh.corners()
    low = np.minimum(np.minimum(a, b), c)
    high = np.maximum(np.maximum(a, b), c)
    keep = np.all((low <= np.asarray(box.high) + margin_m) & (high >= np.asarray(box.low) - margin_m), axis=1)
    if keep.all():
        return mesh
    triangles = mesh.triangles[keep]
    used, inverse = np.unique(triangles, return_inverse=True)
    return Mesh(mesh.vertices[used], inverse.reshape(-1, 3))


def _segment_hits(p: np.ndarray, q: np.ndarray, mesh: Mesh):
    """For each pair (segment k, triangle j) that intersect: ``(k, points)``.
    Möller-Trumbore on the segment ``p + t (q - p)``, 0 <= t <= 1; a
    segment lying in a triangle's plane does not count (touching)."""
    a, b, c = mesh.corners()
    hits_k, hits_points = [], []
    for i, j in _pairs(len(p), len(a)):
        direction = q[i] - p[i]
        e1, e2 = b[j] - a[j], c[j] - a[j]
        h = np.cross(direction, e2)
        det = np.einsum("ij,ij->i", e1, h)
        scale = np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1) * np.linalg.norm(direction, axis=1)
        usable = np.abs(det) > 1.0e-9 * np.maximum(scale, 1.0e-300)
        with np.errstate(divide="ignore", invalid="ignore"):
            inv = np.where(usable, 1.0 / det, 0.0)
            s = p[i] - a[j]
            u = inv * np.einsum("ij,ij->i", s, h)
            qv = np.cross(s, e1)
            v = inv * np.einsum("ij,ij->i", direction, qv)
            t = inv * np.einsum("ij,ij->i", e2, qv)
        # Strictly inside the triangle and the segment, by a margin: a corner on a face is touching.
        eps = 1.0e-9
        hit = usable & (u > eps) & (v > eps) & (u + v < 1.0 - eps) & (t > eps) & (t < 1.0 - eps)
        if hit.any():
            hits_k.append(i[hit])
            hits_points.append(p[i][hit] + direction[hit] * t[hit][:, None])
    if not hits_k:
        return np.zeros(0, dtype=np.int64), np.zeros((0, 3))
    return np.concatenate(hits_k), np.concatenate(hits_points)


def _surfaces_cross(mesh_a: Mesh, mesh_b: Mesh) -> bool:
    """Whether an edge of one mesh passes through a triangle of the other
    (strictly: touching faces do not cross)."""
    for first, second in ((mesh_a, mesh_b), (mesh_b, mesh_a)):
        edges = _edges(first)
        k, _ = _segment_hits(first.vertices[edges[:, 0]], first.vertices[edges[:, 1]], second)
        if len(k):
            return True
    return False


def _crossing_point(mesh_a: Mesh, mesh_b: Mesh) -> tuple[float, float, float]:
    for first, second in ((mesh_a, mesh_b), (mesh_b, mesh_a)):
        edges = _edges(first)
        _, points = _segment_hits(first.vertices[edges[:, 0]], first.vertices[edges[:, 1]], second)
        if len(points):
            return tuple(float(v) for v in points[0])
    raise ValueError("the surfaces do not cross")


def winding_numbers(points: np.ndarray, mesh: Mesh) -> np.ndarray:
    """The generalised winding number of each point (N, 3) about a mesh:
    about 1 inside a closed, outward-wound surface, 0 outside, -1 inside
    one wound inside out (Van Oosterom and Strackee's solid angle)."""
    a, b, c = mesh.corners()
    total = np.zeros(len(points))
    for i, j in _pairs(len(points), len(a)):
        ra, rb, rc = a[j] - points[i], b[j] - points[i], c[j] - points[i]
        la, lb, lc = (np.linalg.norm(r, axis=1) for r in (ra, rb, rc))
        numerator = np.einsum("ij,ij->i", ra, np.cross(rb, rc))
        denominator = (la * lb * lc + np.einsum("ij,ij->i", ra, rb) * lc + np.einsum("ij,ij->i", rb, rc) * la
                       + np.einsum("ij,ij->i", rc, ra) * lb)
        np.add.at(total, i, 2.0 * np.arctan2(numerator, denominator))
    return total / (4.0 * np.pi)


def signed_volume_m3(mesh: Mesh) -> float:
    """The volume a mesh encloses, negative when it is wound inside out
    [m^3]; only meaningful for a closed mesh."""
    a, b, c = mesh.corners()
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def bounding_box(meshes) -> Box | None:
    """The box around ``meshes`` (an iterable of :class:`Mesh`), or None
    when none has a vertex."""
    meshes = [m for m in meshes if m is not None and len(m.vertices)]
    if not meshes:
        return None
    low = np.min([m.vertices.min(axis=0) for m in meshes], axis=0)
    high = np.max([m.vertices.max(axis=0) for m in meshes], axis=0)
    return Box(tuple(map(float, low)), tuple(map(float, high)))


def _boxes_meet(first: Box, second: Box, margin: float) -> bool:
    return all(lo1 <= hi2 + margin and lo2 <= hi1 + margin
               for lo1, hi1, lo2, hi2 in zip(first.low, first.high, second.low, second.high))


def _probe_points(mesh: Mesh) -> np.ndarray:
    """Points just inside a closed, outward-wound mesh: each triangle's
    centroid moved a hair (1e-4 of the part's size) against its normal.
    Unlike the vertices, they never lie on a face the part shares with a
    neighbour, so they tell touching from overlapping."""
    a, b, c = mesh.corners()
    normal = np.cross(b - a, c - a)
    length = np.linalg.norm(normal, axis=1)
    keep = length > 0.0
    low, high = mesh.bounds()
    step = max(1.0e-4 * float(np.linalg.norm(high - low)), 10.0 * TOUCH_TOLERANCE_M)
    centroid = (a + b + c)[keep] / 3.0
    return centroid - normal[keep] / length[keep, None] * step


def _inside(inner: Mesh, outer: Mesh) -> str:
    """How much of the closed ``inner`` lies inside the closed ``outer``:
    ``"all"``, ``"some"`` or ``""``, judged by :func:`_probe_points`."""
    if not outer.is_closed() or not inner.is_closed():
        return ""
    points = _probe_points(inner)
    if len(points) * len(outer.triangles) > MAX_PAIR_WORK:
        return ""
    inside = np.abs(winding_numbers(points, outer)) > 0.75
    return "all" if inside.all() else "some" if inside.any() else ""


def check(derived, parts=None) -> list[str]:
    """Warnings for a :class:`~.model.DerivedModel` (module docstring).
    ``parts`` (the model's :class:`ModelPartConfig` list), when given,
    names which parts are meshes, so only those are checked for inward
    winding (a shape is always wound outward)."""
    built = [(p.name, p.mesh) for p in derived.parts if p.mesh is not None and len(p.mesh.triangles)]
    warnings: list[str] = []
    meshes = {p.name for p in parts if p.shape == "mesh"} if parts is not None else {name for name, _ in built}
    surfaced = {p.name for p in parts if p.in_surface_model} if parts is not None else {name for name, _ in built}
    for name, mesh in built:
        if name in meshes and mesh.is_closed() and signed_volume_m3(mesh) < 0.0:
            warnings.append(f"part {name!r} is wound inside out: its facet normals point inward, so drag and "
                            "solar pressure would push the wrong way (re-export it with outward normals, or "
                            "give it a negative scale on one axis to turn it right side out)")
    boxes = {name: bounding_box([mesh]) for name, mesh in built}
    for k, (name_a, mesh_a) in enumerate(built):
        for name_b, mesh_b in built[k + 1:]:
            if not _boxes_meet(boxes[name_a], boxes[name_b], -TOUCH_TOLERANCE_M):
                continue
            work = len(mesh_a.triangles) * len(mesh_b.triangles) * 3
            if work > MAX_PAIR_WORK:
                continue  # too detailed to check here; Measure gives the distance
            if _surfaces_cross(mesh_a, mesh_b):
                warnings.append(f"parts {name_a!r} and {name_b!r} overlap: their surfaces cross")
                continue
            a_in_b, b_in_a = _inside(mesh_a, mesh_b), _inside(mesh_b, mesh_a)
            if a_in_b == "all" or b_in_a == "all":
                inner, outer = (name_a, name_b) if a_in_b == "all" else (name_b, name_a)
                if inner in surfaced:
                    warnings.append(f"part {inner!r} lies inside part {outer!r} but its faces are in the surface "
                                    "model: they count as exposed to drag and sunlight (untick \"Its outer faces "
                                    "are facets\" for an inner part)")
            elif a_in_b or b_in_a:
                warnings.append(f"parts {name_a!r} and {name_b!r} overlap: one reaches into the other")
    return warnings
