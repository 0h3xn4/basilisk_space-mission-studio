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
"""Launcher compatibility: the stowed spacecraft against the launcher's
envelope, and its mass and centre of mass against the limits.

The envelope (``model.launcher``) stands on the separation plane through
``origin_b_m``, with its axis along ``axis_b``: a point is at height ``h``
above the plane and distance ``rho`` from the axis. A cylinder allows
``0 <= h <= H`` and ``rho <= D / 2``; a box ``|u| <= W / 2``,
``|v| <= Dp / 2`` (``u`` along ``width_axis_b``); a profile the radius
interpolated linearly between its points. Every vertex of every part in
the stowed configuration is measured (the deployed one when the model has
no stowed poses); curved parts are drawn with :data:`CHECK_SEGMENTS` sides
for this check, whose vertices lie on the true surface, so the largest
protrusion can be under-read by at most ``r (1 - cos(pi / n))`` for a
radius ``r``, which the report gives. A protrusion is the largest distance
a part's vertices lie outside the envelope.

Stiffness and fundamental-frequency requirements need a structural model
and are not checked.
"""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass, field

import numpy as np

from ..config import envelopes as library
from ..model3d import model as model3d
from ..model3d import part_frames, shapes
from . import common

CHECK_SEGMENTS = 128  # [-] sides of curved parts for the envelope check


@dataclass
class Protrusion:
    part: str
    distance_m: float  # [m] outside the envelope
    where: str  # "radius", "top", "below the separation plane", "width", "depth"
    measured_m: float = field(default=0.0, compare=False)  # [m] the farthest vertex's coordinate of ``where``
    allowed_m: float = field(default=0.0, compare=False)  # [m] the envelope's limit there


@dataclass
class LauncherCheck:
    spacecraft: str
    envelope: str  # its name, or "custom"
    source: str
    configuration: str
    protrusions: list = field(default_factory=list)  # list[Protrusion], parts outside only
    largest_faceting_error_m: float = 0.0  # [m]
    mass_kg: float | None = None  # [kg] the launch mass checked
    mass_limit_kg: float | None = None
    com_height_m: float | None = None  # [m] above the separation plane
    com_height_limit_m: float | None = None
    com_lateral_m: float | None = None  # [m] from the axis
    com_lateral_limit_m: float | None = None
    notes: list = field(default_factory=list)
    # What the traces need (TR-R1b-07): the curved part and radius of the faceting error, the stowed mass
    # properties and the frame of the separation plane.
    faceting_part: str = field(default="", compare=False)
    faceting_radius_m: float = field(default=0.0, compare=False)  # [m]
    stowed_mass_kg: float | None = field(default=None, compare=False)  # [kg] the parts' computed mass
    propellant_kg: float = field(default=0.0, compare=False)  # [kg] added to it
    com_b_m: np.ndarray | None = field(default=None, compare=False, repr=False)  # [m] computed, body frame
    origin_b_m: np.ndarray | None = field(default=None, compare=False, repr=False)  # [m] separation plane
    axis_b: np.ndarray | None = field(default=None, compare=False, repr=False)  # [-] the envelope's axis, unit
    shape: str = field(default="", compare=False)  # cylinder, box or profile
    out_of_scope: str = "Stiffness and fundamental frequencies need a structural model: not checked."

    @property
    def fits(self) -> bool:
        return not self.protrusions

    def limit_problems(self) -> list[str]:
        problems = []
        for label, value, limit, unit in (("mass", self.mass_kg, self.mass_limit_kg, "kg"),
                                          ("centre-of-mass height", self.com_height_m, self.com_height_limit_m, "m"),
                                          ("centre-of-mass lateral offset", self.com_lateral_m,
                                           self.com_lateral_limit_m, "m")):
            if value is not None and limit is not None and value > limit:
                problems.append(f"{label} {value:.4g} {unit} is over its limit {limit:.4g} {unit}")
        return problems


def _envelope(config):
    """The envelope's shape and dimensions, from the library or the config."""
    if config.envelope != "custom":
        entry = library.ENVELOPES[config.envelope]
        return entry.name, entry.source, entry.shape, entry.diameter_m, entry.height_m, entry.width_m, \
            entry.depth_m, [list(p) for p in entry.profile], entry
    return "custom", config.source, config.shape, config.diameter_m, config.height_m, config.width_m, \
        config.depth_m, config.profile, None


@functools.lru_cache(maxsize=1024)
def _local_vertices(shape: str, dims: tuple, sides) -> np.ndarray:
    """The vertices of a shape in its part's frame. Kept, because a model
    has some hundred parts of a few shapes, and the editor checks it after
    every edit."""
    vertices = shapes.mesh(shape, dict(dims), sides=sides, segments=CHECK_SEGMENTS).vertices
    vertices.setflags(write=False)
    return vertices


def _part_vertices(part, position, rotation, derived_mesh):
    """A part's vertices in the body frame, curved shapes finely drawn
    (``rotation`` a matrix, ``position`` [m])."""
    if part.shape == "mesh":
        return derived_mesh.vertices
    dims = tuple((k, float(v)) for k, v in part.dimensions_m.items())
    return _local_vertices(part.shape, dims, part.sides) @ rotation.T + position


