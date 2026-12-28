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
"""The elements of a meshed thermal model (decision TM-01): every part of
the 3D model cut into flat elements in the body frame, each a node of its
own when its node is meshed (``ThermalNodeConfig.mesh``).

How each shape is cut, with ``n = ceil(length / element size)`` pieces
along an edge:

- box: each face a grid of rectangles;
- panel: one grid in its plane, each element with both sides ("+z" and
  "-z" skins): a thin plate has one temperature through its thickness;
- prism and cylinder: each drawn side (``side k``) cut along the height;
  the end caps cut into rings and the sides' sectors;
- cone: each side cut along the slant height, the base as a cap;
- sphere: one element per face of the shape (``face k``), drawn by the
  triangles of the sphere's mesh nearest it;
- an imported mesh: one element per face the model gives it (``plane k``),
  not cut further;
- a flexible solar array: a grid like a panel, with its ``cells`` and
  ``back`` skins.

A part's :class:`Cut` (mesh workbench, decisions MW-02 and MW-03) can
give chosen faces their own size (``face_sizes``) and ask for triangles
(``element_type`` "triangle"): every polygon element is then split into
triangles from its first corner, and the triangles of a sphere or an
imported mesh are each cut into ``n * n`` triangles, ``n = ceil(longest
edge / size)``, so an imported part is meshed to size too. Where two
faces of a part are cut to different sizes their edges no longer meet
corner to corner: :func:`edges` then also joins elements along the
length their edges share (``MeshModel.irregular``). A plain number for a
part keeps the quadrilaterals of version 5, bit for bit.

A lumped part (in no meshed node) is cut once per face, so contacts,
drawing and coverage work the same for every part. Each element has one
or two :class:`Skin` s, the flat faces it shows; a skin carries the face
name of the shape (``+x``, ``side 3``, ``cells``...), so face entries,
coatings and materials apply as they do to the whole face. A skin of a
face in the surface model (not excluded) sees the environment.

Neighbours are elements of one part that share an edge, also across the
edge of two faces; their conduction is ``k t L / d`` (:func:`edges`).
Contacts are the overlaps of opposed, coplanar skins of two parts
(:func:`contacts`), the same test ``thermal.geometry.contacts`` makes on
whole faces.

Numpy only.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..model3d import shapes
from ..model3d.geometry import rotation_matrix
from . import geometry as geometry_module

_KEY_DECIMALS = 9  # [m] local corners rounded to a nanometre to find shared edges
_COPLANAR_M = geometry_module._COPLANAR_M
_OPPOSED_COS = geometry_module._OPPOSED_COS
#: Most elements one part may be cut into; a finer request is refused, saying why.
MAX_ELEMENTS_PER_PART = 20000


class MeshError(ValueError):
    """A part that cannot be meshed as asked, saying why."""


@dataclass
class Skin:
    """One flat side of an element: the shape's ``face`` name and
    ``group``, outward unit ``normal_b``, ``corners_b`` (k, 3) wound
    counter-clockwise seen from outside (empty for a skin drawn by
    triangles only), ``triangles_b`` (t, 3, 3) to draw it, and its area
    [m^2] (the face's true share for a curved face)."""

    face: str
    group: str
    normal_b: np.ndarray
    corners_b: np.ndarray
    triangles_b: np.ndarray
    area_m2: float

    @property
    def centroid_b(self) -> np.ndarray:
        tri = self.triangles_b
        areas = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        if areas.sum() <= 0.0:
            return tri.reshape(-1, 3).mean(axis=0)
        return (areas[:, None] * tri.mean(axis=1)).sum(axis=0) / areas.sum()


@dataclass
class Element:
    """One element: its ``part``, its index in :attr:`MeshModel.elements`,
    its skins, its area [m^2] (one side: what shares the part's heat
    capacity), its centroid and the local keys of its outline's edges
    (``(key a, key b, length [m])``, for :func:`edges`)."""

    part: str
    index: int
    skins: list[Skin]
    area_m2: float
    centroid_b: np.ndarray
    outline: list = field(default_factory=list, repr=False)
    array: str = ""  # the flexible solar array it belongs to, or ""

    @property
    def face(self) -> str:
        """The face of its first skin (a panel's ``+z``)."""
        return self.skins[0].face


@dataclass
class MeshModel:
    """Every element of a model, by part; ``irregular`` the parts whose
    elements do not all meet corner to corner (faces cut to different
    sizes, or triangles cut to size), for :func:`edges`; ``covers`` the
    parts that only dress an outer face (decision SM-5), which the maps
    leave out: they would hide the temperatures of that face."""

    elements: list[Element]
    by_part: dict  # part name -> [element index]
    element_size_m: dict  # part name -> element size [m] (or its Cut), None when cut once per face
    notes: list[str] = field(default_factory=list)
    irregular: set = field(default_factory=set)
    covers: set = field(default_factory=set)

    def of_part(self, part: str) -> list[Element]:
        return [self.elements[k] for k in self.by_part.get(part, [])]


ELEMENT_TYPES = ("quad", "triangle", "imported")  # "imported": an imported mesh's own triangles (EE-03)


@dataclass(frozen=True)
class Cut:
    """How one part is cut (mesh workbench, MW-02/03): ``size_m`` along
    each edge, ``element_type`` "quad" or "triangle", and ``face_sizes``,
    ``((face, size), ...)`` sorted, a face name, a face group ("sides")
    or "" (all of the part's faces) with its own size."""

    size_m: float
    element_type: str = "quad"
    face_sizes: tuple = ()

    def size_for(self, face: str, group: str = "") -> float:
        """The size [m] a face is cut to: its own, its group's, the part's
        (""), else :attr:`size_m`."""
        given = dict(self.face_sizes)
        for key in (face, group, ""):
            if key in given:
                return float(given[key])
        return float(self.size_m)

    @property
    def smallest_m(self) -> float:
        return min([float(self.size_m)] + [float(v) for _k, v in self.face_sizes])


def as_cut(value) -> Cut | None:
    """A part's entry of :func:`build`'s ``sizes`` as a :class:`Cut`
    (a number: quadrilaterals of that size), or None (once per face)."""
    if value is None or isinstance(value, Cut):
        return value
    return Cut(float(value))


def combine(a, b):
    """The finer of two cuts of one part (a part a face entry moves to a
    second meshed node): the smaller sizes, triangles when either asks.
    Two numbers give the smaller number, as before."""
    if a is None:
        return b
    if b is None:
        return a
    if not isinstance(a, Cut) and not isinstance(b, Cut):
        return min(a, b)
    a, b = as_cut(a), as_cut(b)
    faces = dict(a.face_sizes)
    for key, size in b.face_sizes:
        faces[key] = min(size, faces.get(key, size))
    kinds = (a.element_type, b.element_type)
    kind = "imported" if "imported" in kinds else "triangle" if "triangle" in kinds else "quad"
    return Cut(min(a.size_m, b.size_m), kind, tuple(sorted(faces.items())))


def _size_function(size):
    """``(face, group) -> size [m] or None`` for a number, a Cut or None."""
    if isinstance(size, Cut):
        return size.size_for
    return lambda _face, _group="": size


# --- cutting one shape, in its own frame -------------------------------------------------------------------


def _count(length: float, size: float | None) -> int:
    if size is None or size <= 0.0:
        return 1
    return max(1, int(math.ceil(length / size - 1.0e-9)))


def _fan(corners: np.ndarray) -> np.ndarray:
    """Triangles (k-2, 3, 3) of a convex polygon (k, 3)."""
    return np.stack([np.stack([corners[0], corners[i], corners[i + 1]]) for i in range(1, len(corners) - 1)])


def _polygon_area(corners: np.ndarray) -> float:
    tri = _fan(corners)
    return float(0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1).sum())


