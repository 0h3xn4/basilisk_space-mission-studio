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

"""One-off generator for spacemissionstudio/scenarios/templates/*.json -- run
directly (``python3 scripts/_generate_templates.py``) whenever a template
needs regenerating after a schema change. Not part of the installed
package and not imported by anything else; building the templates through
``schema.scenario`` dataclasses + ``Scenario.validate()`` (rather than
hand-writing JSON) is what guarantees they're actually schema-valid --
this script is the source of truth for that construction logic, kept
around instead of thrown away so future schema/field changes have a clear
place to regenerate from.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

from spacemissionstudio.engine.constellation import WalkerConstellationRequest, generate_walker_constellation

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _template_descriptions import DESCRIPTIONS  # noqa: E402 -- short, user-facing; see that module
from _template_models import attach as attach_stock_models  # noqa: E402 -- the stock 3D models
from _template_special_models import (  # noqa: E402 -- the models of 28, 32, 33, 34, 38 and 43
    NOZZLE_B_M,
    STAR_TRACKER_TILT_DEG,
    budget_satellite,
    cylinder_satellite,
    design_check_satellite,
    octagonal_satellite,
    thermal_microsatellite,
    unit_mount,
)
from spacemissionstudio.engine.facets import box_facets
from spacemissionstudio.engine.spacecraft_templates import (add_flight_detail, flight_navigation_error, flight_sensors,
                                                             pyramid_wheels)
from spacemissionstudio.config import registry
from spacemissionstudio.engine.orbit_design import (
    DEFAULT_LTAN_HOUR,
    geostationary_elements_deg,
    sun_synchronous_inclination_deg,
)
from spacemissionstudio.schema.cfs import CfsConfig, CfsMessageConfig
from spacemissionstudio.schema.firmware import (CriterionConfig, FirmwareConfig, FirmwareProject, InterfaceRef, SilCommand,
                                               SilFault, SilSetup, SourceConfig)
from spacemissionstudio.schema.flight_software import FlightSoftwareConfig, FswModeConfig, FswModuleConfig, ModeTransitionConfig
from spacemissionstudio.schema.payloads import (AltimeterConfig, BroadbandConfig, InfraredBandConfig, InfraredConfig,
                                                OccultationConfig, OpticalBandConfig, OpticalConfig, PayloadConfig, PayloadsConfig,
                                                RadarConfig, ReceiverConfig, SpaceTargetConfig, SurveillanceConfig,
                                                TrafficRegionConfig, UserPlaceConfig)
from spacemissionstudio.schema.scenario import (
    CommsPointingConfig,
    ContactStudyConfig,
    ConstantThrustConfig,
    DataHandlingConfig,
    DetumbleConfig,
    DispersionConfig,
    FuelTankConfig,
    GeoStationKeepingConfig,
    GravityConfig,
    GroundStationConfig,
    InstrumentConfig,
    LinkConfig,
    MagneticMomentumManagementConfig,
    MomentumDumpingConfig,
    MonteCarloConfig,
    MonteCarloRequirementConfig,
    LandmarkNavigationConfig,
    OpticalNavigationConfig,
    OrbitIC,
    PhasingKeepingConfig,
    PowerConfig,
    RoeTargetConfig,
    RFLinkConfig,
    Scenario,
    SensorConfig,
    ActuatorConfig,
    ApproachConfig,
    DockingConfig,
    HingedSegmentConfig,
    SimSettings,
    SlidingSegmentConfig,
    SolarArrayConfig,
    SpacecraftConfig,
    SpaceWeatherConfig,
    StationKeepingConfig,
)

# 3.0: ESA AD10 Sec. 5.2, now the parameter propellant_budget.operations_drag_coeff (config.parameters)
OPERATIONS_DRAG_COEFF = registry.default("propellant_budget.operations_drag_coeff")  # [-]

OUT_DIR = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"

_RPM_TO_RAD_S = math.pi / 30.0


def _box_inertia(mass_kg: float, size_m: tuple) -> list:
    """Row-major principal inertia [kg*m^2] of a uniform box of ``size_m``
    (x, y, z) [m]: I_xx = m (y^2 + z^2) / 12, and so on."""
    x, y, z = size_m
    return [round(mass_kg * (y * y + z * z) / 12.0, 1), 0.0, 0.0,
            0.0, round(mass_kg * (x * x + z * z) / 12.0, 1), 0.0,
            0.0, 0.0, round(mass_kg * (x * x + y * y) / 12.0, 1)]


# Every template flies a 100-500 kg spacecraft, the class this app is for.
# Three buses, each with an inertia derived from its own mass and size:
_MICROSAT_MASS_KG = 150.0  # [kg]
_MICROSAT_SIZE_M = (0.8, 0.8, 1.0)  # [m] -> I = 20.5, 20.5, 16.0 kg*m^2
_SMALLSAT_MASS_KG = 300.0  # [kg]
_SMALLSAT_SIZE_M = (1.2, 1.2, 1.5)  # [m] -> I = 92.3, 92.3, 72.0 kg*m^2
_WING_MASS_KG = 8.0  # [kg] each of template 27's two wings
_WING_SIZE_M = (2.4, 1.0)  # [m] span, width
_WING_FIRST_MODE_HZ = 0.2  # [Hz] assumed, with the hub held fixed
_WING_DAMPING_RATIO = 0.005  # [-] assumed structural damping
_FLEX_DURATION_DAYS = 0.1  # [day] about one and a half orbits
_LARGE_SMALLSAT_MASS_KG = 500.0  # [kg]
_LARGE_SMALLSAT_SIZE_M = (1.2, 1.2, 1.6)  # [m] -> I = 166.7, 166.7, 120.0 kg*m^2

# A 6 N*m*s, 50 mN*m wheel at up to 6000 RPM: the size of the VECTRONIC
# VRW-D-6 in engine/device_catalog.py, which suits the 150 kg bus. "custom"
# derives the rotor inertia from maxMomentum/Omega_max, so any maxMomentum
# a wizard sets stays valid (a named Honeywell type accepts only three).
_MICROSAT_WHEEL = {"rw_type": "custom", "maxMomentum": 6.0, "Omega_max": 6000.0, "u_max": 0.05}


def _corner_thrusters(half_size_m: tuple, max_thrust_n: float, **extra) -> list:
    """Eight thrusters on the bus corners, two per couple axis (the layout
    of Basilisk's examples/BskSim, scaled to this bus). Returns one
    thruster ``params`` dict each."""
    hx, hy, hz = half_size_m
    positions = [[-hx, -hy, hz], [hx, -hy, -hz], [hx, -hy, hz], [hx, hy, -hz],
                 [hx, hy, hz], [-hx, hy, -hz], [-hx, hy, hz], [-hx, -hy, -hz]]
    directions = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0],
                  [-1, 0, 0], [1, 0, 0], [0, -1, 0], [0, 1, 0]]
    return [{"r_B": pos, "tHat_B": direction, "MaxThrust": max_thrust_n, **extra}
            for pos, direction in zip(positions, directions)]

# Skewed-pyramid 4-wheel layout, beta=52deg -- the exact spin axes
# examples/scenarioMtbMomentumManagement.py uses, computed here (not
# copied as decimals) so the values stay traceably derived from that
# same beta angle.
_MTB_DEMO_BETA_RAD = 52.0 * math.pi / 180.0
_MTB_DEMO_RW_AXES = [
    [0.0, math.cos(_MTB_DEMO_BETA_RAD), math.sin(_MTB_DEMO_BETA_RAD)],
    [0.0, math.sin(_MTB_DEMO_BETA_RAD), -math.cos(_MTB_DEMO_BETA_RAD)],
    [math.cos(_MTB_DEMO_BETA_RAD), -math.sin(_MTB_DEMO_BETA_RAD), 0.0],
    [-math.cos(_MTB_DEMO_BETA_RAD), -math.sin(_MTB_DEMO_BETA_RAD), 0.0],
]

# -- Sun-synchronous (10:30 AM LTAN) orbit + Berlin ground station ---------
# Real user request: templates should default to a realistic Sun
# -synchronous orbit (10:30 AM local time of ascending node -- the most
# common real operational choice for Earth-observation/commercial
# smallsats) and a Berlin, Germany ground station, wherever a template's
# own lesson doesn't specifically need something else (GEO/Walker
# -coverage/transfer-trajectory geometry, or a sun-angle/geomagnetic-field
# -sensitive demo whose numeric claims were confirmed against its CURRENT
# orbit -- see each affected build_*() function's own comment for which
# templates keep their existing orbit and why).
#
# sun_synchronous_inclination_deg()/raan_for_ltan_deg() used to be defined
# HERE, as this dev-only generator script's own private helpers -- moved
# to engine.orbit_design (Phase 6 audit fix) so the running app can import
# the exact same, already-verified implementation these 12 templates rely
# on, instead of a user having no way to reproduce a Sun-synchronous orbit
# by hand when building a bespoke scenario from scratch. See that
# module's own docstring for the full verification details (J2 secular
# RAAN-rate derivation, the three real Sun-right-ascension reference
# points). This is a pure import -- zero behavior change here.


def _template_raan_for_ltan_deg(epoch_utc: str, ltan_hour: float = DEFAULT_LTAN_HOUR) -> float:
    """The RAAN [deg] the bundled templates were built with: the true Sun's
    right ascension of date (the Astronomical Almanac's low-precision
    formula) + 15 deg/h * (LTAN - 12 h), rounded to 0.01 deg.

    engine.orbit_design.raan_for_ltan_deg now uses the mean Sun in J2000
    (audit 2026-12 SIM-03). The bundled templates keep their RAAN values,
    so their results do not change: this frozen copy keeps a rerun of this
    script from moving them. Their LTAN in mean solar time is a few minutes
    off the nominal one (about 10:35 for "10:30" at 2030-01-01).
    """
    from datetime import datetime

    from spacemissionstudio.schema.epochs import parse_epoch_utc

    days_since_j2000 = (parse_epoch_utc(epoch_utc) - datetime(2000, 1, 1, 12, 0, 0)).total_seconds() / 86400.0
    mean_longitude_deg = (280.460 + 0.9856474 * days_since_j2000) % 360.0
    mean_anomaly_rad = math.radians((357.528 + 0.9856003 * days_since_j2000) % 360.0)
    ecliptic_longitude_rad = math.radians((
        mean_longitude_deg
        + 1.915 * math.sin(mean_anomaly_rad)
        + 0.020 * math.sin(2.0 * mean_anomaly_rad)
    ) % 360.0)
    obliquity_rad = math.radians(23.439 - 0.0000004 * days_since_j2000)
    ra_deg = math.degrees(math.atan2(math.cos(obliquity_rad) * math.sin(ecliptic_longitude_rad),
                                     math.cos(ecliptic_longitude_rad))) % 360.0
    return round((ra_deg + 15.0 * (ltan_hour - 12.0)) % 360.0, 2)


def _berlin_ground_station(**overrides) -> GroundStationConfig:
    """Berlin, Germany (city-center reference: Alexanderplatz, ~34 m
    above the WGS84 ellipsoid) -- the real user-requested baseline ground
    station for every template that has one.
    """
    params = dict(name="berlin-gs", latitude_deg=52.5200, longitude_deg=13.4050, altitude_m=34.0,
                  min_elevation_deg=10.0)
    params.update(overrides)
    return GroundStationConfig(**params)


def _real_space_weather() -> SpaceWeatherConfig:
    """Drag from NRLMSISE-00 driven by real data shipped with the app
    (``source="bundled"``: CelesTrak's observed record, then NASA MSFC's
    50th-percentile prediction, the nominal case) -- a fresh instance per
    call, since ``SpaceWeatherConfig`` is mutable. Solar activity
    "Conservative" in Propagation setup is MSFC's 95th percentile (ESA
    AD10 Sec. 5.9, operations).
    """
    return SpaceWeatherConfig(source="bundled", atmosphere_model="nrlmsise00", forecast_percentile=50.0)


def _save(scenario: Scenario, filename: str) -> None:
    attach_stock_models(scenario, filename)  # every spacecraft gets a 3D model (decisions MDL-1, MDL-2)
    scenario.validate()  # fail loudly here, not for whoever opens the file later
    path = OUT_DIR / filename
    scenario.save(path)
    print(f"wrote {path}")


def build_01_two_body_circular_orbit() -> Scenario:
    return Scenario(
        name="01 - Two-body circular orbit",
        description=(
            DESCRIPTIONS["01"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        sim_settings=SimSettings(duration_days=1.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6778.0, eccentricity=0.0,
                               inclination_deg=sun_synchronous_inclination_deg(6778.0),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_LARGE_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_LARGE_SMALLSAT_MASS_KG, _LARGE_SMALLSAT_SIZE_M),
            ),
        ],
    )


def build_02_elliptical_orbit_with_perturbations() -> Scenario:
    return Scenario(
        name="02 - Elliptical orbit with perturbations",
        description=(
            DESCRIPTIONS["02"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=3.0, dynamics_task_rate_s=1.0, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=24396.0, eccentricity=0.7,
                               inclination_deg=28.5, raan_deg=0.0, arg_periapsis_deg=180.0, true_anomaly_deg=0.0),
                dry_mass_kg=_LARGE_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_LARGE_SMALLSAT_MASS_KG, _LARGE_SMALLSAT_SIZE_M),
            ),
        ],
    )


# Template 03's equipment list (follow-up FU-TD): a 500 kg geostationary communications satellite, 500 kg in
# all (its dry mass, which the 3D model holds: mass_in_model), each mass that of the model's parts (decision
# SM-2). Same layout as _T23_EQUIPMENT; synthetic example values, like template 38's.
_T03_EQUIPMENT = {
    "structure": ("structure", "structure", "layout", 163.2, ()),
    "solar wings (2)": ("power", "solar_array", "pre_release", 32.9, ()),
    # 4.6 kg each with its stand; the second drive kit.PUBLISHED names needs 5 W
    "solar array drives (2)": ("power", "mechanisms", "existing", 9.2, (("on", 10.0, None, 1.0),)),
    "battery": ("power", "battery", "existing", 18.0, ()),
    "PCDU": ("power", "electronics", "released", 14.0, (("on", 45.0, 55.0, 1.0),)),
    "OBC": ("OBC", "electronics", "existing", 2.3, (("on", 20.0, 25.0, 1.0),)),
    "star tracker": ("AOCS", "electronics", "existing", 1.2, (("on", 8.0, 10.0, 1.0),)),
    "Earth sensor": ("AOCS", "electronics", "existing", 2.5, (("on", 6.0, None, 1.0),)),
    "sun sensors (6)": ("AOCS", "electronics", "existing", 0.3, (("on", 0.5, None, 1.0),)),
    "IMU": ("AOCS", "electronics", "existing", 0.8, (("on", 12.0, 15.0, 1.0),)),
    "reaction wheels (4)": ("AOCS", "mechanisms", "existing", 24.0, (("on", 30.0, 90.0, 1.0),)),
    "propulsion (tank, thrusters, valves)": ("propulsion", "propulsion", "pre_release", 22.1,
                                             (("standby", 5.0, None, 1.0), ("firing", 45.0, 60.0, 1.0))),
    "TT&C transponder": ("TT&C", "electronics", "existing", 1.5, (("on", 30.0, 35.0, 1.0),)),
    "Ku-band amplifiers (12)": ("payload", "electronics", "pre_release", 100.0, (("off", 0.0, None, 1.0),
                                                                               ("on", 1350.0, 1450.0, 1.0))),
    "Ku-band receivers and multiplexers": ("payload", "electronics", "released", 40.0,
                                           (("off", 0.0, None, 1.0), ("on", 90.0, 100.0, 1.0))),
    "reflectors and feeds": ("payload", "structure", "pre_release", 14.7, ()),
    "harness": ("harness", "wire_harness", "estimated", 32.5, ()),
    "thermal hardware (heat pipes, radiators, heaters)": ("thermal", "thermal", "layout", 10.8,
                                                         (("on", 80.0, 120.0, 1.0),)),
    "trim masses": ("structure", "structure", "estimated", 10.0, ()),
}
# mode: (duty cycle, {item: power mode}); the duty cycles add up to 1. North-south and east-west burns take
# about 4 % of the time; safe mode is the small rest after an anomaly.
_T03_ALWAYS_ON = {"PCDU": "on", "OBC": "on", "star tracker": "on", "Earth sensor": "on",
                  "sun sensors (6)": "on", "IMU": "on", "reaction wheels (4)": "on", "TT&C transponder": "on",
                  "solar array drives (2)": "on",
                  "thermal hardware (heat pipes, radiators, heaters)": "on"}
_T03_MODES = {
    "service": (0.95, {**_T03_ALWAYS_ON, "propulsion (tank, thrusters, valves)": "standby",
                       "Ku-band amplifiers (12)": "on", "Ku-band receivers and multiplexers": "on"}),
    "station keeping": (0.04, {**_T03_ALWAYS_ON, "propulsion (tank, thrusters, valves)": "firing",
                               "Ku-band amplifiers (12)": "on", "Ku-band receivers and multiplexers": "on"}),
    "safe": (0.01, {**_T03_ALWAYS_ON, "propulsion (tank, thrusters, valves)": "standby",
                    "Ku-band amplifiers (12)": "off", "Ku-band receivers and multiplexers": "off"}),
}


def build_03_geo_station_keeping() -> Scenario:
    # A 500 kg spacecraft in the 10 deg E slot (a European one), held in a
    # +/-0.05 deg longitude box and below 0.05 deg inclination. It starts in
    # Earth's TRUE equator (engine.orbit_design.geostationary_elements_deg):
    # i = 0 in J2000 is already ~0.17 deg inclined to it by 2030, which the
    # first real run showed as an immediate north-south burn. a = 42166.2 km
    # is the geosynchronous radius once J2 is included. Confirmed in a real
    # Basilisk run, see tests/test_template_claims.py.
    from spacemissionstudio.schema.scenario import PropellantBudgetConfig

    epoch = "2030-01-01T00:00:00"
    inclination_deg, raan_deg, true_anomaly_deg = geostationary_elements_deg(epoch, 10.0)
    return Scenario(
        name="03 - GEO station-keeping",
        description=(
            DESCRIPTIONS["03"]
        ),
        epoch_utc=epoch,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=45.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="geo-sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=42166.2, eccentricity=0.0,
                               inclination_deg=inclination_deg, raan_deg=raan_deg, arg_periapsis_deg=0.0,
                               true_anomaly_deg=true_anomaly_deg),
                dry_mass_kg=_LARGE_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_LARGE_SMALLSAT_MASS_KG, _LARGE_SMALLSAT_SIZE_M),
                enable_srp=True, srp_coeff=1.3, srp_area_m2=8.0,
                geo_station_keeping=GeoStationKeepingConfig(
                    target_longitude_deg=10.0, longitude_deadband_deg=0.05, inclination_max_deg=0.05,
                    thrust_n=1.0, isp_s=220.0, propellant_kg=50.0,  # [N], [s] (hydrazine), [kg]
                ),
                # A 15-year life ending in the graveyard orbit (follow-up FU-TD): the run's north-south and
                # east-west delta-V scaled to 15 years, the disposal computed (AD10 Sec. 6.3.1.3).
                propellant_budget=PropellantBudgetConfig(mission_years=15.0, disposal="graveyard"),  # [year]
                budgets=_t23_budgets(_T03_EQUIPMENT, _T03_MODES, mass_in_model=True),
            ),
        ],
    )


def build_04_walker_constellation() -> Scenario:
    # 700 km is genuinely drag-relevant LEO altitude -- drag/SRP enabled
    # on the shared template so generate_walker_constellation() copies it
    # onto every satellite (see this function's own description update
    # below for the reasoning).
    template = SpacecraftConfig(
        name="placeholder",  # replaced per-satellite by generate_walker_constellation()
        orbit=OrbitIC(type="classical_elements", semi_major_axis_km=1.0, eccentricity=0.0,
                       inclination_deg=0.0, raan_deg=0.0, arg_periapsis_deg=0.0, mean_anomaly_deg=0.0,
                       anomaly_type="mean"),
        dry_mass_kg=180.0,
        inertia_kg_m2=_box_inertia(180.0, _MICROSAT_SIZE_M),
        enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=1.0,
        enable_srp=True, srp_coeff=1.3, srp_area_m2=1.0,
    )
    request = WalkerConstellationRequest(
        total_satellites=6, num_planes=2, phasing_factor=1, altitude_km=700.0, inclination_deg=53.0,
        pattern="delta", name_prefix="leo",
    )
    spacecraft = generate_walker_constellation(request, template)
    return Scenario(
        name="04 - Walker delta constellation",
        description=(
            DESCRIPTIONS["04"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=1.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        space_weather=_real_space_weather(),
        # Two of the operations templates' stations, one in each hemisphere
        # (template detail wave 2, TD-07): the constellation's coverage.
        ground_stations=[_station(*item) for item in _OPS_STATIONS if item[0] in ("berlin-gs", "santiago-gs")],
        spacecraft=spacecraft,
    )


def build_05_formation_flying_phasing() -> Scenario:
    return Scenario(
        name="05 - Formation flying (phasing control)",
        description=(
            DESCRIPTIONS["05"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="orbit_only",
        # third_body_perturbers=["sun", "moon"]: follower-1's station_keeping
        # (below, required by phasing_keeping) needs the real eclipse shadow
        # factor for its eclipse-gated reboost burn, which needs a sun
        # ephemeris -- see engine.service.SimulationService.build()'s own
        # SimulationServiceError if this is missing (caught on a real run:
        # this template originally had an empty third_body_perturbers list).
        # "moon" added alongside "sun" for full-perturbation realism (see
        # this function's own description update above).
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        # duration_days=90.0 -- a real user pointed out that a short run here
        # isn't interesting: phasing_keeping's whole point is the LONG-TERM
        # along-track drift/correction cycle and its accumulated delta-V, and
        # a 24-day run (an earlier revision of this template) never drifts
        # far enough to trigger even one correction -- confirmed directly
        # against a real Basilisk run (degree-10 Earth gravity, no Sun/Moon/
        # drag): over 90 days the separation drifts to phasing_keeping's 10%
        # tolerance band around day 28, which fires one real correction that
        # brings it back in ~2.4 days, keeping it within ~45-52 km for
        # ~0.014 m/s of phasing delta-V (re-verified with the 3-day default
        # correction window; 21 days gave ~0.003 m/s over ~2 weeks) -- exactly the
        # "drift, then correct" behavior this controller exists to show, not
        # visible at 24 days.
        #
        # 90 days (not longer) is also a real platform ceiling, not just a
        # stylistic choice: Basilisk's own nanoToSec() (C++,
        # src/architecture/utilities/macroDefinitions.h) can only exactly
        # represent a nanosecond count up to 2**53 ns (~104.25 days) as a
        # double; past that it prints a stderr error on EVERY call and
        # returns NaN, poisoning all downstream time-dependent math (hit
        # directly in this audit with a 180-day test run: simulated time
        # barely progressed past the cliff at all). 90 days stays safely
        # clear of that limit with margin -- see SimSettings.validate()'s
        # own upper bound on duration_days, added for exactly this reason.
        sim_settings=SimSettings(duration_days=90.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        space_weather=_real_space_weather(),
        spacecraft=[
            SpacecraftConfig(
                name="chief-1",
                # eccentricity=0.001, not 0.0 -- both orbits used to be exactly
                # circular, which crashed on a real run: orbitalMotion.rv2elem()
                # (used by engine.orbit_maintenance.PhasingKeepingController to
                # measure each spacecraft's along-track phase) only trusts its
                # stable near-circular formula below e=1e-11, and this
                # template's own sun third-body perturbation and commanded
                # thrust are enough to push a nominally-circular orbit's real,
                # propagated eccentricity above that -- at which point rv2elem()
                # silently falls back to measuring phase from the eccentricity
                # VECTOR's direction, which is numerically meaningless (noise
                # -dominated) once eccentricity is that close to zero. A small,
                # deliberate eccentricity (0.001) keeps rv2elem() safely on its
                # normal, stable branch for SMA/e/i recovery -- but
                # PhasingKeepingController no longer uses rv2elem()'s own
                # (e, omega, f) decomposition for its phase error AT ALL (see
                # that class's own "Numerical conditioning of the phase error"
                # docstring section: it was found, by audit against a real
                # Basilisk build with real J2 active on exactly these elements,
                # to be independently singular at this same e -> 0 regime no
                # matter how small a deliberate eccentricity is chosen --
                # replaced with a numerically robust argument-of-latitude
                # computed directly from r/v).
                #
                # The "~7 km of altitude variation -- well inside
                # station_keeping's deadband once smoothed over one orbital
                # period" claim this comment used to make here was WRONG,
                # also found only once checked against a real Basilisk build
                # with real (degree >= 2) spherical-harmonics gravity active:
                # a one-orbital-period boxcar average of the RAW osculating
                # altitude at these elements converges to a STABLE ~545 km,
                # not the ~550 km target -- a genuine ~5 km secular offset
                # between the osculating semi-major axis this orbit is
                # initialized with and the true time-averaged radius under
                # real J2 (confirmed stable across 1/2/3/5/10-orbital-period
                # windows alike, so this is not averaging noise/bias from an
                # imperfect window length -- it is real), on top of which
                # J2's own short-period altitude oscillation adds further
                # swing. A 2 km deadband has no margin over either -- see
                # station_keeping's own deadband_km below, widened for
                # exactly this reason.
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.001,
                               inclination_deg=sun_synchronous_inclination_deg(6928.0, 0.001),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=400.0,
                inertia_kg_m2=_box_inertia(400.0, _SMALLSAT_SIZE_M),
                enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=1.0,
                enable_srp=True, srp_coeff=1.3, srp_area_m2=1.0,
                # chief-1 needs its OWN station_keeping too -- a real
                # design bug, found from direct user feedback: a "chief"
                # that holds no altitude at all isn't a chief, it's just an
                # uncontrolled object the follower happens to be phased
                # against -- and it directly contradicts
                # engine.formation.py's own stated design for this exact
                # two-spacecraft shape ("the two-satellite 'chief holds
                # station, follower holds formation' case
                # 05_formation_flying_phasing.json demonstrates by hand" --
                # see that module's own docstring, written when this
                # template was first built but never actually implemented
                # here). Same hardware as follower-1's own station_keeping
                # below -- a realistic "sister satellite" pair, not a
                # special case.
                station_keeping=StationKeepingConfig(
                    target_altitude_km=550.0, deadband_km=15.0, thrust_n=0.05, isp_s=1500.0, propellant_kg=5.0,
                ),
            ),
            SpacecraftConfig(
                name="follower-1",
                # anomaly_type="mean", mean_anomaly_deg=0.413509 (not
                # true_anomaly_deg=-0.5) -- a real design-intent bug, found
                # from direct user feedback: the ORIGINAL -0.5 deg offset put
                # follower-1 trailing chief-1 by ~60 km while
                # phasing_keeping's target_separation_km=50.0 (below) is
                # defined as a LEADING separation (see
                # PhasingKeepingController's own docstring: always a
                # positive, "B leads A" distance) -- so the default run
                # didn't demonstrate "hold a fixed formation distance with a
                # small margin of error" at all; it demonstrated a one-time,
                # 110 km realignment maneuver that passes close by the chief
                # on the way (see duration_days's own comment below for that
                # whole investigation). phasing_keeping is a FORMATION
                # -KEEPING controller, not a rendezvous/phasing-transfer
                # planner -- its correct default demo is steady-state
                # maintenance, not a transition between two different
                # relative states.
                #
                # Fixed by placing follower-1's own initial mean anomaly
                # EXACTLY at the target separation from chief-1's (chief is
                # at true_anomaly_deg=0.0 above, which for ANY eccentricity
                # is exactly mean anomaly 0.0 too -- true and mean anomaly
                # are identically 0 at periapsis, no approximation here):
                # along_track_rad = target_separation_km * 1000 / chief_sma_m
                #                 = 50000 / 6928000 = 0.0072171 rad
                #                 = 0.413509 deg
                # -- the exact same arc-length relation both
                # engine.orbit_maintenance.SeparationSchedule and
                # engine.formation.generate_phasing_follower() already use
                # (the latter is this exact fix's own precedent: the
                # "Generate phasing formation..." GUI generator has ALWAYS
                # placed a new follower exactly at its target separation --
                # "Achieved to that exact value ... confirmed against a real
                # Basilisk run" per that function's own docstring -- this
                # template's hand-authored JSON was simply never updated to
                # match that same, already-correct design). Starting exactly
                # on target means the run now shows what phasing_keeping
                # actually does in normal operation: small, periodic
                # corrections holding the separation within
                # tolerance_fraction of target as real perturbations
                # (differential drag from follower-1's extra propellant
                # mass, J2, Sun/Moon) nudge it off -- never a large
                # transition, never passing the chief.
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.001,
                               inclination_deg=sun_synchronous_inclination_deg(6928.0, 0.001),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, anomaly_type="mean", mean_anomaly_deg=0.413509),
                dry_mass_kg=400.0,
                inertia_kg_m2=_box_inertia(400.0, _SMALLSAT_SIZE_M),
                enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=1.0,
                enable_srp=True, srp_coeff=1.3, srp_area_m2=1.0,
                station_keeping=StationKeepingConfig(
                    # deadband_km=15.0, not 2.0 -- widened by audit (see the
                    # orbit= comment above): this orbit's own real, natural
                    # (non-decaying) J2 + eccentricity altitude variation is
                    # already ~5-10 km, which a 2 km deadband has no margin
                    # over at all, so the smoothed altitude reads "below
                    # target" from legitimate orbital mechanics alone -- not
                    # real secular (e.g. drag) decay -- and the controller
                    # (correctly, by its own design) burns to correct it,
                    # confirmed on a real Basilisk run to fire continuously
                    # for ~7 real hours straight at deadband_km=2.0. Standard
                    # industry practice for a real deadband is to size it
                    # with margin over an orbit's own natural short-period
                    # variation, not just "as tight as the mission can
                    # tolerate" -- 15 km comfortably covers this orbit's
                    # natural swing while still catching genuine drag decay
                    # (this template's own enable_drag=True) well before it
                    # could matter.
                    target_altitude_km=550.0, deadband_km=15.0, thrust_n=0.05, isp_s=1500.0, propellant_kg=5.0,
                ),
                phasing_keeping=PhasingKeepingConfig(
                    chief_spacecraft="chief-1", target_separation_km=[50.0],
                ),
            ),
        ],
    )


def build_06_attitude_pointing_basic() -> Scenario:
    return Scenario(
        name="06 - Basic attitude pointing (idealized actuation)",
        description=(
            DESCRIPTIONS["06"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        # Gravity harmonics/third-body added for realism (invisible to the
        # attitude-pointing lesson below); drag/SRP deliberately NOT
        # enabled -- this template's own role is to stay the SIMPLE
        # version ('07' is explicitly "the realistic counterpart").
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        # dynamics_task_rate_s=0.1 (NOT the schema's own 10.0 default, and
        # NOT this template's previous 1.0): confirmed directly against a
        # real Basilisk build that idealized-actuation mrpFeedback control
        # (engine/fsw.py's DEFAULT_MRP_GAINS, K=3.5/P=30 -- lifted from
        # Basilisk's own examples/BskSim reference, which runs its FSW task
        # at fswRate=0.1s) goes numerically unstable -- sigma_BN reaches
        # NaN within ~15 task ticks -- at 1.0s with this template's inertia
        # (then 12.5 kg*m^2), because mrpFeedback's commanded torque is a
        # zero-order hold applied for the WHOLE task period: a coarser
        # period needs a proportionally weaker P relative to inertia to stay
        # discrete-time stable (see _osculating_elements()'s own
        # SimulationServiceError message in engine/service.py, which already
        # names exactly this failure mode). 0.1s matches the reference
        # fswRate this K/P pair is tuned against and was confirmed stable
        # (no NaN) over this template's full duration. See HISTORY.md for
        # the full investigation -- this is a general risk for ANY
        # idealized-actuation spacecraft left on a coarse
        # dynamics_task_rate_s, not specific to this template.
        sim_settings=SimSettings(duration_days=0.05, dynamics_task_rate_s=0.1, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0,
                               inclination_deg=sun_synchronous_inclination_deg(6928.0),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_SMALLSAT_MASS_KG - 2 * _WING_MASS_KG, _SMALLSAT_SIZE_M),
                sigma_bn_init=[0.1, 0.2, -0.15],
                omega_bn_b_init_rad_s=[0.001, -0.001, 0.0005],
                fsw_mode="hillPoint",
                # As template 51's wing-1, 1.8 m long: no power budget here, so the drives only turn the wings.
                solar_arrays=_wings_on_drives(_SMALLSAT_SIZE_M[2] / 2.0, 0.45, (1.8, 1.0), _WING_MASS_KG,
                                              _WING_FIRST_MODE_HZ, _WING_DAMPING_RATIO, 0.0),
            ),
        ],
    )


def build_07_attitude_pointing_with_adcs_hardware() -> Scenario:
    return Scenario(
        name="07 - Attitude pointing with real ADCS hardware",
        description=(
            DESCRIPTIONS["07"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        # third_body_perturbers=["sun", "moon"]: sat-1's PowerConfig (below)
        # needs the real eclipse shadow factor for its solar-panel power
        # generation, which needs a sun ephemeris -- same reasoning as '05'
        # -- and sunSafePoint's own sun-pointing already conceptually wants
        # a real sun to point at. See engine.service.SimulationService.
        # build()'s own SimulationServiceError if this is missing (caught
        # on a real run: this template originally had an empty
        # third_body_perturbers list). "moon" added alongside "sun" for
        # full-perturbation realism (see this function's own description
        # update above).
        # Degree 80 and albedo: the detailed environment (template detail review TD-01, TD-07).
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"], albedo=True),
        sim_settings=SimSettings(duration_days=0.05, dynamics_task_rate_s=1.0, integrator="rkf78"),
        space_weather=_real_space_weather(),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0,
                               inclination_deg=sun_synchronous_inclination_deg(6928.0),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=1.0,
                enable_srp=True, srp_coeff=1.3, srp_area_m2=1.0,
                sigma_bn_init=[0.1, 0.2, -0.15],
                omega_bn_b_init_rad_s=[0.001, -0.001, 0.0005],
                # The flight detail (template detail review TD-02 to TD-04,
                # decision TD-W1-1): the catalog's ASTRO APS star tracker and
                # ARIETIS-NS gyro, an SS200 sun sensor on each face (css-1 on
                # +Z, the face sunSafePoint turns to the Sun), an MM200
                # magnetometer, four 6 N*m*s wheels in a pyramid, and the
                # navigation errors those sensors leave the flight software.
                sensors=flight_sensors(),
                actuators=pyramid_wheels(_MICROSAT_WHEEL),
                navigation_error=flight_navigation_error(seed=7),
                fsw_mode="sunSafePoint",
                # No control_params: the default gains are scaled to this
                # bus's inertia (engine.fsw._default_mrp_gains_for_inertia).
                # The unscaled K=3.5/P=30 (tuned for a 900 kg*m^2 spacecraft)
                # left an earlier 5 kg*m^2 version of this template in a
                # 30-degree oscillation.
                # The bus load of template 23's equipment list without its
                # payload and radio (about 35 W: computer, power unit, the
                # sensors, idle wheels, rods), and a 150 Wh battery, so that
                # the 0.3 m^2 of body cells (~115 W in sunlight, ~70 W orbit
                # average) recharge what each eclipse takes (~20 Wh, a 14 %
                # depth of discharge). It starts at 80 %.
                power=PowerConfig(panel_area_m2=0.3, panel_efficiency=0.28, battery_capacity_wh=150.0,
                                  bus_idle_power_w=35.0, battery_initial_soc=0.8),
            ),
        ],
    )


def build_08_mission_sequence_orbit_raise() -> Scenario:
    from spacemissionstudio.schema.command import Command

    return Scenario(
        name="08 - Mission sequence: impulsive orbit raise",
        description=(
            DESCRIPTIONS["08"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=1.0, dynamics_task_rate_s=10.0, integrator="rkf78"),
        space_weather=_real_space_weather(),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6778.0, eccentricity=0.0,
                               inclination_deg=sun_synchronous_inclination_deg(6778.0),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_LARGE_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_LARGE_SMALLSAT_MASS_KG, _LARGE_SMALLSAT_SIZE_M),
                enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=1.0,
                enable_srp=True, srp_coeff=1.3, srp_area_m2=1.0,
            ),
        ],
        mission_sequence=[
            Command(kind="propagate", label="Coast before burn",
                    params={"stop_condition": "duration", "duration_days": 0.1}),
            Command(kind="report", label="Before burn", params={"series": []}),
            Command(kind="maneuver", label="Prograde raise burn",
                    params={"spacecraft": "sat-1", "delta_v_m_s": [50.0, 0.0, 0.0], "frame": "vnb"}),
            Command(kind="propagate", label="Coast after burn",
                    params={"stop_condition": "duration", "duration_days": 0.5}),
            Command(kind="report", label="After burn", params={"series": []}),
        ],
    )


def build_09_monte_carlo_dispersion_analysis() -> Scenario:
    return Scenario(
        name="09 - Monte Carlo dispersion analysis",
        description=(
            DESCRIPTIONS["09"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        sim_settings=SimSettings(duration_days=1.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6778.0, eccentricity=0.0,
                               inclination_deg=sun_synchronous_inclination_deg(6778.0),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_LARGE_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_LARGE_SMALLSAT_MASS_KG, _LARGE_SMALLSAT_SIZE_M),
            ),
        ],
        monte_carlo=MonteCarloConfig(
            enabled=True, num_runs=20, thread_count=1,
            dispersions=[
                DispersionConfig(spacecraft="sat-1", quantity="dry_mass_kg", kind="normal",
                                   mean=500.0, std_deviation=25.0),
            ],
        ),
    )


def build_10_gravity_gradient_torque() -> Scenario:
    return Scenario(
        name="10 - Gravity gradient torque (uncontrolled)",
        description=(
            DESCRIPTIONS["10"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        # Point-mass gravity only, no third-body perturbers, no drag/SRP --
        # isolates the gravity-gradient effect from every other torque/
        # perturbation source, same "isolate the one concept" role as '01'/
        # '06'/'09'.
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        sim_settings=SimSettings(duration_days=0.5, dynamics_task_rate_s=5.0, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6778.0, eccentricity=0.0,
                               inclination_deg=sun_synchronous_inclination_deg(6778.0),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                # An elongated 1 x 1 x 2 m bus: the spread between Izz and
                # Ixx/Iyy is what gravity gradient acts on.
                dry_mass_kg=_LARGE_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_LARGE_SMALLSAT_MASS_KG, (1.0, 1.0, 2.0)),  # [kg*m^2] 208.3/208.3/83.3
                sigma_bn_init=[0.0, 0.0, 0.0],
                omega_bn_b_init_rad_s=[0.0, 0.0, 0.0],
                enable_gravity_gradient=True,
            ),
        ],
    )


def build_11_thruster_attitude_control() -> Scenario:
    return Scenario(
        name="11 - Attitude control via thrusters (no reaction wheels)",
        description=(
            DESCRIPTIONS["11"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        sim_settings=SimSettings(duration_days=0.01, dynamics_task_rate_s=0.5, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0,
                               inclination_deg=45.0, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_SMALLSAT_MASS_KG, _SMALLSAT_SIZE_M),
                sigma_bn_init=[0.3, 0.2, -0.1],
                omega_bn_b_init_rad_s=[0.0, 0.0, 0.0],
                fsw_mode="inertial3D",
                fsw_params={"sigma_R0N": [0.0, 0.0, 0.0]},
                # Default (inertia-scaled) gains. On an earlier 10 kg*m^2
                # version they asked for on-times below the thrusters' 20 ms
                # minimum, so the thrusters barely fired; on this bus they
                # do not.
                actuators=[
                    ActuatorConfig(kind="thruster", name=f"thr-{i + 1}", params=params)
                    for i, params in enumerate(_corner_thrusters((0.6, 0.6, 0.75), 1.0))  # [m], [N]
                ],
            ),
        ],
    )


def build_12_reaction_wheel_momentum_dumping() -> Scenario:
    return Scenario(
        name="12 - Reaction wheel momentum dumping",
        description=(
            DESCRIPTIONS["12"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        sim_settings=SimSettings(duration_days=0.01, dynamics_task_rate_s=1.0, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0,
                               inclination_deg=sun_synchronous_inclination_deg(6928.0),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_LARGE_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_LARGE_SMALLSAT_MASS_KG, _LARGE_SMALLSAT_SIZE_M),
                sigma_bn_init=[0.0, 0.0, 0.0],
                omega_bn_b_init_rad_s=[0.0, 0.0, 0.0],
                fsw_mode="inertial3D",
                fsw_params={"sigma_R0N": [0.0, 0.0, 0.0]},
                actuators=[
                    ActuatorConfig(kind="reaction_wheel", name="rw-1",
                                     params={"gsHat_B": [0.7071, 0.0, 0.7071], "rw_type": "Honeywell_HR12",
                                             "maxMomentum": 12.0, "Omega": 4000.0}),
                    ActuatorConfig(kind="reaction_wheel", name="rw-2",
                                     params={"gsHat_B": [0.0, 0.7071, 0.7071], "rw_type": "Honeywell_HR12",
                                             "maxMomentum": 12.0, "Omega": 2000.0}),
                    ActuatorConfig(kind="reaction_wheel", name="rw-3",
                                     params={"gsHat_B": [-0.7071, 0.0, 0.7071], "rw_type": "Honeywell_HR12",
                                             "maxMomentum": 12.0, "Omega": 3500.0}),
                    ActuatorConfig(kind="reaction_wheel", name="rw-4",
                                     params={"gsHat_B": [0.0, -0.7071, 0.7071], "rw_type": "Honeywell_HR12",
                                             "maxMomentum": 12.0, "Omega": 0.0}),
                    *[
                        ActuatorConfig(kind="thruster", name=f"desat-{i + 1}", params=params)
                        for i, params in enumerate(_corner_thrusters(
                            (0.6, 0.6, 0.8), 1.0, thruster_type="MOOG_Monarc_1"))  # [m], [N]
                    ],
                ],
                momentum_dumping=MomentumDumpingConfig(hs_max=9.6, thr_min_fire_time=0.02, max_counter_value=100),  # [N*m*s], [s]
            ),
        ],
    )


def build_13_magnetic_torque_rod_momentum_management() -> Scenario:
    return Scenario(
        name="13 - Reaction wheel momentum management via magnetic torque rods",
        description=(
            DESCRIPTIONS["13"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        sim_settings=SimSettings(duration_days=120.0 / 1440.0, dynamics_task_rate_s=2.0, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6778.14, eccentricity=0.0,
                               inclination_deg=45.0, raan_deg=60.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                sigma_bn_init=[0.1, 0.2, -0.3],
                omega_bn_b_init_rad_s=[0.001, -0.01, 0.03],
                fsw_mode="inertial3D",
                fsw_params={"sigma_R0N": [0.0, 0.0, 0.0]},
                actuators=[
                    *[
                        ActuatorConfig(kind="reaction_wheel", name=f"rw-{i + 1}",
                                         params={"gsHat_B": axis, **_MICROSAT_WHEEL})
                        for i, axis in enumerate(_MTB_DEMO_RW_AXES)
                    ],
                    ActuatorConfig(kind="magnetic_torque_rod", name="mtb-1",
                                     params={"gtHat_B": [1.0, 0.0, 0.0], "max_dipole_a_m2": 15.0}),
                    ActuatorConfig(kind="magnetic_torque_rod", name="mtb-2",
                                     params={"gtHat_B": [0.0, 1.0, 0.0], "max_dipole_a_m2": 15.0}),
                    ActuatorConfig(kind="magnetic_torque_rod", name="mtb-3",
                                     params={"gtHat_B": [0.0, 0.0, 1.0], "max_dipole_a_m2": 15.0}),
                    ActuatorConfig(kind="magnetic_torque_rod", name="mtb-4",
                                     params={"gtHat_B": [0.70710678, 0.70710678, 0.0], "max_dipole_a_m2": 15.0}),
                ],
                magnetic_momentum_management=MagneticMomentumManagementConfig(
                    wheel_speed_biases_rad_s=[
                        800.0 * _RPM_TO_RAD_S, 600.0 * _RPM_TO_RAD_S, 400.0 * _RPM_TO_RAD_S, 200.0 * _RPM_TO_RAD_S,
                    ],
                    c_gain=0.003,
                ),
            ),
        ],
    )


def build_14_css_sun_heading_estimation() -> Scenario:
    return Scenario(
        name="14 - Sun-heading estimation from coarse sun sensors",
        description=(
            DESCRIPTIONS["14"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        # "sun" must be SPICE-tracked (third_body_perturbers) -- the CSS
        # estimation chain's sunInMsg needs the same SpicePlanetStateMsg
        # simpleNav's own truth sun direction uses (see engine.service.py's
        # SimulationServiceError guard for this exact requirement).
        gravity=GravityConfig(central_body="earth", central_body_degree=0, third_body_perturbers=["sun"]),
        # one orbit: through Earth's shadow (minutes 9.5 to 44.3) and out
        sim_settings=SimSettings(duration_days=5760.0 / 86400.0, dynamics_task_rate_s=1.0,  # [day], [s]
                                 integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0,
                               inclination_deg=45.0, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                sigma_bn_init=[0.1, 0.2, -0.15],
                omega_bn_b_init_rad_s=[0.001, -0.001, 0.0005],
                sensors=[
                    SensorConfig(kind="coarse_sun_sensor", name=f"css-{i + 1}",
                                   params={"nHat_B": nhat, "fov_deg": 160.0})
                    for i, nhat in enumerate([
                        [0.0, 0.707107, 0.707107], [0.707107, 0.0, 0.707107],
                        [0.0, -0.707107, 0.707107], [-0.707107, 0.0, 0.707107],
                        [0.0, -0.965926, -0.258819], [-0.707107, -0.353553, -0.612372],
                        [0.0, 0.258819, -0.965926], [0.707107, -0.353553, -0.612372],
                    ])
                ],
                actuators=[
                    ActuatorConfig(kind="reaction_wheel", name="rw-1",
                                     params={"gsHat_B": [1.0, 0.0, 0.0], **_MICROSAT_WHEEL}),
                    ActuatorConfig(kind="reaction_wheel", name="rw-2",
                                     params={"gsHat_B": [0.0, 1.0, 0.0], **_MICROSAT_WHEEL}),
                    ActuatorConfig(kind="reaction_wheel", name="rw-3",
                                     params={"gsHat_B": [0.0, 0.0, 1.0], **_MICROSAT_WHEEL}),
                ],
                fsw_mode="sunSafePoint",
                fsw_params={"sHatBdyCmd": [0.0, 0.0, 1.0], "use_css_estimation": True},
            ),
        ],
    )


def build_15_celestial_body_pointing() -> Scenario:
    return Scenario(
        name="15 - Direct celestial-body pointing (Moon)",
        description=(
            DESCRIPTIONS["15"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        # dynamics_task_rate_s=0.1: idealized (no actuator hardware)
        # mrpFeedback control with DEFAULT_MRP_GAINS needs this fine a rate
        # to stay discrete-time stable -- see '06's own comment and
        # HISTORY.md for the full investigation; confirmed directly for
        # this exact locationPointing/target_body combination in
        # tests/test_location_pointing_target_body.py.
        sim_settings=SimSettings(duration_days=0.05, dynamics_task_rate_s=0.1, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0,
                               inclination_deg=sun_synchronous_inclination_deg(6928.0),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_SMALLSAT_MASS_KG, _SMALLSAT_SIZE_M),
                sigma_bn_init=[0.1, 0.2, -0.15],
                omega_bn_b_init_rad_s=[0.001, -0.001, 0.0005],
                fsw_mode="locationPointing",
                fsw_params={"target_body": "moon", "pHat_B": [0.0, 0.0, 1.0]},
            ),
        ],
    )


def build_16_lambert_transfer() -> Scenario:
    from spacemissionstudio.schema.command import Command

    r_earth_m = 6378.0e3
    # Same timing as examples/scenarioLambertSolver.py: burn a quarter
    # orbit in, arrive half an orbit in. Burning at t = 0 instead puts the
    # transfer arc below Earth's surface (~6366 km), which
    # min_orbit_radius_m rejects; the coast also gives the first report
    # something recorded to show.
    maneuver_time_s = 2490.0  # [s] a quarter of the 9952 s orbit
    time_of_flight_s = 2490.0  # [s]

    return Scenario(
        name="16 - Lambert transfer: solving for a point-to-point delta-V",
        description=(
            DESCRIPTIONS["16"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        sim_settings=SimSettings(duration_days=0.2, dynamics_task_rate_s=10.0, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=10000.0, eccentricity=0.001,
                               inclination_deg=5.0, raan_deg=10.0, arg_periapsis_deg=10.0, true_anomaly_deg=10.0),
                dry_mass_kg=330.0,
                inertia_kg_m2=_box_inertia(330.0, _SMALLSAT_SIZE_M),
            ),
        ],
        mission_sequence=[
            Command(kind="propagate", label="Coast to burn point",
                    params={"stop_condition": "duration", "duration_days": maneuver_time_s / 86400.0}),
            Command(kind="report", label="Before transfer", params={"series": []}),
            Command(kind="lambert_transfer", label="Lambert transfer burn", params={
                "spacecraft": "sat-1",
                "target_position_m": [-(r_earth_m + 200.0e3), 0.0, 0.0],
                "time_of_flight_s": time_of_flight_s,
                "max_distance_target_m": 500.0,
                "min_orbit_radius_m": r_earth_m,
            }),
            Command(kind="propagate", label="Coast to arrival",
                    params={"stop_condition": "duration", "duration_days": time_of_flight_s / 86400.0}),
            Command(kind="report", label="After transfer (should match target_position_m)", params={"series": []}),
        ],
    )


def build_17_fuel_tank_depletion() -> Scenario:
    return Scenario(
        name="17 - Real propellant depletion (fuel tank)",
        description=(
            DESCRIPTIONS["17"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        sim_settings=SimSettings(duration_days=0.01, dynamics_task_rate_s=0.5, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0,
                               inclination_deg=45.0, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_SMALLSAT_MASS_KG, _SMALLSAT_SIZE_M),
                sigma_bn_init=[0.3, 0.2, -0.1],
                omega_bn_b_init_rad_s=[0.0, 0.0, 0.0],
                fsw_mode="inertial3D",
                fsw_params={"sigma_R0N": [0.0, 0.0, 0.0]},
                # Default (inertia-scaled) gains. On an earlier 10 kg*m^2
                # version they asked for on-times below the thrusters' 20 ms
                # minimum, so the thrusters barely fired; on this bus they
                # do not.
                actuators=[
                    ActuatorConfig(kind="thruster", name=f"thr-{i + 1}", params=params)
                    for i, params in enumerate(_corner_thrusters((0.6, 0.6, 0.75), 1.0))  # [m], [N]
                ],
                fuel_tank=FuelTankConfig(propellant_mass_kg=0.5, max_propellant_mass_kg=1.0),
            ),
        ],
    )


def build_18_leo_station_keeping() -> Scenario:
    # Verification note (see this function's own description string
    # below for the user-facing version): this sandbox has no route to
    # CelesTrak, so the shipped nrlmsise00 atmosphere model's exact decay
    # rate couldn't be re-verified end-to-end here (same gap as '04'/'05'
    # already document). The station_keeping/drag parameters below WERE
    # tuned and confirmed against a real Basilisk build, bypassing SPICE
    # the same way tests/test_mtb_desaturation.py does, using
    # engine.orbit_maintenance.build_station_keeping() directly against a
    # bare SimulationBaseClass with a real dragDynamicEffector fed by
    # ExponentialAtmosphere -- NOT the shipped nrlmsise00 model, but
    # re-parameterized with a realistic ~400 km reference density
    # (~2.8e-12 kg/m^3, moderate solar activity) and a LEO-appropriate
    # ~60 km scale height (ExponentialAtmosphere's own built-in Earth
    # preset uses an 8.5 km scale height -- correct near the surface, but
    # it underestimates LEO density by roughly 15 orders of magnitude and
    # produces no meaningful decay at all over weeks). With that
    # realistic density, these parameters produced 2-3 real reboost burns
    # over the same 14-day window as '03' and used well under the
    # propellant_kg budget below -- the dragDynamicEffector/
    # StationKeepingController code paths themselves are the SAME
    # already-shipped, already-verified code every other enable_drag
    # template uses, only the verification harness differs.
    return Scenario(
        name="18 - LEO station-keeping",
        description=(
            DESCRIPTIONS["18"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=14.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        space_weather=_real_space_weather(),
        spacecraft=[
            SpacecraftConfig(
                name="leo-sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6778.0, eccentricity=0.0,
                               inclination_deg=sun_synchronous_inclination_deg(6778.0),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=120.0,
                inertia_kg_m2=_box_inertia(120.0, _MICROSAT_SIZE_M),
                enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=1.5,
                station_keeping=StationKeepingConfig(
                    target_altitude_km=400.0, deadband_km=1.0, thrust_n=0.05, isp_s=1500.0,
                    propellant_kg=2.0,
                ),
            ),
        ],
    )


# 08:30 UTC: Berlin is near this orbit's ~09:50-local crossing, so the
# first pass comes ~10 min in (see build_19's comment).
_COMMS_EPOCH_UTC = "2030-01-01T08:30:00"


def build_19_sun_pointing_comms_link() -> Scenario:
    # Verification note (see this function's own user-facing description
    # below for the short version): this sandbox has no Basilisk build, so
    # nothing here could be run end-to-end. The ONE piece of numeric tuning
    # this template reuses -- idealized-torque mrpFeedback control on
    # dynamics_task_rate_s=0.1s with the inertia-scaled default gains --
    # is the EXACT combination '06' already confirmed stable against a real
    # Basilisk build (see build_06_attitude_pointing_basic()'s own comment);
    # comms_pointing only supports idealized actuation (see
    # engine.service's own scope note at the comms_pointing branch), so no
    # actuators are configured here, matching that constraint. What is NOT
    # independently re-confirmed here: that this same combo stays stable
    # through MUCH LARGER-angle slews (Sun-pointing <-> ground-station
    # -pointing can be up to a ~180-degree reorientation, not '06's small
    # initial offset) over a much longer run. MRP feedback's own
    # commanded-torque term is naturally bounded regardless of angle size
    # (sigma_BR's magnitude never exceeds 1, with the shadow-set switch
    # keeping it there), which is why this risk is believed low -- but
    # please report back if a real run shows otherwise.
    #
    # Ground-station pass geometry. A Sun-synchronous orbit crosses a given
    # latitude only at two fixed LOCAL times: for this 10:30-LTAN orbit,
    # Berlin (52.5 N) passes under it around 09:50 and 23:10 local solar
    # time. The old midnight-UTC epoch (00:50 in Berlin) therefore put the
    # first pass ~8.2 h into a 12 h run -- real user report: "there's never
    # ground station contact". The epoch is now 08:30 UTC (09:23 in
    # Berlin), so with true_anomaly_deg=0 the first pass starts ~10 min in
    # (sunlit, ~61 deg peak elevation) and a second, low one (~16 deg)
    # follows one orbit later, ~107 min in. Found by searching epoch and
    # starting anomaly with a J2 orbit model and the IAU_EARTH rotation
    # SPICE uses (pck00010), then checked with an RK4 J2 propagation; not
    # yet confirmed in a Basilisk run in this sandbox (no SPICE kernels).
    # tests/test_scenario_templates.py re-checks the geometry offline.
    return Scenario(
        name="19 - Sun-pointing spacecraft with automatic ground-station comms link",
        description=(
            DESCRIPTIONS["19"]
        ),
        epoch_utc=_COMMS_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=135.0 / 1440.0, dynamics_task_rate_s=0.1, integrator="rkf78"),
        ground_stations=[
            _berlin_ground_station(rx_antenna_gain_dbi=35.0, system_noise_temp_k=150.0),
        ],
        spacecraft=[
            SpacecraftConfig(
                name="leo-comms-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0,
                               inclination_deg=sun_synchronous_inclination_deg(6928.0),
                               raan_deg=_template_raan_for_ltan_deg(_COMMS_EPOCH_UTC),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                sigma_bn_init=[0.2, -0.1, 0.15],
                omega_bn_b_init_rad_s=[0.001, -0.001, 0.0005],
                # The microsatellite's real bus load (template 07's 35 W) and a
                # 150 Wh battery; 0.4 m^2 of body cells give ~150 W in sunlight.
                # The radio's 15 W comes on top in each pass (template detail
                # review TD-05).
                power=PowerConfig(
                    panel_area_m2=0.4, panel_efficiency=0.28, panel_normal_b=[0.0, 0.0, 1.0],
                    bus_idle_power_w=35.0, battery_capacity_wh=150.0, battery_initial_soc=0.9,
                ),
                rf_link=RFLinkConfig(
                    tx_power_w=5.0, frequency_hz=2.2e9, data_rate_bps=5.0e6, tx_antenna_gain_dbi=6.0,
                    required_ebno_db=10.0, antenna_beamwidth_deg=30.0,
                ),
                comms_pointing=CommsPointingConfig(
                    # A different body axis than power.panel_normal_b ([0,0,1], above) --
                    # the downlink patch antenna sits on a different face than the solar
                    # panel, so Sun-pointing and ground-station-pointing are genuinely
                    # different whole-body attitudes, not the same axis re-aimed twice.
                    target_ground_station="berlin-gs", antenna_boresight_b=[1.0, 0.0, 0.0],
                    comms_power_w=15.0,
                ),
            ),
        ],
    )


def build_20_thermal_simulation() -> Scenario:
    # Verification note (same sandbox limitation as every other template's
    # own comment): no Basilisk build exists here, so this couldn't be run
    # end-to-end in this environment. sunSafePoint control uses the same
    # bus, wheels and inertia-scaled default gains as '07';
    # the "thermal" sensor/motor-thermal physical parameters themselves
    # (area_m2/absorptivity/emissivity/mass_kg/specific_heat_j_kg_k) were
    # run for real against this project's own Basilisk venv in
    # tests/test_thermal_simulation.py (realistic values, not the
    # numerically-unstable simplification an early draft of that test
    # file briefly used -- see that test module's own comment on why a
    # tiny heat capacity explodes sensorThermal's explicit-Euler
    # integration at a 1 Hz task rate).
    return Scenario(
        name="20 - Sensor and wheel-motor temperatures",
        description=(
            DESCRIPTIONS["20"]
        ),
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        # duration_days=0.3 (~7.2 hours) at this orbit's ~100-minute period
        # covers roughly 4 full orbits -- several complete sunlight/eclipse
        # cycles for therm-1's temperature to visibly track, without the
        # dataset size of a much longer run.
        sim_settings=SimSettings(duration_days=0.3, dynamics_task_rate_s=1.0, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0,
                               inclination_deg=sun_synchronous_inclination_deg(6928.0),
                               raan_deg=_template_raan_for_ltan_deg("2030-01-01T00:00:00"),
                               arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
                dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                sigma_bn_init=[0.1, 0.2, -0.15],
                omega_bn_b_init_rad_s=[0.001, -0.001, 0.0005],
                sensors=[
                    SensorConfig(kind="star_tracker", name="st-1", params={"noise_arcsec": 5.0}),
                    SensorConfig(kind="imu", name="imu-1", params={"gyro_noise_rad_s": 1e-5}),
                    # +Z: the face sunSafePoint turns to the Sun (its default
                    # sHatBdyCmd); a +X sensor would see it edge-on, i.e. never.
                    SensorConfig(kind="coarse_sun_sensor", name="css-1", params={"nHat_B": [0.0, 0.0, 1.0]}),
                    # A small (0.05 m^2), externally-mounted panel sharing
                    # the CSS's own sun-facing +Z normal, so it genuinely
                    # tracks this spacecraft's real sunlight/eclipse cycle.
                    # It used to face +X, which sunSafePoint holds edge-on
                    # to the Sun: zero projected area, so no solar heating
                    # at all once the attitude settled.
                    SensorConfig(kind="thermal", name="therm-1", params={
                        "nHat_B": [0.0, 0.0, 1.0], "area_m2": 0.05, "absorptivity": 0.25, "emissivity": 0.34,
                        "mass_kg": 0.3, "specific_heat_j_kg_k": 890.0, "initial_temp_c": 0.0,
                        "power_draw_w": 0.5, "measurement_noise_std_c": 0.2,
                    }),
                ],
                actuators=[
                    ActuatorConfig(kind="reaction_wheel", name="rw-1",
                                    params={"gsHat_B": [1.0, 0.0, 0.0], **_MICROSAT_WHEEL,
                                            # Optional motor-thermal model
                                            # -- see this template's own
                                            # description above for why
                                            # only this ONE wheel has it.
                                            "motor_thermal_initial_temp_c": 20.0,
                                            "motor_thermal_ambient_temp_c": 20.0,
                                            "motor_thermal_efficiency": 0.7,
                                            "motor_thermal_ambient_resistance_w_c": 5.0,
                                            "motor_thermal_heat_capacity_j_c": 50.0}),
                    ActuatorConfig(kind="reaction_wheel", name="rw-2",
                                    params={"gsHat_B": [0.0, 1.0, 0.0], **_MICROSAT_WHEEL}),
                    ActuatorConfig(kind="reaction_wheel", name="rw-3",
                                    params={"gsHat_B": [0.0, 0.0, 1.0], **_MICROSAT_WHEEL}),
                ],
                fsw_mode="sunSafePoint",
                power=PowerConfig(panel_area_m2=0.3, panel_efficiency=0.28, battery_capacity_wh=80.0),
            ),
        ],
    )


def build_21_disturbance_torques() -> Scenario:
    # Two copies of one 300 kg Sun-pointing spacecraft, flown side by side:
    # a facet model with the 2.5 m^2 array on a boom 1.5 m off to +Y, so
    # solar pressure (and drag) push off-centre. "rods-off" has only its
    # wheels, which soak up that torque all day; "rods-on" also has torque
    # rods steering its wheels back to rest. Confirmed in a real Basilisk
    # run (see tests/test_template_claims.py).
    epoch = "2030-01-01T00:00:00"
    semi_major_axis_km = 6378.0 + 450.0  # [km] low enough for drag torque to matter too

    def spacecraft(name: str, with_rods: bool) -> SpacecraftConfig:
        axes = (("x", [1.0, 0.0, 0.0]), ("y", [0.0, 1.0, 0.0]), ("z", [0.0, 0.0, 1.0]))
        actuators = [ActuatorConfig(kind="reaction_wheel", name=f"rw-{axis_name}",
                                    params={"gsHat_B": axis, "rw_type": "Honeywell_HR12", "maxMomentum": 12.0})
                     for axis_name, axis in axes]
        if with_rods:
            actuators += [ActuatorConfig(kind="magnetic_torque_rod", name=f"mtb-{axis_name}",
                                         params={"gtHat_B": axis, "max_dipole_a_m2": 30.0})  # [A*m^2]
                          for axis_name, axis in axes]
        return SpacecraftConfig(
            name=name,
            orbit=OrbitIC(type="classical_elements", semi_major_axis_km=semi_major_axis_km, eccentricity=0.0,
                          inclination_deg=sun_synchronous_inclination_deg(semi_major_axis_km),
                          raan_deg=_template_raan_for_ltan_deg(epoch), arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
            dry_mass_kg=_SMALLSAT_MASS_KG,
            inertia_kg_m2=_box_inertia(_SMALLSAT_MASS_KG, _SMALLSAT_SIZE_M),
            enable_drag=True, enable_srp=True,
            facets=box_facets(_SMALLSAT_SIZE_M, 2.5, (0.0, 0.0, 1.0), (0.0, 1.5, 0.75),  # [m], [m^2]
                              drag_coeff=OPERATIONS_DRAG_COEFF),
            sensors=[SensorConfig(kind="coarse_sun_sensor", name="css-1", params={"nHat_B": [0.0, 0.0, 1.0]})],
            actuators=actuators,
            magnetic_momentum_management=(MagneticMomentumManagementConfig(wheel_speed_biases_rad_s=[0.0] * 3)
                                          if with_rods else None),
            fsw_mode="sunSafePoint",
            fsw_params={"sHatBdyCmd": [0.0, 0.0, 1.0]},
        )

    return Scenario(
        name="21 - Disturbance torques from a facet model",
        description=DESCRIPTIONS["21"],
        epoch_utc=epoch,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=2, third_body_perturbers=["sun"]),
        sim_settings=SimSettings(duration_days=1.0, dynamics_task_rate_s=10.0, integrator="rkf78"),
        space_weather=_real_space_weather(),
        spacecraft=[spacecraft("rods-off", False), spacecraft("rods-on", True)],
    )



# -- Starter templates (22-25): starting points for your own missions -----
# 22 and 23 are meant to be copied (File > Save As) and edited into a new
# mission; 24 and 25 revisit 05 and 09 with the newer features (Basilisk's
# mean-element formation law, orbit and drag dispersions) so the pair can
# be compared directly.

# The same pass geometry as template 19 (550 km Sun-synchronous orbit,
# 10:30 LTAN, 08:30 UTC epoch): Berlin's first pass comes ~10 min in.
_STARTER_EPOCH_UTC = _COMMS_EPOCH_UTC
# The gravity degree of the detailed templates (template detail review TD-01):
# with solar pressure on, ECSS-E-ST-10-04C 4.2.1b wants the gravity terms
# left out to be smaller than it. Explain names degree 76 for these 550 km
# orbits (degree 10 leaves out ~3e-05 m/s^2 against SRP's ~6e-08 m/s^2), so 80.
_DETAILED_GRAVITY_DEGREE = 80
_STARTER_SMA_KM = 6928.0  # [km] 550 km altitude


def _starter_orbit(semi_major_axis_km: float = _STARTER_SMA_KM, epoch_utc: str = _STARTER_EPOCH_UTC) -> OrbitIC:
    """A circular Sun-synchronous orbit (10:30 LTAN) of ``semi_major_axis_km``."""
    return OrbitIC(type="classical_elements", semi_major_axis_km=semi_major_axis_km, eccentricity=0.0,
                   inclination_deg=sun_synchronous_inclination_deg(semi_major_axis_km),
                   raan_deg=_template_raan_for_ltan_deg(epoch_utc), arg_periapsis_deg=0.0, true_anomaly_deg=0.0)


def build_22_starter_first_leo_satellite() -> Scenario:
    # The smallest scenario that is still realistic: one spacecraft, the
    # environment every LEO mission needs (degree-80 gravity, Sun and Moon,
    # drag from real space weather, solar pressure) and one ground station.
    # No attitude, so it runs in seconds; 23 adds the rest.
    return Scenario(
        name="22 - Starter: your first LEO satellite",
        description=DESCRIPTIONS["22"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=1.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        space_weather=_real_space_weather(),
        ground_stations=[_berlin_ground_station()],
        spacecraft=[
            SpacecraftConfig(
                name="my-sat",
                orbit=_starter_orbit(),
                dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=0.8,  # [-], [m^2]
                enable_srp=True, srp_coeff=1.3, srp_area_m2=1.5,  # [-], [m^2]
            ),
        ],
    )


def build_23_starter_complete_small_satellite() -> Scenario:
    # The GUI's "Microsatellite (150 kg)" spacecraft preset
    # (engine.spacecraft_templates), flown as a whole mission: Sun-safe
    # pointing with its flight detail (datasheet star tracker and gyro, six
    # sun sensors, a magnetometer, four wheels in a pyramid unloaded by torque
    # rods, navigation errors), facets, power and a downlink, plus a Mission
    # Sequence that stops at the start and end of the first Berlin pass and
    # reports both. Earth's albedo reaches the sun sensors.
    from spacemissionstudio.engine.spacecraft_templates import SPACECRAFT_TEMPLATES
    from spacemissionstudio.schema.command import Command

    preset = next(t for t in SPACECRAFT_TEMPLATES if t.name == "Microsatellite (150 kg)")
    spacecraft = preset.build(with_model=False)  # its 3D model: _template_models
    spacecraft.name = "smallsat-1"
    spacecraft.orbit = _starter_orbit()
    spacecraft.sigma_bn_init = [0.1, 0.2, -0.15]  # [-] MRP, tipped away from the Sun
    spacecraft.omega_bn_b_init_rad_s = [0.001, -0.001, 0.0005]  # [rad/s]
    # Cd 3.0 on every facet (ESA AD10's operations value), like the other templates.
    spacecraft.facets = box_facets(_MICROSAT_SIZE_M, spacecraft.power.panel_area_m2,
                                   spacecraft.power.panel_normal_b, drag_coeff=OPERATIONS_DRAG_COEFF)
    spacecraft.rf_link = RFLinkConfig(tx_power_w=5.0, frequency_hz=2.2e9, data_rate_bps=5.0e6,  # [W], [Hz], [bit/s]
                                      tx_antenna_gain_dbi=6.0, required_ebno_db=10.0)  # [dBi], [dB]
    # Audit 2026-12 UX-18: the "complete" starter had an empty Budgets area.
    spacecraft.budgets = _t23_budgets(mass_in_model=True)
    # Template detail wave 3 (TD-W3-1): its radiator on -x, away from the Sun; the wings' cells on +z.
    spacecraft.thermal = _platform_thermal(spacecraft, ("-x",), {
        f"wing {side}": ("+z", 3.0, (f"wing {side} panel",)) for side in ("+y", "-y")}, battery_kg=4.0)  # [kg]
    spacecraft.thermal.solver.time_step_s = 5.0  # [s] the light wings at eclipse exit need it (step check)
    return Scenario(
        name="23 - Starter: complete small-satellite mission",
        description=DESCRIPTIONS["23"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"], albedo=True),
        sim_settings=SimSettings(duration_days=0.1, dynamics_task_rate_s=1.0, integrator="rkf78"),
        space_weather=_real_space_weather(),
        ground_stations=[_berlin_ground_station(rx_antenna_gain_dbi=35.0, system_noise_temp_k=150.0)],
        spacecraft=[spacecraft],
        mission_sequence=[
            Command(kind="propagate", label="Coast to the first Berlin pass",
                    params={"stop_condition": "event", "event_kind": "pass_start",
                            "spacecraft": "smallsat-1", "ground_station": "berlin-gs"}),
            Command(kind="report", label="Pass start", params={"series": []}),
            Command(kind="propagate", label="Fly the pass",
                    params={"stop_condition": "event", "event_kind": "pass_end",
                            "spacecraft": "smallsat-1", "ground_station": "berlin-gs"}),
            Command(kind="report", label="Pass end", params={"series": []}),
            Command(kind="propagate", label="Coast on", params={"duration_days": 0.04}),  # [day] about an hour
        ],
    )


# Template 23's equipment list: the microsatellite preset's hardware and a payload allocation, 150 kg in all
# (its dry mass), each mass that of the units in its 3D model (decision SM-2). name: (subsystem, S-120 column, maturity, mass [kg], ((power mode, average [W], peak [W] or
# None, duty), ...)). Synthetic example values, like template 38's.
_T23_EQUIPMENT = {
    "structure": ("structure", "structure", "layout", 50.1, ()),
    "solar array": ("power", "solar_array", "pre_release", 6.1, ()),
    "battery": ("power", "battery", "existing", 4.0, ()),
    "PCDU": ("power", "electronics", "released", 4.0, (("on", 8.0, 10.0, 1.0),)),
    "OBC": ("OBC", "electronics", "existing", 2.0, (("on", 6.0, 8.0, 1.0),)),
    "star tracker": ("ADCS", "electronics", "existing", 1.2, (("on", 3.0, 4.0, 1.0),)),
    "IMU": ("ADCS", "electronics", "existing", 0.8, (("on", 2.0, None, 1.0),)),
    "sun sensors (6)": ("ADCS", "electronics", "existing", 0.3, (("on", 0.2, None, 1.0),)),
    "magnetometer": ("ADCS", "electronics", "existing", 0.2, (("on", 0.5, None, 1.0),)),
    "GNSS receiver": ("OBC", "electronics", "existing", 0.3, (("on", 1.5, 2.0, 1.0),)),
    # four 3.0 kg wheels of the VRW-D-6 class (its datasheet: <1.4 W idle each, <14 W at full speed)
    "reaction wheels (4)": ("ADCS", "mechanisms", "existing", 12.0, (("idle", 6.0, 10.0, 1.0),
                                                                     ("slewing", 20.0, 40.0, 1.0))),
    "torque rods": ("ADCS", "mechanisms", "existing", 1.5, (("on", 3.0, 5.0, 0.5),)),
    "S-band transceiver": ("comms", "electronics", "released", 1.5, (("receive", 4.0, 5.0, 1.0),
                                                                     ("transmit", 20.0, 24.0, 1.0))),
    "harness": ("harness", "wire_harness", "estimated", 9.7, ()),
    "thermal hardware": ("thermal", "thermal", "layout", 4.2, ()),
    "payload allocation": ("payload", "instrumentation", "estimated", 49.1, (("off", 0.0, None, 1.0),
                                                                             ("on", 25.0, 30.0, 1.0))),
    "trim masses": ("structure", "structure", "estimated", 3.0, ()),
}
# mode: (duty cycle, {item: power mode}); the duty cycles add up to 1.
_T23_ALWAYS_ON = {"PCDU": "on", "OBC": "on", "star tracker": "on", "IMU": "on", "sun sensors (6)": "on",
                  "magnetometer": "on", "GNSS receiver": "on", "torque rods": "on"}
_T23_MODES = {
    "safe": (0.1, {**_T23_ALWAYS_ON, "reaction wheels (4)": "idle", "S-band transceiver": "receive",
                   "payload allocation": "off"}),
    "nominal": (0.8, {**_T23_ALWAYS_ON, "reaction wheels (4)": "idle", "S-band transceiver": "receive",
                      "payload allocation": "on"}),
    "downlink": (0.1, {**_T23_ALWAYS_ON, "reaction wheels (4)": "slewing", "S-band transceiver": "transmit",
                       "payload allocation": "off"}),
}

# Template 26's imager (template detail wave 2, decision TD-W2-3): 23's
# platform, with the payload allocation split into its camera (15 W while
# imaging, as the run's instrument draws) and a mass memory for the 3 Gbit.
# Still 150 kg, now without an allocation: each mass is that of the units in
# the satellite's 3D model (``model3d.smallsat``, decision SM-2), whose
# published sizes and masses are named there. A 300 mm telescope weighs 42 kg.
_T26_MASS_KG = {"structure": 52.3, "solar array": 5.5, "battery": 4.0, "harness": 10.0, "thermal hardware": 6.0,
               "trim masses": 2.8}
_T26_EQUIPMENT = {
    **{name: (*item[:3], _T26_MASS_KG.get(name, item[3]), item[4]) for name, item in _T23_EQUIPMENT.items()
       if name != "payload allocation"},
    "solar array drives (2)": ("power", "mechanisms", "released", 3.1, (("on", 4.0, None, 1.0),)),  # 2 W each
    "camera": ("payload", "instrumentation", "pre_release", 42.0, (("off", 0.0, None, 1.0),
                                                                   ("imaging", 15.0, 18.0, 1.0))),
    "mass memory": ("payload", "electronics", "existing", 0.5, (("on", 3.0, 4.0, 1.0),)),
}
_T26_ALWAYS_ON = {**_T23_ALWAYS_ON, "mass memory": "on", "solar array drives (2)": "on"}
_T26_MODES = {
    "safe": (0.1, {**_T26_ALWAYS_ON, "reaction wheels (4)": "idle", "S-band transceiver": "receive",
                   "camera": "off"}),
    "imaging": (0.8, {**_T26_ALWAYS_ON, "reaction wheels (4)": "idle", "S-band transceiver": "receive",
                      "camera": "imaging"}),
    "downlink": (0.1, {**_T26_ALWAYS_ON, "reaction wheels (4)": "slewing", "S-band transceiver": "transmit",
                       "camera": "off"}),
}


def _t23_budgets(equipment_list=None, system_modes=None, mass_in_model=False):
    """Template 23's budgets section: the equipment list of the microsatellite
    preset with three system modes and a power budget, each number with its
    source (audit 2026-12 UX-18). Templates 26 and 03 pass their own list and
    modes, with ``mass_in_model``: its 3D model's parts hold the mass, so
    the list must not add it a second time."""
    equipment_list = _T23_EQUIPMENT if equipment_list is None else equipment_list
    system_modes = _T23_MODES if system_modes is None else system_modes
    from spacemissionstudio.schema.budgets import (BudgetBusConfig, BudgetEquipmentConfig, BudgetModeConfig,
                                                   BudgetPowerModeConfig, BudgetsConfig, PowerMarginConfig,
                                                   SourcedValue)

    def sourced(value):
        return SourcedValue(value, _T38_SOURCE)

    equipment = [BudgetEquipmentConfig(
        name=name, subsystem=subsystem, mass_column=column, bus="platform" if modes else "", maturity=maturity,
        mass_kg=sourced(mass), mass_in_model=mass_in_model,
        power_modes=[BudgetPowerModeConfig(mode, sourced(average), None if peak is None else sourced(peak), duty)
                     for mode, average, peak, duty in modes])
        for name, (subsystem, column, maturity, mass, modes) in equipment_list.items()]
    return BudgetsConfig(
        buses=[BudgetBusConfig("platform", sourced(0.92))],  # [-] converter efficiency
        distribution_loss=sourced(0.02),  # [-]
        power_margins=[PowerMarginConfig(maturity, sourced(percent))
                       for maturity, percent in _T38_POWER_MARGINS.items()],
        system_power_margin_percent=sourced(12.0),  # [%]
        equipment=equipment,
        modes=[BudgetModeConfig(name, duty, dict(units)) for name, (duty, units) in system_modes.items()],
    )


def build_24_formation_mean_element_control() -> Scenario:
    # Template 05's formation, held by Basilisk's meanOEFeedback instead of
    # the drift-orbit controller (User Manual, "Formation control laws"):
    # same spacecraft, orbits, thruster and tank, so the two runs compare
    # directly. 14 days rather than 90: the law acts continuously, so the
    # pattern shows within a day and a run stays short.
    scenario = build_05_formation_flying_phasing()
    scenario.name = "24 - Formation flying with Basilisk's mean-element control"
    scenario.description = DESCRIPTIONS["24"]
    scenario.sim_settings.duration_days = 14.0  # [day]
    follower = next(sc for sc in scenario.spacecraft if sc.name == "follower-1")
    follower.phasing_keeping.control_law = "mean_oe"
    return scenario


def build_25_monte_carlo_orbit_and_drag_dispersions() -> Scenario:
    # Launch-injection and drag uncertainty for one 150 kg LEO satellite:
    # each run starts on a slightly different orbit (a 1-sigma of 1 km in
    # semi-major axis, 0.02 deg in inclination, 0.1 deg along track) and
    # flies with a different drag coefficient. 400 km, so three days of
    # drag already separate the runs.
    semi_major_axis_km = 6378.0 + 400.0  # [km]
    return Scenario(
        name="25 - Monte Carlo: orbit-injection and drag uncertainty",
        description=DESCRIPTIONS["25"],
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=3.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        space_weather=_real_space_weather(),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=_starter_orbit(semi_major_axis_km, "2030-01-01T00:00:00"),
                dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=0.8,  # [-], [m^2]
            ),
        ],
        monte_carlo=MonteCarloConfig(
            enabled=True, num_runs=20, thread_count=1,
            dispersions=[
                DispersionConfig(spacecraft="sat-1", quantity="orbit_elements", kind="normal",
                                 element_spread={"semi_major_axis_km": 1.0,  # [km] 1-sigma
                                                 "inclination_deg": 0.02,  # [deg]
                                                 "true_anomaly_deg": 0.1}),  # [deg]
                DispersionConfig(spacecraft="sat-1", quantity="drag_coeff", kind="uniform",
                                 bounds=[2.2, 3.0]),  # [-] AD10's end-of-life to operations values
            ],
        ),
    )


def build_37_monte_carlo_requirements_and_sensitivity() -> Scenario:
    # The Monte Carlo features of phases A and B in one small batch (Monte
    # Carlo plan B9, decision MC-34): template 25's satellite for half a day,
    # three dispersions (the orbit, the drag coefficient, the dry mass), a
    # batch seed, and two requirements with a confidence: one with an
    # allowed probability (a verdict), one without (the estimate and its
    # bound only). 30 runs: enough for the percentiles and the rank
    # correlations, about a minute in one process.
    scenario = build_25_monte_carlo_orbit_and_drag_dispersions()
    scenario.name = "37 - Monte Carlo: requirements, statistics and sensitivity"
    scenario.description = DESCRIPTIONS["37"]
    scenario.sim_settings.duration_days = 0.5  # [day]
    scenario.monte_carlo = MonteCarloConfig(
        enabled=True, num_runs=30, thread_count=1, seed=37,
        dispersions=[
            DispersionConfig(spacecraft="sat-1", quantity="orbit_elements", kind="normal",
                             element_spread={"semi_major_axis_km": 0.5,  # [km] 1-sigma
                                             "inclination_deg": 0.02,  # [deg]
                                             "true_anomaly_deg": 0.05}),  # [deg]
            DispersionConfig(spacecraft="sat-1", quantity="drag_coeff", kind="uniform",
                             bounds=[2.2, 3.0]),  # [-] AD10's end-of-life to operations values
            DispersionConfig(spacecraft="sat-1", quantity="dry_mass_kg", kind="normal",
                             mean=_MICROSAT_MASS_KG, std_deviation=7.5),  # [kg] 5 % 1-sigma
        ],
        requirements=[
            MonteCarloRequirementConfig(name="R-ALT-01", spacecraft="sat-1", outcome="lowest_altitude",
                                        at_least=389.0, confidence=0.9, max_probability=0.1),  # [km], [-], [-]
            MonteCarloRequirementConfig(name="R-DECAY-01", spacecraft="sat-1", outcome="mean_sma_change",
                                        at_least=-0.019, confidence=0.9),  # [km] at most 19 m lost, [-]
        ],
    )
    return scenario


def build_26_earth_observation_data_downlink(detailed: bool = True, wings: list | None = None) -> Scenario:
    # The microsatellite preset turned to nadir (hillPoint: body x up, so
    # the camera and the S-band patch antenna sit on the -x face), with a
    # camera and housekeeping filling a 3 Gbit memory that Berlin's passes
    # empty at 5 Mbit/s whenever the patch's link closes.
    # detailed=False gives the spacecraft before templates waves 1 and 2
    # (no flight detail, no budgets), as template 48 flies it (decision DT-7).
    from spacemissionstudio.engine.spacecraft_templates import SPACECRAFT_TEMPLATES

    preset = next(t for t in SPACECRAFT_TEMPLATES if t.name == "Microsatellite (150 kg)")
    spacecraft = preset.build(with_model=False, detailed=detailed)  # its 3D model: _template_models
    spacecraft.name = "eo-sat"
    spacecraft.orbit = _starter_orbit()
    spacecraft.fsw_mode = "hillPoint"
    spacecraft.fsw_params = {}
    spacecraft.sigma_bn_init = [0.1, 0.2, -0.15]  # [-] MRP
    spacecraft.omega_bn_b_init_rad_s = [0.001, -0.001, 0.0005]  # [rad/s]
    spacecraft.power.panel_normal_b = [1.0, 0.0, 0.0]  # zenith-facing cells
    if wings is None:
        # 1.0 m^2 of cells as before SM-12: 0.9 m^2 on two wings that follow the Sun, 0.1 m^2 on the zenith face.
        wings = _microsat_wings_on_drives()
    spacecraft.solar_arrays = wings
    spacecraft.power.panel_area_m2 = round(1.0 - sum(w.span_m * w.width_m for w in wings), 2)  # [m^2]
    spacecraft.inertia_kg_m2 = _box_inertia(_MICROSAT_MASS_KG - sum(w.mass_kg for w in wings), _MICROSAT_SIZE_M)
    spacecraft.facets = box_facets(_MICROSAT_SIZE_M, spacecraft.power.panel_area_m2,
                                   spacecraft.power.panel_normal_b, drag_coeff=OPERATIONS_DRAG_COEFF)
    spacecraft.rf_link = RFLinkConfig(
        tx_power_w=2.0, frequency_hz=2.2e9, data_rate_bps=5.0e6,  # [W] RF out, [Hz], [bit/s]
        tx_antenna_gain_dbi=6.0, required_ebno_db=10.0,  # [dBi], [dB]
        antenna_pattern="cosine", antenna_front_to_back_db=15.0,  # [dB]
        antenna_boresight_b=[-1.0, 0.0, 0.0],  # nadir under hillPoint
    )
    spacecraft.data_handling = DataHandlingConfig(
        storage_capacity_gbit=3.0,  # [Gbit]
        instruments=[InstrumentConfig("camera", data_rate_bps=8.0e4, power_w=15.0),  # [bit/s] orbit average, [W]
                     InstrumentConfig("housekeeping", data_rate_bps=4.0e3)],  # [bit/s]
        transmitter_power_w=12.0,  # [W] DC while sending
    )
    if detailed:
        spacecraft.budgets = _t23_budgets(_T26_EQUIPMENT, _T26_MODES, mass_in_model=True)
        # Template detail wave 3 (TD-W3-1): radiators on the +-y faces, the array's cells to the zenith.
        nodes = {f"solar array {wing.name}": ("cells", wing.mass_kg) for wing in wings}  # [kg]
        spacecraft.thermal = _platform_thermal(spacecraft, ("+y", "-y"), nodes, camera_kg=42.0, battery_kg=4.0)
    return Scenario(
        name="26 - Earth observation: data and its downlink",
        description=DESCRIPTIONS["26"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE if detailed else 10,
                              third_body_perturbers=["sun", "moon"], albedo=detailed),
        sim_settings=SimSettings(duration_days=2.0, dynamics_task_rate_s=1.0, integrator="rkf78",
                                 record_interval_s=10.0),  # [day], [s], [s]
        space_weather=_real_space_weather(),
        # Berlin only: the memory that overflows between its pass groups is
        # this template's lesson. A Svalbard station would downlink it all
        # (its "Try changing"; decision TD-W1-3).
        ground_stations=[_berlin_ground_station(rx_antenna_gain_dbi=35.0, system_noise_temp_k=150.0)],
        spacecraft=[spacecraft],
    )


def build_27_flexible_solar_arrays() -> Scenario:
    # The 300 kg preset with its cells on two deployed wings, one on each
    # side face, each a panel on a spring-damper hinge (Basilisk's
    # hingedRigidBodyStateEffector). It starts tipped away from the Sun, so
    # the Sun-safe turn that opens the run swings the wings. The wings' mass
    # is part of the 300 kg: the hub gets the rest, and its inertia is the
    # box's for that mass.
    from spacemissionstudio.engine.spacecraft_templates import SPACECRAFT_TEMPLATES

    preset = next(t for t in SPACECRAFT_TEMPLATES if t.name == "Small satellite (300 kg)")
    spacecraft = preset.build(with_model=False)  # its 3D model: _template_models
    # Its datasheet sensors and four-wheel pyramid, but the true attitude
    # (decision TD-W2-2): the sun sensors' errors move the pointing by
    # about a degree, which would bury the wings' 0.001 deg ringing.
    spacecraft.navigation_error = None
    spacecraft.name = "flex-sat"
    spacecraft.orbit = _starter_orbit()
    spacecraft.sigma_bn_init = [0.1, 0.2, -0.15]  # [-] MRP, tipped away from the Sun
    spacecraft.omega_bn_b_init_rad_s = [0.0, 0.0, 0.0]  # [rad/s]
    span_m, width_m = _WING_SIZE_M
    half_y = _SMALLSAT_SIZE_M[1] / 2.0  # [m] the side faces
    spacecraft.solar_arrays = [
        SolarArrayConfig(
            name=f"wing-{number}", mass_kg=_WING_MASS_KG, span_m=span_m, width_m=width_m,
            hinge_position_b=[0.0, sign * half_y, 0.0],  # [m]
            deploy_direction_b=[0.0, sign, 0.0], normal_b=[0.0, 0.0, 1.0],  # cells on +z, the Sun-safe axis
            first_mode_hz=_WING_FIRST_MODE_HZ, damping_ratio=_WING_DAMPING_RATIO)
        for number, sign in ((1, 1.0), (2, -1.0))  # wing-1 on +y, wing-2 on -y
    ]
    hub_mass_kg = _SMALLSAT_MASS_KG - 2 * _WING_MASS_KG  # [kg]
    spacecraft.inertia_kg_m2 = _box_inertia(hub_mass_kg, _SMALLSAT_SIZE_M)
    spacecraft.power.panel_area_m2 = 0.5  # [m^2] body cells on the +z face; the wings carry the rest
    facets = box_facets(_SMALLSAT_SIZE_M, spacecraft.power.panel_area_m2, spacecraft.power.panel_normal_b,
                        drag_coeff=OPERATIONS_DRAG_COEFF)
    for number, sign in ((1, 1.0), (2, -1.0)):  # each wing, undeflected, as a front and back plate
        wing = box_facets(_SMALLSAT_SIZE_M, span_m * width_m, [0.0, 0.0, 1.0],
                          array_location_b=[0.0, sign * (half_y + span_m / 2.0), 0.0],
                          drag_coeff=OPERATIONS_DRAG_COEFF)[6:]
        for facet in wing:
            facet.name = f"wing-{number} {facet.name.split()[-1]}"
        facets.extend(wing)
    spacecraft.facets = facets
    return Scenario(
        name="27 - Flexible solar arrays",
        description=DESCRIPTIONS["27"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=_FLEX_DURATION_DAYS, dynamics_task_rate_s=0.5, integrator="rkf78"),
        space_weather=_real_space_weather(),
        spacecraft=[spacecraft],
    )


def build_28_octagonal_bus_3d_model() -> Scenario:
    # A spacecraft described by a 3D model (spacemissionstudio.model3d):
    # its mass, center of mass, inertia (with products of inertia) and
    # drag/SRP facets are all derived from the parts and written into the
    # spacecraft's own fields, and the 3D views draw the model. Sun-safe
    # pointing with wheels only (no torque rods), so the wheels keep the
    # momentum that drag and sunlight put in through the offset center of
    # mass.
    from spacemissionstudio.model3d import model as model3d

    axes = (("x", [1.0, 0.0, 0.0]), ("y", [0.0, 1.0, 0.0]), ("z", [0.0, 0.0, 1.0]))
    tilt = math.radians(10.0)  # [rad] the star tracker looks 10 deg below the bus's side, away from the Sun
    model = octagonal_satellite()
    spacecraft = SpacecraftConfig(
        name="octa-sat",
        orbit=_starter_orbit(),
        enable_drag=True, enable_srp=True,
        # Each unit mounted where the model puts it (follow-up FU-TD).
        sensors=[
            SensorConfig(kind="star_tracker", name="st-1", params={"noise_arcsec": 5.0},  # [arcsec]
                         mount=unit_mount(model, "star tracker aperture", [-math.cos(tilt), 0.0, -math.sin(tilt)],
                                          field_of_view_deg=20.0)),  # [deg] as template 32's
            SensorConfig(kind="imu", name="imu-1", params={"gyro_noise_rad_s": 1e-5},  # [rad/s]
                         mount=unit_mount(model, "IMU")),
            SensorConfig(kind="coarse_sun_sensor", name="css-1", params={"nHat_B": [0.0, 0.0, 1.0]},
                         mount=unit_mount(model, "css-1")),
        ],
        actuators=[ActuatorConfig(kind="reaction_wheel", name=f"rw-{axis_name}",
                                  params={"gsHat_B": axis, "rw_type": "Honeywell_HR12",
                                          "maxMomentum": 12.0},  # [N*m*s]
                                  mount=unit_mount(model, f"reaction wheel {number}"))
                   for number, (axis_name, axis) in enumerate(axes, start=1)],
        power=PowerConfig(panel_area_m2=4.0, panel_efficiency=0.29, panel_normal_b=[0.0, 0.0, 1.0],  # [m^2], [-]
                          bus_idle_power_w=150.0, battery_capacity_wh=700.0,  # [W], [W*h]
                          battery_initial_soc=0.9),  # [-]
        sigma_bn_init=[0.1, 0.2, -0.15],  # [-] MRP, tipped away from the Sun (as template 27)
        fsw_mode="sunSafePoint",
        fsw_params={"sHatBdyCmd": [0.0, 0.0, 1.0]},
        model=model,
    )
    derived = model3d.derive(spacecraft.model)
    if derived.errors:
        raise ValueError(f"template 28's model: {derived.errors}")
    model3d.apply(spacecraft, derived)
    return Scenario(
        name="28 - Octagonal bus from a 3D model",
        description=DESCRIPTIONS["28"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=0.2, dynamics_task_rate_s=1.0, integrator="rkf78",
                                 record_interval_s=10.0),  # [day], [s], [s]
        space_weather=_real_space_weather(),
        spacecraft=[spacecraft],
    )


def _design_check_model():
    """Template 32's model (``design_check_satellite``) with its solar
    cells, antenna and station-keeping thruster as mounted equipment, the
    S-120 mass budget and an illustrative launcher envelope."""
    from spacemissionstudio.schema.scenario import LauncherConfig, MassBudgetConfig, MountConfig, MountedEquipmentConfig

    model = design_check_satellite()
    model.equipment = [
        *[MountedEquipmentConfig(f"cells {name.removeprefix('array ')}" if name.startswith("array") else
                                 f"outer cells {name.removeprefix('outer array ')}", "solar_cell", MountConfig(
                                     part=name, position_m=[0.0, 0.0, 0.011], boresight=[0.0, 0.0, 1.0]))  # [m]
          for side in ("+y", "-y") for name in (f"array {side}", f"outer array {side}")],
        MountedEquipmentConfig("antenna", "antenna", unit_mount(model, "dish feed", [1.0, 0.0, 0.0],
                                                                ahead_m=0.05, field_of_view_deg=20.0)),  # [deg]
        MountedEquipmentConfig("sk thruster", "thruster", MountConfig(
            position_m=list(NOZZLE_B_M), boresight=[0.0, -1.0, 0.0], plume_half_angle_deg=15.0),  # [deg]
            thrust_n=0.05),  # [N] the station keeping's thrust
    ]
    model.mass_budget = MassBudgetConfig(policy="aiaa_s120_2006")
    model.launcher = LauncherConfig(envelope="custom", shape="cylinder", diameter_m=2.1, height_m=2.2,  # [m]
                                    origin_b_m=[0.0, 0.0, -0.80],  # [m] under the separation ring
                                    source="an illustrative envelope for this template, not a launcher's")
    return model


def build_32_smallsat_design_checks() -> Scenario:
    # The 300 kg small-satellite bus built as a 3D model with mounted
    # equipment, to show the model analyses: the star tracker's field of
    # view and the station-keeping nozzle's plume both reach the +y array
    # (the design checks find them), the disturbance torques are recorded
    # and the arrays' shading and power computed in the run.
    from spacemissionstudio.model3d import model as model3d
    from spacemissionstudio.schema.scenario import ModelAnalysesConfig

    tilt = math.radians(STAR_TRACKER_TILT_DEG)  # [rad]
    model = _design_check_model()
    axes = (("x", [1.0, 0.0, 0.0]), ("y", [0.0, 1.0, 0.0]), ("z", [0.0, 0.0, 1.0]))
    spacecraft = SpacecraftConfig(
        name="smallsat-1",
        orbit=_starter_orbit(),
        enable_drag=True, enable_srp=True,
        sensors=[
            SensorConfig(kind="star_tracker", name="st-1", params={"noise_arcsec": 5.0},  # [arcsec]
                         # 20 deg circular field of view: the Terma T1's (NASA/TP-20250000142, Table 5-5)
                         # and its exclusion angles, checked for blinding (decision SKY-8)
                         mount=unit_mount(model, "star tracker aperture", [0.0, math.cos(tilt), -math.sin(tilt)],
                                          field_of_view_deg=20.0,  # [deg]
                                          exclusion_sun_deg=30.0, exclusion_earth_deg=20.0,  # [deg]
                                          exclusion_moon_deg=10.0, earth_atmosphere_km=100.0)),  # [deg], [km]
            # The rest mounted too (follow-up FU-TD): the IMU and the wheels inside the bus, the sun sensor on
            # the +z deck that faces the Sun.
            SensorConfig(kind="imu", name="imu-1", params={"gyro_noise_rad_s": 1e-5},  # [rad/s]
                         mount=unit_mount(model, "IMU")),
            SensorConfig(kind="coarse_sun_sensor", name="css-1", params={"nHat_B": [0.0, 0.0, 1.0]},
                         mount=unit_mount(model, "css-1")),
        ],
        actuators=[ActuatorConfig(kind="reaction_wheel", name=f"rw-{axis_name}",
                                  params={"gsHat_B": axis, "rw_type": "Honeywell_HR12",
                                          "maxMomentum": 12.0},  # [N*m*s]
                                  mount=unit_mount(model, f"reaction wheel {number}"))
                   for number, (axis_name, axis) in enumerate(axes, start=1)],
        power=PowerConfig(panel_area_m2=3.36, panel_efficiency=0.29, panel_normal_b=[0.0, 0.0, 1.0],  # [m^2], [-]
                          bus_idle_power_w=150.0, battery_capacity_wh=700.0,  # [W], [W*h]
                          battery_initial_soc=0.9),  # [-]
        station_keeping=StationKeepingConfig(target_altitude_km=550.0, deadband_km=15.0, thrust_n=0.05,  # [km], [N]
                                             isp_s=1500.0, propellant_kg=10.0),  # [s], [kg]
        sigma_bn_init=[0.0, 0.0, 0.0],
        fsw_mode="sunSafePoint",
        fsw_params={"sHatBdyCmd": [0.0, 0.0, 1.0]},
        model=model,
        model_analyses=ModelAnalysesConfig(disturbance_torques=True, array_shading=True, sensor_blinding=True),
    )
    derived = model3d.derive(spacecraft.model)
    if derived.errors:
        raise ValueError(f"template 32's model: {derived.errors}")
    model3d.apply(spacecraft, derived)
    return Scenario(
        name="32 - Small satellite: design checks on the 3D model",
        description=DESCRIPTIONS["32"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=0.07, dynamics_task_rate_s=1.0, integrator="rkf78",
                                 record_interval_s=10.0),  # [day], [s], [s]
        space_weather=_real_space_weather(),
        spacecraft=[spacecraft],
    )


def _microsat_nodes(spacecraft):
    """The thermal model that Generate makes of templates 33 and 34, the
    parts inside the bus on three nodes: the battery, the avionics (the
    units of the power and data group), and the bus with all the rest. An
    array's node has the mass of its yokes and hinges too."""
    from spacemissionstudio.thermal import generate

    shown = ("bus", "radiator", "array +y", "array -y")
    parts = [part for part in spacecraft.model.parts if part.mass_kg > 0.0 and part.counts_toward_mass]
    node_of = {part.name: part.name if part.name in shown else
               {"battery": "battery", "power and data": "avionics"}.get(part.group, "bus") for part in parts}
    thermal = generate.generate(spacecraft, options=generate.GenerateOptions(
        parts={name: generate.PartChoice(node=node) for name, node in node_of.items()})).thermal
    thermal.generation = None  # the nodes below are not what Generate would make again
    bus = next(node for node in thermal.nodes if node.name == "bus")
    bus.parts, bus.material = ["bus"], "aluminium_6061_t6"
    bus.mass_kg = round(sum(part.mass_kg for part in parts
                            if node_of[part.name] == "bus" and not part.name.startswith("array")), 3)
    for node in thermal.nodes:
        if node.name.startswith("array"):
            node.material = "cfrp"
            node.mass_kg = round(sum(part.mass_kg for part in parts if part.name.startswith(node.name)), 3)
    thermal.conductors = [c for c in thermal.conductors if {c.a, c.b} not in ({"bus", "radiator"}, {"bus", "battery"})]
    return thermal


