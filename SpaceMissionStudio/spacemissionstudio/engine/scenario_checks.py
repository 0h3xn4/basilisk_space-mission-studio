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

"""Quick, Basilisk-free checks of a scenario BEFORE it runs.

* :func:`predict_passes` -- ground-station passes from each spacecraft's
  initial orbit, so a scenario whose stations are never in view says so up
  front. Real user report behind it: template 19 "never" had contact; its
  Sun-synchronous orbit only crossed Berlin's latitude ~8 h into the run.
* :func:`scenario_warnings` -- short warnings for setups that can't do
  what they're configured for (no pass in the run, no sun sensor on the
  Sun-pointing face, a station-keeping deadband with no drag to trip it).

The orbit model is a Keplerian orbit plus J2's secular drift (only when
the gravity model includes J2, matching what the simulation will model);
stations sit on the WGS-84 ellipsoid, with the elevation measured from its
normal (ECSS-E-ST-10-09C 5.4.6a); Earth rotates per the IAU_EARTH model
SPICE uses (pck00010). The rules are parameters, ``checks.<name>``
(:func:`rule`; ``docs/models/pre-run-checks.md``).
Maneuvers, drag and higher-order gravity are ignored, so predictions are
for the orbit as configured -- typically within a minute over a few hours
in LEO. Everything here must stay fast (the Explain tab calls it on every
edit) and must never raise for a half-edited scenario: unsupported cases
(a non-Earth central body, TLE orbits) return ``None``/no warning.
"""

from __future__ import annotations

import logging
import math
import os
from dataclasses import dataclass
from datetime import timedelta, UTC
from pathlib import Path

import numpy as np

from .. import constants
from ..config import registry
from ..durations import duration_text
from ..schema.arms import all_segments
from ..schema.command import is_finite_burn, runs_sequence
from ..schema.epochs import parse_epoch_utc
from ..schema.scenario import SPACE_WEATHER_ATMOSPHERE_MODELS, usable_cpu_count, usable_thread_count
from . import environment_models, geodesy, small_bodies, time_system, tle
from .findings import Finding

# Earth: the one set (spacemissionstudio.constants), the simulation's own. Until 2026-10-30
# these were GGM03S's GM (3.986004415e14, mislabelled as Basilisk's) and a J2 cut to 1.0826e-3.
_MU_M3_S2 = constants.EARTH_GM_M3_S2  # [m^3/s^2]
_R_EARTH_M = constants.EARTH_EQUATORIAL_RADIUS_M  # [m] equatorial radius, as engine.service gives groundLocation
_J2 = constants.EARTH_J2  # [-]
# The checks' rules are named parameters, checks.<name> (config.parameters,
# docs/models/pre-run-checks.md): the pass prediction's sample spacing,
# horizon and look-ahead, and each warning's threshold.


def rule(name: str, scenario=None):
    """The pre-run checks' rule ``checks.<name>`` in effect for ``scenario``."""
    return registry.value(f"checks.{name}", scenario)


def _horizon_s(scenario) -> float:
    """[s] how far passes are counted: longer runs keep their check cheap."""
    return rule("pass_horizon_days", scenario) * 86400.0


def _lookahead_s(scenario) -> float:
    """[s] how far past the run to look for "first pass in ..."."""
    return rule("pass_lookahead_days", scenario) * 86400.0


@dataclass
class GroundPass:
    station: str
    spacecraft: str
    start_s: float  # [s] since the scenario epoch
    end_s: float  # [s]
    peak_elevation_deg: float  # [deg]


def _initial_elements(orbit, epoch_utc: str | None = None):
    """(a [m], e, i, raan, argp, mean anomaly) [rad] -- or None if the
    orbit type isn't supported here. A TLE needs ``epoch_utc``."""
    kind = getattr(orbit, "type", None)
    if kind == "tle":
        if epoch_utc is None:
            return None
        state = tle.state_at(orbit.tle_line1, orbit.tle_line2, epoch_utc)
        return _rv_to_elements(state.r_m, state.v_m_s)
    if kind == "classical_elements":
        a = orbit.semi_major_axis_km * 1e3
        e = orbit.eccentricity or 0.0
        if orbit.anomaly_type == "mean":
            mean_anomaly = math.radians(orbit.mean_anomaly_deg or 0.0)
        else:
            nu = math.radians(orbit.true_anomaly_deg or 0.0)
            ecc_anomaly = 2.0 * math.atan(math.sqrt((1 - e) / (1 + e)) * math.tan(nu / 2.0))
            mean_anomaly = ecc_anomaly - e * math.sin(ecc_anomaly)
        return (a, e, math.radians(orbit.inclination_deg), math.radians(orbit.raan_deg),
                math.radians(orbit.arg_periapsis_deg), mean_anomaly)
    if kind == "cartesian":
        r = np.array(orbit.position_km, dtype=float) * 1e3
        v = np.array(orbit.velocity_km_s, dtype=float) * 1e3
        return _rv_to_elements(r, v)
    return None


def _rv_to_elements(r, v):
    h = np.cross(r, v)
    node = np.cross([0.0, 0.0, 1.0], h)
    rn, vn = np.linalg.norm(r), np.linalg.norm(v)
    e_vec = ((vn ** 2 - _MU_M3_S2 / rn) * r - np.dot(r, v) * v) / _MU_M3_S2
    e = float(np.linalg.norm(e_vec))
    a = 1.0 / (2.0 / rn - vn ** 2 / _MU_M3_S2)
    if e >= 1.0 or a <= 0.0:
        return None
    i = math.acos(max(-1.0, min(1.0, h[2] / np.linalg.norm(h))))
    raan = math.atan2(node[1], node[0]) if np.linalg.norm(node) > 1e-9 else 0.0
    # Argument of latitude u and true anomaly nu; argp = u - nu (works for
    # circular and equatorial orbits, where the separate angles are arbitrary).
    node_hat = np.array([math.cos(raan), math.sin(raan), 0.0])
    u = math.atan2(np.dot(np.cross(node_hat, r), h) / np.linalg.norm(h), np.dot(node_hat, r))
    if e > 1e-9:
        nu = math.atan2(np.dot(np.cross(e_vec, r), h) / np.linalg.norm(h), np.dot(e_vec, r))
    else:
        nu = u
    ecc_anomaly = 2.0 * math.atan(math.sqrt((1 - e) / (1 + e)) * math.tan(nu / 2.0))
    return a, e, i, raan, u - nu, ecc_anomaly - e * math.sin(ecc_anomaly)


def _positions(elements, t, with_j2: bool):
    """Inertial positions [m] at times ``t`` [s], shape (len(t), 3)."""
    a, e, i, raan0, argp0, m0 = elements
    n = math.sqrt(_MU_M3_S2 / a ** 3)  # [rad/s]
    raan_dot = argp_dot = m_dot_extra = 0.0
    if with_j2:
        k = 1.5 * _J2 * (_R_EARTH_M / (a * (1 - e ** 2))) ** 2 * n
        raan_dot = -k * math.cos(i)
        argp_dot = k * (2.0 - 2.5 * math.sin(i) ** 2)
        m_dot_extra = k * math.sqrt(1 - e ** 2) * (1.0 - 1.5 * math.sin(i) ** 2)
    raan = raan0 + raan_dot * t
    argp = argp0 + argp_dot * t
    mean_anomaly = m0 + (n + m_dot_extra) * t
    ecc_anomaly = mean_anomaly.copy() if e < 0.8 else np.full_like(mean_anomaly, math.pi)
    for _ in range(12):  # Newton on Kepler's equation
        ecc_anomaly -= (ecc_anomaly - e * np.sin(ecc_anomaly) - mean_anomaly) / (1 - e * np.cos(ecc_anomaly))
    nu = 2.0 * np.arctan2(math.sqrt(1 + e) * np.sin(ecc_anomaly / 2), math.sqrt(1 - e) * np.cos(ecc_anomaly / 2))
    radius = a * (1 - e * np.cos(ecc_anomaly))
    u = argp + nu
    cos_i, sin_i = math.cos(i), math.sin(i)
    return radius[:, None] * np.stack([
        np.cos(raan) * np.cos(u) - np.sin(raan) * np.sin(u) * cos_i,
        np.sin(raan) * np.cos(u) + np.cos(raan) * np.sin(u) * cos_i,
        np.sin(u) * sin_i,
    ], 1)


