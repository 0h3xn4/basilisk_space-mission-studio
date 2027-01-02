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
"""A case flown at its own epoch, beta angle or attitude (thermal review
R6, TH-04, decisions TW-06 to TW-09).

Version 1's cases all shared the run's orbit, epoch and attitude, so the
"hot" case had the run's beta angle. A case of version 3 can name an
``epoch_utc``, the year's ``highest`` or ``lowest`` |beta|
(``beta_extreme``), a ``beta_target_deg`` or an ``attitude`` mode. For
such a case the analysis runs a short pass of the spacecraft alone, with
Basilisk, as the run does (one and a half orbits to two orbits; decision
TW-07), and builds the case's environment from it
(``thermal.environment.build``):

- the orbit: the spacecraft's initial elements (its ``classical_elements``,
  or those of the run's first state), with the node and the argument of
  periapsis moved by their J2 drift from the run's epoch to the case's
  (a Sun-synchronous orbit keeps its local time), and the anomaly kept;
- the epoch: the case's, or the epoch of the year after the run's epoch
  whose beta angle is the highest or lowest |beta| or nearest the target
  (:func:`beta_over_year`, 6-hour steps, the node's J2 drift and the
  Astronomical Almanac's Sun);
- the attitude: the case's FSW mode, else the run's.

The pass leaves out what does not belong to one spacecraft flying a few
orbits: the other spacecraft, the Mission Sequence, the operations plan,
the Monte Carlo and the formation controllers. Earth only (decision
TW-09): the beta search and the drift use Earth's constants.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

from ..constants import CENTRAL_BODY_EQUATORIAL_RADIUS_KM, CENTRAL_BODY_J2, EARTH_GM_M3_S2
from ..schema import firmware as firmware_schema
from ..schema.epochs import parse_epoch_utc
from . import progress as monitoring

YEAR_DAYS = 365.25  # [day] the span the beta search covers, from the run's epoch
_SEARCH_STEP_H = 6.0  # [h] the beta search's step
_REFINE_STEP_MIN = 10.0  # [min] the step of the search around the best 6-hour sample
_LEAST_ORBITS = 1.5  # [-] a pass is at least this long (the periodic start needs one orbit)
_MOST_ORBITS = 2.0  # [-] and at most this, unless the run was shorter


class CaseRunError(ValueError):
    """A case's own pass cannot be flown, saying why."""


@dataclass
class Elements:
    """Classical elements at the run's epoch (SI units, radians)."""

    a_m: float  # [m]
    e: float  # [-]
    i_rad: float  # [rad]
    raan_rad: float  # [rad]
    argp_rad: float  # [rad]
    nu_rad: float  # [rad] true anomaly

    def drift_rad_s(self, central_body: str = "earth") -> tuple[float, float]:
        """``(node rate, argument of periapsis rate)`` [rad/s] from J2
        (Vallado, Fundamentals of Astrodynamics, eq. 9-41)."""
        radius = CENTRAL_BODY_EQUATORIAL_RADIUS_KM[central_body] * 1000.0  # [m]
        j2 = CENTRAL_BODY_J2[central_body]
        n = math.sqrt(EARTH_GM_M3_S2 / self.a_m ** 3)  # [rad/s]
        p = self.a_m * (1.0 - self.e ** 2)  # [m]
        factor = n * j2 * (radius / p) ** 2
        cos_i = math.cos(self.i_rad)
        return -1.5 * factor * cos_i, 0.75 * factor * (5.0 * cos_i ** 2 - 1.0)

    def at(self, seconds: float) -> Elements:
        """The elements ``seconds`` after the run's epoch: node and argument
        of periapsis moved by their J2 drift, the rest kept."""
        raan_rate, argp_rate = self.drift_rad_s()
        return Elements(self.a_m, self.e, self.i_rad, (self.raan_rad + raan_rate * seconds) % (2.0 * math.pi),
                        (self.argp_rad + argp_rate * seconds) % (2.0 * math.pi), self.nu_rad)