_MICROSAT_MESH_M = 0.1  # [m] the meshed nodes' element size (TM-07)
_MICROSAT_WALL_M = 0.001  # [m] the bus walls' two 0.5 mm aluminium face sheets (honeycomb panels)


def _mesh_microsat(thermal, names: tuple) -> None:
    """Templates 33's and 34's meshed nodes (decision TM-07, the owner's
    card of 2026-12-17): the bus walls, the arrays and the radiator cut
    into 0.1 m elements, each its own temperature; the battery and the
    avionics stay one node each."""
    from spacemissionstudio.schema.thermal import ThermalMeshConfig

    for node in thermal.nodes:
        if node.name in names:
            node.mesh = ThermalMeshConfig(element_size_m=_MICROSAT_MESH_M,
                                          thickness_m=_MICROSAT_WALL_M if node.name == "bus" else None)


def _microsat_150_thermal(spacecraft):
    """Template 33's thermal model: generated from the 3D model (a node
    per part, the contact conductors), then the optics, the radiator's
    standoffs, a heat pipe from the avionics to the radiator, the heat
    dissipated, two battery heaters and each node's limits."""
    from spacemissionstudio.schema.thermal import (ThermalCaseConfig, ThermalConductorConfig,
                                                   ThermalDissipationConfig, ThermalFaceConfig, ThermalHeaterConfig,
                                                   ThermalHeatPipeConfig)

    thermal = _microsat_nodes(spacecraft)
    limits = {"bus": ([-30.0, 50.0], [-40.0, 60.0]), "array +y": ([-100.0, 110.0], None),
              "array -y": ([-100.0, 110.0], None), "radiator": (None, None),
              "battery": ([10.0, 30.0], [-5.0, 40.0]), "avionics": ([-20.0, 50.0], [-40.0, 70.0])}  # [degC]
    for node in thermal.nodes:
        node.operating_c, node.survival_c = limits[node.name]
    thermal.faces = [
        # MLI: an aluminised Kapton outer layer over a blanket of effective emittance 0.03
        ThermalFaceConfig("bus", coating="mli_kapton_aluminised_1mil", mli_effective_emittance=0.03),
        *[entry for side in ("+y", "-y") for entry in (
            ThermalFaceConfig(f"array {side}", coating="black_paint_z306"),
            ThermalFaceConfig(f"array {side}", "+z", coating="solar_cell_triple_junction"))],
        ThermalFaceConfig("radiator", coating="silvered_teflon_5mil", radiator=True),
    ]
    # The radiator stands on low-conductance standoffs, and the battery on isolating washers: their own
    # values, not bolted contacts.
    thermal.conductors += [ThermalConductorConfig("radiator standoffs", "bus", "radiator", "value",
                                                  conductance_w_k=0.5),  # [W/K]
                           ThermalConductorConfig("battery isolators", "bus", "battery", "value",
                                                  conductance_w_k=0.3)]  # [W/K]
    thermal.heat_pipes = [ThermalHeatPipeConfig("avionics heat pipe", "avionics", "radiator", 8.0,  # [W/K]
                                                [-40.0, 80.0], 0.01)]  # [degC], [W/K]
    thermal.dissipations = [ThermalDissipationConfig("avionics", "avionics", source="bus"),
                            ThermalDissipationConfig("battery", "battery", power_w=3.0)]  # [W]
    thermal.heaters = [ThermalHeaterConfig("battery heater A", "battery", 8.0, 12.0, 15.0),  # [W], [degC]
                       ThermalHeaterConfig("battery heater B", "battery", 8.0, 10.0, 12.0)]  # the backup, lower
    thermal.solver.time_step_s = 5.0  # [s] the arrays' eclipse exit at the run's start needs it (step check)
    _mesh_microsat(thermal, ("bus", "array +y", "array -y", "radiator"))
    # The three presets, and the cold one in safe mode: the avionics down to 15 W.
    thermal.cases = [ThermalCaseConfig("nominal", "nominal"), ThermalCaseConfig("hot", "hot"),
                     ThermalCaseConfig("cold", "cold"),
                     ThermalCaseConfig("cold safe mode", "cold", {"dissipations[avionics].source": "",
                                                                  "dissipations[avionics].power_w": 15.0})]  # [W]
    return thermal


