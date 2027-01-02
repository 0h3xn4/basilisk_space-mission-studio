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

"""Runs longer than one Basilisk simulation can hold.

Basilisk keeps simulated time in integer nanoseconds and converts it to
seconds with ``nanoToSec()``, which returns NaN past 2**53 ns (~104.25
days; ``src/architecture/utilities/macroDefinitions.h``). A longer run is
therefore a chain of segments of at most :data:`SEGMENT_DAYS`, each a fresh
simulation starting where the last one ended:

* epoch moved on by the time already flown;
* each spacecraft's position and velocity (as a Cartesian state), attitude,
  body rate and wheel speeds;
* remaining propellant (station-keeping, GEO station-keeping, constant
  thrust, fuel tank) and battery charge;
* thermal-sensor and wheel-motor temperatures (from their last recorded
  value);
* the data in each instrument's memory partition (``data_handling``);
* each flexible solar array's deflection and its rate;
* the time flown, for the solar panels' degradation (``power.degradation``).

Results are stitched into one :class:`ResultSet` on one time axis;
cumulative delta-V series, and the generated, downlinked and lost data
counts, carry on from where the previous segment left off. Space weather is resolved once for the whole span, so a run past
the real data's last date is refused before the first segment.

A spacecraft that re-enters ends the run there (see
``SimulationService._execute_until``). Not carried, so restarted at each
boundary: controllers' internal
filters (the station-keeping altitude smoothing refills over one orbit,
the GEO drift fit over one day) and sensor noise sequences. Phasing
keeping (its state machine and schedule), mission sequences and Monte Carlo
batches are refused for segmented runs.
"""

from __future__ import annotations

import copy
import dataclasses
import logging
import math
from datetime import datetime, timedelta, UTC
from collections.abc import Callable

import numpy as np

from ..config import registry
from ..schema import firmware as firmware_schema
from ..schema.command import runs_sequence
from ..schema.epochs import parse_epoch_utc
from ..schema.scenario import (LIBRATION_REFERENCE_ATTRIBUTE, SMALL_BODY_CENTRAL_BODIES, SPACE_WEATHER_ATMOSPHERE_MODELS,
                               OrbitIC, Scenario, SimSettings, SpaceWeatherConfig, import_records, libration_reference,
                               preset_records)
from . import libration_series, time_system
from .findings import Finding
from .results import ResultSet, TimeSeries
from .seeds import derived_seed
from .service_errors import SimulationCancelled
from .value_consequences import value_mark_records

# What run_live gives on_progress with each part of a run (decision FAST-1). Reading the results so far costs the
# more the longer the run is, and with every part it was up to 95 % of a run's time.
PARTIALS_EVERY = "every"  # the results so far, with every part
PARTIALS_NONE = "none"  # always None: only the fraction is of use
#: One of the two above, or a function that gets a function which reads the results, and returns them or None.
Partials = str | Callable[[Callable[[], ResultSet]], ResultSet | None]

SEGMENT_DAYS = 90.0  # [day] safely under Basilisk's ~104.25-day nanoToSec() limit
_RAD_S_TO_RPM = 30.0 / math.pi


class LongRunError(Exception):
    """A scenario this module cannot split into segments."""


def needs_segments(scenario: Scenario) -> bool:
    """True when ``scenario`` is longer than one Basilisk run can hold."""
    return scenario.sim_settings.duration_days > SimSettings._MAX_SINGLE_RUN_DAYS


def segment_lengths_s(scenario: Scenario) -> list[float]:
    """Segment durations [s]: whole dynamics steps of at most SEGMENT_DAYS,
    the last one taking the remainder."""
    step_s = scenario.sim_settings.dynamics_task_rate_s
    full_s = math.floor(SEGMENT_DAYS * 86400.0 / step_s) * step_s  # [s]
    total_s = scenario.sim_settings.duration_days * 86400.0  # [s]
    lengths = []
    while total_s - sum(lengths) > 1e-6:
        lengths.append(min(full_s, total_s - sum(lengths)))
    return lengths


