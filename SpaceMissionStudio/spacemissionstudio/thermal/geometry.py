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
"""The thermal model's geometry, all from the spacecraft's 3D model
(``docs/developer/thermal-design.md``, 2.1):

- :func:`facets`: every outer face of the parts in the surface model, in
  the body frame (the same faces drag and SRP use, without their cap of
  200): a curved part keeps one facet per side, so fluxes are summed per
  facet, never on an averaged normal;
- :func:`contacts`: parts that touch, face to face, and the touching area;
- :func:`enclosures`: the part each internal part sits in;
- :func:`shading_screen`: the faces another part can shade. The thermal
  model assumes no shading (decision T-06); this tells the user where that
  assumption is wrong;
- flexible solar arrays (``SpacecraftConfig.solar_arrays``, decision
  T-37): each a flat panel of its own, the pseudo-part
  ``"solar array <name>"`` (:func:`array_part`) with a ``cells`` and a
  ``back`` face; their normals turn about the hinge by the deflection the
  run recorded (:func:`articulated_normals`), and an array on a drive
  (schema 11, decision SAD-6) also about its deploy direction by the
  drive angle the run recorded, from ``drive_initial_angle_deg`` before
  a run.

Numpy only.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..model3d import model as model3d
from ..model3d import raycast

_COPLANAR_M = 2.0e-3  # [m] two faces closer than this are in contact
_OPPOSED_COS = -0.9995  # [-] normals within about 1.8 deg of opposite
_SHADED_FRACTION = 0.01  # [-] a face shaded by more than 1 % in some direction counts
_SCREEN_DIRECTIONS = 32
_SCREEN_SAMPLES = 24


@dataclass(frozen=True)
class ThermalFacet:
    """One flat outer face in the body frame: ``part`` and ``face`` as the
    model names them, the face ``group`` ("+x", "sides", ...), area,
    outward unit normal and centroid."""

    part: str
    face: str
    group: str
    area_m2: float  # [m^2]
    normal_b: np.ndarray  # [-]
    centroid_b: np.ndarray  # [m]
    array: str = ""  # the flexible solar array the face belongs to, or ""
    element: int = -1  # its element in a meshed model (``thermal.mesh``, TM-01), or -1

    @property
    def key(self) -> str:
        """``"part:face"``, as the thermal section names a face."""
        return f"{self.part}:{self.face}"


@dataclass
class Geometry:
    """The derived model and its thermal facets, built once per model."""

    derived: model3d.DerivedModel
    facets: list[ThermalFacet]
    surface_parts: set = field(default_factory=set)  # parts with faces in the surface model
    arrays: dict = field(default_factory=dict)  # flexible array name -> its SolarArrayConfig
    _contacts: list | None = None
    _covered: dict = field(default_factory=dict)  # facet index -> [m^2] covered by a touching part
    mesh: object | None = None  # the thermal.mesh.MeshModel of a meshed model (TM-01), or None
    mesh_sizes: dict = field(default_factory=dict)  # part -> element size [m] it was cut with

    def covered_m2(self, index: int) -> float:
        """The area [m^2] of facet ``index`` another part covers (face to
        face): it neither sees space nor the Sun (:func:`contacts`)."""
        contacts(self)
        return min(self._covered.get(index, 0.0), self.facets[index].area_m2)


def _split(name: str, part_names: list[str]) -> tuple[str, str]:
    """``("part", "face")`` of a derived face name ``"part: face"``; the
    longest part name that prefixes it wins (a part name may hold ": ")."""
    best = max((p for p in part_names if name.startswith(p + ": ")), key=len)
    return best, name[len(best) + 2:]


ARRAY_PREFIX = "solar array "
ARRAY_FACES = ("cells", "back")


def array_part(name: str) -> str:
    """The pseudo-part name of flexible solar array ``name``."""
    return ARRAY_PREFIX + name


def _unit(vector) -> np.ndarray:
    v = np.asarray(vector, dtype=float)
    return v / np.linalg.norm(v)


def array_axes(array, drive_rad=None):
    """``(deploy direction e, cell normal n)`` of an undeflected array, unit
    and exactly perpendicular, as ``engine.solar_arrays.dcm_hb`` takes them,
    with ``n`` turned about ``e`` by the array's drive angle: ``drive_rad``
    (a number, or ``(k,)`` for ``(k, 3)``), by default the array's
    ``drive_initial_angle_deg`` (0 for an array without a drive)."""
    e = _unit(array.deploy_direction_b)
    n = _unit(array.normal_b)
    n = n - e * float(e @ n)
    n = n / np.linalg.norm(n)
    if drive_rad is None:
        drive_rad = np.radians(float(getattr(array, "drive_initial_angle_deg", 0.0)))
    angle = np.asarray(drive_rad, dtype=float)
    if angle.ndim == 0 and float(angle) == 0.0:
        return e, n
    return e, np.cos(angle)[..., None] * n + np.sin(angle)[..., None] * np.cross(e, n)


def array_parts(spacecraft) -> list:
    """A model part standing for each flexible solar array (a flat panel of
    its span, width and mass), so that nodes, faces and masses treat it as
    any other part."""
    from ..schema.scenario import ModelPartConfig

    return [ModelPartConfig(name=array_part(a.name), shape="panel", mass_kg=float(a.mass_kg),
                            dimensions_m={"width": float(a.width_m), "length": float(a.span_m), "thickness": 0.0},
                            counts_toward_mass=False)
            for a in (getattr(spacecraft, "solar_arrays", None) or [])]


def hinge_angle_deg(array) -> float:
    """[deg] The panel's angle about its hinge line at the start: the
    initial deflection, plus a two-axis drive's initial tip (decision
    SAD-9)."""
    tip = (float(getattr(array, "drive_initial_elevation_deg", 0.0))
           if getattr(array, "drive", "fixed") == "sun_tracking_two_axis" else 0.0)
    return float(array.initial_deflection_deg) + tip


def _array_facets(array) -> list[ThermalFacet]:
    e, n = array_axes(array)
    theta = np.radians(hinge_angle_deg(array))
    tip = np.cos(theta) * e + np.sin(theta) * n
    normal = np.cos(theta) * n - np.sin(theta) * e
    centre = np.asarray(array.hinge_position_b, dtype=float) + 0.5 * float(array.span_m) * tip
    area = float(array.span_m) * float(array.width_m)
    part = array_part(array.name)
    return [ThermalFacet(part, "cells", "cells", area, normal, centre, array.name),
            ThermalFacet(part, "back", "back", area, -normal, centre, array.name)]


def build(model, base_dir=None, derived: model3d.DerivedModel | None = None, arrays=()) -> Geometry:
    """The :class:`Geometry` of a :class:`SpacecraftModelConfig` as
    deployed, with a panel for each of the flexible solar ``arrays``
    (``SpacecraftConfig.solar_arrays``) at its initial deflection."""
    derived = derived if derived is not None else model3d.derive(model, base_dir=base_dir)
    names = [p.name for p in model.parts]
    facets = []
    for face in derived.faces:
        part, face_name = _split(face.name, names)
        facets.append(ThermalFacet(part, face_name, face.group, float(face.area_m2),
                                   np.asarray(face.normal, dtype=float), np.asarray(face.centroid_m, dtype=float)))
    for array in arrays or ():
        facets += _array_facets(array)
    return Geometry(derived, facets, {f.part for f in facets}, {a.name: a for a in arrays or ()})


def articulated_normals(facets: list[ThermalFacet], arrays: dict, deflection_rad: dict,
                        drive_rad: dict | None = None) -> np.ndarray:
    """``(n, f, 3)`` normals of ``facets`` over time: the faces of the
    flexible ``arrays`` (name -> SolarArrayConfig) turned about their hinge
    by ``deflection_rad[name]`` ((n,) [rad], positive toward
    the cell side) and, for an array on a drive, first about its deploy
    direction by ``drive_rad[name]`` ((n,) [rad]; its initial angle where
    absent); every other face fixed. The times are those of the series,
    which must all have the same length."""
    drive_rad = drive_rad or {}
    lengths = {len(v) for v in (*deflection_rad.values(), *drive_rad.values())}
    count = lengths.pop() if lengths else 1
    normals = np.repeat(np.array([f.normal_b for f in facets], dtype=float).reshape(-1, 3)[None], count, axis=0)
    for index, facet in enumerate(facets):
        if not facet.array or (facet.array not in deflection_rad and facet.array not in drive_rad):
            continue
        array = arrays[facet.array]
        theta = np.asarray(deflection_rad.get(facet.array, np.full(count, np.radians(hinge_angle_deg(array)))),
                           dtype=float)[:, None]
        e, n = array_axes(array, drive_rad.get(facet.array))
        cells = np.cos(theta) * n - np.sin(theta) * e
        normals[:, index] = cells if facet.face == "cells" else -cells
    return normals


def facets(model, base_dir=None) -> list[ThermalFacet]:
    """The thermal facets of ``model`` (module docstring)."""
    return build(model, base_dir).facets


# --- contacts -------------------------------------------------------------------


@dataclass(frozen=True)
class Contact:
    """Two parts that touch over ``area_m2`` [m^2], face to face."""

    a: str
    b: str
    area_m2: float


def _triangles(mesh):
    a, b, c = mesh.corners()
    cross = np.cross(b - a, c - a)
    norm = np.linalg.norm(cross, axis=1)
    keep = norm > 1.0e-14
    normals = cross[keep] / norm[keep, None]
    return a[keep], b[keep], c[keep], normals, np.einsum("ij,ij->i", normals, a[keep])


def _clip(polygon: list, ax: float, ay: float, bx: float, by: float) -> list:
    """``polygon`` (a list of ``(x, y)``) clipped to the left of the edge
    a -> b (Sutherland-Hodgman, one edge). Plain floats: a triangle pair
    is far too small for numpy to pay off (a detailed 3D model has
    thousands of them)."""
    if not polygon:
        return polygon
    dx, dy = bx - ax, by - ay
    side = [dx * (y - ay) - dy * (x - ax) for x, y in polygon]
    out = []
    count = len(polygon)
    for i in range(count):
        j = (i + 1) % count
        (px, py), (qx, qy), sp, sq = polygon[i], polygon[j], side[i], side[j]
        if sp >= 0.0:
            out.append((px, py))
        if (sp >= 0.0) != (sq >= 0.0):
            f = sp / (sp - sq)
            out.append((px + (qx - px) * f, py + (qy - py) * f))
    return out


def _twice_signed_area(polygon: list) -> float:
    count = len(polygon)
    twice = 0.0
    for i in range(count):
        (x0, y0), (x1, y1) = polygon[i], polygon[(i + 1) % count]
        twice += x0 * y1 - y0 * x1
    return twice


def _area(polygon: list) -> float:
    return 0.5 * abs(_twice_signed_area(polygon)) if len(polygon) >= 3 else 0.0


def _ccw(polygon: list) -> list:
    """A convex ``polygon`` with its corners counter-clockwise."""
    return polygon if _twice_signed_area(polygon) >= 0.0 else polygon[::-1]


def _plane_axes(normal) -> tuple[tuple, tuple]:
    """Two unit axes ``u``, ``v`` in the plane of the unit ``normal``."""
    nx, ny, nz = (float(c) for c in normal)
    ux, uy, uz = 0.0, nz, -ny  # normal x (1, 0, 0)
    if math.sqrt(ux * ux + uy * uy + uz * uz) < 0.1:
        ux, uy, uz = -nz, 0.0, nx  # normal x (0, 1, 0)
    length = math.sqrt(ux * ux + uy * uy + uz * uz)
    ux, uy, uz = ux / length, uy / length, uz / length
    return (ux, uy, uz), (ny * uz - nz * uy, nz * ux - nx * uz, nx * uy - ny * ux)


def _projected(corners, u: tuple, v: tuple) -> list:
    """The corners ``[(x, y, z), ...]`` of a convex polygon in the plane
    axes ``u``, ``v``, counter-clockwise."""
    return _ccw([(x * u[0] + y * u[1] + z * u[2], x * v[0] + y * v[1] + z * v[2]) for x, y, z in corners])


def _shared(pa: list, pb: list) -> float:
    """The area two convex counter-clockwise polygons share."""
    polygon = pa
    count = len(pb)
    for i in range(count):
        (ax, ay), (bx, by) = pb[i], pb[(i + 1) % count]
        polygon = _clip(polygon, ax, ay, bx, by)
        if not polygon:
            return 0.0
    return _area(polygon)


def polygon_overlap(corners_a, corners_b, normal) -> float:
    """The area [m^2] two convex coplanar polygons (k, 3) share, in the
    plane of the unit ``normal``."""
    u, v = _plane_axes(normal)
    return _shared(_projected(np.asarray(corners_a, float).tolist(), u, v),
                   _projected(np.asarray(corners_b, float).tolist(), u, v))


def overlap_area(tri_a: np.ndarray, tri_b: np.ndarray, normal: np.ndarray) -> float:
    """The area [m^2] two coplanar triangles (3, 3) share, in the plane of
    ``normal``."""
    return polygon_overlap(tri_a, tri_b, normal)


def _pair_contact(mesh_a, mesh_b) -> tuple[float, list, list]:
    """The touching area of two meshes, and per side ``(normal, area)`` of
    each touching triangle's share."""
    a0, a1, a2, na, da = _triangles(mesh_a)
    b0, b1, b2, nb, db = _triangles(mesh_b)
    if not len(na) or not len(nb):
        return 0.0, [], []
    opposed = (na @ nb.T) < _OPPOSED_COS
    coplanar = np.abs(da[:, None] + db[None, :]) < _COPLANAR_M
    first, second = np.nonzero(opposed & coplanar)
    if not len(first):
        return 0.0, [], []
    # Only the pairs whose boxes meet: all at once, before the triangle clipping in plain floats.
    low_a, high_a = np.minimum(np.minimum(a0, a1), a2), np.maximum(np.maximum(a0, a1), a2)
    low_b, high_b = np.minimum(np.minimum(b0, b1), b2), np.maximum(np.maximum(b0, b1), b2)
    apart = ((high_a[first] < low_b[second] - _COPLANAR_M) | (high_b[second] < low_a[first] - _COPLANAR_M)).any(1)
    first, second = first[~apart], second[~apart]
    corners_a = np.stack([a0, a1, a2], axis=1).tolist()
    corners_b = np.stack([b0, b1, b2], axis=1).tolist()
    total, side_a, side_b = 0.0, [], []
    axes: dict[int, tuple] = {}
    projected_a: dict[int, list] = {}
    for i, j in zip(first.tolist(), second.tolist(), strict=True):
        if i not in axes:
            axes[i] = _plane_axes(na[i])
            projected_a[i] = _projected(corners_a[i], *axes[i])
        shared = _shared(projected_a[i], _projected(corners_b[j], *axes[i]))
        if shared > 0.0:
            total += shared
            side_a.append((na[i], shared))
            side_b.append((nb[j], shared))
    return total, side_a, side_b