# Template detail wave 3 (decisions TD-W3-1 to TD-W3-3): a compact
# thermal model for the platforms of templates 23, 26, 35 and 36, in the
# manner of template 33's. Each node's mass is its share of 23's equipment
# list; the bus is under MLI, its radiator faces are silvered Teflon, the
# arrays carry cells on their Sun side and black paint behind. Values are
# typical of a microsatellite, not a design's: see template 48 for a
# detailed model.
_PLATFORM_NODE_LIMITS = {  # [degC] operating, survival
    "structure": ([-30.0, 50.0], [-40.0, 60.0]),
    "battery": ([10.0, 30.0], [-5.0, 40.0]),
    "avionics": ([-20.0, 50.0], [-40.0, 70.0]),
    "camera": ([0.0, 30.0], [-20.0, 50.0]),
    "array": ([-100.0, 110.0], None),
}


def _platform_thermal(spacecraft, radiator_faces: tuple, arrays: dict, camera_kg: float = 0.0,
                      battery_kg: float = 8.0):
    """A thermal model of 23's platform on ``spacecraft``'s stock 3D model:
    the structure (the bus part), a radiator node owning the bus faces
    ``radiator_faces``, a node per array (``arrays``: node name -> (cells
    face, mass [kg]), and the array's parts when the node is not named as
    its one part), the battery and the avionics inside, and the camera when
    it has a mass (``camera_kg`` [kg]), its tube under MLI. The avionics dissipate the bus load and reach the
    radiator through a heat pipe; the battery has two thermostats; the
    camera dissipates its instrument load."""
    from spacemissionstudio.schema.thermal import (ThermalCaseConfig, ThermalConductorConfig, ThermalConfig,
                                                   ThermalDissipationConfig, ThermalFaceConfig, ThermalHeaterConfig,
                                                   ThermalHeatPipeConfig, ThermalNodeConfig, ThermalSolverConfig)

    def limits(kind):
        operating, survival = _PLATFORM_NODE_LIMITS[kind]
        return {"operating_c": list(operating), "survival_c": None if survival is None else list(survival)}

    parts_of = {name: list(rest[0]) if rest else [name] for name, (_cells, _mass, *rest) in arrays.items()}
    nodes = [ThermalNodeConfig("structure", ["bus"], mass_kg=50.0, material="aluminium_6061_t6",  # [kg]
                               **limits("structure")),
             ThermalNodeConfig("radiator", mass_kg=2.5, material="aluminium_6061_t6"),  # [kg] face sheets
             *[ThermalNodeConfig(name, parts_of[name], mass_kg=mass, specific_heat_j_kg_k=900.0, **limits("array"))
               for name, (_face, mass, *_parts) in arrays.items()],  # [kg], [J/(kg*K)] honeycomb panel
             ThermalNodeConfig("battery", mass_kg=battery_kg, specific_heat_j_kg_k=1000.0,  # [kg], [J/(kg*K)] Li-ion
                               **limits("battery")),
             ThermalNodeConfig("avionics", mass_kg=10.0, material="aluminium_6061_t6",  # [kg] boxes and boards
                               **limits("avionics"))]
    # A radiator face is the stock model's 0.6 x 0.48 m silvered-Teflon panel (0.08, 0.81) on the 0.8 m^2
    # bus face, the rest of that face under the bus's MLI (its outer layer 0.38, 0.67 behind e* 0.03, as the
    # solver scales it): its optics are the two areas' weighted mean, so the face rejects what the panel would.
    share = 0.6 * 0.48 / 0.8  # [-] of the face
    radiator = dict(absorptance=round(share * 0.08 + (1.0 - share) * 0.38 * 0.03 / (0.67 + 0.03), 3),
                    emissivity=round(share * 0.81 + (1.0 - share) * 0.67 * 0.03 / (0.67 + 0.03), 3))
    faces = [ThermalFaceConfig("bus", coating="mli_kapton_aluminised_1mil", mli_effective_emittance=0.03),
             *[ThermalFaceConfig("bus", face, node="radiator", radiator=True, **radiator)
               for face in radiator_faces]]
    for name, (cells, _mass, *_parts) in arrays.items():
        # The faces of a wing on a drive or a flexible hinge are named, those of a part of the model have a side.
        back = "back" if cells == "cells" else ("-" if cells[0] == "+" else "+") + cells[1:]
        for part in parts_of[name]:
            faces += [ThermalFaceConfig(part, cells, coating="solar_cell_triple_junction"),
                      ThermalFaceConfig(part, back, coating="black_paint_z306")]
    conductors = [ThermalConductorConfig("radiator mounts", "structure", "radiator", "value", conductance_w_k=1.0),
                  ThermalConductorConfig("battery isolators", "structure", "battery", "value", conductance_w_k=0.15),
                  ThermalConductorConfig("avionics mounts", "structure", "avionics", "value", conductance_w_k=2.0),
                  *[ThermalConductorConfig(f"{part} hinge", "structure", part, "value", conductance_w_k=0.1)
                    for part in arrays]]  # [W/K] each
    dissipations = [ThermalDissipationConfig("avionics", "avionics", source="bus"),
                    ThermalDissipationConfig("battery", "battery", power_w=3.0)]  # [W]
    if camera_kg:
        faces.append(ThermalFaceConfig("camera", coating="mli_kapton_aluminised_1mil", mli_effective_emittance=0.03))
        nodes.append(ThermalNodeConfig("camera", ["camera"], mass_kg=camera_kg, material="aluminium_6061_t6",  # [kg]
                                       **limits("camera")))
        conductors.append(ThermalConductorConfig("camera mounts", "structure", "camera", "value",
                                                 conductance_w_k=2.0))  # [W/K] its electronics' heat to the bus
        dissipations += [ThermalDissipationConfig("camera", "camera", source="instrument:camera"),
                         ThermalDissipationConfig("transmitter", "avionics", source="transmitter")]
    thermal = ThermalConfig(
        nodes=nodes, faces=faces, conductors=conductors,
        heat_pipes=[ThermalHeatPipeConfig("avionics heat pipe", "avionics", "radiator", 8.0,  # [W/K]
                                          [-40.0, 80.0], 0.01)],  # [degC], [W/K]
        dissipations=dissipations,
        heaters=[ThermalHeaterConfig("battery heater A", "battery", 8.0, 12.0, 15.0),  # [W], [degC]
                 ThermalHeaterConfig("battery heater B", "battery", 8.0, 10.0, 12.0)],  # the backup, lower
        cases=[ThermalCaseConfig("nominal", "nominal"), ThermalCaseConfig("hot", "hot"),
               ThermalCaseConfig("cold", "cold")],
    )
    thermal.solver = ThermalSolverConfig(time_step_s=10.0, tolerance_k=0.02, max_orbits=100)  # [s], [K]
    return thermal