def initial_elements(spacecraft, result=None) -> Elements:
    """The spacecraft's elements at the run's epoch: its orbit's
    ``classical_elements``, else those of the run's first recorded state."""
    orbit = spacecraft.orbit
    if orbit.type == "classical_elements":
        if orbit.anomaly_type == "true":
            nu = math.radians(orbit.true_anomaly_deg)
        else:
            nu = _true_from_mean(math.radians(orbit.mean_anomaly_deg), orbit.eccentricity)
        return Elements(orbit.semi_major_axis_km * 1000.0, orbit.eccentricity, math.radians(orbit.inclination_deg),
                        math.radians(orbit.raan_deg), math.radians(orbit.arg_periapsis_deg), nu)
    if result is None:
        raise CaseRunError(f"{spacecraft.name}: its orbit is given as {orbit.type}; the run's first state is needed")
    position = result.series.get(f"{spacecraft.name}.position_N")
    velocity = result.series.get(f"{spacecraft.name}.velocity_N")
    central = result.series.get("ephemeris.earth.position_N")
    if position is None or velocity is None:
        raise CaseRunError(f"{spacecraft.name}: the run did not record the position and velocity")
    r = np.asarray(position.data, dtype=float)[0]
    v = np.asarray(velocity.data, dtype=float)[0]
    if central is not None:
        c = np.asarray(central.data, dtype=float)
        t = np.asarray(central.time_s, dtype=float)
        r = r - c[0]
        if len(t) > 1:
            v = v - (c[1] - c[0]) / (t[1] - t[0])
    return _elements_from_state(r, v)


def _true_from_mean(mean: float, e: float) -> float:
    eccentric = mean
    for _ in range(50):
        step = (eccentric - e * math.sin(eccentric) - mean) / (1.0 - e * math.cos(eccentric))
        eccentric -= step
        if abs(step) < 1.0e-13:
            break
    return 2.0 * math.atan2(math.sqrt(1.0 + e) * math.sin(eccentric / 2.0),
                            math.sqrt(1.0 - e) * math.cos(eccentric / 2.0))


def _elements_from_state(r: np.ndarray, v: np.ndarray) -> Elements:
    """Classical elements of an Earth orbit from an inertial state (SI)."""
    mu = EARTH_GM_M3_S2
    h = np.cross(r, v)
    node = np.cross([0.0, 0.0, 1.0], h)
    radius, speed = float(np.linalg.norm(r)), float(np.linalg.norm(v))
    e_vec = ((speed ** 2 - mu / radius) * r - float(r @ v) * v) / mu
    e = float(np.linalg.norm(e_vec))
    a = 1.0 / (2.0 / radius - speed ** 2 / mu)
    i = math.acos(max(-1.0, min(1.0, h[2] / np.linalg.norm(h))))
    n_norm = float(np.linalg.norm(node))
    raan = math.atan2(node[1], node[0]) % (2.0 * math.pi) if n_norm > 1.0e-9 else 0.0
    reference = node / n_norm if n_norm > 1.0e-9 else np.array([1.0, 0.0, 0.0])
    if e > 1.0e-9:
        argp = math.atan2(float(np.cross(reference, e_vec) @ h) / np.linalg.norm(h), float(reference @ e_vec))
        nu = math.atan2(float(np.cross(e_vec, r) @ h) / np.linalg.norm(h), float(e_vec @ r))
    else:  # circular: the anomaly from the node
        argp = 0.0
        nu = math.atan2(float(np.cross(reference, r) @ h) / np.linalg.norm(h), float(reference @ r))
    return Elements(a, e, i, raan, argp % (2.0 * math.pi), nu % (2.0 * math.pi))


