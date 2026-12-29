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

"""The payloads of the detailed satellite models: what each satellite is
for. Every function adds one instrument to a :class:`~.kit.Satellite`, its
outside parts at a place on a bus face, its electronics as units inside.

Sizes and masses follow published ones where one was found
(:data:`.kit.PUBLISHED`); the other numbers are estimates, and the comment
at the part says so. The designs are this project's own."""

from __future__ import annotations

import math

import numpy as np

from ..schema.model import ModelJointConfig
from .kit import ALODINE, ANODISED, CARBON, MIRROR, TITANIUM, Satellite, _across
from .stock import BLACK, DARK, SILVER, WHITE, _tidy, _unit, axis

GOLD_FOIL = (0.80, 0.62, 0.22)  # gold-coated reflectors and doors


def telescope(m: Satellite, face: str, *, diameter_m: float, out_m: float, inside_m: float, mass_kg: float,
              offset=(0.0, 0.0), name: str = "telescope", electronics=(0.32, 0.215, 0.165), color=CARBON,
              baffle_m: float = 0.0) -> None:
    """A reflecting telescope looking out of ``face``: ``out_m`` of its tube
    outside, ``inside_m`` in the bus. A sixth of the mass is the tube, a
    seventh the electronics, the rest the optics (estimate; the whole
    follows the published cameras by aperture). ``baffle_m`` adds a
    sunshade in front."""
    m.group("payload", "payload")
    out, base = np.asarray(axis(face)), np.asarray(m.on_face(face, offset))
    tube = m.rod(name, diameter_m, out_m, base + 0.5 * out_m * out, out, color=color, mass_kg=round(mass_kg / 6.0, 2),
                 surface=True, distribution="shell")
    tube.excluded_faces = ["+z", "-z"]  # its ends lie over the bus face, which already counts there
    m.rod(f"{name} optics", diameter_m - 0.02, inside_m, base - (0.5 * inside_m + 0.02) * out, out, color=ANODISED,
          mass_kg=round(mass_kg * (1.0 - 1.0 / 6.0 - 1.0 / 7.0), 2), segments=32)
    size = [diameter_m] * 3
    size["xyz".index(face[1])] = inside_m + 0.02
    m.reserve(base - 0.5 * (inside_m + 0.02) * out, size)
    m.unit(f"{name} electronics", electronics, round(mass_kg / 7.0, 2), color=ALODINE)
    front = base + out_m * out
    m.rod(f"{name} collar", diameter_m + 0.05, 0.015, base + 0.0145 * out, out, color=SILVER, segments=32)
    m.rod(f"{name} front ring", diameter_m + 0.012, 0.018, front - 0.004 * out, out, color=SILVER, segments=32)
    if baffle_m > 0.0:
        m.rod(f"{name} sunshade", 1.10 * diameter_m, baffle_m, front + (0.5 * baffle_m - 0.02) * out, out, color=DARK,
              segments=32)
        front = front + (baffle_m - 0.015) * out
    telescope_front(m, name, face, front, diameter_m)


def telescope_front(m: Satellite, name: str, face: str, front, diameter_m: float, *, gap_m: float = 0.0):
    """What one sees of a telescope from ``front`` [m], the middle of its
    front ring: the dark aperture, the primary mirror (``gap_m`` further
    out than usual) and the secondary mirror on its spider. Returns the
    aperture's part."""
    out, front = np.asarray(axis(face)), np.asarray(front, dtype=float)
    aperture = m.rod(f"{name} aperture", 0.90 * diameter_m, 0.004, front + 0.006 * out, out, color=BLACK, segments=32)
    m.rod(f"{name} primary mirror", 0.72 * diameter_m, 0.002, front + (0.0085 + gap_m) * out, out, color=MIRROR,
          segments=32)
    m.rod(f"{name} mirror bore", 0.25 * diameter_m, 0.002, front + (0.0100 + gap_m) * out, out, color=BLACK, segments=20)
    m.rod(f"{name} secondary mirror", 0.20 * diameter_m, 0.016, front + (0.019 + gap_m) * out, out, color=ANODISED,
          segments=20)
    side = np.zeros(3)
    side[_across(face)[0]] = 1.0
    for k in range(3):
        angle = math.radians(120.0 * k + 90.0)
        radial = math.cos(angle) * side + math.sin(angle) * np.cross(out, side)
        m.strut(f"{name} spider {k + 1}", front + (0.014 + gap_m) * out + 0.10 * diameter_m * radial,
                front + (0.014 + gap_m) * out + 0.45 * diameter_m * radial, 0.007, color=ANODISED, segments=8)
    return aperture