def build_33_microsat_thermal() -> Scenario:
    # The 150 kg microsatellite preset flown Sun-safe with a 3D model and a
    # thermal model on it: nominal, hot and cold cases after the run
    # (Run > Thermal).
    from spacemissionstudio.engine.spacecraft_templates import SPACECRAFT_TEMPLATES
    from spacemissionstudio.model3d import model as model3d

    preset = next(t for t in SPACECRAFT_TEMPLATES if t.name == "Microsatellite (150 kg)")
    spacecraft = preset.build(detailed=False)  # the flight detail comes in a later wave (TD-W1-1)
    spacecraft.name = "microsat-1"
    spacecraft.orbit = _starter_orbit()
    spacecraft.model = thermal_microsatellite(150.0, [a.params["gsHat_B"] for a in spacecraft.actuators
                                                      if a.kind == "reaction_wheel"])  # [kg]
    derived = model3d.derive(spacecraft.model)
    if derived.errors:
        raise ValueError(f"template 33's model: {derived.errors}")
    model3d.apply(spacecraft, derived)
    spacecraft.thermal = _microsat_150_thermal(spacecraft)
    return Scenario(
        name="33 - Microsatellite: thermal model",
        description=DESCRIPTIONS["33"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=0.15, dynamics_task_rate_s=1.0, integrator="rkf78",
                                 record_interval_s=30.0),  # [day], [s], [s]
        space_weather=_real_space_weather(),
        spacecraft=[spacecraft],
    )