def beta_deg(elements: Elements, epoch: datetime, seconds: np.ndarray) -> np.ndarray:
    """The beta angle [deg] (the Sun's elevation above the orbit plane) at
    ``seconds`` after ``epoch``, the node moved by its J2 drift."""
    from ..engine.scene3d import julian_date, sun_direction_eci

    seconds = np.asarray(seconds, dtype=float)
    raan_rate, _ = elements.drift_rad_s()
    raan = elements.raan_rad + raan_rate * seconds
    sin_i, cos_i = math.sin(elements.i_rad), math.cos(elements.i_rad)
    normal = np.column_stack([np.sin(raan) * sin_i, -np.cos(raan) * sin_i, np.full(len(seconds), cos_i)])
    sun = sun_direction_eci(julian_date(epoch, seconds))
    return np.degrees(np.arcsin(np.clip(np.einsum("ij,ij->i", normal, sun), -1.0, 1.0)))


def beta_over_year(elements: Elements, epoch: datetime) -> tuple[np.ndarray, np.ndarray]:
    """``(seconds after epoch, beta [deg])`` over a year, every 6 hours."""
    seconds = np.arange(0.0, YEAR_DAYS * 86400.0 + 1.0, _SEARCH_STEP_H * 3600.0)  # [s]
    return seconds, beta_deg(elements, epoch, seconds)


def _best(elements: Elements, epoch: datetime, score) -> float:
    """The time [s] after ``epoch`` within the year that minimises
    ``score(beta)``: the best 6-hourly sample, refined every 10 minutes."""
    seconds, beta = beta_over_year(elements, epoch)
    first = float(seconds[int(np.argmin(score(beta)))])
    window = np.arange(max(0.0, first - _SEARCH_STEP_H * 3600.0),
                       min(YEAR_DAYS * 86400.0, first + _SEARCH_STEP_H * 3600.0) + 1.0, _REFINE_STEP_MIN * 60.0)
    return float(window[int(np.argmin(score(beta_deg(elements, epoch, window))))])


@dataclass
class CaseFlight:
    """Where and how a case is flown (module docstring)."""

    epoch: datetime  # UTC
    attitude: str  # the FSW mode flown ("" the run's)
    beta_deg: float  # [deg] the beta angle at the epoch
    how: str  # a note: why this epoch

    @property
    def key(self) -> tuple:
        return self.epoch.isoformat(timespec="seconds"), self.attitude


def flight(case, scenario, spacecraft, result=None) -> CaseFlight:
    """The :class:`CaseFlight` of a case of version 3."""
    if scenario.gravity.central_body != "earth":
        raise CaseRunError(f"case {case.name!r}: a case's epoch, beta angle or attitude needs Earth as the central "
                           f"body, not {scenario.gravity.central_body!r} (decision TW-09)")
    run_epoch = parse_epoch_utc(scenario.epoch_utc)
    elements = initial_elements(spacecraft, result)
    if case.epoch_utc:
        epoch = parse_epoch_utc(case.epoch_utc)
        how = f"epoch {epoch.isoformat(timespec='seconds')}Z as set"
    elif case.beta_extreme or case.beta_target_deg is not None:
        if case.beta_extreme == "highest":
            offset = _best(elements, run_epoch, lambda b: -np.abs(b))
            wanted = "the year's highest |beta|"
        elif case.beta_extreme == "lowest":
            offset = _best(elements, run_epoch, np.abs)
            wanted = "the year's lowest |beta|"
        else:
            target = float(case.beta_target_deg)
            offset = _best(elements, run_epoch, lambda b: np.abs(b - target))
            wanted = f"the beta nearest {target:g} deg"
        epoch = run_epoch + timedelta(seconds=round(offset / 60.0) * 60.0)
        how = (f"epoch {epoch.isoformat(timespec='seconds')}Z, {wanted} in the year after the run's epoch "
               f"(6-hour search refined to 10 minutes)")
    else:
        epoch = run_epoch
        how = "the run's epoch"
    seconds = (epoch - run_epoch).total_seconds()
    beta = float(beta_deg(elements, run_epoch, np.array([seconds]))[0])
    attitude = case.attitude
    if attitude:
        how += f", attitude {attitude}"
    return CaseFlight(epoch, attitude, beta, how)


