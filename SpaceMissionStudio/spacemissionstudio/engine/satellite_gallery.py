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

"""The satellites a new spacecraft can start as (decisions GAL-1 to GAL-8):
the default one, the presets of :mod:`.spacecraft_templates` and every
satellite of the bundled missions, each once.

A satellite is read from its mission's own file when it is chosen, so there
is one copy of each and the gallery cannot drift from the missions.
:data:`SATELLITES` says what each is; two that differ in little are one
satellite with :class:`Variant` choices. The mass, the size and the picture
that the gallery shows come from ``scenarios/satellites/``, which
``scripts/build_satellite_gallery.py`` writes, so opening it reads no mission.

:func:`new_spacecraft` gives a satellite with all it has on board: 3D
model, mass properties, surfaces, solar arrays, arms, devices, power,
radio, data, thermal model and equipment list, and the pointing mode it
was made for. The orbit, the maneuvers and the station keeping belong to
the mission, not to the satellite, and stay out. :func:`swapped` puts
another satellite in place of a spacecraft's own and :func:`changes` says
what that changes.

The satellites that users save themselves (:mod:`.own_satellites`) work the
same way: their :class:`Variant` names a file of its own."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import asdict, dataclass, field, replace
from functools import lru_cache
from pathlib import Path

import numpy as np

from ..schema.arms import all_segments
from ..schema.scenario import (
    SOLAR_ARRAY_DRIVES,
    GravityConfig,
    Scenario,
    ScenarioValidationError,
    SimSettings,
    SpacecraftConfig,
    load_scenario,
)
from .spacecraft_templates import SPACECRAFT_TEMPLATES, _placeholder_orbit

SCENARIOS = Path(__file__).resolve().parent.parent / "scenarios"
FOLDER = SCENARIOS / "satellites"
FACTS_FILE = FOLDER / "satellites.json"

KINDS = ("Earth observation", "Communications", "Science", "Sun observation", "Deep space", "Servicing and transport")

DEFAULT = "default"  # Variant.source of the satellite that Add starts with


@dataclass(frozen=True)
class Variant:
    """One satellite of a mission: ``source`` is the number of its mission,
    a preset's name or :data:`DEFAULT`, ``spacecraft`` its name there (the
    first one when empty). ``label`` tells it from the satellite's others.
    A satellite of the user's has a scenario ``file`` instead, and
    ``step_s``, the dynamics step [s] of the scenario it was saved from."""

    source: str
    spacecraft: str = ""
    label: str = ""
    file: str = ""
    step_s: float | None = None


@dataclass(frozen=True)
class Satellite:
    """A satellite of the gallery. ``key`` names its picture and a new
    spacecraft; ``view`` is the direction its picture is seen from and
    ``up`` the body axis that points up in it."""

    key: str
    name: str
    kind: str
    description: str
    variants: tuple[Variant, ...]
    view: tuple[float, float, float] = (1.0, -1.2, 0.7)
    up: tuple[float, float, float] = (0.0, 0.0, 1.0)

    @property
    def facts(self) -> dict:
        """``mass_kg``, ``size_m`` (x, y, z, wings included), ``bus_m`` and ``parts``."""
        return facts()[self.key]

    @property
    def title(self) -> str:
        """Its name and mass, which no other satellite has."""
        return f"{self.name}, {self.facts['mass_kg']:.0f} kg"

    @property
    def spacecraft_name(self) -> str:
        """What a new spacecraft made of it is called."""
        return self.key

    @property
    def picture(self) -> Path:
        return FOLDER / f"{self.key}.png"


_X_DOWN = {"view": (-0.75, -1.0, 0.75), "up": (1.0, 0.0, 0.0)}  # -x looks down: its instruments in sight
_Z_DOWN = {"view": (1.0, -1.2, -0.55)}  # -z looks down

SATELLITES: tuple[Satellite, ...] = (
    # -- Earth observation -------------------------------------------------------------------------------------------
    Satellite("survey-100", "Survey satellite", "Earth observation",
              "The satellite that Add starts with: a small camera that looks down, two wings and four small thrusters.",
              (Variant(DEFAULT),), **_Z_DOWN),
    Satellite("budget-imager-110", "Imaging satellite with a mass budget", "Earth observation",
              "A small camera satellite whose parts carry the masses of its equipment list, with margins, system modes "
              "and a launcher envelope to check.", (Variant("38"),), **_Z_DOWN),
    Satellite("earth-observation-150", "Earth observation satellite", "Earth observation",
              "A 300 mm telescope that looks down, and two wings that turn to the Sun on small drives. Wheels, torque "
              "rods, sensors, power, radio, data storage and a thermal model are set.",
              (Variant("26", label="Standard"), Variant("35", label="With the camera's 15° field of view")), **_X_DOWN),
    Satellite("earth-observation-thermal-150", "Earth observation satellite, detailed thermal model",
              "Earth observation",
              "One wing on a drive, a telescope that looks down, and a thermal model of 39 nodes with heat pipes, "
              "radiation inside the bus and battery heaters.", (Variant("48"),), **_X_DOWN),
    Satellite("imager-150", "Imaging satellite", "Earth observation",
              "A 330 mm camera that looks down, an X-band transmitter, and two fixed wings with their cells up.",
              (Variant("22"),), **_Z_DOWN),
    Satellite("relay-imager-150", "Imaging satellite with a relay antenna", "Earth observation",
              "The 330 mm camera satellite with a steered dish on top, for a link through a relay satellite.",
              (Variant("49", "eo-sat"),), view=(1.0, -1.2, 0.45)),
    Satellite("turning-imager-150", "Imaging satellite with turning arrays", "Earth observation",
              "A camera that looks down and two wings on small drives. Its torque rods stop the tumbling after "
              "separation, then its wheels take over.", (Variant("52"),), **_X_DOWN),
    Satellite("ship-tracker-150", "Ship-tracking satellite", "Earth observation",
              "Four VHF rods that receive the radio signals of ships, and a small camera to check them.",
              (Variant("39"),), **_Z_DOWN),
    Satellite("radar-pair-150", "Small radar satellite", "Earth observation",
              "A flat radar antenna of three panels on a large, light bus. Two of them in formation measure heights.",
              (Variant("29"),), **_Z_DOWN),
    Satellite("imager-300", "Large imaging satellite", "Earth observation",
              "A 480 mm telescope that looks down, and two 2.4 m wings on solar array drives.",
              (Variant("51", label="One wing turns about one axis, the other about two"),
               Variant("06", label="Both wings turn about one axis, ideal attitude control")), **_X_DOWN),
    Satellite("radar-500", "Radar satellite", "Earth observation",
              "An active radar antenna of five 0.7 m panels along the flight direction, and two wings with their cells "
              "up.", (Variant("01"),), **_Z_DOWN),
    # -- Communications ----------------------------------------------------------------------------------------------
    Satellite("array-antenna-150", "Communications satellite with an array antenna", "Communications",
              "Cells on top and an antenna of four tiles on one side, which the satellite turns to a ground station.",
              (Variant("19"),)),
    Satellite("constellation-180", "Constellation communications satellite", "Communications",
              "An array antenna that looks down, a laser terminal to the next satellite, two wings and an electric "
              "thruster. It has fewer drawn parts, for scenarios with many satellites.", (Variant("04"),), **_Z_DOWN),
    Satellite("geostationary-500", "Geostationary communications satellite", "Communications",
              "Two 1.2 m reflectors, a steered dish, an apogee engine and two wings of three panels on drives.",
              (Variant("03"),), view=(1.1, -1.0, 0.7)),
    Satellite("orbit-raiser-500", "Communications satellite with a main engine", "Communications",
              "An array antenna and a laser terminal on top, and a 400 N engine below, with which it raises its orbit.",
              (Variant("08"),)),
    # -- Science -----------------------------------------------------------------------------------------------------
    Satellite("electric-120", "Low-orbit satellite with an electric thruster", "Science",
              "Long wings for an electric thruster that holds a low orbit against the drag, and a camera.",
              (Variant("18"),), view=(-1.0, -1.2, 0.5)),
    Satellite("electric-150", "Satellite with an electric thruster", "Science",
              "Two wings of two large panels feed an electric thruster. The variant without it is its twin, to compare.",
              (Variant("40", "ep-sat", "With the thruster"), Variant("40", "twin-sat", "Without the thruster")),
              view=(-1.0, -1.2, 0.5)),
    Satellite("atmosphere-150", "Atmosphere sounder", "Science",
              "Occultation antennas, a mass spectrometer that faces the flow, an accelerometer and laser reflectors.",
              (Variant("25"),)),
    Satellite("air-density-150", "Air density satellite", "Science",
              "A compact satellite without wings, which flies with its spectrometer into the flow.", (Variant("41"),),
              view=(1.0, 1.2, 0.6)),
    Satellite("star-photometer-150", "Star photometer", "Science",
              "A photometer behind a sunshade, four wheels each on an axis of its own and four torque rods.",
              (Variant("13"),)),
    Satellite("cylinder-150", "Cylindrical satellite", "Science",
              "A round bus with cells around it, a magnetometer on a boom, and a camera from an imported 3D file.",
              (Variant("43"),), **_Z_DOWN),
    Satellite("star-telescope-300", "Star telescope", "Science",
              "A telescope with a sunshade, held by eight thrusters at the corners of the bus.",
              (Variant("11", label="Thrusters"), Variant("17", label="Thrusters and their fuel tank"))),
    Satellite("star-telescope-500", "Star telescope", "Science",
              "A 620 mm telescope with a sunshade. Four wheels point it, and eight thrusters take their momentum out.",
              (Variant("12"),)),
    Satellite("moon-telescope-300", "Moon telescope", "Science",
              "A telescope with a sunshade on top, which looks at the Moon, and two wings.", (Variant("15"),)),
    Satellite("ranging-400", "Formation satellite with a ranging link", "Science",
              "One of two satellites that measure the distance between them, with two electric thrusters to keep its "
              "place.", (Variant("05", "chief-1", "The link looks to +x"),
                         Variant("05", "follower-1", "The link looks to -x")), view=(1.0, -1.2, -0.45)),
    Satellite("geodesy-500", "Geodesy satellite", "Science",
              "A tall satellite with cells on its four sides and laser reflectors below. It has no attitude control: "
              "gravity keeps it upright.", (Variant("10"),), **_Z_DOWN),
    Satellite("radiation-belts-500", "Radiation belt explorer", "Science",
              "A magnetometer on a 2.4 m boom, four wire antennas, two particle telescopes and a main engine.",
              (Variant("02"),)),
    # -- Sun observation ---------------------------------------------------------------------------------------------
    Satellite("sun-100", "Sun observatory", "Sun observation",
              "Ultraviolet and X-ray instruments that look at the Sun, two wings, datasheet sensors and four wheels.",
              (Variant("ESPA-class smallsat (100 kg)"),)),
    Satellite("sun-150", "Sun observatory", "Sun observation",
              "Sun instruments and two wings with 1 m² of cells. It points at the Sun with four wheels, which three "
              "torque rods unload.",
              (Variant("Microsatellite (150 kg)", label="Standard"),
               Variant("23", label="With a radio link, a thermal model and an equipment list"),
               Variant("44", label="1.3 m² of cells, three wheels"),
               Variant("47", "healthy-sat", "1.3 m² of cells, two Sun sensors and a temperature sensor"))),
    Satellite("body-cells-150", "Sun observatory without wings", "Sun observation",
              "Two telescopes between body-mounted cells on the side that faces the Sun.",
              (Variant("07", label="Six Sun sensors, four wheels"), Variant("14", label="Eight Sun sensors, three wheels"),
               Variant("20", label="With a temperature sensor"),
               Variant("56", label="With a camera, a radio link and two pointing modes"),
               Variant("58", label="Six Sun sensors, four wheels and three torque rods"))),
    Satellite("sun-thermal-150", "Sun observatory with insulation", "Sun observation",
              "A bus under insulation with a radiator behind it, heaters on the battery, and a thermal model.",
              (Variant("33", label="Rigid arrays"), Variant("34", label="Flexible arrays"))),
    Satellite("sun-300", "Sun observatory", "Sun observation",
              "The Sun observatory with 2.5 m² of cells, 12 N·m·s wheels and 30 A·m² torque rods.",
              (Variant("Small satellite (300 kg)"),)),
    Satellite("boom-array-300", "Sun observatory with one array on a boom", "Sun observation",
              "A 2.5 m² array 1.5 m off to one side, so sunlight and drag push the satellite around.",
              (Variant("21", "rods-off", "Three wheels"), Variant("21", "rods-on", "Three wheels and three torque rods"))),
    Satellite("flexible-wings-300", "Sun observatory with flexible wings", "Sun observation",
              "Two 2.4 m wings that swing on their hinges when the satellite turns.", (Variant("27"),)),
    Satellite("octagonal-300", "Octagonal Sun observatory", "Sun observation",
              "An eight-sided bus, two wings and a dish, with a heavy unit off to one side.", (Variant("28"),)),
    Satellite("design-check-300", "Sun observatory with design checks", "Sun observation",
              "A 3D model with its equipment mounted. One wing stands in the view of the star tracker, for the design "
              "checks to find.", (Variant("32"),)),
    Satellite("sun-500", "Sun observatory", "Sun observation",
              "The Sun observatory with 4 m² of cells, 25 N·m·s wheels and 50 A·m² torque rods.",
              (Variant("Small satellite (500 kg)"),)),
    # -- Deep space --------------------------------------------------------------------------------------------------
    Satellite("planet-probe-300", "Planet probe", "Deep space",
              "A navigation camera, a 1.13 m dish to the Earth, a dust detector and a main engine.", (Variant("30"),),
              view=(-1.0, -1.2, 0.8)),
    Satellite("asteroid-probe-300", "Asteroid probe", "Deep space",
              "The planet probe with a second, longer camera and a laser altimeter.", (Variant("31"),),
              view=(-1.0, -1.2, 0.8)),
    Satellite("sunshield-500", "Observatory with a sunshield", "Deep space",
              "A telescope in the shade of a three-layer shield, with the warm bus on the Sun side.", (Variant("50"),),
              view=(1.0, -1.4, 0.6)),
    # -- Servicing and transport -------------------------------------------------------------------------------------
    Satellite("arm-client-150", "Satellite to catch", "Servicing and transport",
              "A camera satellite with a knob in its separation ring, which a robotic arm can hold.",
              (Variant("53", "client"),), view=(0.9, -1.0, 0.75), up=(1.0, 0.0, 0.0)),
    Satellite("opening-wings-150", "Satellite with wings that open", "Servicing and transport",
              "It rides on a carrier with folded wings and opens them on hinges after separation.",
              (Variant("54", "sat-1"),), view=(0.9, -1.0, 0.75), up=(1.0, 0.0, 0.0)),
    Satellite("rendezvous-330", "Rendezvous satellite", "Servicing and transport",
              "A lidar, docking cameras and a capture ring in front, and a main engine.", (Variant("16"),)),
    Satellite("servicer-330", "Servicing platform with a robotic arm", "Servicing and transport",
              "A jointed arm, two docking cameras and a telescopic camera boom.", (Variant("53", "servicer"),),
              **_X_DOWN),
    Satellite("carrier-330", "Carrier for a small satellite", "Servicing and transport",
              "An adapter for a passenger on top, its own wings and a main engine.", (Variant("54", "carrier"),),
              view=(0.9, -1.0, 0.75), up=(1.0, 0.0, 0.0)),
)
BY_KEY = {satellite.key: satellite for satellite in SATELLITES}
# The missions that fly a satellite of another mission: no variant of their own, the same picture.
_FLIES = {"09": "radar-500", "24": "ranging-400", "36": "earth-observation-150", "37": "atmosphere-150",
          "42": "atmosphere-150", "45": "atmosphere-150", "46": "electric-150", "55": "earth-observation-150",
          "57": "body-cells-150"}


def mission_picture(number: str) -> Path | None:
    """The picture of the (first) satellite that the bundled mission
    ``number`` flies, None for a number that is no mission's."""
    key = _FLIES.get(number) or next(
        (satellite.key for satellite in SATELLITES for variant in satellite.variants if variant.source == number), None)
    return BY_KEY[key].picture if key else None