def side_scan_radar(m: Satellite, face: str, along: str, *, panels: int = 5, panel_m=(0.70, 0.70),
                    areal_kg_m2: float = 9.0, offset_m: float = 0.0) -> None:
    """A slot-array radar antenna of ``panels`` panels along ``along`` over
    ``face``: the middle one fixed to the bus, the others folded over the
    bus's sides for launch. 0.7 m panels as published; their mass is an
    estimate (9 kg/m^2 with the feed)."""
    m.group("payload", "payload")
    out, run = np.asarray(axis(face)), np.asarray(axis(along))
    side = np.cross(run, out)
    length, width = panel_m
    base = np.asarray(m.on_face(face)) + 0.055 * out + offset_m * side
    half = panels // 2

    def dims(a, b, c):
        return np.abs(run) * a + np.abs(side) * b + np.abs(out) * c

    names: dict[int, list[str]] = {}
    for k in range(-half, half + 1):
        centre = base + k * (length + 0.015) * run
        label = f"radar panel {k + half + 1}"
        part = m.box(label, dims(length, width, 0.022), centre, color=CARBON, surface=True,
                     mass_kg=round(areal_kg_m2 * length * width, 2))
        names[k] = [part.name]
        for j in range(4):  # the slotted waveguides, in four bands
            names[k].append(m.box(f"{label} band {j + 1}", dims(length - 0.03, 0.22 * width, 0.002),
                                  centre + (j - 1.5) * 0.24 * width * side + 0.0125 * out, color=GOLD_FOIL).name)
    for s in (-1, 1):
        m.box(f"radar mount {1 if s < 0 else 2}", dims(0.05, 0.6 * width, 0.03),
              base + s * 0.35 * length * run - 0.0275 * out, color=SILVER, mass_kg=0.6)
        for k in range(1, half + 1):
            edge = base + s * ((k - 0.5) * (length + 0.015)) * run
            for q in (-1, 1):
                m.rod(f"radar hinge {s * k + half + 1}{'a' if q < 0 else 'b'}", 0.018, 0.06,
                      edge + q * 0.35 * width * side - 0.016 * out, side, color=SILVER, mass_kg=0.1, segments=12)
    m.unit("radar transmitter", (0.30, 0.24, 0.12), 12.0, color=ALODINE)  # estimate
    m.unit("radar processor", (0.26, 0.22, 0.12), 7.0, color=ANODISED)  # estimate


def phased_array(m: Satellite, face: str, size_m: float, *, tiles: int = 4, mass_kg: float = 14.0,
                 offset=(0.0, 0.0), name: str = "payload antenna") -> None:
    """A flat electronically steered antenna of ``tiles`` x ``tiles`` tiles
    on ``face`` (mass: estimate, 35 to 40 kg/m^2 with its amplifiers)."""
    m.group("payload", "payload")
    out = np.asarray(axis(face))
    size = [size_m] * 3
    size["xyz".index(face[1])] = 0.05
    m.box(name, size, np.asarray(m.on_face(face, offset)) + 0.0325 * out, color=SILVER, mass_kg=mass_kg, surface=True)
    pitch = 0.96 * size_m / tiles
    for i in range(tiles):
        for j in range(tiles):
            place = (offset[0] + (i - 0.5 * (tiles - 1)) * pitch, offset[1] + (j - 0.5 * (tiles - 1)) * pitch)
            m.plate(f"{name} tile {i * tiles + j + 1}", face, (pitch - 0.012, pitch - 0.012), place, 0.0575, 0.006,
                    color=WHITE)


