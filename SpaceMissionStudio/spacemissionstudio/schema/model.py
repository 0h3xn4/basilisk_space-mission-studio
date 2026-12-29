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

"""A spacecraft's 3D model in the scenario file (``spacecraft[i].model``):
its parts and meshes, mass properties, mounted equipment, face
properties, materials, mass budget, launcher envelope, observer sites
and model analyses. The geometry itself is ``model3d``'s; these records
need no numpy. ``schema.scenario`` re-exports every name (audit CQ-08:
the schema split per section, as ``thermal`` and ``budgets`` already
were)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .base import _finite_vector, _is_direction_vector, _is_finite_number, name_error, _prefixed, _require


# A spacecraft's 3D model (SpacecraftModelConfig): the shapes it is built
# from and the dimensions each takes, in the order forms show them. The
# geometry itself (meshes, mass properties, facets) is model3d's; these
# names live here so validation needs no numpy.
MODEL_SHAPE_DIMENSIONS = {
    "box": ("x", "y", "z"),
    "prism": ("width_across_flats", "height"),
    "cylinder": ("diameter", "height"),
    "cone": ("base_diameter", "height"),
    "sphere": ("diameter",),
    "panel": ("width", "length", "thickness"),
    "mesh": (),
}
MODEL_SHAPES = tuple(MODEL_SHAPE_DIMENSIONS)
# The face names a part can leave out of the surface model; "sides" stands
# for all side faces of a prism, cylinder or cone. An imported mesh's plane
# faces are grouped by the part-frame axis their normal points along most
# (model editor review slice S14, decision OP-1).
MESH_FACE_GROUPS = ("+x", "-x", "+y", "-y", "+z", "-z")
MODEL_SHAPE_FACES = {
    "box": ("+x", "-x", "+y", "-y", "+z", "-z"),
    "prism": ("+z", "-z", "sides"),
    "cylinder": ("+z", "-z", "sides"),
    "cone": ("-z", "sides"),
    "sphere": (),
    "panel": ("+z", "-z"),
    "mesh": MESH_FACE_GROUPS,
}
MODEL_DISTRIBUTIONS = ("solid", "shell")
MASS_PROPERTIES_SOURCES = ("computed", "typed", "imported")
MESH_UNITS = ("m", "mm", "cm", "in")
MESH_UP_AXES = ("z", "y")


@dataclass
class ModelMeshConfig:
    """An imported mesh file that a model's ``mesh`` parts come from:
    ``.obj``, ``.stl``, ``.gltf`` or ``.glb``, read by its extension (review
    slice S10). ``.obj`` and STL files carry no unit or up direction, so
    both are recorded; a glTF file's are metres and "y" (its format's)."""

    path: str  # absolute, or relative to the scenario file
    sha256: str = ""  # [-] of the file when it was imported; "" when not recorded
    units: str = "m"  # one of MESH_UNITS
    up_axis: str = "z"  # one of MESH_UP_AXES: "y" for files exported Y-up

    def validate(self, where: str) -> None:
        _require(isinstance(self.path, str) and bool(self.path.strip()), f"{where}: path must not be empty")
        _require(self.sha256 == "" or (len(self.sha256) == 64 and all(c in "0123456789abcdef" for c in self.sha256)),
                 f"{where}: sha256 must be empty or 64 lowercase hex digits")
        _require(self.units in MESH_UNITS, f"{where}: units {self.units!r} must be one of {MESH_UNITS}")
        _require(self.up_axis in MESH_UP_AXES, f"{where}: up_axis {self.up_axis!r} must be one of {MESH_UP_AXES}")


@dataclass
class ModelPartConfig:
    """One part of a 3D model: a simple shape, or a group of an imported
    mesh, placed in the body frame and given a mass and surface properties.

    The part's local frame is turned by ``rotation_deg = [roll, pitch,
    yaw]`` (yaw about z, then pitch about the new y, then roll about the
    new x) and moved by ``position_b_m``. ``scale`` applies to mesh parts
    only, in the mesh's own axes, before the rotation. A part in a
    ``group`` is placed in the group's frame, not the body frame (review
    slice S12): moving the group moves its parts.
    """

    name: str
    shape: str  # one of MODEL_SHAPES
    dimensions_m: dict = field(default_factory=dict)  # [m] the keys MODEL_SHAPE_DIMENSIONS gives for the shape
    sides: int = 8  # prism only: an octagon by default
    segments: int = 16  # cylinder, cone, sphere: sides they are drawn and faceted with
    mesh_index: int | None = None  # mesh parts: index into SpacecraftModelConfig.meshes
    mesh_group: str = ""  # mesh parts: the group (o/g name) in that file
    position_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m]
    rotation_deg: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [deg] roll, pitch, yaw (3-2-1)
    scale: list = field(default_factory=lambda: [1.0, 1.0, 1.0])  # [-] mesh parts only
    color: list = field(default_factory=lambda: [0.7, 0.7, 0.7])  # [-] RGB, each 0..1
    visible: bool = True
    mass_kg: float = 0.0  # [kg]
    distribution: str = "solid"  # "solid": through the volume; "shell": over the surface
    counts_toward_mass: bool = True  # False for a part whose mass is modelled elsewhere (a flexible array)
    in_surface_model: bool = True  # its outer faces become drag/SRP facets
    excluded_faces: list = field(default_factory=list)  # names from MODEL_SHAPE_FACES left out of the facets
    drag_coeff: float = 2.2  # [-]
    specular_coeff: float = 0.3  # [-]
    diffuse_coeff: float = 0.1  # [-]
    # The analyses built on the model (written only when set): the part's
    # material (config.materials, or one of the model's own), its mass
    # maturity category and its subsystem, for the mass budget.
    material: str = ""
    maturity: str = ""
    subsystem: str = ""
    # Where the part was imported from (written only when set): the source
    # object's identifier, e.g. an IDM-CIC shape occurrence's fullId, which
    # a re-import matches on (the user manual, chapter 15, "A 3D model of the spacecraft").
    source_id: str = ""
    # The group (ModelGroupConfig.name) the part belongs to, or "" (written only when set; slice S12).
    group: str = ""

    def validate(self, where: str, mesh_count: int) -> None:
        _require(name_error("part", self.name) is None, _prefixed(where, name_error("part", self.name)))
        where = f"{where}: part {self.name!r}"
        _require(self.shape in MODEL_SHAPES, f"{where}: shape {self.shape!r} must be one of {MODEL_SHAPES}")
        expected = set(MODEL_SHAPE_DIMENSIONS[self.shape])
        _require(set(self.dimensions_m) == expected,
                 f"{where}: a {self.shape} needs dimensions_m with exactly {sorted(expected)}, "
                 f"got {sorted(self.dimensions_m)}")
        for key, value in self.dimensions_m.items():
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                     and 0.0 < value <= 1000.0, f"{where}: dimensions_m[{key!r}] must be in (0, 1000] m")
        _require(isinstance(self.sides, int) and 3 <= self.sides <= 64, f"{where}: sides must be 3 to 64")
        _require(isinstance(self.segments, int) and 8 <= self.segments <= 256, f"{where}: segments must be 8 to 256")
        if self.shape == "mesh":
            _require(isinstance(self.mesh_index, int) and 0 <= self.mesh_index < mesh_count,
                     f"{where}: mesh_index must name one of the model's {mesh_count} mesh file(s)")
            _require(bool(self.mesh_group), f"{where}: mesh_group must name a group of the mesh file")
        _require(_finite_vector(self.position_b_m), f"{where}: position_b_m must be a finite [x, y, z] in m")
        _require(_finite_vector(self.rotation_deg), f"{where}: rotation_deg must be a finite [roll, pitch, yaw]")
        _require(_finite_vector(self.scale) and all(v != 0.0 for v in self.scale),
                 f"{where}: scale must be three finite, non-zero factors")
        _require(_finite_vector(self.color) and all(0.0 <= v <= 1.0 for v in self.color),
                 f"{where}: color must be [r, g, b], each 0 to 1")
        _require(isinstance(self.mass_kg, (int, float)) and math.isfinite(self.mass_kg)
                 and 0.0 <= self.mass_kg <= 1.0e6, f"{where}: mass_kg must be in [0, 1e6]")
        _require(self.distribution in MODEL_DISTRIBUTIONS,
                 f"{where}: distribution {self.distribution!r} must be one of {MODEL_DISTRIBUTIONS}")
        allowed = MODEL_SHAPE_FACES[self.shape]
        bad = [face for face in self.excluded_faces if face not in allowed]
        _require(not bad, f"{where}: excluded_faces {bad} are not faces of a {self.shape}"
                 + (f" (it has {list(allowed)})" if allowed else ""))
        _require(isinstance(self.drag_coeff, (int, float)) and 0.0 <= self.drag_coeff <= 10.0,
                 f"{where}: drag_coeff must be in [0, 10]")
        _require(0.0 <= self.specular_coeff <= 1.0 and 0.0 <= self.diffuse_coeff <= 1.0
                 and self.specular_coeff + self.diffuse_coeff <= 1.0,
                 f"{where}: specular_coeff and diffuse_coeff must each be in [0, 1] and sum to at most 1")
        for name in ("material", "maturity", "subsystem", "source_id", "group"):
            _require(isinstance(getattr(self, name), str), f"{where}: {name} must be text")


@dataclass
class ModelGroupConfig:
    """A group of parts (an assembly: a wing, a payload), placed as one
    (review slice S12, finding ME-11). Its frame is turned by
    ``rotation_deg`` and moved by ``position_b_m`` within its ``parent``
    group's frame, or the body frame when it has no parent. Its parts and
    subgroups are placed in its frame. A group of only zeros changes
    nothing."""

    name: str
    position_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m] in the parent's frame
    rotation_deg: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [deg] roll, pitch, yaw (3-2-1)
    parent: str = ""  # the group it sits in, or "" for the body frame

    def validate(self, where: str, group_names) -> None:
        _require(name_error("group", self.name) is None, _prefixed(where, name_error("group", self.name) or ""))
        where = f"{where}: group {self.name!r}"
        _require(_finite_vector(self.position_b_m), f"{where}: position_b_m must be a finite [x, y, z] in m")
        _require(_finite_vector(self.rotation_deg), f"{where}: rotation_deg must be a finite [roll, pitch, yaw]")
        _require(isinstance(self.parent, str) and (self.parent == "" or self.parent in group_names),
                 f"{where}: parent {self.parent!r} is not a group of the model")
        _require(self.parent != self.name, f"{where}: a group cannot be its own parent")


JOINT_ANGLE_LIMIT_DEG = 360.0  # [deg] a joint's limits lie within +- this


@dataclass
class ModelJointConfig:
    """A hinge of the 3D model (review slice S13, articulation): it turns
    the ``parts`` and ``groups`` it carries (a group with its parts and
    subgroups) about the line through ``origin_b_m`` along ``axis_b``,
    both in the body frame of the model as placed.

    At angle 0 the parts are where their placement puts them. The
    deployed model takes ``angle_deg`` (0 by default: nothing moves, so a
    model without joints, or with joints at 0, derives exactly as before).
    The stowed configuration takes ``stowed_angle_deg`` when it is set; a
    part with its own stowed pose keeps that pose. Angles are positive
    about ``axis_b`` (right hand) and lie within ``[min_deg, max_deg]``.

    ``solar_array`` names the spacecraft's solar array the joint is (its
    hinge), for the glTF export, the editor's checks and Results › 3D
    View, which turns the parts with the array's recorded drive (decision
    SAD-11); it changes no result. A joint with the name of a hinged or
    sliding segment does the same for the segment (decision MB-37). Joints may be nested (a panel hinge on a yoke): the parts one
    joint carries are all carried by the other, or none are. The inner
    joint turns first."""

    name: str
    parts: list = field(default_factory=list)  # names of the parts it carries
    groups: list = field(default_factory=list)  # names of the groups it carries (their parts and subgroups)
    origin_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m] a point on the hinge line
    axis_b: list = field(default_factory=lambda: [1.0, 0.0, 0.0])  # [-] the hinge's direction (normalised when used)
    angle_deg: float = 0.0  # [deg] the deployed model's angle
    stowed_angle_deg: float | None = None  # [deg] the stowed configuration's angle; None: as deployed
    min_deg: float = -180.0  # [deg]
    max_deg: float = 180.0  # [deg]
    solar_array: str = ""  # the SolarArrayConfig it is, or ""

    def validate(self, where: str, part_names, group_names) -> None:
        _require(name_error("joint", self.name) is None, _prefixed(where, name_error("joint", self.name) or ""))
        where = f"{where}: joint {self.name!r}"
        _require(isinstance(self.parts, list) and all(isinstance(p, str) for p in self.parts),
                 f"{where}: parts must be a list of part names")
        _require(isinstance(self.groups, list) and all(isinstance(g, str) for g in self.groups),
                 f"{where}: groups must be a list of group names")
        _require(bool(self.parts) or bool(self.groups), f"{where}: it must carry at least one part or group")
        for name in self.parts:
            _require(name in part_names, f"{where}: {name!r} is not a part of the model")
        for name in self.groups:
            _require(name in group_names, f"{where}: {name!r} is not a group of the model")
        _require(len(self.parts) == len(set(self.parts)) and len(self.groups) == len(set(self.groups)),
                 f"{where}: a part or group is named twice")
        _require(_finite_vector(self.origin_b_m), f"{where}: origin_b_m must be a finite [x, y, z] in m")
        _require(_is_direction_vector(self.axis_b), f"{where}: axis_b must be a non-zero, finite [x, y, z]")
        limit = JOINT_ANGLE_LIMIT_DEG
        for name in ("min_deg", "max_deg", "angle_deg"):
            value = getattr(self, name)
            _require(_is_finite_number(value) and -limit <= value <= limit,
                     f"{where}: {name} must be in [-{limit:g}, {limit:g}] deg")
        _require(self.min_deg <= self.max_deg, f"{where}: min_deg must not be above max_deg")
        _require(self.min_deg <= self.angle_deg <= self.max_deg,
                 f"{where}: angle_deg {self.angle_deg:g} must be within its limits [{self.min_deg:g}, {self.max_deg:g}]")
        _require(self.stowed_angle_deg is None
                 or (_is_finite_number(self.stowed_angle_deg) and self.min_deg <= self.stowed_angle_deg <= self.max_deg),
                 f"{where}: stowed_angle_deg must be within its limits [{self.min_deg:g}, {self.max_deg:g}]")
        _require(isinstance(self.solar_array, str), f"{where}: solar_array must be text")


@dataclass
class ModelMassPropertiesConfig:
    """Mass properties typed in, or imported from a file, instead of
    computed from the parts: about the center of mass, in body axes."""

    mass_kg: float  # [kg]
    center_of_mass_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m] from body point B
    inertia_kg_m2: list = field(default_factory=lambda: [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0])  # about it
    source_file: str = ""  # imported: the file's name
    source_sha256: str = ""  # imported: its SHA-256
    # imported: the file's absolute path, so a later change of it is seen (Phase 8c); written only when set
    source_path: str = ""

    def validate(self, where: str) -> None:
        _require(isinstance(self.mass_kg, (int, float)) and math.isfinite(self.mass_kg)
                 and 0.0 < self.mass_kg <= 1.0e6, f"{where}: mass_kg must be in (0, 1e6]")
        _require(_finite_vector(self.center_of_mass_b_m), f"{where}: center_of_mass_b_m must be a finite [x, y, z]")
        _require(_finite_vector(self.inertia_kg_m2, 9), f"{where}: inertia_kg_m2 must be 9 finite numbers (3x3)")


# The analyses built on the 3D model (docs/developer/model-analyses-design.md):
# mounted equipment, the stowed configuration, materials and face properties,
# the mass budget, the launcher envelope. Every field is optional and written
# only when set (Scenario.to_dict), so a scenario without them saves as before.
EQUIPMENT_KINDS = ("camera", "antenna", "thruster", "star_tracker", "sun_sensor", "solar_cell", "radiator", "unit")
LAUNCHER_SHAPES = ("cylinder", "box", "profile")


def _optional_angle(value, low: float, high: float) -> bool:
    return value is None or (_is_finite_number(value) and low <= value <= high)


@dataclass
class MountConfig:
    """Where a piece of equipment sits on the 3D model: a position and a
    boresight, in the frame of ``part`` when set (it then moves with that
    part, e.g. to its stowed place) or else in the body frame.

    Each value left as None comes from the definition the mount belongs to
    (a thruster's ``r_B`` and ``tHat_B``, a sun sensor's ``nHat_B`` and
    ``fov_deg``, the RF antenna's boresight and beamwidth), so nothing is
    given twice (model-analyses decision D-03). Angles: the field of view
    is the full cone angle; the exclusions and the plume are half-angles.
    """

    part: str = ""
    position_m: list | None = None  # [m]
    boresight: list | None = None  # [-] unit vector (normalized when used)
    field_of_view_deg: float | None = None  # [deg] full cone angle
    exclusion_sun_deg: float | None = None  # [deg] half-angle about the boresight
    exclusion_earth_deg: float | None = None  # [deg] from the Earth's limb, atmosphere margin included
    exclusion_moon_deg: float | None = None  # [deg] from the Moon's limb
    earth_atmosphere_km: float | None = None  # [km] added to the Earth's radius for the limb
    plume_half_angle_deg: float | None = None  # [deg] thrusters: the plume cone, along -boresight

    def validate(self, where: str, part_names) -> None:
        _require(isinstance(self.part, str), f"{where}: mount.part must be a part name or empty")
        if self.part:
            _require(part_names is not None, f"{where}: mount.part {self.part!r} needs a 3D model")
            _require(self.part in part_names, f"{where}: mount.part {self.part!r} is not a part of the model")
        _require(self.position_m is None or _finite_vector(self.position_m),
                 f"{where}: mount.position_m must be a finite [x, y, z] in m")
        _require(self.boresight is None or _is_direction_vector(self.boresight),
                 f"{where}: mount.boresight must be a non-zero, finite [x, y, z]")
        _require(_optional_angle(self.field_of_view_deg, 0.0, 360.0) and self.field_of_view_deg != 0.0,
                 f"{where}: mount.field_of_view_deg must be in (0, 360] deg")
        for name in ("exclusion_sun_deg", "exclusion_earth_deg", "exclusion_moon_deg"):
            _require(_optional_angle(getattr(self, name), 0.0, 180.0), f"{where}: mount.{name} must be in [0, 180] deg")
        _require(self.earth_atmosphere_km is None
                 or (_is_finite_number(self.earth_atmosphere_km) and 0.0 <= self.earth_atmosphere_km <= 1000.0),
                 f"{where}: mount.earth_atmosphere_km must be in [0, 1000] km")
        _require(_optional_angle(self.plume_half_angle_deg, 0.0, 90.0) and self.plume_half_angle_deg != 0.0,
                 f"{where}: mount.plume_half_angle_deg must be in (0, 90] deg")


@dataclass
class MountedEquipmentConfig:
    """Equipment the scenario has no other definition for -- a payload
    camera, an orbit thruster's nozzle, a solar-cell panel, a radiator, a
    unit -- mounted on the model. ``mass_kg`` (point mass at the mount)
    counts in the model's computed mass properties and the mass budget;
    ``thrust_n`` is a thruster's force for the authority matrix."""

    name: str
    kind: str  # one of EQUIPMENT_KINDS
    mount: MountConfig = field(default_factory=MountConfig)
    mass_kg: float = 0.0  # [kg]
    maturity: str = ""  # the mass budget's maturity category; "" for none
    subsystem: str = ""  # the mass budget's grouping; "" for none
    thrust_n: float | None = None  # [N] thrusters only
    source_id: str = ""  # where it was imported from, as ModelPartConfig.source_id; written only when set

    def validate(self, where: str, part_names) -> None:
        _require(name_error("equipment", self.name) is None, _prefixed(where, name_error("equipment", self.name)))
        where = f"{where}: equipment {self.name!r}"
        _require(self.kind in EQUIPMENT_KINDS, f"{where}: kind {self.kind!r} must be one of {EQUIPMENT_KINDS}")
        _require(isinstance(self.mount, MountConfig), f"{where}: mount must be an object")
        self.mount.validate(where, part_names)
        _require(self.mount.position_m is not None, f"{where}: mount.position_m is needed")
        _require(self.mount.boresight is not None, f"{where}: mount.boresight is needed")
        _require(_is_finite_number(self.mass_kg) and 0.0 <= self.mass_kg <= 1.0e5,
                 f"{where}: mass_kg must be in [0, 1e5] kg")
        _require(isinstance(self.subsystem, str), f"{where}: subsystem must be text")
        _require(isinstance(self.source_id, str), f"{where}: source_id must be text")
        _require(self.thrust_n is None or (_is_finite_number(self.thrust_n) and 0.0 < self.thrust_n <= 1.0e5),
                 f"{where}: thrust_n must be in (0, 1e5] N")


@dataclass
class PartPoseConfig:
    """Where a part is in the stowed configuration (arrays and antennas
    folded): its position and rotation then, as ``ModelPartConfig`` gives
    them for the deployed one."""

    part: str
    position_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m]
    rotation_deg: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [deg] roll, pitch, yaw (3-2-1)

    def validate(self, where: str, part_names) -> None:
        _require(self.part in part_names, f"{where}: stowed pose names {self.part!r}, not a part of the model")
        _require(_finite_vector(self.position_b_m), f"{where}: stowed {self.part!r}: position_b_m must be finite")
        _require(_finite_vector(self.rotation_deg), f"{where}: stowed {self.part!r}: rotation_deg must be finite")