@lru_cache(maxsize=1)
def facts() -> dict:
    """What the gallery shows without reading a mission, by key."""
    return json.loads(FACTS_FILE.read_text(encoding="utf-8"))["satellites"]


# What a satellite is, whatever it flies: its shape and what follows from it.
BODY = ("model", "dry_mass_kg", "center_of_mass_b_m", "inertia_kg_m2", "facets", "drag_coeff", "drag_area_m2",
        "srp_coeff", "srp_area_m2", "solar_arrays", "slosh", "hinged_segments", "sliding_segments")
# What it carries, in groups that work together: a group comes with its first field.
ON_BOARD = (("actuators", "momentum_dumping", "magnetic_momentum_management", "detumble", "fuel_tank", "control_params",
             "control_design"),
            ("sensors", "navigation_error"), ("power",), ("rf_link",), ("data_handling",), ("budgets",))
# What belongs to the mission: a new spacecraft has none of it.
_MISSION = ("orbit", "sigma_bn_init", "omega_bn_b_init_rad_s", "station_keeping", "geo_station_keeping",
            "libration_station_keeping", "phasing_keeping", "roe_formation", "optical_navigation",
            "landmark_navigation", "constant_thrust", "comms_pointing", "propellant_budget", "ground_link", "cfs")
_NEEDS_ATTITUDE = ("fsw_mode", "fsw_params", "control_params", "control_design", "attitude_timeline",
                   "flight_software", "sensors", "navigation_error", "power", "data_handling", "model_analyses",
                   "thermal", "facets", "facet_shadowing", "solar_arrays", "slosh", "hinged_segments", "sliding_segments",
                   *ON_BOARD[0])


