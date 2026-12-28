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

"""Orbital lifetime: how long until drag brings an Earth orbit down.

Simulating decades of decay step by step would take hours, so this
follows the orbit's mean elements instead, one orbit-averaged drag step
at a time:

* the drag on a ring of points spread evenly around the orbit (in mean
  anomaly, so the average is a time average) changes the semi-major axis
  and eccentricity vector (Gauss's equations in vector form);
* J2 turns the node and perigee at their secular rates;
* steps are at most a day, shorter as the orbit nears re-entry.

Density comes from the scenario's own model: Basilisk's ``msisAtmosphere``
(NRLMSISE-00) driven by ``spaceWeatherData`` from the same space-weather
file a simulation would use, GMAT's Jacchia-Roberts (``engine.jacchia_roberts``)
from that file, or Basilisk's exponential model. Drag acts on
the velocity relative to an atmosphere turning with the Earth, as in the
simulations (``zeroWindModel``).

Re-entry is taken as the perigee reaching ``lifetime.reentry_altitude_km``
(120 km); below that an orbit lasts days at most. That value, the step
control, the drag ring and the disposal rules are named parameters
(config.parameters, "lifetime"): :func:`rule` gives the one in effect.

:func:`drag_makeup` uses the same drag model the other way round: the
delta-V a station keeper spends holding an orbit against drag over a
window, for propellant budgets at other launch dates.

Limits: Earth only; sphere (cannonball) drag, or the tumbling-average area
of the facets (sum of facet areas / 4, exact for a convex body); no solar
radiation pressure, third bodies or higher harmonics, which matter little
for orbits that decay within decades. Compared with full Basilisk decay
runs in ``tests/test_lifetime.py``.
"""

from __future__ import annotations

import dataclasses
import math
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime, timedelta, UTC
from collections.abc import Callable

import numpy as np

from .. import constants
from ..schema.epochs import parse_epoch_utc
from . import geodesy
from .findings import Finding
from .mean_elements import cl_mean_osc_map
from .trace import Quantity, Trace

# Basilisk's own Earth constants, the one set (spacemissionstudio.constants)
MU_EARTH_M3_S2 = constants.EARTH_GM_M3_S2  # [m^3/s^2]
REQ_EARTH_M = constants.EARTH_EQUATORIAL_RADIUS_M  # [m]
J2_EARTH = constants.EARTH_J2  # [-]
OMEGA_EARTH_RAD_S = constants.EARTH_ROTATION_RAD_S  # [rad/s]

# The farthest a lifetime looks ahead: the GUI's limit, now the CLI's and
# this module's too (1e6 years overflowed the date, audit R6).
MAX_HORIZON_YEARS = 100.0  # [year]


def rule(name: str, scenario=None):
    """The value of ``lifetime.<name>`` in effect for ``scenario``
    (config.parameters): the re-entry perigee, the decay's step control
    and drag ring, the disposal rules and the estimate's defaults."""
    from ..config import registry

    return registry.value(f"lifetime.{name}", scenario)


def disposal_rules(scenario=None) -> list[tuple[float, str, str]]:
    """(years [year], label, record key) of the disposal rules a lifetime is
    checked against, as in effect for ``scenario``: ESA's Zero Debris
    approach (5 years) and the IADC guideline (25 years)."""
    zero_debris, iadc = rule("zero_debris_years", scenario), rule("iadc_years", scenario)
    return [(zero_debris, f"{zero_debris:g}-year rule", f"zero_debris_{zero_debris:g}_year_rule"),
            (iadc, f"{iadc:g}-year guideline", f"iadc_{iadc:g}_year_guideline")]


class LifetimeError(Exception):
    """A lifetime this module cannot estimate (e.g. no drag model)."""


@dataclass
class MeanOrbit:
    """Mean classical elements; angles in radians."""

    semi_major_axis_m: float
    eccentricity: float
    inclination_rad: float
    raan_rad: float
    arg_periapsis_rad: float

    @property
    def perigee_altitude_km(self) -> float:
        return (self.semi_major_axis_m * (1.0 - self.eccentricity) - REQ_EARTH_M) / 1e3

    @property
    def apogee_altitude_km(self) -> float:
        return (self.semi_major_axis_m * (1.0 + self.eccentricity) - REQ_EARTH_M) / 1e3

    @property
    def period_s(self) -> float:
        return 2.0 * math.pi * math.sqrt(self.semi_major_axis_m ** 3 / MU_EARTH_M3_S2)


@dataclass
class LifetimeResult:
    reentered: bool
    lifetime_s: float  # [s] to re-entry, or the horizon when not re-entered
    time_s: np.ndarray  # [s] since the start
    perigee_altitude_km: np.ndarray  # [km]
    apogee_altitude_km: np.ndarray  # [km]
    start_utc: datetime
    warnings: list[str] = field(default_factory=list)
    horizon_years: float | None = None  # [year] how far it looked (less than asked where the data ends)

    @property
    def lifetime_years(self) -> float:
        return self.lifetime_s / (365.25 * 86400.0)

    @property
    def reentry_utc(self) -> datetime | None:
        return self.start_utc + timedelta(seconds=self.lifetime_s) if self.reentered else None

    def meets(self, years: float) -> bool:
        """Re-enters within ``years`` of the start."""
        return self.reentered and self.lifetime_years <= years

    def known(self, years: float) -> bool:
        """Whether :meth:`meets` is decided for ``years``: re-entered, or
        looked at least that far ahead."""
        return self.reentered or (self.horizon_years is not None and self.horizon_years >= years)


def _perifocal_axes(orbit: MeanOrbit):
    """Unit vectors to perigee (p) and 90 deg ahead in the orbit plane (q)."""
    cO, sO = math.cos(orbit.raan_rad), math.sin(orbit.raan_rad)
    cw, sw = math.cos(orbit.arg_periapsis_rad), math.sin(orbit.arg_periapsis_rad)
    ci, si = math.cos(orbit.inclination_rad), math.sin(orbit.inclination_rad)
    p = np.array([cO * cw - sO * sw * ci, sO * cw + cO * sw * ci, sw * si])
    q = np.array([-cO * sw - sO * cw * ci, -sO * sw + cO * cw * ci, cw * si])
    return p, q


