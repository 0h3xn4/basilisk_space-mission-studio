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

"""The result-series names a scenario will produce, worked out before a run.

Basilisk-free. Used by the mission sequence editor's Report command, which
used to ask the user to type series names from memory (and a wrong name
fails the run), and by the Results tab's one-click suggestions
(:func:`featured_series`). :func:`expected_series_names` mirrors
``engine.service.SimulationService._extract_results`` and the build-time
conditions that decide which recorders exist -- keep the two in sync. A
Basilisk test (``tests/test_series_names.py``) compares this prediction
with a real run's series for every bundled template.
"""

from __future__ import annotations

import re


from ..schema import docking as docking_schema
from ..schema import flight_software
from ..schema.command import finite_burn_spacecraft, is_finite_burn
from ..schema.scenario import SMALL_BODY_CENTRAL_BODIES, Scenario
from . import arms, attitude_modes, cmg, detumble, earth_radiation_pressure, facet_shadowing, libration_series, link_budget, slosh, target_pointing
from .power_modes import follows_budget

_ELEMENTS = ("semi_major_axis", "eccentricity", "inclination", "raan", "arg_periapsis", "true_anomaly")


def _array_drive_series(name: str, array) -> list[str]:
    """A solar array's drive series (schema 11, engine.array_drive): its
    angle with a drive, its Sun angle when it tracks the Sun, and its tip
    with two axes (SAD-9)."""
    names = [f"{name}.solar_array.{array.name}.drive_angle"] if array.has_drive else []
    if array.drive in ("sun_tracking", "sun_tracking_two_axis"):
        names.append(f"{name}.solar_array.{array.name}.sun_angle")
    if array.drive == "sun_tracking_two_axis":
        names.append(f"{name}.solar_array.{array.name}.drive_elevation")
    return names


def _solar_array_series(sc) -> list[str]:
    """Each flexible solar array's deflection, its power with a power
    model, and its drive's series (:func:`_array_drive_series`)."""
    names = []
    for array in sc.solar_arrays:
        prefix = f"{sc.name}.solar_array.{array.name}"
        names += [f"{prefix}.deflection", f"{prefix}.deflection_rate"]
        if array.generates_power and sc.power is not None:
            names.append(f"{prefix}.power")
        names += _array_drive_series(sc.name, array)
    return names


# A sensor kind's series, after "<sc>.sensor.<name>" ("" is that name itself).
_SENSOR_SERIES = {"imu": (".accel", ".gyro"), "accelerometer": (".accel",),
                  "gnss_receiver": (".position", ".velocity", ".valid"),  # engine.sensor_models
                  "fine_sun_sensor": ("", ".valid"), "star_tracker": ("",), "coarse_sun_sensor": ("",),
                  "magnetometer": ("",), "thermal": ("",)}


def _sensor_series(name: str, sensor, albedo: bool) -> list[str]:
    """A sensor's series; a coarse sun sensor's albedo with the albedo on
    (validation requires the Sun then)."""
    series = f"{name}.sensor.{sensor.name}"
    names = [series + suffix for suffix in _SENSOR_SERIES.get(sensor.kind, ())]
    if sensor.kind == "coarse_sun_sensor" and albedo:
        names.append(f"{series}.albedo")
    return names


def _schema_18_series(name: str, sc) -> list[str]:
    """The series of a ``spinStabilised`` or ``momentumBias`` controller,
    a momentum-bias spacecraft's torque rods and control moment gyros
    (schema 19)."""
    names = attitude_modes.series_names(name, sc.fsw_mode)
    if sc.fsw_mode == "momentumBias" and any(a.kind == "magnetic_torque_rod" for a in sc.actuators):
        names.append(f"{name}.mtb_dipole_commanded")
    if any(a.kind == cmg.KIND for a in sc.actuators):
        names += [f"{name}.{suffix}" for suffix in cmg.SERIES_SUFFIXES]
    return names