def contacts(geometry: Geometry) -> list[Contact]:
    """Every pair of parts whose outer surfaces touch face to face
    (opposite normals, within 2 mm of the same plane), with the touching
    area: a box bolted flat on the bus, a panel against a wall. The area is
    the exact overlap of the touching triangles."""
    if geometry._contacts is not None:
        return geometry._contacts
    built = [p for p in geometry.derived.parts if p.mesh is not None and len(p.mesh.triangles)]
    bounds = {p.name: (p.mesh.vertices.min(0) - _COPLANAR_M, p.mesh.vertices.max(0) + _COPLANAR_M) for p in built}
    by_part: dict[str, list[int]] = {}
    for index, facet in enumerate(geometry.facets):
        by_part.setdefault(facet.part, []).append(index)

    def cover(part: str, pieces: list) -> None:
        for normal, area in pieces:
            best = max(by_part.get(part, []), key=lambda k: float(geometry.facets[k].normal_b @ normal), default=None)
            if best is not None and float(geometry.facets[best].normal_b @ normal) > 0.99:
                geometry._covered[best] = geometry._covered.get(best, 0.0) + area

    found = []
    for i, first in enumerate(built):
        for second in built[i + 1:]:
            low_a, high_a = bounds[first.name]
            low_b, high_b = bounds[second.name]
            if (high_a < low_b).any() or (high_b < low_a).any():
                continue
            area, side_a, side_b = _pair_contact(first.mesh, second.mesh)
            if area > 1.0e-6:
                found.append(Contact(first.name, second.name, area))
                cover(first.name, side_a)
                cover(second.name, side_b)
    geometry._contacts = found
    return found


