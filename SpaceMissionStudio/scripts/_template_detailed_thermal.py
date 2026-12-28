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

"""Template 48's spacecraft: a 150 kg Earth-observation microsatellite
with a detailed thermal model (39 nodes), built from its 3D model.

``scripts/_generate_templates.py`` calls :func:`model` and :func:`thermal`.
Everything here uses the thermal model as it is (no solver change): the
detail comes from the model itself.

The layout, in the body frame of nadir pointing (hillPoint: +x zenith,
-x nadir, +-y along the track, +z the orbit normal, which faces away from
the Sun at this template's beta of about -17 deg):

- the bus (0.8 x 0.8 x 1.0 m) is six honeycomb panels, a node each, under
  MLI, and the primary structure (frame, shelf, harness, brackets) inside;
- two white-painted radiators: +z (anti-Sun) for the avionics, -y for the
  payload electronics; the battery's two strings sit on isolators inside,
  a thermostatic heater on each;
- an array on the Sun side (-z), on a solar array drive that turns it
  about the orbit normal after the Sun (decision SM-12): the array and
  the drive are a node each;
- the telescope on the nadir face: its tube under MLI, its aperture, a
  primary and a secondary mirror, the focal plane behind it on a copper
  strap to the payload radiator;
- every unit a node of its own: power, computer, memory, transmitters,
  four wheels, three magnetorquers, GNSS, IMU, star tracker, the
  hydrazine tank, its lines and the thruster;
- conductors from the geometry and sourced coefficients (filled or bare
  bolted joints, NIST aluminium conductivity), heat pipes, an estimate of
  the radiation inside the bus (grey-body, area-weighted view factors),
  two thermostatic battery heaters, five constant control heaters (the
  mirror, focal plane, tank, lines and thruster valve: proportional
  heaters held at their mean power, so they don't cycle), five cases
  with begin- and end-of-life coatings, and a Monte Carlo of the hot
  end-of-life case.
"""

from __future__ import annotations

import math

import numpy as np

from spacemissionstudio.model3d.kit import ALODINE, ANODISED, CARBON, COPPER, TITANIUM, Satellite
from spacemissionstudio.model3d.payloads import MIRROR, telescope_front
from spacemissionstudio.model3d.satellites import six_sun_sensors
from spacemissionstudio.model3d.stock import BUS_OPTICS, DARK, SILVER, WHITE, axis
from spacemissionstudio.schema.thermal import (
    ThermalCaseConfig,
    ThermalConductorConfig,
    ThermalConfig,
    ThermalDispersionConfig,
    ThermalMeshConfig,
    ThermalDissipationConfig,
    ThermalFaceConfig,
    ThermalHeaterConfig,
    ThermalHeatPipeConfig,
    ThermalMonteCarloConfig,
    ThermalNodeConfig,
    ThermalRadiativeLinkConfig,
    ThermalSolverConfig,
)
from spacemissionstudio.thermal import library

BUS_SIZE_M = (0.8, 0.8, 1.0)  # [m] the Microsatellite (150 kg) preset's box
PANEL_INSET_M = 0.025  # [m] a unit's mounting face sits this far inside the bus face (panel and insert)
FACES = ("+x", "-x", "+y", "-y", "+z", "-z")

# NIST TRC Cryogenic Material Properties, "6061-T6 Aluminum (UNS A96061)" (trc.nist.gov/cryogenics), the
# log-polynomial fits of the specific heat (5 % to the data) and of the conductivity (0.5 %), both valid
# 4-300 K, evaluated at these temperatures; the solver holds the last row above 25 degC.
AL6061_SPECIFIC_HEAT = [[-150.0, 608.4], [-100.0, 780.3], [-50.0, 867.5], [0.0, 918.0], [25.0, 950.8]]  # [degC, J/(kg*K)]
AL6061_CONDUCTIVITY_W_M_K = 151.3  # [W/(m*K)] the same source's conductivity fit at 0 degC
COPPER_CONDUCTIVITY_W_M_K = 390.0  # [W/(m*K)] OFHC copper near room temperature
HYDRAZINE_SPECIFIC_HEAT_J_KG_K = 3080.0  # [J/(kg*K)] liquid hydrazine at 25 degC
TITANIUM_SPECIFIC_HEAT_J_KG_K = 526.3  # [J/(kg*K)] Ti-6Al-4V (the library's DAS value)
LI_ION_SPECIFIC_HEAT_J_KG_K = 1000.0  # [J/(kg*K)] typical of Li-ion cells and their housing (0.9 to 1.1 k)

FILLED = library.FILLED_JOINT_W_M2_K  # [W/(m^2*K)] NuSil 2946 filled joint (T-26 source)
BARE = library.BARE_JOINT_W_M2_K  # [W/(m^2*K)] bare bolted joint (T-26)
INSIDE_EMISSIVITY = 0.88  # [-] black anodise inside the bus, on the panels and the units (Henninger)
MLI_E_STAR = 0.02  # [-] blankets of about 15 layers with their seams and cut-outs
STANDBY = "standby"

