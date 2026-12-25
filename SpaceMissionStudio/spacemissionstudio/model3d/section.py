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

"""A section through a mesh for the 3D view (model editor review S4,
finding ME-08): the part of a triangle mesh on one side of a plane
normal to a body axis, with the triangles the plane crosses cut along
it, and the cut's outline. Only the view uses it: the facets, the mass
properties and every result stay those of the whole mesh.

:func:`clip` keeps the side where ``x[axis] <= offset`` (or ``>=`` with
``keep_above``). A triangle the plane crosses becomes one or two
triangles that end at the plane, in the same winding, so the outward
normals stay outward. The outline is one segment per crossed triangle.
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np

AXES = ("x", "y", "z")


class Section(NamedTuple):
    """What :func:`clip` keeps: ``vertices`` ``(n, 3)``, ``triangles``
    ``(m, 3)`` (indices into ``vertices``, which holds only the points they
use) and the cut's ``outline``,
    ``(k, 2, 3)`` segment end points in the plane."""

    vertices: np.ndarray
    triangles: np.ndarray
    outline: np.ndarray


def _cut(points: np.ndarray, distances: np.ndarray) -> tuple[list, list]:
    """The polygon of one triangle's ``points`` on the kept side (distance
    <= 0), in order, and the points where its edges cross the plane."""
    kept, crossings = [], []
    for k in range(3):
        a, b = points[k], points[(k + 1) % 3]
        da, db = distances[k], distances[(k + 1) % 3]
        if da <= 0.0:
            kept.append(a)
        if (da < 0.0 < db) or (db < 0.0 < da):
            crossing = a + (da / (da - db)) * (b - a)
            kept.append(crossing)
            crossings.append(crossing)
    return kept, crossings


def clip(vertices, triangles, axis: str, offset_m: float, keep_above: bool = False) -> Section:
    """The mesh (``vertices`` ``(n, 3)`` in m, ``triangles`` ``(m, 3)``)
    on one side of the plane ``x[axis] = offset_m``: the side below it, or
    above it with ``keep_above``. See the module's description."""
    if axis not in AXES:
        raise ValueError(f"axis {axis!r} must be one of {AXES}")
    v = np.asarray(vertices, dtype=float).reshape(-1, 3)
    t = np.asarray(triangles, dtype=int).reshape(-1, 3)
    sign = -1.0 if keep_above else 1.0
    distance = sign * (v[:, AXES.index(axis)] - float(offset_m))  # [m] > 0: on the side left out
    d = distance[t] if len(t) else np.zeros((0, 3))
    inside = d <= 0.0
    whole = inside.all(axis=1)
    crossed = inside.any(axis=1) & ~whole & (d > 0.0).any(axis=1)
    extra_vertices, extra_triangles, outline = [], [], []
    start = len(v)
    for index in np.flatnonzero(crossed):
        polygon, crossings = _cut(v[t[index]], d[index])
        if len(polygon) < 3:
            continue
        first = start + sum(len(p) for p in extra_vertices)
        extra_vertices.append(np.asarray(polygon))
        for k in range(1, len(polygon) - 1):  # a fan keeps the triangle's winding
            extra_triangles.append((first, first + k, first + k + 1))
        if len(crossings) == 2:
            outline.append(crossings)
    all_vertices = np.vstack([v, *extra_vertices]) if extra_vertices else v
    kept = t[whole]
    if extra_triangles:
        kept = np.vstack([kept, np.asarray(extra_triangles, dtype=int)])
    used, kept = np.unique(kept.reshape(-1), return_inverse=True)  # only the vertices the kept triangles use
    return Section(all_vertices[used].reshape(-1, 3), kept.reshape(-1, 3),
                   np.asarray(outline, dtype=float).reshape(-1, 2, 3))