def laser_terminal(m: Satellite, face: str, offset, look, *, name: str = "laser terminal", mass_kg: float = 12.0) -> None:
    """A laser communication terminal: a two-axis head with an 80 mm
    aperture on ``face``, its controller inside (published sizes; the mass
    is an estimate)."""
    m.group("payload", "payload")
    out, look = np.asarray(axis(face)), np.asarray(_unit(look))
    base = np.asarray(m.on_face(face, offset, 0.0065))
    m.stud(f"{name} base", face, offset, 0.24, 0.045, color=SILVER, mass_kg=round(0.25 * mass_kg, 2), segments=32)
    m.stud(f"{name} azimuth stage", face, offset, 0.20, 0.05, lift_m=0.0515, color=ANODISED,
           mass_kg=round(0.25 * mass_kg, 2), segments=32)
    aside = np.asarray(_unit(np.cross(out, look) if np.linalg.norm(np.cross(out, look)) > 0.1 else axis("+y")))
    centre = base + 0.20 * out
    for k, s in ((1, 1.0), (2, -1.0)):
        m.box(f"{name} fork {k}", np.abs(aside) * 0.035 + (1.0 - np.abs(aside)) * 0.11 + np.abs(out) * 0.06,
              centre + s * 0.11 * aside - 0.025 * out, color=ANODISED, mass_kg=round(0.05 * mass_kg, 2))
    m.rod(f"{name} head", 0.17, 0.24, centre, look, color=WHITE, mass_kg=round(0.4 * mass_kg, 2))
    m.rod(f"{name} aperture ring", 0.12, 0.02, centre + 0.125 * look, look, color=SILVER)
    m.rod(f"{name} aperture", 0.080, 0.004, centre + 0.136 * look, look, color=MIRROR)
    m.unit(f"{name} controller", (0.207, 0.170, 0.158), 5.0, color=ALODINE)  # estimate


def occultation_sounder(m: Satellite, ram: str = "+x", height_m: float = 0.55, offset=(0.0, 0.0)) -> None:
    """A radio occultation sounder: an antenna array on the faces ahead and
    behind, its receiver inside. 30 kg are published for a large one; this
    is a smaller one (estimate: 11 kg)."""
    m.group("payload", "payload")
    for face in (ram, ("-" if ram[0] == "+" else "+") + ram[1]):
        m.plate(f"occultation antenna {face}", face, (0.30, height_m), offset, 0.0065, 0.02, color=SILVER, mass_kg=2.2)
        for k in range(3):
            for j in range(2):
                m.plate(f"occultation antenna {face} patch {2 * k + j + 1}", face, (0.115, 0.15),
                        (offset[0] + (j - 0.5) * 0.14, offset[1] + (k - 1) * height_m / 3.0), 0.0265, 0.005, color=WHITE)
    m.unit("occultation receiver", (0.25, 0.20, 0.12), 6.5, color=ALODINE)


def ion_spectrometer(m: Satellite, face: str, offset) -> None:
    """A neutral and ion mass spectrometer with its inlet at ``face``
    (estimate: 5 kg)."""
    m.group("payload", "payload")
    out = np.asarray(axis(face))
    m.stud("mass spectrometer housing", face, offset, 0.16, 0.05, color=SILVER, mass_kg=1.0, segments=32)
    m.stud("mass spectrometer inlet", face, offset, 0.09, 0.06, lift_m=0.0565, color=GOLD_FOIL, mass_kg=0.4, segments=24)
    m.rod("mass spectrometer aperture", 0.055, 0.003, np.asarray(m.on_face(face, offset, 0.1185)), out, color=BLACK,
          segments=24)
    m.unit("mass spectrometer electronics", (0.20, 0.16, 0.14), 3.6, color=ALODINE)


def ship_tracking(m: Satellite, face: str = "-z", spread_m: float = 0.55) -> None:
    """A ship-tracking (AIS) receiver: four quarter-wave rods, 0.45 m each at
    162 MHz, on the corners of ``face``, and the receiver inside."""
    m.group("payload", "payload")
    out = np.asarray(axis(face))
    i, j = _across(face)
    half = [0.5 * m.size_m[i] - 0.07, 0.5 * m.size_m[j] - 0.07]
    for k, (a, b) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        look = 0.75 * out
        look[i], look[j] = a * spread_m, b * spread_m
        m.group("payload", "payload")
        m.rod_antenna(f"VHF antenna {k}", face, (a * half[0], b * half[1]), 0.45, look)
    m.group("payload", "payload")
    m.unit("ship-tracking receiver", (0.16, 0.10, 0.05), 0.9, color=ALODINE)  # two receivers in a box: estimate