@dataclass
class FacePropertyConfig:
    """Surface properties of one face of a part, in place of the part's:
    ``face`` is a face group of the part's shape (``MODEL_SHAPE_FACES``:
    "+x", "sides", ...). An imported mesh's faces are grouped by the
    part-frame axis their normal points along most ("+x" to "-z"), which
    stays when the mesh changes (slice S14, decision OP-1; its plane names
    do not, decision D-02)."""

    part: str
    face: str
    material: str = ""
    diffuse_coeff: float | None = None  # [-]
    specular_coeff: float | None = None  # [-]

    def validate(self, where: str, parts_by_name: dict, material_names) -> None:
        _require(self.part in parts_by_name, f"{where}: face property names {self.part!r}, not a part of the model")
        shape = parts_by_name[self.part].shape
        allowed = MODEL_SHAPE_FACES[shape]
        _require(self.face in allowed, f"{where}: face {self.face!r} is not a face of {self.part!r} (a {shape}"
                 + (f": {list(allowed)})" if allowed else ", which takes properties per part only)"))
        _require(self.material == "" or self.material in material_names,
                 f"{where}: material {self.material!r} is not in the library or the model's materials")
        for name in ("diffuse_coeff", "specular_coeff"):
            value = getattr(self, name)
            _require(value is None or (_is_finite_number(value) and 0.0 <= value <= 1.0),
                     f"{where}: {self.part}: {self.face}: {name} must be in [0, 1]")
        diffuse = parts_by_name[self.part].diffuse_coeff if self.diffuse_coeff is None else self.diffuse_coeff
        specular = parts_by_name[self.part].specular_coeff if self.specular_coeff is None else self.specular_coeff
        _require(diffuse + specular <= 1.0, f"{where}: {self.part}: {self.face}: diffuse and specular sum to more than 1")