def _mission_file(number: str) -> Path:
    return next((SCENARIOS / "templates").glob(f"{number}_*.json"))


def source_spacecraft(variant: Variant) -> SpacecraftConfig:
    """The satellite of ``variant`` as it flies in its mission."""
    if variant.file:
        return load_scenario(variant.file).spacecraft[0]
    if variant.source == DEFAULT:
        from ..model3d.satellites import default_spacecraft_values

        return SpacecraftConfig(name="spacecraft", orbit=_placeholder_orbit(), **default_spacecraft_values())
    preset = next((preset for preset in SPACECRAFT_TEMPLATES if preset.name == variant.source), None)
    if preset is not None:
        return preset.build()
    spacecraft = load_scenario(_mission_file(variant.source)).spacecraft
    return next(sc for sc in spacecraft if variant.spacecraft in ("", sc.name))


def _derived(model):
    from ..model3d import model as model3d

    return model3d.derive(model)


def model_sha256(spacecraft) -> str:
    """The SHA-256 of a satellite's 3D model without what is the computer's
    (its mesh paths) or its mission's (``apply_facets``): two satellites
    with the same one look and weigh the same, and a picture made of
    another one is out of date."""
    model = asdict(spacecraft.model)
    model.pop("meshes")
    model.pop("apply_facets")
    return hashlib.sha256(json.dumps(model, sort_keys=True).encode()).hexdigest()


