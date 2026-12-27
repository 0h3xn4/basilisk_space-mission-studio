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
"""Sun outages at the ground stations (GMAT review GM-07, decisions SO-1
to SO-6): when the Sun stands behind the spacecraft, as the station's
antenna sees it, the antenna receives the Sun's radio noise too, and the
downlink can be lost.

**How much noise.** The Sun is a disc of 0.53 deg with one brightness
temperature, ``T = 120000 g f^-0.75`` K (f in GHz, below about 30 GHz;
``g`` = 0.5 for one polarisation): the quiet Sun of Recommendation ITU-R
S.1525-1. The antenna takes it in through a Gaussian main lobe whose
half-power width follows from the station's receive gain
(:func:`beamwidth_deg`). The rise ``dT`` lowers C/N by
``10 log10(1 + dT / T_sys)`` dB.

**When it counts.** An outage lasts while the spacecraft is above the
station's lowest elevation and the loss is at least ``loss_db``
(:func:`limit_angle_deg` turns that into an angle between the two), or
while the angle is below ``angle_deg`` when the caller gives one, as
deep-space stations plan it.

**Which orbit.** :func:`of_run` reads a run's states, so it finds the
outages in the days flown. :func:`of_geostationary` holds a satellite
over a longitude and looks as far ahead as asked: the two seasons a year,
near the equinoxes.

**How it looks.** The directions are taken on a coarse grid. Between two
samples the angle cannot fall below ``(a1 + a2 - turned) / 2``, where
``turned`` is how far the two directions moved. Only the steps where that
is below the limit are looked at again, finely (:func:`_intervals`), so a
crossing of some seconds is not missed.
"""

from __future__ import annotations

import csv
import io
import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from ..engine import geodesy, time_system
from ..engine.events import SUN_OUTAGE, Event
from ..engine.trajectory_difference import hermite_states
from ..operations import geometry

SUN_DIAMETER_DEG = 0.53  # [deg] ITU-R S.1525-1, Annex 1
QUIET_SUN_K = 120000.0  # [K] at 1 GHz, both polarisations; ITU-R S.1525-1
POLARISATION = 0.5  # [-] an antenna takes one polarisation of the Sun's random one
APERTURE_EFFICIENCY = 0.6  # [-] of the station's dish, to go from its gain to its beam width
BEAM_CONSTANT_DEG = 70.0  # [deg] half-power width = 70 wavelength / diameter; ITU-R S.1525-1
DEFAULT_LOSS_DB = 1.0  # [dB]
DEFAULT_FREQUENCY_HZ = 12.0e9  # [Hz] a Ku-band downlink, for a satellite the scenario does not have
GEO_RADIUS_M = 42164.17e3  # [m]
_COARSE_S = 20.0  # [s] the first look at a run
_COARSE_GEO_S = 600.0  # [s] and at a satellite that stands still over the Earth: the Sun turns 2.5 deg
_FINE_PER_LIMIT = 20  # [-] fine samples while the directions turn by the limit angle
_DAY_S = 86400.0  # [s]
_BLOCK = 200_000  # [-] samples at a time, so a year needs little memory

#: What the caller gives for each time: unit vectors (n, 3) from the station to the spacecraft and to the Sun, and up.
View = Callable[[np.ndarray], tuple[np.ndarray, np.ndarray, np.ndarray]]


class SunOutageError(ValueError):
    """The outages cannot be computed; the message says why."""


@dataclass(frozen=True)
class Outage:
    station: str
    spacecraft: str
    start_s: float  # [s] after the epoch
    end_s: float  # [s]
    closest_s: float  # [s] when the Sun is nearest
    angle_deg: float  # [deg] the smallest angle between the spacecraft and the Sun's centre
    elevation_deg: float  # [deg] of the spacecraft then, geodetic
    noise_k: float  # [K] the antenna's rise in noise temperature then
    loss_db: float  # [dB] of C/N then

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


@dataclass(frozen=True)
class Limit:
    """What counts at a station for a spacecraft's downlink."""

    station: str
    spacecraft: str
    frequency_hz: float  # [Hz]
    beamwidth_deg: float  # [deg] half-power, full width
    worst_loss_db: float  # [dB] with the Sun right behind the spacecraft
    angle_deg: float | None  # [deg] an outage below it; None: the loss never reaches what counts


@dataclass
class Found:
    epoch_utc: str
    start_s: float  # [s] after the epoch
    end_s: float  # [s]
    outages: list[Outage] = field(default_factory=list)
    limits: list[Limit] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


# -- the noise ---------------------------------------------------------------