def _earth_rotation_angle(epoch_utc: str, t):
    """Angle [rad] of Earth's prime meridian from the inertial x axis
    (IAU_EARTH: the equator's node sits at alpha0 + 90 deg = 90 deg)."""
    epoch = parse_epoch_utc(epoch_utc)
    if epoch.tzinfo is not None:
        epoch = epoch.astimezone(UTC).replace(tzinfo=None)
    days_tdb = time_system.tdb_seconds_past_j2000(epoch) / 86400.0  # [day] TDB from J2000, leap seconds of the date
    return np.radians(90.0 + constants.IAU_EARTH_PRIME_MERIDIAN_DEG
                      + constants.IAU_EARTH_PRIME_MERIDIAN_RATE_DEG_DAY * (days_tdb + t / 86400.0))


def orbit_elements(orbit, epoch_utc: str):
    """``(a [m], e, i, raan, argp, mean anomaly [rad])`` of an orbit's
    initial condition at ``epoch_utc``, or None when it is not a bound
    Earth orbit; shared with the operations planner's analytic geometry
    (decision O-03)."""
    return _initial_elements(orbit, epoch_utc)


def kepler_j2_positions(elements, t, with_j2: bool = True):
    """Inertial positions [m] at times ``t`` [s] after the epoch, Kepler
    with the J2 secular rates (:func:`predict_passes`'s propagator)."""
    return _positions(elements, np.asarray(t, dtype=float), with_j2)


def predict_passes(scenario, horizon_s: float | None = None) -> list[GroundPass] | None:
    """Passes above each station's minimum elevation, for every
    station/spacecraft pair, from t = 0 to ``horizon_s`` (default: the run,
    capped at a week). ``None`` when this can't be predicted (non-Earth
    central body, or no station/spacecraft)."""
    gravity = scenario.gravity
    if getattr(gravity, "central_body", "earth") != "earth" or not scenario.ground_stations or not scenario.spacecraft:
        return None
    if horizon_s is None:
        horizon_s = scenario.sim_settings.duration_days * 86400.0
    step_s = rule("pass_step_s", scenario)  # [s]
    horizon_s = min(max(horizon_s, step_s), _horizon_s(scenario) + _lookahead_s(scenario))
    t = np.arange(0.0, horizon_s + step_s, step_s)
    rotation = _earth_rotation_angle(scenario.epoch_utc, t)
    with_j2 = (gravity.central_body_degree or 0) >= 2
    passes: list[GroundPass] = []
    for sc in scenario.spacecraft:
        try:
            elements = _initial_elements(sc.orbit, scenario.epoch_utc)
        except tle.TLEError:
            elements = None
        if elements is None:
            continue
        r = _positions(elements, t, with_j2)
        for gs in scenario.ground_stations:
            # WGS-84 site and its ellipsoid normal (ECSS-E-ST-10-09C 5.4.6a).
            lat, lon = math.radians(gs.latitude_deg), math.radians(gs.longitude_deg)
            site = geodesy.geodetic_to_pcpf(lat, lon, gs.altitude_m)
            site_radius, site_longitude = math.hypot(site[0], site[1]), math.atan2(site[1], site[0])
            up = np.stack([math.cos(lat) * np.cos(rotation + lon), math.cos(lat) * np.sin(rotation + lon),
                           np.full_like(rotation, math.sin(lat))], 1)
            d = r - np.stack([site_radius * np.cos(rotation + site_longitude),
                              site_radius * np.sin(rotation + site_longitude), np.full_like(rotation, site[2])], 1)
            elevation = np.degrees(np.arcsin(np.sum(d * up, 1) / np.linalg.norm(d, axis=1)))
            visible = np.concatenate([[False], elevation >= gs.min_elevation_deg, [False]])
            edges = np.flatnonzero(np.diff(visible.astype(np.int8)))
            for start, end in zip(edges[0::2], edges[1::2]):
                passes.append(GroundPass(gs.name, sc.name, float(t[start]), float(t[end - 1]),
                                         float(elevation[start:end].max())))
    passes.sort(key=lambda p: p.start_s)
    return passes


def format_elapsed(seconds: float) -> str:
    """Elapsed-time label: "10 min", "8 h 12 min", "3 d 12 h"
    (durations.duration_text)."""
    return duration_text(seconds)


@dataclass(frozen=True)
class SequenceSpan:
    """How long a Mission Sequence runs, as far as its steps say before it
    runs (audit G4: the sequence, not the Duration, decides)."""
    fixed_s: float  # [s] where the steps that stop at a duration or an epoch end
    open_steps: int  # steps whose end is known only when they run: event stops, if/while with a propagate
    burns: int = 0  # finite burns: their burn times come on top (FB-3)


def _has_propagate(command) -> bool:
    return command.enabled and (command.kind == "propagate" or any(_has_propagate(c) for c in command.children))


def sequence_span(scenario) -> SequenceSpan | None:
    """The run's length from its Mission Sequence, None without one (the
    run then lasts the Duration). An epoch stop counts from the scenario's
    epoch; ``open_steps`` stops end later than ``fixed_s`` says."""
    if not runs_sequence(scenario.mission_sequence):
        return None
    start = parse_epoch_utc(scenario.epoch_utc)
    elapsed_s, open_steps, burns = 0.0, 0, 0  # [s], [-], [-]
    for command in scenario.mission_sequence:
        if not command.enabled:
            continue
        if command.kind == "propagate":
            stop = command.params.get("stop_condition", "duration")
            if stop == "duration":
                elapsed_s += float(command.params["duration_days"]) * 86400.0
            elif stop == "epoch":
                target_s = (parse_epoch_utc(command.params["stop_epoch_utc"]) - start).total_seconds()  # [s]
                elapsed_s = max(elapsed_s, target_s)
            else:
                open_steps += 1
        elif command.kind in ("if", "while") and _has_propagate(command):
            open_steps += 1
        elif is_finite_burn(command):
            burns += 1
    return SequenceSpan(elapsed_s, open_steps, burns)


def sequence_length_text(span: SequenceSpan) -> str:
    """"1 h 30 min", "58 min + 2 event or condition stops", or "2 event or
    condition stops"."""
    parts = [f"{count} {words}{'s' if count != 1 else ''}" for count, words in (
        (span.open_steps, "event or condition stop"), (span.burns, "burn")) if count]
    if span.fixed_s > 0.0 or not parts:
        parts.insert(0, format_elapsed(span.fixed_s))
    return " + ".join(parts)


def pass_summary(scenario) -> list[str]:
    """One short line per station, e.g. "berlin-gs: 2 passes, first at
    10 min for 8 min (peak 61 deg)". Empty when passes can't be predicted.
    With a Mission Sequence, over the sequence's length when its steps
    give it, else over the Duration and said so (audit G4)."""
    passes = predict_passes(scenario)
    if passes is None:
        return []
    run_s = scenario.sim_settings.duration_days * 86400.0
    span = sequence_span(scenario)
    if span is not None and span.open_steps == 0:
        run_s = span.fixed_s
    lines = []
    for gs in scenario.ground_stations:
        mine = [p for p in passes if p.station == gs.name and p.start_s <= run_s]
        if not mine:
            continue
        first = mine[0]
        counted = f"{len(mine)} pass{'es' if len(mine) != 1 else ''}"
        if run_s > _horizon_s(scenario):
            days = rule("pass_horizon_days", scenario)  # [day]
            counted += " in the first week" if days == 7.0 else f" in the first {days:g} days"
        elif span is not None and span.open_steps:
            counted += " in the Duration"
        lines.append(f"{gs.name}: {counted}, first at {format_elapsed(first.start_s)} for "
                     f"{format_elapsed(first.end_s - first.start_s)} (peak {first.peak_elevation_deg:.0f} deg)")
    return lines