# A local piece: (skins as [(face, group, normal, corners, area)], one-side area, outline corners)


def _grid(origin, u, v, nu: int, nv: int):
    """Corner points of an nu x nv grid on the rectangle origin + s u + t v."""
    s = np.linspace(0.0, 1.0, nu + 1)
    t = np.linspace(0.0, 1.0, nv + 1)
    return origin[None, None, :] + s[:, None, None] * u[None, None, :] + t[None, :, None] * v[None, None, :]


def _box_pieces(x: float, y: float, z: float, size):
    size_of = _size_function(size)
    half = np.array([x, y, z]) / 2.0
    pieces = []
    for axis, sign, name in ((0, 1, "+x"), (0, -1, "-x"), (1, 1, "+y"), (1, -1, "-y"), (2, 1, "+z"), (2, -1, "-z")):
        a, b = [k for k in range(3) if k != axis]
        if sign < 0:
            a, b = b, a  # keep the winding outward
        normal = np.zeros(3)
        normal[axis] = sign
        origin = np.zeros(3)
        origin[axis] = sign * half[axis]
        origin[a] -= half[a]
        origin[b] -= half[b]
        u = np.zeros(3)
        u[a] = 2.0 * half[a]
        v = np.zeros(3)
        v[b] = 2.0 * half[b]
        nu, nv = _count(u[a], size_of(name, name)), _count(v[b], size_of(name, name))
        points = _grid(origin, u, v, nu, nv)
        for i in range(nu):
            for j in range(nv):
                corners = np.array([points[i, j], points[i + 1, j], points[i + 1, j + 1], points[i, j + 1]])
                area = _polygon_area(corners)
                pieces.append(([(name, name, normal, corners, area)], area, corners))
    return pieces


