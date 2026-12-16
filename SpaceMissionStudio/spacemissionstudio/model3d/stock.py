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

"""Stock spacecraft 3D models: a bus with solar arrays, antennas, sensors,
instruments and thrusters, built from the simple shapes of
:mod:`~spacemissionstudio.model3d.shapes` (decision MDL-1).

A stock model is a full
:class:`~spacemissionstudio.schema.scenario.SpacecraftModelConfig`: it
draws the spacecraft in the 3D views, and applying it
(``model3d.model.apply``) gives the spacecraft's centre of mass, inertia
and drag and solar-pressure facets, as for any model (the owner's
decision of 2026-12-15, MDL-2). The parts' masses add up to the dry mass
asked for (solar arrays that are their own state effectors excepted, see
``model3d.model``), so applying keeps ``dry_mass_kg``.

Only the bus, the solar arrays and the large antennas are in the surface
model; sensors, booms, nozzles and other small parts are drawn but give
no facets, so the facet set stays small. A hidden ``internal equipment``
block holds the mass not in a visible part; :meth:`StockModel.build`
places it so the centre of mass stays at the body origin and sizes it so
the inertia comes close to a given one.

:class:`StockModel` builds a model part by part; :func:`default_model` is
the model a new spacecraft starts with. Every shape is made here, by this
project: no third-party asset is used.
"""

from __future__ import annotations

import math

import numpy as np

from ..engine.facets import ARRAY_BACK_OPTICS, ARRAY_FRONT_OPTICS, BUS_OPTICS, DRAG_COEFF
from ..schema.model import FacePropertyConfig, ModelPartConfig, SpacecraftModelConfig