def _sun_axis(sc):
    """Body axis the spacecraft keeps on the Sun, or None if it doesn't
    Sun-point."""
    if sc.fsw_mode == "sunSafePoint":
        return np.array((sc.fsw_params or {}).get("sHatBdyCmd", [0.0, 0.0, 1.0]), dtype=float)
    if sc.comms_pointing is not None:
        axis = sc.comms_pointing.sun_pointing_axis_b
        if axis is None and sc.power is not None:
            axis = sc.power.panel_normal_b
        return None if axis is None else np.array(axis, dtype=float)
    return None


def _checked(name: str, check, *args) -> list[str]:
    """``check(*args)``'s warnings; when the check itself fails, one line
    saying it could not run and why, the traceback in the log. In 1.3.1 and earlier
    a failing check was dropped without a word, so it looked passed
    (audit 3.11). Never raises: a half-edited scenario must not break the
    editor or the Explain tab."""
    try:
        return list(check(*args))
    except Exception as exc:  # noqa: BLE001 -- reported, not raised
        logging.getLogger(__name__).debug("check %s could not run", name, exc_info=True)
        return [Finding(f"check not run: {name} ({type(exc).__name__}: {exc})", "check.not_run")]


def scenario_warnings(scenario) -> list[str]:
    """Short warnings for setups that can't do what they're configured
    for. Never raises."""
    warnings: list[str] = []
    for name, check in (("passes", _pass_warnings), ("recording", _recording_warnings), ("step", _step_warnings),
                        ("TLE", _tle_warnings), ("gravity", _gravity_warnings),
                        ("formation law", _formation_law_warnings),
                        ("navigation restarts", _navigation_restart_warnings),
                        ("small-body data", _small_body_data_warnings), ("Monte Carlo", _monte_carlo_warnings),
                        ("imported files", _import_warnings), ("dockings", _docking_warnings),
                        ("payloads", _payload_warnings)):
        warnings += _checked(name, check, scenario)
    for sc in scenario.spacecraft:
        warnings += _checked(f"{sc.name} devices", _spacecraft_warnings, sc, scenario)
    from .. import plugins

    warnings += plugins.check_findings(scenario)  # the installed plugins' rules (Phase 6c)
    return warnings


def _import_warnings(scenario) -> list[str]:
    """Each value read from a file whose file has changed since, or is not
    where it was (Phase 8c, ``schema.scenario.import_records``)."""
    from ..schema.scenario import import_records

    warnings = []
    for record in import_records(scenario):
        what = f"{record['spacecraft']}'s {record['target'].replace('model.', '').replace('_', ' ')}"
        if record["source_now"] == "changed":
            warnings.append(Finding(f"{what} was imported from {record['source']}, which has changed since "
                                    "(SHA-256): import it again, or keep the values imported then",
                                    "import.source_changed", actual="the file's SHA-256 differs",
                                    limit=f"SHA-256 {record['sha256'][:12]}... when imported"))
        elif record["source_now"] == "missing":
            warnings.append(Finding(f"{what} was imported from {record['source']}, which is not there: the "
                                    "values are as imported, unchecked", "import.source_missing",
                                    actual="not found", limit=record["source"]))
    from ..idm_import import gone_items

    for spacecraft, item, source in gone_items(scenario):
        warnings.append(Finding(f"{spacecraft}'s 3D model item {item!r} was imported from {source}, which no longer "
                                "has it: remove it, or keep it as your own", "import.source_item_gone",
                                actual="not in the file", limit="every imported item in the file"))
    from ..idm_devices import KIND_LABELS, unset_devices

    for spacecraft, path, kind in unset_devices(scenario):
        label = KIND_LABELS.get(kind, kind).lower()
        warnings.append(Finding(f"{spacecraft}'s {label} {path.split('[', 1)[1][:-1]!r} was found in an IDM-CIC "
                                f"model without its performance values: it runs with Basilisk's defaults for a "
                                f"{label}. Set its values, or select a catalog product", "import.device_defaults",
                                actual="Basilisk's defaults", limit="the device's own values"))
    from ..idm_import import unset_power

    for spacecraft, names in unset_power(scenario):
        warnings.append(Finding(f"{spacecraft}'s power budget was made by an IDM-CIC import: its "
                                f"{', '.join(n.replace('_', ' ') for n in names)} are the editor's values for a new "
                                "power budget, not the file's. Set them on its Power page", "import.power_defaults",
                                actual="the editor's values for a new power budget", limit="the spacecraft's own"))
    return warnings


def _small_body_data_warnings(scenario) -> list[str]:
    """A run around a small body needs its ephemeris kernel (and, with
    polyhedral gravity, its shape); without them it stops at once."""
    body = small_bodies.body(getattr(scenario.gravity, "central_body", ""))
    if body is None:
        return []
    warnings = []
    if small_bodies.installed(body.name) is None:
        warnings.append(Finding(f"The ephemeris of {body.title} is not installed: download it in Reference data "
                                "(Small bodies)", "small_body.ephemeris_missing"))
    if getattr(scenario.gravity, "polyhedral_gravity", False):
        try:
            missing_shape = small_bodies.shape_path(body) is None
        except ImportError:  # no Basilisk, no support-data cache to look in
            missing_shape = False
        if missing_shape:
            warnings.append(Finding(f"The shape model of {body.title} is not installed: download it in Reference "
                                    "data (Small bodies)", "small_body.shape_missing"))
    return warnings


_EARTH_RADIUS_M = constants.EARTH_EQUATORIAL_RADIUS_M  # [m] WGS-84's 6378137 m until 2026-10-30


def _orbit_warnings(scenario) -> list[str]:
    """Initial orbits that cannot be flown: a perigee below the surface or
    so low the spacecraft re-enters at once, a position inside Earth, a
    state that escapes (Earth only)."""
    if getattr(scenario.gravity, "central_body", "earth") != "earth":
        return []
    warnings = []
    for sc in scenario.spacecraft:
        orbit = sc.orbit
        kind = getattr(orbit, "type", None)
        if kind == "cartesian":
            r = np.array(orbit.position_km, dtype=float) * 1e3  # [m]
            v = np.array(orbit.velocity_km_s, dtype=float) * 1e3  # [m/s]
            if np.linalg.norm(r) < _EARTH_RADIUS_M:
                warnings.append(Finding(f"{sc.name}: the position is inside Earth ({np.linalg.norm(r) / 1e3:.0f} km "
                                        "from its centre)", "orbit.inside_body",
                                        actual=f"{np.linalg.norm(r) / 1e3:.0f} km from the centre",
                                        limit=f"{_EARTH_RADIUS_M / 1e3:.1f} km"))
                continue
            energy = 0.5 * float(v @ v) - _MU_M3_S2 / float(np.linalg.norm(r))  # [m^2/s^2]
            if energy >= 0.0:
                warnings.append(Finding(f"{sc.name}: position and velocity give an escape trajectory, not an orbit "
                                        "(check the units: km and km/s)", "orbit.escape",
                                        actual=f"{energy:.4g} m^2/s^2", limit="below 0 m^2/s^2"))
                continue
        elements = _initial_elements(orbit, scenario.epoch_utc)
        if elements is None:
            continue
        perigee_km = (elements[0] * (1.0 - elements[1]) - _EARTH_RADIUS_M) / 1e3  # [km]
        if perigee_km < 0.0:
            warnings.append(Finding(f"{sc.name}: perigee is {-perigee_km:.0f} km below Earth's surface",
                                    "orbit.perigee_below_surface", actual=f"{perigee_km:.0f} km altitude",
                                    limit="0 km"))
        elif perigee_km < (reentry_km := registry.value("lifetime.reentry_altitude_km", scenario)):  # [km]
            warnings.append(Finding(f"{sc.name}: perigee at {perigee_km:.0f} km -- it re-enters within about an orbit",
                                    "orbit.perigee_reentry", actual=f"{perigee_km:.0f} km", limit=f"{reentry_km:g} km"))
    return warnings