def _panel_pieces(width: float, length: float, thickness: float, size, faces=("+z", "-z")):
    if isinstance(size, Cut):  # both skins share the elements: the finer of the two faces' sizes
        size = min(size.size_for(faces[0]), size.size_for(faces[1]))
    nu, nv = _count(width, size), _count(length, size)
    origin = np.array([-width / 2.0, -length / 2.0, 0.0])
    points = _grid(origin, np.array([width, 0.0, 0.0]), np.array([0.0, length, 0.0]), nu, nv)
    half = np.array([0.0, 0.0, thickness / 2.0])
    pieces = []
    for i in range(nu):
        for j in range(nv):
            mid = np.array([points[i, j], points[i + 1, j], points[i + 1, j + 1], points[i, j + 1]])
            area = _polygon_area(mid)
            top = (faces[0], faces[0], np.array([0.0, 0.0, 1.0]), mid + half, area)
            bottom = (faces[1], faces[1], np.array([0.0, 0.0, -1.0]), (mid - half)[::-1], area)
            pieces.append(([top, bottom], area, mid))
    return pieces


def _ring_point(radius: float, angle: float, z: float) -> np.ndarray:
    return np.array([radius * math.cos(angle), radius * math.sin(angle), z])


def _cap_pieces(name: str, z: float, up: bool, corner_radius: float, count: int, cap_area: float, size):
    """A cap at height ``z`` facing +z (``up``) or -z: ``count`` sectors
    centred on the sides' normals, in rings; one polygon when ``size`` is
    None (a lumped part)."""
    normal = np.array([0.0, 0.0, 1.0 if up else -1.0])
    half = math.pi / count
    angles = [2.0 * math.pi * k / count for k in range(count)]
    size = _size_function(size)(name, name)
    if size is None:
        corners = np.array([_ring_point(corner_radius, a - half, z) for a in angles])
        corners = corners if up else corners[::-1]
        return [([(name, name, normal, corners, cap_area)], cap_area, corners)]
    rings = _count(corner_radius, size)
    radii = np.linspace(0.0, corner_radius, rings + 1)
    pieces = []
    for r in range(rings):
        share = (radii[r + 1] ** 2 - radii[r] ** 2) / corner_radius ** 2 / count
        for angle in angles:
            outer = [_ring_point(radii[r + 1], angle - half, z), _ring_point(radii[r + 1], angle + half, z)]
            if r == 0:
                corners = np.array([[0.0, 0.0, z], *outer])
            else:
                corners = np.array([_ring_point(radii[r], angle - half, z), outer[0], outer[1],
                                    _ring_point(radii[r], angle + half, z)])
            corners = corners if up else corners[::-1]
            area = cap_area * share
            pieces.append(([(name, name, normal, corners, area)], area, corners))
    return pieces


def _prism_pieces(corner_radius: float, height: float, count: int, side_area: float, cap_area: float, size):
    half = math.pi / count
    size_of = _size_function(size)
    pieces = []
    for k in range(count):
        nh = _count(height, size_of(f"side {k + 1}", "sides"))
        zs = np.linspace(-height / 2.0, height / 2.0, nh + 1)
        angle = 2.0 * math.pi * k / count
        normal = np.array([math.cos(angle), math.sin(angle), 0.0])
        for j in range(nh):
            corners = np.array([_ring_point(corner_radius, angle - half, zs[j]),
                                _ring_point(corner_radius, angle + half, zs[j]),
                                _ring_point(corner_radius, angle + half, zs[j + 1]),
                                _ring_point(corner_radius, angle - half, zs[j + 1])])
            area = side_area / nh
            pieces.append(([(f"side {k + 1}", "sides", normal, corners, area)], area, corners))
    pieces += _cap_pieces("+z", height / 2.0, True, corner_radius, count, cap_area, size)
    pieces += _cap_pieces("-z", -height / 2.0, False, corner_radius, count, cap_area, size)
    return pieces


def _cone_pieces(radius: float, height: float, count: int, size):
    half = math.pi / count
    slant = math.hypot(radius, height)
    size_of = _size_function(size)
    side_area = math.pi * radius * slant / count
    pieces = []
    for k in range(count):
        ns = _count(slant, size_of(f"side {k + 1}", "sides"))
        fractions = np.linspace(0.0, 1.0, ns + 1)  # from the base to the apex
        angle = 2.0 * math.pi * k / count
        normal = np.array([height * math.cos(angle), height * math.sin(angle), radius]) / slant

        def point(fraction: float, offset: float) -> np.ndarray:
            return _ring_point(radius * (1.0 - fraction), angle + offset, -height / 2.0 + fraction * height)

        for j in range(ns):
            low, high = fractions[j], fractions[j + 1]
            if j == ns - 1:
                corners = np.array([point(low, -half), point(low, half), [0.0, 0.0, height / 2.0]])
            else:
                corners = np.array([point(low, -half), point(low, half), point(high, half), point(high, -half)])
            area = side_area * ((1.0 - low) ** 2 - (1.0 - high) ** 2)
            pieces.append(([(f"side {k + 1}", "sides", normal, corners, area)], area, corners))
    pieces += _cap_pieces("-z", -height / 2.0, False, radius, count, math.pi * radius * radius, size)
    return pieces


