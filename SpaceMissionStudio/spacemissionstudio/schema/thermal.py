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
"""The ``thermal`` section of a spacecraft: a lumped-parameter (nodal)
thermal model built on the spacecraft's 3D model and solved after a run
(``spacemissionstudio.thermal``; ``docs/developer/thermal-design.md``).

Nodes own the external faces of the model's parts; ``faces`` entries give
a face (or a whole part) its optics, move it to another node, cover it with
MLI or flag it as a radiator. Optics not given here come from the face's or
the part's material in the model (decision T-02). Every entry with a
``name`` (and every face, as ``"part:face"``) is reachable by a parameter
path such as ``nodes[battery].capacitance_j_k`` (T-13).

The section has its own ``version`` so it can change without moving the
scenario's schema version; it is optional and written only when set, so a
scenario without it saves and hashes as before. A section is written with
the lowest version that holds what it sets (:func:`required_version`):
version 2 adds ``margins`` (thermal review R5, decision TW-01) and
version 3 a case's ``epoch_utc``, ``beta_extreme``, ``beta_target_deg``
and ``attitude`` (R6, decision TW-06) and version 4 ``radiation``, the
opt-in ray-traced shading and exchange between faces (R8, decision
TW-10) and version 5 a node's ``mesh``, which cuts its parts into
elements of their own temperature (meshed thermal models, decision
TM-01), and version 6 a mesh's ``element_type`` (triangles) and
``face_sizes_m`` (a finer or coarser size on chosen faces) and the
section's ``generation``, the Generate dialog's choices kept for the next
Generate (mesh workbench, decision MW-01), and version 7 a dissipation
that follows a reaction wheel's motor heat (``source`` ``wheel:<name>``)
and ``sensors``, the thermal sensors that read a node (thermal review R14,
decision TT-01), and version 8 a dissipation's ``profile`` (its power
over time: a table, sunlight and eclipse, the plan's pointing mode, ground
contacts) and a heater's ``control`` (thermostat on another node, a backup
thermostat in series, a failed thermostat, a duty cycle, set points per
pointing mode; thermal review R7, decision TL-01), and version 9
``parameters``, named values that set fields by path, and a face entry's
``area_scale`` (thermal review R12, decision GS-01), and version 10 the
mission age of the optics (R10), and version 11 ``element_moves``, chosen
elements of a meshed node moved to another meshed node, and a mesh's
element type ``imported``, an imported mesh's own triangles as elements
(thermal coherence review S5, decision EE-01), so a model without
them saves, and
hashes, as version 1 did, and an older app refuses only a file that uses
what it cannot read. Without numpy, Basilisk
or the GUI, like the rest of the schema.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import NamedTuple

THERMAL_VERSION = 12
#: What each section version added (:func:`required_version`).
VERSION_FEATURES = {2: "margins", 3: "a case's epoch_utc, beta_extreme, beta_target_deg or attitude",
                    4: "radiation (ray-traced shading and exchange)", 5: "a node's mesh (meshed thermal model)",
                    6: "a mesh's element_type or face_sizes_m, or the saved generation choices",
                    7: "a dissipation from a wheel motor (source wheel:<name>) or a thermal sensor on a node",
                    8: "a dissipation's profile or a heater's control",
                    9: "named parameters or a face's area_scale",
                    10: "the mission age of the optics (environment.age_years)",
                    11: "element moves, a mesh's element type imported, or planet shading, arrays or inner exchange",
                    12: "driven solar arrays in the ray-traced scene (radiation driven_arrays)"}
#: The path of the mission age the optics are taken at (version 10, thermal review R10).
AGE_PATH = "environment.age_years"
#: The shapes of a mesh's elements (version 6, decision MW-02): quadrilaterals (version 5's) or triangles.
ELEMENT_TYPES = ("quad", "triangle")
#: A node's mesh may also keep an imported mesh's own triangles as elements (version 11, decision EE-03).
MESH_ELEMENT_TYPES = (*ELEMENT_TYPES, "imported")
#: A case's fields of version 3 (R6): where and how its orbit and attitude are flown.
CASE_FLIGHT_FIELDS = ("epoch_utc", "beta_extreme", "beta_target_deg", "attitude")
#: A case's beta angle: the epoch of the year's highest or lowest |beta| (R6).
BETA_EXTREMES = ("", "highest", "lowest")
#: The attitude modes a case can fly ("" keeps the run's): the FSW modes that need no target.
CASE_ATTITUDES = ("", "inertial3D", "hillPoint", "velocityPoint", "sunSafePoint")
CONDUCTOR_KINDS = ("value", "material", "contact")
START_MODES = ("periodic", "steady", "fixed")
ALBEDO_MODELS = ("map", "average")
CASE_PRESETS = ("", "nominal", "hot", "cold")
#: Central bodies with an albedo and a planetary infrared model (T-17).
THERMAL_CENTRAL_BODIES = ("earth", "mars barycenter")
#: The power-budget loads a dissipation can follow (T-11); instruments are
#: ``instrument:<name>``.
POWER_LOADS = ("bus", "comms", "transmitter")
#: A dissipation's source that follows the heat a reaction wheel's motor gives its mount over the run (version 7,
#: R14): ``wheel:<actuator name>``, for a wheel with a motor-thermal model.
WHEEL_SOURCE = "wheel:"
#: How a dissipation's power changes over time (version 8, R7): factors on its power by a table of times, by
#: sunlight and eclipse, by the plan's pointing mode, or by ground contact.
PROFILE_KINDS = ("table", "eclipse", "modes", "contacts")
#: The pointing modes a flown plan records (``operations.execution.MODES``, ``<spacecraft>.plan.mode``).
PLAN_MODES = ("sun", "nadir", "target", "station", "inertial")
#: The factor keys of each profile kind ("other": a mode not listed).
PROFILE_KEYS = {"eclipse": ("sunlight", "eclipse"), "modes": PLAN_MODES + ("other",),
                "contacts": ("contact", "other")}
#: A heater's thermostat that failed (version 8, R7): stuck closed (always on, unless a backup thermostat opens) or
#: stuck open (never on).
THERMOSTAT_FAILURES = ("", "stuck_closed", "stuck_open")
_MAX_FACTOR = 100.0  # [-] a plausibility ceiling for a profile's factor
_MAX_AREA_SCALE = 100.0  # [-] a plausibility ceiling for a face's area scale

_ABSOLUTE_ZERO_C = -273.15  # [degC]
_MAX_TEMPERATURE_C = 2000.0  # [degC] a plausibility ceiling for limits and setpoints
_MAX_POWER_W = 1.0e5  # [W] well above any unit of this size class
_MAX_CONDUCTANCE_W_K = 1.0e6  # [W/K]
_MAX_MARGIN_K = 100.0  # [K] a plausibility ceiling for a margin


def _fail(message: str) -> None:
    from .base import ScenarioValidationError

    raise ScenarioValidationError(message)


def _require(condition: bool, message: str) -> None:
    if not condition:
        _fail(message)


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _optional_range(value, where: str, name: str, low: float, high: float, closed_low: bool = True) -> None:
    if value is None:
        return
    ok = _number(value) and (value >= low if closed_low else value > low) and value <= high
    _require(ok, f"{where}: {name} must be in {'[' if closed_low else '('}{low:g}, {high:g}]")


def _limits(value, where: str, name: str) -> None:
    if value is None:
        return
    _require(isinstance(value, list) and len(value) == 2 and all(_number(v) for v in value)
             and _ABSOLUTE_ZERO_C < value[0] < value[1] <= _MAX_TEMPERATURE_C,
             f"{where}: {name} must be [lowest, highest] in degC, lowest below highest and above -273.15")


def _name(value, where: str, what: str) -> None:
    _require(isinstance(value, str) and value.strip() == value and bool(value) and "]" not in value
             and "." not in value, f"{where}: a {what} needs a name without '.', ']' or surrounding spaces")


@dataclass
class ThermalMeshConfig:
    """How a meshed node's parts are cut into elements (decision TM-01):
    each face into elements of about ``element_size_m`` along each edge,
    every element a node of its own. The elements are thin shells of
    ``thickness_m`` (None: the part's mass over its material's density and
    its surface) conducting through ``conductivity_w_m_k`` (None: the
    node's or part's material's, else aluminium 6061-T6's).

    Version 6 (mesh workbench, decisions MW-01 to MW-03):
    ``element_type`` "triangle" cuts each element in two triangles (and an
    imported mesh's or a sphere's triangles to size); ``face_sizes_m``
    gives chosen faces their own element size, keyed ``"part:face"`` (a
    face or a face group such as ``"sides"``) or ``"part"`` (all of the
    part's faces)."""

    element_size_m: float = 0.1  # [m] about this along each edge of an element
    thickness_m: float | None = None  # [m] of the conducting shell; None: mass over density and area
    conductivity_w_m_k: float | None = None  # [W/(m*K)] of the shell; None: the material's, else Al 6061-T6
    element_type: str = "quad"  # "quad" or "triangle" (version 6), "imported" (version 11)
    face_sizes_m: dict = field(default_factory=dict)  # [m] "part:face" or "part" -> its element size (version 6)

    def validate(self, where: str) -> None:
        where = f"{where}: mesh"
        _require(_number(self.element_size_m) and 1.0e-3 <= self.element_size_m <= 100.0,
                 f"{where}: element_size_m must be between 0.001 and 100 m")
        _optional_range(self.thickness_m, where, "thickness_m", 0.0, 1.0, closed_low=False)
        _optional_range(self.conductivity_w_m_k, where, "conductivity_w_m_k", 0.0, 1.0e5, closed_low=False)
        _require(self.element_type in MESH_ELEMENT_TYPES,
                 f"{where}: element_type must be one of {list(MESH_ELEMENT_TYPES)}")
        _require(isinstance(self.face_sizes_m, dict), f"{where}: face_sizes_m must map faces to sizes")
        for key, size in self.face_sizes_m.items():
            _require(isinstance(key, str) and bool(key.strip()), f"{where}: face_sizes_m: a key must name a "
                                                                   "part or a \"part:face\"")
            _require(_number(size) and 1.0e-3 <= size <= 100.0,
                     f"{where}: face_sizes_m[{key!r}] must be between 0.001 and 100 m")


def split_face_key(key: str, parts) -> tuple[str, str]:
    """``(part, face)`` of a :attr:`ThermalMeshConfig.face_sizes_m` key:
    a part's name alone (face ""), else the part before the last ``:``.
    A part name holding ``:`` is matched whole first."""
    if key in parts:
        return key, ""
    part, _sep, face = key.rpartition(":")
    return (part, face) if part else (key, "")


@dataclass
class ThermalNodeConfig:
    """A node: one temperature with a heat capacity. It owns the external
    faces of ``parts`` (less those a ``faces`` entry moves elsewhere); a
    node with none is internal. The capacity is ``capacitance_j_k``, or
    ``mass_kg`` (else its parts' mass) times ``specific_heat_j_kg_k``
    (else its ``material``'s, else its parts' material's, else
    aluminium's, T-05), or that mass times a ``specific_heat_table`` of
    temperature (Phase 2: the solver then integrates the enthalpy). A
    flexible solar array is the part ``"solar array <name>"``, with the
    faces ``cells`` and ``back`` (T-37)."""

    name: str
    parts: list = field(default_factory=list)  # names of the model's parts ("solar array <name>" for a flexible one)
    capacitance_j_k: float | None = None  # [J/K]
    mass_kg: float | None = None  # [kg]
    specific_heat_j_kg_k: float | None = None  # [J/(kg*K)]
    material: str = ""  # a library or model material, for its specific heat
    specific_heat_table: list | None = None  # [[degC, J/(kg*K)], ...] temperature-dependent (Phase 2)
    operating_c: list | None = None  # [degC] [lowest, highest]
    survival_c: list | None = None  # [degC] [lowest, highest]
    initial_c: float | None = None  # [degC] for start "fixed"
    mesh: ThermalMeshConfig | None = None  # cut into elements (TM-01); None: lumped

    def validate(self, where: str) -> None:
        _name(self.name, where, "node")
        if self.mesh is not None:
            _require(isinstance(self.mesh, ThermalMeshConfig), f"{where}: node {self.name!r}: mesh must be an object")
            self.mesh.validate(f"{where}: node {self.name!r}")
        if self.specific_heat_table is not None:
            _table(self.specific_heat_table, f"{where}: node {self.name!r}", "specific_heat_table")
            _require(self.capacitance_j_k is None and self.specific_heat_j_kg_k is None,
                     f"{where}: node {self.name!r}: give specific_heat_table, or capacitance_j_k or "
                     "specific_heat_j_kg_k, not both")
        where = f"{where}: node {self.name!r}"
        _require(isinstance(self.parts, list) and all(isinstance(p, str) and p for p in self.parts)
                 and len(set(self.parts)) == len(self.parts), f"{where}: parts must be a list of distinct part names")
        _optional_range(self.capacitance_j_k, where, "capacitance_j_k", 0.0, 1.0e9, closed_low=False)
        _optional_range(self.mass_kg, where, "mass_kg", 0.0, 1.0e5, closed_low=False)
        _optional_range(self.specific_heat_j_kg_k, where, "specific_heat_j_kg_k", 0.0, 1.0e5, closed_low=False)
        _limits(self.operating_c, where, "operating_c")
        _limits(self.survival_c, where, "survival_c")
        if self.operating_c is not None and self.survival_c is not None:
            _require(self.survival_c[0] <= self.operating_c[0] and self.operating_c[1] <= self.survival_c[1],
                     f"{where}: operating_c must lie within survival_c")
        _optional_range(self.initial_c, where, "initial_c", _ABSOLUTE_ZERO_C, _MAX_TEMPERATURE_C, closed_low=False)


@dataclass
class ThermalFaceConfig:
    """A face of a part (``face`` "" for every face of the part, or a face
    group such as "sides"): its optics, the node it belongs to when not its
    part's node, MLI and the radiator flag. A thin panel's two sides are
    its faces "+z" and "-z"; a flexible solar array's are "cells" and
    "back"."""

    part: str
    face: str = ""
    node: str = ""  # "" for the node owning the part
    coating: str = ""  # a library or model material giving absorptance and emissivity
    absorptance: float | None = None  # [-] solar
    emissivity: float | None = None  # [-] infrared, hemispherical
    mli_effective_emittance: float | None = None  # [-] e* of an MLI blanket on the face (T-09)
    radiator: bool = False
    area_scale: float | None = None  # [-] the faces' radiating area times this (version 9, R12); None: 1

    @property
    def name(self) -> str:
        """``"part:face"`` (or the part's name for every face): the key a
        parameter path uses, ``faces[bus:+x].absorptance``."""
        return f"{self.part}:{self.face}" if self.face else self.part

    def validate(self, where: str) -> None:
        _require(isinstance(self.part, str) and bool(self.part), f"{where}: a face entry needs a part")
        _require(isinstance(self.face, str), f"{where}: {self.part}: face must be a face name or \"\"")
        where = f"{where}: face {self.name!r}"
        _optional_range(self.absorptance, where, "absorptance", 0.0, 1.0)
        _optional_range(self.emissivity, where, "emissivity", 0.0, 1.0)
        _optional_range(self.mli_effective_emittance, where, "mli_effective_emittance", 0.0, 1.0, closed_low=False)
        _require(isinstance(self.radiator, bool), f"{where}: radiator must be true or false")
        _optional_range(self.area_scale, where, "area_scale", 0.0, _MAX_AREA_SCALE, closed_low=False)
        _require(not (self.radiator and self.mli_effective_emittance is not None),
                 f"{where}: a radiator face cannot be covered with MLI")


@dataclass
class ThermalConductorConfig:
    """A linear conductance between two nodes [W/K]. ``kind`` says how it
    is given, so the value can be traced (``thermal.conductors``):
    ``value`` (``conductance_w_k``), ``material`` (``conductivity_w_m_k``,
    or the material's, times ``section_m2`` over ``length_m``) or
    ``contact`` (``contact_area_m2`` times ``contact_coefficient_w_m2_k``)."""

    name: str
    a: str
    b: str
    kind: str = "value"
    conductance_w_k: float | None = None  # [W/K]
    material: str = ""
    conductivity_w_m_k: float | None = None  # [W/(m*K)]
    length_m: float | None = None  # [m]
    section_m2: float | None = None  # [m^2]
    contact_area_m2: float | None = None  # [m^2]
    contact_coefficient_w_m2_k: float | None = None  # [W/(m^2*K)]
    conductivity_table: list | None = None  # [[degC, W/(m*K)], ...] Phase 2, for kind "material"

    def validate(self, where: str) -> None:
        _name(self.name, where, "conductor")
        where = f"{where}: conductor {self.name!r}"
        _require(self.a != self.b, f"{where}: a and b must be different nodes")
        _require(self.kind in CONDUCTOR_KINDS, f"{where}: kind must be one of {list(CONDUCTOR_KINDS)}")
        _optional_range(self.conductance_w_k, where, "conductance_w_k", 0.0, _MAX_CONDUCTANCE_W_K)
        _optional_range(self.conductivity_w_m_k, where, "conductivity_w_m_k", 0.0, 1.0e4, closed_low=False)
        _optional_range(self.length_m, where, "length_m", 0.0, 100.0, closed_low=False)
        _optional_range(self.section_m2, where, "section_m2", 0.0, 100.0, closed_low=False)
        _optional_range(self.contact_area_m2, where, "contact_area_m2", 0.0, 100.0, closed_low=False)
        _optional_range(self.contact_coefficient_w_m2_k, where, "contact_coefficient_w_m2_k", 0.0, 1.0e6,
                        closed_low=False)
        if self.kind == "value":
            _require(self.conductance_w_k is not None, f"{where}: kind \"value\" needs conductance_w_k")
        elif self.kind == "material":
            _require(self.length_m is not None and self.section_m2 is not None,
                     f"{where}: kind \"material\" needs length_m and section_m2")
            _require(self.conductivity_w_m_k is not None or self.material or self.conductivity_table,
                     f"{where}: kind \"material\" needs conductivity_w_m_k, a material or a conductivity_table")
        else:
            _require(self.contact_area_m2 is not None and self.contact_coefficient_w_m2_k is not None,
                     f"{where}: kind \"contact\" needs contact_area_m2 and contact_coefficient_w_m2_k")
        if self.conductivity_table is not None:
            _table(self.conductivity_table, where, "conductivity_table")


def _table(table, where: str, name: str) -> None:
    _require(isinstance(table, list) and len(table) >= 2
             and all(isinstance(row, list) and len(row) == 2 and all(_number(v) for v in row) for row in table)
             and all(table[k][0] < table[k + 1][0] for k in range(len(table) - 1))
             and all(row[1] > 0 for row in table) and table[0][0] > _ABSOLUTE_ZERO_C,
             f"{where}: {name} must be at least two [degC, value] rows, temperatures increasing, values > 0")


@dataclass
class ThermalHeatPipeConfig:
    """A heat pipe as a high conductance between two nodes while its
    hotter end is within ``operating_c``, and ``off_conductance_w_k``
    outside (an approximation, decision T-08)."""

    name: str
    a: str
    b: str
    conductance_w_k: float  # [W/K] while operating
    operating_c: list = field(default_factory=lambda: [-40.0, 80.0])  # [degC] [lowest, highest]
    off_conductance_w_k: float = 0.01  # [W/K] frozen or dried out

    def validate(self, where: str) -> None:
        _name(self.name, where, "heat pipe")
        where = f"{where}: heat pipe {self.name!r}"
        _require(self.a != self.b, f"{where}: a and b must be different nodes")
        _optional_range(self.conductance_w_k, where, "conductance_w_k", 0.0, _MAX_CONDUCTANCE_W_K, closed_low=False)
        _optional_range(self.off_conductance_w_k, where, "off_conductance_w_k", 0.0, _MAX_CONDUCTANCE_W_K)
        _require(_number(self.conductance_w_k), f"{where}: conductance_w_k must be a number")
        _require(_number(self.off_conductance_w_k) and self.off_conductance_w_k <= self.conductance_w_k,
                 f"{where}: off_conductance_w_k must not exceed conductance_w_k")
        _require(self.operating_c is not None, f"{where}: operating_c is needed")
        _limits(self.operating_c, where, "operating_c")


@dataclass
class ThermalRadiativeLinkConfig:
    """Radiation between two nodes, ``sigma * eA * (Ta^4 - Tb^4)`` with
    ``effective_area_m2`` = eA given by the user (T-10)."""

    name: str
    a: str
    b: str
    effective_area_m2: float  # [m^2] emittance times area, view factor included

    def validate(self, where: str) -> None:
        _name(self.name, where, "radiative link")
        where = f"{where}: radiative link {self.name!r}"
        _require(self.a != self.b, f"{where}: a and b must be different nodes")
        _optional_range(self.effective_area_m2, where, "effective_area_m2", 0.0, 1000.0, closed_low=False)
        _require(_number(self.effective_area_m2), f"{where}: effective_area_m2 must be a number")


@dataclass
class ThermalProfileConfig:
    """How a dissipation's power changes over time (version 8, thermal
    review R7): the power times a factor [-]. ``kind`` "table": ``table``
    ``[[time [s], factor], ...]`` from the run's start, linear between
    rows, repeated every ``repeat_s`` (else the last factor holds);
    "eclipse": ``factors`` ``{"sunlight": f, "eclipse": f}`` (partial
    shadow in between); "modes": a factor per pointing mode of the flown
    plan (:data:`PLAN_MODES`, ``"other"`` for the rest); "contacts":
    ``{"contact": f, "other": f}``, by any ground station's access. A key
    left out has the factor 1."""

    kind: str
    factors: dict | None = None  # {key: factor [-]} (PROFILE_KEYS)
    table: list | None = None  # [[s, -], ...] for kind "table"
    repeat_s: float | None = None  # [s] the table's period; None: no repeat

    def validate(self, where: str) -> None:
        where = f"{where}: profile"
        _require(self.kind in PROFILE_KINDS, f"{where}: kind must be one of {list(PROFILE_KINDS)}")
        if self.kind == "table":
            _require(self.factors is None, f"{where}: a table profile takes table, not factors")
            rows = self.table if isinstance(self.table, list) else []
            _require(len(rows) >= 1 and all(
                isinstance(r, list | tuple) and len(r) == 2 and _number(r[0]) and _number(r[1]) for r in rows),
                f"{where}: table must be a list of [time s, factor] rows")
            times = [float(r[0]) for r in rows]
            _require(times[0] >= 0.0 and all(b > a for a, b in zip(times, times[1:], strict=False)),
                     f"{where}: the table's times must start at 0 s or later and increase")
            _require(all(0.0 <= float(r[1]) <= _MAX_FACTOR for r in rows),
                     f"{where}: each factor must be from 0 to {_MAX_FACTOR:g}")
            _optional_range(self.repeat_s, where, "repeat_s", 0.0, 1.0e9, closed_low=False)
            _require(self.repeat_s is None or self.repeat_s > times[-1],
                     f"{where}: repeat_s must be longer than the table's last time ({times[-1]:g} s)")
            return
        _require(self.table is None and self.repeat_s is None, f"{where}: only a table profile takes table and "
                                                               "repeat_s")
        _require(isinstance(self.factors, dict) and bool(self.factors),
                 f"{where}: give factors, e.g. {{{', '.join(repr(k) + ': 1.0' for k in PROFILE_KEYS[self.kind][:2])}}}")
        factors = self.factors if isinstance(self.factors, dict) else {}
        for key, value in factors.items():
            _require(key in PROFILE_KEYS[self.kind],
                     f"{where}: {key!r} is not one of {list(PROFILE_KEYS[self.kind])}")
            _require(_number(value) and 0.0 <= value <= _MAX_FACTOR,
                     f"{where}: the factor of {key!r} must be from 0 to {_MAX_FACTOR:g}")

    def factor(self, key: str) -> float:
        """The factor of ``key`` (1 when not given)."""
        return float((self.factors or {}).get(key, 1.0))


@dataclass
class ThermalDissipationConfig:
    """Heat a unit dissipates in a node: ``power_w``, or the power of the
    power-budget load ``source`` names (``bus``, ``comms``,
    ``transmitter``, ``instrument:<name>``; T-11), constant or changed
    over time by ``profile`` (version 8, R7)."""

    name: str
    node: str
    power_w: float | None = None  # [W]
    source: str = ""
    profile: ThermalProfileConfig | None = None  # the power over time (version 8, R7); None: constant

    def validate(self, where: str) -> None:
        _name(self.name, where, "dissipation")
        where = f"{where}: dissipation {self.name!r}"
        _require((self.power_w is None) != (self.source == ""),
                 f"{where}: give either power_w or source (a power-budget load), not both")
        _optional_range(self.power_w, where, "power_w", 0.0, _MAX_POWER_W)
        if self.profile is not None:
            _require(isinstance(self.profile, ThermalProfileConfig), f"{where}: profile must be an object")
            _require(not self.source.startswith(WHEEL_SOURCE),
                     f"{where}: a wheel motor's heat already follows the run; it takes no profile")
            self.profile.validate(where)


@dataclass
class ThermalParameterConfig:
    """A named value of the thermal model (version 9, thermal review R12):
    it sets every field of ``targets`` (paths, as a case's overrides name
    them, such as ``faces[radiator].emissivity``) to ``value``. A case, a
    sweep, a sensitivity, a Monte Carlo or a goal seek varies it by the
    path ``parameters[<name>].value``, which moves all its targets at
    once."""

    name: str
    value: float
    targets: list = field(default_factory=list)  # paths in the thermal section
    unit: str = ""  # shown beside the value; the targets' fields keep their own units

    def validate(self, where: str) -> None:
        _name(self.name, where, "parameter")
        where = f"{where}: parameter {self.name!r}"
        _require(_number(self.value), f"{where}: value must be a number")
        _require(isinstance(self.targets, list) and bool(self.targets) and all(
            isinstance(t, str) and t for t in self.targets), f"{where}: give its targets, paths such as "
                                                             "faces[radiator].emissivity")
        _require(not any(t.startswith("parameters[") for t in self.targets),
                 f"{where}: a parameter cannot set another parameter")
        _require(len(set(self.targets)) == len(self.targets), f"{where}: a target is given twice")
        _require(isinstance(self.unit, str), f"{where}: unit must be text")


@dataclass
class ThermalElementMoveConfig:
    """Chosen elements of a meshed node moved to another meshed node
    (version 11, thermal coherence review S5, decisions EE-01 and EE-02):
    ``elements`` are their numbers in ``from_node`` as it is cut, the
    ``k`` of ``"<from_node> #k"``. ``cut`` is the fingerprint of
    ``from_node``'s elements when they were picked
    (``thermal.mesh.fingerprint``): when the node is cut otherwise (another
    element size or type, another shape), the numbers name other elements,
    so the solve refuses the move instead of moving them."""

    name: str
    from_node: str
    node: str  # where the elements go
    elements: list = field(default_factory=list)  # [-] their numbers in from_node, from 1
    cut: str = ""  # thermal.mesh.fingerprint of from_node's elements as picked

    def validate(self, where: str) -> None:
        _name(self.name, where, "element move")
        where = f"{where}: element move {self.name!r}"
        _require(isinstance(self.from_node, str) and bool(self.from_node), f"{where}: from_node must name a node")
        _require(isinstance(self.node, str) and bool(self.node), f"{where}: node must name a node")
        _require(self.node != self.from_node, f"{where}: node and from_node are the same node")
        _require(isinstance(self.elements, list) and bool(self.elements) and all(
            isinstance(k, int) and not isinstance(k, bool) and k >= 1 for k in self.elements),
            f"{where}: elements must be element numbers from 1, as in \"{self.from_node} #3\"")
        _require(len(set(self.elements)) == len(self.elements), f"{where}: an element is given twice")
        _require(isinstance(self.cut, str) and len(self.cut) == 12 and all(c in "0123456789abcdef" for c in self.cut),
                 f"{where}: cut must be the 12-character fingerprint of {self.from_node!r}'s elements, which the "
                 "editor writes when you pick them")


@dataclass
class ThermalSensorConfig:
    """A thermal sensor of the spacecraft (``kind`` "thermal") that reads
    a node (version 7, thermal review R14): the solve reports the node's
    temperature beside the sensor's own reading over the run."""

    name: str  # the sensor's name
    node: str

    def validate(self, where: str) -> None:
        _require(isinstance(self.name, str) and bool(self.name.strip()),
                 f"{where}: a thermal sensor entry needs the sensor's name")
        _require(isinstance(self.node, str) and bool(self.node), f"{where}: thermal sensor {self.name!r} needs a node")


@dataclass
class ThermalHeaterControlConfig:
    """How a heater is switched beyond one thermostat on its own node
    (version 8, thermal review R7): the thermostat on ``sensor_node``; a
    ``backup_c`` ``[on, off]`` thermostat in series, which opens when a
    stuck-closed thermostat would overheat the node; a ``failure`` of the
    main thermostat (:data:`THERMOSTAT_FAILURES`, for a failure case); a
    ``duty`` cycle (the share of ``power_w`` delivered while on, as a
    switched supply averages it); and ``mode_c`` ``{mode: [on, off]}``,
    set points per pointing mode of the flown plan (:data:`PLAN_MODES`)."""

    sensor_node: str = ""  # "": the heater's own node
    backup_c: list | None = None  # [degC] [on, off] of a thermostat in series
    failure: str = ""
    duty: float | None = None  # [-] (0, 1]; None: 1
    mode_c: dict | None = None  # {mode: [on degC, off degC]}

    def validate(self, where: str) -> None:
        where = f"{where}: control"
        _require(isinstance(self.sensor_node, str), f"{where}: sensor_node must be a node name")
        _require(self.failure in THERMOSTAT_FAILURES, f"{where}: failure must be one of "
                                                      f"{[f for f in THERMOSTAT_FAILURES if f]} or empty")
        _set_points(self.backup_c, f"{where}: backup_c")
        _optional_range(self.duty, where, "duty", 0.0, 1.0, closed_low=False)
        if self.mode_c is not None:
            _require(isinstance(self.mode_c, dict) and bool(self.mode_c), f"{where}: mode_c must map modes to "
                                                                          "[on, off]")
            for mode, pair in self.mode_c.items():
                _require(mode in PLAN_MODES, f"{where}: mode_c: {mode!r} is not one of {list(PLAN_MODES)}")
                _set_points(pair, f"{where}: mode_c[{mode}]")

    def is_default(self) -> bool:
        return self == ThermalHeaterControlConfig()


def _set_points(pair, where: str) -> None:
    """``pair`` None, or ``[on, off]`` [degC] with on below off."""
    if pair is None:
        return
    _require(isinstance(pair, list | tuple) and len(pair) == 2 and all(_number(v) for v in pair)
             and _ABSOLUTE_ZERO_C < pair[0] < pair[1] <= _MAX_TEMPERATURE_C,
             f"{where} must be [on, off] in degC with on below off")


@dataclass
class ThermalHeaterConfig:
    """A thermostatic heater: on below ``on_c``, off above ``off_c``
    (hysteresis), ``power_w`` while on. Sizing finds the least power that
    holds the node at or above ``on_c`` (T-12). ``control`` (version 8,
    R7) adds a thermostat elsewhere, a backup, a failure, a duty cycle and
    set points per mode."""

    name: str
    node: str
    power_w: float  # [W]
    on_c: float  # [degC]
    off_c: float  # [degC]
    enabled: bool = True
    control: ThermalHeaterControlConfig | None = None  # version 8 (R7); None: one thermostat on the node

    def validate(self, where: str) -> None:
        _name(self.name, where, "heater")
        where = f"{where}: heater {self.name!r}"
        _optional_range(self.power_w, where, "power_w", 0.0, _MAX_POWER_W)
        _require(_number(self.power_w), f"{where}: power_w must be a number")
        _require(_number(self.on_c) and _number(self.off_c) and _ABSOLUTE_ZERO_C < self.on_c < self.off_c
                 <= _MAX_TEMPERATURE_C, f"{where}: on_c must be below off_c (degC, above -273.15)")
        _require(isinstance(self.enabled, bool), f"{where}: enabled must be true or false")
        if self.control is not None:
            _require(isinstance(self.control, ThermalHeaterControlConfig), f"{where}: control must be an object")
            self.control.validate(where)


@dataclass
class ThermalEnvironmentConfig:
    """The environment the base model is solved in; None takes the run's
    (the solar flux at the spacecraft's distance from 1361 W/m^2 at 1 AU,
    the central body's albedo map and its mean infrared). Cases override
    these (``thermal.cases``)."""

    solar_flux_w_m2: float | None = None  # [W/m^2] at 1 AU
    albedo: float | None = None  # [-] a constant albedo coefficient (the map's otherwise)
    planet_ir_w_m2: float | None = None  # [W/m^2] outgoing longwave radiation at the top of the atmosphere
    albedo_model: str = "map"  # "map" (Basilisk's CERES/TES data) or "average"
    # [year] the mission age the optics are taken at (version 10, R10): a material with end-of-life optics
    # (model.materials, eol_years) moves from its beginning-of-life values toward them. None: beginning of life.
    age_years: float | None = None

    def validate(self, where: str) -> None:
        where = f"{where}: environment"
        _optional_range(self.age_years, where, "age_years", 0.0, 100.0)
        _optional_range(self.solar_flux_w_m2, where, "solar_flux_w_m2", 0.0, 1.0e5, closed_low=False)
        _optional_range(self.albedo, where, "albedo", 0.0, 1.0)
        _optional_range(self.planet_ir_w_m2, where, "planet_ir_w_m2", 0.0, 2000.0)
        _require(self.albedo_model in ALBEDO_MODELS, f"{where}: albedo_model must be one of {list(ALBEDO_MODELS)}")


@dataclass
class ThermalSolverConfig:
    """How the network is solved (T-07): the time step, independent of
    the run's recording; the start (``periodic``: the first orbit repeated
    until no node changes by more than ``tolerance_k`` over an orbit;
    ``steady``: the orbit-average steady state; ``fixed``: each node's
    ``initial_c``, else ``initial_c`` here)."""

    time_step_s: float = 30.0  # [s]
    start: str = "periodic"
    tolerance_k: float = 0.01  # [K]
    max_orbits: int = 50
    initial_c: float | None = None  # [degC]

    def validate(self, where: str) -> None:
        where = f"{where}: solver"
        _optional_range(self.time_step_s, where, "time_step_s", 0.1, 3600.0)
        _require(_number(self.time_step_s), f"{where}: time_step_s must be a number")
        _require(self.start in START_MODES, f"{where}: start must be one of {list(START_MODES)}")
        _optional_range(self.tolerance_k, where, "tolerance_k", 0.0, 10.0, closed_low=False)
        _require(isinstance(self.max_orbits, int) and not isinstance(self.max_orbits, bool)
                 and 1 <= self.max_orbits <= 1000, f"{where}: max_orbits must be an integer from 1 to 1000")
        _optional_range(self.initial_c, where, "initial_c", _ABSOLUTE_ZERO_C, _MAX_TEMPERATURE_C, closed_low=False)


@dataclass
class ThermalCaseConfig:
    """A named case: a preset (``nominal``, ``hot``, ``cold``; section 4
    of the design) and parameter overrides ``{path: value}`` on top of it,
    paths into the thermal section (T-13). Version 3 (thermal review R6,
    TH-04): a case can be flown at its own epoch, ``epoch_utc``, or at the
    epoch of the year's ``highest`` or ``lowest`` |beta| (``beta_extreme``)
    or of a ``beta_target_deg``, and in its own ``attitude`` mode; the
    analysis then runs a short orbit and attitude pass for it (one Earth
    orbit or two, ``thermal.case_runs``). At most one of the three epoch
    fields."""

    name: str
    preset: str = ""
    overrides: dict = field(default_factory=dict)
    epoch_utc: str = ""  # ISO 8601 UTC: fly the case at this epoch ("" the run's)
    beta_extreme: str = ""  # "highest" or "lowest": the epoch of the year's highest or lowest |beta|
    beta_target_deg: float | None = None  # [deg] the epoch of the year whose beta is nearest this
    attitude: str = ""  # an FSW mode without a target ("" the run's)

    def flown(self) -> bool:
        """True when the case is flown on its own orbit or attitude pass."""
        return bool(self.epoch_utc or self.beta_extreme or self.beta_target_deg is not None or self.attitude)

    def validate(self, where: str) -> None:
        _name(self.name, where, "case")
        where = f"{where}: case {self.name!r}"
        _require(self.preset in CASE_PRESETS, f"{where}: preset must be one of {list(CASE_PRESETS)}")
        _require(isinstance(self.overrides, dict) and all(isinstance(k, str) and k for k in self.overrides),
                 f"{where}: overrides must map parameter paths to values")
        _require(isinstance(self.epoch_utc, str), f"{where}: epoch_utc must be ISO 8601 text or \"\"")
        if self.epoch_utc:
            from .epochs import parse_epoch_utc

            try:
                parse_epoch_utc(self.epoch_utc)
            except ValueError:
                _fail(f"{where}: epoch_utc {self.epoch_utc!r} is not an ISO 8601 date and time (UTC)")
        _require(self.beta_extreme in BETA_EXTREMES, f"{where}: beta_extreme must be one of {list(BETA_EXTREMES)}")
        _optional_range(self.beta_target_deg, where, "beta_target_deg", -90.0, 90.0)
        given = [name for name, value in (("epoch_utc", self.epoch_utc), ("beta_extreme", self.beta_extreme),
                                          ("beta_target_deg", self.beta_target_deg)) if value not in ("", None)]
        _require(len(given) <= 1, f"{where}: give one of epoch_utc, beta_extreme and beta_target_deg, not "
                                  f"{' and '.join(given)}")
        _require(self.attitude in CASE_ATTITUDES, f"{where}: attitude must be one of {list(CASE_ATTITUDES)}")


DISTRIBUTIONS = ("normal", "uniform")


@dataclass
class ThermalDispersionConfig:
    """One parameter a thermal Monte Carlo draws (Phase 2, T-36): its
    ``path`` (as an override's), and ``sigma``, the 1-sigma of a normal
    draw or the half-width of a uniform one, in the parameter's unit or,
    ``relative``, as a fraction of its value."""

    path: str
    sigma: float
    distribution: str = "normal"
    relative: bool = False

    def validate(self, where: str) -> None:
        _require(isinstance(self.path, str) and self.path.strip(), f"{where}: a dispersion needs a path")
        where = f"{where}: dispersion {self.path!r}"
        _require(self.distribution in DISTRIBUTIONS, f"{where}: distribution must be one of {list(DISTRIBUTIONS)}")
        _require(_number(self.sigma) and self.sigma > 0, f"{where}: sigma must be a number above 0")
        _require(isinstance(self.relative, bool), f"{where}: relative must be true or false")


@dataclass
class ThermalMonteCarloConfig:
    """A thermal Monte Carlo on one run (Phase 2, T-36): ``runs`` draws of
    the ``dispersions``, from ``seed``, each solved in ``case``. With
    ``confidence`` (scenario schema 7, Monte Carlo plan B4, decision MC-22),
    the runs that leave a node's operating or survival range get an exact
    upper bound on that probability at this confidence; without it, the
    counts and the estimate only. It has no default (as a requirement's,
    MC-13)."""

    runs: int = 50
    seed: int = 1
    case: str = "nominal"
    dispersions: list = field(default_factory=list)  # list[ThermalDispersionConfig]
    confidence: float | None = None  # [-] optional: the node limits' bound confidence, in (0, 1) (MC-22)

    def validate(self, where: str) -> None:
        where = f"{where}: monte_carlo"
        _require(isinstance(self.runs, int) and not isinstance(self.runs, bool) and 2 <= self.runs <= 10000,
                 f"{where}: runs must be an integer from 2 to 10000")
        _require(isinstance(self.seed, int) and not isinstance(self.seed, bool) and 0 <= self.seed < 2 ** 32,
                 f"{where}: seed must be an integer from 0 to 2^32 - 1")
        _require(isinstance(self.case, str) and self.case, f"{where}: case must name a case or a preset")
        _require(self.confidence is None or (_number(self.confidence) and 0.0 < self.confidence < 1.0),
                 f"{where}: confidence must be empty or a number between 0 and 1 (both excluded)")
        _require(bool(self.dispersions), f"{where}: give at least one dispersion")
        for item in self.dispersions:
            item.validate(where)
        paths = [item.path for item in self.dispersions]
        _require(len(set(paths)) == len(paths), f"{where}: each path is dispersed once")


@dataclass
class ThermalMarginsConfig:
    """The margins a review applies to the predicted temperatures
    (thermal review R5, TH-05; ECSS-E-ST-31C): ``uncertainty_k`` widens
    every node's computed range on both sides before it is held against
    the operating and survival limits (0 keeps the computed range, the
    verdicts of version 1); ``acceptance_k`` widens the operating range to
    the acceptance range and ``qualification_k`` that to the qualification
    range, the test temperatures (each shown only when set)."""

    uncertainty_k: float = 0.0  # [K] added to the hottest and taken from the coldest temperature
    acceptance_k: float | None = None  # [K] operating range to acceptance range, each side
    qualification_k: float | None = None  # [K] acceptance range to qualification range, each side

    def validate(self, where: str) -> None:
        where = f"{where}: margins"
        _require(_number(self.uncertainty_k), f"{where}: uncertainty_k must be a number")
        _optional_range(self.uncertainty_k, where, "uncertainty_k", 0.0, _MAX_MARGIN_K)
        _optional_range(self.acceptance_k, where, "acceptance_k", 0.0, _MAX_MARGIN_K)
        _optional_range(self.qualification_k, where, "qualification_k", 0.0, _MAX_MARGIN_K)
        _require(self.qualification_k is None or self.acceptance_k is not None,
                 f"{where}: qualification_k widens the acceptance range: give acceptance_k too")

    def is_default(self) -> bool:
        """True when the margins change nothing (no uncertainty, no bands)."""
        return self.uncertainty_k == 0 and self.acceptance_k is None and self.qualification_k is None


#: Ray counts the radiation options accept (each face's samples, each face's view-factor rays).
SHADING_SAMPLES_RANGE = (16, 4096)
VIEW_FACTOR_RAYS_RANGE = (100, 200000)


@dataclass
class ThermalRadiationConfig:
    """Ray-traced radiation (thermal review R8, decision TW-10), each off
    by default so a model keeps the results of version 3: ``shading``
    lowers each face's direct sunlight by the part of it other parts
    block (rays from ``shading_samples`` points per face toward the Sun);
    ``exchange`` finds the view factors between the outer faces by Monte
    Carlo ray tracing (``view_factor_rays`` per face) and solves the grey
    exchange between them, so a face radiates to space only through what
    it sees of space and the faces that see one another exchange heat.
    Version 11 (thermal review R8, decisions RT-01 to RT-04):
    ``planet_shading`` lowers each face's albedo and planetary infrared by
    the part of the planet's disc other parts hide; ``arrays`` puts the
    flexible solar arrays without a drive in the traced scene, at their
    initial deflection; ``inner_emissivity``, the emissivity of the inside
    of the parts that hold others, links each part inside one to it by
    the radiation of a small body in an enclosure. Without ``arrays`` the
    flexible arrays neither shade nor are shaded and radiate to space as
    before. Version 12 (decisions MA-01 to MA-04): ``driven_arrays`` puts
    the Sun-tracking arrays in the traced scene too, at the drive and
    hinge angles the run recorded; it needs ``arrays``."""

    shading: bool = False
    exchange: bool = False
    shading_samples: int = 64  # [-] rays per face toward the Sun
    view_factor_rays: int = 4000  # [-] rays per face for its view factors
    planet_shading: bool = False  # albedo and planetary infrared shaded too (version 11)
    arrays: bool = False  # flexible arrays without a drive traced too (version 11)
    inner_emissivity: float | None = None  # [-] of the holders' inner walls; None: no inner exchange (version 11)
    driven_arrays: bool = False  # Sun-tracking arrays traced at their recorded pose, with arrays (version 12)

    def validate(self, where: str) -> None:
        where = f"{where}: radiation"
        for name in ("shading", "exchange", "planet_shading", "arrays", "driven_arrays"):
            _require(isinstance(getattr(self, name), bool), f"{where}: {name} must be true or false")
        _require(self.arrays or not self.driven_arrays,
                 f"{where}: driven_arrays needs arrays (the driven arrays join the arrays in the traced scene)")
        for name, (low, high) in (("shading_samples", SHADING_SAMPLES_RANGE),
                                  ("view_factor_rays", VIEW_FACTOR_RAYS_RANGE)):
            value = getattr(self, name)
            _require(isinstance(value, int) and not isinstance(value, bool) and low <= value <= high,
                     f"{where}: {name} must be a whole number from {low} to {high}")
        _optional_range(self.inner_emissivity, where, "inner_emissivity", 0.0, 1.0, closed_low=False)

    def is_default(self) -> bool:
        """True when the options change nothing (no shading, planet
        shading, exchange or inner exchange: ``arrays`` alone traces
        nothing)."""
        return not self.shading and not self.exchange and not self.planet_shading and self.inner_emissivity is None


@dataclass
class ThermalGenerationPartConfig:
    """What the Generate dialog chose for one part (version 6, decision
    MW-01), as ``thermal.generate.PartChoice``: every field left at its
    default keeps what the generator would do. A part no longer in the
    3D model is passed over (the dialog says so), not refused."""

    part: str
    include: bool = True
    node: str = ""  # the node's name; parts given one name share it ("": the part's own)
    element_size_m: float | None = None  # [m] None: the model's size
    element_type: str = ""  # "quad" or "triangle"; "": the model's
    thickness_m: float | None = None  # [m] the shell's; None: from the part's mass
    conductivity_w_m_k: float | None = None  # [W/(m*K)] the shell's; None: the material's
    material: str = ""  # the node's material ("": the part's)
    coating: str = ""  # a coating for every face of the part ("": its material's optics)

    def validate(self, where: str) -> None:
        _require(isinstance(self.part, str) and bool(self.part), f"{where}: a part choice needs a part")
        where = f"{where}: part {self.part!r}"
        _require(isinstance(self.include, bool), f"{where}: include must be true or false")
        _require(isinstance(self.node, str) and self.node.strip() == self.node and "]" not in self.node
                 and "." not in self.node, f"{where}: node must be a node name without '.' or ']', or \"\"")
        _require(self.element_type in ("", *ELEMENT_TYPES),
                 f"{where}: element_type must be \"\" or one of {list(ELEMENT_TYPES)}")
        _optional_range(self.element_size_m, where, "element_size_m", 1.0e-3, 100.0)
        _optional_range(self.thickness_m, where, "thickness_m", 0.0, 1.0, closed_low=False)
        _optional_range(self.conductivity_w_m_k, where, "conductivity_w_m_k", 0.0, 1.0e5, closed_low=False)
        _require(isinstance(self.material, str) and isinstance(self.coating, str),
                 f"{where}: material and coating must be names or \"\"")


@dataclass
class ThermalGenerationConfig:
    """The Generate dialog's choices, kept with the model so the next
    Generate starts from them (version 6, decision MW-01; the dialog's
    "Keep these choices"): the model's element size (None: suggested from
    the model's size) and element type, the contact coefficient (None:
    the bare bolted joint's, T-26), whether touching and enclosed parts
    get contact conductors, and each part's own choices."""

    element_size_m: float | None = None  # [m] None: suggested (about 4000 elements, TM-09)
    element_type: str = "quad"  # "quad" or "triangle"
    contact_coefficient_w_m2_k: float | None = None  # [W/(m^2*K)] None: the bare bolted joint's
    contacts: bool = True  # a contact conductor where two parts touch
    mounts: bool = True  # a contact conductor from each enclosed part to its holder
    parts: list = field(default_factory=list)  # list[ThermalGenerationPartConfig]

    def validate(self, where: str) -> None:
        where = f"{where}: generation"
        _optional_range(self.element_size_m, where, "element_size_m", 1.0e-3, 100.0)
        _require(self.element_type in ELEMENT_TYPES, f"{where}: element_type must be one of {list(ELEMENT_TYPES)}")
        _optional_range(self.contact_coefficient_w_m2_k, where, "contact_coefficient_w_m2_k", 0.0, 1.0e6)
        for name in ("contacts", "mounts"):
            _require(isinstance(getattr(self, name), bool), f"{where}: {name} must be true or false")
        _require(isinstance(self.parts, list), f"{where}: parts must be a list")
        for item in self.parts:
            _require(isinstance(item, ThermalGenerationPartConfig), f"{where}: each part choice must be an object")
            item.validate(where)
        names = [item.part for item in self.parts]
        repeated = sorted({n for n in names if names.count(n) > 1})
        _require(not repeated, f"{where}: parts {', '.join(repeated)} are given more than once")


@dataclass
class ThermalConfig:
    """A spacecraft's thermal model (module docstring)."""

    version: int = THERMAL_VERSION
    nodes: list = field(default_factory=list)  # list[ThermalNodeConfig]
    faces: list = field(default_factory=list)  # list[ThermalFaceConfig]
    conductors: list = field(default_factory=list)  # list[ThermalConductorConfig]
    heat_pipes: list = field(default_factory=list)  # list[ThermalHeatPipeConfig]
    radiative_links: list = field(default_factory=list)  # list[ThermalRadiativeLinkConfig]
    dissipations: list = field(default_factory=list)  # list[ThermalDissipationConfig]
    heaters: list = field(default_factory=list)  # list[ThermalHeaterConfig]
    environment: ThermalEnvironmentConfig = field(default_factory=ThermalEnvironmentConfig)
    solver: ThermalSolverConfig = field(default_factory=ThermalSolverConfig)
    cases: list = field(default_factory=list)  # list[ThermalCaseConfig]
    monte_carlo: ThermalMonteCarloConfig | None = None  # Phase 2 (T-36)
    margins: ThermalMarginsConfig | None = None  # the worst case's uncertainty, acceptance and qualification margins
    radiation: ThermalRadiationConfig | None = None  # opt-in ray-traced shading and face exchange (R8)
    generation: ThermalGenerationConfig | None = None  # the Generate dialog's kept choices (version 6, MW-01)
    sensors: list = field(default_factory=list)  # list[ThermalSensorConfig]: thermal sensors on nodes (version 7, R14)
    parameters: list = field(default_factory=list)  # list[ThermalParameterConfig]: named values (version 9, R12)
    element_moves: list = field(default_factory=list)  # list[ThermalElementMoveConfig] (version 11, S5)

    def ray_traced(self) -> ThermalRadiationConfig:
        """The radiation options (all off without them)."""
        return self.radiation if self.radiation is not None else ThermalRadiationConfig()

    def uncertainty_k(self) -> float:
        """The uncertainty margin [K] (0 without margins)."""
        return 0.0 if self.margins is None else float(self.margins.uncertainty_k)

    def node_names(self) -> list[str]:
        return [node.name for node in self.nodes]

    def _validate_faces(self, where: str, context: ThermalContext, nodes: set, owner: dict) -> None:
        """Each face entry names a part, face, node and coating that exist,
        once (``owner``: part -> its node)."""
        keys = []
        for entry in self.faces:
            entry.validate(where)
            _require(entry.part in context.parts, f"{where}: face {entry.name!r}: part {entry.part!r} is not in "
                                                  "the 3D model")
            allowed = context.parts[entry.part]
            _require(entry.face == "" or allowed is None or entry.face in allowed,
                     f"{where}: face {entry.name!r}: {entry.face!r} is not a face of {entry.part!r}"
                     + (f" ({_shown(allowed)})" if allowed else " (an imported mesh takes optics per part, T-03)"))
            _require(entry.node == "" or entry.node in nodes,
                     f"{where}: face {entry.name!r}: node {entry.node!r} is not a node of the thermal model")
            _require(entry.node != "" or entry.part in owner,
                     f"{where}: face {entry.name!r}: part {entry.part!r} belongs to no node; name one with 'node'")
            _require(not entry.coating or entry.coating in context.materials,
                     f"{where}: face {entry.name!r}: coating {entry.coating!r} is not in the library or the model")
            keys.append(entry.name)
        repeated = sorted({k for k in keys if keys.count(k) > 1})
        _require(not repeated, f"{where}: faces {', '.join(repeated)} are given more than once")

    def validate(self, where: str, context: ThermalContext) -> None:
        """Check the section against the spacecraft: every name it uses
        exists, every reference resolves (``context``)."""
        where = f"{where}: thermal"
        _require(isinstance(self.version, int) and not isinstance(self.version, bool)
                 and 1 <= self.version <= THERMAL_VERSION,
                 f"{where}: version {self.version!r} is not one this version reads (it reads 1 to "
                 f"{THERMAL_VERSION}; a newer SpaceMissionStudio wrote it)")
        _require(bool(self.nodes), f"{where}: a thermal model needs at least one node")
        for group in ("nodes", "conductors", "heat_pipes", "radiative_links", "dissipations", "heaters", "cases",
                      "sensors", "parameters", "element_moves"):
            items = getattr(self, group)
            for item in items:
                item.validate(where)
            names = [item.name for item in items]
            duplicates = sorted({n for n in names if names.count(n) > 1})
            _require(not duplicates, f"{where}: {group} names must be unique ({', '.join(duplicates)} repeated)")
        if self.monte_carlo is not None:
            _require(isinstance(self.monte_carlo, ThermalMonteCarloConfig), f"{where}: monte_carlo must be an object")
            self.monte_carlo.validate(where)
            known = {case.name for case in self.cases} if self.cases else set(CASE_PRESETS) - {""}
            _require(self.monte_carlo.case in known,
                     f"{where}: monte_carlo: case {self.monte_carlo.case!r} is not one of {sorted(known)}")
        nodes = set(self.node_names())
        owner: dict[str, str] = {}
        for node in self.nodes:
            for part in node.parts:
                _require(part in context.parts, f"{where}: node {node.name!r}: part {part!r} is not in the 3D model")
                _require(part not in owner, f"{where}: part {part!r} belongs to nodes {owner.get(part)!r} and "
                                            f"{node.name!r}; a part belongs to one node (move faces with 'faces')")
                owner[part] = node.name
            _require(not node.material or node.material in context.materials,
                     f"{where}: node {node.name!r}: material {node.material!r} is not in the library or the model")
            if node.mesh is not None and node.mesh.element_type == "imported":
                shaped = [part for part in node.parts if context.parts.get(part) is not None]
                _require(not shaped, f"{where}: node {node.name!r}: element type imported keeps an imported mesh's "
                                     f"own triangles, but {', '.join(shaped)} is a shape: use quad or triangle")
        self._validate_face_sizes(where, context)
        self._validate_faces(where, context, nodes, owner)
        self._validate_couplings(where, context, nodes)
        for item in self.dissipations:
            _require(item.node in nodes, f"{where}: dissipation {item.name!r}: {item.node!r} is not a node")
            _require(item.source == "" or item.source in context.power_loads,
                     f"{where}: dissipation {item.name!r}: {item.source!r} is not a power-budget load or a wheel "
                     f"motor of this spacecraft ({_shown(context.power_loads) or 'it has none'})")
        for item in self.sensors:
            _require(item.name in context.thermal_sensors,
                     f"{where}: sensor {item.name!r} is not a thermal sensor of this spacecraft "
                     f"({_shown(context.thermal_sensors) or 'it has none'})")
            _require(item.node in nodes, f"{where}: sensor {item.name!r}: {item.node!r} is not a node")
        for item in self.heaters:
            _require(item.node in nodes, f"{where}: heater {item.name!r}: {item.node!r} is not a node")
            sensor = item.control.sensor_node if item.control is not None else ""
            _require(sensor == "" or sensor in nodes,
                     f"{where}: heater {item.name!r}: control: sensor_node {sensor!r} is not a node")
        self._validate_element_moves(where, context)
        self.environment.validate(where)
        self.solver.validate(where)
        for key, cls in (("margins", ThermalMarginsConfig), ("radiation", ThermalRadiationConfig),
                         ("generation", ThermalGenerationConfig)):
            value = getattr(self, key)
            if value is not None:
                _require(isinstance(value, cls), f"{where}: {key} must be an object")
                value.validate(where)

    def _validate_couplings(self, where: str, context: ThermalContext, nodes: set) -> None:
        """Each conductor, heat pipe and radiative link joins two nodes; a
        conductor's material exists."""
        for group, what in (("conductors", "conductor"), ("heat_pipes", "heat pipe"),
                            ("radiative_links", "radiative link")):
            for item in getattr(self, group):
                for end in (item.a, item.b):
                    _require(end in nodes, f"{where}: {what} {item.name!r}: {end!r} is not a node")
                if group == "conductors" and item.material:
                    _require(item.material in context.materials,
                             f"{where}: conductor {item.name!r}: material {item.material!r} is not in the library "
                             "or the model")

    def _validate_element_moves(self, where: str, context: ThermalContext) -> None:
        """Each move goes from a meshed node to another meshed node, and
        no element of a node moves twice (version 11, EE-02)."""
        meshed = {node.name for node in self.nodes if node.mesh is not None}
        nodes = set(self.node_names())
        moved: dict[str, dict[int, str]] = {}
        for move in self.element_moves:
            for end, what in ((move.from_node, "from_node"), (move.node, "node")):
                _require(end in nodes, f"{where}: element move {move.name!r}: {what} {end!r} is not a node")
                _require(end in meshed, f"{where}: element move {move.name!r}: {what} {end!r} is not meshed; "
                                        "elements move between meshed nodes")
            taken = moved.setdefault(move.from_node, {})
            for k in move.elements:
                _require(k not in taken, f"{where}: element move {move.name!r}: {move.from_node} #{k} is moved "
                                         f"by {taken.get(k)!r} too")
                taken[k] = move.name
            _require(move.from_node not in {m.node for m in self.element_moves},
                     f"{where}: element move {move.name!r}: {move.from_node!r} gets elements of another move; "
                     "move elements of a node that is cut, not of one they were moved to")

    def _validate_face_sizes(self, where: str, context: ThermalContext) -> None:
        """Each mesh ``face_sizes_m`` key names a face (or a part) of the
        node's own parts, or of a part a face entry moves a face of to it."""
        moved: dict[str, set[str]] = {}  # meshed node -> the parts a face entry moves a face of to it (they are cut at its size)
        for entry in self.faces:
            if entry.node:
                moved.setdefault(entry.node, set()).add(entry.part)
        for node in self.nodes:
            for key in (node.mesh.face_sizes_m if node.mesh is not None else {}):
                part, face = split_face_key(key, context.parts)
                _require(part in node.parts or part in moved.get(node.name, ()),
                         f"{where}: node {node.name!r}: mesh face_sizes_m: {key!r} is not a face of the node's parts")
                allowed = context.parts.get(part)
                _require(face == "" or allowed is None or face in allowed,
                         f"{where}: node {node.name!r}: mesh face_sizes_m: {face!r} is not a face of {part!r}"
                         + (f" ({_shown(allowed)})" if allowed else ""))


def _shown(names) -> str:
    names = list(names)
    return ", ".join(names[:12]) + (", ..." if len(names) > 12 else "")


class ThermalContext(NamedTuple):
    """What a thermal section is checked against: each part's face names
    (None for an imported mesh, which takes optics per part), the material
    names, the power-budget loads (and wheel motors, R14) a dissipation can
    follow, and the thermal sensors."""

    parts: dict  # part name -> tuple of face and face-group names, or None
    materials: set
    power_loads: tuple
    thermal_sensors: tuple = ()


def shape_face_names(part) -> tuple | None:
    """The face names and face groups of a model part (``model3d.shapes``),
    or None for an imported mesh."""
    from .model import MODEL_SHAPE_FACES

    shape = part.shape
    groups = tuple(MODEL_SHAPE_FACES.get(shape, ()))
    if shape == "mesh":
        return None
    if shape == "prism":
        count = int(part.sides)
    elif shape in ("cylinder", "cone"):
        count = int(part.segments)
    elif shape == "sphere":
        return tuple(f"face {k + 1}" for k in range(max(2 * int(part.segments), 8)))
    else:
        return groups
    return groups + tuple(f"side {k + 1}" for k in range(count))


def power_loads(spacecraft) -> tuple:
    """The power-budget loads of ``spacecraft`` a dissipation can follow,
    then its wheel motors with a motor-thermal model (:data:`WHEEL_SOURCE`)."""
    loads = []
    if spacecraft.power is not None:
        loads.append("bus")
    if spacecraft.comms_pointing is not None and spacecraft.comms_pointing.comms_power_w > 0:
        loads.append("comms")
    handling = spacecraft.data_handling
    if handling is not None:
        if handling.transmitter_power_w > 0:
            loads.append("transmitter")
        loads += [f"instrument:{i.name}" for i in handling.instruments if i.power_w > 0]
    loads += [f"{WHEEL_SOURCE}{a.name}" for a in getattr(spacecraft, "actuators", None) or []
              if a.kind == "reaction_wheel" and "motor_thermal_initial_temp_c" in (a.params or {})]
    return tuple(loads)


def thermal_sensors(spacecraft) -> tuple:
    """The names of the thermal sensors (``kind`` "thermal") of ``spacecraft``."""
    return tuple(s.name for s in getattr(spacecraft, "sensors", None) or [] if s.kind == "thermal")


def context_for(spacecraft) -> ThermalContext:
    """The :class:`ThermalContext` of a spacecraft."""
    from ..config.materials import MATERIALS

    model = spacecraft.model
    parts = {} if model is None else {part.name: shape_face_names(part) for part in model.parts}
    for array in getattr(spacecraft, "solar_arrays", None) or []:  # flexible arrays: a panel each (T-37)
        parts[f"solar array {array.name}"] = ("cells", "back")
    materials = set(MATERIALS) | ({m.name for m in model.materials} if model is not None else set())
    return ThermalContext(parts, materials, power_loads(spacecraft), thermal_sensors(spacecraft))


_LISTS = (("nodes", ThermalNodeConfig), ("faces", ThermalFaceConfig), ("conductors", ThermalConductorConfig),
          ("heat_pipes", ThermalHeatPipeConfig), ("radiative_links", ThermalRadiativeLinkConfig),
          ("dissipations", ThermalDissipationConfig), ("heaters", ThermalHeaterConfig),
          ("cases", ThermalCaseConfig), ("sensors", ThermalSensorConfig), ("parameters", ThermalParameterConfig),
          ("element_moves", ThermalElementMoveConfig))


def from_dict(data, where: str, record, records, fields_of) -> ThermalConfig:
    """The section read from its JSON object, with the scenario loader's
    record builders (so every structural error reads the same)."""
    data = fields_of(data, where)
    nodes = data.get("nodes")
    if isinstance(nodes, list):
        data["nodes"] = [dict(node, mesh=record(ThermalMeshConfig, node["mesh"], f"{where}.nodes[{k}].mesh"))
                         if isinstance(node, dict) and isinstance(node.get("mesh"), dict) else node
                         for k, node in enumerate(nodes)]
    nested: type
    for name, key, nested in (("dissipations", "profile", ThermalProfileConfig),
                              ("heaters", "control", ThermalHeaterControlConfig)):
        items = data.get(name)
        if isinstance(items, list):
            data[name] = [dict(item, **{key: record(nested, item[key], f"{where}.{name}[{k}].{key}")})
                          if isinstance(item, dict) and isinstance(item.get(key), dict) else item
                          for k, item in enumerate(items)]
    for name, cls in _LISTS:
        data[name] = records(cls, data.pop(name, []), f"{where}.{name}")
    for name, cls in (("environment", ThermalEnvironmentConfig), ("solver", ThermalSolverConfig)):
        data[name] = record(cls, data[name], f"{where}.{name}") if data.get(name) is not None else cls()
    if data.get("monte_carlo") is not None:
        section = fields_of(data["monte_carlo"], f"{where}.monte_carlo")
        section["dispersions"] = records(ThermalDispersionConfig, section.pop("dispersions", []),
                                         f"{where}.monte_carlo.dispersions")
        data["monte_carlo"] = record(ThermalMonteCarloConfig, section, f"{where}.monte_carlo")
    if data.get("margins") is not None:
        data["margins"] = record(ThermalMarginsConfig, data["margins"], f"{where}.margins")
    if data.get("radiation") is not None:
        data["radiation"] = record(ThermalRadiationConfig, data["radiation"], f"{where}.radiation")
    if data.get("generation") is not None:
        section = fields_of(data["generation"], f"{where}.generation")
        section["parts"] = records(ThermalGenerationPartConfig, section.pop("parts", []), f"{where}.generation.parts")
        data["generation"] = record(ThermalGenerationConfig, section, f"{where}.generation")
    version = data.get("version", 1)
    if isinstance(version, int) and not isinstance(version, bool) and 1 <= version <= THERMAL_VERSION:
        # Every version this app reads is read as the current one; the save writes the lowest that holds it.
        # Any other value stays, for validate() to refuse with the spacecraft's name.
        data["version"] = THERMAL_VERSION
    return record(ThermalConfig, data, where)


def _flies_cases(section: dict) -> bool:
    return any(case.get(name) not in (None, "") for case in section.get("cases") or []
               for name in CASE_FLIGHT_FIELDS)


#: Whether a section (its saved form) uses what each version added.
_USES = {2: lambda section: section.get("margins") not in (None, {}), 3: _flies_cases,
         4: lambda section: section.get("radiation") not in (None, {}),
         5: lambda section: any(node.get("mesh") is not None for node in section.get("nodes") or []),
         6: lambda section: section.get("generation") is not None or any(
             (node.get("mesh") or {}).get("element_type", "quad") != "quad" or (node.get("mesh") or {}).get(
                 "face_sizes_m") for node in section.get("nodes") or []),
         7: lambda section: bool(section.get("sensors")) or any(
             str(item.get("source") or "").startswith(WHEEL_SOURCE) for item in section.get("dissipations") or []),
         8: lambda section: any(item.get("profile") is not None for item in section.get("dissipations") or [])
         or any(item.get("control") not in (None, {}) and ThermalHeaterControlConfig(**item["control"]) !=
                ThermalHeaterControlConfig() for item in section.get("heaters") or []),
         9: lambda section: bool(section.get("parameters")) or any(
             item.get("area_scale") is not None for item in section.get("faces") or []),
         10: lambda section: _names_age(section),
         11: lambda section: bool(section.get("element_moves")) or any(
             (node.get("mesh") or {}).get("element_type") == "imported" for node in section.get("nodes") or [])
         or any((section.get("radiation") or {}).get(name) for name in ("planet_shading", "arrays"))
         or (section.get("radiation") or {}).get("inner_emissivity") is not None,
         12: lambda section: bool((section.get("radiation") or {}).get("driven_arrays"))}


def _names_age(section: dict) -> bool:
    """Whether a section sets the mission age of its optics, or a case, a
    dispersion or a parameter changes it (version 10)."""
    if (section.get("environment") or {}).get("age_years") is not None:
        return True
    paths = [path for case in section.get("cases") or [] for path in (case.get("overrides") or {})]
    paths += [item.get("path") for item in (section.get("monte_carlo") or {}).get("dispersions") or []]
    paths += [target for item in section.get("parameters") or [] for target in item.get("targets") or []]
    return AGE_PATH in paths


def required_version(section: dict) -> int:
    """The lowest section version that holds what ``section`` (the saved
    form's fields, ``dataclasses.asdict``) sets: 1, or the version that
    added the newest field it uses (:data:`VERSION_FEATURES`)."""
    return max((version for version, uses in _USES.items() if uses(section)), default=1)


def compact(section: dict) -> dict:
    """The saved form of a section (``dataclasses.asdict``): None values
    and empty lists left out, so a section saves only what it sets."""
    margins = section.get("margins")
    if margins is not None and ThermalMarginsConfig(**margins).is_default():
        margins = None  # margins that change nothing are not written (a version 1 section stays one)
    radiation = section.get("radiation")
    if radiation is not None and ThermalRadiationConfig(**radiation).is_default():
        radiation = None  # options that change nothing are not written (the section keeps its version)
    section = dict(section, margins=margins, radiation=radiation)
    out: dict = {"version": required_version(section)}
    for name, _cls in _LISTS:
        items = [{k: (_compact_mesh(v) if k == "mesh" else _compact_plain(v) if k in ("profile", "control") else v)
                  for k, v in item.items() if v is not None and v != "" and v != {}
                  and not (k == "control" and not _compact_plain(v))}
                 for item in section.get(name, [])]
        if items:
            out[name] = items
    for name in ("environment", "solver"):
        defaults = (ThermalEnvironmentConfig if name == "environment" else ThermalSolverConfig)().__dict__
        changed = {k: v for k, v in section[name].items() if v is not None and v != defaults.get(k)}
        if changed:
            out[name] = changed
    if section.get("monte_carlo") is not None:
        out["monte_carlo"] = dict(section["monte_carlo"])
        if out["monte_carlo"].get("confidence") is None:  # written only when set (schema 7, MC-22)
            out["monte_carlo"].pop("confidence", None)
    if margins is not None:
        out["margins"] = {k: v for k, v in margins.items() if v is not None}
    if radiation is not None:
        defaults = ThermalRadiationConfig().__dict__
        out["radiation"] = {k: v for k, v in radiation.items() if k in ("shading", "exchange") or v != defaults[k]}
    generation = section.get("generation")
    if generation is not None:
        defaults = ThermalGenerationConfig().__dict__
        out["generation"] = {k: v for k, v in generation.items() if k != "parts" and v != defaults[k]}
        part_defaults = ThermalGenerationPartConfig("").__dict__
        parts = [{k: v for k, v in item.items() if k == "part" or v != part_defaults[k]}
                 for item in generation.get("parts") or []]
        if parts:
            out["generation"]["parts"] = parts
    return out


def _compact_plain(value: dict) -> dict:
    """A nested record's saved form (a dissipation's profile, a heater's
    control): None and empty values left out."""
    return {k: v for k, v in value.items() if v is not None and v != "" and v != {}}


def _compact_mesh(mesh: dict) -> dict:
    """A mesh's saved form: None values, the default element type and no
    face sizes left out, so a version 5 mesh saves as before."""
    return {k: v for k, v in mesh.items() if v is not None and not (k == "element_type" and v == "quad")
            and not (k == "face_sizes_m" and not v)}
