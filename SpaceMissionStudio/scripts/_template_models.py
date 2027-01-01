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

"""The satellites of the bundled templates (decisions SM-1 to SM-4): one per
spacecraft, after the mission the template describes, built with
:mod:`spacemissionstudio.model3d.kit`. The templates about the 3D model
itself have theirs in ``scripts/_template_special_models.py``.

``scripts/_generate_templates.py`` calls :func:`attach` for every template
it writes, so a regenerated template keeps its model. A spacecraft that
already has a model keeps it. The parts add up to the dry mass that the
template states, and the inertia follows from them: a template's
description is written after its run with this model.

Run directly (``python3 scripts/_template_models.py``) to add the models to
the template files in place: each file is read, given its models, applied
and saved again, so nothing else in it changes (the generator does not
reproduce every orbit to the last bit, see ``docs/changes.md``).
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.model3d.kit import ALODINE, ANODISED, CARBON, MIRROR, Satellite
from spacemissionstudio.model3d.payloads import (GOLD_FOIL, camera_boom, feed_horns, grapple_fixture,
                                                 high_gain_antenna, ion_spectrometer,
                                                 laser_terminal, navigation_camera, occultation_sounder,
                                                 offset_reflector, phased_array, ranging_instrument,
                                                 rendezvous_sensors, retroreflectors, robotic_arm, ship_tracking,
                                                 side_scan_radar, space_physics, sun_observatory, sunshield,
                                                 telescope)
from spacemissionstudio.model3d.satellites import PYRAMID, preset_payload, services, sun_pointing_satellite
from spacemissionstudio.model3d.smallsat import earth_observation_satellite
from spacemissionstudio.model3d.stock import BLACK, DARK, SILVER, _tidy, axis
from spacemissionstudio.schema.arms import all_segments
from spacemissionstudio.schema.model import ModelJointConfig, MountConfig, MountedEquipmentConfig

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"

# The templates' own facet models (engine.facets.box_facets) use Cd 3.0.
_FACET_CD = 3.0  # [-]


def bus_size(sc, mass_kg: float | None = None) -> tuple[float, float, float]:
    """The box (x, y, z) [m] whose solid inertia at ``mass_kg`` (the dry
    mass by default) is the spacecraft's typed inertia diagonal, to the
    nearest centimetre."""
    if sc.model is not None:  # a model to replace: its bus has the size already
        bus = next(part for part in sc.model.parts if part.name == "bus")
        return tuple(bus.dimensions_m[axis_name] for axis_name in "xyz")
    mass = sc.dry_mass_kg if mass_kg is None else mass_kg
    ixx, iyy, izz = (sc.inertia_kg_m2[k] for k in (0, 4, 8))
    squares = (6.0 * (iyy + izz - ixx) / mass, 6.0 * (ixx + izz - iyy) / mass, 6.0 * (ixx + iyy - izz) / mass)
    return tuple(round(math.sqrt(max(v, 0.01)), 2) for v in squares)


def _hub_mass(sc) -> float:
    return sc.dry_mass_kg - sum(part.mass_kg for part in [*sc.solar_arrays, *all_segments(sc)])


# -- shared by several designs --------------------------------------------------------------------------------------
def _wheels(sc) -> list:
    """The wheels of the spacecraft on their spin axes; a pyramid for one
    without a wheel in its scenario (its attitude is ideal or not flown)."""
    return [a.params["gsHat_B"] for a in sc.actuators if a.kind == "reaction_wheel"] or list(PYRAMID)


def _satellite(sc, **options) -> Satellite:
    mass = _hub_mass(sc)
    return Satellite(bus_size(sc, mass), mass, **options)


def _corner_thrusters(m, face: str, spread_m: float, thrust=None) -> None:
    """Four 1 N thrusters on ``face`` around its middle."""
    out = axis(face)
    for k, (a, b) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        m.thruster_1n(f"thruster {k}", m.on_face(face, (a * spread_m, b * spread_m)),
                      thrust or tuple(-v for v in out))


def _hydrazine(m, tank_m: float, feed_kg: float = 3.0, position=(0.0, 0.0, 0.0)) -> None:
    m.tank(tank_m, position)
    m.feed_system(feed_kg)


def _hosted(m, kilograms, size=(0.36, 0.30, 0.24), name: str = "payload unit") -> None:
    """Payload units inside the bus, each of so many kilograms (estimate)."""
    m.group("payload", "payload")
    for k, mass in enumerate(kilograms, start=1):
        m.unit(f"{name} {k}", size, mass, color=(0.45, 0.52, 0.58))


def _wings(m, normal: str, sides, **options) -> None:
    for side in sides:
        m.wing(side, normal, **options)


# -- the 150 kg satellites -------------------------------------------------------------------------------------------
def _micro(sc, *, finish: str = "amber", bottom: float = 0.0, wing=None, **options) -> Satellite:
    """A 0.8 x 0.8 x 1.0 m satellite looking down along -z: two wings along
    y with their cells to +z, the separation ring on +z. ``bottom`` is the
    area [m^2] the payload cuts out of the nadir blanket."""
    m = _satellite(sc, finish=finish)
    services(m, _wheels(sc), **{**dict(
        tracker=("-x", (0.24, 0.0), (-0.6, 0.0, 0.8)), patch=("-z", (0.30, 0.30)), gnss=("+z", (0.32, -0.32)),
        connectors=("-x", (-0.18, 0.0)), magnetometer=("+x", (-0.36, 0.0), (0, 0, 1)),
        openings={("-z", "bottom"): bottom}), **options})
    _wings(m, "+z", ("+y", "-y"), **(wing or dict(panels=2, width_m=0.72, length_m=0.56, cells=(5, 2))))
    return m


def camera_microsat(sc, *, relay: bool = False):
    """A 150 kg imager: a 330 mm camera to the nadir and an X-band
    transmitter; ``relay`` adds a steered dish on the zenith face for a
    link through a relay satellite (template 49)."""
    m = _micro(sc, bottom=0.10, x_band=True, **(dict(ring=("+z", 0.32), magnetometer=("-x", (-0.36, 0.0), (0, 0, 1))) if relay else {}))
    telescope(m, "-z", diameter_m=0.34, out_m=0.20, inside_m=0.20, mass_kg=36.0, offset=(-0.08, -0.06), name="camera")
    feed_horns(m, "-z", ((0.30, 0.02),), name="X-band horn", size_m=0.07)
    _hydrazine(m, 0.327, 2.5)
    _corner_thrusters(m, "+z", 0.24)
    if relay:
        high_gain_antenna(m, "+x", diameter_m=0.45, look=(0.5, 0.0, 0.87), offset=(0.10, 0.0), mast_m=0.20,
                          name="relay antenna")
    return m


def atmosphere_microsat(sc):
    """A 150 kg satellite that measures the air it flies through (the drag
    and lifetime templates): a radio occultation sounder ahead and behind,
    a mass spectrometer facing the flow, an accelerometer, and laser
    reflectors for tracking from the ground."""
    m = _micro(sc, finish="black", tracker=("-z", (-0.24, 0.24), (-0.5, 0.5, -0.7)), connectors=("+z", (-0.32, 0.0)),
               magnetometer=("-z", (0.30, -0.30), (0, 1, 0)), radiators=(("+x", "bottom"), ("-x", "bottom")),
               ring=("+z", 0.32), gnss=("+z", (0.32, 0.0)))
    occultation_sounder(m, "+x", 0.40, offset=(-0.14, 0.24))
    ion_spectrometer(m, "+x", (0.20, 0.12))
    retroreflectors(m, "-z", (0.0, -0.05))
    m.group("payload", "payload")
    m.unit("accelerometer", (0.22, 0.22, 0.20), 9.0, color=GOLD_FOIL, bays="m")
    _hydrazine(m, 0.327, 2.5, position=(-0.18, -0.18, 0.0))
    _corner_thrusters(m, "+z", 0.22)
    _hosted(m, (12.0,), size=(0.26, 0.22, 0.16), name="photometer unit")
    return m


def tracking_microsat(sc):
    """A 150 kg satellite that follows ships by their radio signals: four
    VHF rods around the nadir face and a small camera to check them."""
    m = _micro(sc, finish="white", bottom=0.05, patch=("-z", (0.0, 0.30)), x_band=True)
    ship_tracking(m)
    telescope(m, "-z", diameter_m=0.22, out_m=0.12, inside_m=0.18, mass_kg=14.0, name="camera",
              electronics=(0.20, 0.16, 0.12))
    _hydrazine(m, 0.327, 2.5)
    _corner_thrusters(m, "+z", 0.24)
    _hosted(m, (11.0, 9.0), size=(0.26, 0.22, 0.14), name="signal processor")
    return m


def star_microsat(sc):
    """Template 13's 150 kg satellite, held at a fixed attitude: a star
    photometer behind a sunshade on +x, four wheels on their own axes and a
    fourth torque rod along (1, 1, 0)."""
    m = _micro(sc, tracker=("-x", (0.24, 0.0), (-0.6, 0.0, -0.8)), openings={("+x", "middle"): 0.13},
               magnetometer=("-x", (-0.36, 0.0), (0, 0, 1)), connectors=("-z", (-0.28, 0.0)), ring=("-z", 0.32),
               patch=("-z", (0.30, 0.30)), gnss=("+z", (0.0, 0.0)), radiators=(("-x", "top"), ("-x", "bottom")))
    m.attitude_rod("torque rod 4", (0.7071, 0.7071, 0.0))
    telescope(m, "+x", diameter_m=0.38, out_m=0.16, inside_m=0.42, mass_kg=42.0, name="star photometer", baffle_m=0.22)
    _hosted(m, (6.0,), size=(0.24, 0.20, 0.12), name="signal processor")
    return m


def electric_microsat(sc):
    """A 150 kg satellite with an electric thruster on -x (40's ep-sat, 46)
    and larger wings to feed it; the relay of template 40's drag test, its
    twin, is the same satellite without the thruster."""
    thruster = sc.constant_thrust is not None
    m = _micro(sc, finish="black", tracker=("+x", (0.24, 0.0), (0.6, 0.0, 0.8)), connectors=("+x", (-0.18, 0.0)),
               magnetometer=("+x", (-0.36, 0.0), (0, 0, 1)), radiators=(("+x", "top"), ("+x", "bottom")), x_band=True,
               batteries=3, wing=dict(panels=2, width_m=0.72, length_m=0.70, cells=(5, 2)), bottom=0.06)
    telescope(m, "-z", diameter_m=0.26, out_m=0.14, inside_m=0.18, mass_kg=22.0, name="camera",
              electronics=(0.24, 0.18, 0.12))
    if thruster:
        m.electric_thruster("-x", (0.0, 0.0), mass_kg=2.6)
        m.group("propulsion", "propulsion")
        m.unit("thruster power supply", (0.24, 0.20, 0.12), 6.0)  # estimate
        m.tank(0.25, mass_kg=2.0, name="thruster propellant tank")  # estimate
    else:
        _hosted(m, (9.0,), size=(0.24, 0.20, 0.14), name="reference mass")
    _hosted(m, (12.0,), size=(0.26, 0.22, 0.16), name="signal processor")
    return m


def le_station_keeper(sc):
    """Template 18's 120 kg satellite at 400 km, holding its altitude: long
    wings for its electric thruster on -x and a camera to the nadir."""
    m = _micro(sc, bottom=0.05, wing=dict(panels=2, width_m=0.72, length_m=0.68, cells=(5, 2)),
               tracker=("+x", (0.24, 0.0), (0.6, 0.0, 0.8)), connectors=("+x", (-0.18, 0.0)),
               radiators=(("+x", "top"), ("+x", "bottom")))
    telescope(m, "-z", diameter_m=0.24, out_m=0.14, inside_m=0.18, mass_kg=16.0, name="camera",
              electronics=(0.20, 0.16, 0.12))
    m.electric_thruster("-x", (0.0, 0.0), mass_kg=2.6)
    m.group("propulsion", "propulsion")
    m.unit("thruster power supply", (0.24, 0.20, 0.12), 6.0)  # estimate
    m.tank(0.30, mass_kg=2.8, name="xenon tank")  # estimate
    return m


def nadir_microsat(sc):
    """Template 52's 150 kg satellite, which ends in the orbit frame (-x to
    the nadir): a camera on -x, wings along z, the orbit normal, on small
    solar array drives, their cells up (+x) at drive angle 0."""
    m = _satellite(sc)
    services(m, _wheels(sc), tracker=("+x", (0.24, 0.32), (0.8, 0.6, 0.0)), patch=("-x", (-0.26, 0.34)),
             gnss=("+x", (-0.28, 0.32)), connectors=("+x", (0.0, -0.36)), magnetometer=("-y", (0.33, -0.36), (0, 0, 1)),
             ring=("+x", 0.40), radiators=(("+y", "top"), ("+y", "bottom"), ("-y", "top"), ("-y", "bottom")),
             openings={("-x", "middle"): 0.13}, radiator_share=0.68)
    for array in sc.solar_arrays:
        m.effector_wing(array)
    telescope(m, "-x", diameter_m=0.36, out_m=0.22, inside_m=0.34, mass_kg=46.0, name="camera")
    _hosted(m, (4.0,), size=(0.24, 0.18, 0.10), name="signal processor")
    return m


def velocity_microsat(sc):
    """Template 41's 150 kg satellite in velocity pointing (+y along the
    velocity, +x up): a mass spectrometer and a sounder facing the flow,
    cells on the zenith face and no wings, so its inertia stays compact and
    it points within 0.01 deg without navigation errors."""
    m = _satellite(sc, finish="black", shelf_m=0.21)
    services(m, _wheels(sc), tracker=("+z", (0.20, 0.0), (0.8, 0.0, 0.6)), patch=("-x", (0.24, 0.36)),
             gnss=("+z", (-0.24, 0.24)), connectors=("+z", (-0.22, -0.20)), magnetometer=("-y", (0.33, 0.0), (0, 0, 1)),
             ring=("-z", 0.40), radiators=(("-x", "top"), ("-x", "bottom")), bare=("+x",), openings={}, radiator_share=0.5)
    m.body_panel("+x", (0.62, 0.82), cells=(4, 4))
    occultation_sounder(m, "+y", 0.46, offset=(-0.12, 0.10))
    ion_spectrometer(m, "+y", (0.22, 0.0))
    m.group("payload", "payload")
    m.unit("accelerometer", (0.22, 0.22, 0.20), 9.0, color=GOLD_FOIL, bays="m")
    _hydrazine(m, 0.327, 2.5, position=(-0.16, -0.16, 0.0))
    _corner_thrusters(m, "-z", 0.24)
    _hosted(m, (13.0, 11.0), size=(0.26, 0.22, 0.14), name="photometer unit")
    return m


# -- satellites in Sun-safe pointing (+z to the Sun) --------------------------------------------------------------------
def _face_of(normal, m) -> tuple[str, tuple]:
    """The bus face a sensor's ``normal`` points out of most, and the place
    near its edge the normal leans to."""
    k = max(range(3), key=lambda i: (round(abs(normal[i]), 3), -i))
    face = ("+" if normal[k] > 0.0 else "-") + "xyz"[k]
    offset = []
    for i in (j for j in range(3) if j != k):
        lean = 0.0 if abs(normal[i]) < 1.0e-6 else math.copysign(0.5 * m.size_m[i] - 0.05, normal[i])
        offset.append(lean)
    return face, tuple(offset)


def sun_microsat(sc, *, thermal: bool = False, **options):
    """The 150 kg Sun observatories of 07, 14 and 20: two ultraviolet
    telescopes and an X-ray monitor in the middle of the Sun-facing +z
    side, body-mounted cells on both sides of them, and no wings. The coarse
    sun sensors sit where the scenario's sensors look."""
    sensors = [s for s in sc.sensors if s.kind == "coarse_sun_sensor"]
    odd = any(max(abs(v) for v in s.params["nHat_B"]) < 0.99 for s in sensors)
    m = _satellite(sc, **options)
    services(m, _wheels(sc), tracker=("+x", (0.24, 0.0), (0.6, 0.0, -0.8)), patch=("-z", (0.30, 0.0)),
             gnss=("-z", (-0.30, 0.0)), connectors=("+x", (-0.20, 0.0)), magnetometer=("-y", (0.33, 0.0), (0, 0, 1)),
             ring=("-z", 0.40), radiators=(("-x", "top"), ("-x", "bottom"), ("+x", "bottom")),
             sun_sensors=None if odd else "+z", radiator_share=0.62 if odd else 0.75)
    area = sc.power.panel_area_m2 if sc.power else 0.3  # [m^2]
    for side in (-1.0, 1.0):
        m.body_panel("+z", (0.5 * area / 0.64, 0.64), (0.283 * side, 0.0), cells=(2, 6),
                     name=f"body array {'+' if side > 0 else '-'}x")
    if odd:
        places = []
        for sensor in sensors:
            normal = sensor.params["nHat_B"]
            face, offset = _face_of(normal, m)
            places.append((sensor.name, face, offset, normal))
        m.sun_sensors(places)
    sun_observatory(m, mass_kg=52.0, along="y")
    _hydrazine(m, 0.327, 2.5)
    _corner_thrusters(m, "-z", 0.28)
    if thermal:
        m.group("attitude control", "thermal")
        m.plate("therm-1", "+z", (0.05, 0.05), (0.10, 0.34), 0.0065, 0.012, color=DARK, mass_kg=0.05)
    return m