def _by_nearest_face(triangles: np.ndarray, local_faces) -> list:
    """Pieces from a closed triangle mesh (t, 3, 3): each triangle goes to
    the face whose normal (and plane) is nearest its own."""
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    cross = np.cross(b - a, c - a)
    norm = np.linalg.norm(cross, axis=1)
    keep = norm > 1.0e-14
    triangles, cross, norm = triangles[keep], cross[keep], norm[keep]
    normals = cross / norm[:, None]
    centres = triangles.mean(axis=1)
    face_normals = np.array([f.normal for f in local_faces], dtype=float)
    face_points = np.array([f.centroid_m for f in local_faces], dtype=float)
    score = normals @ face_normals.T - 10.0 * np.abs(
        np.einsum("tj,fj->tf", centres, face_normals) - np.einsum("fj,fj->f", face_points, face_normals)[None, :])
    owner = np.argmax(score, axis=1)
    pieces = []
    for k, face in enumerate(local_faces):
        mine = triangles[owner == k]
        if not len(mine):
            continue
        skin = (face.name, face.group, np.asarray(face.normal, float), mine, float(face.area_m2))
        pieces.append(([skin], float(face.area_m2), mine))
    return pieces


def _local_pieces(part, size, local_faces=None, local_mesh=None) -> list:
    dims = {k: float(v) for k, v in part.dimensions_m.items()}
    if part.shape == "box":
        return _box_pieces(dims["x"], dims["y"], dims["z"], size)
    if part.shape == "panel":
        return _panel_pieces(dims["width"], dims["length"], dims["thickness"], size)
    if part.shape in ("prism", "cylinder"):
        faces = shapes.faces(part.shape, dims, sides=part.sides, segments=part.segments)
        count = len(faces) - 2
        cap_area = faces[0].area_m2
        side_area = faces[2].area_m2
        if part.shape == "prism":
            apothem = 0.5 * dims["width_across_flats"]
            corner_radius = apothem / math.cos(math.pi / count)
        else:
            corner_radius = 0.5 * dims["diameter"]
        return _prism_pieces(corner_radius, dims["height"], count, side_area, cap_area, size)
    if part.shape == "cone":
        return _cone_pieces(0.5 * dims["base_diameter"], dims["height"], part.segments, size)
    if part.shape == "sphere":
        mesh = shapes.mesh("sphere", dims, segments=part.segments)
        a, b, c = mesh.corners()
        return _by_nearest_face(np.stack([a, b, c], axis=1),
                                shapes.faces("sphere", dims, segments=part.segments))
    if part.shape == "mesh" and local_mesh is not None and local_faces:
        a, b, c = local_mesh.corners()
        return _by_nearest_face(np.stack([a, b, c], axis=1), local_faces)
    raise MeshError(f"part {part.name!r}: a {part.shape} part cannot be meshed here")


# --- the whole model -----------------------------------------------------------------------------------------


def _key(point: np.ndarray) -> tuple:
    return tuple(np.round(point, _KEY_DECIMALS) + 0.0)


def _outline(corners_local: np.ndarray) -> list:
    """Edges ``(key a, key b, length)`` of a piece's outline: a polygon's
    sides, or the boundary edges of a triangle set."""
    if corners_local.ndim == 2:
        loop = list(corners_local)
        return [(_key(loop[i]), _key(loop[(i + 1) % len(loop)]), float(np.linalg.norm(loop[(i + 1) % len(loop)]
                                                                                       - loop[i])))
                for i in range(len(loop))]
    count: dict = {}
    for tri in corners_local:
        for i in range(3):
            a, b = _key(tri[i]), _key(tri[(i + 1) % 3])
            edge = (min(a, b), max(a, b))
            count[edge] = count.get(edge, (0, float(np.linalg.norm(tri[i] - tri[(i + 1) % 3]))))
            count[edge] = (count[edge][0] + 1, count[edge][1])
    return [(a, b, length) for (a, b), (n, length) in count.items() if n == 1]


def _place(points: np.ndarray, rotation: np.ndarray, position: np.ndarray) -> np.ndarray:
    return points @ rotation.T + position


def _element_from_piece(part: str, index: int, piece, rotation, position, array: str = "") -> Element:
    skins_local, area, outline_local = piece
    skins = []
    for face, group, normal, corners, skin_area in skins_local:
        corners = np.asarray(corners, dtype=float)
        if corners.ndim == 3:  # triangles only
            triangles = _place(corners.reshape(-1, 3), rotation, position).reshape(-1, 3, 3)
            placed_corners = np.zeros((0, 3))
        else:
            placed_corners = _place(corners, rotation, position)
            triangles = _fan(placed_corners)
        skins.append(Skin(face, group, rotation @ np.asarray(normal, float), placed_corners, triangles,
                          float(skin_area)))
    outline_local = np.asarray(outline_local, dtype=float)
    if outline_local.ndim == 3:
        centroid_local = outline_local.reshape(-1, 3).mean(axis=0)
    else:
        centroid_local = outline_local.mean(axis=0)
    element = Element(part, index, skins, float(area), _place(centroid_local[None], rotation, position)[0],
                      _outline(outline_local), array)
    return element