def _outside(h, u, v, rho, shape, dims, profile):
    """Per vertex, ``(distance outside, where, measured, allowed)``: the
    distance is ``measured - allowed`` of the worst limit (a trace's two
    inputs, TR-R1b-07)."""
    diameter, height, width, depth = dims
    zero = np.zeros_like(h)
    rows = [(-h, zero, "below the separation plane")]  # the depth below the plane, against 0
    if shape in ("cylinder", "box"):
        rows.append((h, zero + height, "top"))
    if shape == "cylinder":
        rows.append((rho, zero + 0.5 * diameter, "radius"))
    elif shape == "box":
        rows += [(np.abs(u), zero + 0.5 * width, "width"), (np.abs(v), zero + 0.5 * depth, "depth")]
    else:
        heights = np.array([p[0] for p in profile])
        radii = np.array([p[1] for p in profile])
        allowed = np.interp(h, heights, radii)
        inside = (h >= heights[0]) & (h <= heights[-1])
        below = heights[0] - h >= h - heights[-1]
        # Inside the profile's heights the radius against the profile; outside them the height against the nearer end.
        rows.append((np.where(inside, rho, np.where(below, -h, h)),
                     np.where(inside, allowed, np.where(below, -heights[0], heights[-1])), "radius"))
        rows.append((h, zero + heights[-1], "top"))
    measured = np.column_stack([r[0] for r in rows])
    limits = np.column_stack([r[1] for r in rows])
    distances = measured - limits
    worst = np.argmax(distances, axis=1)
    at = np.arange(len(h))
    return distances[at, worst], [rows[k][2] for k in worst], measured[at, worst], limits[at, worst]


def launcher_check(sc, base_dir=None) -> LauncherCheck | None:
    """:class:`LauncherCheck` of spacecraft ``sc``, or None when its model
    has no launcher set."""
    if sc.model is None or sc.model.launcher is None:
        return None
    config = sc.model.launcher
    name, source, shape, diameter, height, width, depth, profile, entry = _envelope(config)
    configuration = "stowed" if part_frames.has_stowed(sc.model) else "deployed"
    result = LauncherCheck(sc.name, name, source, configuration)
    result.shape = shape
    if configuration == "deployed":
        result.notes.append("the model has no stowed configuration: the deployed one is checked")
    derived, _scene = common.derived_and_scene(sc, configuration, base_dir)
    meshes = {p.name: p.mesh for p in derived.parts if p.mesh is not None}
    placed = model3d.placements(sc.model, configuration)
    axis = np.asarray(config.axis_b, dtype=float)
    axis /= np.linalg.norm(axis)
    width_axis = np.asarray(config.width_axis_b, dtype=float)
    width_axis = width_axis - axis * float(width_axis @ axis)
    if np.linalg.norm(width_axis) < 1e-9:
        width_axis = np.cross(axis, [1.0, 0.0, 0.0] if abs(axis[0]) < 0.9 else [0.0, 1.0, 0.0])
    width_axis /= np.linalg.norm(width_axis)
    depth_axis = np.cross(axis, width_axis)
    origin = np.asarray(config.origin_b_m, dtype=float)
    result.origin_b_m, result.axis_b = origin, axis
    for part in sc.model.parts:
        if part.name not in meshes:
            continue
        rotation, position = placed[part.name]
        vertices = _part_vertices(part, position, rotation, meshes[part.name])
        rel = vertices - origin
        h, u, v = rel @ axis, rel @ width_axis, rel @ depth_axis
        rho = np.hypot(u, v)
        distance, where, measured, allowed = _outside(h, u, v, rho, shape, (diameter, height, width, depth), profile)
        k = int(np.argmax(distance))
        if distance[k] > 0.0:
            result.protrusions.append(Protrusion(part.name, float(distance[k]), where[k], float(measured[k]),
                                                 float(allowed[k])))
        if part.shape in ("cylinder", "cone", "sphere"):
            radius = 0.5 * float(part.dimensions_m.get("diameter", part.dimensions_m.get("base_diameter", 0.0)))
            error = radius * (1.0 - math.cos(math.pi / CHECK_SEGMENTS))
            if error > result.largest_faceting_error_m:
                result.largest_faceting_error_m = error
                result.faceting_part, result.faceting_radius_m = part.name, radius
    result.protrusions.sort(key=lambda p: -p.distance_m)
    # Mass and centre of mass: the stowed configuration's computed properties, with propellant.
    props = derived.computed if derived.computed.mass_kg > 0.0 else None
    if props is not None:
        from .mass_budget import mass_budget

        result.stowed_mass_kg, result.propellant_kg = float(props.mass_kg), mass_budget(sc).propellant_kg
        result.mass_kg = result.stowed_mass_kg + result.propellant_kg
        result.com_b_m = np.asarray(props.center_of_mass_m, dtype=float)
        com = result.com_b_m - origin
        result.com_height_m = float(com @ axis)
        result.com_lateral_m = float(np.linalg.norm(com - axis * (com @ axis)))
        result.notes.append("mass and centre of mass: the stowed parts' computed properties, plus the propellant "
                            "(placed at the dry centre of mass)")
    limits = entry if entry is not None else config
    result.mass_limit_kg = config.mass_limit_kg if config.mass_limit_kg is not None else limits.mass_limit_kg
    result.com_height_limit_m = (config.com_height_limit_m if config.com_height_limit_m is not None
                                 else limits.com_height_limit_m)
    result.com_lateral_limit_m = (config.com_lateral_limit_m if config.com_lateral_limit_m is not None
                                  else limits.com_lateral_limit_m)
    return result