def navigation_camera(m: Satellite, face: str, offset, *, name: str = "navigation camera") -> None:
    """A framing camera of 5.5 kg on ``face``: its housing, its baffle and
    its door (:data:`.kit.PUBLISHED`)."""
    m.group("payload", "payload")
    out = np.asarray(axis(face))
    base = np.asarray(m.on_face(face, offset))
    size = [0.20] * 3
    size["xyz".index(face[1])] = 0.16
    m.box(name, size, base + 0.0865 * out, color=SILVER, mass_kg=3.6)
    m.rod(f"{name} baffle", 0.15, 0.17, base + 0.2515 * out, out, color=DARK, mass_kg=0.6, segments=32)
    m.rod(f"{name} baffle rim", 0.165, 0.012, base + 0.334 * out, out, color=SILVER, segments=32)
    m.rod(f"{name} aperture", 0.128, 0.003, base + 0.342 * out, out, color=BLACK, segments=32)
    m.rod(f"{name} lens", 0.045, 0.003, base + 0.3445 * out, out, color=MIRROR, segments=24)
    m.group("payload", "payload")
    m.unit(f"{name} electronics", (0.16, 0.14, 0.06), 1.3, color=ALODINE)


def high_gain_antenna(m: Satellite, face: str, *, diameter_m: float = 1.13, offset=(0.0, 0.0), look=None,
                      name: str = "high-gain antenna", mast_m: float = 0.16) -> None:
    """A fixed X-band dish on ``face``: 1.13 m and 7.5 kg as published."""
    m.group("payload" if name != "high-gain antenna" else "power and data", "comms")
    out = np.asarray(axis(face))
    base = np.asarray(m.on_face(face, offset))
    vertex = base + mast_m * out
    mass = round(7.5 * (diameter_m / 1.13) ** 2, 2)
    m.reflector(name, vertex, axis(face) if look is None else look, diameter_m, mass_kg=round(0.75 * mass, 2),
                feed_kg=round(0.10 * mass, 2))
    m.rod(f"{name} pedestal", 0.16 * diameter_m, mast_m - 0.02, base + 0.5 * (mast_m - 0.01) * out, out,
          color=CARBON, mass_kg=round(0.15 * mass, 2), segments=24)


def offset_reflector(m: Satellite, name: str, face: str, offset, look, diameter_m: float, *, arm_m: float = 0.35,
                     mass_kg: float = 6.0) -> None:
    """A deployed communications reflector beside ``face`` on an arm, fed
    from the bus (mass with its arm: an estimate, 4 kg/m^2 and the arm)."""
    m.group("payload", "payload")
    out, base = np.asarray(axis(face)), np.asarray(m.on_face(face, offset))
    vertex = base + arm_m * out
    m.reflector(name, vertex, look, diameter_m, mass_kg=round(0.75 * mass_kg, 2), feed=False)
    m.rod(f"{name} hinge", 0.07, 0.10, base + 0.04 * out, np.cross(out, look), color=SILVER,
          mass_kg=round(0.1 * mass_kg, 2), segments=20)
    back = vertex - 0.03 * np.asarray(_unit(look))
    m.strut(f"{name} arm", base + 0.05 * out, back, 0.05, mass_kg=round(0.15 * mass_kg, 2), segments=16)


def feed_horns(m: Satellite, face: str, offsets, *, name: str = "feed horn", size_m: float = 0.12) -> None:
    """Feed horns on ``face``: each a horn with its waveguide."""
    m.group("payload", "payload")
    out = np.asarray(axis(face))
    for k, offset in enumerate(offsets, start=1):
        base = np.asarray(m.on_face(face, offset, 0.0065))
        m.rod(f"{name} {k} waveguide", 0.55 * size_m, 0.06, base + 0.03 * out, out, color=ANODISED, mass_kg=0.3,
              segments=16)
        m.add(f"{name} {k}", "cone", {"base_diameter": size_m, "height": 1.5 * size_m},
              base + (0.05 + 0.75 * size_m) * out, direction=-out, color=SILVER, segments=20)
        m.rod(f"{name} {k} aperture", 0.90 * size_m, 0.002, base + (0.0515 + 1.5 * size_m) * out, out, color=BLACK,
              segments=20)