def ring_states(orbit: MeanOrbit, points: int | None = None):
    """Positions and velocities [m, m/s] at ``points`` evenly spaced mean
    anomalies, shape (points, 3) each, with J2's short-period terms added
    back (Basilisk's ``clMeanOscMap``, mean -> osculating). Without them
    the ring sits several km below the real path (4.6 km at 300 km), and
    the density there is ~12% too high."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.utilities import orbitalMotion

    points = rule("ring_points") if points is None else points
    eccentricity = max(orbit.eccentricity, 1e-7)  # clMeanOscMap divides by e
    r = np.empty((points, 3))
    v = np.empty((points, 3))
    for k in range(points):
        mean = orbitalMotion.ClassicElements()
        mean.a, mean.e, mean.i = orbit.semi_major_axis_m, eccentricity, orbit.inclination_rad
        mean.Omega, mean.omega = orbit.raan_rad, orbit.arg_periapsis_rad
        mean.f = orbitalMotion.E2f(orbitalMotion.M2E(2.0 * math.pi * k / points, eccentricity), eccentricity)
        osculating = orbitalMotion.ClassicElements()
        cl_mean_osc_map(REQ_EARTH_M, J2_EARTH, mean, osculating, 1)
        r[k], v[k] = orbitalMotion.elem2rv(MU_EARTH_M3_S2, osculating)
    return r, v


def mean_orbit_from_state(r_m, v_m_s) -> MeanOrbit:
    """Mean elements (Basilisk's ``clMeanOscMap``, J2 short-period terms
    removed; finite at the critical inclination, :mod:`.mean_elements`)
    from an inertial position and velocity [m, m/s]."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.utilities import orbitalMotion

    osculating = orbitalMotion.rv2elem(MU_EARTH_M3_S2, np.asarray(r_m, dtype=float), np.asarray(v_m_s, dtype=float))
    osculating.i = min(max(osculating.i, 1e-9), math.pi - 1e-9)  # clMeanOscMap divides by tan(i)
    mean = orbitalMotion.ClassicElements()
    cl_mean_osc_map(REQ_EARTH_M, J2_EARTH, osculating, mean, -1)
    return MeanOrbit(mean.a, max(mean.e, 0.0), mean.i, mean.Omega, mean.omega)


def _gmst_rad(when_utc: datetime) -> float:
    """Greenwich mean sidereal angle [rad] (UT1 taken as UTC)."""
    days = (when_utc - datetime(2000, 1, 1, 12)).total_seconds() / 86400.0
    return math.radians((280.46061837 + 360.98564736629 * days) % 360.0)


DensityModel = Callable[[float, np.ndarray], np.ndarray]  # (seconds since start, r_N (n, 3) [m]) -> [kg/m^3]


class MsisDensity:
    """NRLMSISE-00 density from Basilisk's ``msisAtmosphere``, driven by
    ``spaceWeatherData`` reading ``space_weather_path``. Times are seconds
    after ``start_utc``; both modules take elapsed nanoseconds directly,
    so decades are fine (no ``nanoToSec()`` involved). ``data_files``: the
    records (:func:`..dependencies.file_record`) of the real data that file
    was built from, for the provenance of what uses it."""

    def __init__(self, space_weather_path, start_utc: datetime, points: int,
                 data_files: dict | None = None):
        import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
        from Basilisk.architecture import messaging
        from Basilisk.simulation import msisAtmosphere, spaceWeatherData

        self.start_utc = start_utc
        self.points = points
        self.data_files = dict(data_files or {})
        self._messaging = messaging
        self._epoch_msg = messaging.EpochMsg()
        epoch = messaging.EpochMsgPayload()
        epoch.year, epoch.month, epoch.day = start_utc.year, start_utc.month, start_utc.day
        epoch.hours, epoch.minutes = start_utc.hour, start_utc.minute
        epoch.seconds = float(start_utc.second)  # [s] whole seconds: MSIS reads an integer
        self._epoch_msg.write(epoch)
        self._weather = spaceWeatherData.SpaceWeatherData()
        self._weather.loadSpaceWeatherFile(str(space_weather_path))
        self._weather.epochInMsg.subscribeTo(self._epoch_msg)
        self._atmosphere = msisAtmosphere.MsisAtmosphere()
        self._atmosphere.epochInMsg.subscribeTo(self._epoch_msg)
        self._planet_msg = messaging.SpicePlanetStateMsg()
        self._atmosphere.planetPosInMsg.subscribeTo(self._planet_msg)
        self._state_msgs = [messaging.SCStatesMsg() for _ in range(points)]
        for msg in self._state_msgs:
            self._atmosphere.addSpacecraftToModel(msg)
        for index in range(23):  # fixed count of space-weather messages msisAtmosphere reads
            self._atmosphere.swDataInMsgs[index].subscribeTo(self._weather.swDataOutMsgs[index])
        self._write_inputs(0.0, np.zeros((points, 3)) + [REQ_EARTH_M + 4e5, 0.0, 0.0])
        self._weather.Reset(0)
        self._atmosphere.Reset(0)

    def _write_inputs(self, t_s: float, r_m: np.ndarray) -> None:
        planet = self._messaging.SpicePlanetStateMsgPayload()
        angle = _gmst_rad(self.start_utc + timedelta(seconds=t_s))
        c, s = math.cos(angle), math.sin(angle)
        planet.J20002Pfix = [[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]
        self._planet_msg.write(planet)
        for msg, position in zip(self._state_msgs, r_m):
            state = self._messaging.SCStatesMsgPayload()
            # geodetic altitude and latitude, as the simulation's atmosphere sees them (engine.geodetic_atmosphere)
            proxy = geodesy.atmosphere_proxy_position(position, planet.J20002Pfix, self._atmosphere.planetRadius)
            state.r_BN_N = [float(v) for v in proxy]
            msg.write(state)

    def __call__(self, t_s: float, r_m: np.ndarray) -> np.ndarray:
        self._write_inputs(t_s, r_m)
        nanos = int(round(t_s * 1e9))
        self._weather.UpdateState(nanos)
        self._atmosphere.UpdateState(nanos)
        return np.array([self._atmosphere.envOutMsgs[k].read().neutralDensity for k in range(len(r_m))])


class JacchiaRobertsDensity:
    """GMAT's Jacchia-Roberts density (``engine.jacchia_roberts``), from
    the space-weather CSV at ``space_weather_path``. The Sun's direction is
    the Astronomical Almanac's formula, the Earth turns at GMST (UT1 taken
    as UTC), as for :class:`MsisDensity`."""

    def __init__(self, space_weather_path, start_utc: datetime, data_files: dict | None = None):
        from . import jacchia_roberts

        self.start_utc = start_utc
        self.data_files = dict(data_files or {})
        self._jr = jacchia_roberts
        self._weather = jacchia_roberts.SpaceWeather.load(space_weather_path)

    def __call__(self, t_s: float, r_m: np.ndarray) -> np.ndarray:
        when = self.start_utc + timedelta(seconds=t_s)
        angle = _gmst_rad(when)
        c, s = math.cos(angle), math.sin(angle)
        dcm = np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])
        sun = dcm @ np.asarray(self._jr.sun_direction_eci(when))
        return np.array([self._jr.density_at(dcm @ np.asarray(r, dtype=float), sun, when, self._weather).density_kg_m3
                         for r in np.atleast_2d(r_m)])


def exponential_density(t_s: float, r_m: np.ndarray) -> np.ndarray:
    """Basilisk's exponential Earth atmosphere, as
    ``simSetPlanetEnvironment.exponentialAtmosphere(module, "earth")`` sets
    it up (1.217 kg/m^3 at the surface, 8.5 km scale height)."""
    altitude_m = np.array([geodesy.pcpf_to_geodetic(r)[2] for r in np.atleast_2d(r_m)])  # [m] geodetic
    return 1.217 * np.exp(-altitude_m / 8500.0)  # [kg/m^3]