def _clear(spacecraft, names) -> None:
    """Set ``names`` to what a spacecraft without them has."""
    empty = SpacecraftConfig(name="empty", orbit=_placeholder_orbit())
    for name in names:
        setattr(spacecraft, name, getattr(empty, name))


def _own_paths(model, variant: Variant) -> None:
    """The satellite's mesh files named by their place in the app, or among
    the user's satellites: the scenario it goes into has another folder. A
    save copies them beside the scenario (``scenario_files``)."""
    folder = Path(variant.file).parent if variant.file else SCENARIOS / "templates"
    for mesh in model.meshes if model is not None else ():
        mesh.path = (folder / mesh.path).resolve().as_posix()


def _areas(spacecraft, derived) -> None:
    """The areas for drag and solar pressure of a satellite that flew with
    neither: the mean of what its six sides show, since its mission gives
    none (decision GAL-5)."""
    if spacecraft.enable_drag or spacecraft.enable_srp:
        return
    area = round(float(np.mean(list(derived.projected_areas_m2().values()))), 2)  # [m^2]
    spacecraft.drag_area_m2 = spacecraft.srp_area_m2 = max(area, 0.01)  # [m^2]


def _in_orbit_only(spacecraft) -> None:
    """Leave out what an orbit-only scenario cannot hold. Arrays and arms
    become fixed parts of the body, so the mass stays what it was."""
    from ..model3d import model as model3d

    if spacecraft.rf_link is not None:
        spacecraft.rf_link.antenna_pattern = "fixed"  # the others turn with the satellite
    if spacecraft.model is None:  # a satellite of the user's; its dry mass has what moves in it
        _clear(spacecraft, _NEEDS_ATTITUDE)
        return

    segments = all_segments(spacecraft)
    moving = bool(spacecraft.solar_arrays or segments)
    parts, joints = {p.name: p for p in spacecraft.model.parts}, {j.name: j for j in spacecraft.model.joints}
    for segment in segments:  # a segment whose drawn parts carry no mass gives them its own, in equal shares
        carried = [parts[name] for name in joints[segment.name].parts] if segment.name in joints else []
        if not any(part.mass_kg for part in carried):
            for part in carried:
                part.mass_kg = segment.mass_kg / len(carried)
    _clear(spacecraft, _NEEDS_ATTITUDE)
    spacecraft.model.release_arrays()
    if moving:
        for part in spacecraft.model.parts:
            part.counts_toward_mass = part.counts_toward_mass or part.mass_kg > 0.0
        model3d.apply(spacecraft, _derived(spacecraft.model), orbit_only=True)