def sunsafe_microsat(sc, *, area_m2: float = 1.3, sensors: tuple = ()):
    """A 150 kg Sun observatory with two wings (44, 47)."""
    m = sun_pointing_satellite(bus_size(sc), sc.dry_mass_kg, area_m2, wheel_axes=_wheels(sc))
    preset_payload(m)
    if "therm-1" in sensors:
        m.group("attitude control", "thermal")
        m.plate("therm-1", "+z", (0.05, 0.05), (0.33, -0.33), 0.0065, 0.012, color=DARK, mass_kg=0.05)
    return m


def fault_microsat(sc):
    """Template 47's satellites: css-1 on +z, css-2 on -z, the thermal
    sensor on +z and the magnetometer on its boom, as the scenario names
    them."""
    return sunsafe_microsat(sc, sensors=("therm-1",))


def comms_microsat(sc):
    """Template 19's leo-comms-1: 0.4 m^2 of cells on +z, and on +x the
    antenna array it turns to Berlin."""
    m = _satellite(sc, finish="white")
    services(m, _wheels(sc), tracker=("-x", (0.24, 0.0), (-0.6, 0.0, -0.8)), patch=("+x", (0.0, 0.38)),
             gnss=("-z", (0.30, 0.0)), connectors=("-x", (-0.20, 0.0)), magnetometer=("-y", (-0.33, 0.0), (0, 0, 1)),
             ring=("-z", 0.40), radiators=(("+y", "top"), ("+y", "bottom"), ("-y", "bottom")), bare=("+z",), batteries=3,
             x_band=True)
    edge = math.sqrt(sc.power.panel_area_m2)
    m.body_panel("+z", (edge, edge), cells=(5, 5))
    phased_array(m, "+x", 0.52, tiles=4, mass_kg=13.0)
    _hosted(m, (15.0, 13.0), size=(0.26, 0.22, 0.14), name="signal processor")
    _hydrazine(m, 0.327, 2.5)
    _corner_thrusters(m, "-z", 0.28)
    return m