class TabularDensity:
    """One of the published profiles a run's tabular atmosphere uses
    (engine.atmosphere_tables), at the geodetic altitude, interpolated
    linearly as Basilisk's TabularAtmosphere does; 0 outside the table.
    ``data_files``: the table's record, for the provenance."""

    def __init__(self, table_name: str, user_path=None):
        from .. import dependencies
        from . import atmosphere_tables, kernels

        if table_name == atmosphere_tables.USER:  # a table of your own (decision AT-1)
            try:
                altitudes_m, densities, _temperatures = atmosphere_tables.load_user(user_path)
            except atmosphere_tables.UserTableError as exc:
                raise LifetimeError(str(exc)) from None
            path = user_path
            self.table = None
            self.title = f"your table {Path(str(user_path)).name}"
        else:
            path = kernels.cached_path(atmosphere_tables.data_file(table_name))
            altitudes_m, densities, _temperatures = atmosphere_tables.load(table_name, path)
            self.table = atmosphere_tables.table(table_name)
            self.title = self.table.title
        self.altitudes_m = np.asarray(altitudes_m, dtype=float)  # [m]
        self.densities = np.asarray(densities, dtype=float)  # [kg/m^3]
        self.top_km = float(self.altitudes_m[-1]) / 1000.0  # [km]
        self.data_files = {"atmosphere_table": dependencies.file_record(path)}

    def __call__(self, t_s: float, r_m: np.ndarray) -> np.ndarray:
        altitude_m = np.array([geodesy.pcpf_to_geodetic(r)[2] for r in np.atleast_2d(r_m)])  # [m] geodetic
        return np.interp(altitude_m, self.altitudes_m, self.densities, left=0.0, right=0.0)  # [kg/m^3]


def _drag_rates(orbit: MeanOrbit, t_s: float, ballistic_m2_kg: float, density: DensityModel, points: int):
    """Orbit-averaged da/dt [m/s] and d(eccentricity vector)/dt [1/s] from
    drag, ``ballistic_m2_kg`` = Cd * A / m, over ``points`` around the
    orbit (the density's own, when it was built for a number of them)."""
    r, v = ring_states(orbit, getattr(density, "points", points))
    omega = np.array([0.0, 0.0, OMEGA_EARTH_RAD_S])
    v_rel = v - np.cross(omega, r)
    rho = density(t_s, r)
    accel = -0.5 * ballistic_m2_kg * (rho * np.linalg.norm(v_rel, axis=1))[:, None] * v_rel  # [m/s^2]
    a = orbit.semi_major_axis_m
    da_dt = np.mean(2.0 * a * a / MU_EARTH_M3_S2 * np.sum(v * accel, axis=1))
    de_vec_dt = np.mean((2.0 * np.sum(v * accel, axis=1)[:, None] * r - np.sum(r * v, axis=1)[:, None] * accel
                         - np.sum(r * accel, axis=1)[:, None] * v), axis=0) / MU_EARTH_M3_S2
    return da_dt, de_vec_dt


def _j2_rates(orbit: MeanOrbit):
    """Secular node and perigee rates [rad/s] from J2."""
    a, e, i = orbit.semi_major_axis_m, orbit.eccentricity, orbit.inclination_rad
    n = math.sqrt(MU_EARTH_M3_S2 / a ** 3)
    factor = 1.5 * J2_EARTH * (REQ_EARTH_M / (a * (1.0 - e * e))) ** 2 * n
    return -factor * math.cos(i), factor * (2.0 - 2.5 * math.sin(i) ** 2)


def _advanced(orbit: MeanOrbit, step_s: float, da_dt: float, de_vec_dt: np.ndarray) -> MeanOrbit:
    """``orbit`` after ``step_s`` [s] of the given drag rates plus J2."""
    p, q = _perifocal_axes(orbit)
    normal = np.cross(p, q)
    e_vec = orbit.eccentricity * p + step_s * de_vec_dt
    e_vec -= (e_vec @ normal) * normal  # stay in the orbit plane
    node_rate, perigee_rate = _j2_rates(orbit)
    eccentricity = float(np.linalg.norm(e_vec))
    turn = math.atan2(float(e_vec @ q), float(e_vec @ p)) if eccentricity > 1e-12 else 0.0
    return MeanOrbit(orbit.semi_major_axis_m + da_dt * step_s, eccentricity, orbit.inclination_rad,
                     orbit.raan_rad + node_rate * step_s, orbit.arg_periapsis_rad + turn + perigee_rate * step_s)


def _perigee_drop_rate(orbit: MeanOrbit, da_dt: float, de_vec_dt: np.ndarray) -> float:
    """How fast the perigee height falls [m/s]."""
    de_dt = float(de_vec_dt @ _perifocal_axes(orbit)[0])  # [1/s] along the current perigee
    return -(da_dt * (1.0 - orbit.eccentricity) - orbit.semi_major_axis_m * de_dt)


def propagate_decay(orbit: MeanOrbit, start_utc: datetime, ballistic_m2_kg: float, density: DensityModel,
                    max_years: float = 30.0,
                    should_cancel: Callable[[], bool] | None = None, scenario=None) -> LifetimeResult:
    """Follows ``orbit`` down until re-entry or ``max_years``, one midpoint
    step at a time (rates taken half-way through each step: a plain step
    from the start lags the rising density and decays ~2% slow). The
    re-entry perigee, step control and drag ring are ``scenario``'s
    (:func:`rule`)."""
    reentry_km = rule("reentry_altitude_km", scenario)  # [km]
    max_step_s = rule("max_step_s", scenario)  # [s]
    max_drop = rule("max_perigee_drop_fraction", scenario)  # [-]
    points = rule("ring_points", scenario)
    horizon_s = max_years * 365.25 * 86400.0  # [s]
    t_s = 0.0  # [s]
    times, perigees, apogees = [0.0], [orbit.perigee_altitude_km], [orbit.apogee_altitude_km]
    while t_s < horizon_s and orbit.perigee_altitude_km > reentry_km:
        if should_cancel is not None and should_cancel():
            # Returning would report a lifetime nobody computed (audit L3).
            raise LifetimeError("the lifetime estimate was cancelled")
        da_dt, de_vec_dt = _drag_rates(orbit, t_s, ballistic_m2_kg, density, points)
        drop_m_s = _perigee_drop_rate(orbit, da_dt, de_vec_dt)
        remaining_m = (orbit.perigee_altitude_km - reentry_km) * 1e3  # [m]
        step_s = max_step_s if drop_m_s <= 0.0 else min(max_step_s, max_drop * remaining_m / drop_m_s)
        step_s = min(max(step_s, orbit.period_s), horizon_s - t_s)  # [s]
        middle = _advanced(orbit, 0.5 * step_s, da_dt, de_vec_dt)
        if not _is_ellipse(middle):
            return _reached_ground(times, perigees, apogees, t_s + step_s, step_s, start_utc)
        da_dt, de_vec_dt = _drag_rates(middle, t_s + 0.5 * step_s, ballistic_m2_kg, density, points)
        orbit = _advanced(orbit, step_s, da_dt, de_vec_dt)
        if not _is_ellipse(orbit):
            return _reached_ground(times, perigees, apogees, t_s + step_s, step_s, start_utc)
        t_s += step_s
        times.append(t_s)
        perigees.append(orbit.perigee_altitude_km)
        apogees.append(orbit.apogee_altitude_km)
        if orbit.semi_major_axis_m * (1.0 - orbit.eccentricity) < REQ_EARTH_M:
            break
    reentered = orbit.perigee_altitude_km <= reentry_km
    return LifetimeResult(reentered=reentered, lifetime_s=t_s, time_s=np.array(times),
                          perigee_altitude_km=np.array(perigees), apogee_altitude_km=np.array(apogees),
                          start_utc=start_utc)