def _array_pieces(array, size):
    """A flexible array's grid, in the array's own frame: x across its
    width, y along its span from the hinge, z its cell normal."""
    if isinstance(size, Cut):
        size = min(size.size_for("cells"), size.size_for("back"))
    pieces = _panel_pieces(float(array.width_m), float(array.span_m), 0.0, size, faces=("cells", "back"))
    return [([(f, g, n, c + np.array([0.0, float(array.span_m) / 2.0, 0.0]), a) for f, g, n, c, a in skins], area,
             outline + np.array([0.0, float(array.span_m) / 2.0, 0.0])) for skins, area, outline in pieces]


def _array_frame(array) -> tuple[np.ndarray, np.ndarray]:
    """``(rotation, hinge)`` placing :func:`_array_pieces` at the array's
    initial deflection and initial drive angle (schema 11), and a two-axis
    drive's initial tip (decision SAD-9)."""
    e, n = geometry_module.array_axes(array)
    theta = math.radians(geometry_module.hinge_angle_deg(array))
    tip = math.cos(theta) * e + math.sin(theta) * n
    normal = math.cos(theta) * n - math.sin(theta) * e
    across = np.cross(tip, normal)
    return np.column_stack([across, tip, normal]), np.asarray(array.hinge_position_b, dtype=float)


def build(model, sizes: dict, arrays=(), derived=None, base_dir=None) -> MeshModel:
    """The :class:`MeshModel` of ``model`` as deployed: each part in
    ``sizes`` (part name -> element size [m]) cut to that size, every other
    part once per face; ``arrays`` the flexible solar arrays (their
    pseudo-part name in ``sizes`` meshes them). Raises :class:`MeshError`
    for a part that cannot be cut as asked."""
    from ..model3d import model as model3d, raycast

    if derived is None:
        derived = model3d.derive(model, base_dir=base_dir)
    derived_parts = {p.name: p for p in derived.parts}
    surface_faces: dict[str, list] = {}
    names = [p.name for p in model.parts]
    for face in derived.faces:
        part, face_name = geometry_module._split(face.name, names)
        surface_faces.setdefault(part, []).append(face)
    elements: list[Element] = []
    by_part: dict[str, list[int]] = {}
    notes: list[str] = []
    irregular: set[str] = set()
    for part in model.parts:
        size = sizes.get(part.name)
        placed = derived_parts.get(part.name)
        if placed is None or placed.mesh is None:
            continue
        rotation = rotation_matrix(part.rotation_deg)
        position = np.asarray(part.position_b_m, dtype=float)
        if part.shape == "mesh":
            # The imported mesh is placed already: cut it in the body frame by its surface faces.
            rotation, position = np.eye(3), np.zeros(3)
            pieces = _mesh_part_pieces(part, size, placed, surface_faces.get(part.name), notes)
        else:
            if size is not None and as_cut(size).element_type == "imported":
                raise MeshError(f"part {part.name!r}: element type imported keeps an imported mesh's own "
                                f"triangles, but it is a {part.shape}: use quad or triangle")
            pieces = _local_pieces(part, size)
        cut = as_cut(size)
        if cut is not None and cut.element_type == "triangle":
            pieces = _triangulated(pieces, cut)
        if cut is not None and (cut.face_sizes or cut.element_type in ("triangle", "imported")):
            irregular.add(part.name)
        if len(pieces) > MAX_ELEMENTS_PER_PART:
            raise MeshError(f"part {part.name!r}: an element size of {cut.smallest_m:g} m cuts it into {len(pieces)} "
                            f"elements, more than {MAX_ELEMENTS_PER_PART}: use a larger element size")
        start = len(elements)
        for piece in pieces:
            elements.append(_element_from_piece(part.name, len(elements), piece, rotation, position))
        by_part[part.name] = list(range(start, len(elements)))
    for array in arrays or ():
        name = geometry_module.array_part(array.name)
        rotation, hinge = _array_frame(array)
        start = len(elements)
        cut = as_cut(sizes.get(name))
        pieces = _array_pieces(array, sizes.get(name))
        if cut is not None and cut.element_type == "triangle":
            pieces = _triangulated(pieces, cut)
            irregular.add(name)
        for piece in pieces:
            elements.append(_element_from_piece(name, len(elements), piece, rotation, hinge, array=array.name))
        by_part[name] = list(range(start, len(elements)))
    return MeshModel(elements, by_part, {p: sizes.get(p) for p in by_part}, notes, irregular,
                     raycast.covers(model, derived))


