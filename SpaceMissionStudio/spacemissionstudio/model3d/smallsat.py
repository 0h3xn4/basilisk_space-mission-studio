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

"""A 150 kg Earth-observation satellite as a detailed 3D model (backlog
"Better 3D models of the spacecraft"): this project's own design, built
part by part from units whose sizes and masses follow published ones.

The satellite is three modules stacked along z: the payload module in the
middle, with the telescope looking out of the nadir face (-x), an attitude
control module above it (+z) and a power and data module below it (-z).
Two solar wings hinge at the zenith (+x) edges of the +-z faces, and the
separation ring sits on the zenith face, opposite the telescope.

Nothing here copies a real satellite. :data:`.kit.PUBLISHED` names the published
size and mass each unit follows, with its source; where no published value
was found, the comment at the part says that the number is this project's
own estimate.

Every kilogram sits in a part at its place: there is no block that makes
up the balance. :meth:`.kit.Satellite.balance` sets four small trim masses, as a
real satellite carries them, so the centre of mass is where it is asked to
be. Only the bus, the telescope's outer tube and the array panels are in
the surface model: the drag and solar pressure of a run act on them, and
the small parts are drawn only.
"""

from __future__ import annotations

import math

import numpy as np

from ..engine.facets import DRAG_COEFF
from ..schema.model import ModelJointConfig
from .kit import _CLEAR_M, ALODINE, AMBER, ANODISED, CARBON, CELL_BLUE, COPPER, MIRROR, Satellite
from .stock import BLACK, DARK, SILVER, WHITE, _tidy, _unit, axis

_SHELF_Z_M = 0.23  # [m] the two shelves between the three modules
_TUBE_M = (0.42, 0.755)  # [m] the telescope: diameter, length
_TUBE_OUT_M = 0.30  # [m] how far it stands out of the nadir face


def _structure(m: Satellite) -> None:
    """The bus: 20 mm aluminium sandwich panels on corner posts, two
    shelves, the separation ring. 48 kg of structure in all with the
    telescope's mounting frame (:func:`_telescope`)."""
    x, y, z = m.size_m
    # Panel, 20 mm: two 0.5 mm face sheets 2.7 kg/m^2, 19 mm of 50 kg/m^3 core 0.95 kg/m^2, film adhesive about
    # 0.4 kg/m^2 (estimate): 4.05 kg/m^2 on 4.48 m^2 of outer panels = 18.1 kg; edge members, inserts and
    # fasteners take it to 29.6 kg (estimate, 6.6 kg/m^2).
    m._bus.mass_kg, m._bus.distribution = 29.6, "shell"
    m._bus.group, m._bus.subsystem = "structure", "structure"
    m.group("structure", "structure")
    for side, sign in (("+z", 1.0), ("-z", -1.0)):
        m.box(f"shelf {side}", (0.75, 0.75, 0.02), (0.0, 0.0, sign * _SHELF_Z_M), color=SILVER, mass_kg=2.9)
    for side, sign in (("+y", 1.0), ("-y", -1.0)):
        m.box(f"payload module web {side}", (0.75, 0.02, 0.43), (0.0, sign * 0.245, 0.0), color=SILVER, mass_kg=2.2)
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        # Hollow 25 mm square posts, 2 mm wall: 0.5 kg/m (estimate).
        m.box(f"corner post {i}", (0.025, 0.025, 0.95), (sx * 0.3625, sy * 0.3625, 0.0), color=SILVER, mass_kg=0.5)
    # The separation ring's flying half on a machined 12 mm interface plate (estimate: 3.8 kg with its inserts).
    m.rod("ring interface plate", 0.44, 0.012, (0.5 * x - 0.026, 0.0, 0.0), axis("+x"), color=SILVER, mass_kg=3.83,
          segments=48)
    m.rod("separation ring", 0.40, 0.025, (0.5 * x + 0.0175, 0.0, 0.0), axis("+x"), color=ANODISED, mass_kg=0.67,
          segments=48)
    m.rod("separation ring opening", 0.355, 0.002, (0.5 * x + 0.0305, 0.0, 0.0), axis("+x"), color=AMBER, segments=48)
    for k in range(6):
        angle = math.radians(60.0 * k + 30.0)
        m.rod(f"separation spring seat {k + 1}", 0.022, 0.010,
              (0.5 * x + 0.034, 0.19 * math.cos(angle), 0.19 * math.sin(angle)), axis("+x"), color=DARK, segments=12)


