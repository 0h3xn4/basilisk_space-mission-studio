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

"""The base of the stock spacecraft 3D models: a bus and the parts mounted
on it, from the simple shapes of
:mod:`~spacemissionstudio.model3d.shapes` (decision MDL-1). The satellites
themselves are built with :mod:`~spacemissionstudio.model3d.kit` and
:mod:`~spacemissionstudio.model3d.satellites` (decision SM-1).

A stock model is a full
:class:`~spacemissionstudio.schema.scenario.SpacecraftModelConfig`: it
draws the spacecraft in the 3D views, and applying it
(``model3d.model.apply``) gives the spacecraft's centre of mass, inertia
and drag and solar-pressure facets, as for any model (the owner's
decision of 2026-12-15, MDL-2). The parts' masses add up to the dry mass
asked for (solar arrays that are their own state effectors excepted, see
``model3d.model``), so applying keeps ``dry_mass_kg``.

Only the bus, the solar arrays and the large outer parts are in the
surface model; the other parts are drawn, and count for mass, but give no
facets, so the facet set stays small. Every shape is made here, by this
project: no third-party asset is used.
"""

from __future__ import annotations

import math


from ..engine.facets import ARRAY_BACK_OPTICS, ARRAY_FRONT_OPTICS, BUS_OPTICS, DRAG_COEFF
from ..schema.model import FacePropertyConfig, ModelPartConfig

# Part colours [-] (RGB, 0..1): a quiet palette that reads in both themes.
SILVER = (0.78, 0.78, 0.8)  # bare aluminium, second-surface mirrors
WHITE = (0.92, 0.92, 0.9)  # white paint: radiators, antenna reflectors
DARK = (0.22, 0.22, 0.25)  # black anodised parts: sensors, booms
BLACK = (0.08, 0.08, 0.1)  # lenses, baffles, nozzle throats

# A panel's rotation (roll, pitch, yaw [deg]) that turns its +z face onto
# a normal and its length (local y) onto a deploy axis.
_PANEL_ROTATIONS = {
    ("+x", "y"): [0.0, 90.0, 0.0], ("+x", "z"): [90.0, 0.0, 90.0],
    ("-x", "y"): [0.0, -90.0, 0.0], ("-x", "z"): [90.0, 0.0, -90.0],
    ("+y", "x"): [0.0, 90.0, 90.0], ("+y", "z"): [-90.0, 0.0, 0.0],
    ("-y", "x"): [0.0, 90.0, -90.0], ("-y", "z"): [90.0, 0.0, 0.0],
    ("+z", "x"): [0.0, 0.0, 90.0], ("+z", "y"): [0.0, 0.0, 0.0],
    ("-z", "x"): [0.0, 180.0, 90.0], ("-z", "y"): [0.0, 180.0, 0.0],
}
_AXES = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0), "-y": (0.0, -1.0, 0.0),
         "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0)}

# The default spacecraft (schema.scenario.SpacecraftConfig): 100 kg; its
# typed 10 kg*m^2 about each axis is the inertia of a 0.775 m cube.
DEFAULT_BUS_SIZE_M = 0.775  # [m] sqrt(6 * 10 kg*m^2 / 100 kg)
DEFAULT_DRY_MASS_KG = 100.0  # [kg]


def axis(face: str) -> tuple[float, float, float]:
    """The unit vector of a face name such as ``"+x"`` or ``"-z"``."""
    return _AXES[face]


def rotation_to(direction) -> list[float]:
    """``rotation_deg`` (roll, pitch, yaw) that turns a part's local +z axis
    onto ``direction`` (any length but zero): roll about x first, then
    pitch about y (``geometry.rotation_matrix``)."""
    x, y, z = (float(v) for v in direction)
    norm = math.sqrt(x * x + y * y + z * z)
    if norm == 0.0:
        raise ValueError("a direction must not be zero")
    x, y, z = x / norm, y / norm, z / norm
    roll = -math.degrees(math.asin(max(-1.0, min(1.0, y))))  # [deg]
    pitch = math.degrees(math.atan2(x, z)) if abs(y) < 1.0 - 1.0e-12 else 0.0  # [deg]
    return [_tidy(roll), _tidy(pitch), 0.0]