def complete_microsat(sc):
    """Template 23's satellite: the microsatellite preset, its 1.0 m^2 of
    cells on two wings hinged at the top edges. Its units weigh what its
    equipment list says (``_generate_templates``)."""
    m = sun_pointing_satellite(bus_size(sc), sc.dry_mass_kg, sc.power.panel_area_m2, drag_coeff=_FACET_CD,
                               wheel_axes=_wheels(sc))
    preset_payload(m)
    return m


def offset_array_satellite(sc):
    """Template 21's 300 kg satellite: a 2.5 m^2 solar array (1.6 x 1.5625
    m) on a boom, its middle 1.5 m off to +y in the bus's top plane, as the
    template's flat-plate model has it. The units inside sit opposite, so
    the centre of mass stays in the middle of the bus."""
    m = _satellite(sc, drag_coeff=_FACET_CD)
    x, y, z = m.size_m
    services(m, _wheels(sc), tracker=("-x", (-0.32, 0.0), (-0.6, 0.0, -0.8)), patch=("-z", (0.42, 0.42)),
             gnss=("+z", (0.45, -0.45)), connectors=("-x", (0.28, 0.0)), magnetometer=("-y", (0.52, 0.0), (0, 0, 1)),
             ring=("-z", 0.61), wheels="large", batteries=2, large_batteries=True, pcdu_kg=8.0,
             radiators=(("-x", "bottom"), ("+x", "top"), ("+x", "bottom")))
    m.group("solar array", "power")
    length, inner = 2.5 / 1.6, 1.5 - 0.5 * 2.5 / 1.6  # [m]
    m.strut("array boom", (0.0, 0.5 * y + 0.03, 0.5 * z - 0.035), (0.0, inner + 0.1, 0.5 * z - 0.035), 0.05, mass_kg=1.2)
    m.box("array boom root", (0.12, 0.024, 0.09), (0.0, 0.5 * y + 0.0185, 0.5 * z - 0.05), color=SILVER, mass_kg=0.6)
    for k, s in ((1, 1.0), (2, -1.0)):
        m.strut(f"array yoke {k}", (0.0, 0.5 * y + 0.06, 0.5 * z - 0.035), (s * 0.55, inner + 0.12, 0.5 * z - 0.03), 0.03,
                mass_kg=0.5)
    m.add("array", "panel", {"width": 1.6, "length": length, "thickness": 0.03}, (0.0, 1.5, 0.5 * z), color=CARBON,
          mass_kg=9.0, surface=True)  # [m], [kg] 3.6 kg/m^2
    m.array_optics("array")
    m.cell_strings("array", "+z", (0.0, 1.5, 0.5 * z + 0.015), (1.6, length), cells=(8, 3))
    sun_observatory(m, mass_kg=86.0)
    _hydrazine(m, 0.484)
    _corner_thrusters(m, "-z", 0.40)
    _hosted(m, (14.0,), size=(0.26, 0.22, 0.16), name="instrument unit")
    return m


# -- the 300 kg satellites --------------------------------------------------------------------------------------------
def _flexible(sc, normal: str, **options):
    m = _satellite(sc, drag_coeff=_FACET_CD)
    services(m, _wheels(sc), ring=options.pop("ring"), wheels="large", batteries=2, large_batteries=True, pcdu_kg=8.0,
             **options)
    for array in sc.solar_arrays:
        m.effector_wing(array)
    return m