def _power_series(name: str, sc) -> list[str]:
    if sc.power is None:
        return []
    names = [f"{name}.battery_charge", f"{name}.battery_net_power"]
    if follows_budget(sc):
        names += [f"{name}.power.bus_load", f"{name}.power.mode"]
    return names


def _rod_series(name: str, sc) -> list[str]:
    """The torque rods' commanded dipoles of a spacecraft with wheels and
    magnetic momentum management or a detumble, and the detumble's series."""
    names = []
    if sc.magnetic_momentum_management is not None or sc.detumble is not None:
        names.append(f"{name}.mtb_dipole_commanded")
    if sc.detumble is not None:
        names += detumble.series_names(name)
    return names


def _spacecraft_series(scenario: Scenario, sc) -> list[str]:
    name = sc.name
    names = [f"{name}.position_N", f"{name}.velocity_N"]
    names += [f"{name}.orbit_elements.{element}" for element in _ELEMENTS]
    gravity = scenario.gravity
    if gravity.central_body == "earth" and gravity.central_body_degree >= 2:
        names += [f"{name}.orbit_elements_mean.{element}" for element in _ELEMENTS]
    if gravity.central_body in SMALL_BODY_CENTRAL_BODIES:  # engine.service._add_small_body_results
        names += [f"{name}.position_P", f"{name}.small_body.distance"]

    if sc.fsw_mode is not None:
        names += [f"{name}.attitude_sigma_BN", f"{name}.body_rate_omega_BN_B", f"{name}.sun_heading_body",
                  f"{name}.control_torque", *target_pointing.series_names(sc)]
        if sc.fsw_mode == "sunSafePoint" and sc.fsw_params.get("use_css_estimation"):
            names.append(f"{name}.sun_heading_body_estimated")
        wheels = [a for a in sc.actuators if a.kind == "reaction_wheel"]
        thrusters = [a for a in sc.actuators if a.kind == "thruster"]
        names += _schema_18_series(name, sc)
        if wheels:
            names.append(f"{name}.rw_speeds")
            names += [f"{name}.actuator.{wheel.name}.motor_temperature" for wheel in wheels
                      if "motor_thermal_initial_temp_c" in wheel.params]
            if sc.momentum_dumping is not None:
                names.append(f"{name}.thruster_on_time")
                if sc.fuel_tank is not None:
                    names.append(f"{name}.fuel_mass_remaining")
            names += _rod_series(name, sc)
        elif thrusters:
            names.append(f"{name}.thruster_on_time")
            if sc.fuel_tank is not None:
                names.append(f"{name}.fuel_mass_remaining")
    elif sc.comms_pointing is not None:
        names += [f"{name}.attitude_sigma_BN", f"{name}.body_rate_omega_BN_B", f"{name}.sun_heading_body",
                  f"{name}.control_torque"]
    elif scenario.simulation_mode == "full_attitude":
        # Uncontrolled: attitude comes straight from the spacecraft state.
        names += [f"{name}.attitude_sigma_BN", f"{name}.body_rate_omega_BN_B"]

    if (sc.fsw_mode is not None or sc.comms_pointing is not None) and sc.navigation_error is not None \
            and sc.navigation_error.any_error:
        names += [f"{name}.navigation_error.{part}" for part in ("attitude", "rate", "sun_heading", "position",
                                                                 "velocity", "believed_attitude_sigma_BN",
                                                                 "believed_sun_heading_body")]
        if sc.navigation_error.blinded_drift_deg_h > 0.0:  # engine.blinded_navigation
            names += [f"{name}.navigation_error.all_trackers_blinded", f"{name}.navigation_error.blinding_drift"]

    for sensor in sc.sensors:
        names += _sensor_series(name, sensor, gravity.albedo)

    analyses = sc.model_analyses
    if analyses is not None and analyses.disturbance_torques:  # engine.disturbance_recorder (model analyses)
        from .disturbance_recorder import series_names as disturbance_series

        names += disturbance_series(name)
    if analyses is not None:
        from ..analyses.run_analyses import expected_names as analysis_series

        names += analysis_series(scenario, sc)

    tracked = {gravity.central_body, *gravity.third_body_perturbers}
    if "sun" in tracked and gravity.central_body != "sun":  # engine.service records every eclipse then
        names.append(f"{name}.eclipse.illumination_factor")
    names += _power_series(name, sc)
    if sc.station_keeping is not None:
        names += [f"{name}.station_keeping.{part}"
                  for part in ("altitude", "burn_on", "propellant_remaining", "delta_v")]
    if sc.geo_station_keeping is not None:
        names += [f"{name}.geo_station_keeping.{part}"
                  for part in ("longitude", "inclination", "burn_on", "propellant_remaining", "delta_v",
                               "east_west.delta_v", "north_south.delta_v")]
    if sc.libration_station_keeping is not None:
        names += [f"{name}.libration_station_keeping.{part}" for part in ("burn_on", "propellant_remaining", "delta_v")]
    if sc.phasing_keeping is not None:
        names += [f"{name}.phasing_keeping.{part}"
                  for part in ("separation_error", "state", "delta_v", "relative_semi_major_axis")]
        if sc.phasing_keeping.control_law != "drift_orbit":  # engine.formation_control
            names.append(f"{name}.phasing_keeping.force")
    if sc.roe_formation is not None:  # engine.roe_formation.result_series
        names += [f"{name}.roe_formation.{part}"
                  for part in ("roe", "roe_error", "state", "delta_v", "min_rn_separation", "target_index")]
        if sc.roe_formation.control_law == "impulsive" and sc.roe_formation.differential_drag:
            names.append(f"{name}.roe_formation.drag_da_rate")
        if sc.roe_formation.control_law == "continuous":
            names.append(f"{name}.roe_formation.force")
    if sc.optical_navigation is not None:  # engine.optical_navigation.result_series
        names += [f"{name}.optical_navigation.{part}"
                  for part in ("position_error", "velocity_error", "position_3sigma", "velocity_3sigma",
                               "measurement", "measurement_error", "measurement_state", "range", "phase_angle")]
    if sc.landmark_navigation is not None:  # engine.landmark_navigation.result_series
        names += [f"{name}.landmark_navigation.{part}"
                  for part in ("position_error", "velocity_error", "position_3sigma", "velocity_3sigma",
                               "landmarks_seen", "residual_rms")]
    if sc.constant_thrust is not None:
        names += [f"{name}.constant_thrust.propellant_remaining", f"{name}.constant_thrust.delta_v"]
    if sc.comms_pointing is not None:
        names += [f"{name}.comms_pointing.active_mode", f"{name}.comms_pointing.pointing_error_deg"]
    names += flight_software.series_names(name, sc.flight_software)  # further pointing modes (engine.mode_manager)
    names += _solar_array_series(sc)
    names += slosh.series_names(name, sc)  # propellant slosh (engine.slosh)
    names += arms.series_names(name, sc)  # arms and booms (engine.arms)
    names += facet_shadowing.series_names(name, sc)  # the shaded facets (engine.facet_shadowing)
    names += earth_radiation_pressure.series_names(name, sc)  # albedo and infrared (engine.earth_radiation_pressure)
    if sc.data_handling is not None:
        names += [f"{name}.data_handling.{part}"
                  for part in ("stored", "downlink_rate", "data_generated", "data_downlinked", "data_lost")]
    names += libration_series.spacecraft_series_names(sc)  # a libration-point orbit's (engine.libration_series)
    return names