def unflyable_orbits(scenario) -> list[Finding]:
    """The initial orbits that cannot be flown (inside the body, below its
    surface, escaping: ``NOT_FLYABLE_RULES``). A sweep point with one is
    refused with its text (engine.sweep_values)."""
    from .findings import not_flyable

    return not_flyable(_orbit_warnings(scenario))


def _inclination_warnings(scenario) -> list[str]:
    """An inclination outside 0 to 180 deg: the run flies the equivalent
    orbit, so its results show another inclination (audit SIM-11). Any
    central body."""
    warnings = []
    for sc in scenario.spacecraft:
        orbit = sc.orbit
        if getattr(orbit, "type", None) != "classical_elements":
            continue
        inclination_deg = getattr(orbit, "inclination_deg", None)
        if inclination_deg is None or 0.0 <= inclination_deg <= 180.0:
            continue
        warnings.append(Finding(f"{sc.name}: inclination {inclination_deg:g} deg is outside 0 to 180 deg -- the run "
                                "flies the equivalent orbit, so results show another inclination (and node)",
                                "orbit.inclination_range", actual=f"{inclination_deg:g} deg",
                                limit="0 to 180 deg"))
    return warnings


def _drag_warnings(scenario) -> list[str]:
    """Drag around a body without an atmosphere model: the run refuses it
    (engine.service), so say so before (GMAT review GMF-1). A warning and
    not an error of the schema: a saved scenario with it still opens."""
    central_body = scenario.gravity.central_body
    if central_body == "earth":
        return []
    return [Finding(f"{sc.name}: drag is on, but only the Earth has an atmosphere model here and the central body is "
                    f"{central_body!r} -- the run cannot start; turn drag off", "drag.no_atmosphere",
                    actual=central_body, limit="earth") for sc in scenario.spacecraft if sc.enable_drag]


_COVERAGE_CACHE: dict = {}


def _space_weather_coverage(source, local_file_path, msfc_file_path):
    """``spaceweather.data_coverage``, cached per file and modification
    time: it parses the whole file, and this runs on every edit."""
    from . import spaceweather

    paths = [spaceweather.real_data_path(source, local_file_path), msfc_file_path]
    key = (source, local_file_path, msfc_file_path,
           tuple(Path(p).stat().st_mtime_ns if p and Path(p).exists() else None for p in paths))
    if key not in _COVERAGE_CACHE:
        _COVERAGE_CACHE.clear()
        _COVERAGE_CACHE[key] = spaceweather.data_coverage(source, local_file_path, msfc_file_path=msfc_file_path)
    return _COVERAGE_CACHE[key]


def _run_span(scenario):
    start = parse_epoch_utc(scenario.epoch_utc)
    if start.tzinfo is not None:
        start = start.astimezone(UTC).replace(tzinfo=None)
    return start, start + timedelta(days=float(scenario.sim_settings.duration_days))


def _data_coverage_warnings(scenario) -> list[str]:
    """A run outside the installed reference data: the space-weather data
    (drag with NRLMSISE-00) and the IERS Earth orientation files."""
    from . import earth_orientation

    try:
        start, end = _run_span(scenario)
    except ValueError:  # validation names an unreadable epoch; no traceback per keystroke (audit 2026-12 X-02)
        return []
    warnings = []
    sw = scenario.space_weather
    drag = any(sc.enable_drag for sc in scenario.spacecraft)
    if drag and getattr(sw, "atmosphere_model", "nrlmsise00") in SPACE_WEATHER_ATMOSPHERE_MODELS:
        try:
            first, last = _space_weather_coverage(sw.source, sw.local_file_path, sw.msfc_file_path)
        except Exception as exc:  # noqa: BLE001 -- a missing or unreadable file is itself the warning
            warnings.append(Finding(f"space weather: {exc}", "space_weather.unreadable"))
        else:
            if start.date() < first:
                warnings.append(Finding(f"space weather: the data start {first}, after the epoch -- the run is refused",
                                        "space_weather.starts_late", actual=f"data from {first}",
                                        limit=f"the epoch, {start.date()}"))
            elif last is not None and end.date() > last:
                warnings.append(Finding(f"space weather: the data end {last}, before the run ends -- the run is refused",
                                        "space_weather.ends_early", actual=f"data to {last}",
                                        limit=f"the run's end, {end.date()}"))
    if getattr(scenario.gravity, "central_body", "earth") == "earth":
        needs_frame = (scenario.gravity.central_body_degree or 0) >= 2 or bool(scenario.ground_stations)
        installed = earth_orientation.installed()
        kernels = earth_orientation.covering(installed, start, end)
        if needs_frame and not installed:
            warnings.append(Finding("Earth orientation: no IERS files installed -- the Earth-fixed frame is "
                                    "IAU_EARTH (about 160 m/day of error at 400 km); Settings > Reference data "
                                    "downloads them", "earth_orientation.none"))
        elif needs_frame and not kernels:
            warnings.append(Finding(f"Earth orientation: the installed IERS files cover "
                                    f"{earth_orientation.coverage_text(installed)}, not this run -- the Earth-fixed "
                                    "frame is IAU_EARTH (about 160 m/day of error at 400 km)",
                                    "earth_orientation.not_covered",
                                    actual=f"files cover {earth_orientation.coverage_text(installed)}",
                                    limit=f"the run, {start:%Y-%m-%d} to {end:%Y-%m-%d}"))
        for kernel in kernels:
            until = kernel.high_accuracy_until
            if kernel.role == "high_precision" and until is not None and end > until:
                warnings.append(Finding(f"Earth orientation: high accuracy until {until:%Y-%m-%d}; the run goes on "
                                        "into predicted values (lower accuracy)", "earth_orientation.predicted",
                                        actual=f"the run ends {end:%Y-%m-%d}", limit=f"{until:%Y-%m-%d}"))
    return warnings


def plausibility_warnings(scenario, base_dir=None) -> list[str]:
    """Checks to show while the scenario is edited (UX/UI guidelines,
    "plausibility checks while typing"): initial orbits that cannot be
    flown, a run outside the installed reference data, 3D models whose
    applied values are out of date, and what the budgets sections leave
    unknown. Short lines, deterministic rules. Never
    raises. ``base_dir`` (the scenario file's folder) resolves relative
    model mesh paths."""
    derived: dict = {}  # the derived 3D models, for the checks that need them (_derived)
    warnings: list[str] = []
    for name, check in (("orbits", _orbit_warnings), ("inclination", _inclination_warnings),
                        ("drag", _drag_warnings),
                        ("data coverage", _data_coverage_warnings),
                        ("3D models", lambda s: _model_warnings(s, base_dir, derived)),
                        ("design checks", lambda s: _design_warnings(s, base_dir)),
                        ("thermal models", lambda s: _thermal_warnings(s, base_dir, derived)),
                        ("budgets", _budget_warnings), ("Monte Carlo dispersions", _dispersion_warnings),
                        ("attitude gain designs", _control_design_warnings)):
        warnings += _checked(name, check, scenario)
    return warnings