def flight_scenario(scenario, sc_name: str, case_flight: CaseFlight, period_s: float, result=None):
    """The scenario of a case's own pass (module docstring)."""
    flown = copy.deepcopy(scenario)
    spacecraft = next(sc for sc in flown.spacecraft if sc.name == sc_name)
    run_epoch = parse_epoch_utc(scenario.epoch_utc)
    seconds = (case_flight.epoch - run_epoch).total_seconds()
    if abs(seconds) > 0.5:
        from ..schema.scenario import OrbitIC

        moved = initial_elements(next(sc for sc in scenario.spacecraft if sc.name == sc_name), result).at(seconds)
        spacecraft.orbit = OrbitIC("classical_elements", semi_major_axis_km=moved.a_m / 1000.0,
                                   eccentricity=moved.e, inclination_deg=math.degrees(moved.i_rad),
                                   raan_deg=math.degrees(moved.raan_rad), arg_periapsis_deg=math.degrees(moved.argp_rad),
                                   anomaly_type="true", true_anomaly_deg=math.degrees(moved.nu_rad))
        flown.epoch_utc = case_flight.epoch.isoformat(timespec="seconds")
    if case_flight.attitude and case_flight.attitude != spacecraft.fsw_mode:
        spacecraft.fsw_mode = case_flight.attitude
        spacecraft.fsw_params = {}
    for name in ("roe_formation", "phasing_keeping"):
        if getattr(spacecraft, name, None) is not None:
            setattr(spacecraft, name, None)
    flown.spacecraft = [spacecraft]
    flown.mission_sequence = []
    flown.operations = None
    flown.fsw_exports = []
    flown.monte_carlo = type(flown.monte_carlo)()
    run_days = scenario.sim_settings.duration_days
    orbits = period_s / 86400.0  # [day] per orbit
    flown.sim_settings.duration_days = max(_LEAST_ORBITS * orbits, min(run_days, _MOST_ORBITS * orbits))
    firmware_schema.cut_to_duration(flown)
    return flown


def _run(scenario):
    """Run a case's pass: the spacecraft alone, no Mission Sequence
    (:func:`flight_scenario`), so the simulation service alone, as
    ``api.run`` runs such a scenario."""
    from ..engine.service import SimulationService

    return SimulationService(scenario).run()


def fly(prepared, case, progress=None):
    """The environment of ``case`` flown on its own pass, from the cache of
    ``prepared`` when an earlier case flew the same epoch and attitude:
    ``(Environment, CaseFlight)``."""
    from . import environment

    sc = prepared.spacecraft
    if prepared.result is None:
        raise CaseRunError(f"case {case.name!r}: its own pass needs the run")
    case_flight = flight(case, prepared.scenario, sc, prepared.result)
    cached = prepared.flights.get(case_flight.key)
    if cached is not None:
        return cached, case_flight
    scenario = flight_scenario(prepared.scenario, sc.name, case_flight, prepared.environment.period_s,
                               prepared.result)
    if progress is not None:
        progress(f"flying the {case.name} case at {case_flight.epoch.isoformat(timespec='minutes')}Z")
    monitoring.report(monitoring.STAGE, f"flying the case's own orbit and attitude pass at "
                      f"{case_flight.epoch.isoformat(timespec='minutes')}Z (Basilisk)")
    try:
        scenario.validate()
        result = _run(scenario)
        env = environment.build(result, sc.name, scenario.gravity.central_body, prepared.geometry.facets,
                                arrays=prepared.geometry.arrays)
    except Exception as exc:  # noqa: BLE001 -- any failure of the pass, said with the case's name
        raise CaseRunError(f"case {case.name!r}: its own orbit and attitude pass failed: {exc}") from exc
    prepared.flights[case_flight.key] = env
    return env, case_flight