# Template 34's wings: template 33's arrays as flexible panels on hinges
# (Basilisk's hingedRigidBodyStateEffector), each about 0.5 m^2.
_MICROSAT_WING_SPAN_M = 0.72  # [m] hinge to tip
_MICROSAT_WING_WIDTH_M = 0.7  # [m] along the hinge
_MICROSAT_WING_MASS_KG = 4.0  # [kg]


def _microsat_flex_thermal(spacecraft):
    """Template 34's thermal model: template 33's, on a bus whose arrays are
    flexible wings (a node each, T-37), a 10 mil silvered-Teflon radiator,
    a conductance for each hinge, and a thermal Monte Carlo of the
    radiator's absorptance, the heat pipe and the battery's isolators."""
    from spacemissionstudio.schema.thermal import (ThermalCaseConfig, ThermalConductorConfig,
                                                   ThermalDispersionConfig, ThermalDissipationConfig,
                                                   ThermalFaceConfig, ThermalHeaterConfig, ThermalHeatPipeConfig,
                                                   ThermalMonteCarloConfig)

    thermal = _microsat_nodes(spacecraft)
    limits = {"bus": ([-30.0, 50.0], [-40.0, 60.0]), "radiator": (None, None),
              "battery": ([10.0, 30.0], [-5.0, 40.0]), "avionics": ([-20.0, 50.0], [-40.0, 70.0]),
              "solar array wing-1": ([-100.0, 110.0], None), "solar array wing-2": ([-100.0, 110.0], None)}  # [degC]
    for node in thermal.nodes:
        node.operating_c, node.survival_c = limits[node.name]
    thermal.faces = [
        ThermalFaceConfig("bus", coating="mli_kapton_aluminised_1mil", mli_effective_emittance=0.03),
        *[f for f in thermal.faces if f.part.startswith("solar array ")],  # cells and black paint, generated
        ThermalFaceConfig("radiator", coating="silvered_teflon_10mil", radiator=True),
    ]
    thermal.conductors += [ThermalConductorConfig("radiator standoffs", "bus", "radiator", "value",
                                                  conductance_w_k=0.5),  # [W/K]
                           ThermalConductorConfig("battery isolators", "bus", "battery", "value",
                                                  conductance_w_k=0.3),  # [W/K]
                           *[ThermalConductorConfig(f"wing-{n} hinge", "bus", f"solar array wing-{n}", "value",
                                                    conductance_w_k=0.2) for n in (1, 2)]]  # [W/K] hinge, harness
    thermal.heat_pipes = [ThermalHeatPipeConfig("avionics heat pipe", "avionics", "radiator", 8.0,  # [W/K]
                                                [-40.0, 80.0], 0.01)]  # [degC], [W/K]
    thermal.dissipations = [ThermalDissipationConfig("avionics", "avionics", source="bus"),
                            ThermalDissipationConfig("battery", "battery", power_w=3.0)]  # [W]
    thermal.heaters = [ThermalHeaterConfig("battery heater A", "battery", 8.0, 12.0, 15.0),  # [W], [degC]
                       ThermalHeaterConfig("battery heater B", "battery", 8.0, 10.0, 12.0)]
    thermal.solver.time_step_s = 5.0  # [s] the light wings at eclipse exit need it (step check)
    _mesh_microsat(thermal, ("bus", "radiator", "solar array wing-1", "solar array wing-2"))
    thermal.cases = [ThermalCaseConfig("nominal", "nominal"), ThermalCaseConfig("hot", "hot"),
                     ThermalCaseConfig("cold", "cold")]
    # 20 runs of the hot case: the radiator's absorptance (its ageing unknown) +-25 % (1 sigma), the heat
    # pipe's conductance +-20 % (uniform), the isolators' +-30 % (1 sigma).
    thermal.monte_carlo = ThermalMonteCarloConfig(runs=20, seed=34, case="hot", dispersions=[
        ThermalDispersionConfig("faces[radiator].absorptance", 0.25, relative=True),
        ThermalDispersionConfig("heat_pipes[avionics heat pipe].conductance_w_k", 0.2, "uniform", relative=True),
        ThermalDispersionConfig("conductors[battery isolators].conductance_w_k", 0.3, relative=True)])
    return thermal


def build_34_microsat_flexible_thermal() -> Scenario:
    # Template 33's microsatellite with its arrays as flexible wings: each a
    # thermal node whose faces turn with the hinge angle the run records;
    # the Sun-safe turn that opens the run swings them. The thermal
    # section carries a Monte Carlo for Run > Thermal's studies.
    from spacemissionstudio.engine.spacecraft_templates import SPACECRAFT_TEMPLATES
    from spacemissionstudio.model3d import model as model3d

    preset = next(t for t in SPACECRAFT_TEMPLATES if t.name == "Microsatellite (150 kg)")
    spacecraft = preset.build(detailed=False)  # the flight detail comes in a later wave (TD-W1-1)
    spacecraft.name = "microsat-2"
    spacecraft.orbit = _starter_orbit()
    spacecraft.sigma_bn_init = [0.05, 0.1, 0.0]  # [-] MRP, tipped: the Sun-safe turn swings the wings
    spacecraft.omega_bn_b_init_rad_s = [0.0, 0.0, 0.0]  # [rad/s]
    spacecraft.solar_arrays = [
        SolarArrayConfig(name=f"wing-{number}", mass_kg=_MICROSAT_WING_MASS_KG, span_m=_MICROSAT_WING_SPAN_M,
                         width_m=_MICROSAT_WING_WIDTH_M, hinge_position_b=[0.0, sign * 0.45, 0.0],  # [m] on a yoke
                         deploy_direction_b=[0.0, sign, 0.0], normal_b=[0.0, 0.0, 1.0],  # cells on +z
                         first_mode_hz=0.8, damping_ratio=0.01, generates_power=False)  # [Hz], [-]
        for number, sign in ((1, 1.0), (2, -1.0))]
    wheel_axes = [a.params["gsHat_B"] for a in spacecraft.actuators if a.kind == "reaction_wheel"]
    spacecraft.model = thermal_microsatellite(150.0 - 2.0 * _MICROSAT_WING_MASS_KG, wheel_axes,  # [kg]
                                              spacecraft.solar_arrays)
    derived = model3d.derive(spacecraft.model)
    if derived.errors:
        raise ValueError(f"template 34's model: {derived.errors}")
    model3d.apply(spacecraft, derived)
    spacecraft.thermal = _microsat_flex_thermal(spacecraft)
    return Scenario(
        name="34 - Microsatellite: flexible arrays and thermal studies",
        description=DESCRIPTIONS["34"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        # Recorded every 0.5 s step: slower sampling would alias the wings' 0.8 Hz flexing.
        sim_settings=SimSettings(duration_days=0.15, dynamics_task_rate_s=0.5, integrator="rkf78"),  # [day], [s]
        space_weather=_real_space_weather(),
        spacecraft=[spacecraft],
    )


def build_29_roe_formation_helix() -> Scenario:
    # An ROE formation (engine.roe, engine.roe_formation): two 150 kg
    # sister satellites, the follower placed 2 km behind the chief by
    # generate_roe_follower (mean elements mapped to osculating with
    # Basilisk's J2 mapping), reconfiguring on day 1 to a passively safe
    # helix (parallel e/i vectors, 300 m) centred on the chief and holding
    # it for 3 days with the impulsive law.
    from spacemissionstudio.engine.roe_formation import generate_roe_follower

    approach_m = [0.0, -2000.0, 0.0, 0.0, 0.0, 0.0]  # [m] 2 km behind
    helix_m = [0.0, 0.0, 0.0, 300.0, 0.0, 300.0]  # [m] radial and cross-track half-sizes 300 m
    epoch_utc = "2030-01-01T00:00:00"
    chief = SpacecraftConfig(
        name="chief-1",
        orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.001,  # [km], [-]
                      inclination_deg=sun_synchronous_inclination_deg(6928.0, 0.001),
                      raan_deg=_template_raan_for_ltan_deg(epoch_utc), arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
        dry_mass_kg=150.0,  # [kg]
        inertia_kg_m2=_box_inertia(150.0, _SMALLSAT_SIZE_M),
        enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=1.0,  # [m^2]
        enable_srp=True, srp_coeff=1.3, srp_area_m2=1.0,  # [-], [m^2]
        station_keeping=StationKeepingConfig(target_altitude_km=550.0, deadband_km=15.0, thrust_n=0.05,  # [km], [N]
                                             isp_s=1500.0, propellant_kg=5.0),  # [s], [kg]
    )
    follower = generate_roe_follower(chief, chief, "follower-1", approach_m, "impulsive")
    follower.roe_formation.targets.append(RoeTargetConfig(1.0, helix_m))  # [day]
    return Scenario(
        name="29 - ROE formation: approach and passively safe helix",
        description=DESCRIPTIONS["29"],
        epoch_utc=epoch_utc,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=4.0, dynamics_task_rate_s=30.0, integrator="rkf78",
                                 record_interval_s=60.0),  # [day], [s], [s]
        space_weather=_real_space_weather(),
        spacecraft=[chief, follower],
    )


def build_30_mars_optical_navigation() -> Scenario:
    # Optical navigation around Mars (engine.opnav, engine.optical_navigation):
    # an 18 000 km x 0.2 orbit around the Mars barycentre (DE430 has no Mars
    # itself), the Sun as a third body for the phase angle, a 40 deg 512 x
    # 512 px camera pointed perfectly (orbit only), and a filter that starts
    # 50 km and 5 m/s (1 sigma per axis) off.
    epoch_utc = "2030-01-01T00:00:00"
    return Scenario(
        name="30 - Mars orbit: optical navigation from the planet's disk",
        description=DESCRIPTIONS["30"],
        epoch_utc=epoch_utc,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="mars barycenter", central_body_degree=0, third_body_perturbers=["sun"]),
        sim_settings=SimSettings(duration_days=2.0, dynamics_task_rate_s=30.0, integrator="rkf78",
                                 record_interval_s=60.0),  # [day], [s], [s]
        spacecraft=[
            SpacecraftConfig(
                name="probe-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=18000.0, eccentricity=0.2,  # [km], [-]
                              inclination_deg=30.0, raan_deg=0.0, arg_periapsis_deg=0.0,  # [deg]
                              true_anomaly_deg=0.0),  # [deg]
                dry_mass_kg=_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_SMALLSAT_MASS_KG, _SMALLSAT_SIZE_M),
                optical_navigation=OpticalNavigationConfig(initial_position_sigma_m=50.0e3,  # [m]
                                                           initial_velocity_sigma_mps=5.0),  # [m/s]
            ),
        ],
    )


def build_31_eros_landmark_navigation() -> Scenario:
    # Landmark navigation around 433 Eros (engine.landmarks,
    # engine.landmark_navigation): a 35 km circular orbit polar to Eros's
    # spin axis (its pole is RA 11.35 deg, Dec 17.22 deg in pck00010: an
    # orbit normal at inclination 90 deg and RAAN 11.35 deg is perpendicular
    # to it), gravity from the NEAR shape, the Sun for the lighting, 100
    # landmarks, and a filter that starts 100 m and 5 cm/s (1 sigma per axis) off.
    return Scenario(
        name="31 - Eros orbit: landmark navigation with the shape's gravity",
        description=DESCRIPTIONS["31"],
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="eros", central_body_degree=0, third_body_perturbers=["sun"],
                              polyhedral_gravity=True),
        sim_settings=SimSettings(duration_days=2.0, dynamics_task_rate_s=10.0, integrator="rkf78",
                                 record_interval_s=60.0),  # [day], [s], [s]
        spacecraft=[
            SpacecraftConfig(
                name="probe-1",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=35.0, eccentricity=0.0,  # [km], [-]
                              inclination_deg=90.0, raan_deg=11.35, arg_periapsis_deg=0.0,  # [deg]
                              true_anomaly_deg=0.0),  # [deg]
                dry_mass_kg=_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_SMALLSAT_MASS_KG, _SMALLSAT_SIZE_M),
                landmark_navigation=LandmarkNavigationConfig(),
            ),
        ],
    )


# Operations planning (SRS-F-30): ground stations at three latitudes. The
# coordinates are of the places named; the masks are illustrative terrain
# (mission values, not defaults).
def _station(name: str, latitude_deg: float, longitude_deg: float, altitude_m: float,
             min_elevation_deg: float) -> GroundStationConfig:
    return _berlin_ground_station(name=name, latitude_deg=latitude_deg, longitude_deg=longitude_deg,
                                  altitude_m=altitude_m, min_elevation_deg=min_elevation_deg,
                                  rx_antenna_gain_dbi=35.0, system_noise_temp_k=150.0)


_OPS_STATIONS = (  # name, latitude [deg], longitude [deg], altitude [m], lowest elevation [deg]
    ("svalbard-gs", 78.23, 15.41, 480.0, 5.0),  # Platåberget above Longyearbyen
    ("berlin-gs", 52.52, 13.405, 34.0, 10.0),  # the templates' Berlin station
    ("santiago-gs", -33.45, -70.66, 570.0, 10.0),  # Santiago de Chile
)
_OPS_STATION_PLANNING = {  # azimuth masks [[azimuth deg, lowest elevation deg], ...] and setup [s]
    "svalbard-gs": {"azimuth_mask": [[0.0, 5.0], [90.0, 8.0], [200.0, 12.0], [300.0, 5.0]], "setup_s": 120.0},
    "berlin-gs": {"setup_s": 120.0},
    "santiago-gs": {"azimuth_mask": [[0.0, 10.0], [45.0, 20.0], [135.0, 10.0]], "setup_s": 120.0},
}
_OPS_TARGETS = (  # name, latitude [deg], longitude [deg], priority (1 highest), acquisitions wanted
    ("rotterdam-port", 51.95, 4.14, 1, 2), ("rhine-delta", 51.85, 4.60, 2, 1), ("alps-glacier", 46.50, 8.00, 1, 2),
    ("po-valley", 45.10, 10.00, 2, 1), ("danube-delta", 45.20, 29.50, 2, 1), ("lisbon", 38.72, -9.14, 3, 1),
    ("madrid", 40.42, -3.70, 3, 1), ("etna", 37.75, 14.99, 1, 1), ("nile-delta", 31.00, 31.00, 2, 1),
    ("lake-chad", 13.30, 14.10, 3, 1), ("kilimanjaro", -3.07, 37.35, 3, 1), ("amazon-manaus", -3.10, -60.00, 2, 1),
    ("atacama", -24.50, -69.25, 2, 1), ("patagonia-icefield", -49.00, -73.30, 1, 1),
    ("iceland-vatnajokull", 64.40, -16.80, 2, 1), ("greenland-jakobshavn", 69.20, -49.80, 1, 2),
    ("aral-sea", 45.00, 59.50, 3, 1), ("ganges-delta", 22.00, 89.00, 3, 1), ("tokyo-bay", 35.50, 139.80, 3, 1),
    ("mississippi-delta", 29.20, -89.30, 2, 1),
)
_OPS_EPOCH_UTC = "2030-06-03T08:30:00"  # northern summer: the high-latitude targets are lit


def _ops_activity_types() -> list[dict]:
    """The camera's image, the S-band downlink and a star-tracker
    calibration; the camera and the patch antenna sit on the -x face."""
    return [
        {"name": "image", "kind": "acquisition", "pointing": "target", "duration_s": 20.0, "setup_s": 15.0,
         "boresight_b": [-1.0, 0.0, 0.0], "instruments": ["camera"]},
        {"name": "downlink", "kind": "contact", "pointing": "station", "min_duration_s": 180.0, "setup_s": 30.0,
         "boresight_b": [-1.0, 0.0, 0.0], "transmitter": True},
        {"name": "star cal", "kind": "calibration", "pointing": "inertial", "duration_s": 600.0,
         "sigma_rn": [0.0, 0.0, 0.0]},
    ]


def _ops_spacecraft(name: str, raan_offset_deg: float = 0.0):
    """Template 26's microsatellite as an imager flown by a plan: a camera
    that sends 40 Mbit/s while it images (25 W), a 3 Gbit memory, stiffer
    attitude gains so a 30 deg slew settles in about half a minute."""
    # Template detail wave 2 (decision TD-W2-4): 26's detailed spacecraft,
    # with its datasheet sensors, four wheels and navigation errors. Its
    # equipment list stays with 26: this camera draws 25 W, not 15 W.
    spacecraft = build_26_earth_observation_data_downlink().spacecraft[0]
    spacecraft.budgets = None
    spacecraft.name = name
    spacecraft.comms_pointing = None  # the plan points the spacecraft
    spacecraft.orbit.raan_deg = (spacecraft.orbit.raan_deg + raan_offset_deg) % 360.0  # [deg]
    spacecraft.control_params = {"K": 1.0, "P": 8.0}  # [N*m], [N*m*s] an agile imager
    camera = spacecraft.data_handling.instruments[0]
    camera.data_rate_bps, camera.power_w = 40.0e6, 25.0  # [bit/s] while imaging, [W]
    return spacecraft


def _with_operations(scenario: Scenario, section: dict) -> Scenario:
    data = scenario.to_dict()
    data["operations"] = section
    return Scenario.from_dict(data)


def build_35_eo_operations_week() -> Scenario:
    # A week of operations for the 150 kg imager: twenty targets around the
    # world, three stations at 78 N, 52 N and 33 S, a daily star-tracker
    # calibration, and a ground segment that books 40 min of contacts a
    # day. The tension: the camera fills the 3 Gbit memory faster than the
    # booked contacts empty it, and the passes over Europe compete with
    # the European targets.
    scenario = Scenario(
        name="35 - Operations: a week of an Earth observation microsatellite",
        description=DESCRIPTIONS["35"],
        epoch_utc=_OPS_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=7.0, dynamics_task_rate_s=1.0, integrator="rkf78",
                                 record_interval_s=10.0),  # [day], [s], [s]
        space_weather=_real_space_weather(),
        ground_stations=[_station(*item) for item in _OPS_STATIONS],
        spacecraft=[_ops_spacecraft("eo-micro")],
    )
    section = {
        "version": 1,
        "horizon": {"start_utc": "2030-06-03T08:30:00Z", "end_utc": "2030-06-10T08:30:00Z"},
        "geometry": {"source": "propagation", "step_s": 30.0},
        "targets": [{"name": name, "priority": priority, "activity": "image", "max_off_nadir_deg": 30.0,
                     "latitude_deg": lat, "longitude_deg": lon, "sun_elevation_deg": [15.0, 90.0],
                     "acquisitions": wanted} for name, lat, lon, priority, wanted in _OPS_TARGETS],
        "activity_types": _ops_activity_types(),
        "requests": [{"name": "daily-cal", "activity": "star cal", "spacecraft": "eo-micro", "priority": 2,
                      "count": 1, "per": "day"}],
        "stations": [{"station": name, **_OPS_STATION_PLANNING[name]} for name, *_rest in _OPS_STATIONS],
        "spacecraft": [{"spacecraft": "eo-micro", "contact_activity": "downlink", "min_soc": 0.4,
                        "max_activities_per_orbit": 4, "max_contact_s_per_day": 2400.0}],
        "scheduler": {"seed": 1, "improvement_iterations": 20},
    }
    return _with_operations(scenario, section)


def build_36_constellation_operations() -> Scenario:
    # Three of template 35's imagers in Sun-synchronous planes 30 deg of
    # RAAN apart (2 h of local time), each at the same point of its orbit:
    # they reach the pole together, so the two stations, which serve one
    # spacecraft at a time, are contested on most passes, while their
    # ground tracks differ. Any of them may take a target. The plan says
    # who gets each pass, and why.
    scenario = Scenario(
        name="36 - Operations: three imagers sharing two stations",
        description=DESCRIPTIONS["36"],
        epoch_utc=_OPS_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=2.0, dynamics_task_rate_s=1.0, integrator="rkf78",
                                 record_interval_s=10.0),  # [day], [s], [s]
        space_weather=_real_space_weather(),
        ground_stations=[_station(*item) for item in _OPS_STATIONS[:2]],
        spacecraft=[_ops_spacecraft(f"eo-{letter}", offset)
                    for letter, offset in (("a", 0.0), ("b", 30.0), ("c", 60.0))],
    )
    names = [sc.name for sc in scenario.spacecraft]
    section = {
        "version": 1,
        "horizon": {"start_utc": "2030-06-03T08:30:00Z", "end_utc": "2030-06-05T08:30:00Z"},
        "geometry": {"source": "propagation", "step_s": 30.0},
        "targets": [{"name": name, "priority": priority, "activity": "image", "max_off_nadir_deg": 30.0,
                     "latitude_deg": lat, "longitude_deg": lon, "sun_elevation_deg": [15.0, 90.0],
                     "acquisitions": wanted} for name, lat, lon, priority, wanted in _OPS_TARGETS[:10]],
        "activity_types": _ops_activity_types(),
        "stations": [{"station": name, **_OPS_STATION_PLANNING[name]} for name, *_rest in _OPS_STATIONS[:2]],
        "spacecraft": [{"spacecraft": name, "contact_activity": "downlink", "min_soc": 0.4,
                        "max_activities_per_orbit": 4, "max_contact_s_per_day": 2400.0} for name in names],
        "scheduler": {"seed": 1, "improvement_iterations": 10},
    }
    return _with_operations(scenario, section)


# -- Template 38: the Budgets area (decisions TB-1 to TB-8) -----------------
# Every number of the budgets section is an example: none comes from a data
# sheet, a standard or another tool. Each says so in its source, with the
# words of the budgets test data (tests/data/budgets). The mass growth
# allowances are not entered: the mass budget takes them from AIAA
# S-120-2006 (config.materials).
_T38_SOURCE = "Synthetic example value; not from a data sheet or a standard."
_T38_SIZE_M = (0.8, 0.8, 1.0)  # [m] the bus box, the Microsatellite (150 kg) preset's
# name: (subsystem, S-120 column, maturity, mass [kg], bus, power modes)
# power modes: (name, average [W], peak [W] or None, duty cycle [-])
_T38_EQUIPMENT = {
    "structure": ("structure", "structure", "layout", 40.0, "", ()),
    "solar arrays": ("power", "solar_array", "pre_release", 12.0, "", ()),
    "battery": ("power", "battery", "existing", 10.0, "", ()),
    "PCDU": ("power", "electronics", "released", 4.0, "platform", (("on", 9.0, 12.0, 1.0),)),
    "OBC": ("OBC", "electronics", "existing", 2.0, "platform", (("on", 7.0, 9.0, 1.0),)),
    "reaction wheels": ("ADCS", "mechanisms", "existing", 7.2, "platform",
                        (("idle", 6.0, 8.0, 1.0), ("slewing", 14.0, 36.0, 1.0))),
    "star tracker": ("ADCS", "electronics", "existing", 1.0, "platform", (("off", 0.0, None, 1.0),
                                                                        ("on", 2.5, 3.5, 1.0))),
    "S-band transceiver": ("comms", "electronics", "released", 1.6, "platform",
                           (("receive", 4.0, 5.0, 1.0), ("transmit", 18.0, 22.0, 1.0))),
    "camera": ("payload", "instrumentation", "estimated", 18.0, "payload",
               (("off", 0.0, None, 1.0), ("standby", 6.0, 7.0, 1.0), ("imaging", 42.0, 50.0, 1.0))),
    # Thermostats switch the heaters: the duty cycle is the share of the time they are on.
    "heaters": ("thermal", "thermal", "estimated", 1.5, "platform",
                (("survival", 20.0, None, 0.6), ("operational", 20.0, None, 0.3))),  # on the battery
    "harness": ("harness", "wire_harness", "estimated", 6.5, "", ()),  # its mass, spread
    "propulsion module": ("propulsion", "propulsion", "pre_release", 6.5, "platform",
                          (("off", 0.0, None, 1.0), ("standby", 3.0, 4.0, 1.0))),
}
# system mode: (duty cycle [-], {item: its power mode}); the duty cycles add up to 1
_T38_MODES = {
    "safe": (0.05, {"PCDU": "on", "OBC": "on", "reaction wheels": "idle", "star tracker": "off",
                    "S-band transceiver": "receive", "camera": "off", "heaters": "survival",
                    "propulsion module": "off"}),
    "nominal": (0.65, {"PCDU": "on", "OBC": "on", "reaction wheels": "idle", "star tracker": "on",
                       "S-band transceiver": "receive", "camera": "standby", "heaters": "operational",
                       "propulsion module": "standby"}),
    "imaging": (0.2, {"PCDU": "on", "OBC": "on", "reaction wheels": "slewing", "star tracker": "on",
                      "S-band transceiver": "receive", "camera": "imaging", "heaters": "operational",
                      "propulsion module": "standby"}),
    "downlink": (0.1, {"PCDU": "on", "OBC": "on", "reaction wheels": "slewing", "star tracker": "on",
                       "S-band transceiver": "transmit", "camera": "standby", "heaters": "operational",
                       "propulsion module": "standby"}),
}
# The pointing example: the camera looks along +z. requirement: (index, kind, axis, limit [arcsec],
# probability [-], window [s] or None, stability [s] or None, system modes)
_T38_POINTING_REQUIREMENTS = {
    "APE line of sight": ("absolute", "performance", "line_of_sight", 60.0, 0.95, None, None, ["imaging"]),
    "RPE x": ("relative", "performance", "x", 15.0, 0.95, 60.0, 1.0, ["imaging"]),
    "AKE x": ("absolute", "knowledge", "x", 15.0, 0.95, None, None, ["imaging", "downlink"]),
}
# contributor: (kind, behaviour, distribution, spread per axis [arcsec], period [s] or None, equipment item)
_T38_POINTING_CONTRIBUTORS = {
    "star tracker noise": ("both", "random", "gaussian", {"x": 2.0, "y": 2.0, "z": 15.0}, None, "star tracker"),
    "camera alignment": ("performance", "bias", "uniform", {"x": 10.0, "y": 10.0}, None, "camera"),
    "attitude control error": ("performance", "random", "gaussian", {"x": 6.0, "y": 6.0, "z": 8.0}, None, ""),
    "wheel jitter": ("performance", "random", "gaussian", {"x": 0.5, "y": 0.5, "z": 0.5}, None,
                     "reaction wheels"),
    "thermal distortion": ("performance", "periodic", "sinusoidal", {"x": 4.0, "y": 4.0}, 5700.0, "structure"),
}
_T38_BUSES = {"platform": 0.92, "payload": 0.88}  # [-] converter efficiency
_T38_POWER_MARGINS = {"estimated": 25.0, "layout": 20.0, "pre_release": 15.0, "released": 8.0,
                      "existing": 4.0, "measured": 2.0}  # [%] per maturity category