def _control_design_warnings(scenario) -> list[str]:
    """A spacecraft whose attitude gains K and P no longer match the
    bandwidth and damping they were worked out from (``control_design``,
    decision GD-1): its inertia changed, or a gain was typed over. The run
    applies the stored gains. Also a chain whose controller cannot work."""
    from ..schema import flight_software as fs
    from . import control_gains, designed_controller

    warnings: list[str] = []
    for sc in scenario.spacecraft:
        message = control_gains.design_mismatch(sc.control_design, sc.control_params, sc.inertia_kg_m2)
        if message:
            warnings.append(Finding(f"{sc.name}: {message}", "attitude.design_stale"))
        section = sc.flight_software
        own = [m.module for m in section.modules("control")] if section is not None else []
        if sc.control_params and own and own[0] != "lowPassFilterTorqueCommand":
            warnings.append(Finding(
                f"{sc.name}: the control gains {', '.join(sorted(sc.control_params))} are not used: the flight software "
                f"chain has its own controller ({' and '.join(own)})", "attitude.gains_unused"))
        if "rateServoFullNonlinear" in own and sc.inertia_kg_m2 and any(
                control_gains.loop_gains(sc, sc.inertia_kg_m2, float(sc.inertia_kg_m2[k]))[0]["K"] <= 0.0
                for k in (0, 4, 8)):
            warnings.append(Finding(
                f"{sc.name}: the steering law is too fast for the rate servo, so the attitude does not settle: make "
                "the steering law's K1 smaller or the rate servo's P larger", "attitude.steering_too_fast"))
        step_s = scenario.sim_settings.fsw_rate_s()  # [s]
        if sc.inertia_kg_m2 and designed_controller.standard_gains_unstable(sc, sc.inertia_kg_m2, step_s):
            gains = control_gains.applied_gains(sc.control_params, sc.inertia_kg_m2)
            warnings.append(Finding(
                f"{sc.name}: the attitude gains (K {gains['K']:.3g}, P {gains['P']:.3g}) are too strong for the flight "
                f"software's step of {step_s:g} s, so the attitude error grows at each step until the run fails -- "
                "lower K and P, or shorten the step", "attitude.gains_too_strong", actual=f"{step_s:g} s"))
        if fs.DESIGNED in own and sc.inertia_kg_m2:
            reason = designed_controller.problem(sc, sc.inertia_kg_m2, scenario.sim_settings.fsw_rate_s())
            if reason:
                warnings.append(Finding(f"{sc.name}: your own controller: {reason}", "attitude.own_design"))
    return warnings


def _budget_warnings(scenario) -> list[str]:
    """The findings of each spacecraft's ``budgets`` section
    (``analyses.power_budget.findings``): placeholders and missing numbers
    the power budget uses, items without a power margin or left out of a
    system mode, duty cycles that do not add up to one, placeholder masses;
    and what a run that follows the budget needs or counts twice
    (``engine.power_modes.findings``), and the attenuation table a downlink
    uses (``engine.link_tables.findings``).
    Nothing when no spacecraft has a section, so the warnings of a scenario
    without one are as before."""
    if not any(getattr(sc, "budgets", None) is not None for sc in scenario.spacecraft):
        return []
    from ..analyses import power_budget
    from . import link_tables, power_modes

    warnings: list[str] = []
    for sc in scenario.spacecraft:
        warnings += power_budget.findings(sc)
    warnings += power_modes.findings(scenario)
    warnings += link_tables.findings(scenario)
    return warnings


def _thermal_warnings(scenario, base_dir, derived: dict) -> list[str]:
    """The checks of each spacecraft's thermal model (thermal.checks):
    faces in no node or without optics, nodes without capacity or a path to
    space, and the faces other parts can shade."""
    if not any(sc.thermal is not None for sc in scenario.spacecraft):
        return []
    from ..thermal import checks
    from ..thermal import geometry

    warnings: list[str] = []
    for sc in scenario.spacecraft:
        if sc.thermal is None or sc.model is None:
            continue
        geom = geometry.build(sc.model, base_dir, derived=_derived(sc, base_dir, derived), arrays=sc.solar_arrays)
        warnings += checks.checks(sc, base_dir, geom)
    return warnings


def _design_warnings(scenario, base_dir) -> list[str]:
    """The static design checks of each spacecraft's 3D model (fields of
    view, plumes, mass limit, launcher envelope: ``analyses.design_checks``).
    Nothing for a spacecraft without a model."""
    if not any(sc.model is not None for sc in scenario.spacecraft):
        return []
    from ..analyses.design_checks import design_findings

    return design_findings(scenario, base_dir)


# One cache for every check, so mesh files are read once while editing, and an edit places again only the parts
# that it moved.
_MODEL_CACHE = None


def _derived(sc, base_dir, derived: dict):
    """The 3D model of ``sc`` derived (``model3d.derive``) with the checks'
    cache, once for all the checks of one round: ``derived`` keeps it by
    the identity of ``sc`` (a scenario in work may use a name twice)."""
    global _MODEL_CACHE
    from ..model3d import model as model3d

    if _MODEL_CACHE is None:
        _MODEL_CACHE = model3d.MeshCache()
    if id(sc) not in derived:
        derived[id(sc)] = model3d.derive(sc.model, base_dir, cache=_MODEL_CACHE)
    return derived[id(sc)]


def _model_warnings(scenario, base_dir, derived_models: dict) -> list[str]:
    """A spacecraft's 3D model that cannot be built, or whose mass
    properties or facets differ from the stored ones."""
    if not any(sc.model is not None for sc in scenario.spacecraft):
        return []
    from ..model3d import model as model3d

    orbit_only = scenario.simulation_mode == "orbit_only"
    warnings: list[str] = []
    for sc in scenario.spacecraft:
        if sc.model is None:
            continue
        derived = _derived(sc, base_dir, derived_models)
        warnings += [Finding(f"{sc.name}: 3D model: {message}", "model.problem")
                     for message in derived.errors + derived.warnings]
        stale = model3d.stale_fields(sc, derived, orbit_only=orbit_only)
        if stale:
            warnings.append(Finding(f"{sc.name}: {', '.join(stale)} differ from the 3D model -- open the model "
                                    "(3D Model... in the app) and press OK to apply it again, or run "
                                    "'spacemissionstudio model --apply', or turn off applying it", "model.stale",
                                    actual=", ".join(stale)))
    return warnings


def _tle_warnings(scenario) -> list[str]:
    """A TLE that can't be propagated, or whose epoch is far from the
    scenario epoch (ECSS-E-ST-10-09C 5.3.1b: the TLE is propagated by SGP4
    to the scenario epoch, so its age is the propagation span)."""
    warnings = []
    for sc in scenario.spacecraft:
        if getattr(sc.orbit, "type", None) != "tle":
            continue
        try:
            age_days = tle.state_at(sc.orbit.tle_line1, sc.orbit.tle_line2, scenario.epoch_utc).age_days
        except tle.TLEError as exc:
            warnings.append(Finding(f"{sc.name}: {exc}", "tle.unreadable"))
            continue
        if abs(age_days) > (age_limit := registry.value("tle.age_warning_days", scenario)):  # [day]
            side = "before" if age_days > 0 else "after"
            warnings.append(Finding(f"{sc.name}: TLE epoch is {abs(age_days):.1f} d {side} the scenario epoch -- "
                                    "SGP4 accuracy drops with TLE age", "tle.age", actual=f"{abs(age_days):.1f} day",
                                    limit=f"{age_limit:g} day"))
    return warnings


def _gravity_warnings(scenario) -> list[str]:
    """Drag modelled around a point-mass Earth: J2 (~1e-2 m/s^2 in LEO) is
    left out while a far smaller acceleration is modelled."""
    gravity = scenario.gravity
    if getattr(gravity, "central_body", "earth") != "earth" or (gravity.central_body_degree or 0) >= 2:
        return []
    return [Finding(f"{sc.name}: drag is modelled but gravity is a point mass -- J2 is far larger; set the gravity "
                    "degree to 2 or more", "gravity.drag_point_mass", actual=f"degree {gravity.central_body_degree or 0}",
                    limit="degree 2") for sc in scenario.spacecraft if sc.enable_drag]