def expected_series_names(scenario: Scenario) -> list[str]:
    """Every series name a run of ``scenario`` produces, sorted.

    Never raises on a half-edited scenario: a spacecraft whose settings
    can't be read is skipped rather than failing the whole list.
    """
    names: list[str] = []
    for sc in scenario.spacecraft:
        try:
            names += _spacecraft_series(scenario, sc)
        except (AttributeError, TypeError):
            continue
    for station in scenario.ground_stations:
        for sc in scenario.spacecraft:
            prefix = f"{station.name}.access_to_{sc.name}"
            names += [f"{prefix}.{part}" for part in ("has_access", "slant_range", "elevation", "azimuth")]
            if sc.rf_link is not None:
                names.append(f"{prefix}.link_margin_db")
                if link_budget.needs_link_gate(sc):
                    names += [f"{prefix}.antenna_off_boresight", f"{prefix}.link_closed"]
    for name in burning_spacecraft(scenario.mission_sequence):
        names += [f"{name}.impulsive_burn.{leaf}" for leaf in ("delta_v_N", "position_at_burn_N",
                                                               "velocity_before_burn_N")]
    for name in finite_burn_spacecraft(scenario.mission_sequence):  # engine.finite_burn_controller
        names += [f"{name}.finite_burn.{leaf}" for leaf in ("burn_on", "thrust", "delta_v", "propellant_used",
                                                            "gravity_loss")]
    names += _model_analyses_series(scenario)
    names += _link_series(scenario)
    names += [name for docking in getattr(scenario, "dockings", None) or []  # engine.docking
              for name in docking_schema.series_names(docking)]
    return sorted(dict.fromkeys(names))