def beamwidth_deg(gain_dbi: float) -> float:
    """Half-power width [deg] of a dish of this gain: ``70 wavelength / D``
    with ``G = efficiency (pi D / wavelength)^2``. At most 180 deg."""
    return min(180.0, BEAM_CONSTANT_DEG * math.pi * math.sqrt(APERTURE_EFFICIENCY / 10.0 ** (gain_dbi / 10.0)))


def sun_temperature_k(frequency_hz: float) -> float:
    """The quiet Sun's brightness temperature [K] in one polarisation."""
    return QUIET_SUN_K * POLARISATION * (frequency_hz * 1e-9) ** -0.75


def noise_rise_k(angle_deg, gain_dbi: float, frequency_hz: float) -> np.ndarray:
    """The rise [K] of the antenna's noise temperature with the Sun's
    centre ``angle_deg`` off the boresight: the Sun's temperature times the
    gain over its disc, ``G / (4 pi)`` integrated over the solid angle."""
    angle = np.atleast_1d(np.asarray(angle_deg, dtype=float))
    rings, spokes = 12, 24
    radius = SUN_DIAMETER_DEG / 2.0 * (np.arange(rings) + 0.5) / rings  # [deg]
    turn = 2.0 * np.pi * (np.arange(spokes) + 0.5) / spokes
    x, y = np.outer(radius, np.cos(turn)).ravel(), np.outer(radius, np.sin(turn)).ravel()
    area = np.repeat(radius * SUN_DIAMETER_DEG / 2.0 / rings * 2.0 * np.pi / spokes, spokes) * np.radians(1.0) ** 2
    off_squared = (angle[:, None] + x) ** 2 + y ** 2  # [deg^2]
    gain = 10.0 ** (gain_dbi / 10.0) * np.exp(-4.0 * math.log(2.0) * off_squared / beamwidth_deg(gain_dbi) ** 2)
    return sun_temperature_k(frequency_hz) * (gain * area).sum(axis=1) / (4.0 * np.pi)


def loss_db(noise_k, system_noise_k: float) -> np.ndarray:
    """What the rise ``noise_k`` [K] takes from C/N [dB]."""
    return 10.0 * np.log10(1.0 + np.asarray(noise_k, dtype=float) / system_noise_k)


def limit_angle_deg(gain_dbi: float, frequency_hz: float, system_noise_k: float, least_loss_db: float) -> float | None:
    """The angle [deg] at which the loss is ``least_loss_db``; None when it
    is smaller even with the Sun right behind the spacecraft."""
    def loss(angle: float) -> float:
        return float(loss_db(noise_rise_k(angle, gain_dbi, frequency_hz), system_noise_k)[0])

    if loss(0.0) < least_loss_db:
        return None
    low, high = 0.0, 180.0
    for _ in range(40):
        middle = 0.5 * (low + high)
        low, high = (middle, high) if loss(middle) >= least_loss_db else (low, middle)
    return low


# -- the geometry ------------------------------------------------------------


