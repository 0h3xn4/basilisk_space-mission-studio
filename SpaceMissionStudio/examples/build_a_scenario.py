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

"""Build a scenario in Python, check it, and save it -- no Basilisk needed.

Everything the GUI's Scenario Editor edits is a plain dataclass in
``spacemissionstudio.schema.scenario``: a ``Scenario`` holds the
environment (gravity, space weather, run settings), its spacecraft (each
with an orbit, mass properties and optional hardware) and its ground
stations. ``Scenario.validate()`` gives the same plain-language errors as
the editor's validation line, and ``save()`` writes the JSON file that
File > Open reads.

Run it from the SpaceMissionStudio folder::

    python3 examples/build_a_scenario.py my_first_mission.json

then open ``my_first_mission.json`` in the GUI, or run it with
``spacemissionstudio run my_first_mission.json --out-dir out``.

``--hardware`` builds the satellite from the 150 kg microsatellite preset
instead (``engine.spacecraft_templates``): a star tracker, a gyro, six sun
sensors and a magnetometer with datasheet values, four reaction wheels,
torque rods, a solar array and a battery, flown in Sun-safe pointing: the
shape of template 23.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from spacemissionstudio.engine.orbit_design import raan_for_ltan_deg, sun_synchronous_inclination_deg
from spacemissionstudio.engine.scenario_explainer import explain
from spacemissionstudio.engine.spacecraft_templates import SPACECRAFT_TEMPLATES
from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.model3d.stock import sun_safe_model
from spacemissionstudio.schema.scenario import (
    GravityConfig,
    GroundStationConfig,
    OrbitIC,
    Scenario,
    ScenarioValidationError,
    SimSettings,
    SpacecraftConfig,
)

EARTH_RADIUS_KM = 6378.0  # [km] the round figure the bundled templates use
EPOCH_UTC = "2030-01-01T08:30:00"


def build_scenario(altitude_km: float = 550.0, duration_days: float = 1.0, hardware: bool = False) -> Scenario:
    """One 150 kg satellite in a Sun-synchronous orbit (10:30 local time of
    the ascending node) at ``altitude_km`` [km], with drag, solar pressure
    and a ground station in Berlin: the shape of template 22. With
    ``hardware``, the satellite is the microsatellite preset with all its
    hardware, flown in full attitude: the shape of template 23."""
    semi_major_axis_km = EARTH_RADIUS_KM + altitude_km  # [km]
    orbit = OrbitIC(
            type="classical_elements",
            semi_major_axis_km=semi_major_axis_km,
            eccentricity=0.0,
            # Sun-synchronous: the inclination at which Earth's oblateness
            # turns the orbit plane once a year, in step with the Sun.
            inclination_deg=sun_synchronous_inclination_deg(semi_major_axis_km),
            raan_deg=raan_for_ltan_deg(EPOCH_UTC, ltan_hour=10.5),
            arg_periapsis_deg=0.0,
            true_anomaly_deg=0.0,
    )
    if hardware:
        return _scenario(_preset_satellite(orbit), duration_days, full_attitude=True)
    satellite = SpacecraftConfig(
        name="my-sat",
        orbit=orbit,
        dry_mass_kg=150.0,  # [kg]
        inertia_kg_m2=[20.5, 0.0, 0.0, 0.0, 20.5, 0.0, 0.0, 0.0, 16.0],  # [kg*m^2] a 0.8 x 0.8 x 1.0 m box
        enable_drag=True,
        drag_coeff=3.0,  # [-] ESA AD10's value for operations
        drag_area_m2=0.8,  # [m^2]
        enable_srp=True,
        srp_coeff=1.3,  # [-]
        srp_area_m2=1.5,  # [m^2]
    )
    # Its 3D model: the bus, two wings of cells facing +z, sensors and
    # antennas. Applied, it gives the centre of mass and the inertia (and,
    # in a full-attitude run, the drag and solar-pressure plates).
    satellite.model = sun_safe_model((0.8, 0.8, 1.0), 150.0, 1.0,  # [m], [kg], [m^2] of cells
                                     inertia_kg_m2=satellite.inertia_kg_m2, drag_coeff=3.0)  # [-]
    model3d.apply(satellite, model3d.derive(satellite.model), orbit_only=True)
    return _scenario(satellite, duration_days, full_attitude=False)


def _preset_satellite(orbit: OrbitIC) -> SpacecraftConfig:
    """The "Microsatellite (150 kg)" preset, as **New from template...**
    gives it, on ``orbit``: its 3D model, sensors with datasheet values, four
    wheels unloaded by torque rods, navigation errors, power, Sun-safe
    pointing."""
    preset = next(t for t in SPACECRAFT_TEMPLATES if t.name == "Microsatellite (150 kg)")
    satellite = preset.build()
    satellite.name = "my-sat"
    satellite.orbit = orbit
    return satellite


def _scenario(satellite: SpacecraftConfig, duration_days: float, full_attitude: bool) -> Scenario:
    berlin = GroundStationConfig(name="berlin-gs", latitude_deg=52.52, longitude_deg=13.405,  # [deg]
                                 altitude_m=34.0, min_elevation_deg=10.0)  # [m], [deg]
    return Scenario(
        name="My first mission",
        description="Built with examples/build_a_scenario.py.",
        epoch_utc=EPOCH_UTC,
        # "orbit_only": trajectories only; "full_attitude" adds pointing and hardware.
        simulation_mode="full_attitude" if full_attitude else "orbit_only",
        # Degree-80 gravity: with solar pressure on, the gravity terms left
        # out must be smaller than it (ECSS-E-ST-10-04C 4.2.1b), as in
        # templates 22 and 23. Albedo: Earth's reflected light on the sun
        # sensors, when there are any.
        gravity=GravityConfig(central_body="earth", central_body_degree=80, third_body_perturbers=["sun", "moon"],
                              albedo=full_attitude),
        # [day]; [s] a 1 s step for attitude, 30 s for the orbit alone
        sim_settings=SimSettings(duration_days=duration_days, dynamics_task_rate_s=1.0 if full_attitude else 30.0),
        spacecraft=[satellite],
        ground_stations=[berlin],
        # space_weather keeps its default: the real solar and geomagnetic
        # data shipped with the app, driving the NRLMSISE-00 atmosphere.
    )


def describe(scenario: Scenario) -> list:
    """The summary of ``scenario`` that Scenario > Overview shows, as lines of text."""
    explanation = explain(scenario)
    lines = [explanation.headline]
    lines += [f"  {tile.label}: {tile.value}" for tile in explanation.stat_tiles]
    for section in explanation.sections:
        badges = ", ".join(badge.label for badge in section.badges)
        lines.append(f"  {section.title}: {badges}" if badges else f"  {section.title}")
        lines += [f"    {note}" for note in section.notes]
    return lines


def main(argv=None) -> Path:
    parser = argparse.ArgumentParser(description="Build, check and save a scenario (no Basilisk needed).")
    parser.add_argument("output", type=Path, nargs="?", default=Path("my_first_mission.json"),
                        help="where to write the scenario (default: my_first_mission.json)")
    parser.add_argument("--altitude-km", type=float, default=550.0, help="orbit altitude [km]")
    parser.add_argument("--days", type=float, default=1.0, help="how long to simulate [day]")
    parser.add_argument("--hardware", action="store_true",
                        help="the 150 kg microsatellite preset with all its hardware, in full attitude")
    args = parser.parse_args(argv)

    scenario = build_scenario(args.altitude_km, args.days, args.hardware)
    try:
        scenario.validate()
    except ScenarioValidationError as exc:  # e.g. --days 0
        parser.error(str(exc))
    scenario.save(args.output)
    print("\n".join(describe(scenario)))
    print(f"Saved {args.output}")
    return args.output


if __name__ == "__main__":
    main()