def _refresh_facets(spacecraft, wanted: bool) -> None:
    """The flat plates for drag and solar pressure from the 3D model, when
    they are ``wanted`` and one of the two acts."""
    wanted = wanted and (spacecraft.enable_drag or spacecraft.enable_srp)
    spacecraft.model.apply_facets = wanted
    spacecraft.facets = list(_derived(spacecraft.model).facets or []) if wanted else []
    if not spacecraft.facets:
        spacecraft.facet_shadowing = False


def new_spacecraft(variant: Variant, name: str, *, orbit_only: bool = False) -> SpacecraftConfig:
    """The satellite of ``variant`` as a new spacecraft in a 500 km
    Sun-synchronous orbit, with all it has on board and nothing of its
    mission."""
    spacecraft = source_spacecraft(variant)
    spacecraft.name = name
    _own_paths(spacecraft.model, variant)
    if not variant.file:  # the user's own says its areas
        _areas(spacecraft, _derived(spacecraft.model))
    _clear(spacecraft, _MISSION)
    spacecraft.orbit = _placeholder_orbit()
    if spacecraft.fsw_mode == "locationPointing":  # its target is a body or station of its mission
        _clear(spacecraft, ("fsw_mode", "fsw_params"))
    if orbit_only:
        _in_orbit_only(spacecraft)
    elif spacecraft.model is not None and spacecraft.model.apply_facets and not spacecraft.facets:  # its mission simulated the orbit only
        _refresh_facets(spacecraft, True)
    return spacecraft