def flexible_wings(sc):
    """Template 27's 300 kg Sun observatory: its two flexible wings (2.4 x
    1.0 m) hinge at the middle of the +-y faces and are effectors of their
    own (solar_arrays), so their parts do not count toward the hub."""
    m = _flexible(sc, "+z", tracker=("+x", (0.36, 0.0), (0.6, 0.0, -0.8)), patch=("-z", (0.43, 0.43)),
                  gnss=("-z", (-0.45, -0.45)), connectors=("+x", (-0.30, 0.0)), ring=("-z", 0.61),
                  magnetometer=("-x", (-0.50, 0.0), (0, 0, 1)), radiators=(("-x", "top"), ("-x", "bottom"), ("+x", "bottom")))
    area = 0.5 * sc.power.panel_area_m2  # [m^2] of body cells on each side of the instruments
    for side in (-1.0, 1.0):
        m.body_panel("+z", (area / 0.9, 0.9), (0.40 * side, 0.0), cells=(3, 8), name=f"body array {'+' if side > 0 else '-'}x")
    sun_observatory(m, mass_kg=84.0, along="y")
    _hydrazine(m, 0.484)
    _corner_thrusters(m, "-z", 0.40)
    _hosted(m, (10.0,), size=(0.26, 0.22, 0.14), name="instrument unit")
    return m


def tracking_wings(sc):
    """Template 51's 300 kg imager in the orbit frame (-x to the nadir): its
    two wings (2.4 x 1.0 m) along the orbit normal, each on a solar array
    drive that stands on the middle of a +-z face (decision SM-11). The
    joints of each drive name its array (decision SAD-11), so Results › 3D
    View turns the wing."""
    m = _flexible(sc, "+x", tracker=("+x", (0.36, 0.50), (0.8, 0.6, 0.0)), patch=("-x", (-0.42, 0.52)),
                  gnss=("+x", (-0.42, 0.50)), connectors=("+x", (0.0, -0.55)), ring=("+x", 0.61),
                  magnetometer=("-y", (0.52, -0.52), (0, 0, 1)), openings={("-x", "middle"): 0.24},
                  radiators=(("+y", "top"), ("+y", "bottom"), ("-y", "top"), ("-y", "bottom")), radiator_share=0.68)
    telescope(m, "-x", diameter_m=0.52, out_m=0.34, inside_m=0.62, mass_kg=80.0, name="camera")
    _hydrazine(m, 0.327, position=(0.0, 0.0, 0.52))
    for k, (a, b) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        m.thruster_1n(f"thruster {k}", m.on_face("+x", (a * 0.38, b * 0.38)), (-1.0, 0.0, 0.0))
    _hosted(m, (10.0,), size=(0.26, 0.22, 0.14), name="signal processor")
    return m


def nadir_imager(sc):
    """Template 06's 300 kg imager (hillPoint: -x looks down): a 480 mm
    telescope on -x and two wings along z, the orbit normal, on solar array
    drives (``solar_arrays``), their cells up (+x) at drive angle 0."""
    m = _satellite(sc)
    services(m, _wheels(sc), tracker=("+x", (0.36, 0.50), (0.8, 0.6, 0.0)), patch=("-x", (-0.42, 0.52)),
             gnss=("+x", (-0.42, 0.50)), connectors=("+x", (0.0, -0.55)), ring=("+x", 0.61),
             magnetometer=("-y", (0.52, -0.52), (0, 0, 1)), openings={("-x", "middle"): 0.24}, wheels="large",
             large_batteries=True, pcdu_kg=8.0, x_band=True, radiator_share=0.68,
             radiators=(("+y", "top"), ("+y", "bottom"), ("-y", "top"), ("-y", "bottom")))
    for array in sc.solar_arrays:
        m.effector_wing(array)
    telescope(m, "-x", diameter_m=0.52, out_m=0.34, inside_m=0.62, mass_kg=80.0, name="camera")
    feed_horns(m, "-x", ((0.44, 0.52),), name="X-band horn", size_m=0.09)
    _hydrazine(m, 0.327, position=(0.0, 0.0, 0.52))
    for k, (a, b) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        m.thruster_1n(f"thruster {k}", m.on_face("+x", (a * 0.38, b * 0.38)), (-1.0, 0.0, 0.0))
    return m


def moon_pointer(sc):
    """Template 15's 300 kg observatory, whose +z looks at the Moon: a
    telescope with a sunshade on +z, wings along y with cells to +x."""
    m = _satellite(sc, finish="black", shelf_m=0.24)
    services(m, _wheels(sc), tracker=("-z", (0.0, 0.45), (0.5, 0.5, -0.7)), patch=("-z", (-0.42, 0.42)),
             gnss=("-x", (0.42, 0.0)), connectors=("-x", (0.0, 0.0)), ring=("-z", 0.61),
             magnetometer=("-x", (-0.50, 0.0), (0, 0, 1)), wheels="large", large_batteries=True, pcdu_kg=8.0,
             openings={("+z", "top"): 0.33}, radiators=(("-x", "top"), ("-x", "bottom")))
    _wings(m, "+x", ("+y", "-y"), panels=2, width_m=1.0, length_m=0.88, cells=(6, 2))
    telescope(m, "+z", diameter_m=0.62, out_m=0.42, inside_m=0.40, mass_kg=86.0, baffle_m=0.30)
    _hydrazine(m, 0.391)
    _corner_thrusters(m, "-z", 0.40)
    return m


def star_telescope(sc, *, tank_m: float = 0.484, large: bool = False):
    """The observatories of 11, 12 and 17, held at a fixed attitude by the
    eight corner thrusters of the scenario: a telescope with a sunshade on
    +x (its bus is 300 kg, or 500 kg with ``large``), wings along y."""
    m = _satellite(sc, finish="white" if large else "amber")
    x, _, z = m.size_m
    services(m, _wheels(sc), tracker=("-x", (0.36, 0.0), (-0.6, 0.0, 0.8)), patch=("-z", (0.45, 0.0)),
             gnss=("+z", (-0.45, 0.0)), connectors=("-x", (-0.30, 0.0)), ring=("-z", 0.61),
             magnetometer=("-x", (0.0, 0.0), (0, 0, 1)), wheels="large", large_batteries=True, batteries=3 if large else 2,
             pcdu_kg=12.0 if large else 8.0, radiators=(("-x", "top"), ("-x", "bottom")), radiator_share=0.70,
             openings={("+x", "middle"): 0.28}, sensor_inset_m=0.14)
    _wings(m, "+z", ("+y", "-y"), panels=2, width_m=1.0, length_m=0.95, cells=(6, 2))
    for thruster in (a for a in sc.actuators if a.kind == "thruster"):
        # The bracket carries the nozzle clear of the bus's edge; the scenario gives the corner itself.
        at, push = np.asarray(thruster.params["r_B"], dtype=float), np.asarray(thruster.params["tHat_B"], dtype=float)
        side = np.where(np.abs(push) > 0.5, 0.0, np.sign(at))
        m.thruster_1n(thruster.name, at - 0.055 * side, push)
    telescope(m, "+x", diameter_m=0.62 if large else 0.54, out_m=0.30, inside_m=0.50 if large else 0.46,
              mass_kg=125.0 if large else 68.0, baffle_m=0.36)
    # Two tanks beside the telescope in the end bays would not fit, so one hangs behind it.
    m.tank(tank_m, (-0.30, 0.0, 0.0))
    m.feed_system(4.0)
    if large:
        _hosted(m, (34.0, 32.0), name="instrument unit")
    else:
        _hosted(m, (12.0,), size=(0.26, 0.22, 0.14), name="instrument unit")
    return m


# -- the 330 to 500 kg satellites ----------------------------------------------------------------------------------------
def _large(sc, *, finish: str = "amber", **options) -> Satellite:
    m = _satellite(sc, finish=finish)
    services(m, _wheels(sc), **{**dict(
        tracker=("-x", (0.36, 0.0), (-0.6, 0.0, 0.8)), patch=("-z", (0.45, 0.45)), gnss=("+z", (0.45, -0.45)),
        connectors=("-x", (-0.30, 0.0)), ring=("+z", 0.61), magnetometer=("+x", (-0.50, 0.0), (0, 0, 1)),
        wheels="large", large_batteries=True, batteries=3, pcdu_kg=12.0), **options})
    return m