def check_segmentable(scenario: Scenario) -> None:
    """Raises :class:`LongRunError` for what cannot be split. Mission
    sequences and phasing keeping are also refused by
    ``Scenario.validate()``; checked again here for scenarios built in code."""
    if runs_sequence(scenario.mission_sequence):
        raise LongRunError("a mission sequence runs as one simulation, at most "
                           f"{SimSettings._MAX_SINGLE_RUN_DAYS:g} days -- shorten it, or remove the sequence")
    if any(sc.phasing_keeping is not None for sc in scenario.spacecraft):
        raise LongRunError(f"phasing keeping runs as one simulation, at most {SimSettings._MAX_SINGLE_RUN_DAYS:g} "
                           "days (its correction state and schedule are not carried between segments)")
    if any(sc.roe_formation is not None or sc.optical_navigation is not None for sc in scenario.spacecraft):
        raise LongRunError(f"ROE formations and optical navigation run as one simulation, at most "
                           f"{SimSettings._MAX_SINGLE_RUN_DAYS:g} days (their state is not carried between segments)")
    if any(override.kind == "message" for override in getattr(scenario, "overrides", ())):
        raise LongRunError(f"a message from a file runs as one simulation, at most "
                           f"{SimSettings._MAX_SINGLE_RUN_DAYS:g} days (its times count from the start of the run; "
                           "decision OV-9)")
    if scenario.gravity.central_body in SMALL_BODY_CENTRAL_BODIES:
        raise LongRunError(f"a run around a small body is one simulation, at most {SimSettings._MAX_SINGLE_RUN_DAYS:g} "
                           "days (longer, segmented runs are not verified around small bodies)")


def _parse_epoch(epoch_utc: str) -> datetime:
    epoch = parse_epoch_utc(epoch_utc)
    if epoch.tzinfo is not None:
        epoch = epoch.astimezone(UTC).replace(tzinfo=None)
    return epoch


def _whole_span_space_weather(scenario: Scenario):
    """One resolved file for the whole run (only matters with drag on an
    NRLMSISE atmosphere), handed to every segment as a local file: the
    whole span is checked against the data's dates up front. Returns the
    segments' config, the resolver's warnings (what the data is) and the
    resolution itself, with the real data files it was built from (None
    when nothing was resolved)."""
    sw_config = scenario.space_weather
    if sw_config.atmosphere_model not in SPACE_WEATHER_ATMOSPHERE_MODELS or not any(sc.enable_drag for sc in scenario.spacecraft):
        return sw_config, [], None
    from . import spaceweather

    start = _parse_epoch(scenario.epoch_utc)
    end = start + timedelta(days=scenario.sim_settings.duration_days)
    resolved = spaceweather.resolve_for(sw_config, start, end, scenario=scenario)
    return SpaceWeatherConfig(source="local_file", local_file_path=str(resolved.path), cache_dir=sw_config.cache_dir,
                              atmosphere_model=sw_config.atmosphere_model), \
        list(resolved.warnings), resolved


def _carry_state(segment: Scenario, service, result: ResultSet) -> dict[str, float]:
    """Moves each spacecraft in ``segment`` (in place) to where ``service``
    ended. Returns each delta-V series' final value, to offset the next
    segment's."""
    for sc in segment.spacecraft:
        handle = service.spacecraft_handles[sc.name]
        state = handle.sc_object.scStateOutMsg.read()
        if sc.libration_station_keeping is not None:  # it holds the first segment's orbit (decision LP-21)
            setattr(sc, LIBRATION_REFERENCE_ATTRIBUTE, libration_reference(sc))
        sc.orbit = OrbitIC(type="cartesian", position_km=[v / 1e3 for v in state.r_BN_N],
                           velocity_km_s=[v / 1e3 for v in state.v_BN_N])
        sc.sigma_bn_init = [float(v) for v in state.sigma_BN]
        sc.omega_bn_b_init_rad_s = [float(v) for v in state.omega_BN_B]
        if handle.rw_speed_out_msg is not None:
            speeds = handle.rw_speed_out_msg.read().wheelSpeeds  # [rad/s]
            wheels = [a for a in sc.actuators if a.kind == "reaction_wheel"]
            for index, wheel in enumerate(wheels):
                wheel.params["Omega"] = float(speeds[index]) * _RAD_S_TO_RPM  # [RPM]
        _carry_propellant(sc, handle)
        if handle.battery_module is not None and sc.power is not None:
            stored_j = float(handle.battery_module.batPowerOutMsg.read().storageLevel)  # [J]
            sc.power.battery_initial_soc = min(1.0, max(0.0, stored_j / (sc.power.battery_capacity_wh * 3600.0)))
        if handle.solar_arrays is not None:
            for array, effector in zip(sc.solar_arrays, handle.solar_arrays.bodies):
                _carry_array_state(array, effector)
        if handle.data_handling is not None:
            from .data_handling import BITS_PER_GBIT, stored_bits_by_instrument

            stored = stored_bits_by_instrument(handle.data_handling.storage, handle.data_handling.instrument_names)
            for instrument in sc.data_handling.instruments:
                instrument.initial_data_gbit = stored[instrument.name] / BITS_PER_GBIT  # [Gbit]
        for sensor in sc.sensors:
            series = result.series.get(f"{sc.name}.sensor.{sensor.name}")
            if sensor.kind == "thermal" and series is not None and len(series.data):
                sensor.params["initial_temp_c"] = float(series.data[-1, 0])  # [C]
        for actuator in sc.actuators:
            series = result.series.get(f"{sc.name}.actuator.{actuator.name}.motor_temperature")
            if series is not None and len(series.data):
                actuator.params["motor_thermal_initial_temp_c"] = float(series.data[-1, 0])  # [C]
    return {name: float(ts.data[-1, 0]) for name, ts in result.series.items()
            if _is_cumulative(name) and len(ts.data)}