# Panels: (node, face, honeycomb panel mass [kg] with inserts and facesheets).
ARRAY_PART = "solar array wing"  # the thermal model's name of the solar array "wing"
MESH_ELEMENT_M = 0.2  # [m] the meshed nodes' element size (TM-07)
PANEL_FACE_SHEETS_M = 0.0008  # [m] two 0.4 mm aluminium face sheets: a honeycomb panel's in-plane conductor
PANELS = (("panel +x", "+x", 3.5), ("panel -x", "-x", 3.5), ("panel +y", "+y", 3.5),
          ("panel -y", "-y", 3.5), ("panel +z", "+z", 2.8), ("panel -z", "-z", 2.8))


class Unit:
    """An internal unit: a box on a panel (or on the primary structure),
    its mass, material, joint, standby dissipation and limits."""

    def __init__(self, name, mount, dims, offset, mass_kg, *, power_w=0.0, joint="filled",
                 material="aluminium_6061_t6", subsystem="electronics", operating=(-20.0, 50.0),
                 survival=(-40.0, 70.0), shape="box", position=None, emissivity=INSIDE_EMISSIVITY):
        self.name, self.mount, self.dims, self.offset = name, mount, dims, offset
        self.emissivity = emissivity
        self.mass_kg, self.power_w, self.joint = mass_kg, power_w, joint
        self.material, self.subsystem = material, subsystem
        self.operating, self.survival = list(operating), list(survival)
        self.shape, self.position = shape, position

    def centre(self) -> list[float]:
        """Its centre [m]: flush inside its panel, or ``position``."""
        if self.position is not None:
            return list(self.position)
        k = "xyz".index(self.mount[1])
        sign = 1.0 if self.mount[0] == "+" else -1.0
        others = [i for i in range(3) if i != k]
        point = [0.0, 0.0, 0.0]
        point[others[0]], point[others[1]] = self.offset
        point[k] = sign * (0.5 * BUS_SIZE_M[k] - PANEL_INSET_M - 0.5 * self.dims[k])
        return [round(v, 4) for v in point]

    def mounting_area_m2(self) -> float:
        """The face it is bolted with: the one facing its panel."""
        if self.shape != "box" or self.mount == "structure":
            return min(self.dims[0] * self.dims[1], self.dims[1] * self.dims[2], self.dims[0] * self.dims[2])
        k = "xyz".index(self.mount[1])
        a, b = (self.dims[i] for i in range(3) if i != k)
        return a * b

    def radiating_area_m2(self) -> float:
        """Its outer area less the mounting face [m^2]."""
        if self.shape == "sphere":
            return math.pi * self.dims[0] ** 2
        x, y, z = self.dims
        return 2.0 * (x * y + y * z + x * z) - self.mounting_area_m2()


# Standby dissipations [W]; the operational and safe-mode cases change them (CASES).
UNITS = (
    # The avionics on the anti-Sun +z panel, under the main radiator.
    Unit("PCDU", "+z", (0.24, 0.20, 0.12), (0.15, 0.15), 6.0, power_w=12.0),
    Unit("OBC", "+z", (0.18, 0.16, 0.08), (-0.15, 0.15), 2.5, power_w=8.0),
    Unit("X-band transmitter", "+z", (0.18, 0.14, 0.06), (0.15, -0.15), 2.0, power_w=0.0, subsystem="comms"),
    Unit("mass memory", "+z", (0.16, 0.14, 0.08), (-0.15, -0.15), 2.0, power_w=6.0),
    # The battery's two strings on isolators on the +y panel, kept warm by the bus and their heaters.
    Unit("battery string 1", "+y", (0.25, 0.12, 0.18), (0.12, 0.2), 4.5, power_w=1.5, material="", joint="isolators",
         subsystem="battery", operating=(0.0, 30.0), survival=(-10.0, 45.0)),
    Unit("battery string 2", "+y", (0.25, 0.12, 0.18), (0.12, -0.1), 4.5, power_w=1.5, material="", joint="isolators",
         subsystem="battery", operating=(0.0, 30.0), survival=(-10.0, 45.0)),
    Unit("magnetorquer x", "+y", (0.30, 0.03, 0.03), (-0.2, 0.3), 0.5, power_w=0.5, joint="bare",
         subsystem="ADCS", operating=(-40.0, 70.0), survival=(-50.0, 80.0)),
    # The payload electronics and the radios on the -y panel, under the payload radiator.
    Unit("payload electronics", "-y", (0.25, 0.10, 0.20), (-0.15, -0.2), 5.0, power_w=10.0, subsystem="payload"),
    Unit("S-band transceiver", "-y", (0.15, 0.06, 0.12), (0.15, -0.25), 1.5, power_w=6.0, subsystem="comms"),
    Unit("GNSS receiver", "-y", (0.12, 0.04, 0.10), (0.15, 0.1), 0.8, power_w=2.5, subsystem="ADCS",
         operating=(-20.0, 60.0)),
    Unit("magnetorquer z", "-y", (0.03, 0.03, 0.30), (-0.2, 0.15), 0.5, power_w=0.5, joint="bare",
         subsystem="ADCS", operating=(-40.0, 70.0), survival=(-50.0, 80.0)),
    # The zenith panel: the IMU and a magnetorquer.
    Unit("IMU", "+x", (0.10, 0.12, 0.12), (0.2, -0.2), 1.0, power_w=4.0, subsystem="ADCS",
         operating=(-20.0, 60.0)),
    Unit("magnetorquer y", "+x", (0.03, 0.30, 0.03), (-0.1, 0.25), 0.5, power_w=0.5, joint="bare",
         subsystem="ADCS", operating=(-40.0, 70.0), survival=(-50.0, 80.0)),
    # The focal plane behind the telescope, on flexures (its heat leaves by its copper strap).
    Unit("focal plane", "-x", (0.12, 0.12, 0.12), (0.1, -0.15), 1.5, power_w=2.0, joint="flexure",
         subsystem="payload", operating=(5.0, 35.0), survival=(-30.0, 50.0)),
    # Four wheels in a pyramid and the hydrazine tank, on the primary structure (the central shelf).
    *[Unit(f"reaction wheel {n}", "structure", (0.12, 0.12, 0.08), None, 1.6, power_w=3.0, joint="bare",
           subsystem="ADCS", operating=(-20.0, 60.0), survival=(-30.0, 70.0), position=(x, y, 0.15))
      for n, (x, y) in enumerate(((0.13, 0.12), (-0.13, 0.12), (-0.13, -0.12), (0.13, -0.12)), start=1)],
    Unit("propellant tank", "structure", (0.30, 0.30, 0.30), None, 8.0, joint="tabs", material="",
         subsystem="propulsion", operating=(5.0, 40.0), survival=(3.0, 50.0), shape="sphere",
         position=(0.0, 0.0, -0.25), emissivity=0.03),  # wrapped in MLI
)