def _is_ellipse(orbit: MeanOrbit) -> bool:
    return orbit.semi_major_axis_m > 0.0 and 0.0 <= orbit.eccentricity < 1.0


def _reached_ground(times: list, perigees: list, apogees: list, t_s: float, step_s: float,
                    start_utc: datetime) -> LifetimeResult:
    """A decay whose step ends in an orbit that is no longer an ellipse: a
    step is at least an orbit, and in an atmosphere steeper than the step
    control assumes (the exponential one, a large ballistic coefficient)
    the drag under the ground blows the orbit up within it. Its drag rates
    raised (M2E) instead of re-entering (found by the lifetime's trace,
    2026-10-30). It re-enters within the step: the last perigee is the
    ground, 0 km."""
    return LifetimeResult(reentered=True, lifetime_s=t_s, time_s=np.array(times + [t_s]),
                          perigee_altitude_km=np.array(perigees + [0.0]),
                          apogee_altitude_km=np.array(apogees + [apogees[-1]]), start_utc=start_utc,
                          warnings=[Finding(f"the orbit reached the ground within the last step of the decay, "
                                            f"{step_s / 86400.0:.2g} days: the re-entry time is known to within it",
                                            "lifetime.ground_in_step", actual=f"{step_s / 86400.0:.2g} days step")])


def deorbit_burn(orbit: MeanOrbit, target_perigee_km: float, mass_kg: float, isp_s: float):
    """One retrograde burn at apogee lowering the perigee to
    ``target_perigee_km``: returns (delta-V [m/s], propellant [kg], the
    lowered orbit)."""
    r_apo = orbit.semi_major_axis_m * (1.0 + orbit.eccentricity)  # [m]
    r_peri_new = REQ_EARTH_M + target_perigee_km * 1e3  # [m]
    if r_peri_new >= orbit.semi_major_axis_m * (1.0 - orbit.eccentricity):
        return 0.0, 0.0, MeanOrbit(**vars(orbit))
    a_new = 0.5 * (r_apo + r_peri_new)  # [m]
    v_old = math.sqrt(MU_EARTH_M3_S2 * (2.0 / r_apo - 1.0 / orbit.semi_major_axis_m))  # [m/s]
    v_new = math.sqrt(MU_EARTH_M3_S2 * (2.0 / r_apo - 1.0 / a_new))  # [m/s]
    delta_v = v_old - v_new  # [m/s]
    propellant = mass_kg * (1.0 - math.exp(-delta_v / (isp_s * constants.STANDARD_GRAVITY_M_S2)))  # [kg]
    lowered = _orbit_after_retro_burn(orbit, delta_v)
    return delta_v, propellant, lowered


def _parse_utc(epoch_utc: str) -> datetime:
    when = parse_epoch_utc(epoch_utc)
    return when.astimezone(UTC).replace(tzinfo=None) if when.tzinfo is not None else when


def drag_properties(spacecraft) -> tuple:
    """(area [m^2], drag coefficient [-]) for a lifetime: the facets'
    tumbling average (sum of areas / 4) when set, else the sphere model."""
    if spacecraft.facets:
        total = sum(f.area_m2 for f in spacecraft.facets)  # [m^2]
        return total / 4.0, sum(f.area_m2 * f.drag_coeff for f in spacecraft.facets) / total
    return spacecraft.drag_area_m2, spacecraft.drag_coeff


def density_for_scenario(scenario, start_utc: datetime, max_years: float, points: int | None = None,
                         forecast_percentile: float = 50.0):
    """The scenario's atmosphere model as a :data:`DensityModel` from
    ``start_utc``, the years it can look ahead (``max_years``, or less
    where the real space-weather data ends), and any warnings. Solar
    activity at MSFC's ``forecast_percentile`` (ESA AD10 Sec. 5.9: 50
    for end of life)."""
    points = rule("ring_points", scenario) if points is None else points
    sw_config = scenario.space_weather
    if sw_config.atmosphere_model == "exponential":
        return exponential_density, max_years, [
            "the exponential atmosphere (8.5 km scale height from sea level) is far too thin above ~150 km: "
            "the lifetime is overstated -- use NRLMSISE-00"]
    if sw_config.atmosphere_model == "tabular":
        from . import atmosphere_tables

        user_path = (atmosphere_tables.user_table_path(sw_config, getattr(scenario, "_base_dir", None))
                     if sw_config.atmosphere_table == atmosphere_tables.USER else None)
        density = TabularDensity(sw_config.atmosphere_table, user_path)
        return density, max_years, [Finding(
            f"the tabular atmosphere ({density.title}) is one profile with no solar activity, and 0 above "
            f"{density.top_km:g} km: an orbit above it never decays -- use NRLMSISE-00 for a lifetime",
            "lifetime.tabular_atmosphere", limit=f"{density.top_km:g} km")]
    if sw_config.atmosphere_model == "constant":  # decision AT-2
        value = float(sw_config.constant_density_kg_m3)  # [kg/m^3]

        def constant_density(t_s: float, r_m: np.ndarray) -> np.ndarray:
            return np.full(len(np.atleast_2d(r_m)), value)  # [kg/m^3]

        return constant_density, max_years, [Finding(
            f"the constant atmosphere ({value:g} kg/m^3 everywhere) has no altitude or solar dependence: the "
            "lifetime only shows the scale -- use NRLMSISE-00 for a lifetime", "lifetime.constant_atmosphere")]
    from . import spaceweather

    try:
        first, last = spaceweather.data_coverage(sw_config.source, sw_config.local_file_path, sw_config.cache_dir,
                                                 sw_config.msfc_file_path)
    except spaceweather.SpaceWeatherError as exc:
        raise LifetimeError(str(exc)) from None
    pad = timedelta(days=11.0)  # [day] the resolver's own padding, plus a day
    if start_utc - pad < datetime.combine(first, datetime.min.time()):
        raise LifetimeError(f"the real space-weather data starts {first}, after {start_utc:%Y-%m-%d}")
    warnings = []
    if last is not None:
        data_years = ((datetime.combine(last, datetime.min.time()) - pad) - start_utc).total_seconds() \
            / (365.25 * 86400.0)
        if data_years <= 0.0:
            raise LifetimeError(f"the real space-weather data ends {last}, before {start_utc:%Y-%m-%d}")
        if data_years < max_years:
            warnings.append(Finding(f"the real space-weather data ends {last}: looked {data_years:.1f} years "
                                    f"ahead, not {max_years:g}", "lifetime.space_weather_ends",
                                    actual=f"{data_years:.1f} years", limit=f"{max_years:g} years asked"))
            max_years = data_years
    end_utc = start_utc + timedelta(days=max_years * 365.25)
    try:
        resolved = spaceweather.resolve_for(sw_config, start_utc, end_utc, forecast_percentile=forecast_percentile,
                                            scenario=scenario)
    except spaceweather.SpaceWeatherError as exc:
        raise LifetimeError(str(exc)) from None
    if sw_config.atmosphere_model == "jacchia_roberts":
        return (JacchiaRobertsDensity(resolved.path, start_utc, space_weather_files(resolved)), max_years,
                warnings + list(resolved.warnings))
    return (MsisDensity(resolved.path, start_utc, points, space_weather_files(resolved)), max_years,
            warnings + list(resolved.warnings))