def _carry_propellant(sc, handle) -> None:
    """The propellant each controller and the fuel tank of ``sc`` hold at
    the end of a segment, as the next segment's."""
    if handle.station_keeping_controller is not None:
        sc.station_keeping.propellant_kg = float(handle.station_keeping_controller.propellant)
    if handle.geo_station_keeping_controller is not None:
        sc.geo_station_keeping.propellant_kg = float(handle.geo_station_keeping_controller.propellant)
    if handle.libration_station_keeping_controller is not None:
        sc.libration_station_keeping.propellant_kg = float(handle.libration_station_keeping_controller.propellant)
    if handle.constant_thrust_controller is not None:
        sc.constant_thrust.propellant_kg = float(handle.constant_thrust_controller.propellant)
    if handle.fuel_tank_effector is not None:
        sc.fuel_tank.propellant_mass_kg = float(handle.fuel_tank_effector.fuelTankOutMsg.read().fuelMass)


def _carry_array_state(array, effector) -> None:
    """One solar array's hinge deflection and rate, and its drive angle
    when it has a drive (engine.array_drive), at the end of a segment as
    the next segment's initial values."""
    tip = tip_rate = 0.0  # [rad], [rad/s] a two-axis drive's tip (SAD-9): the flexing is counted from it
    if hasattr(effector, "spinningBodyOutMsgs"):  # an array with a drive: a spinning body
        state = effector.spinningBodyOutMsgs[1].read()
        drive = float(effector.spinningBodyOutMsgs[0].read().theta)  # [rad]
        array.drive_initial_angle_deg = math.degrees(math.remainder(drive, 2.0 * math.pi))  # [deg]
        if array.drive == "sun_tracking_two_axis" and effector.spinningBodyRefInMsgs[1].isLinked():
            reference = effector.spinningBodyRefInMsgs[1]()
            tip, tip_rate = float(reference.theta), float(reference.thetaDot)
            array.drive_initial_elevation_deg = math.degrees(tip)  # [deg]
    else:
        state = effector.hingedRigidBodyOutMsg.read()
    array.initial_deflection_deg = math.degrees(float(state.theta) - tip)  # [deg]
    array.initial_rate_deg_s = math.degrees(float(state.thetaDot) - tip_rate)  # [deg/s]


_CUMULATIVE_SUFFIXES = (".delta_v", ".data_generated", ".data_downlinked", ".data_lost", ".data_volume")


def _is_cumulative(name: str) -> bool:
    """A series that counts up from 0 in each segment and must continue
    from the previous segment's total."""
    return name.endswith(_CUMULATIVE_SUFFIXES)


def _append(merged: ResultSet | None, part: ResultSet, offset_s: float,
            dv_offsets: dict[str, float]) -> ResultSet:
    """``part`` shifted by ``offset_s`` [s] and appended to ``merged``.
    A sample at a segment's t = 0 repeats the previous segment's last one
    and is dropped."""
    if merged is None:
        # Each segment builds the same modules: the first one's pipeline is the run's (pipeline.json).
        merged = ResultSet(scenario_name=part.scenario_name, provenance=part.provenance, pipeline=part.pipeline)
    for warning in part.warnings:
        if warning not in merged.warnings:
            merged.warnings.append(warning)
    if part.decisions:  # a debug run's: one session keeps every segment's, in mission time (TR-R5-17)
        merged.decisions = list(part.decisions)
    for name, ts in part.series.items():
        time_s = ts.time_s + offset_s
        data = ts.data + dv_offsets.get(name, 0.0) if _is_cumulative(name) else ts.data
        previous = merged.series.get(name)
        if previous is None:
            merged.series[name] = TimeSeries(name, time_s, ts.columns, data, units=ts.units)
            continue
        if len(time_s) and len(previous.time_s) and abs(time_s[0] - previous.time_s[-1]) < 1e-6:
            time_s, data = time_s[1:], data[1:]
        merged.series[name] = TimeSeries(name, np.concatenate([previous.time_s, time_s]), ts.columns,
                                         np.concatenate([previous.data, data]), units=ts.units)
    return merged


