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

"""The 3D models of the bundled templates that are about the model itself:
its offset centre of mass (28), its design checks (32), its thermal nodes
(33, 34), its budgets (38) and its curved and imported parts (43). Built
with the same units as the others (``_template_models``), around the parts
each lesson needs; ``scripts/_generate_templates.py`` calls them."""

from __future__ import annotations

import math

import numpy as np

from spacemissionstudio.model3d.kit import ALODINE, ANODISED, CARBON, CELL_BLUE, TITANIUM, Satellite
from spacemissionstudio.model3d.payloads import high_gain_antenna, sun_observatory, telescope
from spacemissionstudio.model3d.prism_bus import PrismSatellite
from spacemissionstudio.model3d.satellites import preset_payload, services
from spacemissionstudio.model3d.stock import DARK, WHITE, axis
from spacemissionstudio.schema.scenario import MountConfig

_FACET_CD = 3.0  # [-] as _template_models
_WHEEL_AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def unit_mount(model, name: str, boresight=None, ahead_m: float = 0.003, **options):
    """The mount of a sensor or an actuator at the middle of the part
    ``name`` of ``model``, in the body frame; one that looks along
    ``boresight`` is ``ahead_m`` further on, clear of the part's glass."""
    place = next(part.position_b_m for part in model.parts if part.name == name)
    if boresight is not None:
        options["boresight"] = list(boresight)
        place = [round(p + ahead_m * b, 4) for p, b in zip(place, boresight, strict=True)]
    return MountConfig(position_m=list(place), **options)


def _hosted(m, name: str, kilograms, size) -> None:
    """Units of the payload inside the bus, each of so many kilograms (estimate)."""
    m.group("payload", "payload")
    for k, mass in enumerate(kilograms, start=1):
        m.unit(f"{name} {k}" if len(kilograms) > 1 else name, size, mass, color=ALODINE)


def _corner_thrusters(m, face: str, spread_m: float) -> None:
    for k, (a, b) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        m.thruster_1n(f"thruster {k}", m.on_face(face, (a * spread_m, b * spread_m)), tuple(-v for v in axis(face)))


def _mass_columns(model, columns: dict) -> None:
    """Give each part with a mass its material, S-120 column and maturity:
    ``columns`` maps the start of a part's name, or else its subsystem, to
    (column, maturity, material)."""
    named = sorted((key for key in columns if key.startswith("part:")), key=len, reverse=True)
    for part in model.parts:
        if part.mass_kg <= 0.0:
            part.subsystem = ""
            continue
        key = next((k for k in named if part.name.startswith(k[5:])), part.subsystem)
        part.subsystem, part.maturity, part.material = columns[key]


# -- 28: an octagonal bus -----------------------------------------------------------------------------------------------
OCTAGON_WIDTH_M, OCTAGON_HEIGHT_M = 1.2, 1.4  # [m] across the flats; tall
OFF_CENTRE_UNIT = "payload electronics"  # the heavy unit off to one side
_OFF_CENTRE_KG, _OFF_CENTRE_M = 40.0, (0.30, 0.0, -0.49)  # [kg], [m]


def octagonal_satellite(dry_mass_kg: float = 300.0):
    """Template 28's Sun observatory: an octagonal bus, a wing of three
    panels on each side at the height of the bus's middle, so drag turns it
    little, a dish on +x, a star tracker on -x, and a heavy
    unit inside off to one side. Everything else balances about the bus's
    middle, so the centre of mass is off by that unit alone."""
    m = PrismSatellite(8, OCTAGON_WIDTH_M, OCTAGON_HEIGHT_M, dry_mass_kg, drag_coeff=_FACET_CD)
    m.group("payload", "payload")
    m.box(OFF_CENTRE_UNIT, (0.40, 0.50, 0.30), _OFF_CENTRE_M, color=ALODINE, mass_kg=_OFF_CENTRE_KG)
    m.reserve(_OFF_CENTRE_M, (0.40, 0.50, 0.30))
    m.target_m = _OFF_CENTRE_KG / dry_mass_kg * np.asarray(_OFF_CENTRE_M)
    tilt = math.radians(10.0)  # the star tracker looks 10 deg below the bus's side, away from the Sun
    services(m, _WHEEL_AXES, tracker=("-x", (0.0, 0.50), (-math.cos(tilt), 0.0, -math.sin(tilt))),
             patch=("-z", (0.40, 0.0)), gnss=("-z", (-0.42, 0.0)), connectors=("-x", (0.0, 0.10)), ring=("-z", 0.61),
             radiators=(1, 3, 5, 7), wheels="large", batteries=2, large_batteries=True, pcdu_kg=8.0, sun_sensors=None)
    m.sun_sensors([("css-1", "+z", (0.36, 0.0))])
    for side in ("+y", "-y"):
        m.wing(side, "+z", panels=3, width_m=1.0, length_m=0.667, plane_m=0.0, cells=(6, 2),
               panel_names=(f"panel {side}", f"middle panel {side}", f"outer panel {side}"))
    high_gain_antenna(m, "+x", diameter_m=0.60, offset=(0.0, -0.30), name="dish", mast_m=0.12)
    sun_observatory(m, mass_kg=62.0, along="y")
    _hosted(m, "instrument unit", (14.0, 9.0), (0.26, 0.22, 0.14))
    return m.build()


