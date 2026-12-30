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
"""Facet drag and solar radiation pressure with self-shadowing (42 review
I42-16, decisions FS-1 to FS-9).

**Why a module of its own.** Basilisk 2.13's ``facetDragDynamicEffector``
and ``facetSRPDynamicEffector`` take each facet's area once, when it is
added: neither can change it during a run. A solar array that shades the
bus, or a bus that hides the far wing from the flow, is so not shadowed at
all: every facet that faces the Sun or the flow pushes with its whole
area. With ``SpacecraftConfig.facet_shadowing`` (schema 22) the run builds
this module instead: it computes the same force and torque as Basilisk's
(the same equations, :func:`srp_force_torque` and :func:`drag_force_torque`)
but scales each facet's area by the part of it that the spacecraft's own
3D model leaves lit, from the Sun's direction for the pressure and from
the flow's for the drag. It writes the force and torque into an
``extForceTorque`` effector of its own.

**How the lit part is found.** Before the run, rays from points spread
over each facet (``model3d.raycast``, the ray tracer the thermal and
field-of-view analyses use) go toward :data:`DIRECTIONS` directions spread
evenly over the sphere (a Fibonacci lattice). The lit fraction of facet
``f`` from direction ``k`` is the light that reaches it (weighted by the
incidence cosine) over the light it would get with nothing in the way
(:func:`lit_table`). During the run, the fraction for the current
direction is the mean of the three nearest directions', weighted by the
inverse of their angle to it (:func:`lit_fractions`). Parallel rays serve
both the sunlight and the free molecular flow, so one table serves both.

**What it leaves out.** The force is held over each dynamics step (the
module runs once per step, Basilisk's effectors in every integrator
stage); light reflected from one part onto another; the flow's own
thermal spread, which also reaches surfaces the bulk flow does not; and
moving parts: the table is made for the model in its deployed state, as
Basilisk's fixed facets are.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .. import constants

#: Directions in the lit-fraction table (decision FS-3).
DIRECTIONS = 400
#: Ray samples per facet (decision FS-3).
SAMPLES = 64
#: Nearest table directions mixed for one direction during the run.
NEAREST = 3
#: Task priority: after the atmosphere (390), the eclipse (370) and the Sun's
#: ephemeris (500), before the spacecraft integrates (10), as Basilisk's
#: effectors (100).
PRIORITY = 100
#: The effector comes after the module: it reads the force of the C++ version in a message.
EFFECTOR_PRIORITY = 99

# What facetSRPDynamicEffector uses, measured from the effector
# (tests/test_srp_flux.py), so that with nothing to shade the shadowed
# pressure equals Basilisk's (decision FS-5). It was 1368 W/m^2 up to
# Basilisk 2.13.
SOLAR_FLUX_EARTH = constants.SOLAR_FLUX_1AU_W_M2  # [W/m^2] at 1 AU
SPEED_LIGHT = constants.SPEED_OF_LIGHT_M_S  # [m/s]
AU_M = constants.ASTRONOMICAL_UNIT_M  # [m]


class ShadowingError(ValueError):
    """The facet shadowing cannot be set up for this spacecraft."""


def fibonacci_directions(count: int) -> np.ndarray:
    """``count`` unit vectors spread nearly evenly over the sphere."""
    k = np.arange(count, dtype=float) + 0.5
    z = 1.0 - 2.0 * k / count
    radius = np.sqrt(np.maximum(0.0, 1.0 - z * z))
    golden = math.pi * (3.0 - math.sqrt(5.0))
    phi = golden * k
    return np.column_stack((radius * np.cos(phi), radius * np.sin(phi), z))


@dataclass
class LitTable:
    """The lit fraction of each facet from each table direction."""

    directions: np.ndarray  # (N, 3) [-] unit vectors toward the light or the oncoming flow, body frame
    lit: np.ndarray  # (F, N) [-] lit fraction of facet f from direction k (1 where it faces away)
    unmatched: list  # names of facets that match no face of the 3D model (always lit)


def _split(name: str):
    part, sep, face = name.partition(": ")
    return (part, face) if sep else (None, None)


def _facet_row(scene, part: str, face: str, directions: np.ndarray, samples: int) -> np.ndarray:
    """The lit fraction of one face of ``part`` from each direction."""
    points, normals, weights = scene.face_samples(part, face, samples)
    cosines = normals @ directions.T  # (S, N)
    light = np.where(cosines > 0.0, cosines, 0.0) * weights[:, None]
    exclude = () if scene.parts[scene.index(part)].shape == "mesh" else (part,)
    starts = points + normals * (10.0 * scene.epsilon_m)
    count, n_dirs = len(points), len(directions)
    origins = np.repeat(starts, n_dirs, axis=0)
    rays = np.tile(directions, (count, 1))
    lit_rays = light.reshape(-1) > 0.0
    hit = np.zeros(count * n_dirs, dtype=bool)
    if lit_rays.any():
        _, which = scene.nearest(origins[lit_rays], rays[lit_rays], exclude)
        hit[lit_rays] = which >= 0
    total = light.sum(axis=0)
    reached = np.where(hit.reshape(count, n_dirs), 0.0, light).sum(axis=0)
    return np.where(total > 0.0, reached / np.where(total > 0.0, total, 1.0), 1.0)


def lit_table(facets, scene, directions: np.ndarray | None = None, samples: int = SAMPLES) -> LitTable:
    """The :class:`LitTable` of ``facets`` (``FacetConfig``) in ``scene``
    (``model3d.raycast.Scene``). A facet matches a face by its name, ``part:
    face``, as the facets taken from a 3D model are named; one that matches
    none is left lit from every direction (listed in ``unmatched``)."""
    if directions is None:
        directions = fibonacci_directions(DIRECTIONS)
    lit = np.ones((len(facets), len(directions)))
    unmatched = []
    for row, facet in enumerate(facets):
        part, face = _split(facet.name)
        if part not in scene.names:
            unmatched.append(facet.name)
            continue
        try:
            lit[row] = _facet_row(scene, part, face, directions, samples)
        except (KeyError, ValueError):
            unmatched.append(facet.name)
    return LitTable(np.asarray(directions, float), lit, unmatched)


def lit_fractions(table: LitTable, direction) -> np.ndarray:
    """Each facet's lit fraction from ``direction`` (body frame, any
    length): the inverse-angle weighted mean of the :data:`NEAREST` table
    directions nearest to it."""
    d = np.asarray(direction, dtype=float)
    norm = float(np.linalg.norm(d))
    if norm == 0.0:
        return np.ones(table.lit.shape[0])
    dots = table.directions @ (d / norm)
    nearest = np.argpartition(-dots, NEAREST)[:NEAREST]
    angles = np.arccos(np.clip(dots[nearest], -1.0, 1.0))
    if angles.min() < 1.0e-9:
        return table.lit[:, nearest[int(np.argmin(angles))]].copy()
    weights = 1.0 / angles
    return table.lit[:, nearest] @ (weights / weights.sum())


@dataclass
class FacetArrays:
    """The facets as arrays, body frame (normals of unit length)."""

    areas: np.ndarray  # (F,) [m^2]
    normals: np.ndarray  # (F, 3) [-]
    locations: np.ndarray  # (F, 3) [m] centre of pressure from point B
    drag: np.ndarray  # (F,) [-]
    specular: np.ndarray  # (F,) [-]
    diffuse: np.ndarray  # (F,) [-]


def facet_arrays(facets) -> FacetArrays:
    normals = np.array([np.asarray(f.normal_b, float) / np.linalg.norm(np.asarray(f.normal_b, float))
                        for f in facets]).reshape(-1, 3)
    return FacetArrays(np.array([float(f.area_m2) for f in facets]), normals,
                       np.array([[float(v) for v in f.location_b] for f in facets]).reshape(-1, 3),
                       np.array([float(f.drag_coeff) for f in facets]),
                       np.array([float(f.specular_coeff) for f in facets]),
                       np.array([float(f.diffuse_coeff) for f in facets]))


def srp_force_torque(facets: FacetArrays, lit: np.ndarray, r_sun_b_m, illumination: float = 1.0):
    """``(force [N], torque about B [N*m])`` of the solar radiation pressure,
    body frame: ``facetSRPDynamicEffector``'s equations, with each facet's
    area times its lit fraction. ``r_sun_b_m`` is the Sun from point B."""
    r = np.asarray(r_sun_b_m, dtype=float)
    distance = float(np.linalg.norm(r))
    pressure = SOLAR_FLUX_EARTH / SPEED_LIGHT * (AU_M / distance) ** 2  # [N/m^2]
    force, torque = radiation_force_torque(facets, lit, r / distance, pressure)
    return force * illumination, torque * illumination


def radiation_force_torque(facets: FacetArrays, lit: np.ndarray, toward_b, pressure_n_m2: float):
    """``(force [N], torque about B [N*m])``, body frame, of light of
    pressure ``pressure_n_m2`` (flux / c) coming from the unit direction
    ``toward_b`` (toward the source): ``facetSRPDynamicEffector``'s
    equations, with each facet's area times its lit fraction. The Earth's
    radiation pressure uses it too (engine.earth_radiation_pressure)."""
    s = np.asarray(toward_b, dtype=float)
    cosines = facets.normals @ s
    projected = facets.areas * lit * cosines
    on = projected > 0.0
    forces = -pressure_n_m2 * projected[on, None] * (
        (1.0 - facets.specular[on])[:, None] * s
        + 2.0 * (facets.diffuse[on] / 3.0 + facets.specular[on] * cosines[on])[:, None] * facets.normals[on])
    return forces.sum(axis=0), np.cross(facets.locations[on], forces).sum(axis=0)


def drag_force_torque(facets: FacetArrays, lit: np.ndarray, v_rel_b_m_s, density_kg_m3: float):
    """``(force [N], torque about B [N*m])`` of the drag, body frame:
    ``facetDragDynamicEffector``'s equations, with each facet's area times
    its lit fraction. ``v_rel_b_m_s`` is the velocity relative to the air."""
    v = np.asarray(v_rel_b_m_s, dtype=float)
    speed = float(np.linalg.norm(v))
    if speed <= 1.0e-12:
        return np.zeros(3), np.zeros(3)
    v_hat = v / speed
    projected = facets.areas * lit * (facets.normals @ v_hat)
    on = projected > 0.0
    magnitudes = 0.5 * speed * speed * facets.drag[on] * projected[on] * density_kg_m3
    forces = -magnitudes[:, None] * v_hat
    return forces.sum(axis=0), np.cross(facets.locations[on], forces).sum(axis=0)


def shaded_fraction(facets: FacetArrays, lit: np.ndarray, direction) -> float:
    """The part of the facets' area projected toward ``direction`` that
    other parts shade: 0 when nothing does, 1 when all of it is hidden."""
    d = np.asarray(direction, dtype=float)
    norm = float(np.linalg.norm(d))
    if norm == 0.0:
        return 0.0
    projected = facets.areas * np.maximum(facets.normals @ (d / norm), 0.0)
    total = float(projected.sum())
    return 0.0 if total <= 0.0 else float((projected * (1.0 - lit)).sum() / total)


def _vector(value) -> np.ndarray:
    return np.asarray(value, dtype=float).reshape(3)


def _make_module():
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import RigidBodyKinematics as rbk
    from Basilisk.utilities import macros

    from .orbit_maintenance import LogThinner, _eclipse_illumination_fraction

    class ShadowedFacetForce(sysModel.SysModel):
        """Writes the shadowed facet drag (``kind`` "drag") or solar
        radiation pressure (``kind`` "srp") of one spacecraft into its
        ``extForceTorque`` effector, once per step (module docstring)."""

        nearest = NEAREST
        sunlight = SOLAR_FLUX_EARTH, SPEED_LIGHT, AU_M  # [W/m^2], [m/s], [m]

        def __init__(self, name: str, kind: str, facets: FacetArrays, table: LitTable, record_interval_s: float):
            super().__init__()
            self.ModelTag = name
            self.kind = kind
            self.facets = facets
            self.table = table
            self.scStateInMsg = messaging.SCStatesMsgReader()
            self.sunInMsg = messaging.SpicePlanetStateMsgReader()  # "srp"
            self.sunEclipseInMsg = messaging.EclipseMsgReader()  # "srp", optional
            self.atmoDensInMsg = messaging.AtmoPropsMsgReader()  # "drag"
            self.windVelInMsg = messaging.WindMsgReader()  # "drag", optional
            self.effector = None  # the extForceTorque it writes (attach())
            self.forceExternal_B = [0.0, 0.0, 0.0]  # [N] what it applies this step, as Basilisk's effectors name it
            self.torqueExternalPntB_B = [0.0, 0.0, 0.0]  # [N*m] about point B
            self.logThinner = LogThinner(record_interval_s)
            self.tLog: list = []
            self.shadedLog: list = []  # [-] shaded fraction of the area projected toward the Sun or the flow

        def Reset(self, CurrentSimNanos):
            self._apply(np.zeros(3), np.zeros(3))

        def _apply(self, force, torque):
            self.forceExternal_B = [float(v) for v in force]
            self.torqueExternalPntB_B = [float(v) for v in torque]
            if self.effector is not None:
                self.effector.extForce_B = self.forceExternal_B
                self.effector.extTorquePntB_B = self.torqueExternalPntB_B

        def _srp(self, state, dcm_bn):
            r_sun_b = dcm_bn @ (_vector(self.sunInMsg().PositionVector) - _vector(state.r_BN_N))
            illumination = 1.0
            if self.sunEclipseInMsg.isLinked() and self.sunEclipseInMsg.isWritten():
                illumination = _eclipse_illumination_fraction(self.sunEclipseInMsg())
            lit = lit_fractions(self.table, r_sun_b)
            force, torque = srp_force_torque(self.facets, lit, r_sun_b, illumination)
            return force, torque, shaded_fraction(self.facets, lit, r_sun_b) if illumination > 0.0 else 0.0

        def _drag(self, state, dcm_bn):
            v_n = _vector(state.v_BN_N)
            if self.windVelInMsg.isLinked() and self.windVelInMsg.isWritten():
                v_n = v_n - _vector(self.windVelInMsg().v_air_N)
            v_b = dcm_bn @ v_n
            lit = lit_fractions(self.table, v_b)
            density = float(self.atmoDensInMsg().neutralDensity)  # [kg/m^3]
            force, torque = drag_force_torque(self.facets, lit, v_b, density)
            return force, torque, shaded_fraction(self.facets, lit, v_b)

        def UpdateState(self, CurrentSimNanos):
            state = self.scStateInMsg()
            dcm_bn = np.asarray(rbk.MRP2C(_vector(state.sigma_BN)), dtype=float)
            force, torque, shaded = (self._srp if self.kind == "srp" else self._drag)(state, dcm_bn)
            self._apply(force, torque)
            # Stamped with the time of the state it read: it runs before the spacecraft (SIM-06).
            t = self.scStateInMsg.timeWritten() * macros.NANO2SEC  # [s]
            if self.logThinner.due(t):
                self.tLog.append(t)
                self.shadedLog.append(shaded)

    return ShadowedFacetForce


_MODULE = None


def attach(sim, task_name: str, sc_object, kind: str, facets, table: LitTable, record_interval_s: float = 0.0):
    """Add a ``ShadowedFacetForce`` of ``kind`` ("drag" or "srp") and its
    own ``extForceTorque`` to ``sc_object``; the caller subscribes its
    environment inputs. Returns the module."""
    from Basilisk.simulation import extForceTorque

    global _MODULE
    if _MODULE is None:
        from . import native_modules

        _MODULE = native_modules.of(_make_module())
    name = sc_object.ModelTag
    module = _MODULE(f"{name}{'Drag' if kind == 'drag' else 'Srp'}", kind, facet_arrays(facets), table,
                     float(record_interval_s or 0.0))
    effector = extForceTorque.ExtForceTorque()
    effector.ModelTag = f"{module.ModelTag}Force"
    sc_object.addDynamicEffector(effector)
    sim.AddModelToTask(task_name, effector, EFFECTOR_PRIORITY)
    module.effector = effector
    module.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
    sim.AddModelToTask(task_name, module, PRIORITY)
    return module


def series(name: str, drag_module, srp_module) -> list:
    """The shaded fractions of spacecraft ``name``'s facets (``TimeSeries``)."""
    from .results import TimeSeries

    out = []
    for label, module in (("flow", drag_module), ("sun", srp_module)):
        if module is not None:
            out.append(TimeSeries(f"{name}.facet_shadowing.{label}_shaded_fraction",
                                  np.asarray(module.tLog, dtype=float), (f"{label}_shaded_fraction",),
                                  np.asarray(module.shadedLog, dtype=float).reshape(-1, 1), units="-"))
    return out


def series_names(name: str, sc) -> list[str]:
    """The series :func:`series` makes for spacecraft ``sc`` (engine.series_names)."""
    if not (sc.facet_shadowing and sc.facets):
        return []
    return ([f"{name}.facet_shadowing.flow_shaded_fraction"] if sc.enable_drag else []) + (
        [f"{name}.facet_shadowing.sun_shaded_fraction"] if sc.enable_srp else [])