def gravity_fidelity_notes(scenario) -> list[str]:
    """ECSS-E-ST-10-04C 4.2.1b: the gravity field's truncation should leave
    out no more than the non-gravitational accelerations modelled. One line
    when the field leaves out more than SRP (Earth only; Kaula's-rule
    estimate from :mod:`engine.environment_models`). Never raises."""
    try:
        gravity = scenario.gravity
        if getattr(gravity, "central_body", "earth") != "earth":
            return []
        degree = gravity.central_body_degree or 0
        flux = environment_models.solar_flux_w_m2(scenario.epoch_utc)
        short = []
        for sc in scenario.spacecraft:
            if not sc.enable_srp:
                continue
            try:
                elements = _initial_elements(sc.orbit, scenario.epoch_utc)
            except tle.TLEError:
                elements = None
            if elements is None:
                continue
            perigee_m = elements[0] * (1.0 - elements[1])  # [m]
            srp = environment_models.srp_acceleration(sc.srp_coeff, sc.srp_area_m2, sc.dry_mass_kg, flux)
            omitted = environment_models.gravity_truncation_acceleration(degree, perigee_m)
            if omitted > srp:
                short.append((sc.name, omitted, srp, environment_models.degree_for(perigee_m, srp)))
    except Exception:  # noqa: BLE001 -- a half-edited scenario must never break the Explain tab
        return []
    if not short:
        return []
    who = short[0][0] if len(short) == 1 else f"{len(short)} spacecraft"
    return [f"{who}: gravity degree {degree} leaves out ~{max(s[1] for s in short):.0e} m/s^2, more than SRP "
            f"({min(s[2] for s in short):.0e} m/s^2); degree {max(s[3] for s in short)} matches it "
            "(ECSS-E-ST-10-04C 4.2.1b)"]


def recording_rounded_warnings(sim_settings) -> list[str]:
    """A recording interval that is not a whole number of dynamics steps:
    Basilisk records on steps only, so it is rounded up (audit SIM-10).
    Also shown beside 'Record every' in Propagation setup."""
    interval_s = sim_settings.record_interval_s  # [s]
    if interval_s <= 0.0:
        return []
    effective_s = sim_settings.effective_record_interval_s()  # [s]
    if abs(effective_s - interval_s) <= 1e-9 * max(1.0, interval_s):
        return []
    step_s = sim_settings.dynamics_task_rate_s  # [s]
    return [Finding(f"'Record every' {interval_s:g} s is not a whole number of {step_s:g} s dynamics steps: "
                    f"results are recorded every {effective_s:g} s -- set it to a multiple of the step",
                    "recording.rounded", actual=f"{interval_s:g} s", limit=f"a multiple of {step_s:g} s")]


def _recording_warnings(scenario) -> list[str]:
    """Recording every step of a long run fills memory; a recording interval
    is rounded up to whole steps; passes shorter than the recording
    interval can fall between samples."""
    settings = scenario.sim_settings
    warnings = recording_rounded_warnings(settings)
    interval_s = settings.effective_record_interval_s() if settings.record_interval_s > 0.0 else 0.0  # [s]
    samples = settings.duration_days * 86400.0 / settings.dynamics_task_rate_s
    if interval_s <= 0.0 and samples > (many := rule("many_samples", scenario)):
        count = f"{samples / 1e6:.1f} million" if samples >= 1e6 else f"{samples:,.0f}"  # below 1e6: a lower limit
        return [Finding(f"every step is recorded: {count} samples per series -- set "
                        "'Record every' (e.g. 600 s) to save memory", "recording.every_step",
                        actual=f"{samples:,.0f} samples", limit=f"{many:,} samples")]
    if interval_s <= 0.0 or not scenario.ground_stations:
        return warnings
    passes = predict_passes(scenario, horizon_s=min(scenario.sim_settings.duration_days * 86400.0, 86400.0))
    if not passes:
        return warnings
    shortest = min(p.end_s - p.start_s for p in passes)  # [s]
    if shortest > (factor := rule("coarse_recording_factor", scenario)) * interval_s:
        return warnings
    return warnings + [Finding(f"passes last as little as {format_elapsed(shortest)} but results are recorded "
                               f"every {format_elapsed(interval_s)} -- some may show coarsely or not at all",
                               "recording.coarse", actual=f"shortest pass {shortest:g} s",
                               limit=f"{factor:g} x {interval_s:g} s")]


# Above this dynamics step the position error grows: in a one-day two-body
# run with rkf78 (7000 km, Kepler as the reference) it was under 1 cm at 60 s,
# 0.7 m at 120 s, 4.8 m at 300 s and 7.5 m at 1800 s (audit E3, measured again
# 2027-01-01 when Basilisk turned the planet, B213-12): checks.long_step_s.


# The fixed-step integrators lose far more per step (audit SIM-01, measured
# as E3, 2026-12-12): rk2 was 130 km off at 10 s, 1.05 km at 1 s, 10 m at
# 0.1 s and 0.9 m at 0.03 s (checks.long_step_rk2_s); euler was 16 000 km
# off at 10 s and 8 900 km at 0.1 s, so no step this app allows makes it
# accurate for an orbit. The run's energy check for these two
# (dynamics.conservation_tolerance_fixed_step, 1 %) catches euler but not rk2.


def integrator_warnings(sim_settings, scenario=None) -> list[str]:
    """The warning for a fixed-step integrator too coarse for an orbit
    (audit SIM-01): euler always, rk2 above ``checks.long_step_rk2_s``.
    Also shown beside the integrator in Propagation setup."""
    step_s = sim_settings.dynamics_task_rate_s  # [s]
    if sim_settings.integrator == "euler":
        return [Finding("the euler integrator is first order: a one-day LEO orbit was 8,900 km off even at a "
                        "0.1 s step -- use rkf78 (or rkf45)", "step.euler", actual="euler",
                        limit="rkf45 or rkf78")]
    if sim_settings.integrator == "rk2" and step_s > (limit_s := rule("long_step_rk2_s", scenario)):
        return [Finding(f"with rk2 at a {step_s:g} s step the orbit is far off: a one-day LEO orbit was 130 km "
                        "off at 10 s and 1 km at 1 s "
                        f"-- use rkf78 (1 cm at 60 s), or a step of {limit_s:g} s or less", "step.low_order",
                        actual=f"{step_s:g} s", limit=f"{limit_s:g} s")]
    return []


def _step_warnings(scenario) -> list[str]:
    """A long dynamics step loses accuracy (and the integrator cannot make
    up for it); the fixed-step integrators need a far shorter one
    (:func:`integrator_warnings`)."""
    if scenario.sim_settings.integrator in ("euler", "rk2"):
        warnings = integrator_warnings(scenario.sim_settings, scenario)
        if not warnings and scenario.has_pulsed_thrusters():  # rk2 at a short step (decision TPI-3)
            return [Finding("with rk2 a thruster pulse shorter than a dynamics step counts as half a step, whatever "
                            "its length, so the thrusters are too strong or too weak -- use rkf78 or rkf45",
                            "step.low_order", actual="rk2", limit="rkf45 or rkf78")]
        return warnings
    step_s = scenario.sim_settings.dynamics_task_rate_s  # [s]
    if scenario.sim_settings.integrator == "dp87":
        long_step_s = rule("long_step_prince_dormand_s", scenario)  # [s]
        measured = "thirty days in a 700 km orbit were 29 m off at 300 s, 289 m at 600 s and 304 m at 900 s"
        if _all_sun_earth_libration(scenario) and rule("long_step_libration_s", scenario) > long_step_s:
            long_step_s = rule("long_step_libration_s", scenario)  # [s]
            measured = "on a Sun-Earth L2 halo ten days were 11 m off at 600 s and 404 m at 3600 s"
    elif _all_sun_earth_libration(scenario):
        long_step_s = rule("long_step_libration_s", scenario)  # [s]
        measured = "on a Sun-Earth L2 halo ten days were 11 m off at 600 s and 404 m at 3600 s"
    else:
        long_step_s = rule("long_step_s", scenario)  # [s]
        measured = "a one-day two-body test was 5 m off at 300 s and 8 m at 1800 s"
    if step_s <= long_step_s:
        return []
    return [Finding(f"the dynamics step is {step_s:g} s: above {long_step_s:g} s the orbit loses accuracy "
                    f"({measured}) -- use {long_step_s:g} s or less, and 'Record every' to keep fewer samples",
                    "step.long", actual=f"{step_s:g} s", limit=f"{long_step_s:g} s")]