#: The fields a material may have, with their units (config.materials holds the library).
MATERIAL_FIELDS = (("density_kg_m3", "[kg/m^3]"), ("melting_temperature_k", "[K]"), ("heat_of_fusion_j_kg", "[J/kg]"),
                   ("specific_heat_j_kg_k", "[J/(kg*K)]"), ("emissivity", "[-]"), ("solar_absorptance", "[-]"),
                   ("ao_erosion_yield_cm3_atom", "[cm^3/atom]"))
#: The fields the project material library adds (thermal review R10), with their units.
MATERIAL_LIBRARY_FIELDS = (("conductivity_w_m_k", "[W/(m*K)]"), ("solar_absorptance_eol", "[-]"),
                           ("emissivity_eol", "[-]"), ("eol_years", "[year]"))


@dataclass
class MaterialLibraryConfig:
    """The project material library file a model's materials come from
    (thermal review R10): its path, and the SHA-256 of the file when its
    materials were last copied into the model. The model keeps the copies
    (``materials`` with ``library: true``), so a run never reads the
    file; the editor says when the file and the copies differ."""

    path: str  # absolute, or relative to the scenario file
    sha256: str = ""  # [-] of the file when its materials were copied

    def validate(self, where: str) -> None:
        where = f"{where}: material_library"
        _require(isinstance(self.path, str) and bool(self.path.strip()), f"{where}: path must not be empty")
        _require(self.sha256 == "" or (len(self.sha256) == 64 and all(c in "0123456789abcdef" for c in self.sha256)),
                 f"{where}: sha256 must be empty or 64 lowercase hex digits")