# -- 32: the design checks -------------------------------------------------------------------------------------------------
STAR_TRACKER_TILT_DEG = 10.0  # [deg] down from level: the +y wing reaches into its view
NOZZLE_B_M = (-0.30, 0.698, 0.62)  # [m] the station keeping's thruster exit, on the +y side above the wing
_WING_PLANE_M = 0.30  # [m] the wings' height on the +-y sides: folded down, they leave the units above them free


def design_check_satellite():
    """Template 32's 300 kg satellite: a wing of 1.2 x 1.4 m on each of
    the +-y sides, and, on the +y side above that wing, the star tracker
    and the station keeping's electric thruster, whose view and plume the
    wing crosses. Each part has its material, S-120 column and maturity."""
    m = Satellite((1.2, 1.2, 1.5), 300.0, drag_coeff=_FACET_CD)
    tilt = math.radians(STAR_TRACKER_TILT_DEG)
    services(m, _WHEEL_AXES, tracker=("+y", (0.30, 0.62), (0.0, math.cos(tilt), -math.sin(tilt))),
             patch=("-z", (0.44, 0.44)), gnss=("+z", (-0.45, -0.45)), connectors=("-x", (-0.30, 0.0)), ring=("-z", 0.61),
             radiators=(("-x", "top"), ("-x", "bottom"), ("+x", "bottom")), wheels="large", batteries=2,
             large_batteries=True, pcdu_kg=8.0, sun_sensors=None)
    m.sun_sensors([("css-1", "+z", (-0.45, 0.45))])
    for side in ("+y", "-y"):
        m.wing(side, "+z", panels=2, width_m=1.2, length_m=0.7, plane_m=_WING_PLANE_M, arm_m=0.065, cells=(6, 2),
               name=f"array {side}", panel_names=(f"array {side}", f"outer array {side}"))
    m.electric_thruster("+y", (NOZZLE_B_M[0], NOZZLE_B_M[2]), name="station-keeping thruster")
    m.group("propulsion", "propulsion")
    m.unit("xenon tank", (0.26, 0.26, 0.26), 6.5, color=TITANIUM)
    m.unit("thruster power unit", (0.24, 0.20, 0.10), 5.0, color=ANODISED)
    high_gain_antenna(m, "+x", diameter_m=0.60, offset=(0.0, 0.42), name="dish", mast_m=0.12)
    sun_observatory(m, mass_kg=74.0, along="x")
    _hosted(m, "instrument unit", (16.0,), (0.26, 0.22, 0.16))
    model = m.build()
    _mass_columns(model, {
        "structure": ("structure", "layout", "aluminium_6061_t6"), "thermal": ("thermal", "layout", "aluminium_6061_t6"),
        "harness": ("wire_harness", "estimated", "copper"), "power": ("electronics", "released", "aluminium"),
        "part:battery": ("battery", "released", "stainless_steel"), "part:array": ("solar_array", "pre_release", "cfrp"), "part:outer array": ("solar_array", "pre_release", "cfrp"),
        "OBC": ("electronics", "existing", "aluminium"), "ADCS": ("electronics", "existing", "aluminium"),
        "part:reaction wheel": ("mechanisms", "existing", "stainless_steel"),
        "part:star tracker": ("electronics", "existing", "titanium_6al_4v"),
        "comms": ("electronics", "released", "aluminium"), "part:dish": ("electronics", "estimated", "aluminium"),
        "payload": ("instrumentation", "pre_release", "aluminium_6061_t6"),
        "propulsion": ("propulsion", "pre_release", "titanium_6al_4v")})
    return model


# -- 33 and 34: the thermal microsatellite ---------------------------------------------------------------------------------
RADIATOR_M = 0.40  # [m] each edge


