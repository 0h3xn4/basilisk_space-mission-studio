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

"""The units a detailed satellite model is built from (backlog "Better 3D
models of the spacecraft"): :class:`Satellite` is a box-shaped bus of three
bays, and its methods add structure, insulation, solar wings, attitude
control, power and data units, propulsion and payloads, each unit at its
published size and mass where one was found (:data:`PUBLISHED`).

The design is this project's own and copies no real satellite. Where a
number has no published source, the comment at the part calls it an
estimate.

Every kilogram sits in a part at its place. The units inside the bus are
collected by :meth:`Satellite.unit` and placed by :meth:`Satellite.finish`:
each goes to the free place on a shelf that keeps the centre of mass
closest to the body origin, the heaviest first. What the units leave of the
dry mass is the bus structure, which must come out as a plausible share of
it, and four small trim masses bring the centre of mass to the origin, as
a real satellite carries them.

Only the bus, the solar panels and the large payload parts are in the
surface model, so a run's drag and solar pressure act on them; the small
parts are drawn only. The parts are the simple shapes of
:mod:`~spacemissionstudio.model3d.shapes`: a dish is made of flat petals.
"""

from __future__ import annotations

import math

import numpy as np

from ..engine.facets import DRAG_COEFF
from ..schema.model import ModelGroupConfig, ModelJointConfig, SpacecraftModelConfig
from .geometry import rotation_matrix
from .stock import _PANEL_ROTATIONS, BLACK, DARK, SILVER, WHITE, StockModel, _point, _tidy, _unit, axis

AMBER = (0.88, 0.66, 0.24)  # aluminised Kapton blankets
BLACK_KAPTON = (0.17, 0.17, 0.19)  # carbon-filled Kapton blankets
BETA_CLOTH = (0.84, 0.84, 0.81)  # glass-fibre cloth over the blankets
CARBON = (0.10, 0.10, 0.12)  # carbon fibre face sheets
CELL_BLUE = (0.09, 0.13, 0.36)  # triple-junction cells under cover glass
ALODINE = (0.72, 0.62, 0.36)  # chromate-converted aluminium boxes
ANODISED = (0.36, 0.40, 0.46)  # grey anodised aluminium boxes
COPPER = (0.72, 0.42, 0.24)  # harness, coils
MIRROR = (0.80, 0.88, 0.95)  # silvered Teflon, optics
TITANIUM = (0.62, 0.60, 0.57)  # tanks, engine nozzles

#: The blankets' colours a satellite can be wrapped in.
FINISHES = {"amber": AMBER, "black": BLACK_KAPTON, "white": BETA_CLOTH}

#: What each unit's size and mass follow: ``(what is published, sources)``.
PUBLISHED = {
    "telescope": ("a 300 mm aperture camera of 42.1 kg, 450 mm across and 755 mm long, its electronics "
                  "320 x 215 x 162 mm; a second one of 38.7 kg, 420 mm across and 755 mm long",
                  ("https://www.eoportal.org/satellite-missions/razaksat",
                   "https://www.eoportal.org/satellite-missions/dubaisat-1")),
    "reaction wheel": ("6 N*m*s, 3.0 kg, 200 x 200 x 67 mm", ("https://www.vectronic-aerospace.com/reaction-wheels/",)),
    "small reaction wheel": ("1 N*m*s, at most 1.3 kg, 150 x 150 x 60 mm",
                             ("https://www.astrofein.com/wp-content/uploads/2022/02/"
                              "ASTROFEIN-Reaction-Wheel-Family.pdf",)),
    "large reaction wheel": ("12 N*m*s, at most 6.0 kg, 250 x 250 x 100 mm",
                             ("https://www.astrofein.com/wp-content/uploads/2022/02/"
                              "ASTROFEIN-Reaction-Wheel-Family.pdf",)),
    "torque rod": ("15 A*m^2: 0.4 to 0.55 kg; a 15 A*m^2 unit 250 mm long, 67 x 35 mm",
                   ("https://www.nasa.gov/smallsat-institute/sst-soa/guidance-navigation-and-control",
                    "https://www.aac-clyde.space/wp-content/uploads/2021/11/MTQ800.pdf")),
    "star tracker": ("head 92 mm across and 68 mm high, 0.313 kg; baffle 125 mm across and 165 mm long, 0.242 kg; "
                     "electronics 100 x 100 x 40 mm, 0.45 kg",
                     ("https://www.terma.com/media/d1ifyxd3/terma_t1_str_data_sheet.pdf",)),
    "IMU": ("a fibre-optic IMU of 0.748 kg; a gyro unit of 100 x 100 x 100 mm",
            ("https://www.nasa.gov/smallsat-institute/sst-soa/guidance-navigation-and-control",
             "https://www.airbus.com/sites/g/files/jlcbta136/files/2022-05/AVIONICS_Astrix_NS_datasheet_2022_v2.pdf")),
    "battery": ("a 28 V, 275 Wh pack of under 2 kg, 144 x 147 x 86 mm",
                ("https://satsearch.co/products/ibeos-b28-275-satellite-battery",)),
    "large battery": ("a 28 V, 825 Wh pack of under 6 kg, 342 x 147 x 86 mm",
                      ("https://satsearch.co/products/ibeos-b28-825-satellite-battery",)),
    "PCDU": ("3.3 kg, 147 x 249 x 123 mm",
             ("https://satnow.com/products/power-conditioning-and-distribution-units/aac-clyde-space/"
              "134-1154-starbuck-mini",)),
    "OBC": ("1.55 kg, 205 x 180 x 38 mm",
            ("https://satnow.com/products/on-board-computers/cavu-aerospace-uk/116-1643-cdh1",)),
    "S-band transceiver": ("2 W of RF, 95 x 95 x 60 mm, 0.3 kg",
                           ("https://www.rakon.com/hubfs/Files/Product%20datasheets/SYSTEM/"
                            "SYSTEM%20S-Band%20Transceiver%20NewSpace.pdf",)),
    "S-band patch": ("80 mm across, 5 mm high, under 50 g, 6.5 dBic",
                     ("https://www.isispace.nl/wp-content/uploads/2021/01/"
                      "ISIS-SSPA-DSH-0001-S_Patch_Antenna_Datasheet-02_00.pdf",)),
    "separation ring": ("a 15 inch (381 mm) bolt circle, its flying half 1.47 lb (0.67 kg)",
                        ("https://rocketlabcorp.com/assets/Uploads/PSC/2000785P-MkII-MLB-User-Manual-Aug-2026_1.pdf",)),
    "solar cell": ("80 x 80 mm assemblies of 118 mg/cm^2, 29.0 % efficient",
                   ("https://www.azurspace.com/media/uploads/file_links/file/"
                    "bdb_00010892-01-00_tj3g30-advanced_8x8.pdf",)),
    "sandwich panel": ("aluminium honeycomb of 50 kg/m^3; 0.5 mm aluminium face sheets of 1.35 kg/m^2 each",
                       ("https://cdm.ing.unimore.it/dokuwiki/_media/wikitelaio2015/"
                        "honeycomb_sandwich_design_technology.pdf",)),
    "1 N thruster": ("0.29 kg with its valve, 1 N, an earlier one 172 mm long",
                     ("https://space-propulsion.com/spacecraft-propulsion/hydrazine-thrusters/1n-hydrazine-thruster.html",
                      "https://engineering.purdue.edu/AAE/research/propulsion/Info/rockets/satellites/cht1/")),
    "main engine": ("a 400 N engine of 3.6 kg, its nozzle 244 mm across; an earlier one 3.4 kg and 531 mm long",
                    ("https://space-propulsion.com/spacecraft-propulsion/apogee-motors/index.html",
                     "https://engineering.purdue.edu/AAE/research/propulsion/Info/rockets/satellites/s4002/")),
    "propellant tank": ("diaphragm tanks by inner diameter: 327 mm, 17.7 l, 2.5 kg; 391 mm, 30.6 l, 3.7 kg; "
                        "419 mm, 37.7 l, 4.9 kg; 484 mm, 60 l, 6.0 kg; 589 mm, 104 l, 8.3 kg",
                        ("https://www.northropgrumman.com/what-we-do/space/mission-enabling-products/"
                         "diaphragm-tanks-data-sheets-sorted-by-volume",)),
    "electric thruster": ("a 600 W Hall thruster of 2.6 kg, its cathode 0.2 kg, 39 mN",
                          ("https://www.busek.com/s/BHT_600_v11.pdf",)),
    "high-gain antenna": ("a carbon-fibre X-band dish 1.13 m across of 7.5 kg",
                          ("https://phys.org/news/2022-12-hera-asteroid-mission-home.pdf",)),
    "navigation camera": ("a framing camera of 5.5 kg, 423 x 192 x 215 mm, 20 mm aperture, 5.5 deg field of view",
                          ("https://www.mps.mpg.de/4569341/spi-2010-21-Nathues_Cameras.pdf",)),
    "radar antenna": ("an X-band slot array of seven 0.7 m panels, 4.9 x 0.7 m, on a 130 kg satellite",
                      ("https://core.ac.uk/download/224734997.pdf",)),
    "laser terminal": ("an optical head of 372 x 282 x 257 mm with an 80 mm aperture, its controller "
                       "158 x 170 x 207 mm",
                       ("https://www.satnow.com/products/laser-communication-terminals/mynaric/155-1475-condor-mk3",)),
    "radio occultation receiver": ("30 kg with its antennas, 30 W",
                                   ("https://space.oscar.wmo.int/instruments/view/gras",)),
    "tube amplifier supply": ("1.25 kg for each travelling-wave tube's power supply",
                              ("https://resilience.esa.int/archives/projects/epc-medium-power-3g",)),
    "ship-tracking receiver": ("under 135 g", ("https://satsearch.co/products/alenspace-ais-payload",)),
    "solar array drive": ("a one-axis drive with a slip ring: 4.0 kg, a mounting flange 144 mm across, 162.5 mm behind "
                          "the flange's front and 202 mm in all, its output bolted on a 76 mm circle; another one "
                          "of 3.8 to 4.5 kg that needs 5 W",
                          ("https://beyondgravity.com/sites/default/files/media_document/2025-03/"
                           "SEPTA36_Datasheet_Feb2025.pdf",
                           "https://www.kongsberg.com/globalassets/kongsberg-defence--aerospace/2.-what-we-do/"
                           "1.4-space-and-surveillance/product-sheets/karma-4-tg-product-data-sheet.pdf")),
    "small solar array drive": ("a drive for small satellites of at most 1.36 kg, 114.3 mm across and 78.7 mm long, "
                                "with a twist capsule for +-184 deg",
                                ("https://www.moog.com/content/dam/moog/literature/sdg/space/spacecraft-mechanisms/"
                                 "moog-small-sat-solar-array-drive-assembly-datasheet.pdf",)),
}