def _link_series(scenario: Scenario) -> list[str]:
    """What engine.links adds for the scenario's links (schema 12), and the
    station positions and ephemerides it records for them."""
    from ..schema import links as links_schema
    from . import links

    found = getattr(scenario, "links", None) or []
    names = [name for link in found for name in links_schema.series_names(link)]
    names += [f"{name}.station.position_N" for name in links.needed_stations(scenario)]
    names += [f"ephemeris.{body}.position_N" for body in links.needed_bodies(scenario)]
    return names


def burning_spacecraft(commands, propagated: bool = False) -> list[str]:
    """The spacecraft of the Mission Sequence's enabled ``maneuver`` and
    ``lambert_transfer`` commands that come after a ``propagate``: the run
    records their burns (engine.service.record_impulsive_burn; a burn
    before the record starts is not kept)."""
    found = _walk_burns(commands, propagated)[0]
    return list(dict.fromkeys(found))


def _walk_burns(commands, propagated: bool) -> tuple[list[str], bool]:
    found: list[str] = []
    for command in commands or ():
        if not getattr(command, "enabled", True):
            continue
        if command.kind == "propagate":
            propagated = True
        elif command.kind in ("maneuver", "lambert_transfer") and propagated and not is_finite_burn(command):
            name = (command.params or {}).get("spacecraft")
            if name:
                found.append(str(name))
        inner, propagated = _walk_burns(getattr(command, "children", ()), propagated)
        found += inner
    return found, propagated


def _model_analyses_series(scenario: Scenario) -> list[str]:
    """What engine.service records for the model analyses when a spacecraft
    asks for one: the tracked bodies' positions, the stations' and the
    brightness's observer sites'."""
    from ..schema.scenario import MODEL_RUN_ANALYSES

    asking = [sc for sc in scenario.spacecraft if sc.model_analyses is not None
              and any(getattr(sc.model_analyses, name) for name in MODEL_RUN_ANALYSES)]
    thermal = (any(sc.thermal is not None for sc in scenario.spacecraft)
               or getattr(scenario, "operations", None) is not None)  # the operations planner too (O-04)
    if not asking and not thermal:
        return []
    gravity = scenario.gravity
    tracked = {gravity.central_body, *gravity.third_body_perturbers}
    names = [f"ephemeris.{body}.position_N" for body in dict.fromkeys((gravity.central_body, "sun", "moon"))
             if body in tracked]
    if thermal:  # the thermal analysis's central-body orientation (decision T-16)
        names.append(f"ephemeris.{gravity.central_body}.dcm_PN")
    if not asking:
        return names
    stations = [gs.name for gs in scenario.ground_stations]
    sites = [site.name for sc in asking if sc.model_analyses.brightness for site in sc.model_analyses.observers]
    return names + [f"{name}.station.position_N" for name in dict.fromkeys(stations + sites)]