def thermal_microsatellite(dry_mass_kg: float, wheel_axes, arrays=()):
    """The 150 kg Sun observatory of 33 and 34: a bus under insulation, a
    radiator on the side away from the Sun, and
    two wings of 0.5 m^2, or the flexible ``arrays`` (``solar_arrays``)."""
    m = Satellite((0.8, 0.8, 1.0), dry_mass_kg, drag_coeff=_FACET_CD)
    services(m, wheel_axes, tracker=("+x", (0.20, 0.0), (0.6, 0.0, -0.8)), patch=("-z", (0.30, 0.30)),
             gnss=("+z", (-0.29, -0.29)), connectors=("+x", (-0.18, 0.0)), magnetometer=("-x", (-0.33, 0.0), (0, 0, 1)),
             ring=("+z", 0.61), radiators=())
    m.group("thermal control", "thermal")
    m.add("radiator", "panel", {"width": RADIATOR_M, "length": RADIATOR_M, "thickness": 0.01}, (0.0, 0.0, -0.505),
          color=WHITE, mass_kg=2.0, surface=True)
    for array in arrays:
        m.effector_wing(array)
    if not arrays:
        for side in ("+y", "-y"):
            m.wing(side, "+z", panels=1, width_m=0.70, length_m=0.72, cells=(6, 2), name=f"array {side}",
                   panel_names=(f"array {side}",))
    preset_payload(m)
    model = m.build()
    for part in model.parts:
        if part.mass_kg > 0.0:
            part.material = ("cfrp" if part.name in ("array +y", "array -y") else "stainless_steel" if part.group == "battery"
                             else "aluminium_6061_t6")
    return model


# -- 38: the budgets ----------------------------------------------------------------------------------------------------------
def budget_satellite(size_m, equipment: dict):
    """Template 38's imager. Its parts carry the masses of the equipment
    list's items (``equipment``: item -> (subsystem, column, maturity, mass
    [kg], ...)), each part with its item's column and maturity, so the model
    holds the whole list."""
    masses = {name: row[3] for name, row in equipment.items()}
    total = sum(masses.values())
    m = Satellite(size_m, total, drag_coeff=_FACET_CD)
    item_of: dict[str, str] = {}

    def assign(item: str, names) -> None:
        item_of.update(dict.fromkeys(names, item))

    def parts_since(start: int) -> list:
        return [part for part in m.parts[start:] if part.mass_kg > 0.0]

    def scale(item: str, parts) -> None:
        """Bring ``parts`` to the item's mass, to the gram."""
        factor = masses[item] / sum(part.mass_kg for part in parts)
        for part in parts:
            part.mass_kg = round(part.mass_kg * factor, 3)
        parts[0].mass_kg = round(parts[0].mass_kg + masses[item] - sum(part.mass_kg for part in parts), 3)
        assign(item, [part.name for part in parts])

    m.structure("-z", 0.40)
    start = len(m.parts)
    m.insulation(radiators=(("+x", "top"), ("+x", "bottom"), ("-x", "bottom")), openings={("+z", "top"): 0.09})
    scale("heaters", [part for part in parts_since(start) if part.name.startswith("heat pipe")])  # their mats and pipes
    start = len(m.parts)
    m.harness(masses["harness"] / total)
    scale("harness", parts_since(start))
    start = len(m.parts)
    for side in ("+y", "-y"):
        m.wing(side, "-z", panels=2, width_m=0.72, length_m=0.62, cells=(5, 2), name=f"array {side}",
               mass_kg=0.5 * masses["solar arrays"])
    scale("solar arrays", parts_since(start))
    start = len(m.parts)
    m.tracker("-x", (0.24, 0.0), (-0.8, 0.0, 0.6))
    scale("star tracker", parts_since(start))
    start = len(m.parts)
    m.s_band_patch("+z", (-0.30, -0.30))
    m.feed_system(2.0)
    m.tank(0.327)
    _corner_thrusters(m, "-z", 0.28)
    propulsion = [part for part in parts_since(start) if part.name != "S-band patch"]
    masses["propulsion module"] = round(masses["propulsion module"] - 2.0, 3)
    scale("propulsion module", propulsion)
    assign("propulsion module", ["propellant feed plate"])
    assign("S-band transceiver", ["S-band patch", "S-band transceiver"])
    m.group("power and data", "power")
    m.unit("S-band transceiver", (0.16, 0.095, 0.06), round(masses["S-band transceiver"] - 0.05, 3), bays="tb")
    m.unit("PCDU", (0.249, 0.147, 0.123), masses["PCDU"], bays="tb")
    m.unit("OBC", (0.205, 0.180, 0.050), masses["OBC"], bays="tb", color=ALODINE)
    m.group("battery", "power")
    for k in (1, 2):
        m.unit(f"battery {k}", (0.342, 0.147, 0.086), 0.5 * masses["battery"], bays="tb", color=DARK)
    m.group("attitude control", "ADCS")
    for k, spin in enumerate(((1, 1, 1), (-1, 1, 1), (-1, -1, 1), (1, -1, 1)), start=1):
        m.unit(f"reaction wheel {k}", (0.110, 0.045), 0.25 * masses["reaction wheels"], wheel_axis=spin, bays="tb")
        assign("reaction wheels", [f"reaction wheel {k}"])
    assign("battery", ["battery 1", "battery 2"])
    telescope(m, "+z", diameter_m=0.30, out_m=0.22, inside_m=0.24, mass_kg=masses["camera"], name="camera",
              electronics=(0.24, 0.18, 0.12))
    assign("camera", ["camera", "camera optics", "camera electronics"])
    model = m.build()
    for part in model.parts:
        if part.mass_kg <= 0.0:
            part.subsystem = ""
            continue
        item = item_of.get(part.name, part.name if part.name in equipment else "structure")
        _subsystem, part.subsystem, part.maturity, *_rest = equipment[item]
        part.material = {"harness": "copper", "propulsion module": "titanium_6al_4v", "battery": "stainless_steel",
                         "solar arrays": "cfrp"}.get(item, "aluminium_6061_t6")
    held = {}
    for part in model.parts:
        if part.mass_kg > 0.0:
            item = item_of.get(part.name, part.name if part.name in equipment else "structure")
            held[item] = held.get(item, 0.0) + part.mass_kg
    wrong = {item: held.get(item, 0.0) for item, row in equipment.items() if abs(held.get(item, 0.0) - row[3]) > 1.0e-6}
    if wrong:
        raise ValueError(f"template 38's parts do not hold the equipment list's masses: {wrong}")
    return model