def sun_observatory(m: Satellite, *, mass_kg: float = 24.0, along: str = "x") -> None:
    """Two Sun instruments in the middle of the +z face of a Sun-pointing
    satellite: a pair of ultraviolet telescopes with their open doors, side
    by side along ``along``, and an X-ray monitor (estimates). Their size
    follows their mass."""
    m.group("payload", "payload")
    out = np.array([0.0, 0.0, 1.0])
    side = np.asarray(axis(f"+{along}"))
    size = min(0.15 * (mass_kg / 30.0) ** (1.0 / 3.0), 0.22)  # [m] each tube
    for k, s in ((1, -1.0), (2, 1.0)):
        base = np.asarray(m.on_face("+z")) + 0.68 * size * s * side
        m.rod(f"ultraviolet telescope {k}", size, 1.1 * size, base + 0.55 * size * out, out, color=WHITE,
              mass_kg=round(0.10 * mass_kg, 2), segments=32)
        front = base + 1.1 * size * out
        m.rod(f"ultraviolet telescope {k} rim", size + 0.012, 0.014, front - 0.003 * out, out, color=SILVER, segments=32)
        m.rod(f"ultraviolet telescope {k} filter", 0.8 * size, 0.002, front + 0.0055 * out, out, color=GOLD_FOIL,
              segments=32)
        m.rod(f"ultraviolet telescope {k} door", size, 0.008,
              front + s * (0.70 * size) * side + 0.47 * size * out, 0.94 * s * side - 0.34 * out, color=SILVER, mass_kg=0.2, segments=32)
        depth = min(1.6 * size, 0.5 * m.size_m[2] - m.shelf_m - 0.05)  # [m]
        m.rod(f"ultraviolet telescope {k} optics", size - 0.01, depth, base - (0.02 + 0.5 * depth) * out, out,
              color=ANODISED, mass_kg=round(0.18 * mass_kg, 2), segments=32)
        m.reserve(base - 0.5 * (0.02 + depth) * out, (size, size, depth + 0.02))
    if along == "x":
        place = (0.0, 0.5 * size + 0.10)
    else:
        place = (0.0, -(1.18 * size + 0.13))
    m.plate("X-ray monitor", "+z", (0.12, 0.09), place, 0.0065, 0.07, color=ALODINE, mass_kg=1.6)
    for k in (1, 2, 3):
        m.stud(f"X-ray monitor window {k}", "+z", (place[0] + 0.035 * (k - 2), place[1]), 0.022, 0.004, lift_m=0.0765,
               color=BLACK, segments=16)
    m.unit("Sun instruments electronics", (0.26, 0.20, 0.12), round(0.30 * mass_kg, 2), color=ALODINE)


def retroreflectors(m: Satellite, face: str = "-z", offset=(0.0, 0.0)) -> None:
    """A laser ranging target: corner-cube reflectors on a low dome, eight
    around one (estimate: 2 kg)."""
    m.group("payload", "payload")
    out = np.asarray(axis(face))
    centre = np.asarray(m.on_face(face, offset, 0.0065))
    m.rod("laser reflector plate", 0.30, 0.014, centre + 0.007 * out, out, color=SILVER, mass_kg=1.2, segments=40)
    m.rod("laser reflector 1", 0.045, 0.03, centre + 0.029 * out, out, color=MIRROR, mass_kg=0.09, segments=16)
    i, j = _across(face)
    for k in range(8):
        angle = math.radians(45.0 * k)
        radial = np.zeros(3)
        radial[i], radial[j] = math.cos(angle), math.sin(angle)
        look = _unit(0.8 * out + 0.6 * radial)
        m.rod(f"laser reflector {k + 2}", 0.045, 0.03, centre + 0.10 * radial + 0.024 * out, look, color=MIRROR,
              mass_kg=0.09, segments=16)