_SERIES_TOKEN = re.compile(r"(?<![\w.-])[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+")
_SIBLING_TOKEN = re.compile(r"(?<![\w.-])\.([A-Za-z_][A-Za-z0-9_-]*)")


def featured_series(scenario: Scenario) -> list[str]:
    """The series a scenario's description points the user at, in order:
    every name in its "What to look at" section that a run will actually
    produce. Shorthand siblings resolve against the name before them
    ("sat-1.orbit_elements_mean.arg_periapsis and .raan"). Names a run
    won't produce (a typo, a renamed spacecraft) are skipped, so this only
    ever offers series that exist."""
    description = getattr(scenario, "description", "") or ""
    section = _what_to_look_at(description)
    if not section:
        return []
    known = set(expected_series_names(scenario))
    found: list[str] = []
    spaced = [name for name in known if " " in name]  # a segment or a docking can have a name of several words
    for line in section:
        tokens = sorted([(line.index(name), name, False) for name in spaced if name in line]
                        + [(m.start(), m.group(0), False) for m in _SERIES_TOKEN.finditer(line)]
                        + [(m.start(), m.group(1), True) for m in _SIBLING_TOKEN.finditer(line)])
        previous = None
        for _start, token, sibling in tokens:
            name = f"{previous.rsplit('.', 1)[0]}.{token}" if sibling and previous else token
            if name in known:
                if name not in found:
                    found.append(name)
                previous = name
    return found


def _field(item, key: str):
    """``item``'s ``key``: a dict's entry or an object's attribute (None if missing)."""
    return item.get(key) if isinstance(item, dict) else getattr(item, key, None)


def device_column_labels(scenario: Scenario | dict) -> dict[str, dict[str, str]]:
    """The names of the devices a series' columns stand for, for the
    window's legends and readout only (SRelD K-46):
    ``{"sat-1.rw_speeds": {"wheel_0": "rw-1", ...}}``. ``engine.service``
    records a spacecraft's wheel speeds in the listed order of its
    ``reaction_wheel`` actuators, as ``wheel_0``, ``wheel_1`` ...; the
    series and the exported files keep those columns. ``scenario`` is a
    :class:`Scenario` or its ``to_dict()`` (a kept run's). A half-edited
    scenario never raises: what cannot be read is left out."""
    labels: dict[str, dict[str, str]] = {}
    for sc in _field(scenario, "spacecraft") or []:
        wheels = [_field(a, "name") for a in _field(sc, "actuators") or [] if _field(a, "kind") == "reaction_wheel"]
        named = {f"wheel_{index}": str(wheel) for index, wheel in enumerate(wheels) if wheel}
        if named and _field(sc, "name"):
            labels[f"{_field(sc, 'name')}.rw_speeds"] = named
        gyros = [_field(a, "name") for a in _field(sc, "actuators") or [] if _field(a, "kind") == "control_moment_gyro"]
        named = {f"cmg_{index}": str(gyro) for index, gyro in enumerate(gyros) if gyro}
        if named and _field(sc, "name"):
            for suffix in ("cmg_gimbal_angles", "cmg_gimbal_rates", "cmg_wheel_speeds"):
                labels[f"{_field(sc, 'name')}.{suffix}"] = named
    return labels


def _what_to_look_at(description: str) -> list[str]:
    """Lines of the "What to look at..." section, up to the next heading."""
    lines = description.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("What to look at"):
            body = []
            for following in lines[i + 1:]:
                if following.strip() and not following.startswith("- ") and following.rstrip().endswith(":"):
                    break  # the next heading ("Try changing:", "Why:", ...)
                body.append(following)
            return body
    return []