def space_weather_files(resolved) -> dict:
    """The data files a resolved space weather (``spaceweather.resolve_for``)
    was built from, named as a run's provenance names them: the observed
    data as ``space_weather``, the MSFC prediction table as
    ``space_weather_forecast`` when it was needed (transparency audit,
    Phase 2g)."""
    from .. import dependencies

    files = {"space_weather": dependencies.file_record(resolved.data_file)}
    if resolved.forecast_file is not None:
        files["space_weather_forecast"] = dependencies.file_record(resolved.forecast_file)
    return files


@dataclass
class DragMakeup:
    """Delta-V to hold an orbit against drag (:func:`drag_makeup`)."""

    delta_v_m_s: float  # [m/s] over the whole window
    time_s: np.ndarray  # [s] since the start
    cumulative_m_s: np.ndarray  # [m/s] delta-V up to each time
    altitude_km: float  # [km] mean orbit radius held, above the equatorial radius
    years: float  # [year] window covered (less than asked where the data ends)
    warnings: list[str] = field(default_factory=list)
    data_files: dict = field(default_factory=dict)  # the space-weather files read (:func:`space_weather_files`)


def held_orbit(spacecraft) -> MeanOrbit:
    """The mean orbit a spacecraft keeps: its initial orbit, with the
    semi-major axis set so the orbit's mean radius is the station-keeping
    target (Req + ``target_altitude_km``, as the controller holds it)."""
    from .initial_orbit import orbit_ic_to_rv as _orbit_ic_to_rv  # the same orbit set-up a run uses

    orbit = mean_orbit_from_state(*_orbit_ic_to_rv(MU_EARTH_M3_S2, spacecraft.orbit))
    if spacecraft.station_keeping is not None:
        target_m = REQ_EARTH_M + spacecraft.station_keeping.target_altitude_km * 1e3  # [m]
        for _ in range(3):  # the J2 short-period terms move the mean radius by a few km: converges in 2
            r, _v = ring_states(orbit)
            orbit.semi_major_axis_m += target_m - float(np.linalg.norm(r, axis=1).mean())
    return orbit


def drag_makeup(scenario, spacecraft, start_utc: datetime, years: float, forecast_percentile: float = 50.0,
                drag_coeff: float | None = None, step_s: float | None = None,
                should_cancel: Callable[[], bool] | None = None) -> DragMakeup:
    """Delta-V [m/s] that holds the spacecraft's orbit (:func:`held_orbit`)
    against drag for ``years`` from ``start_utc``: the orbit-averaged
    along-track drag, integrated over the window, with J2 turning the node
    and perigee. Mass: dry plus the propellant aboard at the start, held
    fixed. Drag coefficient: ``drag_coeff``, else the spacecraft's (the
    facets' tumbling average when set).

    Against full five-year Basilisk station-keeping runs (template 18)
    this comes out ~5% low: -5.4% over five years from 2030 at MSFC's 50th
    percentile and Cd 2.2, -4.9% from 2033 at the 95th and Cd 3.0 (-2 to
    -6% per year from the second year; -19% and -3% over the first;
    compliance/drag_remeasure.md, re-measured after F-07 and F-09). The
    simulated controller spends more than the drag it replaces; why
    exactly is not pinned down. Ratios of it (one launch date against
    another) carry over better than its absolute value."""
    if scenario.gravity.central_body != "earth":
        raise LifetimeError("drag make-up is only estimated around Earth")
    orbit = held_orbit(spacecraft)
    area_m2, own_cd = drag_properties(spacecraft)
    _isp, propellant_kg = _propulsion(spacecraft)
    mass_kg = spacecraft.dry_mass_kg + propellant_kg  # [kg]
    if spacecraft.fuel_tank is not None:
        mass_kg += spacecraft.fuel_tank.propellant_mass_kg
    ballistic = (own_cd if drag_coeff is None else drag_coeff) * area_m2 / mass_kg  # [m^2/kg]
    density, years, warnings = density_for_scenario(scenario, start_utc, years,
                                                    forecast_percentile=forecast_percentile)
    node_rate, perigee_rate = _j2_rates(orbit)
    omega = np.array([0.0, 0.0, OMEGA_EARTH_RAD_S])
    step_s = rule("makeup_step_s", scenario) if step_s is None else step_s  # [s]
    steps = max(1, int(round(years * 365.25 * 86400.0 / step_s)))
    step_s = years * 365.25 * 86400.0 / steps  # [s]
    times, cumulative = np.empty(steps), np.empty(steps)
    total = 0.0  # [m/s]
    for k in range(steps):
        if should_cancel is not None and should_cancel():
            raise LifetimeError("cancelled")
        t_s = (k + 0.5) * step_s  # [s] mid-step
        turned = MeanOrbit(orbit.semi_major_axis_m, orbit.eccentricity, orbit.inclination_rad,
                           orbit.raan_rad + node_rate * t_s, orbit.arg_periapsis_rad + perigee_rate * t_s)
        r, v = ring_states(turned, getattr(density, "points", rule("ring_points", scenario)))
        v_rel = v - np.cross(omega, r)
        rho = density(t_s, r)
        accel = -0.5 * ballistic * (rho * np.linalg.norm(v_rel, axis=1))[:, None] * v_rel  # [m/s^2]
        total -= float(np.mean(np.sum(v * accel, axis=1) / np.linalg.norm(v, axis=1))) * step_s
        times[k], cumulative[k] = (k + 1) * step_s, total
    radius_r, _v = ring_states(orbit)
    altitude_km = (float(np.linalg.norm(radius_r, axis=1).mean()) - REQ_EARTH_M) / 1e3
    return DragMakeup(total, times, cumulative, altitude_km, years, warnings, getattr(density, "data_files", {}))


def spacecraft_lifetime(scenario, spacecraft_name: str, max_years: float | None = None,
                        should_cancel: Callable[[], bool] | None = None,
                        forecast_percentile: float | None = None, drag_coeff: float | None = None) -> LifetimeResult:
    """Natural lifetime of one spacecraft from the scenario's start (see
    :func:`end_of_life` for after a run, or with a deorbit burn)."""
    return end_of_life(scenario, spacecraft_name, max_years=max_years, should_cancel=should_cancel,
                       forecast_percentile=forecast_percentile, drag_coeff=drag_coeff).lifetime


@dataclass
class DeorbitPlan:
    """A retrograde apogee burn lowering the perigee."""

    target_perigee_km: float  # [km] asked for
    perigee_km: float  # [km] reached (lower propellant can mean higher than asked)
    delta_v_m_s: float  # [m/s]
    propellant_kg: float  # [kg] burned
    propellant_available_kg: float  # [kg]

    @property
    def sufficient(self) -> bool:
        return self.perigee_km <= self.target_perigee_km + 1e-6