def swapped(spacecraft: SpacecraftConfig, variant: Variant, *, everything: bool = False,
            orbit_only: bool = False) -> SpacecraftConfig:
    """``spacecraft`` as the satellite of ``variant``: a copy with its body
    (:data:`BODY`), and with ``everything`` what it carries too
    (:data:`ON_BOARD`). What the new satellite does not have on board stays
    as it is. The name, the orbit, the pointing, the maneuvers and whether
    drag and solar pressure act always stay."""
    chosen = new_spacecraft(variant, spacecraft.name, orbit_only=orbit_only)
    result = copy.deepcopy(spacecraft)
    for name in BODY:
        setattr(result, name, getattr(chosen, name))
    if everything and not orbit_only:
        for group in ON_BOARD:
            if getattr(chosen, group[0]):
                for name in group:
                    setattr(result, name, getattr(chosen, name))
        if result.fsw_mode is None:
            result.fsw_mode, result.fsw_params = chosen.fsw_mode, chosen.fsw_params
    elif result.power is not None and chosen.power is not None:  # the cells are on the body, the rest is not
        for name in ("panel_area_m2", "panel_normal_b"):
            setattr(result.power, name, copy.deepcopy(getattr(chosen.power, name)))
    model = chosen.model
    if not orbit_only and model is not None and (model.apply_facets or not (variant.file and chosen.facets)):
        _refresh_facets(result, model.apply_facets or bool(spacecraft.facets))
    elif not orbit_only and not (result.enable_drag or result.enable_srp):  # the user's own plates, which nothing uses
        result.facets, result.facet_shadowing = [], False
    _drop_lost_mounts(result)
    if result.model is None:  # a satellite of the user's without a model: the analyses of one have nothing to look at
        result.model_analyses = None
    result.thermal = _thermal_that_fits(result, spacecraft, chosen, everything)
    return result


def _drop_lost_mounts(spacecraft) -> None:
    """A device mounted on a part that is gone keeps no mount: its own
    position and direction act again."""
    parts = {part.name for part in spacecraft.model.parts} if spacecraft.model is not None else set()
    for owner, name in [*((device, "mount") for device in [*spacecraft.sensors, *spacecraft.actuators]),
                         (spacecraft.rf_link, "antenna_mount")]:
        mount = getattr(owner, name, None)
        if mount is not None and mount.part and mount.part not in parts:
            setattr(owner, name, None)


def _thermal_that_fits(result, before, chosen, everything: bool):
    """The new satellite's thermal model where one is wanted and it fits
    the devices on board; else none, since the old one names the parts of
    the old satellite."""
    if chosen.thermal is None or not (everything or before.thermal is not None):
        return None
    result.thermal = chosen.thermal
    try:
        result.validate()
    except ScenarioValidationError:
        return None
    return chosen.thermal


# -- what a satellite needs of the scenario ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Setup:
    """The scenario's settings that decide whether a satellite works in it."""

    orbit_only: bool = False
    gravity: GravityConfig = field(default_factory=GravityConfig)
    sim_settings: SimSettings = field(default_factory=SimSettings)


ATTITUDE, SUN, STEP = "attitude", "sun", "step"  # the keys of needs()


def _refused(spacecraft, setup: Setup, bodies: list) -> bool:
    try:
        Scenario(name="gallery", epoch_utc="2030-01-01T00:00:00", spacecraft=[spacecraft],
                 simulation_mode="orbit_only" if setup.orbit_only else "full_attitude",
                 gravity=GravityConfig(central_body=setup.gravity.central_body, third_body_perturbers=bodies)).validate()
    except ScenarioValidationError:
        return True
    return False