def radar_satellite(sc):
    """The 500 kg radar satellite of 01 and 09: an active antenna of five
    0.7 m panels along the flight direction under the nadir face (-z),
    wings along y with their cells up."""
    m = _large(sc, x_band=True, gnss=("+z", (0.0, -0.45)), patch=("-x", (0.0, -0.52)), radiators=(("-y", "bottom"), ("+y", "bottom"), ("-x", "top")),
               magnetometer=("+x", (-0.50, 0.30), (0, 0, 1)))
    _wings(m, "+z", ("+y", "-y"), panels=2, width_m=1.0, length_m=1.05, cells=(6, 2))
    side_scan_radar(m, "-z", "+x", areal_kg_m2=34.0)
    feed_horns(m, "-z", ((0.0, 0.50),), name="X-band horn", size_m=0.09)
    _hydrazine(m, 0.484, 4.0)
    _corner_thrusters(m, "+z", 0.42)
    _hosted(m, (40.0, 40.0), name="radar power unit")
    return m


def explorer(sc):
    """Template 02's 500 kg satellite on a long ellipse through the
    radiation belts: a search coil on a 2.4 m boom, four wire antennas, two
    particle telescopes, and the main engine inside its separation ring."""
    m = _large(sc, finish="black", ring=("-z", 0.66), gnss=("+z", (0.45, -0.45)), patch=("+z", (-0.45, 0.45)),
               tracker=("+z", (0.36, 0.36), (0.5, 0.5, 0.7)), magnetometer=("+x", (0.0, 0.0), (0, 0, 1)),
               connectors=("+x", (-0.35, 0.0)), radiators=(("-x", "bottom"), ("+x", "bottom")))
    _wings(m, "+z", ("+y", "-y"), panels=2, width_m=1.0, length_m=1.05, cells=(6, 2))
    space_physics(m)
    m.main_engine("-z")
    m.tank(0.589)
    m.feed_system(7.0)
    _corner_thrusters(m, "-z", 0.42)
    _hosted(m, (42.0, 40.0, 36.0, 26.0), name="instrument unit")
    return m


def transfer_satellite(sc):
    """Template 08's 500 kg communications satellite, which raises its own
    orbit: an antenna array and a laser terminal on +z, the main engine
    inside the separation ring on -z."""
    m = _large(sc, finish="white", ring=("-z", 0.66), gnss=("+x", (0.40, 0.0)), patch=("+z", (0.50, -0.50)),
               magnetometer=None, connectors=("-x", (-0.30, 0.0)), openings={},
               radiators=(("+x", "top"), ("+x", "bottom"), ("-x", "top"), ("-x", "bottom")))
    _wings(m, "+x", ("+y", "-y"), panels=3, width_m=1.1, length_m=0.88, cells=(6, 2))
    phased_array(m, "+z", 0.78, tiles=4, mass_kg=32.0, offset=(0.0, -0.14))
    laser_terminal(m, "+z", (0.0, 0.42), (0.5, 0.6, 0.6))
    m.main_engine("-z")
    m.tank(0.589)
    m.feed_system(7.0)
    _corner_thrusters(m, "-z", 0.42)
    _hosted(m, (42.0, 42.0, 38.0), name="transponder unit")
    return m


def rendezvous_satellite(sc):
    """Template 16's 330 kg satellite, which flies to a given point: lidar,
    docking cameras and a capture ring on +x, the main engine on -z."""
    m = _large(sc, ring=("-z", 0.66), batteries=2, pcdu_kg=8.0, magnetometer=None, patch=("+z", (0.45, 0.45)),
               openings={}, radiators=(("-x", "top"), ("-x", "bottom")))
    _wings(m, "+z", ("+y", "-y"), panels=2, width_m=1.0, length_m=0.95, cells=(6, 2))
    rendezvous_sensors(m, "+x")
    m.main_engine("-z")
    m.tank(0.589)
    m.feed_system(7.0)
    _corner_thrusters(m, "-z", 0.42)
    _hosted(m, (30.0, 28.0), name="payload unit")
    return m


def servicing_platform(sc):
    """Template 53's 330 kg platform, which flies with +x up: a robotic arm
    and two docking cameras on -x, its work side, and a telescopic camera
    boom along +y. The wings lie along z, the orbit normal, cells up."""
    m = _large(sc, ring=("+x", 0.66), batteries=2, pcdu_kg=8.0, tracker=("+x", (0.42, 0.45), (0.8, 0.6, 0.0)),
               patch=("-x", (0.45, 0.62)), gnss=("+x", (-0.45, 0.45)), connectors=("+x", (0.0, -0.55)),
               magnetometer=None, openings={}, radiators=(("-y", "top"), ("-y", "bottom"), ("+y", "bottom")))
    _wings(m, "+x", ("+z", "-z"), panels=2, width_m=1.0, length_m=0.95, cells=(6, 2))
    robotic_arm(m, sc.hinged_segments)
    camera_boom(m, sc.sliding_segments, "+y", (0.0, 0.52))
    for k, z in ((1, 0.45), (2, -0.45)):
        navigation_camera(m, "-x", (0.30, z), name=f"docking camera {k}")
    m.tank(0.484)
    m.feed_system(6.0)
    _hosted(m, (26.0, 24.0), name="tool unit")
    return m


def visiting_microsat(sc):
    """Template 53's 150 kg satellite, which comes to the platform from
    below: a camera on -x, its nadir side, the knob that the arm holds in
    the middle of the separation ring on +x, wings along z."""
    m = _satellite(sc)
    services(m, _wheels(sc), tracker=("+x", (0.24, 0.32), (0.8, 0.6, 0.0)), patch=("-x", (-0.26, 0.34)),
             gnss=("+x", (-0.28, 0.32)), connectors=("+x", (0.0, -0.36)), magnetometer=("-y", (0.33, -0.36), (0, 0, 1)),
             ring=("+x", 0.40), radiators=(("+y", "top"), ("+y", "bottom"), ("-y", "top"), ("-y", "bottom")),
             openings={("-x", "middle"): 0.13}, radiator_share=0.68)
    _wings(m, "+x", ("+z", "-z"), panels=2, width_m=0.72, length_m=0.56, cells=(5, 2))
    telescope(m, "-x", diameter_m=0.36, out_m=0.22, inside_m=0.20, mass_kg=36.0, name="camera")
    grapple_fixture(m, "+x")
    _hydrazine(m, 0.327, 2.5)
    return m


def carrier_satellite(sc):
    """Template 54's 330 kg carrier, which takes a microsatellite to its
    orbit: the adapter for it on +x, its own wings along y, cells up, the
    main engine on -x."""
    m = _large(sc, finish="white", ring=("-x", 0.66), batteries=2, pcdu_kg=8.0, magnetometer=None,
               tracker=("+z", (0.36, 0.0), (0.6, 0.0, 0.8)), patch=("-x", (0.45, 0.62)), gnss=("+x", (0.50, 0.64)),
               connectors=("+z", (-0.30, 0.0)), openings={},
               radiators=(("+y", "top"), ("+y", "bottom"), ("-y", "top"), ("-y", "bottom")))
    _wings(m, "+x", ("+z", "-z"), panels=2, width_m=1.0, length_m=0.95, cells=(6, 2), plane_m=0.30)
    m.group("payload", "payload")
    m.stud("carrier adapter", "+x", (0.0, 0.0), 0.44, 0.0335, color=ANODISED, mass_kg=4.0, segments=40)
    m.main_engine("-x")
    m.tank(0.589)
    m.feed_system(7.0)
    _hosted(m, (36.0, 34.0), name="payload unit")
    return m