#: [kg] The heaviest wing that hangs on the small drive: an estimate, as its data sheet names no wing.
SMALL_DRIVE_WING_KG = 6.0

_CLEAR_M = 0.0024  # [m] drawn covers float this far over what they cover: the thermal model takes the area where
# two parts touch (within 2 mm) as covered, and a blanket or a cell is the surface itself, not a part on it
_WALL_M = 0.02  # [m] the bus panels
_DUCT_M = 0.045  # [m] from the bus's outer face to the units: the panel, the posts and the harness ducts
_PIPE_M = 0.014  # [m] the heat pipes under each shelf
_STEP_M = 0.01  # [m] the grid the units are placed on
_GAP_M = 0.008  # [m] at least this far between two units
# Decimals of a trim mass [kg]. Rounded to the gram, the four left the centre
# of mass a micrometre off the origin, and an orbit-only run then showed it as
# noise: angles of a circular orbit, a spread of nanometres.
_TRIM_DIGITS = 9
_TRIM_EDGE_M = 0.075  # [m] a trim mass is a stack of steel plates on a square of this edge
_WHEELS = {"small": ((0.150, 0.060), 1.3), "medium": ((0.200, 0.067), 3.0), "large": ((0.250, 0.100), 6.0)}  # [m], [kg]
_FACES = ("+x", "-x", "+y", "-y", "+z", "-z")

_TANKS_KG = ((0.327, 2.5), (0.391, 3.7), (0.419, 4.9), (0.484, 6.0), (0.589, 8.3))  # [m], [kg] PUBLISHED


def tank_mass(diameter_m: float) -> float:
    """The dry mass [kg] of a spherical diaphragm tank of ``diameter_m``,
    between the published ones (:data:`PUBLISHED`)."""
    diameters, masses = zip(*_TANKS_KG, strict=True)
    return round(float(np.interp(diameter_m, diameters, masses)), 2)


def frame_rotation(x_axis, z_axis) -> list[float]:
    """``rotation_deg`` that turns a part's local z axis onto ``z_axis`` and
    its local x axis onto ``x_axis`` (made square to it)."""
    z = np.asarray(_unit(z_axis))
    x = np.asarray(x_axis, dtype=float)
    x = np.asarray(_unit(x - (x @ z) * z))
    r = np.column_stack([x, np.cross(z, x), z])
    pitch = -math.asin(max(-1.0, min(1.0, float(r[2, 0]))))
    if abs(r[2, 0]) < 1.0 - 1.0e-9:
        roll, yaw = math.atan2(r[2, 1], r[2, 2]), math.atan2(r[1, 0], r[0, 0])
    else:  # looking along the pitch axis's pole: the yaw takes it all
        roll, yaw = 0.0, math.atan2(-r[0, 1], r[1, 1])
    return [_tidy(math.degrees(v)) for v in (roll, pitch, yaw)]


def _across(face: str) -> tuple[int, int]:
    """The two body axes of a face, in x, y, z order."""
    k = "xyz".index(face[1])
    return tuple(i for i in range(3) if i != k)