def _all_sun_earth_libration(scenario) -> bool:
    """True when every spacecraft flies a Sun-Earth libration-point orbit: far from every body, so a
    longer step keeps the orbit (``checks.long_step_libration_s``, decision LP-11). Earth-Moon ones keep
    ``checks.long_step_s``: the Moon moves too far in a long step."""
    return bool(scenario.spacecraft) and all(
        sc.orbit.type == "libration_point" and sc.orbit.libration_system == "sun_earth" for sc in scenario.spacecraft)


def _monte_carlo_warnings(scenario) -> list[str]:
    """A batch asking for more processes than there are CPUs gets one per
    CPU (schema.scenario.usable_thread_count)."""
    config = scenario.monte_carlo
    if not config.enabled or usable_thread_count(config.thread_count) >= config.thread_count:
        return []
    usable = usable_thread_count(config.thread_count)
    free = (os.cpu_count() or 1) - usable_cpu_count()
    has = f"{usable} CPUs" if free <= 0 else f"{usable} CPUs for it (Settings › Runs keeps {free} free)"
    return [Finding(f"Monte Carlo asks for {config.thread_count} processes; this computer has {has}, so it runs "
                    "that many at once",
                    "monte_carlo.processes", actual=f"{config.thread_count} processes",
                    limit=f"{usable} CPUs")]


# The dispersions that draw an absolute value of a spacecraft field (Monte Carlo plan B6, decision
# MC-29): (quantity, the field, its label, its unit). The other quantities are spread around the
# spacecraft's own value (orbit elements, inertia, body rate) or draw an attitude whose Euler angles are not
# unique (attitude_sigma_bn), so they have no nominal value to contain.
_ABSOLUTE_DISPERSIONS = {"dry_mass_kg": ("dry_mass_kg", "dry mass", "kg"),
                         "drag_coeff": ("drag_coeff", "drag coefficient", "-"),
                         "srp_coeff": ("srp_coeff", "SRP coefficient", "-")}


def _dispersion_warnings(scenario) -> list[str]:
    """A Monte Carlo dispersion of an absolute value whose bounds do not
    contain the spacecraft's value, or whose mean (a normal one) is not
    that value: a dispersion keeps its own numbers, so it does not follow
    an edit of the spacecraft (Monte Carlo plan B6). Only while Monte Carlo
    is on."""
    config = scenario.monte_carlo
    if not config.enabled:
        return []
    spacecraft = {sc.name: sc for sc in scenario.spacecraft}
    warnings = []
    for dispersion in config.dispersions:
        sc = spacecraft.get(dispersion.spacecraft)
        found = _ABSOLUTE_DISPERSIONS.get(dispersion.quantity)
        if sc is None or found is None:
            continue
        field, label, unit = found
        nominal = float(getattr(sc, field))
        suffix = "" if unit == "-" else f" {unit}"
        if dispersion.bounds is not None:
            low, high = (float(value) for value in dispersion.bounds)
            if not low <= nominal <= high:
                warnings.append(Finding(
                    f"{sc.name}: {field} {nominal:g}{suffix} is outside its Monte Carlo dispersion's bounds "
                    f"{low:g} to {high:g}{suffix}: a dispersion keeps its own numbers and does not follow an edit "
                    f"of the spacecraft, so every run would draw a {label} away from the spacecraft's",
                    "monte_carlo.nominal_outside", actual=f"{nominal:g}{suffix}", limit=f"{low:g} to {high:g}{suffix}"))
                continue
        if dispersion.kind == "normal" and dispersion.mean is not None:
            mean = float(dispersion.mean)
            if not math.isclose(mean, nominal, rel_tol=1e-9, abs_tol=0.0):
                warnings.append(Finding(
                    f"{sc.name}: {field} {nominal:g}{suffix} is not the mean {mean:g}{suffix} of its Monte Carlo "
                    "dispersion: a dispersion keeps its own numbers and does not follow an edit of the spacecraft, "
                    f"so the runs would draw a {label} around {mean:g}{suffix}",
                    "monte_carlo.nominal_outside", actual=f"{nominal:g}{suffix}", limit=f"mean {mean:g}{suffix}"))
    return warnings


def _pass_warnings(scenario) -> list[str]:
    if runs_sequence(scenario.mission_sequence):
        return []  # the run's length comes from its commands, not sim_settings
    run_s = scenario.sim_settings.duration_days * 86400.0
    lookahead_s = _lookahead_s(scenario)  # [s]
    passes = predict_passes(scenario, horizon_s=min(run_s, _horizon_s(scenario)) + lookahead_s)
    if passes is None:
        return []
    warnings = []
    for gs in scenario.ground_stations:
        mine = [p for p in passes if p.station == gs.name]
        if any(p.start_s <= run_s for p in mine):
            if mine[0].start_s > (late := rule("late_first_pass_fraction", scenario)) * run_s:
                warnings.append(Finding(f"{gs.name}: the first pass only comes at {format_elapsed(mine[0].start_s)} "
                                        f"of a {format_elapsed(run_s)} run", "passes.late_first",
                                        actual=f"{mine[0].start_s / run_s:.2f} of the run", limit=f"{late:g}"))
            continue
        if mine:
            warnings.append(Finding(f"{gs.name}: no pass in this run -- the first comes at "
                                    f"{format_elapsed(mine[0].start_s)}; change the epoch or lengthen the run",
                                    "passes.none_in_run", actual=f"first pass at {mine[0].start_s:g} s",
                                    limit=f"the run, {run_s:g} s"))
        else:
            after = format_elapsed(lookahead_s)
            warnings.append(Finding(f"{gs.name}: no pass in this run or the {after} after it -- check the orbit "
                                    "and the station's minimum elevation", "passes.none_in_lookahead",
                                    limit=f"the run and {lookahead_s:g} s after it"))
    return warnings


def _formation_law_warnings(scenario) -> list[str]:
    """Hill-frame PD followers (``phasing_keeping.control_law`` "hill_pd")
    whose thruster cannot keep the law below its limit: holding the
    separation (the law's feedforward at the reference point, 3 n^2 x),
    or the PD command K * error at the start. A saturated PD law in orbit
    diverges (engine.formation_control)."""
    warnings: list[str] = []
    by_name = {sc.name: sc for sc in scenario.spacecraft}
    for sc in scenario.spacecraft:
        pk = sc.phasing_keeping
        chief = by_name.get(pk.chief_spacecraft) if pk is not None else None
        if pk is None or pk.control_law != "hill_pd" or chief is None or sc.station_keeping is None:
            continue
        chief_elements = _initial_elements(chief.orbit, scenario.epoch_utc)
        follower_elements = _initial_elements(sc.orbit, scenario.epoch_utc)
        if chief_elements is None or follower_elements is None:
            continue
        a = chief_elements[0]  # [m]
        accel_max = sc.station_keeping.thrust_n / (sc.dry_mass_kg + sc.station_keeping.propellant_kg)  # [m/s^2]
        theta = pk.target_separation_km[0] * 1e3 / a  # [rad]
        reference = np.array([-a * (1.0 - math.cos(theta)), a * math.sin(theta), 0.0])  # [m]
        hold = 3.0 * _MU_M3_S2 / a ** 3 * abs(reference[0])  # [m/s^2]
        if hold > accel_max:
            warnings.append(Finding(f"{sc.name}: hill_pd needs {hold:.1e} m/s^2 to hold "
                                    f"{pk.target_separation_km[0]:g} km, more than its thruster's {accel_max:.1e} m/s^2 "
                                    "-- use mean_oe or drift_orbit", "formation.hill_pd_hold",
                                    actual=f"{hold:.1e} m/s^2", limit=f"{accel_max:.1e} m/s^2"))
            continue
        times = np.array([0.0, 1.0])  # [s] velocity by difference
        rc, rd = _positions(chief_elements, times, False), _positions(follower_elements, times, False)
        x_hat = rc[0] / np.linalg.norm(rc[0])
        z_hat = np.cross(rc[0], rc[1] - rc[0])
        z_hat /= np.linalg.norm(z_hat)
        offset = rd[0] - rc[0]
        rho = np.array([offset @ x_hat, offset @ np.cross(z_hat, x_hat), offset @ z_hat])  # [m] Hill frame
        command = pk.hill_position_gain * float(np.linalg.norm(rho - reference))  # [m/s^2]
        if command > accel_max:
            warnings.append(Finding(f"{sc.name}: hill_pd starts {np.linalg.norm(rho - reference) / 1e3:.2f} km off "
                                    f"its reference and asks for {command:.1e} m/s^2, more than the thruster's "
                                    f"{accel_max:.1e} m/s^2 -- a saturated PD law can diverge",
                                    "formation.hill_pd_start", actual=f"{command:.1e} m/s^2",
                                    limit=f"{accel_max:.1e} m/s^2"))
    return warnings


