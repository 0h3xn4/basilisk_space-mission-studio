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

"""From a :class:`~spacemissionstudio.schema.scenario.SpacecraftModelConfig`
to what the simulation reads.

:func:`derive` places every part in the body frame and gives the drawn
meshes, the mass properties (computed from the parts, or the typed or
imported ones) and the facets. It never raises: a part that cannot be
built (a missing mesh file, a solid that is not closed) is reported in
``errors`` and left out, so an editor can call it on every change.

:func:`apply` writes those values into the spacecraft's own fields --
``dry_mass_kg``, ``center_of_mass_b_m``, ``inertia_kg_m2`` and
``facets`` -- which the engine, Monte Carlo and long runs read exactly as
when they are typed in. :func:`stale_fields` says which of them no longer
match the model.

**Mass bookkeeping.** The model's mass is what the hub carries.
``dry_mass_kg`` counts flexible solar arrays too (they are their own state
effectors with their own mass, see ``engine.solar_arrays``), so applying
adds their mass to the model's. Parts drawn for an array should therefore
have ``counts_toward_mass`` off. Station-keeping propellant stays outside
``dry_mass_kg``, as before.

``visible`` only controls drawing (the editor and the 3D views); a hidden part
still has its mass and faces.
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..hashing import file_sha256  # model3d.model.file_sha256, as callers import it
from ..schema.scenario import FacetConfig
from . import mass_properties as mp
from . import mesh_files, obj_io, shapes, surfaces
from .geometry import Mesh, rotation_matrix

# Applied values that differ from the model's by less than this are the
# same (rounding in the saved file).
_STALE_RELATIVE = 1.0e-6  # [-]


@dataclass
class DerivedPart:
    """One part as drawn: its body-frame mesh and colour, or the reason it
    could not be built."""

    name: str
    mesh: Mesh | None
    color: tuple[float, float, float]
    visible: bool
    error: str | None = None
    # Body frame; None when the part has no mass that counts (its share of ``DerivedModel.computed``).
    mass_properties: mp.MassProperties | None = None


@dataclass
class DerivedModel:
    parts: list[DerivedPart] = field(default_factory=list)
    computed: mp.MassProperties = field(default_factory=mp.zero)  # from the parts that count toward mass
    mass_properties: mp.MassProperties | None = None  # per mass_properties_source; None when there is no mass
    faces: list[shapes.Face] = field(default_factory=list)  # body frame, with "part: face" names
    facets: list[FacetConfig] | None = None  # None when there are none or too many
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def projected_areas_m2(self) -> dict[str, float]:
        """Area seen from +x, -x, +y, -y, +z and -z [m^2]."""
        axes = {"+x": [1, 0, 0], "-x": [-1, 0, 0], "+y": [0, 1, 0], "-y": [0, -1, 0], "+z": [0, 0, 1], "-z": [0, 0, -1]}
        return {name: surfaces.projected_area_m2(self.faces, d) for name, d in axes.items()}

    def bounds(self) -> tuple[np.ndarray, np.ndarray] | None:
        meshes = [p.mesh for p in self.parts if p.mesh is not None and len(p.mesh.vertices)]
        if not meshes:
            return None
        return (np.min([m.vertices.min(axis=0) for m in meshes], axis=0),
                np.max([m.vertices.max(axis=0) for m in meshes], axis=0))



def mesh_path(mesh_config, base_dir) -> Path:
    """A model mesh file's path: as written if absolute, else relative to
    ``base_dir`` (the scenario file's folder)."""
    path = Path(mesh_config.path).expanduser()
    if path.is_absolute() or base_dir is None:
        return path
    return Path(base_dir) / path


class MeshCache:
    """Read mesh files (``.obj``, ``.stl``, ``.gltf``, ``.glb``) once per
    (path, size, modification time, units, up axis), and each mesh part's
    unit-mass properties and faces once per
    (file, group, scale, distribution). An editor keeps one for its
    lifetime; :func:`derive` makes a fresh one when given none.

    Only the newest version of each file is kept: reading a file that
    changed on disk drops its older versions and their parts (audit 2026-12
    CQ-15). Before, the cache kept every saved version for the life of the
    process, and a part's properties, keyed by the file's path only, stayed
    those of the version first read."""

    def __init__(self) -> None:
        self._files: dict[tuple, obj_io.ObjFile] = {}
        self._parts: dict[tuple, tuple] = {}
        # Each part as placed by the last derive (review ME-10): (body mesh, its faces in the surface model).
        self._placed: dict[tuple, tuple] = {}
        self._placed_used: set[tuple] = set()
        # The editor derives in a worker as well as on the GUI thread: one derive at a time per cache.
        self.lock = threading.RLock()

    def read(self, path: Path, units: str, up_axis: str) -> obj_io.ObjFile:
        stat = path.stat()
        resolved = str(path.resolve())
        key = (resolved, stat.st_size, stat.st_mtime_ns, units, up_axis)
        with self.lock:
            if key not in self._files:
                self._forget_older(resolved, key[1:3])
                self._files[key] = mesh_files.read_mesh(path, units=units, up_axis=up_axis)
            return self._files[key]

    def _forget_older(self, resolved: str, version: tuple) -> None:
        """Drop the versions of the file ``resolved`` other than ``version``
        (size, modification time), and every part read from that file."""
        older = [key for key in self._files if key[0] == resolved and key[1:3] != version]
        if not older:
            return
        for key in older:
            del self._files[key]
        self._parts = {key: value for key, value in self._parts.items()
                       if str(Path(key[0][0]).resolve()) != resolved}
        self._placed.clear()  # rebuilt as needed: a placed mesh part does not say which file it came from

    def placed(self, key: tuple, build):
        """``build()`` -- a part placed in the body frame, ``(mesh, faces)``
        -- once per ``key`` (everything the result depends on). Only the
        keys one derive used are kept for the next (:meth:`start_derive`,
        :meth:`end_derive`), so moving a part does not pile up its old
        placements. The faces are shared between derives: nothing changes
        a face after :func:`derive` made it."""
        self._placed_used.add(key)
        if key not in self._placed:
            self._placed[key] = build()
        return self._placed[key]

    def start_derive(self) -> None:
        self._placed_used = set()

    def end_derive(self) -> None:
        self._placed = {key: value for key, value in self._placed.items() if key in self._placed_used}

    def mesh_part(self, file_key: tuple, group: obj_io.ObjGroup, scale: tuple, shell: bool):
        """``(scaled_mesh, unit-mass properties or MassPropertiesError, local faces)``."""
        key = (file_key, group.name, scale, shell)
        with self.lock:
            return self._mesh_part(key, group, scale, shell)

    def _mesh_part(self, key: tuple, group: obj_io.ObjGroup, scale: tuple, shell: bool):
        if key not in self._parts:
            scaled = group.mesh.transformed(np.eye(3), [0.0, 0.0, 0.0], scale=scale).welded()
            try:
                unit = mp.shell_mesh(scaled, 1.0) if shell else mp.solid_mesh(scaled, 1.0)
            except mp.MassPropertiesError as exc:
                unit = exc
            self._parts[key] = (scaled, unit, surfaces.mesh_faces(scaled))
        return self._parts[key]


def _scaled(unit: mp.MassProperties, mass_kg: float) -> mp.MassProperties:
    return mp.MassProperties(mass_kg, unit.center_of_mass_m, unit.inertia_kg_m2 * mass_kg)


def _typed(model) -> mp.MassProperties | None:
    typed = model.mass_properties
    if typed is None:
        return None
    return mp.MassProperties(typed.mass_kg, typed.center_of_mass_b_m, np.reshape(typed.inertia_kg_m2, (3, 3)))


CONFIGURATIONS = ("deployed", "stowed")


def poses(model, configuration: str = "deployed") -> dict:
    """``{part name: (position_b_m, rotation_deg)}`` of the parts that are
    elsewhere in ``configuration``: the stowed poses, or nothing for the
    deployed configuration (the parts' own placement)."""
    if configuration not in CONFIGURATIONS:
        raise ValueError(f"configuration {configuration!r} must be one of {CONFIGURATIONS}")
    if configuration == "deployed":
        return {}
    return {pose.part: (pose.position_b_m, pose.rotation_deg) for pose in getattr(model, "stowed", [])}


def placements(model, configuration: str = "deployed", joint_angles: dict | None = None) -> dict:
    """``{part name: (R, p)}``: each part's rotation and position in the
    body frame (``x_B = R x_local + p``) in ``configuration``. A part in a
    group (slice S12) is placed in the group's frame, and the group in its
    parent's; a part in no group is placed as it says, exactly as before
    groups. The joints (slice S13, :func:`joint_angles`) then turn the
    parts they carry; ``joint_angles`` (``{joint name: deg}``) replaces
    the angles the configuration gives (the editor's deploy slider)."""
    moved = poses(model, configuration)
    result = {}
    for part in model.parts:
        position, rotation_deg = moved.get(part.name, (part.position_b_m, part.rotation_deg))
        rotation, at = rotation_matrix(rotation_deg), np.asarray(position, dtype=float)
        for group in model.group_chain(getattr(part, "group", "")) if getattr(part, "group", "") else ():
            frame = rotation_matrix(group.rotation_deg)
            rotation, at = frame @ rotation, frame @ at + np.asarray(group.position_b_m, dtype=float)
        result[part.name] = (rotation, at)
    _articulate(model, result, configuration, set(moved), joint_angles)
    return result


def joint_angles(model, configuration: str = "deployed") -> dict:
    """``{joint name: deg}``: the angle each joint takes in
    ``configuration``: its ``angle_deg`` deployed, its
    ``stowed_angle_deg`` stowed when set (else ``angle_deg``)."""
    if configuration not in CONFIGURATIONS:
        raise ValueError(f"configuration {configuration!r} must be one of {CONFIGURATIONS}")
    angles = {}
    for joint in getattr(model, "joints", []):
        stowed = joint.stowed_angle_deg if configuration == "stowed" else None
        angles[joint.name] = float(joint.angle_deg if stowed is None else stowed)
    return angles


def axis_rotation(axis, angle_deg: float) -> np.ndarray:
    """The rotation by ``angle_deg`` about the direction ``axis`` (right hand)."""
    axis = np.asarray(axis, dtype=float)
    axis = axis / np.linalg.norm(axis)
    angle = np.radians(float(angle_deg))
    cross = np.array([[0.0, -axis[2], axis[1]], [axis[2], 0.0, -axis[0]], [-axis[1], axis[0], 0.0]])
    return np.eye(3) + np.sin(angle) * cross + (1.0 - np.cos(angle)) * (cross @ cross)


def _articulate(model, placed: dict, configuration: str, posed: set, angles: dict | None) -> None:
    """Turn the parts each joint carries in ``placed`` (in place) by its
    angle about its hinge line, inner joints first (the one that carries
    fewer parts: validation makes the carried sets nested or apart). A
    joint at 0 deg changes nothing, so a model whose joints are all at 0
    places its parts bit for bit as without them. A part with a stowed
    pose of its own (``posed``) keeps it when stowed."""
    joints = list(getattr(model, "joints", []))
    if not joints:
        return
    given = joint_angles(model, configuration)
    given.update(angles or {})
    carried = {joint.name: model.joint_parts(joint) for joint in joints}
    for joint in sorted(joints, key=lambda j: len(carried[j.name])):
        angle = float(given.get(joint.name, 0.0))
        if angle == 0.0:
            continue
        turn = axis_rotation(joint.axis_b, angle)
        origin = np.asarray(joint.origin_b_m, dtype=float)
        for name in carried[joint.name]:
            if name not in placed or (configuration == "stowed" and name in posed):
                continue
            rotation, at = placed[name]
            placed[name] = (turn @ rotation, turn @ (at - origin) + origin)


def group_frame(model, name: str) -> tuple[np.ndarray, np.ndarray]:
    """``(R, p)`` of group ``name``'s frame in the body frame (identity for "")."""
    rotation, at = np.eye(3), np.zeros(3)
    for group in model.group_chain(name):
        frame = rotation_matrix(group.rotation_deg)
        rotation, at = frame @ rotation, frame @ at + np.asarray(group.position_b_m, dtype=float)
    return rotation, at


def derive(model, base_dir=None, cache: MeshCache | None = None, configuration: str = "deployed",
           joint_angles: dict | None = None) -> DerivedModel:
    """See the module docstring. ``base_dir`` resolves relative mesh paths.
    ``configuration`` places the parts as deployed (their own placement)
    or stowed (``model.stowed`` poses): meshes, faces and the computed
    mass properties all follow it. The joints (slice S13) turn their
    parts by the configuration's angles, or by ``joint_angles``
    (``{joint name: deg}``) where given. Mounted equipment with a mass
    (``model.equipment``) adds a point mass at its mount."""
    cache = cache or MeshCache()
    with cache.lock:
        cache.start_derive()
        try:
            return _derive(model, base_dir, cache, configuration, joint_angles)
        finally:
            cache.end_derive()


def _placed_part(part, local_mesh, local_faces, rotation, position) -> tuple[Mesh, list]:
    """A part's body-frame mesh and its faces in the surface model, named after it."""
    faces = []
    if part.in_surface_model:
        excluded = set(part.excluded_faces)
        for face in surfaces.placed_faces(local_faces, rotation, position):
            if face.group not in excluded and face.area_m2 > 0.0:
                face.name = f"{part.name}: {face.name}"
                faces.append(face)
    return local_mesh.transformed(rotation, position), faces


def _built_part(part, placed: tuple, files: dict, cache: MeshCache) -> tuple:
    """``(body mesh, faces, rotation, position, local mass properties or
    None, mass error or None)`` of one part, placed at ``placed`` (``(R,
    p)``, :func:`placements`). Raises ValueError, KeyError or
    MassPropertiesError when the part cannot be built."""
    rotation, position = placed
    shell = part.distribution == "shell"
    # Everything the placed mesh and faces depend on (review ME-10: one edit re-places one part).
    where = (part.name, tuple(position.tolist()), tuple(rotation.ravel().tolist()),
             bool(part.in_surface_model), tuple(sorted(set(part.excluded_faces))))
    if part.shape == "mesh":
        if part.mesh_index not in files:
            raise ValueError("its mesh file could not be read")
        file_key, obj = files[part.mesh_index]
        try:
            group = obj.group(part.mesh_group)
        except KeyError:
            raise ValueError(f"the mesh file has no group {part.mesh_group!r}") from None
        scale = tuple(float(s) for s in part.scale)
        scaled, unit, local_faces = cache.mesh_part(file_key, group, scale, shell)
        body_mesh, faces = cache.placed(("mesh", file_key, group.name, scale, shell, *where),
                                        lambda: _placed_part(part, scaled, local_faces, rotation, position))
        if isinstance(unit, Exception):
            return body_mesh, faces, rotation, position, None, str(unit)
        return body_mesh, faces, rotation, position, _scaled(unit, float(part.mass_kg)), None
    dims = {k: float(v) for k, v in part.dimensions_m.items()}

    def build():
        local_mesh = shapes.mesh(part.shape, dims, sides=part.sides, segments=part.segments)
        local_faces = shapes.faces(part.shape, dims, sides=part.sides, segments=part.segments)
        return _placed_part(part, local_mesh, local_faces, rotation, position)

    body_mesh, faces = cache.placed(("shape", part.shape, tuple(sorted(dims.items())), part.sides, part.segments,
                                     *where), build)
    local_mass = shapes.mass_properties(part.shape, dims, float(part.mass_kg), shell, sides=part.sides)
    return body_mesh, faces, rotation, position, local_mass, None


def _derive(model, base_dir, cache: MeshCache, configuration: str, angles: dict | None = None) -> DerivedModel:
    placed = placements(model, configuration, angles)
    result = DerivedModel()
    files: dict[int, tuple[tuple, obj_io.ObjFile]] = {}
    for index, mesh_config in enumerate(model.meshes):
        path = mesh_path(mesh_config, base_dir)
        try:
            obj = cache.read(path, mesh_config.units, mesh_config.up_axis)
        except (OSError, obj_io.ObjError) as exc:
            result.errors.append(f"mesh file {mesh_config.path}: {exc}")
            continue
        files[index] = ((str(path), mesh_config.units, mesh_config.up_axis), obj)
        if mesh_config.sha256 and file_sha256(path) != mesh_config.sha256:
            result.warnings.append(f"mesh file {mesh_config.path} changed since it was imported (SHA-256 differs)")

    bodies: list[mp.MassProperties] = []
    for part in model.parts:
        color = tuple(float(c) for c in part.color)
        try:
            body_mesh, faces, rotation, position, local_mass, mass_error = _built_part(part, placed[part.name], files,
                                                                                       cache)
        except (ValueError, KeyError, mp.MassPropertiesError) as exc:
            result.parts.append(DerivedPart(part.name, None, color, part.visible, str(exc)))
            result.errors.append(f"part {part.name!r}: {exc}")
            continue
        derived_part = DerivedPart(part.name, body_mesh, color, part.visible)
        result.parts.append(derived_part)
        if part.counts_toward_mass and part.mass_kg > 0.0:
            if mass_error is not None:
                result.errors.append(f"part {part.name!r}: {mass_error}")
            else:
                derived_part.mass_properties = mp.placed(local_mass, rotation, position)
                bodies.append(derived_part.mass_properties)
        result.faces.extend(faces)

    from .equipment import equipment_point_masses

    bodies += equipment_point_masses(model, configuration)
    result.computed = mp.combine(bodies)
    if model.mass_properties_source == "computed":
        result.mass_properties = result.computed if result.computed.mass_kg > 0.0 else None
        if result.mass_properties is None:
            result.warnings.append("no part has a mass that counts toward the spacecraft's mass")
    else:
        result.mass_properties = _typed(model)

    if result.faces:
        if len(result.faces) > surfaces.MAX_FACETS:
            result.warnings.append(f"the model gives {len(result.faces)} facets, more than {surfaces.MAX_FACETS}: "
                                   "leave some parts out of the surface model, or simplify the mesh")
        else:
            result.facets = [FacetConfig(name=face.name, area_m2=float(face.area_m2),
                                         normal_b=[float(v) for v in face.normal],
                                         location_b=[float(v) for v in face.centroid_m],
                                         **_coefficients(model, face.name)) for face in result.faces]

    box = result.bounds()
    if box is not None and result.mass_properties is not None:
        low, high = box
        com = result.mass_properties.center_of_mass_m
        margin = 1.0e-6 + 0.01 * float(np.max(high - low))
        if np.any(com < low - margin) or np.any(com > high + margin):
            result.warnings.append("the center of mass lies outside the model")
    return result


def _coefficients(model, face_name: str) -> dict:
    """A facet's coefficients: its part's, or the part's face property for
    that face (``model.face_properties``, by face group: ``side k`` belongs
    to ``sides``) where one sets them."""
    part_name, face = face_name.split(": ", 1)
    part = next(p for p in model.parts if p.name == part_name)
    values = {"drag_coeff": float(part.drag_coeff), "specular_coeff": float(part.specular_coeff),
              "diffuse_coeff": float(part.diffuse_coeff)}
    override = face_property(model, part_name, face)
    if override is not None:
        for name in ("specular_coeff", "diffuse_coeff"):
            if getattr(override, name) is not None:
                values[name] = float(getattr(override, name))
    return values


def face_group(face: str) -> str:
    """The face group of a face name (``MODEL_SHAPE_FACES``): ``side 3`` is
    in ``sides``, ``+x`` is its own."""
    return "sides" if face.startswith("side ") else face


def face_property(model, part_name: str, face: str):
    """The :class:`~spacemissionstudio.schema.scenario.FacePropertyConfig`
    for a face of a part, or None."""
    group = face_group(face)
    return next((fp for fp in getattr(model, "face_properties", []) if fp.part == part_name and fp.face == group), None)


def _arrays_mass_kg(sc_config) -> float:
    return float(sum(array.mass_kg for array in sc_config.solar_arrays))


def _clean(value: float) -> float:
    """A float rounded to 10 significant digits, so a saved file does not
    carry floating-point noise such as 1.2000000000000002."""
    return float(f"{value:.10g}") if value != 0.0 else 0.0


# Below these, a value is summation noise (an octagon's corners add up to
# 1e-17 m, not to 0): tidied to exactly zero.
_POSITION_NOISE_M = 1.0e-9  # [m]
_INERTIA_NOISE_RELATIVE = 1.0e-12  # [-] of the largest moment


def tidy(props: mp.MassProperties) -> mp.MassProperties:
    """``props`` with summation noise set to zero, the inertia made exactly
    symmetric, and everything rounded to 10 significant digits."""
    com = np.where(np.abs(props.center_of_mass_m) < _POSITION_NOISE_M, 0.0, props.center_of_mass_m)
    inertia = 0.5 * (props.inertia_kg_m2 + props.inertia_kg_m2.T)
    floor = _INERTIA_NOISE_RELATIVE * float(np.max(np.abs(inertia))) if inertia.size else 0.0
    inertia = np.where(np.abs(inertia) < floor, 0.0, inertia)
    clean = np.vectorize(_clean)
    return mp.MassProperties(_clean(props.mass_kg), clean(com), clean(inertia))


def applied_values(sc_config, derived: DerivedModel, orbit_only: bool = False) -> dict:
    """The field values :func:`apply` would write: a subset of
    ``dry_mass_kg``, ``center_of_mass_b_m``, ``inertia_kg_m2`` and
    ``facets``. Facets are left alone in an orbit-only scenario, which
    cannot use them."""
    model = sc_config.model
    values: dict = {}
    if model.apply_mass_properties and derived.mass_properties is not None:
        props = tidy(derived.mass_properties)
        values["dry_mass_kg"] = _clean(props.mass_kg + _arrays_mass_kg(sc_config))
        values["center_of_mass_b_m"] = [float(v) for v in props.center_of_mass_m]
        values["inertia_kg_m2"] = [float(v) for v in props.inertia_kg_m2.reshape(9)]
    if model.apply_facets and not orbit_only and derived.facets is not None:
        values["facets"] = derived.facets
    return values


def apply(sc_config, derived: DerivedModel, orbit_only: bool = False) -> list[str]:
    """Write :func:`applied_values` into ``sc_config``; returns the names of
    the fields written."""
    values = applied_values(sc_config, derived, orbit_only=orbit_only)
    for name, value in values.items():
        setattr(sc_config, name, value)
    return list(values)


def _differs(a, b) -> bool:
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    scale = max(float(np.max(np.abs(a))) if a.size else 0.0, float(np.max(np.abs(b))) if b.size else 0.0, 1.0e-9)
    return a.shape != b.shape or float(np.max(np.abs(a - b))) > _STALE_RELATIVE * scale


def stale_fields(sc_config, derived: DerivedModel, orbit_only: bool = False) -> list[str]:
    """The fields whose stored values no longer match what the model
    gives (the model was edited, or the fields were edited by hand)."""
    stale = []
    for name, value in applied_values(sc_config, derived, orbit_only=orbit_only).items():
        current = getattr(sc_config, name)
        if name == "facets":
            if len(current) != len(value) or any(
                    c.name != v.name or _differs([c.area_m2, *c.normal_b, *c.location_b, c.drag_coeff,
                                                  c.specular_coeff, c.diffuse_coeff],
                                                 [v.area_m2, *v.normal_b, *v.location_b, v.drag_coeff,
                                                  v.specular_coeff, v.diffuse_coeff])
                    for c, v in zip(current, value)):
                stale.append(name)
        elif _differs(current, value):
            stale.append(name)
    return stale


def obj_groups(derived: DerivedModel, visible_only: bool = True) -> list[obj_io.ObjGroup]:
    """The built parts as ``.obj`` groups (body frame), for an export."""
    return [obj_io.ObjGroup(p.name, p.mesh, p.color) for p in derived.parts
            if p.mesh is not None and (p.visible or not visible_only)]


@dataclass(frozen=True)
class PrincipalAxis:
    """One principal axis: its moment [kg m^2], unit direction in the body
    frame, the body axis nearest to it ("+y", "-x", ...) and the angle
    between them [deg]."""

    moment_kg_m2: float
    direction: tuple[float, float, float]
    nearest_body_axis: str
    off_axis_deg: float


def principal_axes(props: mp.MassProperties) -> list[PrincipalAxis]:
    """The principal axes of ``props``, smallest moment first."""
    props = tidy(props)
    moments, axes = props.principal()
    axes = np.where(np.abs(axes) < 1.0e-9, 0.0, axes) + 0.0  # no "-0.0000"
    result = []
    for k in range(3):
        axis = axes[:, k]
        biggest = int(np.argmax(np.abs(axis)))
        angle = math.degrees(math.acos(min(1.0, abs(float(axis[biggest])))))
        sign = "+" if axis[biggest] >= 0.0 else "-"
        result.append(PrincipalAxis(float(moments[k]), (float(axis[0]), float(axis[1]), float(axis[2])),
                                    f"{sign}{'xyz'[biggest]}", angle))
    return result


def principal_summary(props: mp.MassProperties) -> list[str]:
    """Short lines describing mass properties, for the CLI and the editor."""
    props = tidy(props)
    moments, axes = props.principal()
    axes = np.where(np.abs(axes) < 1.0e-9, 0.0, axes) + 0.0  # no "-0.0000"
    com = props.center_of_mass_m
    i = props.inertia_kg_m2
    lines = [f"mass {props.mass_kg:.6g} kg",
             f"center of mass [{com[0]:.6g}, {com[1]:.6g}, {com[2]:.6g}] m from B",
             "inertia about it [kg m^2]: "
             f"Ixx {i[0, 0]:.6g}, Iyy {i[1, 1]:.6g}, Izz {i[2, 2]:.6g}, "
             f"Ixy {i[0, 1]:.6g}, Ixz {i[0, 2]:.6g}, Iyz {i[1, 2]:.6g}",
             "principal moments [kg m^2]: " + ", ".join(f"{m:.6g}" for m in moments)]
    for k in range(3):
        axis = axes[:, k]
        angle = math.degrees(math.acos(min(1.0, abs(float(axis[int(np.argmax(np.abs(axis)))])))))
        lines.append(f"  axis {k + 1}: [{axis[0]:.4f}, {axis[1]:.4f}, {axis[2]:.4f}] "
                     f"({angle:.1f} deg from the nearest body axis)")
    return lines
