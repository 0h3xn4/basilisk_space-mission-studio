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

"""The 3D models of the bundled templates that had none (decisions MDL-1,
MDL-2): one per spacecraft, after the configuration the template
describes, built with :mod:`spacemissionstudio.model3d.stock`.

``scripts/_generate_templates.py`` calls :func:`attach` for every template
it writes, so a regenerated template keeps its model. A spacecraft that
already has a model keeps it. Each bus has the size the spacecraft's typed
inertia came from (a solid box of its dry mass), and :meth:`StockModel.build`
brings the model's inertia close to that typed inertia, so a template still
behaves as its description says.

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
from spacemissionstudio.model3d.stock import StockModel
from spacemissionstudio.schema.model import ModelJointConfig, ModelMassPropertiesConfig

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"

# The templates' own facet models (engine.facets.box_facets) use Cd 3.0.
_FACET_CD = 3.0  # [-]


def bus_size(sc, mass_kg: float | None = None) -> tuple[float, float, float]:
    """The box (x, y, z) [m] whose solid inertia at ``mass_kg`` (the dry
    mass by default) is the spacecraft's typed inertia diagonal, to the
    nearest centimetre."""
    mass = sc.dry_mass_kg if mass_kg is None else mass_kg
    ixx, iyy, izz = (sc.inertia_kg_m2[k] for k in (0, 4, 8))
    squares = (6.0 * (iyy + izz - ixx) / mass, 6.0 * (ixx + izz - iyy) / mass, 6.0 * (ixx + iyy - izz) / mass)
    return tuple(round(math.sqrt(max(v, 0.01)), 2) for v in squares)


def _hub_mass(sc) -> float:
    return sc.dry_mass_kg - sum(array.mass_kg for array in sc.solar_arrays)


def _model(sc, **options) -> StockModel:
    """A stock model on the spacecraft's own bus, its facets with the
    spacecraft's drag coefficient (or ``drag_coeff``)."""
    options.setdefault("drag_coeff", sc.drag_coeff)
    return StockModel(bus_size(sc, _hub_mass(sc)), _hub_mass(sc), **options)


def _thrusters(m: StockModel, sc) -> None:
    """A nozzle for each of the spacecraft's thrusters, at its own place."""
    for actuator in sc.actuators:
        if actuator.kind == "thruster":
            m.thruster(actuator.name, actuator.params["r_B"], actuator.params["tHat_B"])


def _sun_sensors(m: StockModel, sc) -> None:
    for sensor in sc.sensors:
        if sensor.kind == "coarse_sun_sensor":
            m.sun_sensor(sensor.name, sensor.params["nHat_B"])


def _flight_detail(m: StockModel, sc, *, boom_face: str = "-y", boom_offset=(0.0, 0.0)) -> None:
    """The flight detail's units on the model (template detail review,
    decision TD-W1-1): the sun sensors css-2 to css-6 that the spacecraft
    carries, near the corners of their faces, and a magnetometer on a boom
    off ``boom_face`` when it carries one and the model has none yet. A
    spacecraft without them gets nothing."""
    cluster = [s.name for s in sc.sensors if s.kind == "coarse_sun_sensor" and s.name != "css-1"]
    if cluster:
        m.sun_sensor_cluster(cluster)
    if any(s.kind == "magnetometer" for s in sc.sensors) and not any(p.name == "magnetometer" for p in m.parts):
        m.boom(boom_face, 0.4, offset=boom_offset)  # [m]


# -- the archetypes -----------------------------------------------------------------------------------------------
def leo_classic(sc, *, engine: bool = False, thrusters: bool = False):
    """A LEO satellite of 300 to 500 kg: two three-panel wings along y,
    cells on +z, radiators on +-x, an S-band patch and a whip on -z, a star
    tracker; a main engine on -z or the attitude thrusters if asked."""
    m = _model(sc)
    x, y, z = m.size_m
    m.wings(2.4, min(1.0, 0.8 * x), mass_kg=0.02 * sc.dry_mass_kg)  # [m], [kg] each wing
    m.radiator("+x")
    m.radiator("-x")
    m.patch("-z", 0.2, offset=(0.3 * x, 0.25 * y))
    m.whip("-z", 0.4, offset=(-0.4 * x, 0.4 * y))
    m.star_tracker("-y", offset=(-0.25 * x, 0.3 * z), boresight=(-0.5, -0.5, 0.7))
    if engine:
        m.engine("-z", diameter_m=0.3)
    if thrusters:
        _thrusters(m, sc)
    return m