# What the operational and safe-mode cases dissipate [W] where it differs from standby: the orbit
# averages of a busy imaging orbit (two images, a 10 min X-band pass) and of safe mode (payload off).
# (name, node, mean power [W]) of the heaters under software control, in standby.
CONTROL_HEATERS = (("primary mirror trim heater", "primary mirror", 1.2),
                   ("focal plane control heater", "focal plane", 9.0),
                   ("tank heater", "propellant tank", 2.0),
                   ("lines heater", "propellant lines", 1.3),
                   ("thruster valve heater", "thruster", 1.0))
BATTERY_HEATER_W = 5.0  # [W] each string
OPERATIONAL_W = {"PCDU": 15.0, "mass memory": 10.0, "X-band transmitter": 12.0, "payload electronics": 22.0,
                 "focal plane control heater": 0.0,
                 "focal plane": 6.0}
SAFE_MODE_W = {"PCDU": 9.0, "mass memory": 2.0, "payload electronics": 0.0, "focal plane": 0.0,
               "focal plane control heater": 0.0,
               **{f"reaction wheel {n}": 1.5 for n in range(1, 5)}}
# End of life: the white paints after their UV exposure and the MLI outer layer aged (Henninger's own
# aged values, the library's "uv" entries).
END_OF_LIFE = {
    "radiator +z": "white_paint_a276_uv_1036esh",
    "radiator -y": "white_paint_a276_uv_1036esh",
}
MLI_COATING, MLI_COATING_AGED = "kapton_al_siox_1mil", "kapton_al_siox_1mil_uv_2400esh"
# (face, fraction of the face's two edges, coating): 0.095 and 0.225 m^2, sized for the hot end-of-life case.
RADIATORS = (("+z", 0.385, "white_paint_a276"), ("-y", 0.530, "white_paint_a276"))

RADIATOR_MASS_KG = 0.8  # [kg] each: its facesheet and paint
SHELF_Z_M = 0.10  # [m] the shelf the wheels stand on

TELESCOPE_OFFSET = (0.1, -0.15)  # [m] (y, z) on the nadir face
TELESCOPE_DIAMETER_M, TELESCOPE_LENGTH_M = 0.22, 0.35  # [m]


def _flush_panel(m: Satellite, name: str, face: str, fraction: float) -> None:
    """A radiator over ``fraction`` of bus face ``face``'s two edges, lying
    flat on the face (so the thermal model counts its outer side only; the
    kit's radiators stand 6 mm off, over the blankets)."""
    k = "xyz".index(face[1])
    others = [i for i in range(3) if i != k]
    a, b = (fraction * BUS_SIZE_M[i] for i in others)
    thickness = 0.008  # [m]
    part = m.add(name, "panel", {"width": a, "length": b, "thickness": thickness},
                 m.on_face(face, standoff_m=0.5 * thickness), direction=axis(face), color=WHITE,
                 mass_kg=RADIATOR_MASS_KG, surface=True)
    if m._local_x_axis(part.rotation_deg) != others[0]:
        part.dimensions_m = {"width": round(b, 6), "length": round(a, 6), "thickness": thickness}


