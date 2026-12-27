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
"""How well the orbit of a run can be known (GMAT review GM-05, decisions
OK-1 to OK-9): the covariance of an orbit determination that has the
tracking the caller describes, along the run's trajectory. No measurement
is made up: a covariance follows from the geometry, the noise and the
times alone (linear covariance analysis; B. D. Tapley, B. E. Schutz and
G. H. Born, Statistical Orbit Determination, 2004, chapter 4; O.
Montenbruck and E. Gill, Satellite Orbits, 2000, chapters 7 and 8).

**What is estimated:** the position and the velocity, one factor on the
drag, and a range bias for each ground station.

**Between two times** the covariance ``P`` goes to ``F P F^T + Q``. ``F`` is
the state transition matrix along the run: the variational equations with
the gravity gradient of the central term and J2 (about the Earth's true
pole), integrated by RK4 over the run's own states (:func:`_transitions`).
``Q`` holds what the model of the orbit determination does not know:

* the drag factor is a first-order Gauss-Markov process with
  :data:`DRAG_TIME_S`, of the size ``drag_pct``;
* an acceleration of the size ``acceleration_m_s2`` that is another one
  after about :data:`ACCELERATION_TIME_S`, taken as white noise of the
  density ``2 sigma^2 tau``.

**A measurement** takes ``P`` to ``(I - K H) P (I - K H)^T + K R K^T`` (the
form of Joseph, which stays symmetric and positive). A ground station that
sees the spacecraft above its lowest elevation gives a range, a range rate
and two angles, as chosen; a GNSS receiver gives the position. The
estimate at a time uses the measurements up to that time, as in operations.

**After ``until_s``** no measurement is made: the prediction.
"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass, field

import numpy as np

from .. import constants
from ..engine import events, geodesy, lifetime, time_system
from ..engine.relative_motion import hill_dcm
from ..engine.trajectory_difference import hermite_states, recorded_states
from ..operations import geometry
from ..schema.epochs import parse_epoch_utc

SIGMAS = 3.0  # [-] the page and the command show this many standard deviations; the CSV file one
DRAG_TIME_S = 86400.0  # [s] how long an error of the density lasts
ACCELERATION_TIME_S = 600.0  # [s] how long an unmodelled acceleration lasts
_STEP_RAD = 0.07  # [rad] of the orbit where it is fastest, for a step
_PARTS = 4  # [-] steps of the variational equations in each: 0.017 rad keeps 100 revolutions within 1e-3
_MAX_STEP_S = 600.0  # [s]
MAX_STEPS = 200_000  # [-]
_DAY_S = 86400.0  # [s]
_ROWS = 12  # [-] at most, of the table
_BLOCK = 20_000  # [-] steps integrated at a time


class OrbitKnowledgeError(ValueError):
    """The knowledge cannot be computed; the message says why."""


@dataclass(frozen=True)
class Tracking:
    """What measures the orbit: one standard deviation of each kind, None for a kind that is not measured."""

    stations: tuple[str, ...] | None = None  # by name; None: each of the scenario
    range_m: float | None = 10.0  # [m] one way
    range_bias_m: float = 5.0  # [m] a constant error of each station's range, estimated too
    range_rate_m_s: float | None = 0.001  # [m/s]
    angle_deg: float | None = None  # [deg] each of two angles of the antenna
    gnss_m: float | None = None  # [m] of the position, each axis
    interval_s: float = 60.0  # [s] between two measurements
    until_s: float | None = None  # [s] after the epoch: the last measurement; None: to the end of the run


@dataclass(frozen=True)
class Model:
    """What is known before the first measurement, and how good the orbit model is: one standard deviation each."""

    position_m: float = 1000.0  # [m] each axis, at the start
    velocity_m_s: float = 1.0  # [m/s] each axis
    drag_pct: float = 15.0  # [%] of the drag: the density models' error (F. A. Marcos, AIAA 2006-470)
    acceleration_m_s2: float = 1.0e-8  # [m/s^2] each axis


USUAL_TRACKING, USUAL_MODEL = Tracking(), Model()


@dataclass(frozen=True)
class Source:
    """What one station, or the GNSS receiver, gave."""

    name: str
    passes: int  # 0 for GNSS
    measurements: int  # times at which it measured


@dataclass(frozen=True)
class Span:
    """:data:`SIGMAS` standard deviations in one stretch of the run."""

    start_s: float  # [s] after the epoch
    end_s: float  # [s]
    tracked: bool
    end_m: tuple[float, float, float]  # [m] radial, along-track, cross-track at its end
    end_position_m: float  # [m] the root of the sum of their squares
    largest_m: float  # [m] of the position in it


@dataclass
class Knowledge:
    spacecraft: str
    epoch_utc: str
    time_s: np.ndarray  # (n,) [s] after the epoch
    position_m: np.ndarray  # (n, 3) one standard deviation [m]: radial, along-track, cross-track
    velocity_m_s: np.ndarray  # (n, 3) [m/s] likewise
    until_s: float  # [s] the last measurement may be then
    covariance_n: np.ndarray  # (6, 6) of the position and velocity at the end, inertial axes, SI
    sources: list[Source] = field(default_factory=list)
    spans: list[Span] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def distance_m(self) -> np.ndarray:
        """(n,) one standard deviation [m] of the position: the root of the sum of the squares."""
        return np.linalg.norm(self.position_m, axis=1)


# -- the dynamics ------------------------------------------------------------


def _gravity(r: np.ndarray, pole: np.ndarray) -> np.ndarray:
    """(n, 3) [m/s^2] at ``r`` (n, 3) [m]: the central term and J2, whose axis is the unit vector ``pole``."""
    distance2 = np.einsum("ni,ni->n", r, r)[:, None]
    central = -constants.EARTH_GM_M3_S2 / distance2 ** 1.5
    ratio = 1.5 * constants.EARTH_J2 * constants.EARTH_EQUATORIAL_RADIUS_M ** 2 / distance2
    z = (r @ pole)[:, None]
    return central * (r * (1.0 + ratio * (1.0 - 5.0 * z ** 2 / distance2)) + 2.0 * ratio * z * pole)


def _gradient(r: np.ndarray, pole: np.ndarray) -> np.ndarray:
    """(n, 3, 3) [1/s^2]: how :func:`_gravity` changes with the position, by central differences."""
    h = 10.0  # [m] the error is about (h / r)^2, and that of the rounding smaller
    columns = [(_gravity(r + h * axis, pole) - _gravity(r - h * axis, pole)) / (2.0 * h) for axis in np.eye(3)]
    return np.stack(columns, axis=2)


def _rates(r: np.ndarray, drag: np.ndarray, pole: np.ndarray) -> np.ndarray:
    """(n, 7, 7): the time derivative of (position, velocity, drag factor) is this times them."""
    a = np.zeros((len(r), 7, 7))
    a[:, 0:3, 3:6] = np.eye(3)
    a[:, 3:6, 0:3] = _gradient(r, pole)
    a[:, 3:6, 6] = drag
    a[:, 6, 6] = -1.0 / DRAG_TIME_S
    return a


def _transitions(t: np.ndarray, orbit, pole: np.ndarray) -> np.ndarray:
    """(n - 1, 7, 7): the transition matrix from each of ``t`` to the next, in :data:`_PARTS` steps of RK4."""
    h = np.diff(t) / _PARTS
    one, whole = np.eye(7), None
    rates = [_rates(*orbit(t[:-1] + 0.5 * k * h), pole) for k in range(2 * _PARTS + 1)]
    h = h[:, None, None]
    for k in range(_PARTS):
        start, middle, end = rates[2 * k:2 * k + 3]
        k1 = start
        k2 = middle @ (one + 0.5 * h * k1)
        k3 = middle @ (one + 0.5 * h * k2)
        k4 = end @ (one + h * k3)
        part = one + h / 6.0 * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        whole = part if whole is None else part @ whole
    return whole


def _drag(result, scenario, spacecraft, times: np.ndarray, r: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, str]:
    """``((n, 3) [m/s^2] the drag at the run's samples, why it is missing)``:
    0 without drag. The density is that of the scenario's atmosphere model,
    at 16 points of each revolution; the air turns with the Earth."""
    if not spacecraft.enable_drag:
        return np.zeros_like(r), ""
    speed2 = np.einsum("ni,ni->n", v, v)
    axis = float(np.median(1.0 / (2.0 / np.linalg.norm(r, axis=1) - speed2 / constants.EARTH_GM_M3_S2)))  # [m]
    if axis <= 0.0:
        return np.zeros_like(r), "the orbit is not closed"
    revolution = 2.0 * math.pi * math.sqrt(axis ** 3 / constants.EARTH_GM_M3_S2)  # [s]
    start = parse_epoch_utc(scenario.epoch_utc)
    length_yr = (times[-1] - times[0] + revolution) / (365.25 * _DAY_S)
    points = 16  # [-] in each revolution
    try:
        density = lifetime.density_for_scenario(scenario, start, length_yr, points)[0]
    except lifetime.LifetimeError as exc:
        return np.zeros_like(r), str(exc)
    count = math.ceil((times[-1] - times[0]) / revolution) * points
    at = times[0] + np.arange(count) * revolution / points
    places = hermite_states(np.minimum(at, times[-1]), times, r, v)[0]
    rho = np.concatenate([density(float(at[k + points // 2]), places[k:k + points])
                          for k in range(0, len(at), points)])
    # Between the points on a logarithmic scale: on an eccentric orbit the density changes by powers of ten.
    rho = np.exp(np.interp(times, at, np.log(np.maximum(rho, 1e-30))))  # [kg/m^3]
    moving = v - np.cross([0.0, 0.0, constants.EARTH_ROTATION_RAD_S], r)
    area_m2, coefficient = lifetime.drag_properties(spacecraft)
    per_mass = coefficient * area_m2 / _mass_kg(result, spacecraft)  # [m^2/kg]
    return -0.5 * per_mass * (rho * np.linalg.norm(moving, axis=1))[:, None] * moving, ""


def _mass_kg(result, spacecraft) -> float:
    """The mean mass in the run: the dry one, and the propellant as recorded."""
    remaining = result.series.get(f"{spacecraft.name}.fuel_mass_remaining")
    return spacecraft.dry_mass_kg + (float(np.mean(remaining.data)) if remaining is not None else 0.0)


def _process_noise(h: float, model: Model, with_drag: bool) -> np.ndarray:
    """(7, 7) what a step of ``h`` [s] adds."""
    density = 2.0 * model.acceleration_m_s2 ** 2 * ACCELERATION_TIME_S  # [m^2/s^3]
    noise = np.zeros((7, 7))
    one = np.eye(3)
    noise[0:3, 0:3], noise[3:6, 3:6] = density * h ** 3 / 3.0 * one, density * h * one
    noise[0:3, 3:6] = noise[3:6, 0:3] = density * h ** 2 / 2.0 * one
    if with_drag:
        noise[6, 6] = (model.drag_pct / 100.0) ** 2 * -math.expm1(-2.0 * h / DRAG_TIME_S)
    return noise


# -- the measurements --------------------------------------------------------


@dataclass
class _Seen:
    """What one station sees at the measurement times: ``on`` (n,), and the partials of its measurements."""

    on: np.ndarray
    rows: np.ndarray  # (n, m, 6) by position and velocity
    sigmas: np.ndarray  # (m,)
    biased: np.ndarray  # (m,) 1 for the range, which has the bias


def partials(to_craft: np.ndarray, velocity: np.ndarray, tracking: Tracking) -> tuple[np.ndarray, np.ndarray]:
    """``(rows (n, m, 6), sigmas (m,))`` of the range, the range rate and
    the two angles that ``tracking`` measures, for the vector (n, 3) [m]
    from the station to the spacecraft and its rate (n, 3) [m/s], inertial."""
    distance = np.linalg.norm(to_craft, axis=1)[:, None]
    line = to_craft / distance
    zero = np.zeros_like(line)
    rows, sigmas = [], []
    if tracking.range_m is not None:
        rows.append(np.hstack([line, zero]))
        sigmas.append(tracking.range_m)
    if tracking.range_rate_m_s is not None:
        speed = np.einsum("ni,ni->n", line, velocity)[:, None]
        rows.append(np.hstack([(velocity - speed * line) / distance, line]))
        sigmas.append(tracking.range_rate_m_s)
    if tracking.angle_deg is not None:
        # Any two directions across the line of sight serve: the noise is the same in both.
        least = np.eye(3)[np.argmin(np.abs(line), axis=1)]
        first = np.cross(line, least)
        first /= np.linalg.norm(first, axis=1)[:, None]
        for across in (first, np.cross(line, first)):
            rows.append(np.hstack([across / distance, zero]))
            sigmas.append(math.radians(tracking.angle_deg))
    return np.stack(rows, axis=1), np.array(sigmas)


def _station(station, dcm_pn: np.ndarray, r: np.ndarray, v: np.ndarray, tracking: Tracking) -> _Seen:
    lat, lon = math.radians(station.latitude_deg), math.radians(station.longitude_deg)
    site = geodesy.geodetic_to_pcpf(lat, lon, station.altitude_m)
    up = np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)])
    site_n, up_n = np.einsum("nji,j->ni", dcm_pn, site), np.einsum("nji,j->ni", dcm_pn, up)
    pole = dcm_pn[:, 2, :] * constants.EARTH_ROTATION_RAD_S
    to_craft = r - site_n
    elevation = np.einsum("ni,ni->n", to_craft, up_n) / np.linalg.norm(to_craft, axis=1)
    rows, sigmas = partials(to_craft, v - np.cross(pole, site_n), tracking)
    biased = np.zeros(len(sigmas))
    biased[0] = 1.0 if tracking.range_m is not None else 0.0
    return _Seen(elevation >= math.sin(math.radians(station.min_elevation_deg)), rows, sigmas, biased)


def _update(p: np.ndarray, h: np.ndarray, noise: np.ndarray) -> np.ndarray:
    """The covariance after the measurements with partials ``h`` (m, n) and variances ``noise`` (m,)."""
    crossed = p @ h.T
    gain = np.linalg.solve(h @ crossed + np.diag(noise), crossed.T).T
    left = np.eye(len(p)) - gain @ h
    p = left @ p @ left.T + (gain * noise) @ gain.T
    return 0.5 * (p + p.T)


# -- the filter --------------------------------------------------------------


def _stations(scenario, tracking: Tracking) -> list:
    if tracking.range_m is None and tracking.range_rate_m_s is None and tracking.angle_deg is None:
        return []
    names = [station.name for station in scenario.ground_stations]
    wanted = names if tracking.stations is None else list(tracking.stations)
    for name in wanted:
        if name not in names:
            raise OrbitKnowledgeError(f"the scenario has no ground station {name!r}")
    return [station for station in scenario.ground_stations if station.name in wanted]


def check(scenario, tracking: Tracking, model: Model) -> None:
    """Raise :class:`OrbitKnowledgeError` for choices that give no answer with any run."""
    if scenario.gravity.central_body != "earth":
        raise OrbitKnowledgeError("this is for orbits around the Earth, and the scenario has another central body")
    for value, what in ((tracking.range_m, "range noise"), (tracking.range_rate_m_s, "range rate noise"),
                        (tracking.angle_deg, "angle noise"), (tracking.gnss_m, "GNSS noise"),
                        (tracking.interval_s, "time between measurements"), (model.position_m, "position at the start"),
                        (model.velocity_m_s, "velocity at the start")):
        if value is not None and not (math.isfinite(value) and value > 0.0):
            raise OrbitKnowledgeError(f"the {what} must be above 0")
    for value, what in ((tracking.range_bias_m, "range bias"), (model.drag_pct, "error of the drag"),
                        (model.acceleration_m_s2, "unmodelled acceleration")):
        if not (math.isfinite(value) and value >= 0.0):
            raise OrbitKnowledgeError(f"the {what} must be 0 or more")
    if not _stations(scenario, tracking) and tracking.gnss_m is None:
        raise OrbitKnowledgeError("nothing measures the orbit: choose a ground station and what it measures, or a GNSS "
                                  "receiver")


def _times(first: float, last: float, until: float, tracking: Tracking, r: np.ndarray,
           v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(the steps' times, whether a measurement is made at each)``."""
    fastest = float(np.min(np.linalg.norm(r, axis=1) / np.linalg.norm(v, axis=1)))  # [s] a radian, at least
    most = min(_STEP_RAD * fastest, _MAX_STEP_S)
    parts = math.ceil(tracking.interval_s / most - 1e-9)
    step = tracking.interval_s / parts
    count = math.floor((last - first) / step + 1e-9)
    if count > MAX_STEPS:
        raise OrbitKnowledgeError(f"{count:,} steps are too many: choose a longer time between measurements or a "
                                  "shorter run")
    times = first + step * np.arange(count + 1)
    measured = (np.arange(count + 1) % parts == 0) & (times <= until + 1e-6)
    if last - times[-1] > 1e-3:
        times, measured = np.append(times, last), np.append(measured, False)
    return times, measured


def knowledge(result, scenario, spacecraft_name: str, tracking: Tracking = USUAL_TRACKING,
              model: Model = USUAL_MODEL, cancelled=lambda: False) -> Knowledge:
    """How well ``spacecraft_name``'s orbit in ``result``, a run of ``scenario``, is known over time (module docstring)."""
    check(scenario, tracking, model)
    spacecraft = next((sc for sc in scenario.spacecraft if sc.name == spacecraft_name), None)
    states = recorded_states(result, spacecraft_name, "earth")
    if spacecraft is None or states is None:
        raise OrbitKnowledgeError(f"the run recorded no position and velocity of {spacecraft_name!r}")
    sampled, r, v = states
    if len(sampled) < 2:
        raise OrbitKnowledgeError("the run is too short")
    first, last = float(sampled[0]), float(sampled[-1])
    until = last if tracking.until_s is None else min(max(float(tracking.until_s), first), last)
    stations = _stations(scenario, tracking)
    t, measured = _times(first, last, until, tracking, r, v)
    drag, missing = _drag(result, scenario, spacecraft, sampled, r, v) if model.drag_pct else (np.zeros_like(r), "")

    def orbit(at: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return (hermite_states(at, sampled, r, v)[0],
                np.column_stack([np.interp(at, sampled, drag[:, k]) for k in range(3)]))

    at_r, at_v = hermite_states(t, sampled, r, v)
    seen = _all_seen(result, scenario, stations, t[measured], at_r[measured], at_v[measured], tracking)
    pole = _earth_axes(result, scenario, t[:1])[0, 2]
    covariances = _filter(t, measured, orbit, pole, seen, tracking, model, bool(np.any(drag)), cancelled)
    dcm = hill_dcm(at_r, at_v)
    # The velocity's axes are the orbit's at that moment: the inertial velocity, shown on them.
    position = np.sqrt(np.maximum(np.einsum("nij,njk,nik->ni", dcm, covariances[:, 0:3, 0:3], dcm), 0.0))
    velocity = np.sqrt(np.maximum(np.einsum("nij,njk,nik->ni", dcm, covariances[:, 3:6, 3:6], dcm), 0.0))
    found = Knowledge(spacecraft_name, scenario.epoch_utc, t, position, velocity, until, covariances[-1])
    found.sources = [Source(station.name, int(np.count_nonzero(np.diff(one.on.astype(int), prepend=0) == 1)),
                            int(np.count_nonzero(one.on))) for station, one in zip(stations, seen)]
    if tracking.gnss_m is not None:
        found.sources.append(Source("GNSS", 0, int(np.count_nonzero(measured))))
    found.spans = _spans(found)
    if missing:
        found.notes.append(f"The error of the drag is not in the numbers: {missing}.")
    _add_notes(found, result, spacecraft)
    return found


def _earth_axes(result, scenario, t: np.ndarray) -> np.ndarray:
    """(n, 3, 3) from inertial to Earth-fixed axes, as the run had them."""
    dcm = geometry.recorded_dcm(result, "earth", t)
    return dcm if dcm is not None else geometry.earth_dcm(scenario.epoch_utc, t)


def _all_seen(result, scenario, stations, t, r, v, tracking: Tracking) -> list[_Seen]:
    if not stations:
        return []
    dcm = _earth_axes(result, scenario, t)
    return [_station(station, dcm, r, v, tracking) for station in stations]


def _filter(t: np.ndarray, measured: np.ndarray, orbit, pole: np.ndarray, seen: list[_Seen], tracking: Tracking,
            model: Model, with_drag: bool, cancelled) -> np.ndarray:
    """(n, 6, 6) the covariance of the position and velocity at each of
    ``t``, after its measurement, inertial axes."""
    size = 7 + len(seen)
    p = np.zeros((size, size))
    p[range(3), range(3)], p[range(3, 6), range(3, 6)] = model.position_m ** 2, model.velocity_m_s ** 2
    p[6, 6] = (model.drag_pct / 100.0) ** 2 if with_drag else 0.0
    p[range(7, size), range(7, size)] = tracking.range_bias_m ** 2
    kept = np.empty((len(t), 6, 6))
    noises: dict[float, np.ndarray] = {}
    row = -1  # among the measurement times
    for block in range(0, len(t), _BLOCK):
        if cancelled():
            raise OrbitKnowledgeError("cancelled")
        # One time before the block, whose step leads into it.
        nodes = t[max(block - 1, 0):block + _BLOCK]
        steps = _transitions(nodes, orbit, pole) if len(nodes) > 1 else np.empty((0, 7, 7))
        for k in range(block, min(block + _BLOCK, len(t))):
            if k > 0:
                h = round(float(t[k] - t[k - 1]), 6)
                if h not in noises:
                    noises[h] = _process_noise(h, model, with_drag)
                f = steps[k - max(block - 1, 0) - 1]
                p[:7] = f @ p[:7]
                p[:, :7] = p[:, :7] @ f.T
                p[:7, :7] += noises[h]
            if measured[k]:
                row += 1
                h_rows, variances = _rows_at(row, seen, tracking, size)
                if len(variances):
                    p = _update(p, h_rows, variances)
            kept[k] = p[:6, :6]
    return kept


def _rows_at(row: int, seen: list[_Seen], tracking: Tracking, size: int) -> tuple[np.ndarray, np.ndarray]:
    """The partials and the variances of all that is measured at measurement time ``row``."""
    parts, variances = [], []
    for k, one in enumerate(seen):
        if one.on[row]:
            part = np.zeros((len(one.sigmas), size))
            part[:, :6], part[:, 7 + k] = one.rows[row], one.biased
            parts.append(part)
            variances.append(one.sigmas ** 2)
    if tracking.gnss_m is not None:
        parts.append(np.eye(3, size))
        variances.append(np.full(3, tracking.gnss_m ** 2))
    return (np.vstack(parts), np.concatenate(variances)) if parts else (np.empty((0, size)), np.empty(0))


# -- showing it --------------------------------------------------------------


def _spans(found: Knowledge) -> list[Span]:
    t, distance = found.time_s, found.distance_m
    length = next((hours * 3600.0 for hours in (1, 2, 3, 6, 12, 24, 48, 72, 120, 240, 480, 720)
                   if t[-1] - t[0] <= _ROWS * hours * 3600.0), (t[-1] - t[0]) / _ROWS)
    edges = sorted({*np.arange(t[0], t[-1], length).tolist(), float(t[-1]), found.until_s})
    spans = []
    for low, high in zip(edges[:-1], edges[1:]):
        inside = np.flatnonzero((t >= low - 1e-6) & (t <= high + 1e-6))
        if not len(inside) or high - low < 1.0:
            continue
        last = inside[-1]
        spans.append(Span(low, high, high <= found.until_s + 1e-6, tuple(SIGMAS * found.position_m[last]),
                          float(SIGMAS * distance[last]), float(SIGMAS * distance[inside].max())))
    return spans


def _add_notes(found: Knowledge, result, spacecraft) -> None:
    for source in found.sources:
        if not source.measurements:
            found.notes.append(f"{source.name} does not see the spacecraft while the orbit is tracked.")
    burns = sum(event.kind == events.BURN and event.spacecraft == found.spacecraft
                for event in events.extract_events(result))
    if burns:
        found.notes.append(f"The spacecraft burns {burns} time{'s' if burns > 1 else ''} in the run. The error of a "
                           "burn is not in the numbers: after it the orbit is known less well.")
    if spacecraft.enable_drag and spacecraft.facets:
        found.notes.append("The error of the drag is a share of the drag of a tumbling spacecraft with these facets.")


AXES = ("Radial", "Along-track", "Cross-track")
HEADERS = ("From [d]", "To [d]", "Part", *(f"{axis} [m]" for axis in AXES), "Position [m]", "Largest [m]")
NUMERIC = (0, 1, 3, 4, 5, 6, 7)
#: What the numbers leave out, shown with them (docs/models).
LIMITS = ("An estimate of what is possible, from noise and geometry. It is not an orbit determination: errors of the "
          "station positions, the clocks, the air above a station and wrong measurements are not in it.")


def rows(found: Knowledge) -> list[tuple[str, ...]]:
    """The table: :data:`SIGMAS` standard deviations at the end of each stretch, and the largest in it."""
    return [(f"{span.start_s / _DAY_S:.3f}", f"{span.end_s / _DAY_S:.3f}", "Tracked" if span.tracked else "Predicted",
             *(_metres(value) for value in (*span.end_m, span.end_position_m, span.largest_m)))
            for span in found.spans]


def _metres(value: float) -> str:
    return f"{value:,.0f}" if value >= 1000.0 else f"{value:.3g}"


def summary(found: Knowledge) -> str:
    """The answer in a sentence or two."""
    tracked = [span for span in found.spans if span.tracked]
    predicted = [span for span in found.spans if not span.tracked]
    parts = []
    if tracked:
        parts.append(f"At the end of the tracking the position is known within {_metres(tracked[-1].end_position_m)} m "
                     f"({SIGMAS:g} sigma).")
    if predicted:
        days = (predicted[-1].end_s - found.until_s) / _DAY_S
        parts.append(f"{days:.1f} days later it is {_metres(predicted[-1].end_position_m)} m.")
    return " ".join(parts)


def count_text(source: Source) -> str:
    """ "212 in 12 passes": how often it measured."""
    if not source.passes:
        return f"{source.measurements:,}"
    return f"{source.measurements:,} in {source.passes} pass{'es' if source.passes != 1 else ''}"


def csv_text(found: Knowledge) -> str:
    """One standard deviation at each step as CSV, in SI units and UTC."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["time_utc", "time_s", "radial_m", "along_track_m", "cross_track_m", "radial_m_s",
                     "along_track_m_s", "cross_track_m_s", "tracked"])
    dates = time_system.elapsed_to_utc(found.epoch_utc, list(found.time_s))
    for date, t, position, velocity in zip(dates, found.time_s, found.position_m, found.velocity_m_s):
        writer.writerow([date.isoformat(timespec="milliseconds") + "Z", f"{t:.3f}", *(f"{x:.6g}" for x in position),
                         *(f"{x:.6g}" for x in velocity), int(t <= found.until_s + 1e-6)])
    return out.getvalue()