def microsat(sc, *, wings: bool = True, cells: float = 0.0, patch_face: str = "-z", tracker: bool = True,
             wing_offset: float = 0.0, drag_coeff=None):
    """The 150 kg microsatellite (0.8 x 0.8 x 1.0 m): two single-panel wings
    along y with cells on +z, body cells on +z (``cells`` m^2), an S-band
    patch, a star tracker and a whip."""
    m = _model(sc, **({} if drag_coeff is None else {"drag_coeff": drag_coeff}))
    x, y, z = m.size_m
    if wings:
        m.wings(0.72, 0.7, panels=1, root_gap_m=0.06, mass_kg=0.025 * sc.dry_mass_kg, offset_m=wing_offset)
    if cells:
        m.body_cells("+z", cells)
    m.radiator("-x", 0.6)
    m.patch(patch_face, 0.15, offset=(0.25 * x, 0.25 * y) if patch_face[1] == "z" else (0.0, -0.3 * z))
    m.whip("-z", 0.3, offset=(-0.3 * x, 0.3 * y))
    if tracker:
        m.star_tracker("+x", offset=(0.25 * y, -0.3 * z), boresight=(0.6, 0.0, -0.8))
    return m


def probe(sc, camera_m=(0.25, 0.4)):
    """A 300 kg deep-space probe: a 1 m high-gain dish on -x, the
    navigation camera on +z (its boresight, camera_mrp_cb 0), two wings
    along y with cells on +x, a main engine on -z, a star tracker."""
    m = _model(sc)
    x, y, z = m.size_m
    m.wings(1.8, 0.9, normal="+x", panels=2, mass_kg=6.0)  # [m], [kg] each wing
    m.dish("-x", 1.0, mass_kg=6.0)  # [m], [kg]
    m.camera("+z", camera_m[0], camera_m[1], offset=(0.25 * x, 0.25 * y), mass_kg=5.0)  # [kg]
    m.engine("-z", diameter_m=0.35)
    m.star_tracker("+y", offset=(0.3 * x, 0.3 * z), boresight=(0.5, 0.6, 0.6))
    m.radiator("-y")
    return m


