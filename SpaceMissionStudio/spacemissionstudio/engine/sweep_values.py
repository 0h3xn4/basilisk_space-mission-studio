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
"""Write a sweep point's values into a copy of the scenario (UXR-S4,
decision PS-1): one function per value of ``schema.sweep.SWEEPABLE_VALUES``.

:func:`point_scenario` copies the scenario, writes each value and checks
the copy with the scenario's own validation, so a value the scenario
cannot take (an altitude below the surface, more propellant than the
tank holds) refuses that point with the validation's reason. The density
scale is not a scenario field: it is returned as a setting of the run's
service (``engine.density_scale``), as a Monte Carlo case sets it.
"""

from __future__ import annotations

import copy
from datetime import UTC, timedelta

from .. import constants
from ..schema.epochs import parse_epoch_utc
from ..schema.sweep import SWEEPABLE_VALUES, labelled_commands


class SweepValueError(ValueError):
    """A value that cannot be written into this scenario."""


def _spacecraft(scenario, name: str):
    for sc in scenario.spacecraft:
        if sc.name == name:
            return sc
    raise SweepValueError(f"no spacecraft {name!r}")


def _altitude(scenario, sc, value: float) -> None:
    body = scenario.gravity.central_body
    radius_km = constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM.get(body)  # [km]
    if radius_km is None:
        raise SweepValueError(f"the altitude needs the central body's radius, which is not known for {body}: "
                              "sweep orbit.semi_major_axis_km instead")
    sc.orbit.semi_major_axis_km = radius_km + value  # [km]


def _anomaly(sc, value: float) -> None:
    if sc.orbit.anomaly_type == "mean":
        sc.orbit.mean_anomaly_deg = value  # [deg]
    else:
        sc.orbit.true_anomaly_deg = value  # [deg]


def _orbit_field(name: str):
    return lambda scenario, sc, value: setattr(sc.orbit, name, value)


def _spacecraft_field(name: str):
    return lambda scenario, sc, value: setattr(sc, name, value)


def _section_field(section: str, name: str):
    return lambda scenario, sc, value: setattr(getattr(sc, section), name, value)


_SPACECRAFT_WRITERS = {
    "orbit.altitude_km": _altitude,
    "orbit.semi_major_axis_km": _orbit_field("semi_major_axis_km"),
    "orbit.eccentricity": _orbit_field("eccentricity"),
    "orbit.inclination_deg": _orbit_field("inclination_deg"),
    "orbit.raan_deg": _orbit_field("raan_deg"),
    "orbit.arg_periapsis_deg": _orbit_field("arg_periapsis_deg"),
    "orbit.anomaly_deg": lambda scenario, sc, value: _anomaly(sc, value),
    "spacecraft.dry_mass_kg": _spacecraft_field("dry_mass_kg"),
    "spacecraft.propellant_kg": _section_field("fuel_tank", "propellant_mass_kg"),
    "spacecraft.drag_coeff": _spacecraft_field("drag_coeff"),
    "spacecraft.drag_area_m2": _spacecraft_field("drag_area_m2"),
    "spacecraft.srp_coeff": _spacecraft_field("srp_coeff"),
    "spacecraft.srp_area_m2": _spacecraft_field("srp_area_m2"),
    "power.battery_capacity_wh": _section_field("power", "battery_capacity_wh"),
    "power.panel_area_m2": _section_field("power", "panel_area_m2"),
    "rf_link.tx_power_w": _section_field("rf_link", "tx_power_w"),
    "rf_link.tx_antenna_gain_dbi": _section_field("rf_link", "tx_antenna_gain_dbi"),
}


def _delta_v_component(index: int):
    def write(command, value: float) -> None:
        delta_v = [float(v) for v in command.params.get("delta_v_m_s", [0.0, 0.0, 0.0])]  # [m/s]
        delta_v[index] = value
        command.params["delta_v_m_s"] = delta_v
    return write


_COMMAND_WRITERS = {
    "maneuver.delta_v_x_m_s": _delta_v_component(0),
    "maneuver.delta_v_y_m_s": _delta_v_component(1),
    "maneuver.delta_v_z_m_s": _delta_v_component(2),
    "maneuver.burn_time_s": lambda command, value: command.params.__setitem__("burn_time_s", value),
    "lambert_transfer.time_of_flight_s": lambda command, value: command.params.__setitem__("time_of_flight_s", value),
    "propagate.duration_days": lambda command, value: command.params.__setitem__("duration_days", value),
}


def _shift_epoch(scenario, days: float) -> None:
    start = parse_epoch_utc(scenario.epoch_utc)
    if start.tzinfo is not None:
        start = start.astimezone(UTC).replace(tzinfo=None)
    shifted = start + timedelta(days=days)
    scenario.epoch_utc = shifted.isoformat(timespec="microseconds" if shifted.microsecond else "seconds")


_RUN_WRITERS = {
    "run.epoch_shift_days": _shift_epoch,
    "run.duration_days": lambda scenario, value: setattr(scenario.sim_settings, "duration_days", value),
    "run.dynamics_step_s": lambda scenario, value: setattr(scenario.sim_settings, "dynamics_task_rate_s", value),
}