def _tidy(value: float) -> float:
    """``value`` rounded to 9 decimals, without a negative zero, so a saved
    file carries no floating-point noise."""
    value = round(float(value), 9)
    return 0.0 if value == 0.0 else value


def _point(values) -> list[float]:
    return [_tidy(v) for v in values]


class StockModel:
    """A stock model under construction: a bus and the parts mounted on it.

    ``size_m`` is the bus's (x, y, z) extent [m], centred on the body
    origin. ``dry_mass_kg`` [kg] is the mass the parts add up to; the bus
    takes what the other parts leave.
    """

    def __init__(self, size_m, dry_mass_kg: float, *, color=SILVER, drag_coeff: float = DRAG_COEFF):
        self.size_m = tuple(float(v) for v in size_m)
        self.dry_mass_kg = float(dry_mass_kg)
        self.drag_coeff = float(drag_coeff)
        self.parts: list[ModelPartConfig] = []
        self.face_properties: list[FacePropertyConfig] = []
        self._bus = self._part("bus", "box", dict(zip("xyz", self.size_m, strict=True)), (0.0, 0.0, 0.0), color=color, surface=True)

    # -- placement --------------------------------------------------------------
    def half(self, face: str) -> float:
        """Half the bus extent along a face's axis [m]."""
        return 0.5 * self.size_m["xyz".index(face[1])]

    def on_face(self, face: str, offset=(0.0, 0.0), standoff_m: float = 0.0) -> list[float]:
        """A point on bus face ``face`` [m]: ``offset`` moves it along the
        face's two other axes in x, y, z order; ``standoff_m`` lifts it off
        the face."""
        k = "xyz".index(face[1])
        sign = 1.0 if face[0] == "+" else -1.0
        point = [0.0, 0.0, 0.0]
        others = [i for i in range(3) if i != k]
        point[others[0]], point[others[1]] = float(offset[0]), float(offset[1])
        point[k] = sign * (self.half(face) + standoff_m)
        return _point(point)

    # -- parts --------------------------------------------------------------------
    def _part(self, name: str, shape: str, dims: dict, position, *, rotation=(0.0, 0.0, 0.0), color=SILVER,
              mass_kg: float = 0.0, surface: bool = False, counts: bool = True, segments: int = 16,
              distribution: str = "solid") -> ModelPartConfig:
        if any(p.name == name for p in self.parts):
            raise ValueError(f"a stock model has two parts named {name!r}")
        part = ModelPartConfig(name=name, shape=shape, dimensions_m={k: _tidy(v) for k, v in dims.items()},
                               segments=segments, position_b_m=_point(position), rotation_deg=_point(rotation),
                               color=[float(c) for c in color], mass_kg=_tidy(mass_kg), counts_toward_mass=counts,
                               in_surface_model=surface, distribution=distribution)
        if surface:
            part.drag_coeff = self.drag_coeff
            part.specular_coeff, part.diffuse_coeff = BUS_OPTICS
        self.parts.append(part)
        return part

    def add(self, name: str, shape: str, dims: dict, position, *, direction=None, rotation=None, **options):
        """Any part: ``direction`` turns its local +z axis (a cylinder's or
        cone's axis, a panel's normal) onto that body-frame direction;
        ``rotation`` gives ``rotation_deg`` itself."""
        if direction is not None:
            rotation = rotation_to(direction)
        return self._part(name, shape, dims, position, rotation=rotation or (0.0, 0.0, 0.0), **options)

    def array_optics(self, part_name: str) -> None:
        """Give panel ``part_name`` a solar array's optics: the cells on its
        +z face, the substrate on -z (``engine.facets``)."""
        for face, (specular, diffuse) in (("+z", ARRAY_FRONT_OPTICS), ("-z", ARRAY_BACK_OPTICS)):
            self.face_properties.append(FacePropertyConfig(part=part_name, face=face, specular_coeff=specular,
                                                           diffuse_coeff=diffuse))

    @staticmethod
    def _local_x_axis(rotation) -> int:
        from .geometry import rotation_matrix

        column = rotation_matrix(rotation)[:, 0]
        return max(range(3), key=lambda i: abs(column[i]))


def _unit(vector) -> list[float]:
    x, y, z = (float(v) for v in vector)
    norm = math.sqrt(x * x + y * y + z * z)
    if norm == 0.0:
        raise ValueError("a direction must not be zero")
    return [x / norm, y / norm, z / norm]
