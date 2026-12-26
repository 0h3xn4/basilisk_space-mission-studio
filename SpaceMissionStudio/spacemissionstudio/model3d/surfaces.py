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

"""The flat plates (facets) drag and solar radiation pressure act on,
taken from a model's outer faces.

A shape's faces come from :func:`.shapes.faces`, placed in the body
frame. An imported mesh has no named faces: its triangles are grouped into
plates by plane, each group one facet with the summed area, the
area-weighted centroid and the area-weighted mean normal. Triangles share a
group when their unit normals round to the same multiple of
``NORMAL_STEP`` per component (about 0.6 deg) and their planes' distances
from the origin to the same multiple of ``PLANE_STEP_M``. A curved
surface therefore gives one plate per flat triangle strip: an imported
cylinder of 32 sides gives 34 plates.

Basilisk's facet effectors treat every plate as exposed whenever it faces
the flow or the Sun: one part shading another is not modelled. Faces that
touch another part (a box mounted flat on the bus) can be left out per
part (``excluded_faces``).
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from .geometry import Mesh, triangle_areas_and_normals
from .shapes import Face

NORMAL_STEP = 0.01  # [-] per unit-normal component
PLANE_STEP_M = 1.0e-3  # [m]
MAX_FACETS = 200


def placed_faces(local_faces: Sequence[Face], rotation: np.ndarray, position_m) -> list[Face]:
    """Local faces moved into the body frame."""
    r = np.asarray(rotation, dtype=float)
    p = np.asarray(position_m, dtype=float)
    return [Face(f.name, f.group, f.area_m2, r @ f.normal, r @ f.centroid_m + p) for f in local_faces]


def mesh_faces(mesh: Mesh) -> list[Face]:
    """A mesh's triangles grouped into plane faces (see the module
    docstring), largest first."""
    areas, normals, centroids = triangle_areas_and_normals(mesh)
    keep = areas > 0.0
    areas, normals, centroids = areas[keep], normals[keep], centroids[keep]
    if len(areas) == 0:
        return []
    offsets = np.einsum("mi,mi->m", normals, centroids)
    keys = np.column_stack([np.round(normals / NORMAL_STEP), np.round(offsets / PLANE_STEP_M)]).astype(np.int64)
    _, group_of = np.unique(keys, axis=0, return_inverse=True)
    group_of = group_of.reshape(-1)
    count = int(group_of.max()) + 1
    area = np.bincount(group_of, weights=areas, minlength=count)
    moment = np.column_stack([np.bincount(group_of, weights=areas * centroids[:, k], minlength=count) for k in range(3)])
    normal_sum = np.column_stack([np.bincount(group_of, weights=areas * normals[:, k], minlength=count)
                                  for k in range(3)])
    order = np.argsort(-area, kind="stable")
    faces = []
    for rank, g in enumerate(order):
        normal = normal_sum[g] / np.linalg.norm(normal_sum[g])
        faces.append(Face(f"plane {rank + 1}", direction_group(normal), float(area[g]), normal, moment[g] / area[g]))
    return faces


def direction_group(normal) -> str:
    """The face group of a mesh face (``MESH_FACE_GROUPS``, model editor
    review slice S14, decision OP-1): the part-frame axis its normal
    ``normal`` points along most, with its sign. A tie goes to x, then y."""
    n = np.asarray(normal, dtype=float)
    axis = int(np.argmax(np.abs(n) - 1.0e-9 * np.arange(3)))  # the first of equal components wins
    return ("+" if n[axis] >= 0.0 else "-") + "xyz"[axis]


def mesh_face_groups(mesh: Mesh):
    """For each triangle of ``mesh``, the index ``k`` of the face ``plane
    k + 1`` :func:`mesh_faces` puts it in (-1 for a triangle of no area):
    how the ray casting samples a mesh's faces."""
    areas, normals, centroids = triangle_areas_and_normals(mesh)
    result = np.full(len(areas), -1, dtype=np.int64)
    keep = np.nonzero(areas > 0.0)[0]
    if len(keep) == 0:
        return result
    normals, centroids, kept_areas = normals[keep], centroids[keep], areas[keep]
    offsets = np.einsum("mi,mi->m", normals, centroids)
    keys = np.column_stack([np.round(normals / NORMAL_STEP), np.round(offsets / PLANE_STEP_M)]).astype(np.int64)
    _, group_of = np.unique(keys, axis=0, return_inverse=True)
    group_of = group_of.reshape(-1)
    area = np.bincount(group_of, weights=kept_areas, minlength=int(group_of.max()) + 1)
    rank = np.empty(len(area), dtype=np.int64)
    rank[np.argsort(-area, kind="stable")] = np.arange(len(area))
    result[keep] = rank[group_of]
    return result


def projected_area_m2(faces: Sequence[Face], direction) -> float:
    """The area the faces present to a flow (or light) arriving against
    ``direction``: the sum of ``A * cos`` over faces turned toward it.
    ``direction`` is where the viewer stands, e.g. ``[1, 0, 0]`` for the
    view from +x."""
    d = np.asarray(direction, dtype=float)
    d = d / np.linalg.norm(d)
    return float(sum(f.area_m2 * max(0.0, float(f.normal @ d)) for f in faces))