def _t38_budgets():
    """Template 38's budgets section: the equipment list, the system modes,
    the numbers of the power budget and a small pointing error budget, each
    number with its source."""
    from spacemissionstudio.schema.budgets import (BudgetBusConfig, BudgetEquipmentConfig, BudgetModeConfig,
                                                   BudgetPowerModeConfig, BudgetsConfig, PointingConfig,
                                                   PointingContributorConfig, PointingRequirementConfig,
                                                   PowerMarginConfig, SourcedValue)

    def sourced(value):
        return SourcedValue(value, _T38_SOURCE)

    equipment = []
    for name, (subsystem, column, maturity, mass, bus, modes) in _T38_EQUIPMENT.items():
        equipment.append(BudgetEquipmentConfig(
            name=name, subsystem=subsystem, mass_column=column, bus=bus, maturity=maturity,
            mass_kg=sourced(mass), mass_in_model=True,
            power_modes=[BudgetPowerModeConfig(mode, sourced(average), None if peak is None else sourced(peak),
                                               duty)
                         for mode, average, peak, duty in modes]))
    return BudgetsConfig(
        buses=[BudgetBusConfig(name, sourced(efficiency)) for name, efficiency in _T38_BUSES.items()],
        distribution_loss=sourced(0.02),  # [-]
        power_margins=[PowerMarginConfig(maturity, sourced(percent))
                       for maturity, percent in _T38_POWER_MARGINS.items()],
        system_power_margin_percent=sourced(12.0),  # [%]
        equipment=equipment,
        modes=[BudgetModeConfig(name, duty, dict(units)) for name, (duty, units) in _T38_MODES.items()],
        pointing=PointingConfig(
            line_of_sight="z",
            requirements=[PointingRequirementConfig(
                name, sourced(limit), sourced(probability), index=index, kind=kind, axis=axis,
                window_s=None if window is None else sourced(window),
                stability_s=None if stability is None else sourced(stability), modes=list(modes))
                for name, (index, kind, axis, limit, probability, window, stability, modes)
                in _T38_POINTING_REQUIREMENTS.items()],
            contributors=[PointingContributorConfig(
                name, kind=kind, behaviour=behaviour, distribution=distribution,
                spread_arcsec={axis: sourced(value) for axis, value in spread.items()},
                period_s=None if period is None else sourced(period), equipment=equipment)
                for name, (kind, behaviour, distribution, spread, period, equipment)
                in _T38_POINTING_CONTRIBUTORS.items()],
        ),
    )


def _t38_model():
    """Template 38's 3D model (``budget_satellite``), which holds every
    item of the equipment list, with the S-120 mass budget, an illustrative
    launcher envelope and a mass limit."""
    from spacemissionstudio.schema.scenario import LauncherConfig, MassBudgetConfig

    model = budget_satellite(_T38_SIZE_M, _T38_EQUIPMENT)
    model.mass_budget = MassBudgetConfig(policy="aiaa_s120_2006", mass_limit_kg=150.0,  # [kg]
                                         limit_source="an illustrative limit for this template, not a launcher's")
    model.launcher = LauncherConfig(envelope="custom", shape="cylinder", diameter_m=1.6, height_m=1.6,  # [m]
                                    origin_b_m=[0.0, 0.0, -0.60],  # [m] under the separation ring
                                    source="an illustrative envelope for this template, not a launcher's")
    return model


def build_38_budgets_equipment_power_mass_propellant() -> Scenario:
    # The Budgets area on one small LEO imager (decisions TB-1 to TB-8): template
    # 22's orbit, environment and ground station; an equipment list of 12
    # items with four system modes whose duty cycles add up to 1; a 3D
    # model that holds every item, with the S-120 mass budget and a
    # launcher envelope; and a propellant budget with a tank and a specific
    # impulse. Orbit only, so a day runs in seconds. A station keeper with
    # a 15 km deadband (as template 32) gives the propellant budget its
    # orbit control from the drag without a run; it does not fire in a day.
    # The station keeper's and the propellant budget's numbers are examples
    # too (these fields have no source; decision TB-5).
    from spacemissionstudio.model3d import model as model3d
    from spacemissionstudio.schema.scenario import PropellantBudgetConfig

    spacecraft = SpacecraftConfig(
        name="eo-sat",
        orbit=_starter_orbit(),
        enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=0.8,  # [-], [m^2]
        enable_srp=True, srp_coeff=1.3, srp_area_m2=1.5,  # [-], [m^2]
        station_keeping=StationKeepingConfig(target_altitude_km=550.0, deadband_km=15.0, thrust_n=1.0,  # [km], [N]
                                             isp_s=220.0, propellant_kg=6.0),  # [s], [kg]
        propellant_budget=PropellantBudgetConfig(mission_years=5.0,  # [year]
                                                 tank_capacity_kg=8.0, isp_s=220.0,  # [kg], [s]
                                                 injection_sma_error_km=10.0,  # [km]
                                                 injection_inclination_error_deg=0.05,  # [deg]
                                                 collision_avoidance_count=3.0),  # [-]
        model=_t38_model(),
    )
    spacecraft.budgets = _t38_budgets()
    derived = model3d.derive(spacecraft.model)
    if derived.errors:
        raise ValueError(f"template 38's model: {derived.errors}")
    model3d.apply(spacecraft, derived, orbit_only=True)
    return Scenario(
        name="38 - Budgets: equipment list, power, mass and propellant",
        description=DESCRIPTIONS["38"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=1.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        space_weather=_real_space_weather(),
        ground_stations=[_berlin_ground_station()],
        spacecraft=[spacecraft],
    )


# -- Templates for every feature, batch A (39-42) -----------------------------
# Each shows a feature no earlier template uses: the TLE and Cartesian orbit
# inputs (39), continuous low thrust (40), velocity pointing with a
# magnetometer and navigation errors (41), and the tabular atmosphere with
# the lifetime estimate (42). Decisions TPL-A1 to TPL-A4 record the sources.


def _tle_line(body: str) -> str:
    """A TLE line: its 68 columns and the modulo-10 checksum the format
    puts in column 69 (digits count as their value, a minus sign as 1)."""
    assert len(body) == 68, (len(body), body)
    return body + str(sum(int(c) if c.isdigit() else 1 if c == "-" else 0 for c in body) % 10)


# A SYNTHETIC TLE (not a real satellite): catalogue number 99999 (the
# analysts' number), no international designator, epoch the template's
# epoch (2030 day 1.35416667 = 08:30 UTC), no drag terms (B* 0: the run
# models drag from its own settings, never from the TLE), and mean elements
# chosen for a 51.64 deg orbit of about 420 km: e 0.0004, 15.5 revolutions
# a day. Built field by field in the TLE column layout.
_SYNTHETIC_TLE = (
    _tle_line("1 99999U          30001.35416667  .00000000  00000-0  00000-0 0    1"),
    _tle_line("2 99999  51.6400 120.0000 0004000  90.0000 270.0000 15.50000000    1"),
)

# An ILLUSTRATIVE state vector: the perigee of a 500 x 1500 km orbit
# inclined 63.4 deg, its node and perigee on the J2000 x axis. Position
# [r_p, 0, 0]; speed from the vis-viva equation, v_p = sqrt(mu (2/r_p -
# 1/a)), with Basilisk's Earth (spacemissionstudio.constants), turned by
# the inclination about x. Rounded to 1 m and 1 mm/s.
_STATE_PERIGEE_KM = 500.0  # [km] altitude above the equatorial radius
_STATE_APOGEE_KM = 1500.0  # [km]
_STATE_INCLINATION_DEG = 63.4  # [deg]


def _illustrative_state_vector() -> tuple[list, list]:
    from spacemissionstudio import constants

    radius_km = constants.EARTH_EQUATORIAL_RADIUS_M / 1000.0  # [km]
    mu_km3_s2 = constants.EARTH_GM_M3_S2 / 1e9  # [km^3/s^2]
    r_p = radius_km + _STATE_PERIGEE_KM  # [km]
    a = radius_km + (_STATE_PERIGEE_KM + _STATE_APOGEE_KM) / 2.0  # [km]
    v_p = math.sqrt(mu_km3_s2 * (2.0 / r_p - 1.0 / a))  # [km/s]
    inc = math.radians(_STATE_INCLINATION_DEG)
    return ([round(r_p, 3), 0.0, 0.0],
            [0.0, round(v_p * math.cos(inc), 6), round(v_p * math.sin(inc), 6)])


def build_39_orbit_inputs_tle_and_state_vector() -> Scenario:
    # Three 150 kg satellites, each orbit given in another form the schema
    # takes: a TLE (synthetic, above), a Cartesian state (illustrative,
    # above) and classical elements (the starter orbit of 22). Orbit only,
    # no drag: the lesson is the input, so each orbit keeps its size.
    position_km, velocity_km_s = _illustrative_state_vector()

    def spacecraft(name: str, orbit: OrbitIC) -> SpacecraftConfig:
        return SpacecraftConfig(name=name, orbit=orbit, dry_mass_kg=_MICROSAT_MASS_KG,
                                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M))

    return Scenario(
        name="39 - Orbit inputs: TLE, state vector and elements",
        description=DESCRIPTIONS["39"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=1.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        spacecraft=[
            spacecraft("tle-sat", OrbitIC(type="tle", tle_line1=_SYNTHETIC_TLE[0], tle_line2=_SYNTHETIC_TLE[1])),
            spacecraft("state-sat", OrbitIC(type="cartesian", position_km=position_km, velocity_km_s=velocity_km_s)),
            spacecraft("elements-sat", _starter_orbit()),
        ],
    )


# The ENPULSION MICRO R3 of the device catalogue (engine/device_catalog.py,
# its datasheet values): an indium FEEP thruster, 1 mN, Isp 3000 s (the
# catalogue's choice in the published 1500 to 4500 s), 1.3 kg of propellant.
_FEEP_THRUST_N = 1.0e-3  # [N]
_FEEP_ISP_S = 3000.0  # [s]
_FEEP_PROPELLANT_KG = 1.3  # [kg]


def build_40_continuous_low_thrust() -> Scenario:
    # Two of 22's 150 kg satellites side by side at 400 km, one with an
    # electric thruster firing along the velocity the whole run (the
    # constant_thrust controller, VNB frame), one without. Drag from real
    # space weather: the twin decays, the thruster more than makes up for it.
    epoch_utc = "2030-01-01T00:00:00"
    semi_major_axis_km = 6378.0 + 400.0  # [km] as 25

    def spacecraft(name: str, thrust: bool) -> SpacecraftConfig:
        sc = SpacecraftConfig(
            name=name, orbit=_starter_orbit(semi_major_axis_km, epoch_utc),
            dry_mass_kg=_MICROSAT_MASS_KG, inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
            enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=0.8,  # [-], [m^2]
        )
        if thrust:
            sc.constant_thrust = ConstantThrustConfig(frame="VNB", direction=[1.0, 0.0, 0.0], thrust_n=_FEEP_THRUST_N,
                                                      isp_s=_FEEP_ISP_S, propellant_kg=_FEEP_PROPELLANT_KG)
        return sc

    return Scenario(
        name="40 - Continuous low thrust: electric propulsion against drag",
        description=DESCRIPTIONS["40"],
        epoch_utc=epoch_utc,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=3.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        space_weather=_real_space_weather(),
        spacecraft=[spacecraft("ep-sat", True), spacecraft("twin-sat", False)],
    )


def build_41_velocity_pointing_with_navigation_errors() -> Scenario:
    # 07's 150 kg microsatellite turned to fly its body y axis along the
    # velocity (velocityPoint: y along v, z along the orbit normal, x
    # completing the frame), with errors on what the flight software is
    # told. Template detail wave 2 (decision TD-W2-1): the presets'
    # datasheet sensors (ASTRO APS star tracker, ARIETIS-NS gyro, six SS200
    # sun sensors for a Sun vector, the MM200 magnetometer), four wheels in a
    # pyramid, and the navigation errors those sensors give (they replace
    # the illustrative 0.02 deg / 0.001 deg/s of before). 2027: inside the
    # World Magnetic Model 2025's five years.
    epoch_utc = "2027-03-01T00:00:00"
    spacecraft = SpacecraftConfig(
        name="sat-1",
        orbit=_starter_orbit(epoch_utc=epoch_utc),
        dry_mass_kg=_MICROSAT_MASS_KG,
        inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
        sigma_bn_init=[0.1, 0.2, -0.15],
        omega_bn_b_init_rad_s=[0.001, -0.001, 0.0005],
        fsw_mode="velocityPoint",
    )
    add_flight_detail(spacecraft, wheel_params=_MICROSAT_WHEEL, navigation_seed=41)
    return Scenario(
        name="41 - Velocity pointing with a magnetometer and navigation errors",
        description=DESCRIPTIONS["41"],
        epoch_utc=epoch_utc,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=0.07, dynamics_task_rate_s=1.0, integrator="rkf78"),
        spacecraft=[spacecraft],
    )


def build_42_tabular_atmosphere_and_lifetime() -> Scenario:
    # One of 22's 150 kg satellites low enough to come down within the
    # lifetime estimate's year: 320 km. Drag reads NRLMSISE-00's nominal
    # profile, one of the tables Basilisk ships (engine.atmosphere_tables):
    # density by altitude only, with no solar activity, day or night.
    epoch_utc = "2024-10-01T00:00:00"
    return Scenario(
        name="42 - Atmosphere models: a tabular profile and the lifetime",
        description=DESCRIPTIONS["42"],
        epoch_utc=epoch_utc,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=2.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        space_weather=SpaceWeatherConfig(source="bundled", atmosphere_model="tabular",
                                         atmosphere_table="nrlmsise00_nominal", forecast_percentile=50.0),
        spacecraft=[
            SpacecraftConfig(
                name="low-sat",
                orbit=_starter_orbit(6378.0 + 350.0, epoch_utc),
                dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=0.8,  # [-], [m^2]
            ),
        ],
    )



# -- Templates for every feature, batch B (43-47) -----------------------------
# Each shows a feature no earlier template uses: a 3D model from cylinders,
# spheres and an imported .obj mesh (43), the Monte Carlo dispersions of the
# attitude, inertia, body rate, SRP coefficient and atmospheric density (44),
# solar activity at MSFC's 95th percentile over a run chained past
# Basilisk's 104 days (45), the Mission Sequence's assignment, if, while and
# script block (46), and sensor faults (47). Decisions TPL-B1 to TPL-B6
# record the sources and the choices.

# Template 43's imported mesh: a SYNTHETIC camera, written here (not taken
# from any product or file) in millimetres, as many CAD tools export, with
# two groups: "camera_body", a closed 300 x 300 x 400 mm box (a solid part),
# and "camera_hood", an open square funnel 150 mm long from a 260 mm to a
# 340 mm opening (a shell part). +z is up; the camera looks along -z.
T43_MESH_FILE = "../meshes/43_synthetic_camera.obj"  # relative to the template's folder: scenarios/meshes/
_T43_BODY_MM = (300.0, 300.0, 400.0)  # [mm] x, y, z
_T43_HOOD_MM = (260.0, 340.0, 150.0)  # [mm] inner opening, outer opening, length


def _t43_camera_obj() -> str:
    """The text of template 43's synthetic ``.obj`` file (see above)."""
    hx, hy, bz = _T43_BODY_MM[0] / 2.0, _T43_BODY_MM[1] / 2.0, _T43_BODY_MM[2]  # [mm]
    inner, outer, length = _T43_HOOD_MM[0] / 2.0, _T43_HOOD_MM[1] / 2.0, _T43_HOOD_MM[2]  # [mm]
    lines = ["# A synthetic camera for SpaceMissionStudio's template 43: not a real product.",
             "# Written by scripts/_generate_templates.py. Units: mm. +z up; the camera looks along -z.",
             "o camera_body"]
    corners = [(sx * hx, sy * hy, z) for z in (-bz, 0.0) for sy in (-1, 1) for sx in (-1, 1)]
    lines += [f"v {x:g} {y:g} {z:g}" for x, y, z in corners]
    # Outward winding: bottom (-z), top (+z), then the four sides.
    lines += ["f 1 3 4 2", "f 5 6 8 7", "f 1 2 6 5", "f 3 7 8 4", "f 1 5 7 3", "f 2 4 8 6"]
    lines.append("o camera_hood")
    ring = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    top = [(sx * inner, sy * inner, -bz) for sx, sy in ring]
    bottom = [(sx * outer, sy * outer, -bz - length) for sx, sy in ring]
    lines += [f"v {x:g} {y:g} {z:g}" for x, y, z in top + bottom]
    base = 8
    for k in range(4):  # four trapezoids, open at both ends, normals outward
        a, b = base + 1 + k, base + 1 + (k + 1) % 4
        lines.append(f"f {a} {a + 4} {b + 4} {b}")
    return "\n".join(lines) + "\n"


def _t43_model(mesh_sha256: str):
    """Template 43's model: ``cylinder_satellite`` around the imported
    camera, which is under the bus. Masses are illustrative."""
    from spacemissionstudio.schema.scenario import (ModelMeshConfig, ModelPartConfig, MountConfig,
                                                    MountedEquipmentConfig)

    hood_end_m = -(_T43_BODY_MM[2] + _T43_HOOD_MM[2]) / 1000.0  # [m] the hood's open end, in the camera's frame
    camera = [ModelPartConfig(name=f"camera {group}", shape="mesh", mesh_index=0, mesh_group=f"camera_{group}",
                              position_b_m=[0.15, 0.0, -0.5], color=color, mass_kg=mass,  # [m], [kg]
                              distribution=distribution, drag_coeff=OPERATIONS_DRAG_COEFF)
              for group, color, mass, distribution in (("body", [0.2, 0.2, 0.25], 8.0, "solid"),
                                                       ("hood", [0.1, 0.1, 0.1], 1.0, "shell"))]  # [kg]
    model = cylinder_satellite(camera)
    model.meshes = [ModelMeshConfig(path=T43_MESH_FILE, sha256=mesh_sha256, units="mm", up_axis="z")]
    # The magnetometer's sensing head and the camera's aperture (follow-up FU-TD); their mass is the parts'.
    model.equipment = [
        MountedEquipmentConfig("magnetometer head", "unit", MountConfig(
            part="magnetometer", position_m=[0.0, 0.0, 0.0], boresight=[1.0, 0.0, 0.0])),
        MountedEquipmentConfig("camera aperture", "camera", MountConfig(
            part="camera body", position_m=[0.0, 0.0, hood_end_m], boresight=[0.0, 0.0, -1.0],
            field_of_view_deg=10.0)),  # [deg] an illustrative field of view
    ]
    return model


def build_43_3d_model_cylinders_spheres_and_mesh() -> Scenario:
    # A 150 kg microsatellite whose 3D model uses the shapes no other
    # template uses: cylinders (the bus, the boom), spheres (the tank, the
    # magnetometer) and two groups of an imported .obj mesh (the camera).
    # The run flies the mass, center of mass, inertia and facets derived
    # from them. Uncontrolled, so the small torques of drag, sunlight and
    # gravity on the offset center of mass show in the body rates.
    from spacemissionstudio.model3d import model as model3d

    mesh_path = OUT_DIR / T43_MESH_FILE
    mesh_path.parent.mkdir(parents=True, exist_ok=True)
    mesh_path.write_text(_t43_camera_obj(), encoding="utf-8", newline="\n")
    spacecraft = SpacecraftConfig(
        name="cyl-sat",
        orbit=_starter_orbit(),
        enable_drag=True, enable_srp=True,
        sigma_bn_init=[0.0, 0.0, 0.0],
        omega_bn_b_init_rad_s=[0.0, 0.0, 0.0],
        model=_t43_model(model3d.file_sha256(mesh_path)),
    )
    derived = model3d.derive(spacecraft.model, OUT_DIR)
    if derived.errors or derived.warnings:
        raise ValueError(f"template 43's model: {derived.errors + derived.warnings}")
    model3d.apply(spacecraft, derived)
    return Scenario(
        name="43 - 3D model: cylinders, spheres and an imported mesh",
        description=DESCRIPTIONS["43"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=0.1, dynamics_task_rate_s=1.0, integrator="rkf78",
                                 record_interval_s=10.0),  # [day], [s], [s]
        space_weather=_real_space_weather(),
        spacecraft=[spacecraft],
    )


def build_44_monte_carlo_attitude_inertia_rate_srp_density() -> Scenario:
    # The five dispersions no other template draws, in one small batch:
    # template 07's 150 kg microsatellite on three wheels in Sun-safe
    # pointing at 350 km, with drag and sunlight pressure; each run draws its
    # initial attitude (any), its body rate, its inertia, its SRP
    # coefficient and the atmosphere's density scale. Every spread is
    # illustrative. Half an orbit: enough for the wheels to turn every run
    # onto the Sun and for the density to separate the decays.
    epoch_utc = "2030-01-01T00:00:00"
    deg = math.pi / 180.0
    return Scenario(
        name="44 - Monte Carlo: attitude, inertia, body rate, SRP and density",
        description=DESCRIPTIONS["44"],
        epoch_utc=epoch_utc,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=0.03, dynamics_task_rate_s=1.0, integrator="rkf78",
                                 record_interval_s=10.0),  # [day], [s], [s]
        space_weather=_real_space_weather(),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=_starter_orbit(6378.0 + 350.0, epoch_utc),
                dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=0.8,  # [-], [m^2]
                enable_srp=True, srp_coeff=1.5, srp_area_m2=0.8,  # [-], [m^2]
                sigma_bn_init=[0.1, 0.2, -0.15],
                omega_bn_b_init_rad_s=[0.001, -0.001, 0.0005],  # [rad/s]
                actuators=[
                    ActuatorConfig(kind="reaction_wheel", name=f"rw-{k + 1}", params={"gsHat_B": axis, **_MICROSAT_WHEEL})
                    for k, axis in enumerate(([1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]))
                ],
                fsw_mode="sunSafePoint",
                fsw_params={"sHatBdyCmd": [0.0, 0.0, 1.0]},
            ),
        ],
        monte_carlo=MonteCarloConfig(
            enabled=True, num_runs=12, thread_count=1, seed=44,
            dispersions=[
                DispersionConfig(spacecraft="sat-1", quantity="attitude_sigma_bn", kind="uniform_euler_mrp",
                                 bounds=[-180.0 * deg, 180.0 * deg]),  # [rad] any attitude
                DispersionConfig(spacecraft="sat-1", quantity="angular_rate_bn_b", kind="normal",
                                 std_deviation=0.2),  # [deg/s] 1-sigma, each axis
                DispersionConfig(spacecraft="sat-1", quantity="inertia_kg_m2", kind="normal",
                                 std_deviation=1.0, angle_std_deg=2.0),  # [kg*m^2], [deg]
                DispersionConfig(spacecraft="sat-1", quantity="srp_coeff", kind="uniform",
                                 bounds=[1.2, 1.8]),  # [-]
                DispersionConfig(spacecraft="", quantity="density_scale", kind="uniform",
                                 bounds=[0.7, 1.3]),  # [-]
            ],
        ),
    )


def build_45_solar_activity_past_104_days() -> Scenario:
    # A 150 kg satellite at 400 km for 110 days, longer than one Basilisk
    # simulation can hold (about 104 days): the run is chained, 90 days and
    # then 20. The Sun of those days is MSFC's prediction at its 95th
    # percentile (ESA AD10's conservative case for operations). Orbit only
    # at Basilisk's long-step limit (60 s) with J2 alone, so the 110 days
    # take seconds.
    epoch_utc = "2030-01-01T00:00:00"
    return Scenario(
        name="45 - Solar activity at the 95th percentile, past 104 days",
        description=DESCRIPTIONS["45"],
        epoch_utc=epoch_utc,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=2),
        sim_settings=SimSettings(duration_days=110.0, dynamics_task_rate_s=60.0, integrator="rkf78",
                                 record_interval_s=600.0),  # [day], [s], [s]
        space_weather=SpaceWeatherConfig(source="bundled", atmosphere_model="nrlmsise00", forecast_percentile=95.0),
        spacecraft=[
            SpacecraftConfig(
                name="sat-1",
                orbit=_starter_orbit(6378.0 + 400.0, epoch_utc),
                dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                enable_drag=True, drag_coeff=OPERATIONS_DRAG_COEFF, drag_area_m2=0.8,  # [-], [m^2]
            ),
        ],
    )