def _seed_segment(scenario: Scenario, segment: Scenario, index: int) -> None:
    """Each segment is a new simulation: its random generators would start
    again from the same seeds. Segment 0 runs with the scenario's seed,
    each later one with a seed derived from it and the segment number
    (engine.seeds), so sensor noise does not repeat itself. A navigation
    error with its own seed gets that seed plus the segment number, as
    before; one without draws from the segment's seed like every model."""
    segment.sim_settings.seed = (scenario.sim_settings.seed if index == 0 else
                                 derived_seed(scenario.sim_settings.seed, f"segment {index}") % 2 ** 31)
    for original, copied in zip(scenario.spacecraft, segment.spacecraft):
        if original.navigation_error is not None:
            seed = original.navigation_error.seed
            copied.navigation_error.seed = None if seed is None else (seed + index) % 2 ** 32


def run_segmented(scenario: Scenario, on_progress: Callable[[ResultSet | None, float], None] | None = None,
                  should_cancel: Callable[[], bool] | None = None, model_base_dir: str | None = None,
                  live_feed=None, debug=None, *, ground_link=None, partials: Partials = PARTIALS_EVERY, service_class) -> ResultSet:
    """Runs ``scenario`` as a chain of segments (see this module's
    docstring). ``on_progress(partial, fraction)``, ``should_cancel`` and ``partials``
    behave as for :meth:`SimulationService.run_live`, over the whole run;
    ``model_base_dir`` and ``live_feed`` (``engine.live_view``: each
    segment's probe adds the segment's start to its times) and ``debug``
    (``engine.run_control``: one debug session across the segments, slice
    TR-R5-04) as for :class:`SimulationService`, and so is ``ground_link``
    (one connection for the whole run). ``service_class`` is the
    class that runs each segment, ``engine.service.SimulationService``: the
    service hands itself in, so this module does not import it (audit
    CQ-04)."""

    check_segmentable(scenario)
    lengths = segment_lengths_s(scenario)
    total_s = sum(lengths)  # [s]
    epoch = _parse_epoch(scenario.epoch_utc)
    segment = copy.deepcopy(scenario)
    # A segment's orbit becomes the carried Cartesian state: the marks are the
    # whole run's, recorded from the scenario as given (_whole_run_provenance).
    segment.value_marks = []
    segment.space_weather, weather_warnings, weather = _whole_span_space_weather(scenario)
    provenances = []
    merged: ResultSet | None = None
    dv_offsets: dict[str, float] = {}
    offset_s = 0.0  # [s]
    for index, length_s in enumerate(lengths):
        # The simulation counts TDB seconds (engine.time_system): the next
        # segment starts at the UTC of ET(epoch) + offset, not epoch + offset.
        segment.epoch_utc = time_system.elapsed_to_utc(epoch, [offset_s])[0].isoformat()
        segment.sim_settings.duration_days = length_s / 86400.0  # [day]
        firmware_schema.cut_to_duration(segment)
        _seed_segment(scenario, segment, index)
        service = service_class(segment, model_base_dir=model_base_dir)
        service.mission_elapsed_offset_s = offset_s  # the solar panels' time in orbit (power.degradation)
        if live_feed is not None:
            live_feed.offset_s = offset_s
            service.live_feed = live_feed
        service.debug = debug
        service.ground_link = ground_link
        if on_progress is None and should_cancel is None:
            part = service.run()
        else:
            done_before = offset_s

            def progress(partial, fraction, done_before=done_before, length_s=length_s):
                if on_progress is not None and partial is None:
                    on_progress(None, (done_before + fraction * length_s) / total_s)
                elif on_progress is not None:
                    so_far = _shallow(merged) if merged is not None else None
                    on_progress(_append(so_far, partial, done_before, dv_offsets),
                                (done_before + fraction * length_s) / total_s)

            # Spread ~60 progress callbacks over the WHOLE run, not 60 per segment.
            live_step_s = max(segment.sim_settings.dynamics_task_rate_s, total_s / 60.0)
            try:
                service.partials = partials
                part = service.run_live(progress, live_step_s=live_step_s, should_cancel=should_cancel)
            except SimulationCancelled as exc:
                raise SimulationCancelled(_append(merged, exc.partial_result, offset_s, dv_offsets)) from None
        provenances.append(part.provenance)
        merged = _append(merged, part, offset_s, dv_offsets)
        if service.reentry is not None:
            name, t_s = service.reentry
            merged.warnings = [w for w in merged.warnings if not w.startswith(f"{name} re-entered")]
            reentry_km = registry.value("dynamics.reentry_altitude_km", scenario)  # [km] engine.service's criterion
            merged.warnings.append(Finding(f"{name} re-entered: below {reentry_km:g} km at "
                                           f"t = {(offset_s + t_s) / 86400.0:.2f} days -- the run stopped there",
                                           "run.reentry_stopped", limit=f"{reentry_km:g} km"))
            break
        if index < len(lengths) - 1:
            finals = _carry_state(segment, service, part)
            dv_offsets = {name: dv_offsets.get(name, 0.0) + value for name, value in finals.items()}
        offset_s += length_s
    for warning in weather_warnings:
        if warning not in merged.warnings:
            merged.warnings.insert(0, warning)
    merged.provenance = _whole_run_provenance(scenario, provenances, weather)
    _whole_run_disturbance_findings(scenario, merged)
    # Only the first segment starts on the libration-point orbit (the later ones on its carried Cartesian
    # state): the rotating-frame series are made again over the whole run (engine.libration_series).
    if merged is not None:
        libration_series.add_series(merged, scenario)
        if any(link.forward_from for link in scenario.links):  # a relay's store carries over (decision XL-8)
            from . import links

            links.forward_again(merged, scenario)
    return merged