def _angle_deg(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Between unit vectors, exact for small angles too."""
    return np.degrees(2.0 * np.arcsin(np.clip(0.5 * np.linalg.norm(a - b, axis=1), 0.0, 1.0)))


def _look(view: View, t: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """``(angle, elevation, to spacecraft, to Sun)`` at ``t``."""
    parts = [view(t[k:k + _BLOCK]) for k in range(0, len(t), _BLOCK)]
    craft, sun, up = (np.concatenate(part) for part in zip(*parts))
    return _angle_deg(craft, sun), np.degrees(np.arcsin(np.clip(np.einsum("ni,ni->n", craft, up), -1.0, 1.0))), \
        craft, sun


def _intervals(view: View, t: np.ndarray, limit_deg: float, least_elevation_deg: float) -> list[tuple]:
    """``(start, end, closest, smallest angle, elevation then)`` of each
    stretch with the Sun within ``limit_deg`` of the spacecraft and the
    spacecraft at ``least_elevation_deg`` or more (module docstring)."""
    angle, elevation, craft, sun = _look(view, t)
    # 1.2: the directions turn on arcs, and an arc is longer than its chord.
    craft_turned = 1.2 * _angle_deg(craft[1:], craft[:-1])
    turned = craft_turned + 1.2 * _angle_deg(sun[1:], sun[:-1])
    near = (0.5 * (angle[1:] + angle[:-1] - turned) < limit_deg) & (
        np.maximum(elevation[1:], elevation[:-1]) + craft_turned > least_elevation_deg)
    steps = np.flatnonzero(near)
    if not len(steps):
        return []
    parts = np.clip(np.ceil(turned[steps] / limit_deg * _FINE_PER_LIMIT), 2, 2000).astype(int)
    within = np.concatenate([np.arange(n) / n for n in parts])
    fine = np.repeat(t[steps], parts) + within * np.repeat(t[steps + 1] - t[steps], parts)
    fine = np.unique(np.concatenate([fine, t[steps + 1]]))
    angle, elevation, _craft, _sun = _look(view, fine)
    inside = np.minimum(limit_deg - angle, elevation - least_elevation_deg)  # 0 at an edge
    on = inside >= 0.0
    edges = np.flatnonzero(np.diff(np.concatenate([[False], on, [False]]).astype(int)))
    found = []
    for first, stop in zip(edges[::2], edges[1::2]):
        last = stop - 1
        closest = first + int(np.argmin(angle[first:stop]))
        when, smallest = _lowest(fine[first:stop], angle[first:stop])
        found.append((_edge(fine, inside, first, first - 1), _edge(fine, inside, last, last + 1), when, smallest,
                      float(elevation[closest])))
    return found


def _lowest(t: np.ndarray, angle: np.ndarray) -> tuple[float, float]:
    """The time and the value of the smallest angle, between the samples:
    along a straight pass the angle's square is a parabola in time."""
    k = int(np.argmin(angle))
    if not 0 < k < len(t) - 1:
        return float(t[k]), float(angle[k])
    near, squared = t[k - 1:k + 2] - t[k], angle[k - 1:k + 2] ** 2
    a, b, c = np.polyfit(near, squared, 2)
    if a <= 0.0:
        return float(t[k]), float(angle[k])
    at = float(np.clip(-0.5 * b / a, near[0], near[2]))
    return float(t[k]) + at, math.sqrt(min(max(c - 0.25 * b * b / a, 0.0), float(squared[1])))


def _edge(t: np.ndarray, inside: np.ndarray, on: int, off: int) -> float:
    """The time between sample ``on`` and its neighbour ``off`` where
    ``inside`` is 0; that of ``on`` at an end of the record."""
    if not 0 <= off < len(t):
        return float(t[on])
    part = inside[on] / (inside[on] - inside[off]) if inside[on] > inside[off] else 0.0
    return float(t[on] + part * (t[off] - t[on]))


def _unit(vectors: np.ndarray) -> np.ndarray:
    return vectors / np.linalg.norm(vectors, axis=1)[:, None]


def _site(station) -> tuple[np.ndarray, np.ndarray]:
    """The station's Earth-fixed position [m] and its local up."""
    lat, lon = math.radians(station.latitude_deg), math.radians(station.longitude_deg)
    return (geodesy.geodetic_to_pcpf(lat, lon, station.altitude_m),
            np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)]))


def _fixed(dcm_pn: np.ndarray, vectors_n: np.ndarray) -> np.ndarray:
    return np.einsum("nij,nj->ni", dcm_pn, vectors_n)


# -- the two questions -------------------------------------------------------


def downlink_frequency_hz(scenario, spacecraft, station, default_hz: float) -> float:
    """The carrier of ``spacecraft``'s downlink to ``station``: its RF
    link's, else that of a link of the scenario between them, else
    ``default_hz``."""
    if spacecraft.rf_link is not None:
        return float(spacecraft.rf_link.frequency_hz)
    for link in getattr(scenario, "links", None) or []:
        if link.transmitter == spacecraft.name and link.receiver == station.name:
            return float(link.frequency_hz)
    return default_hz


def _limit(station, name: str, frequency_hz: float, least_loss_db: float, angle_deg: float | None) -> Limit:
    gain, noise = station.rx_antenna_gain_dbi, station.system_noise_temp_k
    worst = float(loss_db(noise_rise_k(0.0, gain, frequency_hz), noise)[0])
    return Limit(station.name, name, frequency_hz, beamwidth_deg(gain), worst,
                 angle_deg if angle_deg is not None else limit_angle_deg(gain, frequency_hz, noise, least_loss_db))


def _check(stations, least_loss_db: float, angle_deg: float | None, frequency_hz: float) -> None:
    if not stations:
        raise SunOutageError("the scenario has no ground station")
    if angle_deg is not None and not 0.0 < angle_deg <= 90.0:
        raise SunOutageError("the angle must be above 0 and at most 90 deg")
    if not 0.01 <= least_loss_db <= 60.0:
        raise SunOutageError("the loss that counts must be from 0.01 to 60 dB")
    if not 1.0e8 <= frequency_hz <= 1.0e11:
        raise SunOutageError("the downlink frequency must be from 0.1 to 100 GHz")