def _mesh_part_pieces(part, size, placed, local_faces, notes: list) -> list:
    """The pieces of an imported mesh part (placed already, in the body
    frame): cut by its surface faces, each of its triangles with element
    type imported; a note when it is cut once per face."""
    if not local_faces:
        tri = np.stack(placed.mesh.corners(), axis=1)
        pieces = [([("mesh", "mesh", np.zeros(3), tri, float(_triangle_area(tri)))], float(_triangle_area(tri)), tri)]
    else:
        pieces = _local_pieces(part, size, local_faces, placed.mesh)
    if size is not None and as_cut(size).element_type == "imported":
        return _each_triangle(pieces)
    if size is not None and as_cut(size).element_type != "triangle":
        notes.append(f"{part.name}: an imported mesh is cut once per face ({len(pieces)} elements; "
                     "element type triangle cuts it to size)")
    return pieces


def _each_triangle(pieces: list) -> list:
    """An imported mesh's pieces with each of its own triangles an element
    (element type imported, EE-03): nothing is cut or joined."""
    out = []
    for piece in pieces:
        triangles = np.asarray(piece[2], dtype=float)
        if triangles.ndim != 3:
            out.append(piece)
            continue
        out += _split_triangles(piece, Cut(math.inf, "imported"))
    return out


def fingerprint(elements) -> str:
    """12 hexadecimal characters that change when ``elements`` (a node's,
    in order) are cut otherwise: their count and their centroids to
    0.1 mm (element moves, EE-02). The same cut gives the same
    fingerprint on every machine."""
    import hashlib

    digest = hashlib.sha256(str(len(elements)).encode())
    for element in elements:
        digest.update(np.round(np.asarray(element.centroid_b, dtype=float) * 1.0e4).astype(np.int64).tobytes())
    return digest.hexdigest()[:12]


# --- triangles (MW-02) -------------------------------------------------------------------------------------


def _triangulated(pieces: list, cut: Cut) -> list:
    """``pieces`` as triangles: each polygon split from its first corner
    (every skin alike), each set of triangles (a sphere's or an imported
    mesh's face) cut to the face's size."""
    out = []
    for piece in pieces:
        outline = np.asarray(piece[2], dtype=float)
        out += _split_triangles(piece, cut) if outline.ndim == 3 else _split_polygon(piece)
    return out


def _split_polygon(piece) -> list:
    skins, area, outline = piece
    outline = np.asarray(outline, dtype=float)
    if len(outline) <= 3:
        return [piece]
    mapped = []  # per skin: (reversed, offset from the outline)
    for _face, _group, _normal, corners, _area in skins:
        corners = np.asarray(corners, dtype=float)
        if corners.shape != outline.shape:
            return [piece]
        for reverse, shown in ((False, corners), (True, corners[::-1])):
            offset = shown - outline
            if np.allclose(offset, offset[0], rtol=0.0, atol=1.0e-12):
                mapped.append((reverse, offset[0]))
                break
        else:
            return [piece]
    whole = _polygon_area(outline)
    count = len(outline) - 2
    out = []
    for i in range(1, len(outline) - 1):
        tri = outline[[0, i, i + 1]]
        share = _polygon_area(tri) / whole if whole > 0.0 else 1.0 / count
        new = []
        for (face, group, normal, _corners, skin_area), (reverse, offset) in zip(skins, mapped):
            corners = tri + offset
            new.append((face, group, normal, corners[::-1] if reverse else corners, skin_area * share))
        out.append((new, area * share, tri))
    return out


def subdivide(triangles: np.ndarray, n: int) -> np.ndarray:
    """Each triangle of ``triangles`` (t, 3, 3) cut into ``n * n``
    triangles of the same winding (t * n * n, 3, 3)."""
    triangles = np.asarray(triangles, dtype=float)
    if n <= 1:
        return triangles
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    index = {}
    weights = []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            index[(i, j)] = len(weights)
            weights.append((i / n, j / n))
    w = np.array(weights)  # (p, 2)
    points = a[:, None, :] + w[None, :, 0:1] * (b - a)[:, None, :] + w[None, :, 1:2] * (c - a)[:, None, :]
    cells = []
    for i in range(n):
        for j in range(n - i):
            cells.append((index[(i, j)], index[(i + 1, j)], index[(i, j + 1)]))
            if i + j < n - 1:
                cells.append((index[(i + 1, j)], index[(i + 1, j + 1)], index[(i, j + 1)]))
    cells = np.array(cells)
    return points[:, cells, :].reshape(-1, 3, 3)