def deployed_microsat(sc):
    """Template 54's 150 kg satellite, which rides on the carrier with its
    separation ring on -x and opens two folded wings along z, cells to +x.
    The scenario's hinged segments have the names of the wings' joints and
    move them, so the wings' masses are the segments' own."""
    m = _satellite(sc)
    services(m, _wheels(sc), tracker=("+x", (0.24, 0.32), (0.8, 0.6, 0.0)), patch=("-x", (-0.30, 0.38)),
             gnss=("+x", (-0.28, 0.40)), connectors=("-x", (0.30, -0.36)), magnetometer=None, ring=("-x", 0.40),
             radiators=(("+y", "top"), ("+y", "bottom"), ("-y", "top"), ("-y", "bottom")), openings={})
    _wings(m, "+x", ("+z", "-z"), panels=2, width_m=0.72, length_m=0.56, cells=(5, 2), mass_kg=4.0, counts=False)
    m.body_panel("+x", (0.50, 0.40), (0.0, -0.10), cells=(4, 3))
    occultation_sounder(m, "+y", 0.46)
    _hosted(m, (16.0, 14.0), size=(0.26, 0.22, 0.14), name="receiver unit")
    _hydrazine(m, 0.327, 2.5)
    return m


def formation(sc):
    """The 400 kg pair of 05 and 24: each looks at the other with a K-band
    ranging link, the chief ahead (+x), the follower behind (-x), and keeps
    its place with two electric thrusters on the far side."""
    ahead, behind = ("+x", "-x") if sc.name.startswith("chief") else ("-x", "+x")
    m = _large(sc, finish="black", batteries=2, x_band=True, openings={}, magnetometer=("-z", (0.45, -0.45), (0, 1, 0)),
               tracker=("-z", (0.30, 0.42), (0.5, 0.5, -0.7)), patch=("-z", (-0.45, 0.0)), connectors=("+z", (-0.45, 0.0)),
               radiators=((ahead, "top"), (ahead, "bottom"), (behind, "top")))
    _wings(m, "+z", ("+y", "-y"), panels=2, width_m=1.0, length_m=0.95, cells=(6, 2))
    ranging_instrument(m, ahead)
    retroreflectors(m, "-z", (0.0, 0.0))
    for k, place in ((1, -0.24), (2, 0.24)):
        m.electric_thruster(behind, (place, -0.10), name=f"electric thruster {k}")
    m.group("propulsion", "propulsion")
    m.unit("thruster power supply 1", (0.28, 0.22, 0.14), 8.0)  # estimate
    m.unit("thruster power supply 2", (0.28, 0.22, 0.14), 8.0)
    m.tank(0.484, mass_kg=9.0, name="xenon tank")  # estimate
    _hosted(m, (34.0, 30.0, 28.0), name="instrument unit")
    return m


def roe_sat(sc):
    """Template 29's pair of 150 kg satellites in a large, light bus: a
    three-panel radar antenna each, so the two images make a height map."""
    m = _satellite(sc, finish="white")
    services(m, _wheels(sc), tracker=("-x", (0.36, 0.0), (-0.6, 0.0, 0.8)), patch=("-x", (0.0, -0.46)),
             gnss=("+z", (0.45, -0.45)), connectors=("-x", (-0.30, 0.0)), ring=("+z", 0.40), harness=0.06,
             magnetometer=("+x", (-0.50, 0.30), (0, 0, 1)), radiators=(("-y", "top"),), radiator_share=0.5)
    _wings(m, "+z", ("+y", "-y"), panels=1, width_m=1.0, length_m=0.95, cells=(6, 2))
    side_scan_radar(m, "-z", "+x", panels=3, areal_kg_m2=6.0)
    _hydrazine(m, 0.327, 2.0)
    _corner_thrusters(m, "+z", 0.40)
    return m


def constellation_satellite(sc):
    """Template 04's 180 kg communications satellites: an antenna array to
    the Earth (-z), a laser terminal to the next satellite, two wings. Fewer
    drawn parts than the others: the scenario holds six of them."""
    m = _satellite(sc, finish="white")
    services(m, _wheels(sc), tracker=("-x", (0.24, 0.0), (-0.6, 0.0, 0.8)), patch=("-x", (-0.18, 0.0)),
             gnss=("+z", (0.32, 0.32)), ring=("+z", 0.40), radiators=(("-x", "top"),), sun_sensors=None, batteries=3)
    _wings(m, "+z", ("+y", "-y"), panels=2, width_m=0.72, length_m=0.74, cells=(4, 1))
    phased_array(m, "-z", 0.66, tiles=3, mass_kg=20.0)
    laser_terminal(m, "+x", (0.0, 0.05), (0.9, 0.3, 0.3), mass_kg=11.0)
    m.electric_thruster("-x", (0.0, -0.32), mass_kg=2.6)
    m.group("propulsion", "propulsion")
    m.unit("thruster power supply", (0.24, 0.20, 0.12), 6.0)  # estimate
    m.tank(0.30, mass_kg=2.8, name="xenon tank")  # estimate
    _hosted(m, (12.0, 12.0), size=(0.26, 0.22, 0.14), name="signal processor")
    return m


def geodesy_satellite(sc):
    """Template 10's 500 kg satellite without attitude control: a 1 x 1 x 2
    m body with cells on its four long sides and laser reflectors to the
    Earth. Nothing long sticks out, so its long axis stays the axis of least
    inertia that the gravity gradient acts on."""
    m = _satellite(sc, shelf_m=0.40)
    m.structure("+z", 0.61)
    m.insulation((), bare=("+x", "-x", "+y", "-y"))
    for face in ("+x", "-x", "+y", "-y"):
        m.body_panel(face, (0.86, 1.84), cells=(4, 4))
    m.power_and_data(batteries=3, large=True, pcdu_kg=8.0)
    m.attitude_units((), rods=3)
    m.tracker("+z", (0.38, 0.0), (0.4, 0.0, 0.9))
    m.s_band_patch("-z", (0.34, 0.34))
    m.gnss_antenna("+z", (-0.38, 0.0))
    m.connectors("+z", (0.0, 0.40))
    m.harness(0.06)
    retroreflectors(m, "-z")
    m.group("payload", "payload")
    m.unit("accelerometer", (0.24, 0.24, 0.24), 14.0, color=GOLD_FOIL, bays="m")
    _hosted(m, (58.0, 58.0, 55.0, 55.0), size=(0.42, 0.40, 0.30), name="hosted payload")
    return m