def rendezvous_sensors(m: Satellite, face: str = "+x") -> None:
    """The sensors of a satellite that meets another one: a scanning lidar,
    two docking cameras with their lamps, and a capture ring (estimates)."""
    m.group("payload", "payload")
    out = np.asarray(axis(face))
    lidar = (0.0, 0.38)
    m.plate("lidar", face, (0.24, 0.18), lidar, 0.0065, 0.14, color=SILVER, mass_kg=8.0)
    for k, a in ((1, -0.055), (2, 0.055)):
        m.stud(f"lidar window {k}", face, (lidar[0] + a, lidar[1]), 0.08, 0.004, lift_m=0.1465, color=BLACK)
    for k, a in ((1, -0.34), (2, 0.34)):
        m.plate(f"docking camera {k}", face, (0.09, 0.09), (a, 0.30), 0.0065, 0.07, color=ANODISED, mass_kg=0.9)
        m.stud(f"docking camera {k} baffle", face, (a, 0.30), 0.06, 0.05, lift_m=0.0765, color=DARK, mass_kg=0.1)
        m.stud(f"docking camera {k} lens", face, (a, 0.30), 0.045, 0.002, lift_m=0.1267, color=MIRROR)
        m.stud(f"docking lamp {k}", face, (a, 0.19), 0.045, 0.03, color=WHITE, mass_kg=0.2, segments=16)
    m.stud("capture ring", face, (0.0, -0.12), 0.46, 0.09, color=ANODISED, mass_kg=5.0, segments=40)
    m.stud("capture ring opening", face, (0.0, -0.12), 0.38, 0.002, lift_m=0.0967, color=DARK, segments=40)
    for k in range(3):
        angle = math.radians(120.0 * k + 30.0)
        a, b = 0.21 * math.cos(angle), 0.21 * math.sin(angle) - 0.12
        size = [0.06, 0.06]
        m.plate(f"capture petal {k + 1}", face, size, (a, b), 0.0965, 0.07, color=SILVER, mass_kg=0.4)
    m.unit("rendezvous computer", (0.24, 0.20, 0.12), 6.0, color=ALODINE)
    m.group("payload", "payload")
    m.rod("capture ring latch", 0.05, 0.03, np.asarray(m.on_face(face, (0.0, -0.12), 0.115)), out, color=TITANIUM,
          segments=16)


def space_physics(m: Satellite, *, boom_m: float = 2.4) -> None:
    """The instruments of a satellite that crosses the radiation belts: a
    search coil on a long boom, four wire antennas for electric fields, two
    particle telescopes (estimates)."""
    m.group("payload", "payload")
    x, y, z = (0.5 * v for v in m.size_m)
    m.rod("search coil boom root", 0.05, 0.05, (-x - 0.0315, 0.0, 0.3 * z), (-1, 0, 0), color=SILVER, segments=16)
    m.rod("search coil boom", 0.030, boom_m, (-x - 0.06 - 0.5 * boom_m, 0.0, 0.3 * z), (-1, 0, 0), color=CARBON,
          mass_kg=2.2, segments=12)
    tip = np.array([-x - 0.06 - boom_m, 0.0, 0.3 * z])
    for label, look in (("x", (1, 0, 0)), ("y", (0, 1, 0)), ("z", (0, 0, 1))):
        m.rod(f"search coil {label}", 0.022, 0.26, tip + np.array([-0.03, 0.0, 0.0]), look, color=ALODINE, mass_kg=0.25,
              segments=12)
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        foot = np.array([sx * (x - 0.12), sy * (y - 0.12), -z])
        look = np.asarray(_unit((sx, sy, -0.35)))
        m.rod(f"wire antenna {k} reel", 0.09, 0.07, foot + np.array([0.0, 0.0, -0.043]), (0, 0, 1), color=ANODISED,
              mass_kg=0.8, segments=16)
        m.rod(f"wire antenna {k}", 0.008, 2.0, foot + np.array([0.0, 0.0, -0.05]) + 1.03 * look, look, color=SILVER,
              mass_kg=0.12, segments=8)
    for k, a in ((1, -0.30), (2, 0.30)):
        m.plate(f"particle telescope {k}", "+x", (0.16, 0.14), (a, 0.55 * z), 0.0065, 0.12, color=ALODINE, mass_kg=3.0)
        m.stud(f"particle telescope {k} collimator", "+x", (a, 0.55 * z), 0.09, 0.06, lift_m=0.1265, color=DARK,
               mass_kg=0.3)
        m.stud(f"particle telescope {k} window", "+x", (a, 0.55 * z), 0.065, 0.002, lift_m=0.1867, color=GOLD_FOIL)
    m.unit("wave analyser", (0.28, 0.22, 0.14), 8.0, color=ALODINE)
    m.unit("particle instrument electronics", (0.24, 0.20, 0.12), 6.0, color=ALODINE)