@dataclass
class MaterialConfig:
    """A material of the user's own, beside the library's
    (``config.materials``). Every value is optional; ``source`` says where
    the values come from."""

    name: str
    density_kg_m3: float | None = None  # [kg/m^3]
    melting_temperature_k: float | None = None  # [K]
    heat_of_fusion_j_kg: float | None = None  # [J/kg]
    specific_heat_j_kg_k: float | None = None  # [J/(kg*K)]
    emissivity: float | None = None  # [-]
    solar_absorptance: float | None = None  # [-]
    ao_erosion_yield_cm3_atom: float | None = None  # [cm^3/atom]
    source: str = ""
    # The project material library's fields (thermal review R10), each written only when set: the
    # conductivity, and the optics at the end of life with the mission age they are reached at.
    conductivity_w_m_k: float | None = None  # [W/(m*K)]
    solar_absorptance_eol: float | None = None  # [-] at eol_years and after
    emissivity_eol: float | None = None  # [-] at eol_years and after
    eol_years: float | None = None  # [year] mission age at which the EOL optics are reached
    library: bool | None = None  # True: copied from the model's material library file (model.material_library)

    def validate(self, where: str) -> None:
        _require(isinstance(self.name, str) and bool(self.name.strip()), f"{where}: a material needs a name")
        where = f"{where}: material {self.name!r}"
        for name, _unit in MATERIAL_FIELDS + MATERIAL_LIBRARY_FIELDS:
            value = getattr(self, name)
            _require(value is None or (_is_finite_number(value) and value >= 0.0), f"{where}: {name} must be >= 0")
        for name in ("emissivity", "solar_absorptance", "emissivity_eol", "solar_absorptance_eol"):
            value = getattr(self, name)
            _require(value is None or value <= 1.0, f"{where}: {name} must be in [0, 1]")
        for name in ("emissivity", "solar_absorptance"):
            _require(getattr(self, f"{name}_eol") is None or getattr(self, name) is not None,
                     f"{where}: {name}_eol needs {name}, the value at the beginning of life")
        degrades = self.solar_absorptance_eol is not None or self.emissivity_eol is not None
        _require(not degrades or (self.eol_years is not None and self.eol_years > 0.0),
                 f"{where}: end-of-life optics need eol_years > 0, the mission age they are reached at")
        _require(self.eol_years is None or degrades,
                 f"{where}: eol_years needs solar_absorptance_eol or emissivity_eol")
        _require(self.library in (None, True), f"{where}: library must be true or left out")

    def degrades(self) -> bool:
        """Whether the material has end-of-life optics (R10)."""
        return self.solar_absorptance_eol is not None or self.emissivity_eol is not None