def geo_satellite(sc):
    """The 500 kg geostationary communications satellite of 03 and 49: two
    1.2 m reflectors beside the east and west faces aimed at the Earth
    (+z), their feeds and a steered dish on the Earth deck, wings to north
    (-y) and south on solar array drives, radiators there too, the apogee
    engine and station-keeping thrusters on -z. As built, at drive angle 0,
    the cells face away from the Earth."""
    m = _satellite(sc, finish="black")
    x, y, z = m.size_m
    services(m, _wheels(sc), tracker=("-z", (0.44, 0.0), (0.6, 0.0, -0.8)), patch=("+z", (0.48, -0.48)),
             gnss=("-z", (-0.46, 0.0)), rods=0, connectors=("-z", (0.0, 0.48)), ring=("-z", 0.66), wheels="large", batteries=3,
             large_batteries=True, pcdu_kg=14.0, sun_sensors="+z", radiator_share=0.80,
             radiators=(("+y", "top"), ("+y", "bottom"), ("-y", "top"), ("-y", "bottom")))
    _wings(m, "-z", ("-y", "+y"), panels=3, width_m=1.2, length_m=1.05, plane_m=0.0, arm_m=0.52, cells=(6, 2), drive=True,
           stows=False)
    for label, face, s in (("east reflector", "+x", 1.0), ("west reflector", "-x", -1.0)):
        offset_reflector(m, label, face, (0.0, -0.10), (-0.42 * s, 0.0, 0.91), 1.2, arm_m=0.72)
    feed_horns(m, "+z", ((0.42, 0.10), (-0.42, 0.10)), size_m=0.16)
    high_gain_antenna(m, "+z", diameter_m=0.60, offset=(0.0, -0.22), mast_m=0.18, name="earth deck dish")
    m.group("attitude control", "ADCS")
    m.plate("Earth sensor", "+z", (0.14, 0.14), (0.0, 0.42), 0.0065, 0.10, color=ANODISED, mass_kg=2.5)  # estimate
    m.stud("Earth sensor window", "+z", (0.0, 0.42), 0.09, 0.004, lift_m=0.1065, color=BLACK)
    m.main_engine("-z")
    m.tank(0.589)
    m.feed_system(8.0)
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        m.thruster_1n(f"station-keeping thruster {k}", m.on_face("-z", (0.42 * sx, 0.42 * sy)), (0.0, 0.0, 1.0))
    m.group("payload", "payload")
    for k in range(1, 5):  # two 1.25 kg supplies, their tubes, filters and switches on each panel
        m.unit(f"tube amplifier panel {k}", (0.42, 0.30, 0.10), 25.0, color=ALODINE)
    m.unit("receiver and switch unit", (0.36, 0.30, 0.18), 40.0, color=ALODINE)
    return m


def probe(sc, *, asteroid: bool = False):
    """The 300 kg deep-space probes of 30 and 31: the navigation camera on
    +z (its boresight), a 1.13 m dish on -x, wings along y, the main engine
    on -z. The one at Eros (31) has a second, longer camera and a laser
    altimeter beside it."""
    m = _satellite(sc, finish="black" if asteroid else "amber")
    services(m, _wheels(sc), tracker=("+x", (0.36, 0.0), (0.6, 0.6, 0.5)), patch=("+x", (-0.36, 0.0)),
             gnss=None, rods=0, connectors=("+x", (0.0, -0.10)), ring=("-z", 0.66), wheels="large", x_band=True,
             large_batteries=True, batteries=2, pcdu_kg=8.0, openings={}, radiators=(("+x", "top"), ("+x", "bottom")),
             radiator_share=0.55)
    _wings(m, "+z", ("+y", "-y"), panels=2, width_m=1.0, length_m=1.0, cells=(6, 2))
    navigation_camera(m, "+z", (0.30, 0.30))
    high_gain_antenna(m, "-x", diameter_m=1.13)
    m.main_engine("-z")
    m.tank(0.589)
    m.feed_system(6.0)
    _corner_thrusters(m, "-z", 0.42)
    if asteroid:
        telescope(m, "+z", diameter_m=0.26, out_m=0.26, inside_m=0.22, mass_kg=13.0, offset=(-0.25, 0.20),
                  name="science camera", electronics=(0.20, 0.16, 0.12))
        m.group("payload", "payload")
        m.plate("laser altimeter", "+z", (0.20, 0.16), (0.10, -0.32), 0.0065, 0.12, color=SILVER, mass_kg=5.0)  # estimate
        for k, a in ((1, 0.05), (2, 0.15)):
            m.stud(f"laser altimeter window {k}", "+z", (a, -0.32), 0.07, 0.004, lift_m=0.1265, color=BLACK)
        _hosted(m, (18.0, 16.0), name="instrument unit")
    else:
        m.group("payload", "payload")
        m.plate("dust detector", "+z", (0.26, 0.26), (-0.25, -0.22), 0.0065, 0.09, color=GOLD_FOIL, mass_kg=6.0)  # estimate
        m.plate("dust detector grid", "+z", (0.22, 0.22), (-0.25, -0.22), 0.0965, 0.003, color=DARK)
        _hosted(m, (22.0, 20.0), name="instrument unit")
    return m