#: The values that are a setting of the run's service, not of the scenario.
SERVICE_VALUES = {"environment.density_scale": "density_scale"}

# Every sweepable value has exactly one writer (tests/test_sweep.py).
WRITTEN = frozenset(_SPACECRAFT_WRITERS) | frozenset(_COMMAND_WRITERS) | frozenset(_RUN_WRITERS) \
    | frozenset(SERVICE_VALUES) | frozenset({"ground_station.min_elevation_deg"})


def write(scenario, value: str, target: str | None, number: float, settings: dict) -> None:
    """Write ``number`` as ``value`` of ``target`` into ``scenario`` (in
    place), or into ``settings`` for a service value."""
    spec = SWEEPABLE_VALUES[value]
    if value in SERVICE_VALUES:
        settings[SERVICE_VALUES[value]] = number
    elif spec.scope == "spacecraft":
        _SPACECRAFT_WRITERS[value](scenario, _spacecraft(scenario, target or ""), number)
    elif spec.scope == "ground_station":
        for station in scenario.ground_stations:
            if station.name == target:
                station.min_elevation_deg = number  # [deg]
                break
        else:
            raise SweepValueError(f"no ground station {target!r}")
    elif spec.scope == "command":
        command = labelled_commands(scenario.mission_sequence).get(target)
        if command is None:
            raise SweepValueError(f"no mission sequence command labelled {target!r}")
        _COMMAND_WRITERS[value](command, number)
    else:
        _RUN_WRITERS[value](scenario, number)


def _read_altitude(scenario, sc) -> float:
    radius_km = constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM.get(scenario.gravity.central_body)  # [km]
    if radius_km is None:
        raise SweepValueError(f"the altitude needs the central body's radius, which is not known for "
                              f"{scenario.gravity.central_body}")
    return float(sc.orbit.semi_major_axis_km) - radius_km  # [km]


def _read_anomaly(sc) -> float:
    if sc.orbit.anomaly_type == "mean":
        return float(sc.orbit.mean_anomaly_deg)  # [deg]
    return float(sc.orbit.true_anomaly_deg)  # [deg]


_SPACECRAFT_READERS = {
    "orbit.altitude_km": _read_altitude,
    "orbit.anomaly_deg": lambda scenario, sc: _read_anomaly(sc),
    "spacecraft.propellant_kg": lambda scenario, sc: float(sc.fuel_tank.propellant_mass_kg),
}


def read(scenario, value: str, target: str | None) -> float:
    """The value ``value`` of ``target`` has in ``scenario`` now, in the
    value's unit: where a solve starts (``engine.solve``, UXR-S6). The
    epoch shift is 0 (the scenario's own epoch); the density scale is 1."""
    spec = SWEEPABLE_VALUES[value]
    group, name = value.split(".", 1)
    if value in SERVICE_VALUES:
        return 1.0
    if spec.scope == "spacecraft":
        sc = _spacecraft(scenario, target or "")
        if value in _SPACECRAFT_READERS:
            return _SPACECRAFT_READERS[value](scenario, sc)
        owner = {"orbit": sc.orbit, "spacecraft": sc, "power": sc.power, "rf_link": sc.rf_link}[group]
        return float(getattr(owner, name))
    if spec.scope == "ground_station":
        for station in scenario.ground_stations:
            if station.name == target:
                return float(station.min_elevation_deg)  # [deg]
        raise SweepValueError(f"no ground station {target!r}")
    if spec.scope == "command":
        command = labelled_commands(scenario.mission_sequence).get(target)
        if command is None:
            raise SweepValueError(f"no mission sequence command labelled {target!r}")
        if name.startswith("delta_v_"):
            return float(command.params.get("delta_v_m_s", [0.0, 0.0, 0.0])["xyz".index(name[len("delta_v_")])])
        return float(command.params[name])
    return {"run.epoch_shift_days": 0.0, "run.duration_days": float(scenario.sim_settings.duration_days),
            "run.dynamics_step_s": float(scenario.sim_settings.dynamics_task_rate_s)}[value]


def point_scenario(scenario, assignments) -> tuple:
    """(the scenario with ``assignments`` written in, validated; the
    service settings) for ``assignments``, a list of
    (``SweepVariableConfig``, value). The copy has no sweep section: it is
    one point, an ordinary run. Raises ``ScenarioValidationError`` or
    :class:`SweepValueError` when the scenario cannot take the values, or
    when an initial orbit then cannot be flown (below the surface, inside
    the body, escaping: the findings ``validate`` fails with)."""
    point = copy.deepcopy(scenario)
    point.sweep = None
    settings: dict = {}
    for variable, number in assignments:
        write(point, variable.value, variable.target, float(number), settings)
    point.validate()
    from .scenario_checks import unflyable_orbits  # numpy and the config registry: only when a point is built

    unflyable = unflyable_orbits(point)
    if unflyable:
        raise SweepValueError("; ".join(str(finding) for finding in unflyable))
    return point, settings
