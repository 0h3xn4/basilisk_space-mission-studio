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

"""A satellite on a bus with many flat sides: an octagon, or a cylinder
drawn with flat segments (templates 28 and 43). The equipment is
:class:`~.kit.Satellite`'s; the structure, the insulation and the harness
follow the round shape here."""

from __future__ import annotations

import math

import numpy as np

from .kit import _CLEAR_M, _DUCT_M, ANODISED, COPPER, Satellite
from .stock import SILVER, WHITE, axis

_BLANKET_M = 0.0036  # [m]


class PrismSatellite(Satellite):
    """A bus of ``sides`` flat sides, ``width_m`` across them and
    ``height_m`` tall, side 1 square to +x. ``cylinder``: its part is a
    cylinder with so many segments, whose sides sit a little inside."""

    def __init__(self, sides: int, width_m: float, height_m: float, dry_mass_kg: float, *, cylinder: bool = False,
                 **options):
        super().__init__((width_m, width_m, height_m), dry_mass_kg, **options)
        self.sides, self.cylinder = sides, cylinder
        if cylinder:
            self._bus.shape, self._bus.segments = "cylinder", sides
            self._bus.dimensions_m = {"diameter": width_m, "height": height_m}
        else:
            self._bus.shape, self._bus.sides = "prism", sides
            self._bus.dimensions_m = {"width_across_flats": width_m, "height": height_m}
        self.flat_m = 0.5 * width_m  # [m] from the axis to a side
        # The trim masses stand on the four axes, in the ends of the outer bays.
        reach, z = self.flat_m - 0.075, 0.5 * height_m - 0.10  # [m]
        self._trim_places = [(reach, 0.0, z), (0.0, reach, -z), (-reach, 0.0, z), (0.0, -reach, -z)]
        self._taken = []
        for place in self._trim_places:
            self.reserve(place, (0.09, 0.09, 0.09))
        self._reserve_corners()

    def _reserve_corners(self) -> None:
        """Keep the units out of the corners the bus's box has and the bus
        does not: steps of 5 cm along each corner."""
        half = 0.5 * self.size_m[0]
        inner = self.flat_m - _DUCT_M
        normals = [self._normal(k) for k in range(self.sides)]
        step = 0.05  # [m]
        for i in range(math.ceil(half / step)):
            x0 = i * step
            # the largest y at which the step's outer edge is still inside every side
            y = min(((inner - (x0 + step) * n[0]) / n[1] for n in normals if n[1] > 1.0e-9), default=half)
            if y >= half - 1.0e-9:
                continue
            y = max(y, 0.0)
            for sx in (1.0, -1.0):
                for sy in (1.0, -1.0):
                    self.reserve((sx * (x0 + 0.5 * step), sy * 0.5 * (y + half), 0.0), (step, half - y, self.size_m[2]))

    def _normal(self, side: int) -> np.ndarray:
        angle = 2.0 * math.pi * side / self.sides
        return np.array([math.cos(angle), math.sin(angle), 0.0])

    def _side_plate(self, name: str, side: int, size, height_m: float, lift_m: float, thickness_m: float, *, color,
                    mass_kg: float = 0.0):
        """A flat box on side ``side``: (along it, along z) and its middle's
        height; ``lift_m`` off the side."""
        place = (self.flat_m + lift_m + 0.5 * thickness_m) * self._normal(side)
        place[2] = height_m
        return self.box(name, (thickness_m, size[0], size[1]), place, color=color, mass_kg=mass_kg,
                        rotation=(0.0, 0.0, 360.0 * side / self.sides))

    def _disc(self, name: str, width_m: float, height_m: float, z: float, *, color, mass_kg: float = 0.0):
        if self.cylinder:
            return self.rod(name, width_m, height_m, (0.0, 0.0, z), (0.0, 0.0, 1.0), color=color, mass_kg=mass_kg,
                            segments=self.sides)
        part = self.add(name, "prism", {"width_across_flats": width_m, "height": height_m}, (0.0, 0.0, z), color=color,
                        mass_kg=mass_kg)
        part.sides = self.sides
        return part

    def structure(self, ring_face: str = "-z", ring_m: float = 0.40) -> None:
        """Two shelves, a post at every other corner (four at most) and the
        separation ring."""
        self.group("structure", "structure")
        width, z = 2.0 * (self.flat_m - _DUCT_M), self.size_m[2]  # [m]
        area = 0.83 * width * width  # [m^2] an octagon's; a circle's is 0.79
        for side, sign in (("+z", 1.0), ("-z", -1.0)):
            self._disc(f"shelf {side}", width, 0.02, sign * self.shelf_m, color=SILVER,
                       mass_kg=round((5.2 if self.dry_mass_kg < 220.0 else 9.0) * area, 2))  # estimate, with inserts
        for k in range(4):
            angle = math.pi / self.sides + 0.5 * math.pi * k
            reach = (self.flat_m - _DUCT_M) / math.cos(math.pi / self.sides) + 0.014  # [m] just outside the shelves
            self.box(f"corner post {k + 1}", (0.022, 0.022, z - 0.05), (reach * math.cos(angle), reach * math.sin(angle), 0.0),
                     color=SILVER, mass_kg=round(0.5 * z, 2), rotation=(0.0, 0.0, math.degrees(angle)))
        plate = ring_m + 0.04  # [m]
        self.rod("ring interface plate", plate, 0.012, self.on_face(ring_face, (0.0, 0.0), -0.028), axis(ring_face),
                 color=SILVER, mass_kg=round(3.8 * (plate / 0.44) ** 2, 2), segments=40)  # estimate, with its inserts
        self.reserve(self.on_face(ring_face, (0.0, 0.0), -0.028), (plate, plate, 0.04))
        self.stud("separation ring", ring_face, (0.0, 0.0), ring_m, 0.025, color=ANODISED,
                  mass_kg=round(0.67 * ring_m / 0.40, 2), segments=40)
        self.stud("separation ring opening", ring_face, (0.0, 0.0), ring_m - 0.045, 0.002, lift_m=0.0312,
                  color=self.finish_color, segments=40)

    def insulation(self, radiators=(1, 5), bare=(), openings=None, radiator_share: float = 0.75) -> None:
        """A blanket on each side, in three bays unless the sides are
        narrow, and on the two ends, and a radiator on each of the sides
        ``radiators`` (their numbers from +x)."""
        self.group("thermal control", "thermal")
        openings = openings or {}
        width = 2.0 * self.flat_m * math.tan(math.pi / self.sides)  # [m] a side
        half = 0.5 * self.size_m[2]
        bays = self._bays() if self.sides <= 8 else (("", -half, half, 1.0),)
        for side in range(self.sides):
            for label, low, high, shade in bays:
                tint = tuple(round((shade if label else (1.0, 0.93)[side % 2]) * c, 3) for c in self.finish_color)
                size = (width - 0.012, high - low - 0.012)
                self._side_plate(f"blanket {side + 1} {label}".strip(), side, size, 0.5 * (low + high), _CLEAR_M, _BLANKET_M,
                                 color=tint, mass_kg=round(0.6 * size[0] * size[1], 3))  # 0.6 kg/m^2
        for face in ("+z", "-z"):
            if face not in bare:
                sign = 1.0 if face == "+z" else -1.0
                width_end = 2.0 * self.flat_m - 0.03
                area = 0.83 * width_end ** 2 - openings.get(face, 0.0)  # [m^2]
                self._disc(f"blanket {face}", width_end, _BLANKET_M, sign * (half + _CLEAR_M + 0.5 * _BLANKET_M),
                           color=self.finish_color, mass_kg=round(0.6 * area, 3))
        for side in radiators:
            across, height = radiator_share * width, 0.5 * self.size_m[2]
            mass = round(1.7 * across * height, 3)  # [kg] 1.7 kg/m^2 (estimate)
            self._side_plate(f"radiator {side + 1}", side, (across, height), 0.0, 0.0061, 0.004, color=WHITE, mass_kg=mass)
            place = (self.flat_m - 0.024) * self._normal(side)
            pipe = min(height, 2.0 * self.shelf_m - 0.03)  # [m] between the shelves
            self.box(f"heat pipe {side + 1}", (0.012, 0.03, pipe), place, color=SILVER,
                     mass_kg=round(0.5 * mass + 0.45 * pipe, 3), rotation=(0.0, 0.0, 360.0 * side / self.sides))

    def harness(self, share: float = 0.065) -> None:
        """The harness in ducts around both shelves, ``share`` of the dry
        mass (an estimate)."""
        self.group("harness", "harness")
        runs = min(self.sides, 12)
        reach = self.flat_m - 0.034  # [m]
        length = 2.0 * reach * math.tan(math.pi / runs) - 0.05  # [m] clear of the posts
        for level, height in enumerate((self.shelf_m + 0.022, -self.shelf_m - 0.022)):
            for k in range(runs):
                angle = 2.0 * math.pi * k / runs + math.pi / self.sides + math.pi / runs
                self.box(f"harness {level * runs + k + 1}", (0.02, length, 0.02),
                         (reach * math.cos(angle), reach * math.sin(angle), height), color=COPPER,
                         mass_kg=round(share * self.dry_mass_kg / (2 * runs), 3), rotation=(0.0, 0.0, math.degrees(angle)))


__all__ = ["PrismSatellite"]