@dataclass
class MassBudgetConfig:
    """The mass budget's settings: the margin policy whose maturity
    categories the parts carry (``config.materials.MASS_MARGIN_POLICIES``),
    a system margin in place of the policy's, and the limit to meet."""

    policy: str = ""  # "" for the default policy
    system_margin_percent: float | None = None  # [%] None: the policy's
    mass_limit_kg: float | None = None  # [kg]
    limit_source: str = ""  # where the limit comes from (a launcher's guide, a port's rating)

    def validate(self, where: str, policies) -> None:
        _require(self.policy == "" or self.policy in policies,
                 f"{where}: mass_budget.policy {self.policy!r} must be one of {sorted(policies)}")
        _require(self.system_margin_percent is None
                 or (_is_finite_number(self.system_margin_percent) and 0.0 <= self.system_margin_percent <= 100.0),
                 f"{where}: mass_budget.system_margin_percent must be in [0, 100]")
        _require(self.mass_limit_kg is None or (_is_finite_number(self.mass_limit_kg) and self.mass_limit_kg > 0.0),
                 f"{where}: mass_budget.mass_limit_kg must be > 0")


@dataclass
class LauncherConfig:
    """The launcher's envelope the stowed spacecraft must fit, and its mass
    and centre-of-mass limits. ``envelope`` names one of the sourced
    envelopes (``analyses.envelopes``) or is "custom": then ``shape`` with
    its dimensions -- a ``cylinder`` (``diameter_m``, ``height_m``), a
    ``box`` (``width_m``, ``depth_m``, ``height_m``) or an axisymmetric
    ``profile`` of ``[height_m, radius_m]`` points. The envelope stands on
    the separation plane through ``origin_b_m``, its axis along ``axis_b``
    (the box's width along ``width_axis_b``)."""

    envelope: str = "custom"
    shape: str = "cylinder"  # one of LAUNCHER_SHAPES
    diameter_m: float | None = None  # [m]
    height_m: float | None = None  # [m]
    width_m: float | None = None  # [m]
    depth_m: float | None = None  # [m]
    profile: list = field(default_factory=list)  # [[height_m, radius_m], ...] rising heights
    origin_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m] the separation plane's centre
    axis_b: list = field(default_factory=lambda: [0.0, 0.0, 1.0])  # [-] up the envelope, from the separation plane
    width_axis_b: list = field(default_factory=lambda: [1.0, 0.0, 0.0])  # [-] box only
    mass_limit_kg: float | None = None  # [kg]
    com_height_limit_m: float | None = None  # [m] above the separation plane
    com_lateral_limit_m: float | None = None  # [m] from the envelope's axis
    source: str = ""  # where the limits come from

    def validate(self, where: str, envelopes) -> None:
        where = f"{where}: launcher"
        _require(self.envelope == "custom" or self.envelope in envelopes,
                 f"{where}: envelope {self.envelope!r} must be \"custom\" or one of {sorted(envelopes)}")
        _require(_finite_vector(self.origin_b_m), f"{where}: origin_b_m must be a finite [x, y, z] in m")
        _require(_is_direction_vector(self.axis_b), f"{where}: axis_b must be a non-zero, finite [x, y, z]")
        if self.envelope == "custom":
            _require(self.shape in LAUNCHER_SHAPES, f"{where}: shape {self.shape!r} must be one of {LAUNCHER_SHAPES}")
            needs = {"cylinder": ("diameter_m", "height_m"), "box": ("width_m", "depth_m", "height_m"),
                     "profile": ()}[self.shape]
            for name in needs:
                value = getattr(self, name)
                _require(_is_finite_number(value) and 0.0 < value <= 100.0, f"{where}: a {self.shape} needs {name} "
                         "in (0, 100] m")
            if self.shape == "box":
                _require(_is_direction_vector(self.width_axis_b), f"{where}: width_axis_b must be a non-zero vector")
            if self.shape == "profile":
                points = self.profile
                _require(isinstance(points, list) and len(points) >= 2
                         and all(_finite_vector(p, 2) and p[1] >= 0.0 for p in points),
                         f"{where}: profile needs at least two [height_m, radius_m] points, radii >= 0")
                heights = [p[0] for p in points]
                _require(all(b > a for a, b in zip(heights, heights[1:])) and heights[0] >= 0.0,
                         f"{where}: profile heights must start at or above 0 m and rise")
        for name in ("mass_limit_kg", "com_height_limit_m", "com_lateral_limit_m"):
            value = getattr(self, name)
            _require(value is None or (_is_finite_number(value) and value > 0.0), f"{where}: {name} must be > 0")