def enclosures(model, geometry: Geometry) -> dict[str, str]:
    """``{internal part: the part it sits in}``: for each part out of the
    surface model, the smallest surface part whose bounding box holds its
    centre (decision T-25)."""
    boxes = {p.name: (p.mesh.vertices.min(0), p.mesh.vertices.max(0))
             for p in geometry.derived.parts if p.mesh is not None and len(p.mesh.vertices)}
    result = {}
    for part in model.parts:
        if part.name in geometry.surface_parts or part.name not in boxes:
            continue
        centre = 0.5 * (boxes[part.name][0] + boxes[part.name][1])
        holders = [(float(np.prod(high - low)), name) for name, (low, high) in boxes.items()
                   if name != part.name and name in geometry.surface_parts
                   and (low <= centre).all() and (centre <= high).all()]
        if holders:
            result[part.name] = min(holders)[1]
    return result


def mounting_area_m2(geometry: Geometry, part: str) -> float:
    """The area [m^2] an internal part is taken to be mounted by: its
    largest flat face (a unit bolted on its base)."""
    derived = next((p for p in geometry.derived.parts if p.name == part), None)
    if derived is None or derived.mesh is None or not len(derived.mesh.triangles):
        return 0.0
    _a, _b, _c, normals, _d = _triangles(derived.mesh)
    a, b, c = derived.mesh.corners()
    areas = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    areas = areas[areas > 0.5e-14]
    keys = np.round(normals, 3)
    _unique, inverse = np.unique(keys, axis=0, return_inverse=True)
    return float(np.bincount(inverse.ravel(), weights=areas).max())