def _frame(m: Satellite) -> None:
    """The primary structure inside the panels: corner posts, the shelf the
    wheels and the tank hang on, its struts, and the separation ring around
    the +z radiator."""
    m.group("structure", "structure")
    x, y, z = BUS_SIZE_M
    corners = [(sx, sy) for sx in (1, -1) for sy in (1, -1)]
    for i, (sx, sy) in enumerate(corners, start=1):
        m.box(f"corner post {i}", (0.022, 0.022, z - 0.05), (sx * (0.5 * x - 0.031), sy * (0.5 * y - 0.031), 0.0),
              color=SILVER, mass_kg=0.5)  # hollow, 2 mm wall, with brackets (estimate)
        m.strut(f"shelf strut {i}", (sx * 0.24, sy * 0.23, SHELF_Z_M), (sx * 0.345, sy * 0.354, SHELF_Z_M), 0.016,
                color=TITANIUM, mass_kg=0.1)
        m.strut(f"tank strut {i}", (sx * 0.10, sy * 0.10, SHELF_Z_M - 0.01), (sx * 0.078, sy * 0.078, -0.155), 0.010,
                color=TITANIUM, mass_kg=0.05)
    m.box("shelf", (0.50, 0.48, 0.02), (0.0, 0.0, SHELF_Z_M), color=SILVER, mass_kg=1.4)  # estimate, with inserts
    m.rod("ring interface plate", 0.50, 0.010, (0.0, 0.0, 0.5 * z - 0.012), (0.0, 0.0, 1.0), color=SILVER, mass_kg=2.0,
          segments=40)  # estimate
    for k in range(24):  # an open ring, so the radiator inside it is seen; 0.77 kg by its length
        angle = math.radians(15.0 * k)
        m.box(f"separation ring {k + 1}", (0.012, 0.0615, 0.025), (0.225 * math.cos(angle), 0.225 * math.sin(angle), 0.519),
              color=ANODISED, mass_kg=0.032, rotation=(0.0, 0.0, 15.0 * k))


def _unit_parts(m: Satellite) -> None:
    """Every unit of :data:`UNITS` at its place."""
    groups = {"battery": "battery", "ADCS": "attitude control", "payload": "payload", "propulsion": "propulsion"}
    colors = {"battery": DARK, "payload": ALODINE, "propulsion": TITANIUM}
    for unit in UNITS:
        m.group(groups.get(unit.subsystem, "power and data"), unit.subsystem)
        color = COPPER if unit.name.startswith("magnetorquer") else colors.get(unit.subsystem, ANODISED)
        if unit.shape == "sphere":
            part = m.add(unit.name, "sphere", {"diameter": unit.dims[0]}, unit.centre(), mass_kg=unit.mass_kg, color=color)
        else:
            part = m.box(unit.name, unit.dims, unit.centre(), mass_kg=unit.mass_kg, color=color)
        part.material = unit.material


def _hub_mass(spacecraft) -> float:
    """The dry mass [kg] without the array, which moves on its own."""
    return spacecraft.dry_mass_kg - sum(array.mass_kg for array in spacecraft.solar_arrays)