@dataclass
class ObserverSiteConfig:
    """A place on the Earth the spacecraft's brightness is computed from,
    beside the ground stations."""

    name: str
    latitude_deg: float  # [deg] geodetic
    longitude_deg: float  # [deg] east
    altitude_m: float = 0.0  # [m] above the WGS-84 ellipsoid
    min_elevation_deg: float = 10.0  # [deg] above the horizon

    def validate(self, where: str) -> None:
        _require(name_error("observer site", self.name) is None,
                 _prefixed(where, name_error("observer site", self.name)))
        where = f"{where}: observer site {self.name!r}"
        _require(_is_finite_number(self.latitude_deg) and -90.0 <= self.latitude_deg <= 90.0,
                 f"{where}: latitude_deg must be in [-90, 90]")
        _require(_is_finite_number(self.longitude_deg) and -180.0 <= self.longitude_deg <= 360.0,
                 f"{where}: longitude_deg must be in [-180, 360]")
        _require(_is_finite_number(self.altitude_m) and -500.0 <= self.altitude_m <= 1.0e4,
                 f"{where}: altitude_m must be in [-500, 1e4] m")
        _require(_is_finite_number(self.min_elevation_deg) and 0.0 <= self.min_elevation_deg < 90.0,
                 f"{where}: min_elevation_deg must be in [0, 90) deg")