# --- shading screen --------------------------------------------------------------


@dataclass(frozen=True)
class ShadedFace:
    """A face that ``by`` (other parts) shade by up to ``fraction`` of its
    light, over the screened directions."""

    part: str
    face: str
    fraction: float
    by: tuple


def shading_screen(model, geometry: Geometry, directions: int = _SCREEN_DIRECTIONS,
                   samples: int = _SCREEN_SAMPLES) -> list[ShadedFace]:
    """The faces another part can shade from some direction (light from
    ``directions`` spread over the sphere, ``samples`` rays per face):
    where the thermal model's no-shading assumption (T-06) is wrong. Empty
    for a model of one convex part."""
    if len(geometry.surface_parts) < 2:
        return []
    scene = raycast.scene_from_model(model, derived=geometry.derived)
    sky = raycast.shapes._fibonacci_directions(directions)
    lights: dict[str, list] = {}  # by part: the facet's number, and each direction that lights it
    for number, facet in enumerate(geometry.facets):
        if facet.array:  # not in the ray-cast scene: the arrays shade nothing and nothing shades them (T-37)
            continue
        lights.setdefault(facet.part, []).extend(
            (number, direction) for direction in sky if float(facet.normal_b @ direction) > 0.05)
    shaded: dict[int, tuple[float, set]] = {}  # by facet number: the worst fraction, and the parts that shade it
    for part, lit in lights.items():
        shadings = scene.face_shadings(part, [(geometry.facets[k].face, direction) for k, direction in lit], samples)
        for (number, _direction), shading in zip(lit, shadings):
            if shading.shaded_fraction > _SHADED_FRACTION:
                worst, by = shaded.get(number, (0.0, set()))
                by.update(name for name, share in shading.by_part.items() if share > 0.0)
                shaded[number] = (max(worst, shading.shaded_fraction), by)
    return [ShadedFace(geometry.facets[number].part, geometry.facets[number].face, worst, tuple(sorted(by)))
            for number, (worst, by) in sorted(shaded.items())]