def observatory(sc):
    """Template 50's 500 kg observatory at the Sun-Earth L2 point: the warm
    bus on the Sun side (-x), its cells there, a three-layer sunshield, and
    behind it in the shade a telescope across the Sun line. The body origin
    is the centre of mass, 0.24 m from the bus's middle."""
    m = _satellite(sc, finish="white")
    m.target_m = m.origin_m = np.array([0.24, 0.0, 0.0])  # [m] the telescope and the shield pull it this far
    x, _, z = m.size_m
    services(m, _wheels(sc), tracker=("-z", (0.0, 0.40), (-0.6, 0.5, -0.6)), patch=("-x", (0.45, -0.60)),
             gnss=None, rods=0, connectors=("-z", (-0.40, 0.0)), ring=("-z", 0.50), wheels="large", batteries=2,
             large_batteries=True, pcdu_kg=12.0, x_band=True, radiators=(("+y", "bottom"), ("-y", "bottom")), openings={}, radiator_share=0.5)
    for label, height in (("upper", 0.36), ("lower", -0.20)):
        m.body_panel("-x", (1.04, 0.52), (0.0, height), cells=(6, 2), name=f"body array {label}")
    _wings(m, "-x", ("+y", "-y"), panels=1, width_m=1.3, length_m=0.80, cells=(6, 2))
    sunshield(m, "+x", (3.4, 3.2), mass_kg=22.0)
    m.group("payload", "payload")
    centre = np.array([0.5 * x + 0.95, 0.0, 0.10])  # [m] in the shade of the shield
    tube = m.rod("telescope", 0.80, 1.45, centre, (0.0, 0.0, 1.0), color=CARBON, mass_kg=62.0, segments=24, surface=True,
                 distribution="shell")
    top = float(centre[2] + 0.725)
    for name, diameter, height, at, color in (
            ("front ring", 0.82, 0.02, top, SILVER), ("aperture", 0.72, 0.004, top + 0.012, BLACK),
            ("primary mirror", 0.60, 0.002, top + 0.0150, MIRROR), ("mirror bore", 0.18, 0.002, top + 0.0165, BLACK),
            ("secondary mirror", 0.15, 0.03, top + 0.032, ANODISED)):
        m.rod(f"telescope {name}", diameter, height, (centre[0], 0.0, at), (0.0, 0.0, 1.0), color=color, segments=32)
    for k in range(3):
        angle = math.radians(120.0 * k + 90.0)
        ray = np.array([math.cos(angle), math.sin(angle), 0.0])
        point = np.array([centre[0], 0.0, top + 0.022])
        m.strut(f"telescope spider {k + 1}", point + 0.07 * ray, point + 0.38 * ray, 0.012, color=ANODISED, segments=8)
    m.box("cold instrument", (0.50, 0.50, 0.24), (centre[0], 0.0, centre[2] - 0.86), color=GOLD_FOIL, mass_kg=26.0)
    m.plate("cold radiator", "+x", (0.9, 0.9), (0.0, 0.15), 1.42, 0.012, color=DARK, mass_kg=3.0)
    for k, (sy, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        m.strut(f"telescope strut {k}", (0.5 * x + 0.02, 0.30 * sy, 0.35 * sz), (0.5 * x + 0.58, 0.22 * sy, 0.40 * sz + 0.05),
                0.04, mass_kg=1.4)
    tube.excluded_faces = []
    high_gain_antenna(m, "+z", diameter_m=0.55, offset=(-0.25, 0.0), look=(-0.7, 0.0, 0.7), mast_m=0.26)
    m.tank(0.484, mass_kg=6.0)
    m.feed_system(5.0)
    _corner_thrusters(m, "-z", 0.36)
    _hosted(m, (42.0, 42.0), name="instrument unit")
    return m


def eo_satellite(sc):
    """The 150 kg Earth-observation satellite of 26, 35 and 36: the
    detailed model of ``model3d.smallsat``, on the spacecraft's own wheels."""
    wheels = [a.params["gsHat_B"] for a in sc.actuators if a.kind == "reaction_wheel"]
    return earth_observation_satellite(wheels, sc.solar_arrays, dry_mass_kg=_hub_mass(sc), size_m=bus_size(sc, _hub_mass(sc)),
                                       drag_coeff=_FACET_CD)


#: Full field of view of the camera of 35 and 36 [deg]: Landsat 8's 185 km swath from 705 km (NASA, USGS;
#: docs/sources.md), 2 atan(92.5 / 705) = 14.95 deg. Decision FOV-9.
OPERATIONS_CAMERA_FOV_DEG = 15.0  # [deg]


def imager(model) -> MountedEquipmentConfig:
    """The camera of 35 and 36 as equipment just before its telescope (its
    foremost part, the secondary mirror, blocks nothing there), so that the
    3D View and the map show what it sees. Its mass is the telescope
    parts' (as the camera of 43)."""
    mirror = next(part for part in model.parts if part.name == "camera secondary mirror")
    front = mirror.position_b_m[0] - 0.5 * mirror.dimensions_m["height"] - 0.001  # [m]
    return MountedEquipmentConfig("imager", "camera", MountConfig(
        position_m=[round(front, 4), 0.0, 0.0], boresight=[-1.0, 0.0, 0.0],
        field_of_view_deg=OPERATIONS_CAMERA_FOV_DEG))


# The model builder of each spacecraft of each template, by template number
# (a spacecraft name maps to its builder; "*" stands for every spacecraft).
BUILDERS = {
    "01": {"*": radar_satellite},
    "02": {"*": explorer},
    "03": {"*": geo_satellite},
    "04": {"*": constellation_satellite},
    "05": {"*": formation},
    "06": {"*": nadir_imager},
    "07": {"*": lambda sc: sun_microsat(sc, drag_coeff=_FACET_CD)},
    "57": {"*": lambda sc: sun_microsat(sc, drag_coeff=_FACET_CD)},
    "58": {"*": lambda sc: sun_microsat(sc, drag_coeff=_FACET_CD)},
    "08": {"*": transfer_satellite},
    "09": {"*": radar_satellite},
    "10": {"*": geodesy_satellite},
    "11": {"*": star_telescope},
    "12": {"*": lambda sc: star_telescope(sc, large=True)},
    "13": {"*": star_microsat},
    "14": {"*": sun_microsat},
    "15": {"*": moon_pointer},
    "16": {"*": rendezvous_satellite},
    "17": {"*": star_telescope},
    "18": {"*": le_station_keeper},
    "19": {"*": comms_microsat},
    "20": {"*": lambda sc: sun_microsat(sc, thermal=True)},
    "21": {"*": offset_array_satellite},
    "22": {"*": camera_microsat},
    "23": {"*": complete_microsat},
    "24": {"*": formation},
    "25": {"*": atmosphere_microsat},
    "26": {"*": eo_satellite},
    "27": {"*": flexible_wings},
    "29": {"*": roe_sat},
    "30": {"*": probe},
    "31": {"*": lambda sc: probe(sc, asteroid=True)},
    "35": {"*": eo_satellite},
    "36": {"*": eo_satellite},
    "37": {"*": atmosphere_microsat},
    "39": {"*": tracking_microsat},
    "40": {"*": electric_microsat},
    "41": {"*": velocity_microsat},
    "42": {"*": atmosphere_microsat},
    "44": {"*": sunsafe_microsat},
    "45": {"*": atmosphere_microsat},
    "46": {"*": electric_microsat},
    "47": {"*": fault_microsat},
    "49": {"relay-geo": geo_satellite, "*": lambda sc: camera_microsat(sc, relay=True)},
    "50": {"*": observatory},
    "51": {"*": tracking_wings},
    "52": {"*": nadir_microsat},
    "53": {"servicer": servicing_platform, "client": visiting_microsat},
    "54": {"carrier": carrier_satellite, "sat-1": deployed_microsat},
    "55": {"*": eo_satellite},
    "56": {"*": lambda sc: sun_microsat(sc, drag_coeff=_FACET_CD)},
}

# Templates whose run must keep the spacecraft's own flat-plate (cannonball)
# drag and solar pressure: their facets are not applied. 44 draws the SRP
# coefficient, which a facet model does not use. A spacecraft with drag and
# solar pressure both off does not apply its facets either.
KEEP_CANNONBALL = {"44"}


def array_joints(sc, satellite) -> list:
    """The joints of each wing on a drive, which name its solar array
    (decisions SAD-11 and SM-11): the drive's own along the deploy
    direction, carrying the shaft, the yoke and the wing, and the wing's
    hinge on it, along the hinge line, carrying the wing. At angle 0 they
    move nothing, and Results › 3D View turns their parts with the array's
    drive. In an orbit-only scenario there is no solar array to name: the
    view finds the two joints by their names (decision SAD-13)."""
    arrays = {array.name: array for array in sc.solar_arrays}
    joints = []
    for name, (hinge, e, n) in satellite.drive_axes.items():
        wing, origin = list(satellite.wing_parts[name]), [_tidy(v) for v in hinge]
        array = arrays.get(name)
        stops = {} if array is None or array.drive_min_angle_deg is None else {"min_deg": array.drive_min_angle_deg,
                                                                                "max_deg": array.drive_max_angle_deg}
        joints.append(ModelJointConfig(name=f"{name} drive", parts=satellite.drive_parts[name] + wing,
                                       origin_b_m=origin, axis_b=[_tidy(v) for v in e],
                                       solar_array=name if array else "", **stops))
        joints.append(ModelJointConfig(name=f"{name} hinge", parts=wing, origin_b_m=list(origin),
                                       axis_b=[_tidy(v) for v in np.cross(e, n)], solar_array=name if array else ""))
    return joints


def model_for(number: str, sc):
    """The model of spacecraft ``sc`` of template ``number``, or None when
    the template has no builder for it."""
    builders = BUILDERS.get(number, {})
    builder = builders.get(sc.name, builders.get("*"))
    if builder is None:
        return None
    satellite = builder(sc)
    model = satellite.build()
    model.joints = [*array_joints(sc, satellite), *model.joints]
    if number in ("35", "36"):
        model.equipment.append(imager(model))
    if number in KEEP_CANNONBALL or not (sc.enable_drag or sc.enable_srp):
        model.apply_facets = False  # nothing for facets to shape: they would only be unused (facets.unused)
    return model


def attach(scenario, filename: str) -> list[str]:
    """Give every spacecraft of ``scenario`` (template ``filename``) that
    has no model its stock model, and apply it as the 3D model editor's OK
    does. Returns the names of the spacecraft changed."""
    number = filename[:2]
    changed = []
    for sc in scenario.spacecraft:
        if sc.model is not None:
            continue
        model = model_for(number, sc)
        if model is None:
            continue
        sc.model = model
        derived = model3d.derive(model, TEMPLATES_DIR)
        if derived.errors or derived.warnings:
            raise ValueError(f"template {filename}, {sc.name}: {derived.errors + derived.warnings}")
        model3d.apply(sc, derived, orbit_only=scenario.simulation_mode == "orbit_only")
        changed.append(sc.name)
    return changed


def main(argv=None) -> int:
    from spacemissionstudio.schema.scenario import load_scenario

    only = (argv if argv is not None else sys.argv[1:]) or None
    for path in sorted(TEMPLATES_DIR.glob("*.json")):
        if only and not any(path.name.startswith(o) for o in only):
            continue
        scenario = load_scenario(path)
        changed = attach(scenario, path.name)
        if changed:
            scenario.save(path)
            print(f"{path.name}: {', '.join(changed)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