def _flown_step_s(variant: Variant) -> float | None:
    """The dynamics step [s] that the satellite of ``variant`` flew with; None when it is not known."""
    return variant.step_s if variant.file else _mission_step_s(variant.source)


@lru_cache(maxsize=None)
def _mission_step_s(source: str) -> float | None:
    """The dynamics step [s] that a mission with attitude flies its
    satellites with; None for the others."""
    if not source.isdigit():
        return None
    scenario = load_scenario(_mission_file(source))
    return None if scenario.simulation_mode == "orbit_only" else scenario.sim_settings.dynamics_task_rate_s


def _step_needed_s(variant: Variant, spacecraft) -> float | None:
    """The longest dynamics step [s] known to work for ``spacecraft`` with
    the satellite of ``variant``: its mission's, when something on board
    moves or controls it (decision GAL-7)."""
    moves = spacecraft.solar_arrays or all_segments(spacecraft) or spacecraft.actuators or spacecraft.fsw_mode
    return _flown_step_s(variant) if moves else None


@dataclass(frozen=True)
class Need:
    """A setting that the scenario lacks: what :func:`set_up` changes, and why."""

    label: str
    why: str


def attitude_need(variant: Variant, setup: Setup) -> dict[str, Need]:
    """:data:`ATTITUDE` when the scenario is in Orbit only and the
    satellite of ``variant`` has something on board that this leaves out;
    else empty. It comes first: with it met, :func:`needs` finds more."""
    if not setup.orbit_only or not on_board(new_spacecraft(variant, "whole")):
        return {}
    return {ATTITUDE: Need("Simulate the attitude too", "The scenario is in Orbit only: without this, the satellite "
                           "has its shape and mass, but no moving arrays, wheels, sensors or power.")}


def needs(variant: Variant, spacecraft: SpacecraftConfig, setup: Setup) -> dict[str, Need]:
    """What the scenario lacks for ``spacecraft`` (made of ``variant``) to
    work as it is, by key: :data:`SUN` and :data:`STEP`."""
    found = {}
    bodies = list(setup.gravity.third_body_perturbers)
    if "sun" not in (*bodies, setup.gravity.central_body) and _refused(spacecraft, setup, bodies) \
            and not _refused(spacecraft, setup, [*bodies, "sun"]):
        found[SUN] = Need("Add the Sun to the gravity model", "Its solar cells, its drives, its sensors or the "
                          "push of sunlight on it need the Sun's position. Every spacecraft of the scenario then feels the Sun's gravity too.")
    step_s, settings = _step_needed_s(variant, spacecraft), setup.sim_settings
    if not setup.orbit_only and step_s is not None and settings.fsw_rate_s() > step_s:
        found[STEP] = Need(f"Use a dynamics step of {step_s:g} s, not {settings.fsw_rate_s():g} s",
                           "Its moving parts and its control were made for that step; a longer one can make them "
                           f"unstable. A run takes longer. Results stay {settings.effective_record_interval_s():g} s "
                           "apart.")
    return found


def set_up(setup: Setup, wanted, variant: Variant) -> Setup:
    """``setup`` with the :func:`needs` whose keys are in ``wanted`` met."""
    gravity, settings = setup.gravity, setup.sim_settings
    if SUN in wanted:
        gravity = replace(gravity, third_body_perturbers=[*gravity.third_body_perturbers, "sun"])
    if STEP in wanted:
        settings = replace(settings, dynamics_task_rate_s=_flown_step_s(variant) or settings.dynamics_task_rate_s,
                           fsw_task_rate_s=None,
                           environment_task_rate_s=None, record_interval_s=settings.effective_record_interval_s())
    return Setup(setup.orbit_only and ATTITUDE not in wanted, gravity, settings)


# -- what to tell about a satellite -------------------------------------------------------------------------------------

def facts_of(spacecraft, derived=None) -> dict:
    """What the gallery shows of ``spacecraft`` without building it
    (``Satellite.facts``); ``derived`` is its 3D model when it is built already. A
    spacecraft without a 3D model has no size, and one without a part named
    ``bus`` no size of its bus: these are None."""
    found = {"mass_kg": spacecraft.dry_mass_kg, "size_m": None, "bus_m": None, "parts": 0}
    bounds = None if spacecraft.model is None else (derived or _derived(spacecraft.model)).bounds()
    if bounds is None:
        return found
    low, high = bounds
    bus = next((part.dimensions_m for part in spacecraft.model.parts if part.name == "bus"), None) or {}
    if bus and "x" not in bus:  # a round or many-sided one: its width across, and its height
        across = next((value for name, value in bus.items() if name != "height"), None)
        bus = {"x": across, "y": across, "z": bus.get("height")}
    size = [bus.get(axis) for axis in "xyz"]
    return found | {"size_m": [round(float(v), 2) for v in high - low],
                    "bus_m": None if None in size else size, "parts": len(spacecraft.model.parts)}