def model(spacecraft):
    """The 3D model (module docstring): the kit's satellite around the
    units of :data:`UNITS`, its masses adding up to the spacecraft's dry
    mass without the array and its centre of mass at the bus's middle."""
    from _template_models import array_joints

    m = Satellite(BUS_SIZE_M, _hub_mass(spacecraft), drag_coeff=spacecraft.drag_coeff)
    # The bus is balanced against the array, so the satellite's centre of mass is the body origin.
    m.target_m = -sum(a.mass_kg * (np.asarray(a.hinge_position_b) + 0.5 * a.span_m * np.asarray(a.deploy_direction_b))
                      for a in spacecraft.solar_arrays) / m.dry_mass_kg
    _frame(m)
    m.insulation(radiators=(), openings={("-x", "bottom"): 0.04, ("-y", "middle"): 0.20, ("+z", "top"): 0.08},
                 pipes_on_shelves=False)
    for face, fraction, _coating in RADIATORS:
        _flush_panel(m, f"radiator {face}", face, fraction)
    # The two heat pipes, inside their panels.
    m.strut("X-band heat pipe", (0.15, -0.15, 0.482), (0.02, -0.02, 0.482), 0.010, color=SILVER, mass_kg=0.15)
    m.strut("payload heat pipe", (-0.15, -0.386, -0.20), (0.0, -0.386, -0.02), 0.010, color=SILVER, mass_kg=0.15)
    _unit_parts(m)
    # Three instruments of guests, switched off in every case: mass on the primary structure (estimate).
    m.group("payload", "payload")
    m.box("hosted experiment 1", (0.34, 0.34, 0.13), (0.155, -0.08, 0.288), color=ALODINE, mass_kg=16.0)
    m.box("hosted experiment 2", (0.18, 0.28, 0.14), (0.26, -0.10, -0.39), color=ALODINE, mass_kg=6.0)
    m.box("hosted experiment 3", (0.18, 0.28, 0.14), (-0.13, 0.04, -0.39), color=ALODINE, mass_kg=6.0)
    y, z = TELESCOPE_OFFSET
    half_x = 0.5 * BUS_SIZE_M[0]
    m.rod("telescope", TELESCOPE_DIAMETER_M, TELESCOPE_LENGTH_M, (-half_x - 0.5 * TELESCOPE_LENGTH_M, y, z),
          (-1.0, 0.0, 0.0), color=CARBON, mass_kg=6.0, surface=True, distribution="shell")
    m.rod("telescope collar", TELESCOPE_DIAMETER_M + 0.05, 0.015, (-half_x - 0.0145, y, z), (-1.0, 0.0, 0.0),
          color=SILVER, segments=32)
    m.rod("primary mirror", 0.18, 0.03, (-half_x - 0.03, y, z), (-1.0, 0.0, 0.0), color=MIRROR,
          mass_kg=2.0).material = "zerodur"
    m.rod("secondary mirror", 0.06, 0.02, (-half_x - 0.30, y, z), (-1.0, 0.0, 0.0), color=MIRROR,
          mass_kg=0.2).material = "zerodur"
    aperture = telescope_front(m, "telescope", "-x", (-half_x - TELESCOPE_LENGTH_M, y, z), TELESCOPE_DIAMETER_M,
                               gap_m=0.004)
    aperture.mass_kg = 0.3  # [kg] with its ring
    # On the tube's end, and a face of the model: the mirror sees the cold sky through it.
    aperture.position_b_m = [-half_x - TELESCOPE_LENGTH_M - 0.002, y, z]  # [m]
    aperture.in_surface_model, aperture.drag_coeff = True, m.drag_coeff
    aperture.specular_coeff, aperture.diffuse_coeff = BUS_OPTICS
    for name, size, offset, mass in (("S-band patch", 0.15, (-0.25, 0.3), 0.3),
                                     ("X-band antenna", 0.12, (-0.25, -0.25), 0.4)):  # [m], [kg]
        m.group("power and data", "comms")
        m.plate(name, "-x", (size, size), offset, 0.0, 0.02, color=WHITE, mass_kg=mass).in_surface_model = True
    m.gnss_antenna("+x", (-0.28, 0.30))
    m.connectors("+y", (-0.20, -0.25))
    m.tracker("+x", (0.25, -0.30), (0.7, 0.0, 0.7))
    six_sun_sensors(m)
    m.thruster_1n("thruster", m.on_face("-y", (0.30, 0.42)), (0.0, 1.0, 0.0))
    for array in spacecraft.solar_arrays:
        m.effector_wing(array)
    m.body_panel("+x", (0.50, 0.20), (-0.05, -0.36), cells=(6, 1))
    m.group("harness", "harness")
    share = 0.065 * spacecraft.dry_mass_kg / 5.0  # [kg/m] over the runs' 5 m (6.5 %: an estimate)
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        m.box(f"harness {k}", (0.02, 0.02, 0.65), (sx * 0.369, sy * 0.342, 0.0), color=COPPER, mass_kg=round(0.65 * share, 3))
        size = (0.60, 0.02, 0.02) if k % 2 else (0.02, 0.60, 0.02)
        place = (0.0, sy * 0.365, 0.463) if k % 2 else (sx * 0.365, 0.0, 0.463)
        m.box(f"harness {k + 4}", size, place, color=COPPER, mass_kg=round(0.60 * share, 3))
    for part in m.parts:
        if part.name in ("star tracker", "star tracker baffle", "thruster"):
            part.in_surface_model, part.drag_coeff = True, m.drag_coeff
            part.specular_coeff, part.diffuse_coeff = BUS_OPTICS
    built = m.finish()
    built.joints = [*array_joints(spacecraft, m), *built.joints]
    return built


def _eff(first: float, second: float) -> float:
    """The grey-body exchange factor of two facing surfaces."""
    return 1.0 / (1.0 / first + 1.0 / second - 1.0)


def _panel_areas() -> dict[str, float]:
    x, y, z = BUS_SIZE_M
    return {"+x": y * z, "-x": y * z, "+y": x * z, "-y": x * z, "+z": x * y, "-z": x * y}


def _radiation_inside(min_ea_m2: float = 0.012) -> list:
    """Radiative links inside the bus: each unit with the panels it sees,
    and the panels with each other. A grey-body estimate: the view factor
    of a panel is its share of the area the unit (or panel) looks at, and
    the exchange factor of two black-anodised surfaces (about 0.79). A
    unit's links under ``min_ea_m2`` are left out and the others scaled up
    to keep its total, so the network stays small (the solver's time
    grows with the links) without losing heat paths."""
    areas = _panel_areas()
    total = sum(areas.values())
    factor = _eff(INSIDE_EMISSIVITY, INSIDE_EMISSIVITY)
    links = []
    for unit in UNITS:
        seen = [f for f in FACES if f != unit.mount]
        share = sum(areas[f] for f in seen)
        exchange = _eff(unit.emissivity, INSIDE_EMISSIVITY)
        values = {f: exchange * unit.radiating_area_m2() * areas[f] / share for f in seen}
        kept = {f: v for f, v in values.items() if v >= min_ea_m2} or {max(values, key=values.get): 0.0}
        scale = sum(values.values()) / max(sum(kept.values()), 1.0e-12) if any(kept.values()) else 0.0
        for face in kept:
            value = kept[face] * scale if scale else sum(values.values())
            links.append(ThermalRadiativeLinkConfig(f"{unit.name} to panel {face}", unit.name,
                                                    f"panel {face}", round(value, 4)))
    for i, first in enumerate(FACES):
        for second in FACES[i + 1:]:
            value = factor * areas[first] * areas[second] / total
            links.append(ThermalRadiativeLinkConfig(f"panel {first} to panel {second}", f"panel {first}",
                                                    f"panel {second}", round(value, 4)))
    return links