def _shade(module: str) -> tuple:
    """The blankets' colour, a little different on each module, as cut from
    different sheets: the modules read as such from any side."""
    factor = {"top": 1.0, "middle": 0.90, "bottom": 0.96}[module]
    return tuple(round(factor * c, 3) for c in AMBER)


def _insulation(m: Satellite) -> None:
    """The multi-layer insulation, one blanket per module and face, the
    radiators over it on +-y, and the heat pipes: 6.0 kg of thermal
    hardware (estimate: blankets 0.6 kg/m^2, radiators 1.7 kg/m^2)."""
    x, y, z = m.size_m
    m.group("thermal control", "thermal")
    seam = 0.006  # [m] half the gap that shows the panel edges between two blankets
    modules = (("top", _SHELF_Z_M, 0.5 * z), ("middle", -_SHELF_Z_M, _SHELF_Z_M), ("bottom", -0.5 * z, -_SHELF_Z_M))
    half = 0.0018  # [m] the blanket's half thickness
    lift = _CLEAR_M + half  # [m] its middle over the panel
    for face in ("+x", "-x", "+y", "-y"):
        across = (y if face[1] == "x" else x) - 0.03  # [m]
        for label, low, high in modules:
            if label == "middle" and face == "-x":
                continue  # the telescope's own blanket, below
            height, middle = high - low - 2 * seam, 0.5 * (low + high)
            size = (2 * half, across, height) if face[1] == "x" else (across, 2 * half, height)
            m.box(f"blanket {face} {label}", size, m.on_face(face, (0.0, middle), lift), color=_shade(label),
                  mass_kg=round(0.6 * across * height, 3))
    m.box("blanket -x middle", (2 * half, y - 0.03, 2 * (_SHELF_Z_M - seam)), m.on_face("-x", (0.0, 0.0), lift),
          color=_shade("middle"), mass_kg=round(0.6 * ((y - 0.03) * 2 * (_SHELF_Z_M - seam) - 0.1385), 3))
    for face in ("+z", "-z"):
        m.box(f"blanket {face}", (x - 0.03, y - 0.03, 2 * half), m.on_face(face, (0.0, 0.0), lift), color=AMBER,
              mass_kg=round(0.6 * (x - 0.03) * (y - 0.03), 3))
    for face in ("+y", "-y"):
        for label, low, high in (modules[0], modules[2]):
            middle = 0.5 * (low + high)
            m.box(f"radiator {face} {label}", (0.60, 0.004, 0.24), m.on_face(face, (0.0, middle), 0.008),
                  color=WHITE, mass_kg=0.25)
            for k in range(1, 6):  # the seams between the mirror tapes
                m.box(f"radiator {face} {label} seam {k}", (0.003, 0.001, 0.24),
                      m.on_face(face, (-0.30 + 0.10 * k, middle), 0.0105), color=SILVER)
    blankets = sum(p.mass_kg for p in m.parts if p.group == "thermal control")
    pipes = 6.0 - blankets  # [kg] two heat pipes with their saddles, heaters and thermistors
    for side, sign in (("+z", 1.0), ("-z", -1.0)):
        m.box(f"heat pipe {side}", (0.03, 0.74, 0.012), (0.36 - 0.03, 0.0, sign * (_SHELF_Z_M + 0.0165)), color=SILVER,
              mass_kg=round(0.5 * pipes, 3))