def _add(found: Found, station, limit: Limit, view: View, t: np.ndarray) -> None:
    found.limits.append(limit)
    if limit.angle_deg is None:
        return
    for start, end, closest, angle, elevation in _intervals(view, t, limit.angle_deg, station.min_elevation_deg):
        noise = float(noise_rise_k(angle, station.rx_antenna_gain_dbi, limit.frequency_hz)[0])
        found.outages.append(Outage(station.name, limit.spacecraft, start, end, closest, angle, elevation, noise,
                                    float(loss_db(noise, station.system_noise_temp_k))))


def of_run(result, scenario, least_loss_db: float = DEFAULT_LOSS_DB, angle_deg: float | None = None,
           frequency_hz: float = DEFAULT_FREQUENCY_HZ) -> Found:
    """The outages in ``result``, a run of ``scenario``, at each of its
    ground stations. ``frequency_hz``: for a spacecraft without a radio."""
    body = scenario.gravity.central_body
    if body != "earth":
        raise SunOutageError("Sun outages are computed for ground stations on the Earth, and the scenario has "
                             "another central body")
    _check(scenario.ground_stations, least_loss_db, angle_deg, frequency_hz)
    centre = result.series.get(f"ephemeris.{body}.position_N")
    found = Found(scenario.epoch_utc, math.inf, 0.0)
    for spacecraft in scenario.spacecraft:
        position, velocity = (result.series.get(f"{spacecraft.name}.{part}") for part in ("position_N", "velocity_N"))
        if position is None or velocity is None or len(position.time_s) < 2:
            found.notes.append(f"{spacecraft.name}: the run recorded no position and velocity")
            continue
        times, keep = np.unique(np.asarray(position.time_s, dtype=float), return_index=True)
        r = np.asarray(position.data, dtype=float)[keep]
        if centre is not None:
            r = r - np.column_stack([np.interp(times, centre.time_s, centre.data[:, k]) for k in range(3)])
        v = np.column_stack([np.interp(times, velocity.time_s, velocity.data[:, k]) for k in range(3)])
        t = np.append(np.arange(times[0], times[-1], _COARSE_S), times[-1])
        found.start_s, found.end_s = min(found.start_s, float(t[0])), max(found.end_s, float(t[-1]))
        seen: dict = {}  # the last times looked at, which every station shares: the states and the Sun, Earth-fixed

        def states(at, times=times, r=r, v=v, seen=seen):
            if not np.array_equal(seen.get("at"), at):
                dcm = geometry.recorded_dcm(result, body, at)
                if dcm is None:
                    dcm = geometry.earth_dcm(scenario.epoch_utc, at, float(times[-1]))
                sun = geometry.erfa_sun(scenario.epoch_utc, at)
                seen.update(at=at, craft=_fixed(dcm, hermite_states(at, times, r, v)[0]), sun=_fixed(dcm, sun))
            return seen["craft"], seen["sun"]

        for station in scenario.ground_stations:
            site, up = _site(station)

            def view(at, states=states, site=site, up=up):
                craft, sun = states(at)
                return _unit(craft - site), _unit(sun - site), np.broadcast_to(up, craft.shape)

            carrier = downlink_frequency_hz(scenario, spacecraft, station, frequency_hz)
            _add(found, station, _limit(station, spacecraft.name, carrier, least_loss_db, angle_deg), view, t)
    if not math.isfinite(found.start_s):
        raise SunOutageError("the run recorded no spacecraft position")
    found.outages.sort(key=lambda outage: outage.start_s)
    return found