def _edges() -> list:
    """The twelve panel edges: aluminium clips at intervals, 0.2 mm^2 of
    section per millimetre of edge over 50 mm (about 0.5 W/K an edge), with
    NIST's conductivity of 6061-T6 at 0 degC."""
    conductors = []
    for i, first in enumerate(FACES):
        for second in FACES[i + 1:]:
            if first[1] == second[1]:
                continue  # opposite panels share no edge
            k = next(a for a in range(3) if "xyz"[a] not in (first[1], second[1]))
            edge = BUS_SIZE_M[k]  # [m]
            conductors.append(ThermalConductorConfig(
                f"edge {first}/{second}", f"panel {first}", f"panel {second}", "material",
                length_m=0.05, section_m2=round(edge * 2.0e-4, 6), conductivity_w_m_k=AL6061_CONDUCTIVITY_W_M_K))
    return conductors


def _mounts(radiator_areas: dict[str, float]) -> list:
    """How each unit, radiator and outside part is held."""
    conductors = []
    for unit in UNITS:
        holder = "primary structure" if unit.mount == "structure" else f"panel {unit.mount}"
        if unit.joint == "isolators":
            conductors.append(ThermalConductorConfig(f"{unit.name} isolators", unit.name, holder, "value",
                                                     conductance_w_k=0.2))  # [W/K] fibreglass washers
        elif unit.joint in ("filled", "bare"):
            h = FILLED if unit.joint == "filled" else BARE
            conductors.append(ThermalConductorConfig(f"{unit.name} mount", unit.name, holder, "contact",
                                                     contact_area_m2=round(unit.mounting_area_m2(), 6),
                                                     contact_coefficient_w_m2_k=round(h, 3)))
        elif unit.joint == "flexure":
            conductors.append(ThermalConductorConfig(f"{unit.name} flexures", unit.name, holder, "value",
                                                     conductance_w_k=0.05))  # [W/K] titanium flexures
        else:
            conductors.append(ThermalConductorConfig(f"{unit.name} tabs", unit.name, holder, "value",
                                                     conductance_w_k=0.15))  # [W/K] titanium mounting tabs
    for face, area in radiator_areas.items():
        conductors.append(ThermalConductorConfig(f"radiator {face} bond", f"radiator {face}", f"panel {face}",
                                                 "contact", contact_area_m2=round(area, 6),
                                                 contact_coefficient_w_m2_k=round(FILLED, 3)))
    for _node, face, _mass in PANELS:
        # The panel's inserts and brackets on the frame, bare: 0.02 m^2 for the decks, 0.01 for the walls.
        area = 0.02 if face[1] == "z" else 0.01  # [m^2]
        conductors.append(ThermalConductorConfig(f"panel {face} frame", f"panel {face}", "primary structure",
                                                 "contact", contact_area_m2=area,
                                                 contact_coefficient_w_m2_k=round(BARE, 3)))
    conductors += [
        ThermalConductorConfig("focal plane strap", "focal plane", "radiator -y", "material", length_m=0.35,
                               section_m2=1.8e-3, conductivity_w_m_k=COPPER_CONDUCTIVITY_W_M_K),
        ThermalConductorConfig("telescope bipods", "telescope", "panel -x", "value", conductance_w_k=0.05),
        ThermalConductorConfig("telescope aperture ring", "telescope aperture", "telescope", "value",
                               conductance_w_k=0.1),
        ThermalConductorConfig("primary mirror flexures", "primary mirror", "telescope", "value",
                               conductance_w_k=0.08),
        ThermalConductorConfig("secondary mirror spider", "secondary mirror", "telescope", "value",
                               conductance_w_k=0.01),
        ThermalConductorConfig("star tracker bracket", "star tracker", "panel +x", "contact",
                               contact_area_m2=0.01, contact_coefficient_w_m2_k=round(BARE, 3)),
        ThermalConductorConfig("S-band patch mount", "S-band patch", "panel -x", "contact",
                               contact_area_m2=0.0225, contact_coefficient_w_m2_k=round(BARE, 3)),
        ThermalConductorConfig("X-band antenna mount", "X-band antenna", "panel -x", "contact",
                               contact_area_m2=0.0144, contact_coefficient_w_m2_k=round(BARE, 3)),
        ThermalConductorConfig("thruster standoffs", "thruster", "panel -y", "value", conductance_w_k=0.05),
        ThermalConductorConfig("thruster to lines", "thruster", "propellant lines", "value", conductance_w_k=0.05),
        ThermalConductorConfig("lines to tank", "propellant lines", "propellant tank", "value", conductance_w_k=0.05),
        ThermalConductorConfig("lines clamps", "propellant lines", "panel -y", "value", conductance_w_k=0.1),
        # The drive's base plate, 150 mm across, bolted bare; its bearing, slip ring and yoke to the array (estimate).
        ThermalConductorConfig("array drive mount", "array drive", "panel -z", "contact",
                               contact_area_m2=0.0177, contact_coefficient_w_m2_k=round(BARE, 3)),
        ThermalConductorConfig("array drive shaft", "array drive", ARRAY_PART, "value", conductance_w_k=0.1),
    ]
    return conductors