def _telescope(m: Satellite) -> None:
    """The camera: a 300 mm aperture telescope in the payload module, its
    outer tube standing out of the nadir face, and its electronics
    behind it. 42 kg as the two published cameras of this aperture; the
    split between its parts is an estimate."""
    x, _, _ = m.size_m
    diameter, length = _TUBE_M
    nadir = -0.5 * x
    inside = length - _TUBE_OUT_M  # [m]
    m.group("payload", "payload")
    camera = m.rod("camera", diameter, _TUBE_OUT_M, (nadir - 0.5 * _TUBE_OUT_M, 0.0, 0.0), axis("-x"), color=CARBON,
                   mass_kg=7.0, segments=24, surface=True, distribution="shell")
    camera.excluded_faces = ["+z", "-z"]  # its ends lie over the bus's nadir face, which already counts there
    m.rod("telescope optics", diameter - 0.02, inside, (nadir + 0.5 * inside, 0.0, 0.0), axis("-x"), color=ANODISED,
          mass_kg=29.0, segments=48)
    front = nadir - _TUBE_OUT_M
    m.rod("camera front ring", diameter + 0.012, 0.018, (front + 0.004, 0.0, 0.0), axis("-x"), color=SILVER,
          segments=48)
    m.rod("camera collar", diameter + 0.05, 0.015, (nadir - 0.0135, 0.0, 0.0), axis("-x"), color=SILVER, segments=48)
    m.rod("camera aperture", 0.385, 0.004, (front - 0.006, 0.0, 0.0), axis("-x"), color=BLACK, segments=48)
    m.rod("camera primary mirror", 0.300, 0.002, (front - 0.0085, 0.0, 0.0), axis("-x"), color=MIRROR, segments=48)
    m.rod("camera mirror bore", 0.105, 0.002, (front - 0.0100, 0.0, 0.0), axis("-x"), color=BLACK, segments=32)
    m.rod("camera secondary mirror", 0.085, 0.016, (front - 0.019, 0.0, 0.0), axis("-x"), color=ANODISED, segments=32)
    for k in range(3):
        angle = math.radians(120.0 * k + 90.0)
        centre = (front - 0.014, 0.117 * math.cos(angle), 0.117 * math.sin(angle))
        m.add(f"camera spider {k + 1}", "box", {"x": 0.010, "y": 0.155, "z": 0.004}, centre,
              rotation=[math.degrees(angle), 0.0, 0.0], color=ANODISED)
    # The electronics box: 320 x 215 x 165 mm, 6 kg of the camera's 42.
    m.box("camera electronics", (0.165, 0.32, 0.215), (0.225, 0.0, 0.0), color=ALODINE, mass_kg=6.0)
    # A mass memory of 3 Gbit: a single board in its box (estimate).
    m.box("mass memory", (0.16, 0.10, 0.03), (0.20, 0.32, -0.165), color=ANODISED, mass_kg=0.5)
    # The frame that holds the telescope between the shelves on three bipods (estimate).
    m.group("telescope mount", "structure")
    m.rod("telescope mounting ring", 0.44, 0.03, (-0.10, 0.0, 0.0), axis("-x"), color=SILVER, mass_kg=2.0, segments=48)
    for k, (sy, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        start, end = np.array([-0.10, sy * 0.150, sz * 0.170]), np.array([-0.10, sy * 0.225, sz * 0.212])
        m.rod(f"telescope strut {k}", 0.022, float(np.linalg.norm(end - start)), 0.5 * (start + end), end - start,
              color=CARBON, mass_kg=1.0, segments=16)


def _solar_wings(m: Satellite) -> None:
    """Two wings of two panels each, cells to the zenith (+x), 320 cells
    of 80 x 40 mm: 1.0 m^2 of cells for the power model's 1.0 m^2.
    7.0 kg: carbon-faced panels of 3.6 kg/m^2 with their cells and wiring,
    then the yokes, hinges and hold-downs (estimates; the cells' share is
    published). Each wing folds flat onto its bus face for launch."""
    x, _, z = m.size_m
    width, length, thick, gap, arm, lift = 0.72, 0.41, 0.022, 0.02, 0.10, 0.035  # [m]
    plane = 0.5 * x - 0.02  # [m] x of the panels' mid-plane
    m.group("solar array", "power")
    for side, s in (("+z", 1.0), ("-z", -1.0)):
        root = s * (0.5 * z + lift)  # [m] the hinge line, a panel's thickness off the blanket
        inner = s * (0.5 * z + lift + arm + 0.5 * length)
        outer = inner + s * (length + gap)
        yoke_parts, inner_parts, outer_parts = [], [], []
        for k, sy in ((1, 1.0), (2, -1.0)):
            foot, tip = np.array([plane, sy * 0.12, root]), np.array([plane, sy * 0.30, root + s * arm])
            yoke_parts.append(m.rod(f"wing {side} yoke {k}", 0.022, float(np.linalg.norm(tip - foot)),
                                    0.5 * (foot + tip), tip - foot, color=CARBON, mass_kg=0.15, segments=16))
            m.box(f"wing {side} hinge bracket {k}", (0.05, 0.045, 0.027), (plane, sy * 0.12, s * (0.5 * z + 0.0195)),
                  color=SILVER, mass_kg=0.15)
            yoke_parts.append(m.rod(f"wing {side} root hinge {k}", 0.026, 0.06, (plane, sy * 0.12, root), (0, 1, 0),
                                    color=SILVER, mass_kg=0.10, segments=16))
            outer_parts.append(m.rod(f"wing {side} panel hinge {k}", 0.018, 0.05,
                                     (plane + 0.5 * thick, sy * 0.28, inner + s * 0.5 * (length + gap)), (0, 1, 0),
                                     color=SILVER, mass_kg=0.05, segments=16))
            m.rod(f"wing {side} hold-down {k}", 0.035, 0.018, (-0.02, sy * 0.30, s * (0.5 * z + 0.015)), axis(side),
                  color=SILVER, mass_kg=0.10, segments=16)
        for label, centre, carried in (("inner", inner, inner_parts), ("outer", outer, outer_parts)):
            panel = m.add(f"wing {side} {label} panel", "panel", {"width": width, "length": length, "thickness": thick},
                          (plane, 0.0, centre), rotation=[90.0, 0.0, 90.0], color=CARBON, mass_kg=1.2, surface=True)
            m.array_optics(panel.name)
            carried.append(panel)
            for k in range(8):  # eight columns of ten 80 x 40 mm cells
                across = (k - 3.5) * 0.0855  # [m]
                for half, offset in (("a", -0.0975), ("b", 0.0975)):
                    carried.append(m.box(f"wing {side} {label} cells {k + 1}{half}", (0.0016, 0.0815, 0.191),
                                         (plane + 0.5 * thick + _CLEAR_M + 0.0008, across, centre + offset), color=CELL_BLUE))
        everything = [p.name for p in (*yoke_parts, *inner_parts, *outer_parts)]
        m.joints.append(ModelJointConfig(f"wing {side} root", parts=everything, origin_b_m=[_tidy(plane), 0.0, _tidy(root)],
                                         axis_b=[0.0, 1.0, 0.0], stowed_angle_deg=-90.0 * s))
        m.joints.append(ModelJointConfig(
            f"wing {side} fold", parts=[p.name for p in outer_parts],
            origin_b_m=[_tidy(plane + 0.5 * thick), 0.0, _tidy(inner + s * 0.5 * (length + gap))],
            axis_b=[0.0, 1.0, 0.0], stowed_angle_deg=180.0 * s))


def _attitude_control(m: Satellite, wheel_axes, tracker_boresight) -> None:
    """The attitude control module (+z): the wheels of the flight software
    on their own spin axes, the rods, the star tracker, the IMU, the six
    coarse sun sensors and the magnetometer on its boom."""
    x, y, z = m.size_m
    m.group("attitude control", "ADCS")
    for number, spin in enumerate(wheel_axes, start=1):
        # Each wheel sits on the side its spin axis points to, so the four lean outwards.
        place = (0.11 + math.copysign(0.115, spin[0]), math.copysign(0.24, spin[1]), 0.36)
        m.rod(f"reaction wheel {number}", 0.200, 0.055, place, spin, color=ANODISED, mass_kg=3.0, segments=40)
        m.rod(f"reaction wheel {number} rim", 0.150, 0.0665, place, spin, color=SILVER, segments=40)
    for label, size, place in (("x", (0.25, 0.035, 0.035), (-0.20, -0.33, 0.27)),
                               ("y", (0.035, 0.25, 0.035), (-0.33, -0.10, 0.27)),
                               ("z", (0.035, 0.035, 0.25), (-0.33, 0.33, 0.0))):
        m.box(f"torque rod {label}", size, place, color=COPPER, mass_kg=0.5)
    m.box("IMU", (0.10, 0.10, 0.09), (0.11, 0.0, 0.29), color=ALODINE, mass_kg=0.8)
    m.box("star tracker electronics", (0.10, 0.10, 0.04), (-0.12, 0.15, 0.265), color=ANODISED, mass_kg=0.45)
    # The tracker on the zenith face, on its bracket, clear of the ring and the wings.
    look = np.asarray(_unit(tracker_boresight))
    base = np.asarray(m.on_face("+x", (0.24, 0.33), 0.0))
    m.box("star tracker bracket", (0.05, 0.10, 0.10), base + np.array([0.025, 0.0, 0.0]), color=SILVER, mass_kg=0.195)
    head = base + np.array([0.05, 0.0, 0.0]) + 0.045 * look
    m.rod("star tracker", 0.092, 0.068, head, look, color=ANODISED, mass_kg=0.313, segments=32)
    m.rod("star tracker baffle", 0.105, 0.06, head + 0.064 * look, look, color=DARK, mass_kg=0.08, segments=32)
    m.rod("star tracker baffle mouth", 0.125, 0.105, head + 0.146 * look, look, color=DARK, mass_kg=0.162, segments=32)
    m.rod("star tracker aperture", 0.113, 0.002, head + 0.199 * look, look, color=BLACK, segments=32)
    places = (("css-1", "+z", (-0.30, 0.32)), ("css-2", "-z", (-0.30, -0.32)), ("css-3", "+x", (-0.34, 0.44)),
              ("css-4", "-x", (0.34, 0.44)), ("css-5", "+y", (0.36, -0.44)), ("css-6", "-y", (-0.36, -0.44)))
    for name, face, offset in places:
        out = axis(face)
        m.rod(f"{name} base", 0.034, 0.010, m.on_face(face, offset, 0.011), out, color=SILVER, segments=24)
        m.rod(name, 0.022, 0.008, m.on_face(face, offset, 0.020), out, color=CELL_BLUE, mass_kg=0.05, segments=24)
    # The magnetometer half a metre from the bus: 0.2 kg with its boom (0.085 to 0.33 kg are published).
    boom, foot = 0.5, np.asarray(m.on_face("-y", (0.33, -0.36), 0.0))
    m.rod("magnetometer boom", 0.016, boom, foot + np.array([0.0, -0.5 * boom, 0.0]), axis("-y"), color=CARBON,
          mass_kg=0.08, segments=16)
    m.rod("magnetometer boom root", 0.034, 0.03, foot + np.array([0.0, -0.021, 0.0]), axis("-y"), color=SILVER,
          segments=24)
    m.box("magnetometer", (0.05, 0.07, 0.035), foot + np.array([0.0, -boom - 0.035, 0.0]), color=ALODINE, mass_kg=0.12)
    m.joints.append(ModelJointConfig("magnetometer boom", parts=["magnetometer boom", "magnetometer"],
                                     origin_b_m=[_tidy(v) for v in foot + np.array([0.0, -0.036, 0.0])],
                                     axis_b=[0.0, 0.0, 1.0], stowed_angle_deg=-90.0))


def _power_and_data(m: Satellite) -> None:
    """The power and data module (-z), the radio's antennas and the
    harness (10 kg, 7 % of the dry mass: an estimate)."""
    floor = -_SHELF_Z_M - 0.01  # [m] the units hang from the shelf's lower side
    m.group("power and data", "power")
    m.box("PCDU", (0.249, 0.147, 0.123), (0.16, 0.24, floor - 0.0615), color=ANODISED, mass_kg=4.0)
    m.group("battery", "power")
    for k, sy in ((1, 0.045), (2, -0.108)):  # two 150 Wh packs: 300 Wh, 28 V
        m.box(f"battery {k}", (0.144, 0.147, 0.086), (0.17, sy, floor - 0.056), color=AMBER, mass_kg=2.0)
    m.group("power and data", "OBC")
    m.box("OBC", (0.205, 0.180, 0.050), (-0.085, 0.24, floor - 0.025), color=ALODINE, mass_kg=2.0)
    m.box("GNSS receiver", (0.10, 0.08, 0.03), (-0.26, 0.25, floor - 0.015), color=ANODISED, mass_kg=0.25)
    m.rod("GNSS antenna", 0.075, 0.018, m.on_face("+x", (-0.24, 0.33), 0.015), axis("+x"), color=WHITE, mass_kg=0.05,
          segments=32)
    m.group("power and data", "comms")
    m.box("S-band transceiver", (0.16, 0.095, 0.06), (-0.20, -0.25, floor - 0.03), color=ANODISED, mass_kg=1.45)
    m.box("S-band patch ground plane", (0.004, 0.13, 0.13), m.on_face("-x", (-0.25, 0.34), 0.008), color=SILVER)
    m.rod("S-band patch", 0.080, 0.006, m.on_face("-x", (-0.25, 0.34), 0.013), axis("-x"), color=WHITE, mass_kg=0.05,
          segments=32)
    for k, across in ((1, 0.20), (2, 0.28)):  # the umbilical to the launcher and the test connector
        m.box(f"skin connector {k}", (0.012, 0.05, 0.11), m.on_face("+x", (across, -0.36), 0.012), color=SILVER)
        m.box(f"skin connector {k} pins", (0.004, 0.028, 0.085), m.on_face("+x", (across, -0.36), 0.020), color=BLACK)
    m.group("harness", "harness")
    for k, (size, place, mass) in enumerate((
            ((0.02, 0.60, 0.02), (0.355, 0.0, 0.255), 1.0), ((0.02, 0.60, 0.02), (0.02, 0.0, -0.42), 2.5),
            ((0.50, 0.02, 0.02), (0.02, 0.36, -0.20), 1.25), ((0.50, 0.02, 0.02), (0.02, -0.36, 0.20), 1.25),
            ((0.02, 0.02, 0.40), (0.33, 0.33, 0.0), 0.75), ((0.02, 0.02, 0.40), (0.33, -0.33, 0.0), 1.25),
            ((0.50, 0.02, 0.02), (0.02, -0.36, -0.20), 2.0)), start=1):
        m.box(f"harness {k}", size, place, color=COPPER, mass_kg=mass)


def earth_observation_satellite(wheel_axes, tracker_boresight=(0.8, 0.6, 0.0), *, dry_mass_kg: float = 150.0,
                                size_m=(0.8, 0.8, 1.0), drag_coeff: float = DRAG_COEFF) -> Satellite:
    """The model (module docstring) of a satellite that points -x at
    nadir. ``wheel_axes`` are its reaction wheels' spin axes in the body
    frame."""
    m = Satellite(size_m, dry_mass_kg, drag_coeff=drag_coeff)
    _structure(m)
    _insulation(m)
    _telescope(m)
    _solar_wings(m)
    _attitude_control(m, wheel_axes, tracker_boresight)
    _power_and_data(m)
    m.group("trim masses", "structure")
    m.balance(((0.355, 0.30, 0.42), (0.355, -0.30, -0.42), (-0.355, 0.30, -0.42), (-0.355, -0.30, 0.42)))
    return m


__all__ = ["earth_observation_satellite"]