def of_geostationary(stations, longitude_deg: float, epoch_utc: str, days: float,
                     least_loss_db: float = DEFAULT_LOSS_DB, angle_deg: float | None = None,
                     frequency_hz: float = DEFAULT_FREQUENCY_HZ, name: str | None = None) -> Found:
    """The outages at ``stations`` of a satellite held over
    ``longitude_deg`` east on the equator, from ``epoch_utc`` for ``days``."""
    _check(stations, least_loss_db, angle_deg, frequency_hz)
    if not -180.0 <= longitude_deg <= 360.0:
        raise SunOutageError("the longitude must be from -180 to 360 deg east")
    if not 0.0 < days <= 3660.0:
        raise SunOutageError("the days to look ahead must be above 0 and at most 3660")
    try:
        time_system.tdb_seconds_past_j2000(epoch_utc)
    except ValueError as exc:
        raise SunOutageError(f"{epoch_utc!r} is not a date: {exc}") from exc
    name = name or f"GEO {longitude_deg:g} deg E"
    longitude = math.radians(longitude_deg)
    craft = GEO_RADIUS_M * np.array([math.cos(longitude), math.sin(longitude), 0.0])
    t = np.append(np.arange(0.0, days * _DAY_S, _COARSE_GEO_S), days * _DAY_S)
    seen: dict = {}

    def sun_fixed(at: np.ndarray) -> np.ndarray:
        if not np.array_equal(seen.get("at"), at):
            seen.update(at=at, sun=_fixed(geometry.itrs_dcm(epoch_utc, at), geometry.erfa_sun(epoch_utc, at)))
        return seen["sun"]

    found = Found(epoch_utc, 0.0, float(t[-1]))
    for station in stations:
        site, up = _site(station)
        line = _unit((craft - site)[None, :])

        def view(at, line=line, site=site, up=up):
            sun = _unit(sun_fixed(at) - site)
            return np.broadcast_to(line, sun.shape), sun, np.broadcast_to(up, sun.shape)

        elevation = math.degrees(math.asin(float(line[0] @ up)))
        if elevation < station.min_elevation_deg:
            found.notes.append(f"{station.name} does not see the satellite: it stands at {elevation:.1f} deg "
                               f"elevation, and the station needs {station.min_elevation_deg:g} deg")
            continue
        _add(found, station, _limit(station, name, frequency_hz, least_loss_db, angle_deg), view, t)
    found.outages.sort(key=lambda outage: outage.start_s)
    return found


# -- showing it --------------------------------------------------------------

HEADERS = ("Station", "Spacecraft", "Start (UTC)", "Length [min]", "Closest (UTC)", "Smallest angle [deg]",
           "Elevation [deg]", "Noise rise [K]", "C/N loss [dB]")
#: What the numbers leave out, shown with them (docs/models).
LIMITS = ("An estimate for a quiet Sun: near a solar maximum or in a flare the Sun is several times brighter. The side "
          "lobes and the pointing error of the station's antenna are not in it.")
NUMERIC = (3, 5, 6, 7, 8)


def rows(found: Found) -> list[tuple[str, ...]]:
    """The table's rows, in time order."""
    if not found.outages:
        return []
    starts = time_system.elapsed_to_utc(found.epoch_utc, [o.start_s for o in found.outages])
    closest = time_system.elapsed_to_utc(found.epoch_utc, [o.closest_s for o in found.outages])
    return [(o.station, o.spacecraft, f"{start:%Y-%m-%d %H:%M:%S}", f"{o.duration_s / 60.0:.2f}",
             f"{near:%H:%M:%S}", f"{o.angle_deg:.3f}", f"{o.elevation_deg:.1f}", f"{o.noise_k:.0f}",
             f"{o.loss_db:.1f}") for o, start, near in zip(found.outages, starts, closest)]


def limit_lines(found: Found) -> list[str]:
    """What counts at each station, a sentence each."""
    lines = []
    for limit in found.limits:
        head = (f"{limit.station}, {limit.spacecraft} at {limit.frequency_hz * 1e-9:.4g} GHz: beam "
                f"{limit.beamwidth_deg:.3g} deg wide, at most {limit.worst_loss_db:.2g} dB lost")
        lines.append(f"{head}. " + ("That is less than what counts, so there is no outage." if limit.angle_deg is None
                                    else f"An outage below {limit.angle_deg:.3g} deg from the Sun."))
    return lines


def events(found: Found) -> list[Event]:
    """The outages as events of the Timeline."""
    return [Event(SUN_OUTAGE, o.spacecraft, o.start_s, o.end_s, f"Sun outage at {o.station}",
                  f"{o.angle_deg:.2f} deg from the Sun, C/N {o.loss_db:.1f} dB lower", o.station)
            for o in found.outages]


def csv_text(found: Found) -> str:
    """The outages as CSV, in SI units and UTC."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["ground_station", "spacecraft", "start_utc", "end_utc", "closest_utc", "start_s", "end_s",
                     "smallest_angle_deg", "elevation_deg", "noise_rise_K", "cn_loss_dB"])
    for o in found.outages:
        utc = [f"{moment:%Y-%m-%dT%H:%M:%S}Z" for moment in
               time_system.elapsed_to_utc(found.epoch_utc, [o.start_s, o.end_s, o.closest_s])]
        writer.writerow([o.station, o.spacecraft, *utc, f"{o.start_s:.3f}", f"{o.end_s:.3f}", f"{o.angle_deg:.5f}",
                         f"{o.elevation_deg:.3f}", f"{o.noise_k:.2f}", f"{o.loss_db:.3f}"])
    return out.getvalue()