# [-] flight-software steps per (bound/step)^2 that the navigation errors
# take, after starting from zero, to spread to 90 % of their usual size.
# Measured with Basilisk's simpleNav (40 seeds x 3 axes for each of the
# bound/step ratios 5, 10, 20 and 50): 0.30 to 0.41; the largest is used.
_NAV_BUILD_UP_STEPS = 0.41
_NAV_PREFIXES = ("attitude", "rate", "sun", "position", "velocity")


def _navigation_restart_warnings(scenario) -> list[str]:
    """A run split into segments restarts each segment's navigation
    errors at zero: Basilisk keeps simpleNav's error state private and
    clears it at every Reset, so it cannot be carried over."""
    from .long_run import needs_segments, segment_lengths_s

    if not needs_segments(scenario):
        return []
    restarts = len(segment_lengths_s(scenario)) - 1
    step_s = scenario.sim_settings.dynamics_task_rate_s  # [s] simpleNav runs every dynamics step
    warnings = []
    for sc in scenario.spacecraft:
        nav = sc.navigation_error
        if nav is None or not nav.any_error:
            continue
        ratio = max(bound / step for step, bound in (nav.channel(p) for p in _NAV_PREFIXES) if step > 0.0)
        build_up_s = _NAV_BUILD_UP_STEPS * ratio ** 2 * step_s  # [s]
        took = format_elapsed(build_up_s)
        warnings.append(Finding(f"{sc.name}: navigation errors restart at zero at each of the {restarts} segment "
                                f"starts, then take about {took} to build up again", "navigation.restart",
                                actual=f"{restarts} restarts"))
    return warnings


def _docking_warnings(scenario) -> list[Finding]:
    """The dockings (``engine.docking.findings`` and ``engine.approach.findings``)."""
    if not scenario.dockings:
        return []
    from . import approach, docking

    return [*docking.findings(scenario), *approach.findings(scenario)]


def _payload_warnings(scenario) -> list[Finding]:
    """The instruments and heat sources that no longer have the values of their payload (payloads.pass_on)."""
    if scenario.payloads is None:
        return []
    from ..payloads import pass_on

    return [Finding(note, "payloads.other_values") for note in pass_on.differences(scenario)]


def _arm_warnings(sc, scenario) -> list[Finding]:
    """The arms and booms (engine.arms): a dynamics step that the run
    refuses, one that is long for a motor, and moves the run cuts off."""
    from . import arms, solar_arrays

    step_s = float(scenario.sim_settings.dynamics_task_rate_s)
    longest_s = arms.longest_step(sc, solar_arrays.hub_mass_kg(sc))
    if step_s > longest_s:  # the run refuses it (decision MB-5)
        found = [Finding(arms.step_problem(sc.name, step_s, longest_s), "arms.step_too_large")]
    else:
        found = [Finding(note, "arms.coarse_step") for note in arms.step_notes(sc, step_s)]
    run_s = float(scenario.sim_settings.duration_days) * 86400.0  # [s]
    return found + [Finding(note, "arms.late_move") for note in arms.late_moves(sc, run_s)]


def _sun_missing_warnings(sc, scenario) -> list[Finding]:
    """What needs the Sun's position in a scenario that does not track the
    Sun (a third body, or the central body): a coarse sun sensor, which the
    run refuses, and Sun pointing, whose guidance then never turns the
    spacecraft."""
    gravity = scenario.gravity
    if "sun" in gravity.third_body_perturbers or gravity.central_body == "sun":
        return []
    found = []
    css = [s.name for s in sc.sensors if s.kind == "coarse_sun_sensor"]
    if css:
        found.append(Finding(f"{sc.name}: the coarse sun sensor {css[0]!r} needs the Sun's position, so the run stops "
                             "before it starts -- add the Sun to the third bodies (gravity.third_body_perturbers)",
                             "sensors.sun_missing"))
    if sc.fsw_mode == "sunSafePoint":
        found.append(Finding(f"{sc.name}: Sun pointing has no Sun direction, so the spacecraft never turns to the Sun "
                             "-- add the Sun to the third bodies (gravity.third_body_perturbers)",
                             "attitude.sun_missing"))
    return found


def _spacecraft_warnings(sc, scenario=None) -> list[str]:
    warnings = []
    axis = _sun_axis(sc)
    css = [s for s in sc.sensors if s.kind == "coarse_sun_sensor"]
    if scenario is not None:
        warnings += _sun_missing_warnings(sc, scenario)
    if sc.actuators and sc.fsw_mode is None:  # the run refuses it (engine.service, _build_attitude)
        warnings.append(Finding(f"{sc.name}: it has actuators but no attitude mode (fsw_mode) to command them, so the "
                                "run stops before it starts -- choose an attitude mode, or remove the actuators",
                                "attitude.no_mode"))
    if axis is not None and css and np.linalg.norm(axis) > 0:
        axis = axis / np.linalg.norm(axis)

        def facing(sensor):
            normal = np.array(sensor.params.get("nHat_B", [0.0, 0.0, 0.0]), dtype=float)
            norm = np.linalg.norm(normal)
            return norm > 0 and float(np.dot(normal / norm, axis)) > rule("css_facing_min_cosine", scenario)

        if not any(facing(s) for s in css):
            warnings.append(Finding(f"{sc.name}: no sun sensor faces the Sun-pointing axis, so none sees the Sun "
                                    "once pointed", "sensors.sun_sensor_facing",
                                    limit=f"cosine above {rule('css_facing_min_cosine', scenario):g}"))
    if sc.facets and not (sc.enable_drag or sc.enable_srp):
        warnings.append(Finding(f"{sc.name}: its facets are unused -- they only shape drag and SRP, and both are "
                                "off", "facets.unused"))
    error = sc.navigation_error
    if error is not None and error.blinded_drift_deg_h > 0.0:
        from .blinded_navigation import trackers_of

        if not trackers_of(sc):  # engine.blinded_navigation: no tracker can be blinded, so the drift never starts
            warnings.append(Finding(f"{sc.name}: the drift while blinded has no effect -- no star tracker has a "
                                    "mount boresight and an exclusion angle", "navigation.blinding_no_tracker"))
    gyros = [a.params for a in sc.actuators if a.kind == "control_moment_gyro"]
    if gyros and scenario is not None:  # engine.cmg: the run refuses a longer step (decision ATM-7)
        from .cmg import largest_step
        from .solar_arrays import fsw_inertia_kg_m2

        try:
            largest = largest_step(gyros, fsw_inertia_kg_m2(sc))
        except (KeyError, TypeError, ValueError):
            largest = float("inf")
        step = float(scenario.sim_settings.dynamics_task_rate_s)
        if step > largest:
            warnings.append(Finding(f"{sc.name}: the control moment gyros need a dynamics step of at most "
                                    f"{largest:.3g} s (it is {step:g} s)", "attitude.cmg_step_too_large"))
    if scenario is not None and all_segments(sc):
        warnings += _arm_warnings(sc, scenario)
    sk = sc.station_keeping
    if sk is not None and not sc.enable_drag and sc.phasing_keeping is None:
        warnings.append(Finding(f"{sc.name}: with drag off its average altitude barely drifts, so the "
                                f"{sk.deadband_km:g} km deadband may never trip", "station_keeping.no_drag"))
    return warnings