#: The analyses of a run (``ModelAnalysesConfig``'s switches): each follows the attitude.
MODEL_RUN_ANALYSES = ("sensor_blinding", "antenna_obstruction", "disturbance_torques", "array_shading",
                      "surface_exposure", "brightness")


@dataclass
class ModelAnalysesConfig:
    """Which analyses of a run use the 3D model and the mounted equipment
    (each off by default), and their inputs. With none of this, a run
    records and computes nothing new (decision D-01)."""

    sensor_blinding: bool = False  # Sun, Earth and Moon in the sensors' exclusion cones
    antenna_obstruction: bool = False  # parts between the antenna and the ground station during passes
    disturbance_torques: bool = False  # aero, SRP, gravity gradient and magnetic torques, recorded in the run
    residual_dipole_a_m2: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [A*m^2] body frame
    array_shading: bool = False  # solar-cell panels shaded by other parts
    surface_exposure: bool = False  # atomic oxygen fluence and sun hours per face
    brightness: bool = False  # visual magnitude from the ground stations and observer sites
    observers: list = field(default_factory=list)  # list[ObserverSiteConfig]
    samples: int = 256  # [-] ray samples per face or cone

    def validate(self, where: str) -> None:
        where = f"{where}: model_analyses"
        _require(_finite_vector(self.residual_dipole_a_m2) and all(abs(v) <= 1.0e4 for v in self.residual_dipole_a_m2),
                 f"{where}: residual_dipole_a_m2 must be three finite values within 1e4 A*m^2")
        _require(isinstance(self.samples, int) and not isinstance(self.samples, bool) and 16 <= self.samples <= 65536,
                 f"{where}: samples must be an integer from 16 to 65536")
        names = [site.name for site in self.observers]
        _require(len(names) == len(set(names)), f"{where}: observer site names must be unique")
        for site in self.observers:
            site.validate(where)