@dataclass
class EndOfLife:
    lifetime: LifetimeResult
    from_end_of_run: bool
    mass_kg: float  # [kg] at the start of the decay
    deorbit: DeorbitPlan | None = None
    # What the decay used (transparency audit, Phase 2g): the area and drag
    # coefficient (:func:`drag_properties`, or the coefficient asked for)
    # and the space-weather files read (:func:`space_weather_files`).
    area_m2: float | None = None  # [m^2]
    drag_coeff: float | None = None  # [-]
    data_files: dict = field(default_factory=dict)
    # How each figure was computed (engine.trace, transparency plan Phase 4a): "mass", "ballistic_coefficient",
    # "orbit", "deorbit" (with a burn), "lifetime", and one per disposal rule, keyed by its record key.
    traces: dict = field(default_factory=dict, compare=False, repr=False)
    # The options it was computed with (Phase 9: a record of it needs no more): "max_years" (the look-ahead
    # [year]), "forecast_percentile" (MSFC's), "drag_coeff" (asked for; None: the spacecraft's own) and
    # "deorbit_perigee_km" (the deorbit target [km], None: no burn) and "propellant_kg" (the starting
    # propellant set by hand [kg], None: the scenario's or the run's).
    options: dict = field(default_factory=dict, compare=False, repr=False)

    @property
    def ballistic_coefficient_m2_kg(self) -> float | None:
        """Cd * A / m [m^2/kg], the drag the decay was computed with."""
        if self.area_m2 is None or self.drag_coeff is None:
            return None
        return self.drag_coeff * self.area_m2 / self.mass_kg


def _propulsion(spacecraft):
    """(Isp [s], propellant [kg]) of the spacecraft's orbit thruster, if any."""
    for block in (spacecraft.station_keeping, spacecraft.geo_station_keeping, spacecraft.libration_station_keeping,
                  spacecraft.constant_thrust):
        if block is not None:
            return block.isp_s, block.propellant_kg
    return None, 0.0


def _remaining_propellant(result, name: str, initial_kg: float) -> float:
    for key in ("station_keeping", "geo_station_keeping", "libration_station_keeping", "constant_thrust"):
        series = result.series.get(f"{name}.{key}.propellant_remaining")
        if series is not None and len(series.data):
            return float(series.data[-1, 0])
    return initial_kg


@dataclass(frozen=True)
class StartState:
    """Where the decay starts (:func:`start_state`): the inertial state, the
    time since the epoch and the propellant on board, each with where it
    came from (the transparency plan, Phase 8b: a chained input shown
    before it is used)."""

    r_m: object  # [m] inertial position
    v_m_s: object  # [m/s] inertial velocity
    elapsed_s: float  # [s] since the scenario's epoch
    state_source: str
    propellant_kg: float  # [kg] the orbit thruster's
    propellant_source: str
    tank_kg: float | None  # [kg] the fuel tank's, None without one
    tank_source: str
    from_end_of_run: bool


def start_state(scenario, spacecraft_name: str, result=None) -> StartState:
    """The start of the decay: the last state of the run in ``result`` with
    the propellant left, or the scenario's own orbit and propellant
    (``result`` None). :class:`LifetimeError` without the spacecraft, the
    run's position, or an Earth orbit."""
    spacecraft = next((sc for sc in scenario.spacecraft if sc.name == spacecraft_name), None)
    if spacecraft is None:
        raise LifetimeError(f"no spacecraft named {spacecraft_name!r}")
    _isp_s, propellant_kg = _propulsion(spacecraft)
    r_m = v_m_s = None
    elapsed_s = 0.0  # [s]
    thruster = next((key for key in ("station_keeping", "geo_station_keeping", "libration_station_keeping",
                                     "constant_thrust")
                     if getattr(spacecraft, key) is not None), None)
    propellant_source = f"scenario: {thruster}.propellant_kg" if thruster else "scenario: no orbit thruster"
    if result is not None:
        position = result.series.get(f"{spacecraft_name}.position_N")
        velocity = result.series.get(f"{spacecraft_name}.velocity_N")
        if position is None or not len(position.data):
            raise LifetimeError(f"the last run has no position for {spacecraft_name!r}")
        r_m, v_m_s, elapsed_s = position.data[-1], velocity.data[-1], float(position.time_s[-1])
        propellant_kg = _remaining_propellant(result, spacecraft_name, propellant_kg)
        if thruster and f"{spacecraft_name}.{thruster}.propellant_remaining" in result.series:
            propellant_source = f"last run: {spacecraft_name}.{thruster}.propellant_remaining, last value"
    tank_kg, tank_source = None, ""
    if spacecraft.fuel_tank is not None:
        # After a run, what the tank still holds, not its initial load (audit L4).
        tank_kg = spacecraft.fuel_tank.propellant_mass_kg  # [kg]
        tank_source = "scenario: fuel_tank.propellant_mass_kg"
        remaining = result.series.get(f"{spacecraft_name}.fuel_mass_remaining") if result is not None else None
        if remaining is not None and len(remaining.data):
            tank_kg = float(remaining.data[-1, 0])
            tank_source = f"last run: {spacecraft_name}.fuel_mass_remaining, last value"
    if scenario.gravity.central_body != "earth":
        raise LifetimeError("orbit lifetime is only estimated around Earth")
    state_source = (f"last run: {spacecraft_name}.position_N and velocity_N, last sample" if r_m is not None
                    else f"scenario: orbit ({spacecraft.orbit.type})")
    if r_m is None:
        from .initial_orbit import orbit_ic_to_rv as _orbit_ic_to_rv  # the same orbit set-up a run uses

        r_m, v_m_s = _orbit_ic_to_rv(MU_EARTH_M3_S2, spacecraft.orbit, scenario.epoch_utc)
    return StartState(r_m, v_m_s, elapsed_s, state_source, propellant_kg, propellant_source, tank_kg, tank_source,
                      result is not None)