def thermal(spacecraft) -> ThermalConfig:
    """The 40-node thermal model of ``spacecraft`` (its 3D model from
    :func:`model`, applied)."""
    parts = {p.name: p for p in spacecraft.model.parts}

    def weight(*names) -> float:
        return round(sum(part.mass_kg for part in spacecraft.model.parts if part.name.startswith(names)), 3)  # [kg]

    outside_mass = {name: weight(name) for name in ("star tracker", "S-band patch", "X-band antenna", "thruster")}
    # The frame, the brackets, the harness, the hosted experiments and the rest of the bus shell.
    structure_mass = (_hub_mass(spacecraft) - sum(mass for *_rest, mass in PANELS) - sum(outside_mass.values())
                      - weight("radiator ", "wing drive ") - sum(parts[name].mass_kg for name in (
                          "telescope", "telescope aperture", "primary mirror", "secondary mirror",
                          *(unit.name for unit in UNITS))))
    nodes = [ThermalNodeConfig("primary structure", ["bus"], mass_kg=round(structure_mass, 3),
                               specific_heat_table=AL6061_SPECIFIC_HEAT, operating_c=[-40.0, 60.0])]
    nodes += [ThermalNodeConfig(name, [], mass_kg=mass, specific_heat_table=AL6061_SPECIFIC_HEAT,
                                operating_c=[-50.0, 70.0]) for name, _face, mass in PANELS]
    nodes += [ThermalNodeConfig(f"radiator {face}", [f"radiator {face}"], mass_kg=RADIATOR_MASS_KG,
                                specific_heat_table=AL6061_SPECIFIC_HEAT) for face, *_rest in RADIATORS]
    nodes += [ThermalNodeConfig(ARRAY_PART, [ARRAY_PART], operating_c=[-100.0, 110.0]),
              ThermalNodeConfig("array drive", [part.name for part in spacecraft.model.parts
                                                if part.name.startswith("wing drive ")],
                                mass_kg=weight("wing drive "), material="aluminium_6061_t6")]
    # Meshed (decision TM-07, the owner's card of 2026-12-17): the six structure panels, the two radiators
    # and the array cut into elements of about 0.2 m, each its own temperature; the units stay
    # one node each. A panel conducts through its two 0.4 mm aluminium face sheets (honeycomb).
    for node in nodes:
        if node.name.startswith(("panel ", "radiator ", ARRAY_PART)):
            node.mesh = ThermalMeshConfig(element_size_m=MESH_ELEMENT_M,
                                          thickness_m=PANEL_FACE_SHEETS_M if node.name.startswith("panel ") else None,
                                          conductivity_w_m_k=AL6061_CONDUCTIVITY_W_M_K)
    nodes += [
        ThermalNodeConfig("telescope", ["telescope"], operating_c=[-40.0, 50.0]),
        ThermalNodeConfig("telescope aperture", ["telescope aperture"], mass_kg=0.3, material="aluminium_6061_t6"),
        ThermalNodeConfig("primary mirror", ["primary mirror"], operating_c=[10.0, 30.0], survival_c=[-20.0, 50.0]),
        ThermalNodeConfig("secondary mirror", ["secondary mirror"], operating_c=[-10.0, 40.0]),
        ThermalNodeConfig("star tracker", ["star tracker", "star tracker baffle"], mass_kg=outside_mass["star tracker"],
                          material="aluminium_6061_t6", operating_c=[-30.0, 60.0], survival_c=[-40.0, 70.0]),
        ThermalNodeConfig("S-band patch", ["S-band patch"], mass_kg=outside_mass["S-band patch"],
                          material="aluminium_6061_t6", operating_c=[-60.0, 90.0]),
        ThermalNodeConfig("X-band antenna", ["X-band antenna"], mass_kg=outside_mass["X-band antenna"],
                          material="aluminium_6061_t6", operating_c=[-60.0, 90.0]),
        ThermalNodeConfig("thruster", ["thruster"], mass_kg=outside_mass["thruster"], material="titanium_6al_4v",
                          operating_c=[10.0, 60.0], survival_c=[5.0, 80.0]),
    ]
    for unit in UNITS:
        node = ThermalNodeConfig(unit.name, [unit.name], operating_c=unit.operating, survival_c=unit.survival)
        if unit.subsystem == "battery":
            node.specific_heat_j_kg_k = LI_ION_SPECIFIC_HEAT_J_KG_K
        elif unit.name == "propellant tank":
            # A titanium shell of 2 kg and 6 kg of hydrazine.
            node.capacitance_j_k = round(2.0 * TITANIUM_SPECIFIC_HEAT_J_KG_K + 6.0 * HYDRAZINE_SPECIFIC_HEAT_J_KG_K, 1)
        nodes.append(node)
    # Stainless lines, valves and filters, about 0.25 kg at 500 J/(kg*K).
    nodes.append(ThermalNodeConfig("propellant lines", [], capacitance_j_k=125.0, operating_c=[5.0, 50.0],
                                   survival_c=[3.0, 60.0]))

    faces = [ThermalFaceConfig("bus", face, node=f"panel {face}", coating=MLI_COATING,
                               mli_effective_emittance=MLI_E_STAR) for face in FACES]
    faces += [ThermalFaceConfig(f"radiator {face}", coating=coating, radiator=True)
              for face, _fraction, coating in RADIATORS]
    faces += [ThermalFaceConfig(ARRAY_PART, "cells", coating="solar_cell_triple_junction"),
              ThermalFaceConfig(ARRAY_PART, "back", coating="black_paint_z306")]
    faces += [
        ThermalFaceConfig("telescope", coating=MLI_COATING, mli_effective_emittance=MLI_E_STAR),
        ThermalFaceConfig("telescope aperture", coating="black_paint_z306"),
        ThermalFaceConfig("star tracker", coating="white_paint_a276"),
        ThermalFaceConfig("star tracker baffle", coating="black_anodise"),
        ThermalFaceConfig("S-band patch", coating="white_paint_s13g"),
        ThermalFaceConfig("X-band antenna", coating="white_paint_s13g"),
        ThermalFaceConfig("thruster", coating="machined_stainless_steel"),
    ]

    radiator_areas = {}
    for face, fraction, _coating in RADIATORS:
        dims = parts[f"radiator {face}"].dimensions_m
        radiator_areas[face] = dims["width"] * dims["length"]
    conductors = _edges() + _mounts(radiator_areas)

    heat_pipes = [
        ThermalHeatPipeConfig("X-band heat pipe", "X-band transmitter", "radiator +z", 6.0, [-40.0, 80.0], 0.01),
        ThermalHeatPipeConfig("payload heat pipe", "payload electronics", "radiator -y", 6.0, [-40.0, 80.0], 0.01),
    ]  # [W/K], [degC], [W/K]
    radiative = _radiation_inside()
    radiative += [  # inside the telescope tube, the mirrors' views of the tube and of the sky through the aperture
        ThermalRadiativeLinkConfig("primary mirror to tube", "primary mirror", "telescope", 0.01),
        ThermalRadiativeLinkConfig("secondary mirror to tube", "secondary mirror", "telescope", 0.002),
        ThermalRadiativeLinkConfig("secondary mirror to aperture", "secondary mirror", "telescope aperture", 0.001),
    ]  # [m^2]
    dissipations = [ThermalDissipationConfig(unit.name, unit.name, power_w=unit.power_w) for unit in UNITS
                    if unit.name != "propellant tank"]
    # Heaters under software control (proportional, or always on) as their mean power: the optics and
    # the focal plane are held by the payload computer; the tank, lines and valve heaters are always on.
    dissipations += [ThermalDissipationConfig(name, node, power_w=watts) for name, node, watts in CONTROL_HEATERS]
    # Thermostatic heaters on the battery: off while the strings stay above "on", on all the time in the
    # cold safe mode (sized just under what it would need), so neither cycles within a case and the
    # orbit-periodic start, the step check and the sizing stay quick.
    heaters = [  # [W], [degC] on, [degC] off
        ThermalHeaterConfig("battery string 1 heater", "battery string 1", BATTERY_HEATER_W, 3.0, 6.0),
        ThermalHeaterConfig("battery string 2 heater", "battery string 2", BATTERY_HEATER_W, 3.0, 6.0),
    ]

    def powers(values: dict) -> dict:
        return {f"dissipations[{name}].power_w": watts for name, watts in values.items()}

    aged = {f"faces[{radiator}].coating": coating for radiator, coating in END_OF_LIFE.items()}
    aged.update({f"faces[bus:{face}].coating": MLI_COATING_AGED for face in FACES})
    aged["faces[telescope].coating"] = MLI_COATING_AGED
    cases = [
        ThermalCaseConfig("nominal standby", "nominal"),
        ThermalCaseConfig("hot operational BOL", "hot", powers(OPERATIONAL_W)),
        ThermalCaseConfig("hot operational EOL", "hot", {**powers(OPERATIONAL_W), **aged}),
        ThermalCaseConfig("cold standby", "cold"),
        # Safe mode switches the payload off, its focal-plane heater too: the focal plane leaves its
        # operating range (a Timeline event and a finding), held within survival by the bus.
        ThermalCaseConfig("cold safe mode", "cold", powers(SAFE_MODE_W)),
    ]
    monte_carlo = ThermalMonteCarloConfig(runs=20, seed=48, case="hot operational EOL", dispersions=[
        ThermalDispersionConfig("faces[radiator +z].absorptance", 0.15, relative=True),
        ThermalDispersionConfig("faces[bus:+z].mli_effective_emittance", 0.3, "uniform", relative=True),
        ThermalDispersionConfig("heat_pipes[X-band heat pipe].conductance_w_k", 0.2, "uniform", relative=True),
        ThermalDispersionConfig("conductors[PCDU mount].contact_coefficient_w_m2_k", 0.3, relative=True),
        ThermalDispersionConfig("dissipations[payload electronics].power_w", 0.1, relative=True),
    ])
    return ThermalConfig(nodes=nodes, faces=faces, conductors=conductors, heat_pipes=heat_pipes,
                         radiative_links=radiative, dissipations=dissipations, heaters=heaters,
                         solver=ThermalSolverConfig(time_step_s=10.0, tolerance_k=0.02, max_orbits=100),
                         cases=cases, monte_carlo=monte_carlo)