def _split_triangles(piece, cut: Cut) -> list:
    skins, _area, triangles = piece
    face, group, normal, _corners, skin_area = skins[0]
    triangles = np.asarray(triangles, dtype=float)
    longest = float(np.max(np.linalg.norm(triangles - np.roll(triangles, -1, axis=1), axis=2)))
    subs = subdivide(triangles, _count(longest, cut.size_for(face, group)))
    cross = np.cross(subs[:, 1] - subs[:, 0], subs[:, 2] - subs[:, 0])
    norm = np.linalg.norm(cross, axis=1)
    keep = norm > 1.0e-14
    subs, cross, norm = subs[keep], cross[keep], norm[keep]
    total = float(norm.sum())
    face_normal = np.asarray(normal, dtype=float)
    out = []
    for tri, c, n in zip(subs, cross, norm):
        own = c / n
        if float(own @ face_normal) < 0.0:  # wound against the face's outward normal
            tri, own = tri[::-1], -own
        share = float(n) / total
        out.append(([(face, group, own, tri, float(skin_area) * share)], float(skin_area) * share, tri))
    return out


def _triangle_area(tri: np.ndarray) -> float:
    return float(0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1).sum())


# --- neighbours and contacts -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Edge:
    """Two elements of one part sharing an edge of ``length_m``, their
    centroids ``distance_m`` apart along the surface (through the edge's
    midpoint)."""

    a: int
    b: int
    length_m: float
    distance_m: float


def edges(mesh: MeshModel) -> list[Edge]:
    """Every pair of elements of the same part that share an edge."""
    found = []
    for part, indices in mesh.by_part.items():
        owners: dict = {}
        for k in indices:
            element = mesh.elements[k]
            for a, b, length in element.outline:
                key = (min(a, b), max(a, b))
                owners.setdefault(key, []).append((k, length))
        for (a, b), shared in owners.items():
            if len(shared) < 2:
                continue
            for x in range(len(shared)):
                for y in range(x + 1, len(shared)):
                    i, length = shared[x]
                    j, _ = shared[y]
                    if i == j:
                        continue
                    found.append(_edge(mesh, i, j, length))
        if part in mesh.irregular:
            loose = [(key, shared[0][0]) for key, shared in owners.items() if len(shared) == 1]
            found += _overlapping_edges(mesh, loose)
    return found


_COLLINEAR_M = 1.0e-7  # [m] two edges this close to one line are on it
_OVERLAP_M = 1.0e-9  # [m] the least length two edges must share to join their elements


def _overlapping_edges(mesh: MeshModel, loose: list) -> list[Edge]:
    """Edges of elements that meet along part of an edge, not corner to
    corner (a face cut finer than its neighbour, MW-03): each pair of
    unshared edges on one line, over the length they share."""
    if len(loose) < 2:
        return []
    start = np.array([key[0] for key, _k in loose], dtype=float)
    end = np.array([key[1] for key, _k in loose], dtype=float)
    owner = np.array([k for _key, k in loose])
    found = []
    for x in range(len(loose) - 1):
        d = end[x] - start[x]
        length = float(np.linalg.norm(d))
        if length <= _OVERLAP_M:
            continue
        u = d / length
        rest = slice(x + 1, None)
        off_a = np.linalg.norm(np.cross(start[rest] - start[x], u), axis=1)
        off_b = np.linalg.norm(np.cross(end[rest] - start[x], u), axis=1)
        ta = (start[rest] - start[x]) @ u
        tb = (end[rest] - start[x]) @ u
        shared = np.minimum(length, np.maximum(ta, tb)) - np.maximum(0.0, np.minimum(ta, tb))
        hits = np.nonzero((off_a < _COLLINEAR_M) & (off_b < _COLLINEAR_M) & (shared > _OVERLAP_M)
                          & (owner[rest] != owner[x]))[0]
        for h in hits:
            found.append(_edge(mesh, int(owner[x]), int(owner[x + 1 + h]), float(shared[h])))
    return found


def _edge(mesh: MeshModel, i: int, j: int, length: float) -> Edge:
    """An :class:`Edge`: the path between the centroids runs over the
    surface, two equal legs meeting at the shared edge with the fold
    between the elements' normals (the straight distance on a flat face,
    sqrt(2) times it across a right-angled edge)."""
    ci, cj = mesh.elements[i].centroid_b, mesh.elements[j].centroid_b
    straight = float(np.linalg.norm(cj - ci))
    ni, nj = mesh.elements[i].skins[0].normal_b, mesh.elements[j].skins[0].normal_b
    cos_fold = float(np.clip(ni @ nj, -1.0, 1.0))
    # Two legs meeting at the fold angle: straight = 2 l sin(phi/2) with phi = pi - fold -> path 2 l.
    phi = math.pi - math.acos(cos_fold)
    distance = straight / math.sin(phi / 2.0) if phi > 1.0e-6 and math.sin(phi / 2.0) > 1.0e-6 else straight
    return Edge(i, j, float(length), max(distance, 1.0e-6))


@dataclass(frozen=True)
class Touch:
    """Element ``a`` of one part touches element ``b`` of another over
    ``area_m2``, through skins ``skin_a`` and ``skin_b``."""

    a: int
    b: int
    skin_a: int
    skin_b: int
    area_m2: float