_DEVICES = {"reaction_wheel": "Reaction wheels", "magnetic_torque_rod": "Torque rods", "thruster": "Thrusters",
            "star_tracker": "Star trackers", "imu": "Gyros", "coarse_sun_sensor": "Sun sensors",
            "magnetometer": "Magnetometers", "thermal": "Temperature sensors"}


def _arrays_text(spacecraft) -> str:
    arrays = spacecraft.solar_arrays
    turning = sum(array.drive != SOLAR_ARRAY_DRIVES[0] for array in arrays)
    return f"{len(arrays)}, {'turning to the Sun' if turning else 'flexible'}" if arrays else ""


def on_board(spacecraft) -> list[tuple[str, str]]:
    """What ``spacecraft`` carries, as (name, text) rows; what it does not
    have is not in the list."""
    rows = [("Moving solar arrays", _arrays_text(spacecraft)),
            ("Arm and boom joints", str(len(all_segments(spacecraft)) or ""))]
    counts: dict[str, int] = {}
    for device in [*spacecraft.actuators, *spacecraft.sensors]:
        label = _DEVICES.get(device.kind, device.kind.replace("_", " ").capitalize())
        counts[label] = counts.get(label, 0) + 1
    rows += [(label, str(count)) for label, count in counts.items()]
    power, thermal, budgets = spacecraft.power, spacecraft.thermal, spacecraft.budgets
    rows += [
        ("Battery", f"{power.battery_capacity_wh:g} Wh" if power else ""),
        ("Radio", f"{spacecraft.rf_link.tx_power_w:g} W" if spacecraft.rf_link else ""),
        ("Data storage", f"{spacecraft.data_handling.storage_capacity_gbit:g} Gbit" if spacecraft.data_handling else ""),
        ("Fuel tank", f"{spacecraft.fuel_tank.propellant_mass_kg:g} kg" if spacecraft.fuel_tank else ""),
        ("Thermal model", f"{len(thermal.nodes)} nodes" if thermal else ""),
        ("Equipment list", f"{len(budgets.equipment)} items" if budgets else "")]
    return [(name, text) for name, text in rows if text]


@dataclass(frozen=True)
class Change:
    """One line of what a swap changes: the values before and after."""

    name: str
    unit: str
    before: str
    after: str


def changes(before: SpacecraftConfig, after: SpacecraftConfig) -> list[Change]:
    """What differs between a spacecraft and itself :func:`swapped`, in the
    order of a run: mass, surfaces, then what it carries."""
    def number(value: float) -> str:
        return f"{value:.4g}"

    def rows(sc) -> dict:
        found = {("Mass", "kg"): number(sc.dry_mass_kg)}
        for axis, value in zip("xyz", sc.center_of_mass_b_m, strict=True):
            found[(f"Centre of mass {axis}", "m")] = number(value)
        for axis, k in (("xx", 0), ("yy", 4), ("zz", 8)):
            found[(f"Inertia {axis}", "kg m²")] = number(sc.inertia_kg_m2[k])
        found[("3D model parts", "")] = str(len(sc.model.parts)) if sc.model else ""
        if sc.facets:
            found[("Flat plates for drag and sunlight", "")] = str(len(sc.facets))
        else:
            found[("Drag area", "m²")], found[("Sunlight area", "m²")] = number(sc.drag_area_m2), number(sc.srp_area_m2)
        if sc.power is not None:
            found[("Fixed solar cells", "m²")] = number(sc.power.panel_area_m2)
        return found | {(name, ""): text for name, text in on_board(sc)}

    old, new = rows(before), rows(after)
    order = [*old, *(key for key in new if key not in old)]
    listed = [Change(name, unit, old.get((name, unit)) or "none", new.get((name, unit)) or "none")
              for name, unit in order if old.get((name, unit)) != new.get((name, unit))]
    if not {change.name for change in listed} & set(_DEVICES.values()):  # as many as before, but others
        for label, name in (("Sensors", "sensors"), ("Wheels, rods and thrusters", "actuators"),
                            ("Attitude gains", "control_params")):
            if getattr(before, name) != getattr(after, name):
                listed.append(Change(label, "", "yours", "the new satellite's"))
    return listed