#: The model analyses' findings each segment makes on its own part of the run.
_SEGMENT_SIZING_RULES = ("design.wheel_capacity", "design.dipole_capacity")


def _whole_run_disturbance_findings(scenario: Scenario, merged: ResultSet) -> None:
    """Each segment sized the wheels and magnetorquers on its own part of
    the run (analyses.run_analyses); the whole run's disturbance budget
    replaces those findings."""
    asking = [sc for sc in scenario.spacecraft
              if sc.model_analyses is not None and sc.model_analyses.disturbance_torques]
    if not asking:
        return
    from ..analyses.disturbances import disturbance_budget

    merged.warnings = [w for w in merged.warnings if getattr(w, "rule_id", None) not in _SEGMENT_SIZING_RULES]
    for sc in asking:
        try:
            budget = disturbance_budget(merged, sc)
        except Exception as exc:  # noqa: BLE001 -- the run's results stand; the analysis says it failed
            logging.getLogger(__name__).debug("disturbance budget of %s failed", sc.name, exc_info=True)
            merged.warnings.append(Finding(f"{sc.name}: model analyses not made ({type(exc).__name__}: {exc})",
                                           "check.not_run"))
            continue
        if budget is not None:
            merged.warnings.extend(budget.findings())


def _whole_run_provenance(scenario: Scenario, provenances: list, weather):
    """The provenance of the whole run, from its segments' (audit 3.3: it
    was segment 0's alone): the hash of the scenario as given, not of
    segment 0's modified copy; every segment's seeds, later segments' as
    "<model> (segment N)"; and the real space-weather files the run used
    (observations, and the MSFC prediction when it reached past them), with
    the whole-span file built from them as ``space_weather_resolved``."""
    first = provenances[0] if provenances else None
    if first is None:
        return None
    from .. import dependencies, output_provenance

    seeds = dict(first.rng_seeds)
    for index, provenance in enumerate(provenances[1:], start=1):
        if provenance is not None:
            seeds.update({f"{model} (segment {index})": seed for model, seed in provenance.rng_seeds.items()})
    data_files = dict(first.data_files)
    if weather is not None and "space_weather" in data_files:
        data_files["space_weather_resolved"] = data_files["space_weather"]
        data_files["space_weather"] = dependencies.file_record(weather.data_file)
        if weather.forecast_file is not None:
            data_files["space_weather_forecast"] = dependencies.file_record(weather.forecast_file)
    # The marks of the scenario as given: a segment's copy has its own length (Phase 5b).
    last = provenances[-1] if provenances[-1] is not None else first
    return dataclasses.replace(first, scenario_sha256=output_provenance.scenario_sha256(scenario),
                               rng_seeds=seeds, data_files=data_files, value_marks=value_mark_records(scenario),
                               presets=preset_records(scenario), imports=import_records(scenario),
                               debug_edits=list(last.debug_edits),  # one debug session keeps every segment's
                               ground_commands=list(last.ground_commands))  # and so does the ground link


def _shallow(result: ResultSet) -> ResultSet:
    """A copy whose series dict can be extended without touching ``result``."""
    copied = ResultSet(scenario_name=result.scenario_name, provenance=result.provenance,
                       warnings=list(result.warnings), pipeline=result.pipeline, decisions=list(result.decisions))
    copied.series = dict(result.series)
    return copied