def _plane_axes(normal: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    u = np.cross(normal, [1.0, 0.0, 0.0])
    if np.linalg.norm(u) < 0.1:
        u = np.cross(normal, [0.0, 1.0, 0.0])
    u /= np.linalg.norm(u)
    return u, np.cross(normal, u)


def _ccw(points: np.ndarray) -> np.ndarray:
    x, y = points[:, 0], points[:, 1]
    signed = float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
    return points if signed >= 0.0 else points[::-1]


def overlap(corners_a: np.ndarray, corners_b: np.ndarray, normal: np.ndarray) -> float:
    """The area [m^2] two convex coplanar polygons share."""
    u, v = _plane_axes(normal)
    pa = _ccw(np.column_stack([corners_a @ u, corners_a @ v]))
    pb = _ccw(np.column_stack([corners_b @ u, corners_b @ v]))
    polygon = pa
    for i in range(len(pb)):
        polygon = geometry_module._clip(polygon, pb[i], pb[(i + 1) % len(pb)])
        if not len(polygon):
            return 0.0
    return geometry_module._area(polygon)


def contacts(mesh: MeshModel) -> list[Touch]:
    """Every pair of skins of two parts that touch face to face (opposite
    normals within about 1.8 deg, within 2 mm of one plane), with the area
    they share."""
    skins = [(e.index, s, skin) for e in mesh.elements for s, skin in enumerate(e.skins) if len(skin.corners_b) >= 3]
    if not skins:
        return []
    part_of = np.array([mesh.elements[k].part for k, _s, _skin in skins], dtype=object)
    normals = np.array([skin.normal_b for _k, _s, skin in skins])
    offsets = np.array([float(skin.normal_b @ skin.corners_b[0]) for _k, _s, skin in skins])
    low = np.array([skin.corners_b.min(axis=0) for _k, _s, skin in skins]) - _COPLANAR_M
    high = np.array([skin.corners_b.max(axis=0) for _k, _s, skin in skins]) + _COPLANAR_M
    found = []
    for x in range(len(skins)):
        candidates = np.nonzero((normals[x + 1:] @ normals[x] < _OPPOSED_COS)
                                & (np.abs(offsets[x + 1:] + offsets[x]) < _COPLANAR_M)
                                & (part_of[x + 1:] != part_of[x])
                                & np.all(high[x + 1:] >= low[x], axis=1) & np.all(low[x + 1:] <= high[x], axis=1))[0]
        for offset in candidates:
            y = x + 1 + int(offset)
            ka, sa, skin_a = skins[x]
            kb, sb, skin_b = skins[y]
            area = overlap(skin_a.corners_b, skin_b.corners_b, skin_a.normal_b)
            if area > 1.0e-9:
                found.append(Touch(ka, kb, sa, sb, area))
    return found


def thickness_m(part, area_m2: float, density_kg_m3: float) -> float:
    """A shell's thickness [m] that holds the part's mass at ``density``
    over ``area_m2`` (one side for a panel)."""
    if part.mass_kg <= 0.0 or area_m2 <= 0.0 or density_kg_m3 <= 0.0:
        return 0.0
    return float(part.mass_kg) / (density_kg_m3 * area_m2)


def suggested_element_size_m(model, target: int = 4000) -> float:
    """An element size [m] that cuts ``model``'s parts into about
    ``target`` elements in all, rounded to 1, 2 or 5 times a power of ten
    (a 150 kg microsatellite: 5 cm, about 2500 elements; decision TM-09)."""
    from ..model3d import model as model3d

    derived = model3d.derive(model)
    area = sum(float(f.area_m2) for f in derived.faces) or 1.0
    raw = math.sqrt(area / max(target, 1))
    exponent = math.floor(math.log10(raw))
    for step in (1.0, 2.0, 5.0, 10.0):
        value = step * 10.0 ** exponent
        if value >= raw:
            return float(f"{value:.3g}")
    return float(f"{raw:.3g}")


@dataclass(frozen=True)
class Quality:
    """The elements of some parts, for the mesh workbench (TC-03): how
    many, the sizes [m] of the smallest and largest (each element's
    longest edge) and the worst aspect ratio (longest over shortest edge)."""

    elements: int
    smallest_m: float
    largest_m: float
    worst_aspect: float


def quality(mesh: MeshModel, parts) -> Quality | None:
    """The :class:`Quality` of ``parts``' elements in ``mesh``, or None
    when they have none."""
    longest, aspect = [], []
    for part in parts:
        for element in mesh.of_part(part):
            lengths = [length for _a, _b, length in element.outline if length > 0.0]
            if not lengths:
                continue
            longest.append(max(lengths))
            aspect.append(max(lengths) / min(lengths))
    if not longest:
        return None
    return Quality(len(longest), float(min(longest)), float(max(longest)), float(max(aspect)))