@dataclass
class SpacecraftModelConfig:
    """A spacecraft's 3D model (see ``spacemissionstudio.model3d``): parts
    built from simple shapes or imported ``.obj`` groups. Applying it
    (``model3d.model.apply``) writes what it derives into the spacecraft's
    own fields -- ``dry_mass_kg``, ``center_of_mass_b_m``, ``inertia_kg_m2``
    and ``facets`` -- which are what the simulation reads; the model is
    kept so it can be edited again."""

    parts: list = field(default_factory=list)  # list[ModelPartConfig]
    meshes: list = field(default_factory=list)  # list[ModelMeshConfig]
    mass_properties_source: str = "computed"  # one of MASS_PROPERTIES_SOURCES
    mass_properties: ModelMassPropertiesConfig | None = None  # for "typed" and "imported"
    apply_mass_properties: bool = True
    apply_facets: bool = True
    # The analyses built on the model (docs/developer/model-analyses-design.md),
    # each written only when set.
    equipment: list = field(default_factory=list)  # list[MountedEquipmentConfig]
    stowed: list = field(default_factory=list)  # list[PartPoseConfig]: the stowed configuration
    face_properties: list = field(default_factory=list)  # list[FacePropertyConfig]
    materials: list = field(default_factory=list)  # list[MaterialConfig]: the model's own
    mass_budget: MassBudgetConfig | None = None
    launcher: LauncherConfig | None = None
    groups: list = field(default_factory=list)  # list[ModelGroupConfig]: assemblies (slice S12); written only when set
    material_library: MaterialLibraryConfig | None = None  # the project library file (R10); written only when set
    joints: list = field(default_factory=list)  # list[ModelJointConfig]: hinges (slice S13); written only when set

    def material_names(self) -> set:
        """The materials a part or face may name: the library's and the
        model's own."""
        from ..config import materials as library

        return set(library.MATERIALS) | {m.name for m in self.materials}

    def validate(self, spacecraft_name: str) -> None:
        where = f"{spacecraft_name}: model"
        _require(bool(self.parts), f"{where} needs at least one part")
        names = [part.name for part in self.parts]
        _require(len(names) == len(set(names)), f"{where}: part names must be unique, got {names}")
        for k, mesh in enumerate(self.meshes):
            mesh.validate(f"{where}: meshes[{k}]")
        for part in self.parts:
            part.validate(where, len(self.meshes))
        self._validate_groups(where)
        self._validate_joints(where, names)
        self._validate_analyses(where, names)
        _require(self.mass_properties_source in MASS_PROPERTIES_SOURCES,
                 f"{where}: mass_properties_source {self.mass_properties_source!r} must be one of "
                 f"{MASS_PROPERTIES_SOURCES}")
        if self.mass_properties_source != "computed":
            _require(self.mass_properties is not None,
                     f"{where}: mass_properties_source {self.mass_properties_source!r} needs mass_properties")
        if self.mass_properties is not None:
            self.mass_properties.validate(f"{where}: mass_properties")

    def group_chain(self, name: str) -> list:
        """The group ``name`` and its parents, innermost first (empty for "")."""
        groups = {group.name: group for group in self.groups}
        chain = []
        while name:
            group = groups.get(name)
            if group is None or group in chain:  # validate() reports both
                break
            chain.append(group)
            name = group.parent
        return chain

    def _validate_groups(self, where: str) -> None:
        names = [group.name for group in self.groups]
        _require(len(names) == len(set(names)), f"{where}: group names must be unique, got {names}")
        for group in self.groups:
            group.validate(where, names)
            seen, parent = {group.name}, group.parent
            while parent:
                _require(parent not in seen, f"{where}: group {group.name!r} is inside itself (through {parent!r})")
                seen.add(parent)
                parent = next(g.parent for g in self.groups if g.name == parent)
        for part in self.parts:
            _require(part.group == "" or part.group in names,
                     f"{where}: part {part.name!r}: group {part.group!r} is not a group of the model")

    def joint_parts(self, joint) -> set:
        """The names of the parts ``joint`` carries: its own and those in its
        groups and their subgroups."""
        groups = set(joint.groups)
        inside = {name for name in {part.group for part in self.parts}
                  if any(group.name in groups for group in self.group_chain(name))}
        return set(joint.parts) | {part.name for part in self.parts if part.group in inside}

    def release_arrays(self) -> None:
        """Take the solar arrays off the joints: for a spacecraft that keeps
        its model but not its arrays, as in an orbit-only run. A joint's
        array changes no result."""
        for joint in self.joints:
            joint.solar_array = ""

    def _validate_joints(self, where: str, part_names: list) -> None:
        names = [joint.name for joint in self.joints]
        _require(len(names) == len(set(names)), f"{where}: joint names must be unique, got {names}")
        group_names = [group.name for group in self.groups]
        for joint in self.joints:
            joint.validate(where, part_names, group_names)
        carried = [(joint.name, self.joint_parts(joint)) for joint in self.joints]
        for k, (first, a) in enumerate(carried):
            for second, b in carried[k + 1:]:
                _require(a <= b or b <= a or not (a & b),
                         f"{where}: joints {first!r} and {second!r} share some parts but not all: one joint must "
                         "carry all the parts of the other, or none of them")
                _require(a != b, f"{where}: joints {first!r} and {second!r} carry the same parts")

    def _validate_analyses(self, where: str, names: list) -> None:
        from ..config import envelopes as envelope_library
        from ..config import materials as library

        own = [m.name for m in self.materials]
        _require(len(own) == len(set(own)), f"{where}: material names must be unique, got {own}")
        for material in self.materials:
            material.validate(where)
        if self.material_library is not None:
            self.material_library.validate(where)
        _require(self.material_library is not None or not any(m.library for m in self.materials),
                 f"{where}: a material marked library needs material_library, the file it comes from")
        material_names = self.material_names()
        parts = {part.name: part for part in self.parts}
        policy = library.mass_policy(self.mass_budget.policy if self.mass_budget is not None else "") \
            if library.MASS_MARGIN_POLICIES else library.MassMarginPolicy("", "no policy", "")
        for part in self.parts:
            _require(part.material == "" or part.material in material_names,
                     f"{where}: part {part.name!r}: material {part.material!r} is not in the library or the "
                     "model's materials")
            _require(part.maturity == "" or part.maturity in policy.categories,
                     f"{where}: part {part.name!r}: maturity {part.maturity!r} must be one of "
                     f"{list(policy.categories)} ({policy.name})")
        equipment = [item.name for item in self.equipment]
        _require(len(equipment) == len(set(equipment)), f"{where}: equipment names must be unique, got {equipment}")
        for item in self.equipment:
            item.validate(where, names)
            _require(item.maturity == "" or item.maturity in policy.categories,
                     f"{where}: equipment {item.name!r}: maturity {item.maturity!r} must be one of "
                     f"{list(policy.categories)}")
        sources = [item.source_id for item in self.parts + self.equipment if item.source_id]
        _require(len(sources) == len(set(sources)), f"{where}: a source_id names one part or equipment item only")
        posed = [pose.part for pose in self.stowed]
        _require(len(posed) == len(set(posed)), f"{where}: a part has at most one stowed pose")
        for pose in self.stowed:
            pose.validate(where, names)
        faces = [(fp.part, fp.face) for fp in self.face_properties]
        _require(len(faces) == len(set(faces)), f"{where}: a face has at most one face property")
        for face in self.face_properties:
            face.validate(where, parts, material_names)
        if self.mass_budget is not None:
            self.mass_budget.validate(where, library.MASS_MARGIN_POLICIES)
        if self.launcher is not None:
            self.launcher.validate(where, envelope_library.ENVELOPES)