# Template 46's script block: plain Python that the run executes only after
# the user agrees. It reads the state the Mission Sequence gives every
# script (spacecraft, t_s) and adds a row to Results > Output.
T46_SCRIPT = """\
# Semi-major axis and period from the state now (vis-viva), as a row of Results > Output.
import math
from spacemissionstudio.engine.results import ReportEntry

state = spacecraft["raise-sat"]
r_m = math.sqrt(sum(x * x for x in state["r_BN_N"]))
v2_m2_s2 = sum(v * v for v in state["v_BN_N"])
mu_m3_s2 = 3.986004415e14  # Earth's GM [m^3/s^2]
a_m = 1.0 / (2.0 / r_m - v2_m2_s2 / mu_m3_s2)
summary.reports.append(ReportEntry(label="Script: semi-major axis and period", t_s=t_s, values={
    "raise-sat.script.semi_major_axis_km": a_m / 1000.0,
    "raise-sat.script.period_min": 2.0 * math.pi * math.sqrt(a_m ** 3 / mu_m3_s2) / 60.0,
}))
"""

_T46_TARGET_ALTITUDE_M = 420.0e3  # [m] above the equatorial radius
_T46_THRUST_N = 0.02  # [N] illustrative: a small electric thruster
_T46_ISP_S = 1500.0  # [s] illustrative
_T46_PROPELLANT_KG = 5.0  # [kg] illustrative


def build_46_mission_sequence_control_flow() -> Scenario:
    # The four Mission Sequence commands no other template uses, on one
    # orbit raise: assignments switch a 20 mN thruster (constant_thrust)
    # off and on, a while loop fires in short steps until the altitude is
    # 420 km, an if checks it and takes a snapshot, and a script block works
    # out the new semi-major axis and period. Two-body gravity, no drag:
    # only the thrust changes the orbit, so the altitude the conditions read
    # is that of a slowly widening circle.
    from spacemissionstudio.schema.command import Command

    epoch_utc = "2030-01-01T00:00:00"
    target = "raise-sat.constant_thrust.thrust_n"
    altitude = "spacecraft['raise-sat']['altitude_m']"
    snapshot = ["raise-sat.orbit_elements.semi_major_axis", "raise-sat.constant_thrust.delta_v",
                "raise-sat.constant_thrust.propellant_remaining"]
    return Scenario(
        name="46 - Mission Sequence: assignment, if, while and a script block",
        description=DESCRIPTIONS["46"],
        epoch_utc=epoch_utc,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        sim_settings=SimSettings(duration_days=2.0, dynamics_task_rate_s=30.0, integrator="rkf78"),  # [day], [s]
        spacecraft=[
            SpacecraftConfig(
                name="raise-sat",
                orbit=_starter_orbit(6378.0 + 400.0, epoch_utc),
                dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                constant_thrust=ConstantThrustConfig(frame="VNB", direction=[1.0, 0.0, 0.0], thrust_n=_T46_THRUST_N,
                                                     isp_s=_T46_ISP_S, propellant_kg=_T46_PROPELLANT_KG),
            ),
        ],
        mission_sequence=[
            Command(kind="assignment", label="Thruster off", params={"target": target, "value": 0.0}),
            Command(kind="propagate", label="Coast at 400 km",
                    params={"stop_condition": "duration", "duration_days": 0.25}),
            Command(kind="report", label="Before the raise", params={"series": snapshot}),
            Command(kind="assignment", label="Thruster on", params={"target": target, "value": _T46_THRUST_N}),
            Command(kind="while", label="Fire until 420 km",
                    params={"condition": f"{altitude} < {_T46_TARGET_ALTITUDE_M:.1f}"},
                    children=[Command(kind="propagate", label="Fire for 0.05 day",
                                      params={"stop_condition": "duration", "duration_days": 0.05})]),
            Command(kind="assignment", label="Thruster off again", params={"target": target, "value": 0.0}),
            Command(kind="if", label="Check the altitude",
                    params={"condition": f"{altitude} >= {_T46_TARGET_ALTITUDE_M:.1f}"},
                    children=[Command(kind="report", label="Raised", params={"series": snapshot})]),
            Command(kind="script_block", label="Semi-major axis and period", params={"code": T46_SCRIPT}),
            Command(kind="propagate", label="Coast at the new height",
                    params={"stop_condition": "duration", "duration_days": 0.25}),
            Command(kind="report", label="End", params={"series": snapshot}),
        ],
    )


# Template 47's thermal sensor: template 20's (a 0.05 m^2 plate on the
# Sun-facing +z face), without measurement noise so the fault stands out.
_T47_THERMAL = {"nHat_B": [0.0, 0.0, 1.0], "area_m2": 0.05, "absorptivity": 0.25, "emissivity": 0.34,  # [m^2]
                "mass_kg": 0.3, "specific_heat_j_kg_k": 890.0, "initial_temp_c": 0.0,  # [kg], [J/(kg*K)], [C]
                "power_draw_w": 0.5}  # [W]
_T47_STUCK_TEMPERATURE_C = 20.0  # [C] illustrative


def build_47_sensor_faults() -> Scenario:
    # Two of template 14's microsatellites side by side in Sun-safe pointing
    # (from the true Sun direction), each with two coarse sun sensors (+z
    # toward the Sun, -z away), a magnetometer and a thermal sensor.
    # faulty-sat has three of the fault modes Basilisk models: css-2 (the
    # one facing away from the Sun) stuck at its largest output, the
    # magnetometer's z axis spiking (now and then a reading times 3) and the
    # thermal sensor's reading stuck at 20 C. healthy-sat has none. The
    # faults change what the sensors report; the flight software here reads
    # the true state, so both spacecraft fly the same attitude.
    epoch_utc = "2027-03-01T00:00:00"  # inside the World Magnetic Model 2025's five years (as 41)

    def spacecraft(name: str, faulty: bool) -> SpacecraftConfig:
        css_plus = {"nHat_B": [0.0, 0.0, 1.0], "fov_deg": 160.0}
        css_minus = {"nHat_B": [0.0, 0.0, -1.0], "fov_deg": 160.0}
        mag = {"noise_std_tesla": [1.0e-7, 1.0e-7, 1.0e-7]}  # [T] illustrative
        thermal = dict(_T47_THERMAL)
        if faulty:
            css_minus["fault_mode"] = "stuck_max"
            mag.update(fault_mode="spiking", fault_axis=2, spike_probability=0.01, spike_amount=3.0)  # [-]
            thermal.update(measurement_fault_mode="stuck_value", measurement_stuck_value_c=_T47_STUCK_TEMPERATURE_C)
        return SpacecraftConfig(
            name=name,
            orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0,
                          inclination_deg=45.0, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
            dry_mass_kg=_MICROSAT_MASS_KG,
            inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
            sigma_bn_init=[0.1, 0.2, -0.15],
            omega_bn_b_init_rad_s=[0.001, -0.001, 0.0005],  # [rad/s]
            sensors=[
                SensorConfig(kind="coarse_sun_sensor", name="css-1", params=css_plus),
                SensorConfig(kind="coarse_sun_sensor", name="css-2", params=css_minus),
                SensorConfig(kind="magnetometer", name="mag-1", params=mag),
                SensorConfig(kind="thermal", name="therm-1", params=thermal),
            ],
            actuators=[
                ActuatorConfig(kind="reaction_wheel", name=f"rw-{k + 1}", params={"gsHat_B": axis, **_MICROSAT_WHEEL})
                for k, axis in enumerate(([1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]))
            ],
            fsw_mode="sunSafePoint",
            fsw_params={"sHatBdyCmd": [0.0, 0.0, 1.0]},
        )

    return Scenario(
        name="47 - Sensor faults: stuck and spiking readings",
        description=DESCRIPTIONS["47"],
        epoch_utc=epoch_utc,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=0, third_body_perturbers=["sun"]),
        sim_settings=SimSettings(duration_days=0.04, dynamics_task_rate_s=1.0, integrator="rkf78",
                                 seed=47),  # [day], [s]
        spacecraft=[spacecraft("healthy-sat", False), spacecraft("faulty-sat", True)],
    )

def build_48_eo_detailed_thermal() -> Scenario:
    # Template 26's 150 kg imager in nadir pointing, with a 39-node thermal
    # model built from its 3D model (scripts/_template_detailed_thermal.py):
    # every panel, unit and radiator a node, five cases with begin- and
    # end-of-life coatings, after a run of a little over two orbits. It
    # flies 26's spacecraft without the flight detail of templates wave 1
    # (detailed=False, as 35 and 36 do; decision DT-7): with it, 48's
    # attitude on Windows was about 1e-4 of scale off Linux's, though 26's
    # was bit for bit the same.
    from _template_detailed_thermal import model as detailed_model
    from _template_detailed_thermal import thermal as detailed_thermal

    from spacemissionstudio.model3d import model as model3d

    # One wing, on the Sun side, on a small drive: 0.9 m^2 of cells, 4.2 kg (3.6 kg/m^2, hinges, wiring: an estimate).
    wing = _microsat_wings_on_drives((1.2, 0.75), 4.2)[1]
    wing.name = "wing"
    scenario = build_26_earth_observation_data_downlink(detailed=False, wings=[wing])
    spacecraft = scenario.spacecraft[0]
    spacecraft.name = "eo-thermal"
    spacecraft.model = detailed_model(spacecraft)
    derived = model3d.derive(spacecraft.model)
    if derived.errors or derived.warnings:
        raise ValueError(f"template 48's model: {derived.errors + derived.warnings}")
    model3d.apply(spacecraft, derived)
    spacecraft.thermal = detailed_thermal(spacecraft)
    scenario.name = "48 - Earth observation microsatellite: detailed thermal model"
    scenario.description = DESCRIPTIONS["48"]
    # Two orbits and a bit: the thermal cases are orbit-periodic, so a longer run adds orbits, not accuracy.
    scenario.sim_settings = SimSettings(duration_days=0.15, dynamics_task_rate_s=1.0, integrator="rkf78",
                                        record_interval_s=30.0)  # [day], [s], [s]
    return scenario


def build_49_relay_crosslinks_and_doppler() -> Scenario:
    # Links between any two terminals (idea I42-17 of the 42 review; ideas
    # only, no 42 code or data): a 550 km imager sends its data through a
    # GEO relay at 10 deg E to Berlin, talks to a twin 4 deg behind it on a
    # short S-band crosslink, and Berlin commands it directly. Orbit only,
    # so the day runs in seconds; the link values come from the trajectories.
    epoch = _COMMS_EPOCH_UTC
    inclination_deg, raan_deg, true_anomaly_deg = geostationary_elements_deg(epoch, 10.0)
    leader = _starter_orbit(epoch_utc=epoch)
    trailer = _starter_orbit(epoch_utc=epoch)
    trailer.true_anomaly_deg = -4.0  # [deg] about 480 km behind

    def leo(name: str, orbit: OrbitIC) -> SpacecraftConfig:
        return SpacecraftConfig(name=name, orbit=orbit, dry_mass_kg=_MICROSAT_MASS_KG,
                                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M))

    return Scenario(
        name="49 - Relay crosslinks and Doppler",
        description=DESCRIPTIONS["49"],
        epoch_utc=epoch,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=1.0, dynamics_task_rate_s=30.0, integrator="rkf78"),
        ground_stations=[_berlin_ground_station()],
        spacecraft=[
            leo("eo-sat", leader),
            leo("eo-sat-b", trailer),
            SpacecraftConfig(
                name="relay-geo",
                orbit=OrbitIC(type="classical_elements", semi_major_axis_km=42166.2, eccentricity=0.0,
                              inclination_deg=inclination_deg, raan_deg=raan_deg, arg_periapsis_deg=0.0,
                              true_anomaly_deg=true_anomaly_deg),
                dry_mass_kg=_LARGE_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_LARGE_SMALLSAT_MASS_KG, _LARGE_SMALLSAT_SIZE_M),
            ),
        ],
        links=[
            # Ka-band inter-satellite link to the relay, the EDRS idea at
            # microsat scale: a 0.3 m dish on the imager, 2 m on the relay.
            # The ray must clear 100 km of atmosphere and the Moon.
            LinkConfig(name="leo-to-relay", transmitter="eo-sat", receiver="relay-geo",
                       frequency_hz=26.0e9, tx_power_w=20.0, tx_antenna_gain_dbi=36.0,  # [Hz], [W], [dBi]
                       rx_antenna_gain_dbi=52.0, system_noise_temp_k=600.0,  # [dBi], [K]
                       data_rate_bps=50.0e6, required_ebno_db=4.5,  # [bit/s], [dB]
                       grazing_altitude_km=100.0, occulting_bodies=["moon"]),  # [km]
            LinkConfig(name="relay-to-ground", transmitter="relay-geo", receiver="berlin-gs",
                       frequency_hz=20.0e9, tx_power_w=20.0, tx_antenna_gain_dbi=40.0,  # [Hz], [W], [dBi]
                       rx_antenna_gain_dbi=58.0, system_noise_temp_k=200.0,  # [dBi], [K]
                       data_rate_bps=100.0e6, required_ebno_db=4.5),  # [bit/s], [dB]
            LinkConfig(name="formation", transmitter="eo-sat", receiver="eo-sat-b",
                       frequency_hz=2.2e9, tx_power_w=2.0, tx_antenna_gain_dbi=10.0,  # [Hz], [W], [dBi] helix
                       rx_antenna_gain_dbi=10.0, data_rate_bps=1.0e6),  # [dBi], [bit/s]
            LinkConfig(name="uplink", transmitter="berlin-gs", receiver="eo-sat",
                       frequency_hz=2.05e9, tx_power_w=50.0, tx_antenna_gain_dbi=30.0,  # [Hz], [W], [dBi]
                       rx_antenna_gain_dbi=0.0, system_noise_temp_k=600.0, data_rate_bps=64.0e3),  # [dBi], [K], [bit/s]
        ],
    )


def build_50_sun_earth_l2_halo_orbit() -> Scenario:
    # A 500 kg observatory on a 300,000 km northern halo orbit around the
    # Sun-Earth L2 point (decision LP-10), started on the periodic orbit of
    # the circular restricted three-body problem and flown with the real
    # Sun and Moon (engine/libration.py). There is no station keeping, so it
    # leaves the orbit: about 90 days in, the distance from L2 starts to
    # grow, and at about 130 days it is 1.5 times the orbit's largest
    # distance (the "libration.departed" warning). 120 days shows the drift
    # without the warning. Orbit only at a 600 s step: the 120 days (two
    # segments) take a few seconds, within 4 km of a 60 s run at the end.
    epoch_utc = "2030-01-01T00:00:00"
    return Scenario(
        name="50 - Halo orbit around the Sun-Earth L2 point",
        description=DESCRIPTIONS["50"],
        epoch_utc=epoch_utc,
        simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=0, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=120.0, dynamics_task_rate_s=600.0, integrator="rkf78",
                                 record_interval_s=3600.0),  # [day], [s], [s]
        spacecraft=[
            SpacecraftConfig(
                name="observatory",
                orbit=OrbitIC(type="libration_point", libration_system="sun_earth", libration_point="L2",
                               libration_family="halo", libration_branch="north",
                               libration_amplitude_km=300000.0, libration_phase_deg=0.0),  # [km], [deg]
                dry_mass_kg=_LARGE_SMALLSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_LARGE_SMALLSAT_MASS_KG, _LARGE_SMALLSAT_SIZE_M),
            ),
        ],
    )


def _hill_frame_start(orbit: OrbitIC) -> tuple[list[float], list[float]]:
    """``(sigma_BN, omega_BN_B)`` [-], [rad/s] of a body held in the orbit
    (Hill) frame at the epoch: x up, z along the orbit normal, turning at
    the orbit's rate about z, rounded to six digits."""
    import numpy as np
    from Basilisk.utilities import RigidBodyKinematics as rbk

    from spacemissionstudio.constants import EARTH_GM_M3_S2
    from spacemissionstudio.engine.initial_orbit import orbit_ic_to_rv

    r_n, v_n = (np.asarray(v, dtype=float) for v in orbit_ic_to_rv(EARTH_GM_M3_S2, orbit))
    x = r_n / np.linalg.norm(r_n)
    h = np.cross(r_n, v_n)
    z = h / np.linalg.norm(h)
    sigma = rbk.C2MRP(np.vstack([x, np.cross(z, x), z]))
    rate = float(np.linalg.norm(h)) / float(r_n @ r_n)  # [rad/s]
    return [round(float(v), 6) for v in sigma], [0.0, 0.0, round(rate, 9)]


def _wings_on_drives(half_m: float, out_m: float, size_m: tuple, mass_kg: float, first_mode_hz: float,
                     damping_ratio: float, drive_power_w: float) -> list:
    """Two wings along the orbit normal (+-z under hillPoint), each on a
    one-axis solar array drive (decision SM-12): their roots ``out_m`` off
    the bus faces at ``half_m``, cells up (+x) at drive angle 0."""
    return [SolarArrayConfig(name=f"wing-{number}", mass_kg=mass_kg, span_m=size_m[0], width_m=size_m[1],
                             hinge_position_b=[0.0, 0.0, sign * round(half_m + out_m, 6)],  # [m]
                             deploy_direction_b=[0.0, 0.0, sign], normal_b=[1.0, 0.0, 0.0],
                             first_mode_hz=first_mode_hz, damping_ratio=damping_ratio, drive="sun_tracking",
                             drive_power_w=drive_power_w)
            for number, sign in ((1, 1.0), (2, -1.0))]


def _microsat_wings_on_drives(size_m: tuple = (0.84, 0.54), mass_kg: float = 2.2) -> list:
    """The 150 kg satellites' wings on small drives: 0.45 m^2 of cells each,
    the first mode and damping of template 34's wings (assumed), and 2 W
    for a drive that turns (an estimate: its data sheet gives no power).
    A wing's mass is panels of 3.6 kg/m^2 with hinges and wiring. Such a
    drive has a twist capsule of +-184 deg, not a slip ring: the stops at
    +-180 deg are at orbit midnight, so it turns back in the shadow."""
    wings = _wings_on_drives(_MICROSAT_SIZE_M[2] / 2.0, 0.27, size_m, mass_kg, 0.8, 0.01, 2.0)
    for wing in wings:
        wing.drive_min_angle_deg, wing.drive_max_angle_deg = -180.0, 180.0  # [deg]
    return wings


def build_51_sun_tracking_solar_arrays() -> Scenario:
    # Template 27's 300 kg satellite held in the orbit frame (hillPoint:
    # +x up, +z along the orbit normal), its two wings deployed along +-z,
    # so the drive axis is the orbit normal, as on most Earth-pointing
    # satellites (decisions SAD-1 to SAD-10). wing-1 is a one-axis drive on
    # a slip ring that draws 5 W; wing-2 is a two-axis drive with end
    # stops, which also takes out the beta angle.
    from spacemissionstudio.engine.spacecraft_templates import SPACECRAFT_TEMPLATES

    preset = next(t for t in SPACECRAFT_TEMPLATES if t.name == "Small satellite (300 kg)")
    spacecraft = preset.build(with_model=False)  # its 3D model: _template_models
    spacecraft.navigation_error = None  # the true attitude, as template 27
    spacecraft.name = "track-sat"
    spacecraft.orbit = _starter_orbit()
    spacecraft.fsw_mode = "hillPoint"
    spacecraft.fsw_params.pop("sHatBdyCmd", None)  # the preset's Sun-safe axis: hillPoint has no use for it
    # Start in the orbit frame, turning with it, so the run shows the drives
    # rather than an acquisition slew that would swing the wings.
    spacecraft.sigma_bn_init, spacecraft.omega_bn_b_init_rad_s = _hill_frame_start(spacecraft.orbit)
    span_m, width_m = _WING_SIZE_M
    # The wings' roots: 0.45 m off the +-z faces, the drive, its stand and the yoke between them (decision SM-11).
    root_z = _SMALLSAT_SIZE_M[2] / 2.0 + 0.45  # [m]
    common = dict(mass_kg=_WING_MASS_KG, span_m=span_m, width_m=width_m, normal_b=[1.0, 0.0, 0.0],  # cells up
                  first_mode_hz=_WING_FIRST_MODE_HZ, damping_ratio=_WING_DAMPING_RATIO)
    spacecraft.solar_arrays = [
        SolarArrayConfig(name="wing-1", hinge_position_b=[0.0, 0.0, root_z], deploy_direction_b=[0.0, 0.0, 1.0],
                         drive="sun_tracking", drive_power_w=5.0, **common),  # [m], [-], [W]
        SolarArrayConfig(name="wing-2", hinge_position_b=[0.0, 0.0, -root_z], deploy_direction_b=[0.0, 0.0, -1.0],
                         drive="sun_tracking_two_axis", drive_min_angle_deg=-170.0, drive_max_angle_deg=170.0,
                         drive_elevation_limit_deg=45.0, **common),  # [m], [-], [deg]
    ]
    hub_mass_kg = _SMALLSAT_MASS_KG - 2 * _WING_MASS_KG  # [kg]
    spacecraft.inertia_kg_m2 = _box_inertia(hub_mass_kg, _SMALLSAT_SIZE_M)
    spacecraft.power.panel_area_m2 = 0.5  # [m^2] body cells on the +z face; the wings carry the rest
    spacecraft.power.panel_normal_b = [1.0, 0.0, 0.0]  # [-] up, as the wings at drive angle 0
    spacecraft.facets = box_facets(_SMALLSAT_SIZE_M, spacecraft.power.panel_area_m2,
                                   spacecraft.power.panel_normal_b, drag_coeff=OPERATIONS_DRAG_COEFF)
    return Scenario(
        name="51 - Sun-tracking solar arrays",
        description=DESCRIPTIONS["51"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=_DETAILED_GRAVITY_DEGREE,
                              third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=_FLEX_DURATION_DAYS, dynamics_task_rate_s=0.5, integrator="rkf78"),
        space_weather=_real_space_weather(),
        spacecraft=[spacecraft],
    )


# Template 52's microsatellite (decision BD-8): the 150 kg bus of template 13,
# its three wheels and three 15 A*m^2 torque rods.
_DETUMBLE_ROD_DIPOLE_A_M2 = 15.0  # [A*m^2] as template 13's
_TIP_OFF_RATE_DEG_S = (3.0, -4.0, 2.0)  # [deg/s] after separation, 5.4 deg/s in all


def build_52_microsat_detumble_after_separation() -> Scenario:
    # A 150 kg microsatellite leaves its launcher tumbling at 5.4 deg/s (I42-28,
    # decision BD-8). Its torque rods take the rate out with the B-dot law
    # while the wheels rest; then the wheels hold it in the orbit frame
    # (hillPoint: +x up, +z along the orbit normal).
    axes = (("x", [1.0, 0.0, 0.0]), ("y", [0.0, 1.0, 0.0]), ("z", [0.0, 0.0, 1.0]))
    wings = _microsat_wings_on_drives((1.05, 0.72), 3.4)  # [m], [kg] as large as its fixed wings were
    for wing in wings:
        wing.drive_power_w = 0.0  # [W] no power budget here
    spacecraft = SpacecraftConfig(
        name="sat-1",
        orbit=_starter_orbit(),
        dry_mass_kg=_MICROSAT_MASS_KG,
        inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG - sum(w.mass_kg for w in wings), _MICROSAT_SIZE_M),
        solar_arrays=wings,
        sigma_bn_init=[0.1, 0.2, -0.3],
        omega_bn_b_init_rad_s=[round(math.radians(rate), 6) for rate in _TIP_OFF_RATE_DEG_S],  # [rad/s]
        fsw_mode="hillPoint",
        actuators=[
            *[ActuatorConfig(kind="reaction_wheel", name=f"rw-{a}", params={"gsHat_B": axis, **_MICROSAT_WHEEL})
              for a, axis in axes],
            *[ActuatorConfig(kind="magnetic_torque_rod", name=f"mtq-{a}",
                             params={"gtHat_B": axis, "max_dipole_a_m2": _DETUMBLE_ROD_DIPOLE_A_M2})
              for a, axis in axes],
        ],
        detumble=DetumbleConfig(until_rate_deg_s=0.5, hold_s=120.0),  # [deg/s], [s]
    )
    return Scenario(
        name="52 - Microsatellite detumble after separation",
        description=DESCRIPTIONS["52"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=0, third_body_perturbers=["sun"]),
        sim_settings=SimSettings(duration_days=2.5 / 24.0, dynamics_task_rate_s=1.0, integrator="rkf78"),
        spacecraft=[spacecraft],
    )


def _tube_inertia(mass_kg: float, length_m: float, radius_m: float, along: int = 0) -> list[float]:
    """[kg*m^2] A thin tube about its center of mass, along body axis ``along``, row by row."""
    across = mass_kg * (length_m ** 2 / 12.0 + radius_m ** 2 / 2.0)
    moments = [across] * 3
    moments[along] = mass_kg * radius_m ** 2
    return [round(moments[i], 4) if i == j else 0.0 for i in range(3) for j in range(3)]


def build_53_robotic_arm_catches_a_satellite() -> Scenario:
    # Multi-body simulation in one mission (decisions MB-1 to MB-39): a 330 kg
    # platform flies with +x up. A two-stage boom takes a camera out, an arm of
    # three hinges unfolds, a 150 kg satellite flies to its gripper from below
    # and is caught, moved and let go. All sizes and masses of the arm and the
    # boom are estimates.
    axes = (("x", [1.0, 0.0, 0.0]), ("y", [0.0, 1.0, 0.0]), ("z", [0.0, 0.0, 1.0]))
    # When the arm unfolds, takes the satellite closer and brings it back, and when it lets go [s]
    unfold_s, berth_s, back_s, release_s = 60.0, 960.0, 1380.0, 1740.0

    def wheels(params: dict) -> list:
        return [ActuatorConfig(kind="reaction_wheel", name=f"rw-{a}", params={"gsHat_B": axis, **params})
                for a, axis in axes]

    def hinge(name: str, on: str, x_m: float, length_m: float, mass_kg: float, start: float, out: float, berth: float):
        # The joints share one time for a move with the satellite, so it keeps its attitude on the way
        share = abs(berth - out) / 65.0  # [-] of the elbow's move
        return HingedSegmentConfig(
            name=name, attached_to=on, mass_kg=mass_kg, joint_position_b_m=[x_m, -0.4, 0.0],
            joint_axis_b=[0.0, 0.0, -1.0], center_of_mass_b_m=[round(x_m - 0.5 * length_m, 3), -0.4, 0.0],
            inertia_kg_m2=_tube_inertia(mass_kg, length_m, 0.05), initial_angle_deg=start,
            max_rate_deg_s=round(0.325 * share, 6), max_acceleration_deg_s2=round(0.013 * share, 6), drive_frequency_hz=0.3,  # [deg/s], [deg/s^2], [Hz]
            moves=[[unfold_s, out], [berth_s, berth], [back_s, out]])

    def stage(name: str, on: str, mass_kg: float) -> SlidingSegmentConfig:
        return SlidingSegmentConfig(
            name=name, attached_to=on, mass_kg=mass_kg, joint_axis_b=[-1.0, 0.0, 0.0],
            center_of_mass_b_m=[0.0, 0.678, 0.52], inertia_kg_m2=_tube_inertia(mass_kg, 0.95, 0.05),
            max_speed_m_s=0.01, max_acceleration_m_s2=0.0005, drive_frequency_hz=0.2,  # [m/s], [m/s^2], [Hz]
            moves=[[30.0, 0.8]], latch_frequency_hz=1.0)  # [s], [m], [Hz]

    platform_orbit, client_orbit = _starter_orbit(), _starter_orbit()
    platform_orbit.true_anomaly_deg = client_orbit.true_anomaly_deg = 290.0  # [deg] in sunlight to the end
    client_orbit.true_anomaly_deg -= round(math.degrees(12.0 / (_STARTER_SMA_KM * 1000.0)), 8)  # [deg] 12 m behind
    platform, client = _hill_frame_start(platform_orbit), _hill_frame_start(client_orbit)
    arms_kg = 9.0 + 7.0 + 4.0 + 3.0 + 3.5  # [kg] the segments below
    return Scenario(
        name="53 - Robotic arm: catch, move and release a satellite",
        description=DESCRIPTIONS["53"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        sim_settings=SimSettings(duration_days=2160.0 / 86400.0, dynamics_task_rate_s=0.1, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(
                name="servicer", orbit=platform_orbit, dry_mass_kg=330.0,
                inertia_kg_m2=_box_inertia(330.0 - arms_kg, _SMALLSAT_SIZE_M),
                sigma_bn_init=platform[0], omega_bn_b_init_rad_s=platform[1], fsw_mode="hillPoint",
                hinged_segments=[hinge("upper arm", "", -0.72, 1.0, 9.0, 90.0, 50.0, 75.0),
                                 hinge("forearm", "upper arm", -1.72, 1.0, 7.0, -165.0, -70.0, -135.0),
                                 hinge("gripper", "forearm", -2.72, 0.3, 4.0, 0.0, 20.0, 60.0)],
                sliding_segments=[stage("boom stage 1", "", 3.0), stage("boom stage 2", "boom stage 1", 3.5)],
                actuators=wheels({"rw_type": "Honeywell_HR12", "maxMomentum": 12.0}),  # [N*m*s]
            ),
            SpacecraftConfig(
                name="client", orbit=client_orbit, dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG, _MICROSAT_SIZE_M),
                sigma_bn_init=client[0], omega_bn_b_init_rad_s=client[1], fsw_mode="hillPoint",
                actuators=wheels(_MICROSAT_WHEEL),
            ),
        ],
        dockings=[DockingConfig(
            name="capture", spacecraft_1="servicer", spacecraft_2="client", port_1_segment="gripper",
            port_1_b_m=[-3.02, -0.4, 0.0], axis_1_b=[-1.0, 0.0, 0.0], port_2_b_m=[0.45, 0.0, 0.0], axis_2_b=[1.0, 0.0, 0.0],
            starts_docked=False, capture_distance_m=0.02, capture_angle_deg=1.0, release_at_s=release_s,
            frequency_hz=0.05, damping_ratio=0.05,  # [Hz] of the joined pair, assumed
            approach=ApproachConfig(start_s=420.0, standoff_m=2.0, transfer_speed_m_s=0.1, hold_s=60.0,
                                    closing_speed_m_s=0.02, frequency_hz=0.01, max_force_n=2.0))],
    )