def sunshield(m: Satellite, face: str, size_m, *, layers: int = 3, gap_m: float = 0.07, mass_kg: float = 14.0,
              standoff_m: float = 0.18, shift=(0.0, 0.0)) -> None:
    """A sunshield of ``layers`` membranes beyond ``face`` on a frame of
    four spars: the outermost is the one in the surface model (estimate)."""
    m.group("payload", "payload")
    out = np.asarray(axis(face))
    i, j = _across(face)
    base = np.asarray(m.on_face(face, shift))
    for k in range(layers):
        size = [0.004] * 3
        size[i], size[j] = size_m[0] - 0.10 * (layers - 1 - k), size_m[1] - 0.10 * (layers - 1 - k)
        layer = m.box(f"sunshield layer {k + 1}", size, base + (standoff_m + k * gap_m) * out,
                      color=(WHITE, GOLD_FOIL, SILVER)[k % 3], mass_kg=round(0.16 * mass_kg, 2),
                      surface=k == layers - 1)
        layer.distribution = "solid"
    for k, (a, b) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        foot = np.asarray(m.on_face(face, (0.38 * a * m.size_m[i], 0.38 * b * m.size_m[j])))
        tip = base + (standoff_m - 0.02) * out
        tip[i] += 0.46 * a * size_m[0]
        tip[j] += 0.46 * b * size_m[1]
        m.strut(f"sunshield spar {k}", foot, tip, 0.035, mass_kg=round(0.11 * mass_kg, 2))
    mass = round(mass_kg - layers * round(0.16 * mass_kg, 2) - 4 * round(0.11 * mass_kg, 2), 3)
    m.rod("sunshield hub", 0.30, standoff_m - 0.01, np.asarray(m.on_face(face)) + 0.5 * standoff_m * out, out,
          color=SILVER, mass_kg=max(mass, 0.0), segments=32)


def ranging_instrument(m: Satellite, face: str, offset=(0.0, 0.0)) -> None:
    """The ranging link of a formation: a K-band horn towards the other
    satellite and a laser beside it (estimates)."""
    feed_horns(m, face, (offset,), name="ranging horn", size_m=0.17)
    a, b = offset
    for k, side in ((1, -0.20), (2, 0.20)):
        m.plate(f"ranging laser {k}", face, (0.09, 0.09), (a + side, b), 0.0065, 0.05, color=ANODISED, mass_kg=1.2)
        m.stud(f"ranging laser {k} lens", face, (a + side, b), 0.05, 0.003, lift_m=0.0565, color=MIRROR)
    m.unit("ranging processor", (0.26, 0.22, 0.12), 9.0, color=ALODINE)
    m.unit("accelerometer", (0.22, 0.22, 0.20), 9.0, color=GOLD_FOIL, bays="tmb")  # 9 kg: estimate


def _segment_joint(m: Satellite, name: str, parts: list, origin, axis_b) -> None:
    """The joint that says which ``parts`` the arm's or boom's segment
    ``name`` moves in Results › 3D View (decision MB-37)."""
    m.joints.append(ModelJointConfig(name=name, parts=[part.name for part in parts],
                                     origin_b_m=[_tidy(float(v)) for v in origin], axis_b=[_tidy(float(v)) for v in axis_b]))