def end_of_life(scenario, spacecraft_name: str, result=None, deorbit_perigee_km: float | None = None,
                max_years: float | None = None, should_cancel: Callable[[], bool] | None = None,
                forecast_percentile: float | None = None, drag_coeff: float | None = None,
                propellant_kg: float | None = None) -> EndOfLife:
    """Lifetime of one spacecraft after the run in ``result`` (from its
    last state, with the propellant left), or from the scenario's start
    when ``result`` is None. With ``deorbit_perigee_km``, an apogee burn
    first lowers the perigee there, or as far as the propellant allows.
    Solar activity at MSFC's ``forecast_percentile`` (ESA AD10 Sec. 5.9:
    50 for end of life, whatever the scenario's operations setting);
    ``drag_coeff`` replaces the spacecraft's own (AD10 Sec. 5.2: 2.2 at
    end of life, against 3.0 in operations). ``max_years`` and
    ``forecast_percentile`` default to the scenario's
    ``lifetime.default_horizon_years`` (30) and
    ``lifetime.default_forecast_percentile`` (50). ``propellant_kg``
    replaces the orbit thruster's propellant at the start (edited before
    computing, Phase 8b); :func:`start_state` gives the rest."""
    max_years = rule("default_horizon_years", scenario) if max_years is None else max_years
    if forecast_percentile is None:
        forecast_percentile = rule("default_forecast_percentile", scenario)
    if not (math.isfinite(max_years) and 0.0 < max_years <= MAX_HORIZON_YEARS):
        # -5 used to reach Basilisk as an end before the start (audit M12); 1e6 overflowed the date (R6).
        raise LifetimeError(f"max_years must be a positive number of years, at most {MAX_HORIZON_YEARS:g}, "
                            f"got {max_years:g}")
    spacecraft = next((sc for sc in scenario.spacecraft if sc.name == spacecraft_name), None)
    if spacecraft is None:
        raise LifetimeError(f"no spacecraft named {spacecraft_name!r}")
    isp_s, _scenario_propellant_kg = _propulsion(spacecraft)
    state = start_state(scenario, spacecraft_name, result)
    propellant_kg_asked = propellant_kg
    if propellant_kg is not None:  # edited before computing (the End of Life page, Phase 8b)
        if not (math.isfinite(propellant_kg) and propellant_kg >= 0.0):
            raise LifetimeError(f"the propellant must be a number >= 0 kg, got {propellant_kg!r}")
        state = dataclasses.replace(state, propellant_kg=float(propellant_kg),
                                    propellant_source="option: edited before computing (the End of Life page)")
    r_m, v_m_s, elapsed_s, propellant_kg = state.r_m, state.v_m_s, state.elapsed_s, state.propellant_kg
    mass_inputs = [Quantity("dry mass", "m_dry", spacecraft.dry_mass_kg, "[kg]", "scenario: dry_mass_kg"),
                   Quantity("orbit thruster's propellant", "m_p", propellant_kg, "[kg]", state.propellant_source)]
    mass_kg = spacecraft.dry_mass_kg + propellant_kg  # [kg]
    if state.tank_kg is not None:  # after a run, what the tank still holds, not its initial load (audit L4)
        mass_kg += state.tank_kg
        mass_inputs.append(Quantity("fuel tank's propellant", "m_tank", state.tank_kg, "[kg]", state.tank_source))
    state_source = state.state_source
    orbit = mean_orbit_from_state(r_m, v_m_s)
    traces = {"orbit": _orbit_trace("Mean orbit at the start of the decay", orbit, state_source,
                                    "osculating state to mean elements, first-order J2 (Basilisk clMeanOscMap)")}
    plan = None
    if deorbit_perigee_km is not None:
        if isp_s is None:
            raise LifetimeError(f"{spacecraft_name} has no orbit thruster (station keeping or constant thrust) "
                                "for a deorbit burn")
        delta_v, needed_kg, lowered = deorbit_burn(orbit, deorbit_perigee_km, mass_kg, isp_s)
        if needed_kg > propellant_kg:  # burn what there is: lower the perigee as far as it goes
            delta_v = isp_s * constants.STANDARD_GRAVITY_M_S2 * math.log(mass_kg / (mass_kg - propellant_kg))  # [m/s]
            lowered = _orbit_after_retro_burn(orbit, delta_v)
            needed_kg = propellant_kg
        plan = DeorbitPlan(deorbit_perigee_km, lowered.perigee_altitude_km, delta_v, needed_kg, propellant_kg)
        traces["deorbit"] = _deorbit_trace(orbit, plan, mass_kg, isp_s)
        orbit, mass_kg = lowered, mass_kg - needed_kg
        traces["orbit"] = _orbit_trace("Mean orbit after the deorbit burn", orbit, "trace: Deorbit burn",
                                       "the apogee burn's new perigee, the argument of perigee kept")
        mass_inputs.append(Quantity("propellant the deorbit burn used", "m_burn", needed_kg, "[kg]",
                                    "trace: Deorbit burn"))
    added = " + ".join(q.symbol for q in mass_inputs if q.symbol != "m_burn")
    traces["mass"] = Trace("Mass during the decay", "m", mass_kg, "[kg]",
                           f"m = {added}" + (" - m_burn" if plan is not None else ""), "the scenario",
                           inputs=tuple(mass_inputs), equation_id="lifetime.mass")
    drag_coeff_asked = drag_coeff
    area_m2, own_cd = drag_properties(spacecraft)
    cd_source = ("option: the drag coefficient asked for (lifetime --drag-coeff, the End of Life page; default "
                 "lifetime.default_drag_coeff)" if drag_coeff is not None
                 else "scenario: the facets' area-weighted drag_coeff" if spacecraft.facets else "scenario: drag_coeff")
    drag_coeff = own_cd if drag_coeff is None else drag_coeff
    ballistic = drag_coeff * area_m2 / mass_kg  # [m^2/kg]
    traces["ballistic_coefficient"] = Trace(
        "Ballistic coefficient", "B", ballistic, "[m^2/kg]", "B = Cd * A / m",
        "ESA AD10 Secs. 5.2, 5.3 (drag coefficient, tumbling area)",
        inputs=(Quantity("drag coefficient", "Cd", drag_coeff, "[-]", cd_source),
                Quantity("drag area", "A", area_m2, "[m^2]",
                         "scenario: the facets' total area / 4 (tumbling average)" if spacecraft.facets
                         else "scenario: drag_area_m2"),
                Quantity("mass", "m", mass_kg, "[kg]", "trace: Mass during the decay")),
                equation_id="lifetime.ballistic_coefficient")
    start_utc = _parse_utc(scenario.epoch_utc) + timedelta(seconds=elapsed_s)
    density, horizon_years, warnings = density_for_scenario(scenario, start_utc, max_years,
                                                            forecast_percentile=forecast_percentile)
    lifetime = propagate_decay(orbit, start_utc, ballistic, density, horizon_years, should_cancel, scenario=scenario)
    lifetime.horizon_years = horizon_years
    lifetime.warnings.extend(warnings)
    traces["lifetime"] = _lifetime_trace(lifetime, scenario, traces["orbit"], ballistic, max_years, horizon_years,
                                         forecast_percentile)
    for years, label, key in disposal_rules(scenario):
        parameter = "zero_debris_years" if key.startswith("zero_debris") else "iadc_years"
        verdict = ("met" if lifetime.meets(years) else "not met") if lifetime.known(years) else "not known"
        traces[key] = Trace(f"The {label}", "met", verdict, "[-]", "met: re-entered and L <= T; not known: neither "
                            "re-entered nor looked T ahead", "ESA Zero Debris approach" if parameter ==
                            "zero_debris_years" else "IADC guideline, ISO 24113",
                            inputs=(Quantity("the rule's years", "T", years, "[year]", f"parameter: lifetime.{parameter}"),
                                    Quantity("lifetime", "L", lifetime.lifetime_years, "[year]",
                                             "trace: Orbital lifetime"),
                                    Quantity("re-entered within the look-ahead", "reentered", lifetime.reentered, "[-]",
                                             "trace: Orbital lifetime")), equation_id="lifetime.disposal_rule")
    return EndOfLife(lifetime, result is not None, mass_kg, plan, area_m2, drag_coeff,
                     getattr(density, "data_files", {}), traces,
                     {"max_years": max_years, "forecast_percentile": forecast_percentile,
                      "drag_coeff": drag_coeff_asked, "deorbit_perigee_km": deorbit_perigee_km,
                      "propellant_kg": propellant_kg_asked})