def build_54_separation_and_solar_array_deployment() -> Scenario:
    # Deployment and separation (decisions MB-9 to MB-24): a 330 kg carrier
    # lets a 150 kg microsatellite go with a push; five minutes later its two
    # folded wings open on spring hinges and latch, and their cells make
    # power. A contact study beside the run shows a touch at the port.
    # The hinges are those of the 3D model's wings (model3d.kit, wing()):
    # panels of 0.72 x 0.56 m on a yoke of 0.10 m.
    release_s, open_s = 120.0, 420.0
    root_m, plane_m, panel_m, width_m = 0.535, 0.38, 0.56, 0.72  # [m] hinge line, cell plane, panel length and width
    fold_m = root_m + 0.10 + panel_m + 0.01  # [m] the line between the two panels

    def wing(side: float) -> list:
        name = "wing +z" if side > 0 else "wing -z"

        def panel(part: str, on: str, mass_kg: float, hinge: list, out_m: float, start: float) -> HingedSegmentConfig:
            moments = [mass_kg * (a * a + b * b) / 12.0 for a, b in ((panel_m, width_m), (panel_m, 0.0), (width_m, 0.0))]
            return HingedSegmentConfig(
                name=f"{name} {part}", attached_to=on, mass_kg=mass_kg, joint_position_b_m=hinge,
                joint_axis_b=[0.0, -side, 0.0], center_of_mass_b_m=[plane_m, 0.0, round(side * out_m, 4)],
                inertia_kg_m2=[round(moments[i], 4) if i == j else 0.0 for i in range(3) for j in range(3)],
                initial_angle_deg=start, moves=[[open_s, 0.0]], drive="spring", drive_frequency_hz=0.02,  # [Hz]
                latch_frequency_hz=0.4, latch_damping_ratio=0.01,  # [Hz], [-] assumed
                cell_area_m2=0.36, cell_normal_b=[1.0, 0.0, 0.0], cells_covered_until_move=True)  # [m^2]

        return [panel("root", "", 2.2, [plane_m, 0.0, side * root_m], root_m + 0.10 + 0.5 * panel_m, 90.0),
                panel("fold 1", f"{name} root", 1.8, [plane_m + 0.017, 0.0, round(side * fold_m, 4)],
                      fold_m + 0.01 + 0.5 * panel_m, -180.0)]

    orbit = _starter_orbit()
    orbit.true_anomaly_deg = 280.0  # [deg] in sunlight from the start
    sigma, omega = _hill_frame_start(orbit)
    wings = [*wing(1.0), *wing(-1.0)]
    return Scenario(
        name="54 - Separation and solar array deployment",
        description=DESCRIPTIONS["54"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=0, third_body_perturbers=["sun"]),
        sim_settings=SimSettings(duration_days=1800.0 / 86400.0, dynamics_task_rate_s=0.1, integrator="rkf78"),
        spacecraft=[
            SpacecraftConfig(name="carrier", orbit=orbit, dry_mass_kg=330.0, sigma_bn_init=sigma, omega_bn_b_init_rad_s=omega,
                             inertia_kg_m2=_box_inertia(330.0, _SMALLSAT_SIZE_M)),
            SpacecraftConfig(
                name="sat-1", orbit=orbit, dry_mass_kg=_MICROSAT_MASS_KG,
                inertia_kg_m2=_box_inertia(_MICROSAT_MASS_KG - sum(s.mass_kg for s in wings), _MICROSAT_SIZE_M),
                sigma_bn_init=sigma, omega_bn_b_init_rad_s=omega, fsw_mode="hillPoint", hinged_segments=wings,
                actuators=[ActuatorConfig(kind="reaction_wheel", name=f"rw-{a}", params={"gsHat_B": axis, **_MICROSAT_WHEEL})
                           for a, axis in (("x", [1.0, 0.0, 0.0]), ("y", [0.0, 1.0, 0.0]), ("z", [0.0, 0.0, 1.0]))],
                power=PowerConfig(panel_area_m2=0.2, panel_efficiency=0.28, panel_normal_b=[1.0, 0.0, 0.0],
                                  bus_idle_power_w=60.0, battery_capacity_wh=150.0, battery_initial_soc=0.9),  # [W], [W*h], [-]
            ),
        ],
        dockings=[DockingConfig(
            name="separation", spacecraft_1="carrier", spacecraft_2="sat-1", port_1_b_m=[0.64, 0.0, 0.0],
            axis_1_b=[1.0, 0.0, 0.0], port_2_b_m=[-0.4315, 0.0, 0.0], axis_2_b=[-1.0, 0.0, 0.0],
            release_at_s=release_s, separation_speed_m_s=0.05, frequency_hz=0.5, damping_ratio=0.02)],  # [Hz], [-] assumed
        contact_studies=[ContactStudyConfig(
            name="touch", docking="separation", distance_m=0.05, offset_m=[0.02, 0.0], closing_speed_m_s=0.03,
            tilt_deg=[0.0, 2.0, 0.0], parts_1=["carrier adapter"], parts_2=["separation ring"], latch=False,
            duration_s=20.0)],
    )


# Template 55's camera (decision PAY-6): the 300 mm telescope of the 3D model of 26, with a panchromatic line of
# 7 um pixels and four colour lines of 28 um pixels, four times as large as Pleiades has them (52 and 13 um). The
# focal length gives 1.5 m from this orbit. All other values are this example's own, not those of a product.
_T55_BANDS = (("panchromatic", 650.0, 340.0, 100.0, 0.7, 7.0, 12), ("blue", 490.0, 65.0, 128.0, 0.7, 28.0, 1),
              ("green", 560.0, 35.0, 128.0, 0.7, 28.0, 1), ("red", 665.0, 30.0, 108.0, 0.7, 28.0, 1),
              ("near infrared", 842.0, 115.0, 103.0, 0.4, 28.0, 1))  # name, [nm], [nm], radiance, [-], [um], stages


def build_55_earth_observation_payloads() -> Scenario:
    # The satellite of 26 held in the orbit frame from the start (hillPoint: +x up, +y along the flight), so its
    # camera on the -x face looks down with its lines across the flight. The payload changes nothing in the run.
    spacecraft = build_26_earth_observation_data_downlink().spacecraft[0]
    spacecraft.name = "imager"
    spacecraft.budgets = spacecraft.thermal = None  # 26 and 48 have them
    spacecraft.sigma_bn_init, spacecraft.omega_bn_b_init_rad_s = _hill_frame_start(spacecraft.orbit)
    spacecraft.rf_link = spacecraft.data_handling = None  # 26 has the data and its downlink
    camera = OpticalConfig(
        aperture_mm=300.0, focal_length_mm=2500.0, obscuration=0.35, transmission=0.7,  # [mm], [mm], [-], [-]
        pixel_pitch_um=7.0, pixels_across=8000, read_noise_e=30.0, full_well_e=1.0e5,  # [um], [-], [e-], [e-]
        bits=12, compression=4.0,
        bands=[OpticalBandConfig(*band) for band in _T55_BANDS])
    radar = RadarConfig(
        frequency_ghz=9.65, antenna_length_m=4.0, antenna_height_m=0.7, peak_power_w=2500.0, pulse_duty=0.15,  # [GHz],
        bandwidth_mhz=100.0, noise_figure_db=4.0, losses_db=3.0)  # [m], [m], [W], [-], [MHz], [dB], [dB]
    infrared = InfraredConfig(
        aperture_mm=120.0, focal_length_mm=240.0, detector_k=65.0, cold_load_w=0.5, compression=2.0,  # [mm], [mm], [K], [W]
        bands=[InfraredBandConfig("fire", 3.8, 0.4, 0.7), InfraredBandConfig("thermal 1", 10.9, 0.6),  # [um], [um], [-]
               InfraredBandConfig("thermal 2", 12.0, 1.0)])
    receiver = ReceiverConfig(density_per_mkm2=20.0, regions=[  # [deg], [deg], [km], [-]: made up for this example
        TrafficRegionConfig("North Sea", 55.0, 3.0, 500.0, 2000.0),
        TrafficRegionConfig("Gulf of Guinea", 2.0, 3.0, 600.0, 300.0),
        TrafficRegionConfig("South Atlantic", -30.0, -15.0, 800.0, 50.0)])
    watcher = SurveillanceConfig(
        aperture_mm=80.0, focal_length_mm=120.0, pixel_pitch_um=5.5, pixels_across=4096, pixels_along=4096,  # [mm], [mm], [um]
        center_nm=650.0, width_nm=400.0, quantum_efficiency=0.55, energy_part=0.4, exposure_s=0.1,  # [nm], [nm], [-], [-], [s]
        frame_time_s=10.0, read_noise_e=3.0, dark_current_e_s=1.0, full_well_e=2.0e4, compression=20.0,  # [s], [e-], [e-/s]
        target_size_m=1.0, target_range_km=1000.0, target_rate_arcsec_s=500.0, targets=[  # [m], [km], [arcsec/s]
            SpaceTargetConfig("upper stage", 4.0, 600.0, 97.6, 259.4, 15.0),  # [m], [km], [deg] x 3: made up for this example
            SpaceTargetConfig("old satellite", 1.5, 780.0, 98.5, 250.0, 20.0),
            SpaceTargetConfig("fragment", 0.1, 560.0, 97.6, 259.4, 8.0)])
    broadband = BroadbandConfig(rings=3, places=[  # [deg], [deg]
        UserPlaceConfig("Athens", 38.0, 23.7), UserPlaceConfig("Madrid", 40.4, -3.7), UserPlaceConfig("Berlin", 52.5, 13.4)])
    return Scenario(
        name="55 - Payloads of an Earth observation satellite",
        description=DESCRIPTIONS["55"],
        epoch_utc=_STARTER_EPOCH_UTC,
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=0.14, dynamics_task_rate_s=1.0, integrator="rkf78",
                                 record_interval_s=10.0),  # [day], [s], [s]
        space_weather=_real_space_weather(),
        spacecraft=[spacecraft],
        payloads=PayloadsConfig(items=[PayloadConfig(
            "camera", boresight_b=[-1.0, 0.0, 0.0], along_b=[0.0, 1.0, 0.0], power_w=60.0, standby_power_w=8.0,  # [W]
            duty_cycle=0.05, optical=camera), PayloadConfig(
            "radar", "radar", boresight_b=[-0.8660254, 0.0, -0.5], along_b=[0.0, 1.0, 0.0],  # 30 deg to the right
            off_nadir_deg=30.0, power_w=1200.0, standby_power_w=50.0, duty_cycle=0.02, radar=radar), PayloadConfig(
            "infrared", "infrared", boresight_b=[-1.0, 0.0, 0.0], along_b=[0.0, 1.0, 0.0], power_w=55.0,  # [W]
            standby_power_w=45.0, duty_cycle=0.5, infrared=infrared), PayloadConfig(  # [W], [-]
            "ships", "receiver", boresight_b=[-1.0, 0.0, 0.0], along_b=[0.0, 1.0, 0.0], power_w=6.0,  # [W]
            standby_power_w=1.0, duty_cycle=1.0, receiver=receiver), PayloadConfig(  # [W], [-]
            "profiler", "occultation", boresight_b=[-1.0, 0.0, 0.0], along_b=[0.0, 1.0, 0.0], power_w=25.0,  # [W]
            standby_power_w=5.0, duty_cycle=1.0, occultation=OccultationConfig()), PayloadConfig(  # [W], [-]
            "altimeter", "altimeter", boresight_b=[-1.0, 0.0, 0.0], along_b=[0.0, 1.0, 0.0], power_w=80.0,  # [W]
            standby_power_w=10.0, duty_cycle=1.0, altimeter=AltimeterConfig()), PayloadConfig(  # [W], [-]
            "watcher", "surveillance", boresight_b=[0.0, 1.0, 0.0], along_b=[-1.0, 0.0, 0.0], power_w=15.0,  # [W]
            standby_power_w=3.0, duty_cycle=0.2, surveillance=watcher), PayloadConfig(  # [W], [-]
            "broadband", "broadband", boresight_b=[-1.0, 0.0, 0.0], along_b=[0.0, 1.0, 0.0], power_w=250.0,  # [W]
            standby_power_w=50.0, duty_cycle=0.2, broadband=broadband)]),  # [W], [-]
    )


_T56_TRUE_ANOMALY_DEG = 0.0  # [deg] in sunlight for all of the run


def build_56_flight_software_modes_with_cfs() -> Scenario:
    # The satellite of 07 with a camera, in nadir pointing. Its cells are on +z, which hillPoint turns to the
    # orbit's normal, so the battery empties until the flight software turns the cells to the Sun. The two changes
    # come within 15 minutes, because a run with cFS takes as long as its simulated time.
    spacecraft = build_07_attitude_pointing_with_adcs_hardware().spacecraft[0]
    spacecraft.fsw_mode, spacecraft.fsw_params = "hillPoint", {}
    spacecraft.orbit.true_anomaly_deg = _T56_TRUE_ANOMALY_DEG
    spacecraft.sigma_bn_init, spacecraft.omega_bn_b_init_rad_s = _hill_frame_start(spacecraft.orbit)
    spacecraft.power.battery_initial_soc = 0.51  # [-]
    spacecraft.data_handling = DataHandlingConfig(
        storage_capacity_gbit=3.0, instruments=[InstrumentConfig("camera", data_rate_bps=1.0e6, power_w=40.0)])  # [Gbit],
    spacecraft.rf_link = RFLinkConfig(tx_power_w=5.0, frequency_hz=2.2e9, data_rate_bps=5.0e6,  # [W], [Hz], [bit/s]
                                      tx_antenna_gain_dbi=6.0, required_ebno_db=10.0)  # [dBi], [dB]
    spacecraft.flight_software = FlightSoftwareConfig(  # [bit/s], [W]
        modes=[FswModeConfig("charge", "sunSafePoint")],
        transitions=[ModeTransitionConfig("nominal", "charge", "battery_fraction", "below", 0.5, hold_s=5.0),  # [-], [s]
                     ModeTransitionConfig("charge", "nominal", "battery_fraction", "above", 0.52, hold_s=5.0)])
    spacecraft.cfs = CfsConfig(messages=[  # [s]
        CfsMessageConfig("modeManager_attGuidOutMsg", interval_s=0.2), CfsMessageConfig("mode1_sunSafePoint_attGuidanceOutMsg", sent=False)])
    return Scenario(
        name="56 - Flight software modes for NASA cFS",
        description=DESCRIPTIONS["56"],
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=900.0 / 86400.0, dynamics_task_rate_s=0.1, integrator="rkf78",
                                 record_interval_s=1.0),  # [day], [s], [s]
        space_weather=_real_space_weather(),
        ground_stations=[_station("tokyo-gs", 35.68, 139.77, 40.0, 10.0)],  # it has a pass in the 15 minutes
        spacecraft=[spacecraft],
    )


def build_57_rate_limited_turn_with_a_steering_law() -> Scenario:
    # The satellite of 07, which turns 110 deg to the Sun. A steering law keeps each axis below 0.3 deg/s: a star
    # tracker loses the stars in a faster turn. The standard controller would reach 1.8 deg/s.
    scenario = build_07_attitude_pointing_with_adcs_hardware()
    scenario.name, scenario.description = "57 - Rate-limited turn with a steering law", DESCRIPTIONS["57"]
    spacecraft = scenario.spacecraft[0]
    spacecraft.sigma_bn_init, spacecraft.omega_bn_b_init_rad_s = [-0.4, -0.4, 0.1], [0.0, 0.0, 0.0]  # [-], [rad/s]
    spacecraft.flight_software = FlightSoftwareConfig(chain=[
        FswModuleConfig("mrpSteering", {"omega_max": math.radians(0.3)}),  # [rad/s]
        FswModuleConfig("rateServoFullNonlinear")])
    return scenario


def build_58_flight_software_in_c() -> Scenario:
    # The satellite of 07 with torque rods, on an orbit along the day-night line: there its cells on +z see the Sun in
    # Sun and in Earth pointing. It tumbles after the separation. A normal run has the app's Hill pointing, the
    # reference of the pointing error; the program of the firmware project flies it in a SIL run. The rods' unloading
    # (magnetic momentum management) gives the program the rods' port.
    spacecraft = build_07_attitude_pointing_with_adcs_hardware().spacecraft[0]
    spacecraft.fsw_mode = "hillPoint"
    spacecraft.orbit.raan_deg = _template_raan_for_ltan_deg("2030-01-01T00:00:00", 18.0)  # [h]
    spacecraft.omega_bn_b_init_rad_s = [math.radians(rate) for rate in (1.5, -2.0, 1.0)]  # [rad/s]
    spacecraft.actuators += [ActuatorConfig(kind="magnetic_torque_rod", name=f"mtq-{name}",
                                            params={"gtHat_B": axis, "max_dipole_a_m2": _DETUMBLE_ROD_DIPOLE_A_M2})
                             for name, axis in (("x", [1.0, 0.0, 0.0]), ("y", [0.0, 1.0, 0.0]), ("z", [0.0, 0.0, 1.0]))]
    spacecraft.magnetic_momentum_management = MagneticMomentumManagementConfig(wheel_speed_biases_rad_s=[0.0] * 4)
    for sensor in spacecraft.sensors:
        if sensor.kind == "coarse_sun_sensor":  # simple cells, which see almost half the sky: three see the Sun
            sensor.params.update(fov_deg=170.0, noise_std=0.01)  # [deg], [-]
        elif sensor.kind == "imu":
            sensor.params["gyro_bias_rad_s"] = [2.0e-5, -1.5e-5, 1.0e-5]  # [rad/s] for the attitude filter to find
    project = FirmwareProject(
        id="sat-1-fsw", name="Flight software in C", spacecraft="sat-1", source=SourceConfig(folder="flight-software-c"),
        interface=InterfaceRef("attitude_fsw", 1))
    checks = SilSetup(
        "sat-1", requirement="Points at the Earth to 0.1 deg, also after the star tracker has failed",
        commands=[SilCommand(t, "set_mode", [2.0]) for t in (3600.0, 7200.0)],  # [s] to EARTH
        faults=[SilFault("dropped", "st_1_sensorOutMsg", 5400.0, 6300.0)],  # [s] no star tracker
        criteria=[CriterionConfig("max_abs", "pointing_error_deg", "<=", 0.1, unit="deg", window=window)
                  for window in ([4500.0, 5400.0], [8100.0, 9000.0])]
        + [CriterionConfig("max_abs", "wheel_speed_fraction", "<=", 0.5, unit="-")])
    return Scenario(
        name="58 - Your own flight software in C",
        description=DESCRIPTIONS["58"],
        epoch_utc="2030-01-01T00:00:00",
        simulation_mode="full_attitude",
        gravity=GravityConfig(central_body="earth", central_body_degree=10, third_body_perturbers=["sun", "moon"],
                              albedo=True),
        sim_settings=SimSettings(duration_days=0.105, dynamics_task_rate_s=1.0, integrator="rkf78"),  # [day], [s]
        space_weather=_real_space_weather(),
        spacecraft=[spacecraft],
        firmware=FirmwareConfig(projects=[project], sil=[checks]),
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _save(build_01_two_body_circular_orbit(), "01_two_body_circular_orbit.json")
    _save(build_02_elliptical_orbit_with_perturbations(), "02_elliptical_orbit_with_perturbations.json")
    _save(build_03_geo_station_keeping(), "03_geo_station_keeping.json")
    _save(build_04_walker_constellation(), "04_walker_constellation.json")
    _save(build_05_formation_flying_phasing(), "05_formation_flying_phasing.json")
    _save(build_06_attitude_pointing_basic(), "06_attitude_pointing_basic.json")
    _save(build_07_attitude_pointing_with_adcs_hardware(), "07_attitude_pointing_with_adcs_hardware.json")
    _save(build_08_mission_sequence_orbit_raise(), "08_mission_sequence_orbit_raise.json")
    _save(build_09_monte_carlo_dispersion_analysis(), "09_monte_carlo_dispersion_analysis.json")
    _save(build_10_gravity_gradient_torque(), "10_gravity_gradient_torque.json")
    _save(build_11_thruster_attitude_control(), "11_thruster_attitude_control.json")
    _save(build_12_reaction_wheel_momentum_dumping(), "12_reaction_wheel_momentum_dumping.json")
    _save(build_13_magnetic_torque_rod_momentum_management(),
          "13_magnetic_torque_rod_momentum_management.json")
    _save(build_14_css_sun_heading_estimation(), "14_css_sun_heading_estimation.json")
    _save(build_15_celestial_body_pointing(), "15_celestial_body_pointing.json")
    _save(build_16_lambert_transfer(), "16_lambert_transfer.json")
    _save(build_17_fuel_tank_depletion(), "17_fuel_tank_depletion.json")
    _save(build_18_leo_station_keeping(), "18_leo_station_keeping.json")
    _save(build_19_sun_pointing_comms_link(), "19_sun_pointing_comms_link.json")
    _save(build_20_thermal_simulation(), "20_thermal_simulation.json")
    _save(build_21_disturbance_torques(), "21_disturbance_torques.json")
    _save(build_22_starter_first_leo_satellite(), "22_starter_first_leo_satellite.json")
    _save(build_23_starter_complete_small_satellite(), "23_starter_complete_small_satellite.json")
    _save(build_24_formation_mean_element_control(), "24_formation_mean_element_control.json")
    _save(build_25_monte_carlo_orbit_and_drag_dispersions(), "25_monte_carlo_orbit_and_drag_dispersions.json")
    _save(build_26_earth_observation_data_downlink(), "26_earth_observation_data_downlink.json")
    _save(build_27_flexible_solar_arrays(), "27_flexible_solar_arrays.json")
    _save(build_28_octagonal_bus_3d_model(), "28_octagonal_bus_3d_model.json")
    _save(build_29_roe_formation_helix(), "29_roe_formation_helix.json")
    _save(build_30_mars_optical_navigation(), "30_mars_optical_navigation.json")
    _save(build_31_eros_landmark_navigation(), "31_eros_landmark_navigation.json")
    _save(build_32_smallsat_design_checks(), "32_smallsat_design_checks.json")
    _save(build_33_microsat_thermal(), "33_microsat_thermal.json")
    _save(build_34_microsat_flexible_thermal(), "34_microsat_flexible_thermal.json")
    _save(build_35_eo_operations_week(), "35_eo_operations_week.json")
    _save(build_36_constellation_operations(), "36_constellation_operations.json")
    _save(build_37_monte_carlo_requirements_and_sensitivity(), "37_monte_carlo_requirements_and_sensitivity.json")
    _save(build_38_budgets_equipment_power_mass_propellant(), "38_budgets_equipment_power_mass_propellant.json")
    _save(build_39_orbit_inputs_tle_and_state_vector(), "39_orbit_inputs_tle_and_state_vector.json")
    _save(build_40_continuous_low_thrust(), "40_continuous_low_thrust.json")
    _save(build_41_velocity_pointing_with_navigation_errors(), "41_velocity_pointing_with_navigation_errors.json")
    _save(build_42_tabular_atmosphere_and_lifetime(), "42_tabular_atmosphere_and_lifetime.json")
    _save(build_43_3d_model_cylinders_spheres_and_mesh(), "43_3d_model_cylinders_spheres_and_mesh.json")
    _save(build_44_monte_carlo_attitude_inertia_rate_srp_density(),
          "44_monte_carlo_attitude_inertia_rate_srp_density.json")
    _save(build_45_solar_activity_past_104_days(), "45_solar_activity_past_104_days.json")
    _save(build_46_mission_sequence_control_flow(), "46_mission_sequence_control_flow.json")
    _save(build_47_sensor_faults(), "47_sensor_faults.json")
    _save(build_48_eo_detailed_thermal(), "48_eo_detailed_thermal.json")
    _save(build_49_relay_crosslinks_and_doppler(), "49_relay_crosslinks_and_doppler.json")
    _save(build_50_sun_earth_l2_halo_orbit(), "50_sun_earth_l2_halo_orbit.json")
    _save(build_51_sun_tracking_solar_arrays(), "51_sun_tracking_solar_arrays.json")
    _save(build_52_microsat_detumble_after_separation(), "52_microsat_detumble_after_separation.json")
    _save(build_53_robotic_arm_catches_a_satellite(), "53_robotic_arm_catches_a_satellite.json")
    _save(build_54_separation_and_solar_array_deployment(), "54_separation_and_solar_array_deployment.json")
    _save(build_55_earth_observation_payloads(), "55_earth_observation_payloads.json")
    _save(build_56_flight_software_modes_with_cfs(), "56_flight_software_modes_with_cfs.json")
    _save(build_57_rate_limited_turn_with_a_steering_law(), "57_rate_limited_turn_with_a_steering_law.json")
    _save(build_58_flight_software_in_c(), "58_flight_software_in_c.json")


if __name__ == "__main__":
    main()