class Satellite(StockModel):
    """A satellite under construction (module docstring): a box bus centred
    on the body origin, its three bays stacked along z between two shelves
    at ``+-shelf_m``."""

    def __init__(self, size_m, dry_mass_kg: float, *, drag_coeff: float = DRAG_COEFF, finish: str = "amber",
                 shelf_m: float | None = None):
        super().__init__(size_m, dry_mass_kg, color=SILVER, drag_coeff=drag_coeff)
        self.finish_color = FINISHES[finish]
        self.shelf_m = round(0.23 * self.size_m[2], 3) if shelf_m is None else shelf_m
        self.groups: list[str] = []
        self.joints: list[ModelJointConfig] = []
        self.wing_parts: dict[str, list[str]] = {}  # each wing's parts beyond its root, for a drive's joint
        self.drive_parts: dict[str, list[str]] = {}  # the parts between a wing's drive and its root: they turn, too
        #: Each wing on a drive: its root [m], its deploy direction and its cells' normal, body frame.
        self.drive_axes: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
        self._group = ""
        self._subsystem = ""
        #: Where the centre of mass is brought to [m]: the bus's middle, unless a heavy payload stands outside it.
        self.target_m = np.zeros(3)
        #: Where the body origin of the finished model lies [m]: every part and joint is moved by it (:meth:`build`).
        self.origin_m = np.zeros(3)
        self._units: list[dict] = []
        self._taken: list[tuple[np.ndarray, np.ndarray]] = []  # inside the bus: the boxes no unit may enter
        self._bus.group, self._bus.subsystem = "structure", "structure"
        x, y, z = (0.5 * v - 0.052 for v in self.size_m)
        inset = 0.5 * _TRIM_EDGE_M
        self._trim_places = [(x, y - inset, z - inset), (x, inset - y, inset - z), (-x, y - inset, inset - z),
                             (-x, inset - y, z - inset)]
        for place in self._trim_places:
            self.reserve(place, (0.03, 0.09, 0.09))

    # -- the parts' grouping and the simplest shapes ------------------------------
    def group(self, name: str, subsystem: str = "") -> None:
        """The parts added from here on belong to group ``name``."""
        if name not in self.groups:
            self.groups.append(name)
        self._group, self._subsystem = name, subsystem

    def _part(self, name, shape, dims, position, **options):
        part = super()._part(name, shape, dims, position, **options)
        part.group = getattr(self, "_group", "")
        part.subsystem = getattr(self, "_subsystem", "")
        return part

    def box(self, name: str, size, position, *, color=ANODISED, mass_kg: float = 0.0, **options):
        """A box along the body axes: ``size`` and ``position`` [m]."""
        return self.add(name, "box", dict(zip("xyz", size, strict=True)), position, color=color, mass_kg=mass_kg,
                        **options)

    def plate(self, name: str, face: str, size, offset, lift_m: float, thickness_m: float, *, color=SILVER,
              mass_kg: float = 0.0):
        """A flat box on bus face ``face``: ``size`` and ``offset`` along
        the face's two axes (x, y, z order), its underside ``lift_m`` off
        the face."""
        dims = [thickness_m] * 3
        for i, value in zip(_across(face), size, strict=True):
            dims[i] = value
        return self.box(name, dims, self.on_face(face, offset, lift_m + 0.5 * thickness_m), color=color,
                        mass_kg=mass_kg)

    def rod(self, name: str, diameter_m: float, length_m: float, position, direction, *, color=DARK,
            mass_kg: float = 0.0, segments: int = 24, **options):
        """A cylinder along ``direction``."""
        return self.add(name, "cylinder", {"diameter": diameter_m, "height": length_m}, position,
                        direction=direction, color=color, mass_kg=mass_kg, segments=segments, **options)

    def strut(self, name: str, start, end, diameter_m: float, *, color=CARBON, mass_kg: float = 0.0,
              segments: int = 12):
        """A round strut from ``start`` to ``end`` [m]."""
        start, end = np.asarray(start, dtype=float), np.asarray(end, dtype=float)
        return self.rod(name, diameter_m, float(np.linalg.norm(end - start)), 0.5 * (start + end), end - start,
                        color=color, mass_kg=mass_kg, segments=segments)

    def stud(self, name: str, face: str, offset, diameter_m: float, height_m: float, *, lift_m: float = 0.0065,
             color=SILVER, mass_kg: float = 0.0, segments: int = 24):
        """A round part standing on bus face ``face``."""
        return self.rod(name, diameter_m, height_m, self.on_face(face, offset, lift_m + 0.5 * height_m), axis(face),
                        color=color, mass_kg=mass_kg, segments=segments)

    # -- the inside of the bus ------------------------------------------------------
    def reserve(self, centre, size) -> None:
        """Keep the units out of a box inside the bus [m]."""
        centre, half = np.asarray(centre, dtype=float), 0.5 * np.asarray(size, dtype=float)
        self._taken.append((centre - half, centre + half))

    def unit(self, name: str, size, mass_kg: float, *, bays: str = "tmb", color=ANODISED, wheel_axis=None) -> None:
        """A unit inside the bus, for :meth:`finish` to place: a box of
        ``size`` (its height last), or a wheel of ``size`` (diameter,
        height) spinning about ``wheel_axis``. ``bays``: the ones it may
        go to, top (+z), middle, bottom."""
        self._units.append({"name": name, "size": tuple(size), "mass": float(mass_kg), "bays": bays, "color": color,
                            "axis": wheel_axis, "group": self._group, "subsystem": self._subsystem})

    def _levels(self, bays: str):
        """The surfaces units can stand on in each bay: (z of the surface
        [m], +1 standing on it or -1 hanging from it, the bay's height [m])."""
        shelf, half = 0.01, 0.5 * self.size_m[2] - _DUCT_M  # [m] half a shelf's thickness; the panels' inner side
        outer = half - self.shelf_m - shelf  # [m]
        middle = 2.0 * (self.shelf_m - shelf - _PIPE_M)  # [m]
        levels = {"t": ((self.shelf_m + shelf, 1.0, outer), (half, -1.0, outer)),
                  "m": ((shelf + _PIPE_M - self.shelf_m, 1.0, middle), (self.shelf_m - shelf - _PIPE_M, -1.0, middle)),
                  "b": ((-self.shelf_m - shelf, -1.0, outer), (-half, 1.0, outer))}
        return [level for bay in bays for level in levels[bay]]

    def _place(self, unit: dict, moment: np.ndarray) -> np.ndarray:
        """The place [m] of ``unit`` that brings the centre of mass closest
        to the origin (ties: the first on the grid)."""
        if unit["axis"] is None:
            a, b, c = unit["size"]
            extents = [(a, b, c)] if a == b else [(a, b, c), (b, a, c)]
        else:
            s = np.abs(np.asarray(_unit(unit["axis"])))
            extents = [tuple(unit["size"][0] * np.sqrt(np.maximum(0.0, 1.0 - s * s)) + unit["size"][1] * s)]
        best, choice = math.inf, None
        for extent in extents:
            half = 0.5 * np.asarray(extent)
            room = 0.5 * np.asarray(self.size_m) - _DUCT_M - half  # [m] how far off centre it can sit
            if np.any(room[:2] < 0.0):
                continue
            xs, ys = (np.arange(-math.floor(r / _STEP_M), math.floor(r / _STEP_M) + 1) * _STEP_M for r in room[:2])
            gx, gy = (g.ravel() for g in np.meshgrid(xs, ys, indexing="ij"))
            for surface, up, height in self._levels(unit["bays"]):
                if extent[2] > height + 1.0e-9:
                    continue
                z = surface + up * half[2]
                free = np.ones(gx.size, dtype=bool)
                for low, high in self._taken:
                    if z + half[2] <= low[2] + 1.0e-9 or z - half[2] >= high[2] - 1.0e-9:
                        continue
                    free &= ((gx + half[0] <= low[0] - _GAP_M) | (gx - half[0] >= high[0] + _GAP_M)
                             | (gy + half[1] <= low[1] - _GAP_M) | (gy - half[1] >= high[1] + _GAP_M))
                if not free.any():
                    continue
                off = np.sqrt((moment[0] + unit["mass"] * gx) ** 2 + (moment[1] + unit["mass"] * gy) ** 2
                              + (moment[2] + unit["mass"] * z) ** 2)
                cost = np.where(free, np.round(off, 6), math.inf)  # rounded: the same choice on every machine
                k = int(np.argmin(cost))
                if cost[k] < best:
                    best, choice = float(cost[k]), (np.array([gx[k], gy[k], z]), extent)
        if choice is None:
            raise ValueError(f"no room for {unit['name']!r} in the bus")
        place, extent = choice
        self.reserve(place, extent)
        unit["extent"] = extent
        return place

    def _place_units(self) -> None:
        _, moment = self.center_of_mass()
        moment = moment - self.dry_mass_kg * self.target_m
        for unit in sorted(self._units, key=lambda u: -u["mass"]):  # the heaviest first; stable among equals
            place = self._place(unit, moment)
            moment = moment + unit["mass"] * place
            self.group(unit["group"], unit["subsystem"])
            if unit["axis"] is None:
                self.box(unit["name"], unit["extent"], place, color=unit["color"], mass_kg=unit["mass"])
                continue
            diameter, height = unit["size"]
            if height > diameter:  # a torque rod across the axes
                self.rod(unit["name"], diameter, height, place, unit["axis"], color=COPPER, mass_kg=unit["mass"])
                continue
            self.rod(unit["name"], diameter, 0.82 * height, place, unit["axis"], color=ANODISED, mass_kg=unit["mass"],
                     segments=32)
            self.rod(f"{unit['name']} rim", 0.75 * diameter, height, place, unit["axis"], color=SILVER, segments=32)
        self._units = []

    def center_of_mass(self) -> tuple[float, np.ndarray]:
        """The parts' mass [kg] and first moment about B [kg*m] (every
        shape used here has its centre of mass at its own origin, but the
        cone, whose quarter or third of the height counts)."""
        mass, moment = 0.0, np.zeros(3)
        for part in self.parts:
            if part.counts_toward_mass and part.mass_kg > 0.0:
                centre = np.asarray(part.position_b_m, dtype=float)
                if part.shape == "cone":
                    from . import shapes

                    own = shapes.mass_properties("cone", part.dimensions_m, 1.0, part.distribution == "shell")
                    centre = centre + rotation_matrix(part.rotation_deg) @ np.asarray(own.center_of_mass_m)
                mass += part.mass_kg
                moment += part.mass_kg * centre
        return mass, moment

    def finish(self, *, trim_kg: float | None = None, structure=(0.10, 0.30)) -> SpacecraftModelConfig:
        """Place the units, give the bus structure the mass they leave of
        the dry mass, and set the four trim masses (``trim_kg`` in all, 2 %
        of the dry mass by default). Raises ValueError when the bus's own
        share of the dry mass is outside ``structure``, or when a trim mass
        would be negative: the units then sit in the wrong places."""
        self._place_units()
        trim_total = round(0.02 * self.dry_mass_kg, 3) if trim_kg is None else trim_kg
        mass, moment = self.center_of_mass()
        moment = moment - self.dry_mass_kg * self.target_m
        self._bus.mass_kg = _tidy(round(self.dry_mass_kg - mass - trim_total, 3))
        self._bus.distribution = "shell"
        share = self._bus.mass_kg / self.dry_mass_kg
        if not structure[0] <= share <= structure[1]:
            raise ValueError(f"the units weigh {mass:.1f} kg and leave {100.0 * share:.0f} % of {self.dry_mass_kg:g} "
                             "kg for the bus panels")
        rows = np.vstack([np.ones(4), np.asarray(self._trim_places, dtype=float).T])
        trims = np.round(np.linalg.solve(rows, np.concatenate([[trim_total], -moment])), _TRIM_DIGITS)
        trims[-1] = round(self.dry_mass_kg - mass - self._bus.mass_kg - float(np.sum(trims[:-1])), _TRIM_DIGITS)
        self._trim(self._trim_places, trims, moment)
        return self.build()

    def balance(self, positions, target_m=(0.0, 0.0, 0.0)) -> None:
        """Four trim masses at ``positions`` [m] that bring a model whose
        units have fixed places to its dry mass, with the centre of mass at
        ``target_m`` [m]. Raises ValueError when one would be negative."""
        mass, moment = self.center_of_mass()
        rows = np.vstack([np.ones(4), np.asarray(positions, dtype=float).T])
        wanted = np.concatenate([[self.dry_mass_kg - mass], self.dry_mass_kg * np.asarray(target_m) - moment])
        trims = np.round(np.linalg.solve(rows, wanted), _TRIM_DIGITS)
        trims[-1] = wanted[0] - np.sum(trims[:-1])
        self._trim(positions, trims, moment)

    def _trim(self, positions, trims, moment) -> None:
        if np.any(trims < 0.0):
            raise ValueError(f"trim masses {np.round(trims, 3)} kg: the units are off centre by "
                             f"{np.round(moment, 3)} kg*m")
        self.group("trim masses", "structure")
        for number, (place, trim) in enumerate(zip(positions, trims, strict=True), start=1):
            thick = max(float(trim), 0.05) / (7850.0 * _TRIM_EDGE_M ** 2)  # [m] steel, 7,850 kg/m^3
            self.box(f"trim mass {number}", (thick, _TRIM_EDGE_M, _TRIM_EDGE_M), place, color=DARK,
                     mass_kg=round(float(trim), _TRIM_DIGITS))

    def build(self, inertia_kg_m2=None) -> SpacecraftModelConfig:  # noqa: ARG002 -- the parts decide it
        """The model: units still waiting for a place get one first
        (:meth:`finish`), and its parts must weigh the dry mass."""
        if self._units:
            return self.finish()
        mass, _ = self.center_of_mass()
        if abs(mass - self.dry_mass_kg) > 1.0e-6:
            raise ValueError(f"the parts weigh {mass:.6f} kg, not {self.dry_mass_kg:g} kg")
        for part in self.parts:
            part.position_b_m = _point(np.asarray(part.position_b_m) - self.origin_m)
        for joint in self.joints:
            joint.origin_b_m = _point(np.asarray(joint.origin_b_m) - self.origin_m)
        self.origin_m = np.zeros(3)
        used = {part.group for part in self.parts}
        return SpacecraftModelConfig(parts=list(self.parts), face_properties=list(self.face_properties),
                                     groups=[ModelGroupConfig(name) for name in self.groups if name in used],
                                     joints=list(self.joints), apply_mass_properties=True, apply_facets=True)

    # -- structure and insulation -----------------------------------------------------
    def structure(self, ring_face: str = "-z", ring_m: float = 0.40) -> None:
        """Two shelves, four corner posts and the separation ring's flying
        half on ``ring_face`` (its mass by its length: :data:`PUBLISHED`)."""
        x, y, z = self.size_m
        self.group("structure", "structure")
        shelf = (x - 2.0 * _DUCT_M, y - 2.0 * _DUCT_M)  # [m]
        for side, sign in (("+z", 1.0), ("-z", -1.0)):
            self.box(f"shelf {side}", (*shelf, 0.02), (0.0, 0.0, sign * self.shelf_m), color=SILVER,
                     mass_kg=round((5.2 if self.dry_mass_kg < 220.0 else 9.0) * shelf[0] * shelf[1], 2))  # estimate, with inserts
        for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
            # Hollow 22 mm square posts, 2 mm wall, with their brackets: 0.5 kg/m (estimate).
            self.box(f"corner post {i}", (0.022, 0.022, z - 2.0 * _WALL_M),
                     (sx * (0.5 * x - 0.031), sy * (0.5 * y - 0.031), 0.0), color=SILVER, mass_kg=round(0.5 * z, 2))
        plate = ring_m + 0.04  # [m]
        self.rod("ring interface plate", plate, 0.012, self.on_face(ring_face, (0.0, 0.0), -0.028), axis(ring_face),
                 color=SILVER, mass_kg=round(3.8 * (plate / 0.44) ** 2, 2), segments=40)  # estimate, with its inserts
        self.reserve(self.on_face(ring_face, (0.0, 0.0), -0.028),
                     [0.04 if i == "xyz".index(ring_face[1]) else plate for i in range(3)])
        self.stud("separation ring", ring_face, (0.0, 0.0), ring_m, 0.025, color=ANODISED,
                  mass_kg=round(0.67 * ring_m / 0.40, 2), segments=40)
        self.stud("separation ring opening", ring_face, (0.0, 0.0), ring_m - 0.045, 0.002, lift_m=0.0312,
                  color=self.finish_color, segments=40)

    def _bays(self):
        half = 0.5 * self.size_m[2]
        return (("top", self.shelf_m, half, 1.0), ("middle", -self.shelf_m, self.shelf_m, 0.88),
                ("bottom", -half, -self.shelf_m, 0.95))

    def insulation(self, radiators=(("+y", "top"), ("+y", "bottom"), ("-y", "top"), ("-y", "bottom")),
                   bare=(), openings=None, radiator_share: float = 0.75, pipes_on_shelves: bool = True) -> None:
        """The multi-layer insulation: a blanket on each side face of each
        bay and on the two ends, the radiators on it (a face and a bay
        each), and the heat pipes that feed them. ``bare`` names the faces
        without blankets (body-mounted cells); ``openings`` the area [m^2]
        an instrument cuts out of a face's blanket. ``pipes_on_shelves``
        False: a bus without the two shelves the heat pipes lie on."""
        self.group("thermal control", "thermal")
        openings = openings or {}
        thick = 0.0036  # [m]
        tint = {}
        for label, _, _, shade in self._bays():
            tint[label] = tuple(round(shade * c, 3) for c in self.finish_color)
        for face in _FACES[:4]:
            if face in bare:
                continue
            across = self.size_m[1 if face[1] == "x" else 0] - 0.03  # [m]
            for label, low, high, _ in self._bays():
                area = across * (high - low - 0.012) - openings.get((face, label), 0.0)
                self.plate(f"blanket {face} {label}", face, (across, high - low - 0.012), (0.0, 0.5 * (low + high)),
                           _CLEAR_M, thick, color=tint[label], mass_kg=round(0.6 * max(area, 0.0), 3))  # 0.6 kg/m^2
        for face in _FACES[4:]:
            if face not in bare:
                size = (self.size_m[0] - 0.03, self.size_m[1] - 0.03)
                area = size[0] * size[1] - openings.get((face, "top" if face == "+z" else "bottom"), 0.0)
                self.plate(f"blanket {face}", face, size, (0.0, 0.0), _CLEAR_M, thick, color=self.finish_color,
                           mass_kg=round(0.6 * max(area, 0.0), 3))
        spans = {label: (low, high) for label, low, high, _ in self._bays()}
        pipes = 0.0
        for face, label in radiators:
            low, high = spans[label]
            across = radiator_share * self.size_m[1 if face[1] == "x" else 0]
            height = min(0.88, radiator_share + 0.1) * (high - low)
            middle = 0.5 * (low + high)
            mass = round(1.7 * across * height, 3)  # [kg] 1.7 kg/m^2, the doubler and the mirror tape (estimate)
            self.plate(f"radiator {face} {label}", face, (across, height), (0.0, middle), 0.0061, 0.004, color=WHITE,
                       mass_kg=mass)
            for k in (1, 2, 3):  # the seams between the mirror tapes
                self.plate(f"radiator {face} {label} seam {k}", face, (0.003, height),
                           (across * (0.25 * k - 0.5), middle), 0.0101, 0.0008, color=SILVER)
            pipes += 0.5 * mass
        if not pipes_on_shelves:
            return
        length = self.size_m[1] - 2.0 * _DUCT_M  # [m]
        for side, sign in (("+z", 1.0), ("-z", -1.0)):  # two pipes with saddles, heaters and thermistors (estimate)
            self.box(f"heat pipe {side}", (0.03, length, 0.012),
                     (0.5 * self.size_m[0] - 0.09, 0.0, sign * (self.shelf_m - 0.0165)), color=SILVER,
                     mass_kg=round(0.5 * pipes + 0.45 * length, 3))

    def harness(self, share: float = 0.065) -> None:
        """The harness in ducts along the walls, ``share`` of the dry mass
        (6 to 8 % is usual in this class: an estimate)."""
        self.group("harness", "harness")
        x, y = (0.5 * v - 0.034 for v in self.size_m[:2])  # [m]
        runs = []
        for level in (self.shelf_m + 0.022, -self.shelf_m - 0.022):
            runs += [((0.02, 2.0 * y - 0.16, 0.02), (x, 0.0, level)), ((0.02, 2.0 * y - 0.16, 0.02), (-x, 0.0, level)),
                     ((2.0 * x - 0.16, 0.02, 0.02), (0.0, y, level)), ((2.0 * x - 0.16, 0.02, 0.02), (0.0, -y, level))]
        tall = 2.0 * (self.shelf_m + 0.01)  # [m]
        runs += [((0.02, 0.02, tall), (x, y - 0.05, 0.0)), ((0.02, 0.02, tall), (-x, 0.05 - y, 0.0))]
        total = sum(max(size) for size, _ in runs)
        for k, (size, place) in enumerate(runs, start=1):
            self.box(f"harness {k}", size, place, color=COPPER,
                     mass_kg=round(share * self.dry_mass_kg * max(size) / total, 3))

    # -- power ----------------------------------------------------------------------
    def wing(self, side: str, normal: str, *, panels: int, width_m: float, length_m: float, plane_m: float | None = None,
             arm_m: float = 0.10, cells=(6, 2), name: str | None = None, panel_names=None, mass_kg: float | None = None,
             counts: bool = True, stows: bool = True, drive: bool = False, thickness_m: float = 0.022) -> None:
        """A solar wing off bus face ``side``, its cells facing ``normal``:
        ``panels`` hinged panels of ``width_m`` x ``length_m`` on a yoke of
        two arms, drawn with ``cells`` (columns, rows) strings each. It
        folds flat onto the face for launch if ``stows``, from its root at
        ``plane_m`` along the normal (by default just inside the bus's
        edge). With ``drive`` it hangs on a solar array drive mechanism
        instead, ``arm_m`` off the face (:meth:`_array_drive`), and turns in
        Results › 3D View. ``counts`` False: the wing is an effector of its
        own (``solar_arrays``)."""
        d, n = np.asarray(axis(side)), np.asarray(axis(normal))
        w = np.abs(np.cross(d, n))
        root = self.half(side) + (arm_m if drive else 0.035)  # [m] the hinge line
        arm_m = 0.02 if drive else arm_m  # [m] from the hinge line to the first panel
        plane = self.half(normal) - 0.02 if plane_m is None else plane_m
        name = name or f"wing {side}"
        area = panels * width_m * length_m  # [m^2]
        mass = (3.6 * area + 0.9 + 0.35 * panels) if mass_kg is None else mass_kg  # [kg] panels, yoke, hinges: estimate
        fittings = round((0.9 + 0.35 * panels) / (3.6 * area + 0.9 + 0.35 * panels) * mass, 3) if counts else 0.0
        self.group("solar array", "power")

        def at(out: float, up: float, along: float = 0.0) -> np.ndarray:
            return out * d + up * n + along * w

        def dims(out: float, up: float, along: float) -> np.ndarray:
            return np.abs(d) * out + np.abs(n) * up + w * along

        moving: list[list[str]] = [[] for _ in range(panels)]
        if drive:
            self._array_drive(name, "sun_tracking", mass, width_m, side, at(root, plane), (d, n, w))
            self.group("solar array", "power")
            fittings *= 0.3  # [kg] the panels' own hinges: the drive brings the yoke
        brackets = () if drive else ((1, 1.0), (2, -1.0))
        for k, s in brackets:
            self.box(f"{name} hinge bracket {k}", dims(0.027, 0.05, 0.045),
                     at(self.half(side) + 0.0195, plane, s * 0.2 * width_m), color=SILVER,
                     mass_kg=round(0.2 * fittings, 3))
        for k, s in brackets:
            foot = at(root, plane, s * 0.2 * width_m)
            moving[0].append(self.strut(f"{name} yoke {k}", foot, at(root + arm_m, plane, s * 0.42 * width_m), 0.022,
                                        mass_kg=round(0.15 * fittings, 3) if counts else 0.0).name)
        hinges = (1.0 if drive else 0.3) * fittings / panels  # [kg] at the root of each panel
        for j in range(panels):
            inner = root + arm_m + j * (length_m + 0.02)  # [m]
            centre = inner + 0.5 * length_m
            label = panel_names[j] if panel_names else (f"{name} panel {j + 1}" if panels > 1 else f"{name} panel")
            front = 1.0 if j % 2 else -1.0  # the fold hinges change sides from panel to panel
            moving[j].append(self.rod(f"{name} hinge line {j + 1}", 0.016, 0.8 * width_m,
                                      at(inner - 0.01, plane + (front * 0.5 * thickness_m if j else 0.0)), w,
                                      color=SILVER, mass_kg=round(hinges, 3) if counts else 0.0, segments=12).name)
            panel = self.add(label, "panel", {"width": width_m, "length": length_m, "thickness": thickness_m},
                             at(centre, plane), rotation=_PANEL_ROTATIONS[(normal, side[1])], color=CARBON,
                             mass_kg=round((mass - fittings) / panels, 3), counts=counts, surface=True)
            self.array_optics(panel.name)
            moving[j].append(panel.name)
            columns, rows = cells
            pitch, reach = width_m * 0.97 / columns, length_m * 0.96 / rows  # [m]
            for c in range(columns):
                for r in range(rows):
                    number = f"{c + 1}" + ("abcd"[r] if rows > 1 else "")
                    moving[j].append(self.box(
                        f"{label} cells {number}", dims(reach - 0.006, 0.0016, pitch - 0.005),
                        at(centre + (r - 0.5 * (rows - 1)) * reach, plane + 0.5 * thickness_m + _CLEAR_M + 0.0008,
                           (c - 0.5 * (columns - 1)) * pitch), color=CELL_BLUE).name)
        self.wing_parts[name] = [part for parts in moving for part in parts]
        if not stows:
            return
        turn = np.cross(d, -n)  # the root folds the wing down along the face
        self.joints.append(ModelJointConfig(f"{name} root", parts=list(self.wing_parts[name]),
                                            origin_b_m=[_tidy(v) for v in at(root, plane)],
                                            axis_b=[_tidy(v) for v in turn], stowed_angle_deg=90.0))
        for j in range(1, panels):
            front = 1.0 if j % 2 else -1.0
            carried = [part for parts in moving[j:] for part in parts]
            self.joints.append(ModelJointConfig(
                f"{name} fold {j}", parts=carried,
                origin_b_m=[_tidy(v) for v in at(root + arm_m + j * (length_m + 0.02) - 0.01,
                                                 plane + front * (0.5 * thickness_m + 0.006))],
                axis_b=[_tidy(v) for v in turn], stowed_angle_deg=-180.0 * front))
        for k, s in ((1, 1.0), (2, -1.0)):
            offset = at(0.0, plane - 0.6 * length_m - arm_m, s * 0.42 * width_m)
            place = [offset[i] for i in _across(side)]
            self.stud(f"{name} hold-down {k}", side, place, 0.03, 0.018, color=SILVER, segments=12)

    def cell_strings(self, name: str, face: str, centre, size, *, cells=(6, 2)) -> list[str]:
        """Strings of cells drawn over a flat surface with its middle at
        ``centre`` [m] facing ``face``: ``size`` along the face's two axes."""
        i, j = _across(face)
        k = "xyz".index(face[1])
        columns, rows = cells
        pitch, reach = size[0] * 0.97 / columns, size[1] * 0.97 / rows
        drawn = []
        for c in range(columns):
            for r in range(rows):
                place, dims = np.array(centre, dtype=float), [0.0016] * 3
                place[i] += (c - 0.5 * (columns - 1)) * pitch
                place[j] += (r - 0.5 * (rows - 1)) * reach
                place += (_CLEAR_M + 0.0008) * np.asarray(axis(face))
                dims[i], dims[j] = pitch - 0.005, reach - 0.006
                dims[k] = 0.0016
                number = f"{c + 1}" + ("abcdefgh"[r] if rows > 1 else "")
                drawn.append(self.box(f"{name} cells {number}", dims, place, color=CELL_BLUE).name)
        return drawn

    def effector_wing(self, array) -> None:
        """The wing of a solar array that is an effector of its own
        (``solar_arrays``): one panel of the array's span and width from its
        hinge, named as the array, with its hinge fittings on the bus, or on
        its solar array drive when it has one (:meth:`_array_drive`). The
        panel's mass is the effector's, so it does not count here."""
        self.group("solar array", "power")
        d, n = (np.asarray(v, dtype=float) for v in (array.deploy_direction_b, array.normal_b))
        side, normal = (("+" if v.sum() > 0.0 else "-") + "xyz"[int(np.argmax(np.abs(v)))] for v in (d, n))
        hinge = np.asarray(array.hinge_position_b, dtype=float)
        w = np.abs(np.cross(d, n))
        centre = hinge + 0.5 * array.span_m * d
        self.add(array.name, "panel", {"width": array.width_m, "length": array.span_m, "thickness": 0.025}, centre,
                 rotation=_PANEL_ROTATIONS[(normal, side[1])], color=CARBON, mass_kg=array.mass_kg, counts=False,
                 surface=True)
        self.array_optics(array.name)
        moving = [array.name]
        across = [abs(d[i]) * array.span_m * 0.94 + w[i] * array.width_m for i in _across(normal)]
        along_first = across[0] > across[1]
        moving += self.cell_strings(array.name, normal, centre + 0.03 * array.span_m * d + 0.0125 * n, across,
                                    cells=(6, 5) if along_first else (5, 6))
        for k in (1, 2):  # the lines the wing folds along, on its back
            at = hinge + k / 3.0 * array.span_m * d - 0.0145 * n
            moving.append(self.rod(f"{array.name} fold line {k}", 0.018, 0.9 * array.width_m, at, w, color=SILVER,
                                   segments=12, counts=False).name)
        self.wing_parts[array.name] = moving
        if array.has_drive:
            self._array_drive(array.name, array.drive, array.mass_kg, array.width_m, side, hinge, (d, n, w))
            return
        for k, s in ((1, 1.0), (2, -1.0)):
            self.box(f"{array.name} hinge fitting {k}", np.abs(d) * 0.05 + np.abs(n) * 0.06 + w * 0.05,
                     hinge + 0.033 * d + s * 0.32 * array.width_m * w - 0.045 * n, color=SILVER, mass_kg=0.4)

    def _array_drive(self, name: str, drive: str, wing_kg: float, width_m: float, side: str, hinge, axes) -> None:
        """The solar array drive mechanism of the wing ``name`` on bus face
        ``side``, between the face and the wing's root at ``hinge``
        (decision SM-11). It stands outside, so that it is seen and the bus
        keeps its room. One axis: a drive with a slip ring on a stand of
        four legs, and a yoke; for a wing of at most
        :data:`SMALL_DRIVE_WING_KG` a small drive on the face, and a yoke
        (decision SM-12). Two axes: a small drive on the face turns a boom,
        and a second one at the end of the boom tips the wing. The sizes and
        the masses of the drives follow :data:`PUBLISHED`; how a drive's
        mass splits over its parts, the stand, the yoke and the boom are
        estimates. All of it counts toward the hub."""
        self.group("solar array", "power")
        d, n, w = axes
        face = self.half(side)
        foot_at = np.asarray(hinge, dtype=float) - float(hinge @ d) * d  # [m] the drive's axis on the face

        def at(out: float, up: float = 0.0, along: float = 0.0) -> np.ndarray:
            return foot_at + (face + out) * d + up * n + along * w

        def drum(label: str, diameter_m: float, start: float, end: float, color, mass_kg: float) -> str:
            return self.rod(f"{name} {label}", diameter_m, end - start, at(0.5 * (start + end)), d, color=color,
                            mass_kg=mass_kg, segments=32).name

        def yoke(start: float, spread: float, diameter_m: float, arm_kg: float, line_kg: float) -> list[str]:
            """Two arms from the drive's plate to the hinge line at the wing's root, and that line."""
            arms = [self.strut(f"{name} yoke {k}", at(start, 0.0, s * spread), at(root - 0.012, 0.0, s * 0.38 * width_m),
                               diameter_m, mass_kg=arm_kg).name for k, s in ((1, 1.0), (2, -1.0))]
            return [*arms, self.rod(f"{name} hinge line", 0.018, 0.86 * width_m, at(root - 0.012), w, color=SILVER,
                                    mass_kg=line_kg, segments=12).name]

        root = float(hinge @ d) - face  # [m] from the face to the wing's root
        if drive == "sun_tracking_two_axis":
            turning = self._two_axis_drive(name, width_m, root, at, drum, axes)
        elif wing_kg <= SMALL_DRIVE_WING_KG:
            turning = [*self._small_drive(drum), drum("yoke plate", 0.092, 0.115, 0.122, SILVER, 0.08),
                       *yoke(0.122, 0.028, 0.020, 0.10, 0.10)]
        else:
            for k, (up, along) in enumerate(((1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0)), start=1):
                foot, head = 0.095, 0.047  # [m] from the axis, along each edge of the face
                self.strut(f"{name} drive stand leg {k}", at(0.008, up * foot, along * foot),
                           at(0.158, up * head, along * head), 0.014, color=SILVER, mass_kg=0.1)
            drum("drive stand ring", 0.160, 0.1545, 0.1615, SILVER, 0.2)
            drum("drive slip ring", 0.085, 0.010, 0.0825, ALODINE, 1.0)
            drum("drive housing", 0.116, 0.0825, 0.1545, ANODISED, 2.0)
            drum("drive flange", 0.144, 0.1625, 0.1725, SILVER, 0.3)
            drum("drive bearing", 0.104, 0.1725, 0.192, DARK, 0.4)
            turning = [drum("drive shaft", 0.092, 0.192, 0.212, TITANIUM, 0.3),
                       drum("yoke plate", 0.110, 0.212, 0.220, SILVER, 0.1), *yoke(0.220, 0.035, 0.024, 0.3, 0.2)]
        self.drive_parts[name] = turning
        self.drive_axes[name] = (np.asarray(hinge, dtype=float), d, n)

    def _small_drive(self, drum) -> list[str]:
        """A small satellite's drive on the face (:data:`PUBLISHED`); returns its shaft, which turns."""
        drum("drive base", 0.150, 0.008, 0.016, SILVER, 0.2)
        drum("drive housing", 0.1143, 0.016, 0.0947, ANODISED, 1.2)
        drum("drive bearing", 0.090, 0.0947, 0.100, DARK, 0.06)
        return [drum("drive shaft", 0.070, 0.100, 0.115, TITANIUM, 0.1)]

    def _two_axis_drive(self, name: str, width_m: float, root: float, at, drum, axes) -> list[str]:
        """:meth:`_array_drive` with two axes; the parts its first axis
        turns and its second does not. The second axis is the wing's
        root, so its drive sits in the root's edge."""
        d, n, w = axes
        turning = [*self._small_drive(drum),
                   drum("boom", 0.050, 0.115, root - 0.066, CARBON, 0.3),
                   drum("boom head", 0.092, root - 0.066, root - 0.055, SILVER, 0.1)]
        turning.append(self.rod(f"{name} elevation drive", 0.1143, 0.0787, at(root), w, color=ANODISED, mass_kg=1.26,
                                segments=32).name)
        tipping = []
        for k, s in ((1, 1.0), (2, -1.0)):
            tipping.append(self.rod(f"{name} elevation shaft {k}", 0.060, 0.014, at(root, 0.0, s * 0.0464), w,
                                    color=TITANIUM, mass_kg=0.05, segments=32).name)
            tipping.append(self.box(f"{name} elevation arm {k}", 0.13 * np.abs(d) + 0.05 * np.abs(n) + 0.012 * w,
                                    at(root + 0.045, 0.0, s * 0.0594), color=SILVER, mass_kg=0.1).name)
            reach = 0.48 * width_m - 0.066  # [m] from the arm to the wing's edge
            tipping.append(self.box(f"{name} root beam {k}", 0.03 * np.abs(d) + 0.036 * np.abs(n) + reach * w,
                                    at(root + 0.005, 0.0, s * (0.066 + 0.5 * reach)), color=CARBON,
                                    mass_kg=0.1).name)
        self.wing_parts[name] += tipping
        return turning

    def body_panel(self, face: str, size, offset=(0.0, 0.0), *, cells=(6, 2), name: str | None = None) -> None:
        """Solar cells on a carbon panel fixed flat to bus face ``face``."""
        name = name or f"body array {face}"
        self.group("solar array", "power")
        self.plate(name, face, size, offset, 0.0062, 0.012, color=CARBON,
                   mass_kg=round(3.6 * size[0] * size[1], 2))
        self.cell_strings(name, face, self.on_face(face, offset, 0.0182), size, cells=cells)

    def power_and_data(self, *, batteries: int = 2, large: bool = False, pcdu_kg: float = 4.0, x_band: bool = False,
                       bays: str = "tb", gnss: bool = True) -> None:
        """The power and data units: batteries of 275 Wh, or 825 Wh if
        ``large``, the PCDU, the computer, the GNSS receiver and the radio
        (:data:`PUBLISHED`; the radio with its diplexer and cables is an
        estimate)."""
        self.group("power and data", "power")
        self.unit("PCDU", (0.249, 0.147, 0.123), pcdu_kg, bays=bays)
        self.group("battery", "power")
        for k in range(batteries):
            size, mass = ((0.342, 0.147, 0.086), 6.0) if large else ((0.144, 0.147, 0.086), 2.0)
            self.unit(f"battery {k + 1}", size, mass, bays=bays, color=AMBER)
        self.group("power and data", "OBC")
        self.unit("OBC", (0.205, 0.180, 0.050), 2.0, bays=bays, color=ALODINE)
        if gnss:
            self.unit("GNSS receiver", (0.10, 0.08, 0.03), 0.25, bays=bays)
        self.group("power and data", "comms")
        self.unit("S-band transceiver", (0.16, 0.095, 0.06), 1.45, bays=bays)
        if x_band:
            self.unit("X-band transmitter", (0.20, 0.16, 0.08), 3.0, bays=bays)  # estimate

    # -- attitude control --------------------------------------------------------------
    def attitude_units(self, wheel_axes, *, wheels: str = "medium", rods: int = 3) -> None:
        """The wheels on their spin axes, three torque rods and the
        electronics of the star tracker and the gyro."""
        self.group("attitude control", "ADCS")
        for number, spin in enumerate(wheel_axes, start=1):
            size, mass = _WHEELS[wheels]
            self.unit(f"reaction wheel {number}", size, mass, wheel_axis=spin, bays="tb")
        length, mass = {"small": (0.18, 0.3), "medium": (0.25, 0.5), "large": (0.45, 1.0)}[wheels]  # [m], [kg] 15 A*m^2
        # is published; 5 and 30 A*m^2, the small and the large ones, are estimates
        shapes = ((length, 0.035, 0.035), (0.035, length, 0.035), (0.035, 0.035, length))
        for label, size in list(zip("xyz", shapes, strict=True))[:rods]:
            self._units.append({"name": f"torque rod {label}", "size": size, "mass": mass, "bays": "tmb",
                                "color": COPPER, "axis": None, "group": self._group, "subsystem": self._subsystem})
        self.unit("IMU", (0.10, 0.10, 0.09), 0.8, color=ALODINE, bays="tb")
        self.unit("star tracker electronics", (0.10, 0.10, 0.04), 0.45, bays="tb")

    def attitude_rod(self, name: str, direction) -> None:
        """One more torque rod, along any ``direction``."""
        self.group("attitude control", "ADCS")
        self.unit(name, (0.035, 0.25), 0.5, wheel_axis=direction)

    def tracker(self, face: str, offset, boresight, *, name: str = "star tracker") -> None:
        """A star tracker head and its baffle on a bracket on ``face``."""
        self.group("attitude control", "ADCS")
        out, look = np.asarray(axis(face)), np.asarray(_unit(boresight))
        base = np.asarray(self.on_face(face, offset, 0.0065))
        self.plate(f"{name} bracket", face, (0.10, 0.10), offset, 0.0065, 0.045, color=SILVER, mass_kg=0.195)
        head = base + 0.050 * out + 0.045 * look
        self.rod(name, 0.092, 0.068, head, look, color=ANODISED, mass_kg=0.313)
        self.rod(f"{name} baffle", 0.105, 0.06, head + 0.064 * look, look, color=DARK, mass_kg=0.08)
        self.rod(f"{name} baffle mouth", 0.125, 0.105, head + 0.146 * look, look, color=DARK, mass_kg=0.162)
        self.rod(f"{name} aperture", 0.113, 0.002, head + 0.199 * look, look, color=BLACK)

    def sun_sensors(self, places) -> None:
        """Coarse sun sensors, 50 g each: (name, face, offset [m]) or
        (name, face, offset, normal) for one on a wedge."""
        self.group("attitude control", "ADCS")
        for name, face, offset, *normal in places:
            look = np.asarray(_unit(normal[0] if normal else axis(face)))
            base = np.asarray(self.on_face(face, offset, 0.0065))
            lift = 0.012 if normal else 0.0
            foot = base + lift * np.asarray(axis(face))
            self.rod(f"{name} base", 0.034, 0.010, foot + 0.005 * look, look, color=SILVER, segments=16)
            self.rod(name, 0.022, 0.008, foot + 0.014 * look, look, color=CELL_BLUE, mass_kg=0.05, segments=16)

    def magnetometer(self, face: str, offset, fold_axis, *, boom_m: float = 0.5) -> None:
        """The magnetometer on a boom off ``face``: 0.2 kg in all (0.085 to
        0.33 kg are published). It folds about ``fold_axis`` for launch."""
        self.group("attitude control", "ADCS")
        foot, out = np.asarray(self.on_face(face, offset)), np.asarray(axis(face))
        self.rod("magnetometer boom root", 0.034, 0.03, foot + 0.0215 * out, out, color=SILVER, segments=16)
        self.rod("magnetometer boom", 0.016, boom_m, foot + (0.0365 + 0.5 * boom_m) * out, out, color=CARBON,
                 mass_kg=0.08, segments=12)
        size = [0.05] * 3
        size["xyz".index(face[1])] = 0.07
        self.box("magnetometer", size, foot + (0.0715 + boom_m) * out, color=ALODINE, mass_kg=0.12)
        self.joints.append(ModelJointConfig("magnetometer boom", parts=["magnetometer boom", "magnetometer"],
                                            origin_b_m=[_tidy(v) for v in foot + 0.055 * out],
                                            axis_b=[float(v) for v in fold_axis], stowed_angle_deg=90.0))

    # -- antennas and fittings ------------------------------------------------------------
    def s_band_patch(self, face: str, offset, *, name: str = "S-band patch") -> None:
        self.group("power and data", "comms")
        self.plate(f"{name} ground plane", face, (0.13, 0.13), offset, 0.0065, 0.004, color=SILVER)
        self.stud(name, face, offset, 0.080, 0.006, lift_m=0.0105, color=WHITE, mass_kg=0.05)

    def gnss_antenna(self, face: str, offset, *, name: str = "GNSS antenna") -> None:
        self.group("power and data", "OBC")
        self.stud(name, face, offset, 0.075, 0.018, color=WHITE, mass_kg=0.05)

    def connectors(self, face: str, offset) -> None:
        """The umbilical to the launcher and the test connector."""
        self.group("power and data", "comms")
        a, b = offset
        for k, shift in ((1, -0.04), (2, 0.04)):
            self.plate(f"skin connector {k}", face, (0.05, 0.11), (a + shift, b), 0.0065, 0.012, color=SILVER)
            self.plate(f"skin connector {k} pins", face, (0.028, 0.085), (a + shift, b), 0.0185, 0.003, color=BLACK)

    def rod_antenna(self, name: str, face: str, offset, length_m: float, direction=None) -> None:
        """A spring-steel rod antenna on its base."""
        out = np.asarray(axis(face))
        look = np.asarray(_unit(out if direction is None else direction))
        base = np.asarray(self.on_face(face, offset, 0.0065))
        self.stud(f"{name} base", face, offset, 0.04, 0.022, color=WHITE, mass_kg=0.05, segments=16)
        self.rod(name, 0.008, length_m, base + 0.024 * out + 0.5 * length_m * look, look, color=SILVER, mass_kg=0.05,
                 segments=8)

    def reflector(self, name: str, vertex, look, diameter_m: float, *, mass_kg: float, focal_ratio: float = 0.40,
                  petals: int = 12, rings: int = 2, feed: bool = True, color=WHITE, feed_kg: float = 0.0) -> None:
        """A parabolic dish of flat petals with its vertex at ``vertex`` [m],
        looking along ``look``, with the feed on three struts if ``feed``.
        A hidden cone of the dish's size holds its mass and is its surface
        for drag and solar pressure: the petals are drawn only."""
        z = np.asarray(_unit(look))
        helper = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        x = np.asarray(_unit(np.cross(helper, z)))
        y = np.cross(z, x)
        focus = focal_ratio * diameter_m  # [m]
        vertex = np.asarray(vertex, dtype=float)
        edges = np.linspace(0.12, 1.0, rings + 1) * 0.5 * diameter_m  # [m]
        for ring in range(rings):
            r0, r1 = edges[ring], edges[ring + 1]
            z0, z1 = r0 * r0 / (4.0 * focus), r1 * r1 / (4.0 * focus)
            slope = math.hypot(r1 - r0, z1 - z0)
            for k in range(petals):
                angle = 2.0 * math.pi * k / petals
                radial = math.cos(angle) * x + math.sin(angle) * y
                along = ((r1 - r0) * radial + (z1 - z0) * z) / slope
                face = np.cross(np.cos(angle) * y - np.sin(angle) * x, along)  # square to the petal
                centre = vertex + 0.5 * (r0 + r1) * radial + 0.5 * (z0 + z1) * z
                self.add(f"{name} petal {ring * petals + k + 1}", "box",
                         {"x": slope + 0.002, "y": 2.0 * r1 * math.tan(math.pi / petals), "z": 0.004}, centre,
                         rotation=frame_rotation(along, face if face @ z > 0.0 else -face), color=color)
        depth = (0.5 * diameter_m) ** 2 / (4.0 * focus)  # [m]
        shell = self.add(name, "cone", {"base_diameter": diameter_m, "height": depth}, vertex + 0.5 * depth * z,
                         direction=-z, color=color, mass_kg=mass_kg, surface=True, distribution="shell",
                         segments=12)
        shell.visible = False
        self.rod(f"{name} hub", 0.13 * diameter_m, 0.03, vertex, z, color=ANODISED, segments=20)
        if feed:
            tip = vertex + focus * z
            self.rod(f"{name} feed", 0.055 * diameter_m + 0.02, 0.10, tip, z, color=ANODISED, mass_kg=feed_kg,
                     segments=20)
            for k in range(3):
                angle = math.radians(120.0 * k + 90.0)
                radial = math.cos(angle) * x + math.sin(angle) * y
                r = 0.42 * diameter_m
                self.strut(f"{name} feed strut {k + 1}", vertex + r * radial + r * r / (4.0 * focus) * z,
                           tip + 0.02 * radial, 0.010)

    # -- propulsion ------------------------------------------------------------------------
    def thruster_1n(self, name: str, position, thrust_direction) -> None:
        """A 1 N thruster at ``position`` [m], its exhaust opposite
        ``thrust_direction``: the nozzle, the chamber and the valve, 0.29 kg."""
        self.group("propulsion", "propulsion")
        exhaust = -np.asarray(_unit(thrust_direction))
        base = np.asarray(position, dtype=float)
        self.rod(f"{name} flange", 0.052, 0.008, base + 0.0105 * exhaust, exhaust, color=SILVER, segments=16)
        self.rod(f"{name} chamber", 0.020, 0.040, base + 0.0345 * exhaust, exhaust, color=TITANIUM, mass_kg=0.29,
                 segments=16)
        self.add(name, "cone", {"base_diameter": 0.030, "height": 0.055}, base + 0.062 * exhaust, direction=-exhaust,
                 color=TITANIUM, segments=16)

    def main_engine(self, face: str) -> None:
        """A 400 N engine in the middle of ``face``: the nozzle and the
        chamber outside on a heat shield, 3.6 kg."""
        self.group("propulsion", "propulsion")
        out, base = np.asarray(axis(face)), np.asarray(self.on_face(face))
        self.stud("main engine heat shield", face, (0.0, 0.0), 0.30, 0.004, lift_m=0.036, color=SILVER, segments=32)
        self.rod("main engine chamber", 0.075, 0.13, base + 0.105 * out, out, color=TITANIUM, mass_kg=2.4)
        self.add("main engine", "cone", {"base_diameter": 0.244, "height": 0.30}, base + 0.27 * out, direction=-out,
                 color=TITANIUM, segments=32)
        self.rod("main engine nozzle exit", 0.225, 0.002, base + 0.4215 * out, out, color=BLACK, segments=32)
        self.rod("main engine valves", 0.10, 0.06, base - 0.09 * out, out, color=ANODISED, mass_kg=1.2)
        self.reserve(base - 0.09 * out, (0.12, 0.12, 0.12))

    def tank(self, diameter_m: float, position=(0.0, 0.0, 0.0), *, name: str = "propellant tank",
             mass_kg: float | None = None) -> None:
        """A spherical propellant tank inside the bus with its mounting
        ring: its dry mass (:func:`tank_mass`), without propellant."""
        self.group("propulsion", "propulsion")
        self.add(name, "sphere", {"diameter": diameter_m}, position, color=TITANIUM, segments=24,
                 mass_kg=tank_mass(diameter_m) if mass_kg is None else mass_kg, distribution="shell")
        self.rod(f"{name} ring", diameter_m + 0.03, 0.02, position, (0.0, 0.0, 1.0), color=SILVER, mass_kg=1.0,
                 segments=32)  # estimate
        self.reserve(position, (diameter_m + 0.03,) * 3)

    def feed_system(self, mass_kg: float = 3.0) -> None:
        """Valves, filter, pressure sensor and pipes on one plate (estimate)."""
        self.group("propulsion", "propulsion")
        self.unit("propellant feed plate", (0.22, 0.16, 0.08), mass_kg, color=SILVER, bays="tmb")

    def electric_thruster(self, face: str, offset, *, name: str = "electric thruster", mass_kg: float = 2.6,
                          diameter_m: float = 0.11) -> None:
        """A Hall thruster and its cathode on ``face``: the discharge
        channel is the dark ring."""
        self.group("propulsion", "propulsion")
        out = np.asarray(axis(face))
        base = np.asarray(self.on_face(face, offset, 0.0065))
        self.plate(f"{name} bracket", face, (1.4 * diameter_m, 1.4 * diameter_m), offset, 0.0065, 0.012, color=SILVER)
        self.rod(name, diameter_m, 0.07, base + 0.047 * out, out, color=ANODISED, mass_kg=mass_kg)
        self.rod(f"{name} channel", 0.72 * diameter_m, 0.002, base + 0.0835 * out, out, color=BLACK)
        self.rod(f"{name} pole", 0.40 * diameter_m, 0.004, base + 0.0845 * out, out, color=TITANIUM)
        aside = np.zeros(3)
        aside[_across(face)[0]] = 0.5 * diameter_m + 0.018
        self.rod(f"{name} cathode", 0.022, 0.06, base + aside + 0.045 * out, out, color=TITANIUM, mass_kg=0.2,
                 segments=12)


__all__ = ["FINISHES", "PUBLISHED", "Satellite", "frame_rotation", "tank_mass"]