# Part colours [-] (RGB, 0..1): a quiet palette that reads in both themes.
GOLD = (0.85, 0.7, 0.25)  # multi-layer insulation
SILVER = (0.78, 0.78, 0.8)  # bare aluminium, second-surface mirrors
WHITE = (0.92, 0.92, 0.9)  # white paint: radiators, antenna reflectors
CELLS = (0.15, 0.2, 0.45)  # solar cells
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
    takes what the other parts leave. ``shape`` is ``"box"`` or
    ``"prism"`` (an octagon across x and y, its height along z).
    """

    def __init__(self, size_m, dry_mass_kg: float, *, shape: str = "box", color=GOLD,
                 drag_coeff: float = DRAG_COEFF):
        self.size_m = tuple(float(v) for v in size_m)
        self.dry_mass_kg = float(dry_mass_kg)
        self.shape = shape
        self.drag_coeff = float(drag_coeff)
        self.parts: list[ModelPartConfig] = []
        self.face_properties: list[FacePropertyConfig] = []
        if shape == "prism":
            dims = {"width_across_flats": self.size_m[0], "height": self.size_m[2]}
        else:
            dims = {"x": self.size_m[0], "y": self.size_m[1], "z": self.size_m[2]}
        self._bus = self._part("bus", shape, dims, (0.0, 0.0, 0.0), color=color, surface=True)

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

    def wings(self, span_m: float, width_m: float, *, deploy: str = "y", normal: str = "+z", panels: int = 3,
              root_gap_m: float = 0.15, mass_kg: float = 0.0, counts: bool = True, offset_m: float = 0.0,
              names=None, sides=("+", "-")) -> None:
        """Deployed solar wings, one per entry of ``sides``, each ``span_m``
        long along the ``deploy`` axis and ``width_m`` wide, its cells
        facing ``normal``, split into ``panels`` hinged panels and joined
        to the bus by a yoke. ``offset_m`` moves the wing line along the
        normal's axis (0: through the bus centre). ``mass_kg`` is each
        wing's mass; ``counts`` False for a wing that is its own flexible
        array (``solar_arrays``)."""
        k = "xyz".index(deploy)
        n = "xyz".index(normal[1])
        gap = 0.02  # [m] between hinged panels
        panel_length = (span_m - gap * (panels - 1)) / panels  # [m]
        for side in sides:
            sign = 1.0 if side == "+" else -1.0
            wing = names[0 if side == "+" else 1] if names else f"wing {side}{deploy}"
            root = self.half(side + deploy)  # [m] the bus face the wing leaves from
            yoke = [0.0, 0.0, 0.0]
            yoke[k] = sign * (root + 0.5 * root_gap_m)
            yoke[n] = offset_m
            direction = [0.0, 0.0, 0.0]
            direction[k] = sign
            if root_gap_m > 0.0:
                self.add(f"{wing} yoke", "cylinder", {"diameter": 0.03, "height": root_gap_m}, yoke,
                         direction=direction, color=DARK, segments=8)
            rotation = _PANEL_ROTATIONS[(normal, deploy)]
            for j in range(panels):
                centre = [0.0, 0.0, 0.0]
                centre[k] = sign * (root + root_gap_m + j * (panel_length + gap) + 0.5 * panel_length)
                centre[n] = offset_m
                # A panel's length lies along its local y, turned onto the deploy axis.
                panel = self._part(f"{wing} panel {j + 1}" if panels > 1 else wing, "panel",
                                   {"width": width_m, "length": panel_length, "thickness": 0.025}, centre,
                                   rotation=rotation, color=CELLS, mass_kg=mass_kg / panels, counts=counts,
                                   surface=True)
                self.array_optics(panel.name)

    def array_optics(self, part_name: str) -> None:
        """Give panel ``part_name`` a solar array's optics: the cells on its
        +z face, the substrate on -z (``engine.facets``)."""
        for face, (specular, diffuse) in (("+z", ARRAY_FRONT_OPTICS), ("-z", ARRAY_BACK_OPTICS)):
            self.face_properties.append(FacePropertyConfig(part=part_name, face=face, specular_coeff=specular,
                                                           diffuse_coeff=diffuse))

    def body_cells(self, face: str, area_m2: float, *, name: str = "body array", mass_kg: float = 0.0) -> None:
        """Solar cells mounted flat on bus face ``face``: a square of
        ``area_m2``, or the largest square the face takes."""
        k = "xyz".index(face[1])
        others = [self.size_m[i] for i in range(3) if i != k]
        edge = min(math.sqrt(area_m2), 0.95 * min(others))  # [m]
        rotation = rotation_to(axis(face))
        self._part(name, "panel", {"width": edge, "length": edge, "thickness": 0.01},
                   self.on_face(face, standoff_m=0.007), rotation=rotation, color=CELLS, mass_kg=mass_kg)

    def side_cells(self, faces, *, name: str = "cells", mass_kg: float = 0.0) -> None:
        """Body-mounted cells on each of ``faces``, covering 85 % of each."""
        for face in faces:
            k = "xyz".index(face[1])
            others = [i for i in range(3) if i != k]
            a, b = (0.85 * self.size_m[i] for i in others)
            rotation = rotation_to(axis(face))
            # After rotation_to, local x/y map onto the face's two other axes;
            # a non-square face needs its edges matched to them.
            local_x = self._local_x_axis(rotation)
            width, length = (a, b) if local_x == others[0] else (b, a)
            self._part(f"{name} {face}", "panel", {"width": width, "length": length, "thickness": 0.01},
                       self.on_face(face, standoff_m=0.007), rotation=rotation, color=CELLS,
                       mass_kg=mass_kg / len(faces))

    @staticmethod
    def _local_x_axis(rotation) -> int:
        from .geometry import rotation_matrix

        column = rotation_matrix(rotation)[:, 0]
        return max(range(3), key=lambda i: abs(column[i]))

    def radiator(self, face: str, fraction: float = 0.7, *, name: str | None = None) -> None:
        """A white radiator panel over ``fraction`` of bus face ``face``."""
        k = "xyz".index(face[1])
        others = [i for i in range(3) if i != k]
        a, b = (fraction * self.size_m[i] for i in others)
        rotation = rotation_to(axis(face))
        width, length = (a, b) if self._local_x_axis(rotation) == others[0] else (b, a)
        self._part(name or f"radiator {face}", "panel", {"width": width, "length": length, "thickness": 0.008},
                   self.on_face(face, standoff_m=0.006), rotation=rotation, color=WHITE)

    def dish(self, face: str, diameter_m: float, *, offset=(0.0, 0.0), mast_m: float = 0.15, name: str = "dish",
             mass_kg: float = 0.0, direction=None) -> None:
        """A parabolic antenna: a shallow reflector on a mast off bus face
        ``face``, looking along ``direction`` (the face's normal by
        default), with its feed on a strut."""
        look = axis(face) if direction is None else direction
        base = self.on_face(face, offset)
        out = axis(face)
        self.add(f"{name} mast", "cylinder", {"diameter": 0.05, "height": mast_m},
                 [b + 0.5 * mast_m * o for b, o in zip(base, out)], direction=out, color=DARK, segments=8)
        depth = 0.18 * diameter_m  # [m]
        centre = [b + (mast_m + 0.5 * depth) * o for b, o in zip(base, out)]
        unit = _unit(look)
        self.add(name, "cone", {"base_diameter": diameter_m, "height": depth}, centre,
                 direction=[-u for u in unit], color=WHITE, mass_kg=mass_kg, surface=True, distribution="shell")
        strut = 0.45 * diameter_m  # [m]
        self.add(f"{name} feed", "cylinder", {"diameter": 0.04, "height": strut},
                 [c + (0.5 * depth + 0.5 * strut) * u for c, u in zip(centre, unit)], direction=unit,
                 color=DARK, segments=8)

    def patch(self, face: str, size_m: float = 0.15, *, offset=(0.0, 0.0), name: str = "patch antenna") -> None:
        """A square patch antenna on bus face ``face``."""
        self.add(name, "box", {"x": size_m, "y": size_m, "z": 0.02}, self.on_face(face, offset, 0.012),
                 direction=axis(face), color=WHITE)

    def whip(self, face: str, length_m: float, *, offset=(0.0, 0.0), name: str = "whip antenna",
             direction=None) -> None:
        """A thin rod antenna off bus face ``face``."""
        look = _unit(axis(face) if direction is None else direction)
        base = self.on_face(face, offset)
        self.add(name, "cylinder", {"diameter": 0.012, "height": length_m},
                 [b + 0.5 * length_m * u for b, u in zip(base, look)], direction=look, color=SILVER, segments=8)

    def camera(self, face: str, diameter_m: float, length_m: float, *, offset=(0.0, 0.0), name: str = "camera",
               mass_kg: float = 0.0) -> None:
        """A telescope or camera barrel off bus face ``face``, looking out
        of it, with a dark aperture."""
        out = axis(face)
        base = self.on_face(face, offset)
        self.add(name, "cylinder", {"diameter": diameter_m, "height": length_m},
                 [b + 0.5 * length_m * o for b, o in zip(base, out)], direction=out, color=SILVER, mass_kg=mass_kg)
        self.add(f"{name} aperture", "cylinder", {"diameter": 0.8 * diameter_m, "height": 0.01},
                 [b + (length_m + 0.005) * o for b, o in zip(base, out)], direction=out, color=BLACK)

    def star_tracker(self, face: str, *, offset=(0.0, 0.0), boresight=None, name: str = "star tracker") -> None:
        """A star tracker head on bus face ``face`` with its baffle along
        ``boresight`` (the face's normal by default)."""
        look = _unit(axis(face) if boresight is None else boresight)
        base = self.on_face(face, offset, 0.05)
        self.add(f"{name}", "box", {"x": 0.1, "y": 0.1, "z": 0.1}, base, direction=axis(face), color=DARK)
        self.add(f"{name} baffle", "cone", {"base_diameter": 0.07, "height": 0.12},
                 [b + 0.1 * u for b, u in zip(base, look)], direction=[-u for u in look], color=BLACK)

    def sun_sensor(self, name: str, normal, at=None) -> None:
        """A small coarse sun sensor looking along ``normal``: at point
        ``at`` [m], or where ``normal`` leaves the bus."""
        unit = _unit(normal)
        if at is None:
            scale = min(self.half(f"+{c}") / abs(u) for c, u in zip("xyz", unit) if abs(u) > 1.0e-9)  # [m]
            at = [scale * u for u in unit]
        self.add(name, "box", {"x": 0.04, "y": 0.04, "z": 0.015}, [a + 0.008 * u for a, u in zip(at, unit)],
                 direction=unit, color=DARK)

    def sun_sensor_cluster(self, names=("css-2", "css-3", "css-4", "css-5", "css-6")) -> None:
        """Coarse sun sensors on the bus faces -z, +x, -x, +y and -y, in the
        order of ``names`` (the flight detail of
        ``engine.spacecraft_templates.flight_sensors``; css-1, on +z, is drawn
        by the caller), each near a corner of its face, clear of the face's
        centre."""
        x, y, z = self.size_m
        places = (("-z", (-0.35 * x, -0.35 * y)), ("+x", (-0.35 * y, 0.35 * z)), ("-x", (0.35 * y, 0.35 * z)),
                  ("+y", (0.35 * x, -0.35 * z)), ("-y", (-0.35 * x, -0.35 * z)))  # [m] offsets on each face
        for name, (face, offset) in zip(names, places):
            self.sun_sensor(name, axis(face), at=self.on_face(face, offset))

    def thruster(self, name: str, position, thrust_direction, *, size_m: float = 0.06) -> None:
        """A thruster nozzle at ``position`` [m]: its exhaust leaves
        opposite ``thrust_direction``."""
        unit = _unit(thrust_direction)
        exhaust = [-u for u in unit]
        self.add(name, "cone", {"base_diameter": size_m, "height": 1.4 * size_m},
                 [p + 0.7 * size_m * e for p, e in zip(position, exhaust)], direction=unit, color=DARK)

    def engine(self, face: str, *, diameter_m: float = 0.25, name: str = "main engine") -> None:
        """A main engine bell under bus face ``face``."""
        out = axis(face)
        height = 1.3 * diameter_m  # [m]
        self.add(name, "cone", {"base_diameter": diameter_m, "height": height},
                 [b + 0.5 * height * o for b, o in zip(self.on_face(face), out)], direction=[-o for o in out],
                 color=DARK)

    def boom(self, face: str, length_m: float, *, offset=(0.0, 0.0), tip: str = "magnetometer",
             direction=None) -> None:
        """A thin boom off bus face ``face`` with a small sensor box at its
        tip (a magnetometer by default)."""
        look = _unit(axis(face) if direction is None else direction)
        base = self.on_face(face, offset)
        self.add(f"{tip} boom", "cylinder", {"diameter": 0.02, "height": length_m},
                 [b + 0.5 * length_m * u for b, u in zip(base, look)], direction=look, color=DARK, segments=8)
        self.add(tip, "box", {"x": 0.06, "y": 0.06, "z": 0.06},
                 [b + (length_m + 0.03) * u for b, u in zip(base, look)], color=DARK)

    def tank(self, diameter_m: float, *, name: str = "propellant tank", mass_kg: float = 0.0) -> None:
        """A propellant tank inside the bus: drawn hidden, it counts for
        mass only."""
        part = self._part(name, "sphere", {"diameter": diameter_m}, (0.0, 0.0, 0.0), color=SILVER, mass_kg=mass_kg)
        part.visible = False

    # -- result -----------------------------------------------------------------
    def build(self, inertia_kg_m2=None) -> SpacecraftModelConfig:
        """The model, its parts' masses adding up to the dry mass.

        What the other parts leave goes to the bus structure (a solid box
        or prism) and to a hidden ``internal equipment`` block half the
        bus's size. The block is placed so the centre of mass stays at
        the body origin, and the split between the two is chosen so the
        principal moments come as close as they can to the diagonal of
        ``inertia_kg_m2`` (3 x 3, or 9 values; None: an even split). The
        model applies its mass properties and facets (module docstring).
        """
        from . import mass_properties as mp
        from . import shapes
        from .geometry import rotation_matrix

        counting = [p for p in self.parts if p is not self._bus and p.counts_toward_mass and p.mass_kg > 0.0]
        others = sum(p.mass_kg for p in counting)  # [kg]
        remainder = self.dry_mass_kg - others  # [kg]
        if remainder <= 0.0:
            raise ValueError(f"the parts' masses ({others:g} kg) leave nothing of {self.dry_mass_kg:g} kg for the bus")
        fixed = mp.combine([mp.placed(shapes.mass_properties(p.shape, p.dimensions_m, p.mass_kg,
                                                             p.distribution == "shell", sides=p.sides),
                                      rotation_matrix(p.rotation_deg), p.position_b_m) for p in counting])
        moment = fixed.mass_kg * np.asarray(fixed.center_of_mass_m)  # [kg*m] of the other parts about B
        core_dims = {k: 0.5 * v for k, v in self._bus.dimensions_m.items()}
        bus_unit = shapes.mass_properties(self.shape, self._bus.dimensions_m, 1.0, False, sides=self._bus.sides)
        core_unit = shapes.mass_properties(self.shape, core_dims, 1.0, False, sides=self._bus.sides)
        limit = 0.25 * np.asarray(self.size_m)  # [m] how far the block may sit off centre

        def assembled(fraction: float):
            core_mass = (1.0 - fraction) * remainder  # [kg]
            position = np.clip(-moment / core_mass, -limit, limit)
            bodies = [fixed, mp.MassProperties(fraction * remainder, np.zeros(3), fraction * remainder
                                               * bus_unit.inertia_kg_m2),
                      mp.placed(mp.MassProperties(core_mass, np.zeros(3), core_mass * core_unit.inertia_kg_m2),
                                np.eye(3), position)]
            return mp.combine(bodies), position

        fraction = 0.5
        if inertia_kg_m2 is not None:
            target = np.diag(np.asarray(inertia_kg_m2, dtype=float).reshape(3, 3))  # [kg*m^2]
            # The block must stay heavy enough to balance the other parts within its limit.
            least_core = float(np.max(np.abs(moment) / limit))  # [kg]
            candidates = [f for f in np.linspace(0.05, 0.95, 91) if (1.0 - f) * remainder >= least_core] or [0.05]
            errors = [float(np.max(np.abs(np.diag(assembled(f)[0].inertia_kg_m2) - target) / target))
                      for f in candidates]
            fraction = float(candidates[int(np.argmin(errors))])
        _, position = assembled(fraction)
        self._bus.mass_kg = _tidy(round(fraction * remainder, 3))
        core_mass = _tidy(self.dry_mass_kg - others - self._bus.mass_kg)
        core = self._part("internal equipment", self.shape, core_dims, position, color=DARK, mass_kg=core_mass)
        core.visible = False
        return SpacecraftModelConfig(parts=list(self.parts), face_properties=list(self.face_properties),
                                     apply_mass_properties=True, apply_facets=True)


def _unit(vector) -> list[float]:
    x, y, z = (float(v) for v in vector)
    norm = math.sqrt(x * x + y * y + z * z)
    if norm == 0.0:
        raise ValueError("a direction must not be zero")
    return [x / norm, y / norm, z / norm]


def default_model(dry_mass_kg: float = DEFAULT_DRY_MASS_KG) -> SpacecraftModelConfig:
    """The model a new spacecraft starts with: a 0.775 m small-satellite
    bus with two three-panel solar wings (cells on +z), an S-band patch
    antenna and a camera on -z, a star tracker, a whip antenna and a
    magnetometer boom, of mass ``dry_mass_kg``. Applied, it gives the new
    spacecraft its centre of mass and inertia (about 15, 4.6 and 15
    kg*m^2 for 100 kg: the wings add to the x and z moments). Its facets
    are not applied (decision MDL-3): a new spacecraft has drag and solar
    pressure off, and facets would only be unused; "Apply the facets" in
    the 3D model editor turns them on."""
    m = StockModel((DEFAULT_BUS_SIZE_M,) * 3, dry_mass_kg)
    m.wings(1.5, 0.6, deploy="y", normal="+z", panels=3, mass_kg=3.0)  # [m], [kg] each wing
    m.radiator("+x")
    m.patch("-z", 0.15, offset=(0.2, 0.2))
    m.camera("-z", 0.16, 0.25, offset=(-0.1, -0.1), mass_kg=4.0)  # [m], [kg]
    m.star_tracker("-x", offset=(0.2, 0.2), boresight=(-0.6, 0.0, 0.8))
    m.boom("+x", 0.5, offset=(0.0, -0.25))
    m.whip("+z", 0.3, offset=(0.3, 0.3))
    built = m.build()
    built.apply_facets = False
    return built


def default_spacecraft_values(orbit_only: bool = False) -> dict:
    """What a new spacecraft starts with (the spacecraft editor's fresh
    default): ``model``, :func:`default_model`, and the fields applying it
    writes (``dry_mass_kg``, ``center_of_mass_b_m`` and ``inertia_kg_m2``;
    ``facets`` too, unless ``orbit_only``, once its facets are applied)."""
    from types import SimpleNamespace

    from . import model as model3d

    built = default_model()
    values = model3d.applied_values(SimpleNamespace(model=built, solar_arrays=[]), model3d.derive(built),
                                    orbit_only=orbit_only)
    values["model"] = built
    return values


def sun_safe_model(size_m, dry_mass_kg: float, array_area_m2: float, *, inertia_kg_m2=None,
                   drag_coeff: float = DRAG_COEFF, detailed: bool = False) -> SpacecraftModelConfig:
    """A three-axis bus in Sun-safe pointing (the spacecraft presets of
    ``engine.spacecraft_templates``): its ``array_area_m2`` of cells facing
    +z as two wings hinged at the top (+z) edges along y, a coarse sun
    sensor and a star tracker, an S-band patch and a whip on -z. The
    inertia comes close to ``inertia_kg_m2`` when given. ``detailed`` adds
    the presets' flight detail: a coarse sun sensor on each of the other
    five faces (css-2 to css-6) and a magnetometer on a boom off -y."""
    m = StockModel(size_m, dry_mass_kg, drag_coeff=drag_coeff)
    x, y, z = m.size_m
    length = 0.5 * array_area_m2 / x  # [m] each wing along y, as wide as the bus
    m.wings(length, x, panels=1 if length < 1.0 else 2, root_gap_m=0.02, offset_m=0.5 * z,
            mass_kg=round(1.5 * 0.5 * array_area_m2, 3))  # [kg] about 1.5 kg/m^2 each
    m.sun_sensor("css-1", (0.0, 0.0, 1.0), at=m.on_face("+z", (0.35 * x, 0.35 * y)))
    m.star_tracker("+x", offset=(0.25 * y, -0.3 * z), boresight=(0.6, 0.0, -0.8))
    m.radiator("-x", 0.6)
    m.patch("-z", 0.15, offset=(0.25 * x, 0.25 * y))
    m.whip("-z", 0.3, offset=(-0.3 * x, 0.3 * y))
    if detailed:
        m.sun_sensor_cluster()
        m.boom("-y", 0.4, offset=(0.25 * x, -0.25 * z))  # [m]
    return m.build(inertia_kg_m2)