# -- one per template ---------------------------------------------------------------------------------------------
def t03(sc):
    """A 500 kg GEO communications satellite: north-south wings along y
    (cells on +x), two 1.2 m reflectors on the east and west faces aimed at
    the Earth (+z), a 0.6 m Earth-deck dish, radiators on the north and south
    faces, an apogee engine and four station-keeping thrusters."""
    m = _model(sc)
    x, y, z = m.size_m
    m.wings(3.6, 1.2, normal="+x", panels=3, root_gap_m=0.4, mass_kg=12.0)  # [m], [kg] each wing
    m.dish("+x", 1.2, offset=(0.0, 0.2), mast_m=0.1, name="east reflector", direction=(0.5, 0.0, 0.87), mass_kg=5.0)
    m.dish("-x", 1.2, offset=(0.0, 0.2), mast_m=0.1, name="west reflector", direction=(-0.5, 0.0, 0.87),
           mass_kg=5.0)
    m.dish("+z", 0.6, offset=(-0.2, 0.2), name="earth deck dish", mass_kg=2.0)  # [m], [kg]
    m.patch("+z", 0.2, offset=(0.3, -0.3), name="telemetry antenna")
    m.engine("-z", diameter_m=0.3, name="apogee engine")
    for k, (sx, sy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        m.thruster(f"station-keeping thruster {k + 1}", (0.45 * sx * x, 0.45 * sy * y, -0.5 * z), (0.0, 0.0, 1.0))
    return m


def t04(sc):
    """A 180 kg constellation satellite: two two-panel wings, a flat
    payload antenna on the Earth face (-z), a star tracker and a whip."""
    m = _model(sc)
    x, y, z = m.size_m
    m.wings(1.6, 0.7, panels=2, root_gap_m=0.1, mass_kg=3.5)  # [m], [kg] each wing
    m.add("payload antenna", "box", {"x": 0.6, "y": 0.6, "z": 0.05}, m.on_face("-z", standoff_m=0.025),
          color=(0.92, 0.92, 0.9), mass_kg=4.0, surface=True)  # [m], [kg]
    m.star_tracker("+x", offset=(0.25, 0.3), boresight=(0.6, 0.0, 0.8))
    m.whip("+z", 0.3, offset=(0.3, 0.3))
    m.radiator("-x", 0.6)
    return m


def formation(sc):
    """A 400 kg formation-flying satellite: the LEO bus with an electric
    station-keeping thruster pair on -x and an inter-satellite patch on +x."""
    m = leo_classic(sc)
    for k, offset in enumerate((-0.2, 0.2)):
        m.thruster(f"electric thruster {k + 1}", m.on_face("-x", (offset, -0.3)), (1.0, 0.0, 0.0), size_m=0.1)
    m.patch("+x", 0.15, offset=(0.3, 0.4), name="crosslink antenna")
    return m


def nadir_imager(sc, camera=(0.3, 0.5)):
    """A 300 kg nadir pointer (hillPoint: body -x looks down): wings along
    the orbit normal (z) with cells on the zenith side (+x), a camera and
    an S-band patch on -x, a star tracker on +y."""
    m = _model(sc)
    x, y, z = m.size_m
    m.wings(2.2, 0.9, deploy="z", normal="+x", panels=2, mass_kg=6.0)  # [m], [kg] each wing
    m.camera("-x", camera[0], camera[1], offset=(0.15, 0.2), mass_kg=8.0)  # [m], [kg]
    m.patch("-x", 0.2, offset=(-0.35, -0.4))
    m.star_tracker("+y", offset=(0.3, 0.4), boresight=(0.6, 0.8, 0.0))
    m.radiator("-y")
    return m


def moon_pointer(sc):
    """A 300 kg spacecraft that aims +z at the Moon: a telescope on +z,
    wings along y with cells on +x, radiators, a star tracker."""
    m = _model(sc)
    x, y, z = m.size_m
    m.wings(2.2, 0.9, normal="+x", panels=2, mass_kg=6.0)  # [m], [kg] each wing
    m.camera("+z", 0.45, 0.7, mass_kg=12.0, name="telescope")  # [m], [kg]
    m.radiator("-x")
    m.patch("-z", 0.2, offset=(0.3, 0.3))
    m.star_tracker("-y", offset=(0.3, -0.3), boresight=(0.0, -0.6, -0.8))
    return m


def adcs_microsat(sc, *, thermal: bool = False):
    """Template 07's 150 kg microsatellite in Sun-safe pointing (+z to the
    Sun): its 0.3 m^2 of cells on +z, the coarse sun sensor beside them, a
    star tracker looking away from the Sun, an S-band patch on -z."""
    m = microsat(sc, wings=False, cells=sc.power.panel_area_m2)
    m.sun_sensor("css-1", (0.0, 0.0, 1.0), at=m.on_face("+z", (0.33, 0.33)))
    if thermal:
        m.add("therm-1", "box", {"x": 0.05, "y": 0.05, "z": 0.02}, m.on_face("+z", (-0.33, 0.33), 0.01),
              color=(0.22, 0.22, 0.25))  # [m]
    x, y, z = m.size_m
    _flight_detail(m, sc, boom_offset=(0.25 * x, -0.25 * z))
    return m


def elongated(sc):
    """Template 10's 1 x 1 x 2 m, 500 kg bus with no attitude control:
    body-mounted cells on its four long faces, an S-band patch and a whip on
    -z, a star tracker on +z. Nothing sticks out, so its inertia stays the
    bus's."""
    m = _model(sc)
    m.side_cells(("+x", "-x", "+y", "-y"))
    m.patch("-z", 0.2, offset=(0.2, 0.2))
    m.whip("-z", 0.5, offset=(-0.3, -0.3))
    m.star_tracker("+z", offset=(0.25, 0.25))
    return m


def thruster_bus(sc, *, tank: bool = False):
    """The 300 to 500 kg bus with its own corner thrusters (11, 12, 17)."""
    m = leo_classic(sc, thrusters=True)
    if tank:
        m.tank(0.5, mass_kg=4.0)  # [m], [kg] the tank's dry mass; the propellant is the fuel tank's own
    return m


def css_microsat(sc):
    """Template 14's microsatellite: eight coarse sun sensors at their own
    normals, body cells on +z (Sun-safe pointing turns +z to the Sun)."""
    m = microsat(sc, wings=False, cells=0.5)
    _sun_sensors(m, sc)
    return m


def comms_microsat(sc):
    """Template 19's leo-comms-1: 0.4 m^2 of cells on +z (to the Sun), an
    S-band patch on +x (the antenna it slews to Berlin)."""
    m = microsat(sc, wings=False, cells=sc.power.panel_area_m2, patch_face="+x", tracker=False)
    return m


def facet_bus(sc):
    """Template 21's 300 kg spacecraft: the 1.2 x 1.2 x 1.5 m box and its
    2.5 m^2 solar array (1.6 x 1.5625 m) on a boom, centred 1.5 m off to +y
    in the bus's top plane, cells on +z, as its facet model had them."""
    m = _model(sc, drag_coeff=_FACET_CD)
    x, y, z = m.size_m
    array_y = 1.5  # [m]
    length = 2.5 / 1.6  # [m] along y
    inner = array_y - 0.5 * length  # [m]
    m.add("array boom", "cylinder", {"diameter": 0.04, "height": inner - 0.5 * y},
          (0.0, 0.5 * (inner + 0.5 * y), 0.5 * z - 0.03), direction=(0.0, 1.0, 0.0), color=(0.22, 0.22, 0.25),
          segments=8)
    m.add("array", "panel", {"width": 1.6, "length": length, "thickness": 0.03}, (0.0, array_y, 0.5 * z),
          color=(0.15, 0.2, 0.45), mass_kg=8.0, surface=True)  # [m], [kg]
    m.array_optics("array")
    m.sun_sensor("css-1", (0.0, 0.0, 1.0), at=m.on_face("+z", (-0.4, -0.4)))
    m.patch("-z", 0.2, offset=(0.3, 0.3))
    m.star_tracker("-x", offset=(-0.3, 0.3), boresight=(-0.6, 0.0, 0.8))
    return m


def complete_microsat(sc):
    """Template 23's microsatellite preset: its 1.0 m^2 array as two
    panels hinged at the top (+z) edges, cells on +z, the coarse sun
    sensor and a star tracker, an S-band patch on -z."""
    m = microsat(sc, wings=False, drag_coeff=_FACET_CD)
    x, y, z = m.size_m
    m.wings(0.625, x, panels=1, root_gap_m=0.02, offset_m=0.5 * z, mass_kg=3.0)  # [m], [kg] each panel
    m.sun_sensor("css-1", (0.0, 0.0, 1.0), at=m.on_face("+z", (0.3, 0.3)))
    m.boom("-x", 0.4, offset=(0.0, 0.3))
    _flight_detail(m, sc)
    return m


def eo_microsat(sc):
    """The 150 kg Earth-observation microsatellite of 26, 35 and 36 in
    nadir pointing (hillPoint: -x down, +x up): its 1.0 m^2 array standing
    on the +z face with cells to the zenith (+x), the camera and the S-band
    patch on the nadir face, a star tracker looking up."""
    m = _model(sc, drag_coeff=_FACET_CD)
    x, y, z = m.size_m
    m.wings(1.25, 0.8, deploy="z", normal="+x", panels=1, root_gap_m=0.05, sides=("+",), names=("array", ""),
            mass_kg=3.0)  # [m], [kg]
    m.camera("-x", 0.22, 0.35, offset=(0.1, -0.15), mass_kg=6.0)  # [m], [kg]
    m.patch("-x", 0.15, offset=(-0.25, 0.3), name="S-band patch")
    m.star_tracker("+x", offset=(0.25, -0.3), boresight=(0.8, 0.6, 0.0))
    m.sun_sensor("css-1", (0.0, 0.0, 1.0), at=m.on_face("+z", (0.3, 0.3)))
    m.radiator("+y", 0.6)
    m.radiator("-y", 0.6)
    _flight_detail(m, sc, boom_face="-z", boom_offset=(0.25 * x, 0.25 * y))
    return m


def flexible_wings(sc):
    """Template 27's 300 kg satellite: the 1.2 x 1.2 x 1.5 m hub with 0.5
    m^2 of cells on +z, and its two flexible wings (2.4 x 1.0 m, hinged at
    the +-y faces, cells on +z). The wings are their own state effectors
    (solar_arrays), so their parts do not count toward the hub's mass."""
    m = _model(sc, drag_coeff=_FACET_CD)
    for array, side in zip(sc.solar_arrays, ("+", "-")):
        m.wings(array.span_m, array.width_m, panels=1, root_gap_m=0.0, counts=False, sides=(side,),
                names=(array.name, array.name), mass_kg=array.mass_kg)
    m.body_cells("+z", sc.power.panel_area_m2)
    m.sun_sensor("css-1", (0.0, 0.0, 1.0), at=m.on_face("+z", (0.45, 0.45)))
    m.star_tracker("-x", offset=(-0.3, 0.4), boresight=(-0.6, 0.0, 0.8))
    m.patch("-z", 0.2, offset=(0.3, 0.3))
    x, y, z = m.size_m
    _flight_detail(m, sc, boom_face="+x", boom_offset=(0.25 * y, -0.25 * z))  # -y carries a wing
    return m


def tracking_wings(sc):
    """Template 51's 300 kg satellite: template 27's hub held in the orbit
    frame, its two wings (2.4 x 1.0 m) hinged at the +-z faces, along the
    orbit normal, with their cells up (+x) at drive angle 0. Each wing's
    hinge is a joint that names its array (:func:`array_joints`), so
    Results › 3D View turns the wing with its drive (decision SAD-11)."""
    m = _model(sc, drag_coeff=_FACET_CD)
    for array, side in zip(sc.solar_arrays, ("+", "-")):
        m.wings(array.span_m, array.width_m, deploy="z", normal="+x", panels=1, root_gap_m=0.0, counts=False,
                sides=(side,), names=(array.name, array.name), mass_kg=array.mass_kg)
    m.body_cells("+x", sc.power.panel_area_m2)
    m.sun_sensor("css-1", (1.0, 0.0, 0.0), at=m.on_face("+x", (0.45, 0.45)))
    m.star_tracker("-y", offset=(-0.3, 0.4), boresight=(0.0, -0.6, 0.8))
    m.patch("-x", 0.2, offset=(0.3, 0.3))
    x, y, z = m.size_m
    _flight_detail(m, sc, boom_face="+y", boom_offset=(0.25 * x, -0.25 * z))
    return m


def roe_sat(sc):
    """Template 29's 150 kg satellites (a 1.2 x 1.2 x 1.5 m bus): two wings,
    an electric thruster on -x and an inter-satellite patch on +x."""
    m = _model(sc)
    m.wings(1.4, 0.9, panels=2, mass_kg=3.0)  # [m], [kg] each wing
    m.thruster("electric thruster", m.on_face("-x", (0.0, -0.3)), (1.0, 0.0, 0.0), size_m=0.1)
    m.patch("+x", 0.15, offset=(0.3, 0.4), name="crosslink antenna")
    m.star_tracker("-y", offset=(-0.3, 0.4), boresight=(-0.5, -0.5, 0.7))
    m.radiator("-x", 0.5)
    return m


def electric_microsat(sc):
    """A microsatellite with an electric thruster on -x (40's ep-sat, 46)."""
    m = microsat(sc)
    m.thruster("electric thruster", m.on_face("-x", (0.0, -0.25)), (1.0, 0.0, 0.0), size_m=0.08)
    return m


def le_station_keeper(sc):
    """Template 18's 120 kg LEO satellite holding its altitude: the
    microsatellite bus with larger two-panel wings (its 1.5 m^2 drag
    area) and an electric thruster on -x."""
    m = microsat(sc, wings=False)
    m.wings(1.2, 0.7, panels=2, root_gap_m=0.06, mass_kg=2.5)  # [m], [kg] each wing
    m.thruster("electric thruster", m.on_face("-x", (0.0, -0.25)), (1.0, 0.0, 0.0), size_m=0.08)
    return m


def velocity_microsat(sc):
    """Template 41's microsatellite in velocity pointing (y along the
    velocity, z along the orbit normal, so +x up): body-mounted cells on
    the zenith face (+x) and no wings, so its inertia stays the bus's (the
    template points within 0.01 deg without navigation errors), an S-band
    patch on the nadir face (-x), the star tracker up, the magnetometer on
    a boom trailing behind (-y)."""
    m = _model(sc)
    m.body_cells("+x", 0.5)
    m.patch("-x", 0.15, offset=(0.2, 0.3))
    m.star_tracker("+x", offset=(0.25, 0.3), boresight=(0.8, 0.0, 0.6))
    m.boom("-y", 0.5, offset=(0.2, -0.3))
    if any(s.name == "css-1" for s in sc.sensors):
        m.sun_sensor("css-1", (0.0, 0.0, 1.0), at=m.on_face("+z", (0.35, 0.35)))
    _flight_detail(m, sc)
    return m


def sunsafe_microsat(sc):
    """A microsatellite in Sun-safe pointing (+z to the Sun): wings with
    cells on +z, body cells on +z, a star tracker looking away."""
    return microsat(sc, cells=0.4)


def fault_microsat(sc):
    """Template 47's microsatellites: css-1 on +z and css-2 on -z, the
    thermal sensor on +z, a magnetometer boom, cells on +z."""
    m = microsat(sc, cells=0.4)
    m.sun_sensor("css-1", (0.0, 0.0, 1.0), at=m.on_face("+z", (0.33, 0.33)))
    m.sun_sensor("css-2", (0.0, 0.0, -1.0), at=m.on_face("-z", (-0.33, -0.33)))
    m.add("therm-1", "box", {"x": 0.05, "y": 0.05, "z": 0.02}, m.on_face("+z", (-0.33, 0.33), 0.01),
          color=(0.22, 0.22, 0.25))  # [m]
    m.boom("-x", 0.5, offset=(0.0, 0.3))
    return m


def cubesat(sc):
    """Template 52's 12U CubeSat in the orbit frame (+x up): body cells on
    the zenith face and on +-y, a UHF whip and an S-band patch on the nadir
    face (-x)."""
    m = _model(sc)
    m.side_cells(("+x", "+y", "-y"))
    m.patch("-x", 0.08, offset=(0.04, 0.08))
    m.whip("-x", 0.3, offset=(-0.06, -0.1))
    return m


# The model builder of each spacecraft of each template, by template number
# (a spacecraft name maps to its builder; "*" stands for every spacecraft).
BUILDERS = {
    "01": {"*": leo_classic},
    "02": {"*": lambda sc: leo_classic(sc, engine=True)},
    "03": {"*": t03},
    "04": {"*": t04},
    "05": {"*": formation},
    "06": {"*": nadir_imager},
    "07": {"*": adcs_microsat},
    "08": {"*": lambda sc: leo_classic(sc, engine=True)},
    "09": {"*": leo_classic},
    "10": {"*": elongated},
    "11": {"*": thruster_bus},
    "12": {"*": thruster_bus},
    "13": {"*": lambda sc: microsat(sc)},
    "14": {"*": css_microsat},
    "15": {"*": moon_pointer},
    "16": {"*": lambda sc: leo_classic(sc, engine=True)},
    "17": {"*": lambda sc: thruster_bus(sc, tank=True)},
    "18": {"*": le_station_keeper},
    "19": {"*": comms_microsat},
    "20": {"*": lambda sc: adcs_microsat(sc, thermal=True)},
    "21": {"*": facet_bus},
    "22": {"*": lambda sc: microsat(sc)},
    "23": {"*": complete_microsat},
    "24": {"*": formation},
    "25": {"*": lambda sc: microsat(sc)},
    "26": {"*": eo_microsat},
    "27": {"*": flexible_wings},
    "29": {"*": roe_sat},
    "30": {"*": probe},
    "31": {"*": lambda sc: probe(sc, camera_m=(0.2, 0.35))},
    "35": {"*": eo_microsat},
    "36": {"*": eo_microsat},
    "37": {"*": lambda sc: microsat(sc)},
    "39": {"*": lambda sc: microsat(sc)},
    "40": {"ep-sat": electric_microsat, "twin-sat": lambda sc: microsat(sc)},
    "41": {"*": velocity_microsat},
    "42": {"*": lambda sc: microsat(sc)},
    "44": {"*": sunsafe_microsat},
    "45": {"*": lambda sc: microsat(sc)},
    "46": {"*": electric_microsat},
    "47": {"*": fault_microsat},
    "49": {"relay-geo": t03, "*": lambda sc: microsat(sc)},
    "50": {"*": leo_classic},
    "51": {"*": tracking_wings},
    "52": {"*": cubesat},
}

# Templates whose run must keep the spacecraft's own flat-plate (cannonball)
# drag and solar pressure: their facets are not applied. 44 draws the SRP
# coefficient, which a facet model does not use. A spacecraft with drag and
# solar pressure both off does not apply its facets either.
KEEP_CANNONBALL = {"44"}


def array_joints(sc) -> list:
    """A joint at each solar array's hinge, along its hinge line, carrying
    the part named as the array and naming the array (decision SAD-11): at
    angle 0 it moves nothing, and Results › 3D View turns the part with
    the array's drive."""
    joints = []
    for array in sc.solar_arrays:
        e = np.asarray(array.deploy_direction_b, dtype=float)
        n = np.asarray(array.normal_b, dtype=float)
        joints.append(ModelJointConfig(name=f"{array.name} hinge", parts=[array.name],
                                       origin_b_m=[float(v) for v in array.hinge_position_b],
                                       axis_b=[float(v) for v in np.cross(e, n)], solar_array=array.name))
    return joints


# Templates whose model gets a joint at each solar array's hinge (array_joints).
ARRAY_JOINTS = {"51"}


def model_for(number: str, sc):
    """The model of spacecraft ``sc`` of template ``number``, or None when
    the template has no builder for it."""
    builders = BUILDERS.get(number, {})
    builder = builders.get(sc.name, builders.get("*"))
    if builder is None:
        return None
    if _mass_from_equipment_list(sc):
        model = builder(sc).build()
        model.parts = [part for part in model.parts if part.visible]  # no hidden mass to place
        for part in model.parts:
            part.counts_toward_mass = False
            part.mass_kg = 0.0
        model.mass_properties_source = "typed"
        model.mass_properties = ModelMassPropertiesConfig(
            mass_kg=sc.dry_mass_kg, center_of_mass_b_m=list(sc.center_of_mass_b_m),
            inertia_kg_m2=list(np.ravel(sc.inertia_kg_m2)))
    else:
        model = builder(sc).build(sc.inertia_kg_m2)
    if number in ARRAY_JOINTS:
        model.joints = array_joints(sc)
    if number in KEEP_CANNONBALL or not (sc.enable_drag or sc.enable_srp):
        model.apply_facets = False  # nothing for facets to shape: they would only be unused (facets.unused)
    return model


def _mass_from_equipment_list(sc) -> bool:
    """True when ``sc``'s equipment list holds its mass (items with
    ``mass_in_model`` off, template 23, audit 2026-12 UX-18): its model then
    carries no mass, so the mass budget does not count it twice, and it
    types the spacecraft's mass properties (decision MDL-2)."""
    section = getattr(sc, "budgets", None)
    return section is not None and any(not item.mass_in_model for item in section.equipment)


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