# -- 43: cylinders, spheres and an imported mesh ----------------------------------------------------------------------------
def cylinder_satellite(camera_parts, dry_mass_kg: float = 150.0):
    """Template 43's satellite: a cylindrical bus with cells around it, a
    spherical tank inside, a boom with a spherical magnetometer at its tip,
    and the imported camera (``camera_parts``, ModelPartConfig) below."""
    m = PrismSatellite(24, 0.90, 1.0, dry_mass_kg, cylinder=True, drag_coeff=_FACET_CD)
    m.group("payload", "payload")
    for part in camera_parts:
        part.group, part.subsystem = "payload", "payload"
        m.parts.append(part)
    m.group("attitude control", "ADCS")
    root, length = m.half("+x"), 1.0  # [m]
    m.rod("boom", 0.03, length, (root + 0.5 * length, 0.0, 0.3), (1.0, 0.0, 0.0), color=CARBON, mass_kg=1.0, surface=True,
          distribution="shell").excluded_faces = ["-z"]  # its -z end sits on the bus
    m.add("magnetometer", "sphere", {"diameter": 0.10}, (root + length + 0.05, 0.0, 0.3), color=WHITE, mass_kg=0.5,
          surface=True)
    mass, moment = m.center_of_mass()
    m.target_m = np.round(moment / dry_mass_kg, 3)
    services(m, (), tracker=("-x", (0.0, 0.26), (-0.6, 0.0, 0.8)), patch=("-z", (-0.30, 0.0)), gnss=("+z", (0.0, 0.33)),
             connectors=("-x", (0.0, -0.30)), ring=("+z", 0.40), radiators=(), sun_sensors=None)
    m.sun_sensors([("css-1", "+z", (0.33, 0.0)), ("css-2", "-z", (-0.15, -0.30))])
    m.group("solar array", "power")
    for side in range(24):
        if side in (0, 12):
            continue  # the boom's side and the star tracker's
        for row, height in ((1, 0.23), (2, -0.23)):
            m._side_plate(f"cells {side + 1}{'ab'[row - 1]}", side, (0.105, 0.42), height, 0.0062, 0.0016, color=CELL_BLUE,
                          mass_kg=0.05)
    m.tank(0.40, (0.0, 0.0, 0.0), name="tank")
    m.feed_system(2.5)
    _corner_thrusters(m, "+z", 0.24)
    _hosted(m, "experiment unit", (15.0, 15.0, 14.0), (0.26, 0.22, 0.16))
    return m.build()