def robotic_arm(m: Satellite, segments, face: str = "-x", *, fingers_at_m: float = 0.0) -> None:
    """A robotic arm of three hinged ``segments`` (upper arm, forearm,
    gripper; ``SpacecraftConfig.hinged_segments``) on ``face``, drawn
    straight out from it, as with every joint at zero. The upper arm is two
    tubes beside each other, so the forearm folds in between them. The
    masses are the segments' own, so only the foot on the bus counts here.
    ``fingers_at_m``: how far the fingers reach past the port. All sizes are
    estimates."""
    out = np.asarray(axis(face))
    side = np.asarray(segments[0].joint_axis_b, dtype=float)  # the hinge lines, all along one axis
    side = np.abs(side / np.linalg.norm(side))
    across = np.cross(side, out)
    joints = [np.asarray(segment.joint_position_b_m, dtype=float) for segment in segments]
    tip = 2.0 * np.asarray(segments[-1].center_of_mass_b_m, dtype=float) - joints[-1]
    upper, fore, grip = (segment.name for segment in segments)
    m.group("robotic arm", "payload")
    foot = float(joints[0] @ out) - m.half(face)  # [m] from the face to the shoulder
    m.rod("arm foot plate", 0.26, 0.02, joints[0] - (foot - 0.0165) * out, out, color=SILVER, mass_kg=1.5, segments=32)
    m.rod("arm foot", 0.14, foot - 0.10, joints[0] - (0.5 * foot + 0.03) * out, out, color=ANODISED, mass_kg=2.5, segments=32)

    def drawn(name: str, diameter_m: float, start, end, color):
        return m.rod(name, diameter_m, float(np.linalg.norm(end - start)), 0.5 * (start + end), end - start, color=color,
                     segments=24, counts=False, surface=False)

    moved = [drawn(f"{upper} shoulder drive", 0.13, joints[0] - 0.14 * side, joints[0] + 0.14 * side, ANODISED),
             *(drawn(f"{upper} tube {k}", 0.06, joints[0] + s * 0.10 * side, joints[1] + s * 0.10 * side, WHITE)
               for k, s in ((1, 1.0), (2, -1.0))),
             drawn(f"{upper} elbow drive", 0.11, joints[1] - 0.14 * side, joints[1] + 0.14 * side, ANODISED)]
    _segment_joint(m, upper, moved, joints[0], segments[0].joint_axis_b)
    moved = [drawn(f"{fore} tube", 0.08, joints[1] + 0.055 * out, joints[2], WHITE),
             drawn(f"{fore} wrist drive", 0.10, joints[2] - 0.07 * side, joints[2] + 0.07 * side, ANODISED)]
    _segment_joint(m, fore, moved, joints[1], segments[1].joint_axis_b)
    palm = tip - 0.05 * out
    moved = [drawn(f"{grip} body", 0.12, joints[2] + 0.05 * out, palm, SILVER),
             drawn(f"{grip} camera", 0.05, palm - 0.09 * out + 0.085 * across, palm - 0.02 * out + 0.085 * across, DARK)]
    for k in range(3):
        angle = math.radians(120.0 * k)
        place = 0.052 * (math.cos(angle) * across + math.sin(angle) * side)
        moved.append(drawn(f"{grip} finger {k + 1}", 0.016, palm + place, tip + fingers_at_m * out + place, TITANIUM))
    _segment_joint(m, grip, moved, joints[2], segments[2].joint_axis_b)


def camera_boom(m: Satellite, segments, face: str, offset, *, length_m: float = 0.95) -> None:
    """A telescopic boom of two sliding ``segments``
    (``SpacecraftConfig.sliding_segments``) that lies along ``face`` and
    carries an inspection camera at its end, drawn retracted. The masses of
    the stages are the segments' own; the outer tube counts here. All sizes
    are estimates."""
    along = np.asarray(segments[0].joint_axis_b, dtype=float)
    along = along / np.linalg.norm(along)
    middle = np.asarray(m.on_face(face, offset, 0.0775))
    m.group("camera boom", "payload")
    m.rod("boom outer tube", 0.142, length_m, middle, along, color=CARBON, mass_kg=2.4, segments=32)
    first, second = (segment.name for segment in segments)
    for name, diameter_m, reach_m in ((first, 0.11, 0.51), (second, 0.08, 0.53)):
        stage = m.rod(f"{name} tube", diameter_m, length_m + 2.0 * (reach_m - 0.5), middle, along, color=SILVER,
                      segments=32, counts=False, surface=False)
        moved = [stage]
        if name == second:
            head = middle + (0.5 * length_m + 0.09) * along
            moved.append(m.box(f"{name} camera head", (0.12, 0.12, 0.12), head, color=ANODISED, counts=False, surface=False))
            look = np.asarray(axis(face)) * -1.0
            moved.append(m.rod(f"{name} camera lens", 0.06, 0.02, head + 0.07 * look, look, color=MIRROR, segments=24,
                               counts=False, surface=False))
        _segment_joint(m, name, moved, middle, along)


def grapple_fixture(m: Satellite, face: str, height_m: float = 0.05) -> None:
    """What the gripper of another satellite holds: a knob in the middle of
    ``face``, its top ``height_m`` off it (an estimate)."""
    m.group("structure", "structure")
    m.stud("grapple fixture", face, (0.0, 0.0), 0.05, height_m - 0.0165, color=TITANIUM, mass_kg=0.5)
    m.stud("grapple fixture knob", face, (0.0, 0.0), 0.08, 0.010, lift_m=height_m - 0.010, color=TITANIUM, mass_kg=0.2)