def _orbit_trace(quantity: str, orbit: MeanOrbit, source: str, how: str) -> Trace:
    return Trace(quantity, "h_p", orbit.perigee_altitude_km, "[km]", "h_p = a (1 - e) - R", how,
                 inputs=(Quantity("mean semi-major axis", "a", orbit.semi_major_axis_m, "[m]",
                                  source if source.startswith("trace") else f"computed: the mean elements of {source}"),
                         Quantity("mean eccentricity", "e", orbit.eccentricity, "[-]", "computed: as a"),
                         Quantity("Earth's equatorial radius", "R", REQ_EARTH_M, "[m]",
                                  "constant: EARTH_EQUATORIAL_RADIUS_M")),
                 intermediates=(Quantity("apogee height", "h_a", orbit.apogee_altitude_km, "[km]",
                                         "computed: a (1 + e) - R"),
                                Quantity("inclination", "i", math.degrees(orbit.inclination_rad), "[deg]",
                                         "computed: as a")), equation_id="lifetime.perigee_height")


def _deorbit_trace(orbit: MeanOrbit, plan: DeorbitPlan, mass_kg: float, isp_s: float) -> Trace:
    r_apo = orbit.semi_major_axis_m * (1.0 + orbit.eccentricity)  # [m]
    return Trace("Deorbit burn", "dV", plan.delta_v_m_s, "[m/s]",
                 "dV = sqrt(mu (2 / r_a - 1 / a)) - sqrt(mu (2 / r_a - 1 / a')), a' = (r_a + R + h_p') / 2; "
                 "limited to dV = Isp g0 ln(m / (m - m_p)) when the propellant is short",
                 "a retrograde burn at apogee (vis-viva); the rocket equation",
                 inputs=(Quantity("target perigee height", "h_p'", plan.target_perigee_km, "[km]",
                                  "option: lifetime --deorbit-perigee-km, the End of Life page"),
                         Quantity("apogee radius", "r_a", r_apo, "[m]", "trace: Mean orbit at the start of the decay"),
                         Quantity("mean semi-major axis", "a", orbit.semi_major_axis_m, "[m]",
                                  "trace: Mean orbit at the start of the decay"),
                         Quantity("mass before the burn", "m", mass_kg, "[kg]", "computed: dry mass plus propellant"),
                         Quantity("propellant on board", "m_p", plan.propellant_available_kg, "[kg]",
                                  "computed: the orbit thruster's propellant"),
                         Quantity("specific impulse", "Isp", isp_s, "[s]", "scenario: the orbit thruster's isp_s"),
                         Quantity("Earth's gravitational parameter", "mu", MU_EARTH_M3_S2, "[m^3/s^2]",
                                  "constant: EARTH_GM_M3_S2"),
                         Quantity("standard gravity", "g0", constants.STANDARD_GRAVITY_M_S2, "[m/s^2]",
                                  "constant: STANDARD_GRAVITY_M_S2")),
                 intermediates=(Quantity("perigee height reached", "h_p", plan.perigee_km, "[km]", "computed"),
                                Quantity("propellant burned", "m_burn", plan.propellant_kg, "[kg]",
                                         "computed: m (1 - exp(-dV / (Isp g0)))")),
                 notes=() if plan.sufficient else ("not enough propellant: the perigee stays higher than asked",),
                 equation_id="lifetime.deorbit_burn")


def _lifetime_trace(lifetime: LifetimeResult, scenario, orbit_trace: Trace, ballistic_m2_kg: float, max_years: float,
                    horizon_years: float, forecast_percentile: float) -> Trace:
    atmosphere = scenario.space_weather.atmosphere_model
    if atmosphere == "tabular":  # which profile (engine.atmosphere_tables)
        atmosphere = f"tabular: {scenario.space_weather.atmosphere_table}"
    return Trace(
        "Orbital lifetime", "L", lifetime.lifetime_years, "[year]",
        "L: the time until the orbit-averaged perigee h_p reaches h_re, integrating d(a, e)/dt from drag over a ring "
        "of n points and J2, in midpoint steps of at most dt_max and at most f of the height left above h_re",
        "SpaceMissionStudio's decay model (docs/models/lifetime.md)",
        inputs=(Quantity("re-entry perigee", "h_re", rule("reentry_altitude_km", scenario), "[km]",
                         "parameter: lifetime.reentry_altitude_km"),
                Quantity("ballistic coefficient", "B", ballistic_m2_kg, "[m^2/kg]", "trace: Ballistic coefficient"),
                Quantity("starting perigee", "h_p0", orbit_trace.value, "[km]", f"trace: {orbit_trace.quantity}"),
                Quantity("atmosphere", "rho", atmosphere, "[-]", "scenario: space_weather.atmosphere_model"),
                Quantity("solar activity: MSFC percentile", "P", forecast_percentile, "[%]",
                         "option: lifetime --forecast-percentile, the End of Life page; default "
                         "lifetime.default_forecast_percentile"),
                Quantity("look-ahead asked", "T_max", max_years, "[year]",
                         "option: lifetime --max-years, the End of Life page; default lifetime.default_horizon_years"),
                Quantity("drag ring points", "n", rule("ring_points", scenario), "[-]", "parameter: lifetime.ring_points"),
                Quantity("longest step", "dt_max", rule("max_step_s", scenario), "[s]", "parameter: lifetime.max_step_s"),
                Quantity("step's largest perigee drop", "f", rule("max_perigee_drop_fraction", scenario), "[-]",
                         "parameter: lifetime.max_perigee_drop_fraction")),
        intermediates=(Quantity("looked ahead", "T", horizon_years, "[year]",
                                "computed: T_max, or less where the space-weather data ends"),
                       Quantity("steps", "N", max(len(lifetime.time_s) - 1, 0), "[-]", "computed"),
                       Quantity("re-entered", "reentered", lifetime.reentered, "[-]", "computed: h_p <= h_re"),
                       Quantity("last perigee", "h_p_end", float(lifetime.perigee_altitude_km[-1]), "[km]",
                                "computed")),
        notes=tuple(lifetime.warnings), equation_id="lifetime.orbital_lifetime")


def _orbit_after_retro_burn(orbit: MeanOrbit, delta_v_m_s: float) -> MeanOrbit:
    """``orbit`` after slowing by ``delta_v_m_s`` at apogee."""
    r_apo = orbit.semi_major_axis_m * (1.0 + orbit.eccentricity)  # [m]
    v_apo = math.sqrt(MU_EARTH_M3_S2 * (2.0 / r_apo - 1.0 / orbit.semi_major_axis_m)) - delta_v_m_s  # [m/s]
    a_new = 1.0 / (2.0 / r_apo - v_apo * v_apo / MU_EARTH_M3_S2)  # [m]
    r_peri = 2.0 * a_new - r_apo  # [m]
    # The burn point stays the apogee, so the perigee stays opposite it: the
    # argument of perigee is unchanged (it was turned by 180 deg; audit L2).
    return MeanOrbit(a_new, (r_apo - r_peri) / (r_apo + r_peri), orbit.inclination_rad, orbit.raan_rad,
                     orbit.arg_periapsis_rad)
