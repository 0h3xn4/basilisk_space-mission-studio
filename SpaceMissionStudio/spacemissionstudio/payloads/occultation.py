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
"""Radio occultation: when and where a receiver in orbit measures a profile
of the air with the signals of navigation satellites (GNSS).

While a navigation satellite rises or sets behind the Earth, its signal
passes through ever deeper or higher air, which bends it. The bending gives
the temperature, the pressure and the humidity from the top of the air to
the ground: one profile for each rising or setting.

* The navigation satellites are on the circular orbits of their published
  slots, with the secular drift from J2 (:data:`CONSTELLATIONS`).
* The air has the exponential refractivity of Recommendation ITU-R P.453,
  so a ray bends by ``sqrt(2 pi a / H) N(h)``.
* A profile begins and ends when the angle between the two satellites at
  the Earth's centre is the one of the rays at the two ends of the height
  range.

The model and its limits: ``docs/models/payload-occultation.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np

from .. import constants
from ..engine import geodesy
from .geometry import SECONDS_PER_DAY, PayloadError, View

_REFRACTIVITY, _SCALE_M = 315.0e-6, 7350.0  # [-], [m]: the world's mean of ITU-R P.453
_PLACE_M = 10.0e3  # [m] the height whose place and time stand for a profile
_L1_M = constants.SPEED_OF_LIGHT_M_S / 1575.42e6  # [m] the wavelength of GPS L1 and Galileo E1
STEP_S = 20.0  # [s] between the times at which the satellites are compared; the crossings are interpolated
_BANDS_DEG = (90, 60, 30, 0, -30, -60, -90)  # the latitudes between the rows of the table


# -- the navigation satellites --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Constellation:
    """The nominal slots of a navigation system, on circular orbits."""

    label: str
    epoch: datetime  # [UTC]
    axis_m: float
    inclination_deg: float
    slots: tuple  # (name, right ascension of the ascending node [deg], argument of latitude [deg]) at the epoch
    rates_deg_day: tuple | None = None  # of the node and the argument of latitude, as published; None: with J2


def _planes(letters: str, count: int, node_deg: float, first_deg: float, shift_deg: float) -> tuple:
    """``count`` slots, evenly spaced, in each of the planes ``letters``; the next plane is ahead by ``shift_deg``."""
    return tuple((f"{letter}{k + 1:02d}", (node_deg + 360.0 / len(letters) * p) % 360.0,
                  (first_deg + shift_deg * p + 360.0 / count * k) % 360.0)
                 for p, letter in enumerate(letters) for k in range(count))


_GPS_NODES = {"A": 288.85, "B": 348.85, "C": 48.85, "D": 108.85, "E": 168.85, "F": 228.85}  # [deg]
_GPS_LATITUDES = {  # [deg] argument of latitude of the slots 1 to 4
    "A": (239.54, 133.20, 343.09, 13.22), "B": (52.37, 144.75, 281.39, 175.79), "C": (83.29, 343.21, 311.08, 212.97),
    "D": (106.64, 236.86, 6.57, 138.77), "E": (168.46, 274.01, 37.48, 305.10), "F": (210.30, 316.64, 76.62, 106.76)}

#: The navigation systems by their name in ``schema.payloads.OccultationConfig``.
CONSTELLATIONS = {
    # GPS SPS Performance Standard, 5th edition, 2020, Table 3.2-1: the 24 slots at the start of 2017
    "gps": Constellation("GPS", datetime(2016, 12, 31, 23, 59, 43), 26559.7e3, 55.0, tuple(
        (f"{plane}{k + 1}", node, angle) for plane, node in _GPS_NODES.items() for k, angle in enumerate(_GPS_LATITUDES[plane]))),
    # Galileo OS Service Definition Document 1.3, reference constellation: Walker 24/3/1
    "galileo": Constellation("Galileo", datetime(2016, 11, 21), 29599.801e3, 56.0,
                             _planes("ABC", 8, 317.632, 180.153, 15.0),
                             (-0.02764398, 613.72253566)),
    # GLONASS ICD 5.1, 2008, Appendix 3: 8 satellites in each of 3 planes, 15 deg apart; the axis from the period
    "glonass": Constellation("GLONASS", datetime(1982, 12, 31, 21), 25508.0e3, 64.8, tuple(
        (f"{slot:02d}", (251.25 + 120.0 * ((slot - 1) // 8)) % 360.0,
         (145.4436 + 15.0 * (27 - 3 * slot + 25 * ((slot - 1) // 8))) % 360.0) for slot in range(1, 25)),
                             (math.degrees(-0.59251e-3), 360.0 * SECONDS_PER_DAY / 40544.0)),
    # BeiDou: 24 satellites in medium orbits, Walker 24/3/1, 21 528 km. No published node: the first is put at 0
    "beidou": Constellation("BeiDou", datetime(2020, 1, 1), 27906.1e3, 55.0, _planes("ABC", 8, 0.0, 0.0, 15.0)),
}


def drift_rad_s(axis_m: float, inclination_deg: float, mu: float) -> tuple[float, float]:
    """[rad/s] The mean rates of the node and of the argument of latitude on a circular orbit, with J2."""
    motion = math.sqrt(mu / axis_m ** 3)
    flat = 1.5 * constants.EARTH_J2 * (constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM["earth"] * 1e3 / axis_m) ** 2
    cosine = math.cos(math.radians(inclination_deg))
    return -flat * motion * cosine, motion * (1.0 + flat * (4.0 * cosine ** 2 - 1.0))


def circular_orbit(axis_m: float, inclination_deg: float, node_deg: float, latitude_deg: float,
                   rates_rad_s: tuple[float, float], t: np.ndarray) -> np.ndarray:
    """[m] The inertial positions (n, 3) at ``t`` [s] after the epoch of the angles, which change by ``rates_rad_s``."""
    node_rate, latitude_rate = rates_rad_s
    node, angle = math.radians(node_deg) + node_rate * t, math.radians(latitude_deg) + latitude_rate * t
    tilt = math.radians(inclination_deg)
    x, y, z = np.cos(angle), np.sin(angle) * math.cos(tilt), np.sin(angle) * math.sin(tilt)
    return axis_m * np.stack([np.cos(node) * x - np.sin(node) * y, np.sin(node) * x + np.cos(node) * y, z], axis=-1)


def chosen(design) -> list[str]:
    """The names of the navigation systems that the receiver hears."""
    return [name for name in CONSTELLATIONS if getattr(design, name)]


# -- the ray through the air ----------------------------------------------------------------------------------------

def _ray(height_m: float, radius_m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The impact parameter [m] of the ray whose lowest point is ``height_m`` over the ground, and its bending [rad]."""
    refractivity = _REFRACTIVITY * math.exp(-height_m / _SCALE_M)
    impact = (radius_m + height_m) * (1.0 + refractivity)
    return impact, np.sqrt(2.0 * math.pi * impact / _SCALE_M) * refractivity


def bending_deg(height_km: float) -> float:
    """[deg] How far the ray turns whose lowest point is at ``height_km``."""
    radius = np.array(constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM["earth"] * 1e3)
    return math.degrees(float(_ray(height_km * 1e3, radius)[1]))


def _between(height_m: float, radius_m, low_m, high_m) -> np.ndarray:
    """[rad] At the Earth's centre, between the two satellites when their ray is lowest at ``height_m``."""
    impact, bending = _ray(height_m, radius_m)
    return np.arccos(impact / low_m) + np.arccos(impact / high_m) + bending


# -- the profiles ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Profile:
    """One rising or setting of a navigation satellite."""

    time_s: float  # at 10 km, or at the lowest height when that is higher
    system: str  # a key of :data:`CONSTELLATIONS`
    satellite: str
    rising: bool
    azimuth_deg: float  # from the flight direction: 0 ahead, 180 behind
    duration_s: float
    drift_km: float  # that the lowest point of the ray moves over the ground
    latitude_deg: float
    longitude_deg: float
    start_s: float
    end_s: float


def _crossings(t: np.ndarray, value: np.ndarray, up: bool) -> np.ndarray:
    """The times at which ``value`` goes through 0, upwards or downwards."""
    before, after = value[:-1], value[1:]
    at = np.flatnonzero((before < 0.0) & (after >= 0.0) if up else (before >= 0.0) & (after < 0.0))
    return t[at] + (t[at + 1] - t[at]) * before[at] / (before[at] - after[at])


def _pairs(starts: np.ndarray, ends: np.ndarray, turns: np.ndarray) -> list[tuple[float, float]]:
    """Each start with the next end, when the satellite does not turn back before it."""
    found = []
    for start in starts:
        end = ends[np.searchsorted(ends, start)] if len(ends) and ends[-1] >= start else None
        back = turns[np.searchsorted(turns, start, side="right")] if len(turns) and turns[-1] > start else math.inf
        if end is not None and end <= back:
            found.append((float(start), float(end)))
    return found


def _vector_at(t: np.ndarray, vectors: np.ndarray, when: float) -> np.ndarray:
    found = np.array([np.interp(when, t, vectors[:, k]) for k in range(3)])
    return found / np.linalg.norm(found)


class _Geometry:
    """The receiver and one navigation satellite over the times ``t``."""

    def __init__(self, t: np.ndarray, low: np.ndarray, high: np.ndarray):
        self.t = t
        self.low_m, self.high_m = np.linalg.norm(low, axis=1), np.linalg.norm(high, axis=1)
        self.up = low / self.low_m[:, None]
        to = high / self.high_m[:, None]
        cosine = np.einsum("ni,ni->n", self.up, to)
        self.angle = np.arccos(np.clip(cosine, -1.0, 1.0))
        ahead = to - cosine[:, None] * self.up
        self.ahead = ahead / np.maximum(np.linalg.norm(ahead, axis=1), 1e-12)[:, None]  # level, towards the satellite
        radius = constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM["earth"] * 1e3
        limb = np.arccos(np.clip(radius / self.low_m, -1.0, 1.0))
        north = np.cos(limb) * self.up[:, 2] + np.sin(limb) * self.ahead[:, 2]
        self.radius_m = radius * (1.0 - north ** 2 / geodesy.WGS84_INVERSE_FLATTENING)

    def below(self, height_m: float) -> np.ndarray:
        """[rad] How far the satellite is past the ray that is lowest at ``height_m``: over 0 it is hidden deeper."""
        return self.angle - _between(height_m, self.radius_m, self.low_m, self.high_m)

    def place(self, height_m: float) -> np.ndarray:
        """The directions (n, 3) from the Earth's centre to the lowest point of that ray."""
        impact, bending = _ray(height_m, self.radius_m)
        turn = (np.arccos(impact / self.low_m) + bending / 2.0)[:, None]
        return np.cos(turn) * self.up + np.sin(turn) * self.ahead


def _in_view(design, azimuth_deg: float) -> bool:
    ahead, behind = azimuth_deg <= design.azimuth_deg, 180.0 - azimuth_deg <= design.azimuth_deg
    return {"fore": ahead, "aft": behind, "both": ahead or behind}[design.antennas]


def profiles(design, t: np.ndarray, low: np.ndarray, flight: np.ndarray, to_fixed, since_s: dict, mu: float) -> list:
    """The :class:`Profile` list of a receiver at ``low`` (n, 3) [m] with its flight axis along ``flight`` (n, 3), both
    inertial, at ``t`` [s]. ``to_fixed(when, vector)`` turns a vector with the Earth. ``since_s``: for each navigation
    system, the time [s] from its epoch to ``t = 0``."""
    top, bottom = design.top_km * 1e3, design.bottom_km * 1e3
    middle = min(max(bottom, _PLACE_M), top)
    found = []
    for system in chosen(design):
        orbit = CONSTELLATIONS[system]
        rates = (tuple(math.radians(rate) / SECONDS_PER_DAY for rate in orbit.rates_deg_day) if orbit.rates_deg_day
                 else drift_rad_s(orbit.axis_m, orbit.inclination_deg, mu))
        for satellite, node, latitude in orbit.slots:
            high = circular_orbit(orbit.axis_m, orbit.inclination_deg, node, latitude, rates, since_s[system] + t)
            both = _Geometry(t, low, high)
            over, under, half = both.below(top), both.below(bottom), both.below(middle)
            events = [(pair, False) for pair in _pairs(_crossings(t, over, True), _crossings(t, under, True),
                                                       _crossings(t, over, False))]
            events += [(pair, True) for pair in _pairs(_crossings(t, under, False), _crossings(t, over, False),
                                                       _crossings(t, under, True))]
            if not events:
                continue
            places = {height: both.place(height) for height in (top, bottom, middle)}
            for (start, end), rising in events:
                times = _crossings(t, half, not rising)
                inside = times[(times >= start) & (times <= end)]
                when = float(inside[0]) if len(inside) else (start + end) / 2.0
                up, ahead = _vector_at(t, both.up, when), _vector_at(t, both.ahead, when)
                axis = _vector_at(t, flight, when)
                axis = axis - (axis @ up) * up
                azimuth = math.degrees(math.acos(max(-1.0, min(1.0, float(axis @ ahead) / float(np.linalg.norm(axis))))))
                if not _in_view(design, azimuth):
                    continue
                first, last = ((bottom, top) if rising else (top, bottom))
                ends = [to_fixed(at, _vector_at(t, places[height], at)) for at, height in ((start, first), (end, last))]
                place = to_fixed(when, _vector_at(t, places[middle], when))
                found.append(Profile(
                    when, system, satellite, rising, azimuth, end - start,
                    math.acos(max(-1.0, min(1.0, float(ends[0] @ ends[1])))) * both.radius_m[0] / 1e3,
                    math.degrees(math.asin(place[2])), math.degrees(math.atan2(place[1], place[0])), start, end))
    return sorted(found, key=lambda profile: profile.time_s)


def turned(when: float, vector: np.ndarray) -> np.ndarray:
    """``vector`` as the turning Earth sees it, ``when`` [s] after both had the same axes."""
    angle = constants.EARTH_ROTATION_RAD_S * when
    cosine, sine = math.cos(angle), math.sin(angle)
    return np.array([cosine * vector[0] + sine * vector[1], cosine * vector[1] - sine * vector[0], vector[2]])


# -- what they come to ----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class OccultationResult:
    """What a receiver gives in the design case: one day over the Earth."""

    profiles: list
    vertical_km: float
    horizontal_km: float
    most_at_once: int
    rate_bps: float
    notes: list = field(default_factory=list)


def resolution_km(low_m: float, high_m: float) -> tuple[float, float]:
    """[km] The height that one ray blurs in thin air (the diameter of the first Fresnel zone), and the length of the
    path in the lowest layer of this height (Kursinski et al., 1997)."""
    radius = constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM["earth"] * 1e3
    near, far = math.sqrt(low_m ** 2 - radius ** 2), math.sqrt(high_m ** 2 - radius ** 2)
    vertical = 2.0 * math.sqrt(_L1_M * near * far / (near + far))
    return vertical / 1e3, 2.0 * math.sqrt(2.0 * radius * vertical) / 1e3


def most_at_once(found: list) -> int:
    """The most profiles that the receiver follows at the same time."""
    marks = sorted([(profile.start_s, 1) for profile in found] + [(profile.end_s, -1) for profile in found])
    return int(max(np.cumsum([step for _time, step in marks]))) if marks else 0


def mean_rate_bps(design, found: list, time_s: float) -> float:
    """[bit/s] The mean over ``time_s``, with data only while a satellite rises or sets."""
    return design.rate_kbps * 1e3 * sum(profile.duration_s for profile in found) / time_s


def band_rows(found: list, days: float) -> tuple[list, list]:
    """The names and rows of the table by latitude: profiles, profiles a day, and the mean distance [km] between the
    places of one day."""
    names, rows = [], []
    radius_km = constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM["earth"]
    for north, south in zip(_BANDS_DEG[:-1], _BANDS_DEG[1:]):
        count = sum(south <= profile.latitude_deg < north or profile.latitude_deg == north == 90 for profile in found)
        area = 2.0 * math.pi * radius_km ** 2 * (math.sin(math.radians(north)) - math.sin(math.radians(south)))
        low, high = sorted((abs(south), abs(north)))
        names.append(f"{low} to {high} deg {'north' if north > 0 else 'south'}")
        rows.append([count, count / days, math.sqrt(area * days / count) if count else math.nan])
    return names, rows


def occultation_result(design, view: View) -> OccultationResult:
    """The receiver ``design`` (``schema.payloads.OccultationConfig``) in the case ``view``: a day on a circular orbit,
    with the navigation satellites as at their epochs."""
    if not math.isclose(view.mu_m3_s2, 3.986e14, rel_tol=1e-3):
        raise PayloadError("only the Earth has navigation satellites")
    orbit = view.radius_m + view.altitude_m
    t = np.arange(0.0, SECONDS_PER_DAY + STEP_S / 2.0, STEP_S)
    low = circular_orbit(orbit, view.inclination_deg, view.node_deg, 0.0,
                         drift_rad_s(orbit, view.inclination_deg, view.mu_m3_s2), t)
    flight = np.gradient(low, t, axis=0)
    found = profiles(design, t, low, flight, turned, dict.fromkeys(CONSTELLATIONS, 0.0), view.mu_m3_s2)
    axes = [CONSTELLATIONS[name].axis_m for name in chosen(design)]
    vertical, horizontal = resolution_km(orbit, min(axes))
    notes = [] if found else ["No navigation satellite rises or sets in the view of the antennas. Make them wider."]
    return OccultationResult(found, vertical, horizontal, most_at_once(found), mean_rate_bps(design, found, SECONDS_PER_DAY),
                             notes)


def along_run(design, epoch_utc: datetime, time_s: np.ndarray, position: np.ndarray, velocity: np.ndarray,
              flight: np.ndarray, dcm: np.ndarray, mu: float) -> list:
    """The :class:`Profile` list of a run: ``position``, ``velocity`` and the flight axis (n, 3), inertial, and the
    Earth's orientation (n, 3, 3)."""
    t = np.arange(time_s[0], time_s[-1] + STEP_S / 2.0, STEP_S)
    t = t[t <= time_s[-1]]
    if len(t) < 2:
        return []
    after = np.clip(np.searchsorted(time_s, t, side="right"), 1, len(time_s) - 1)
    span = (time_s[after] - time_s[after - 1])[:, None]
    part = (t - time_s[after - 1])[:, None] / span
    low = ((1.0 + 2.0 * part) * (1.0 - part) ** 2 * position[after - 1] + part * (1.0 - part) ** 2 * span * velocity[after - 1]
           + part ** 2 * (3.0 - 2.0 * part) * position[after] - part ** 2 * (1.0 - part) * span * velocity[after])  # Hermite
    axis = np.column_stack([np.interp(t, time_s, flight[:, k]) for k in range(3)])

    def to_fixed(when: float, vector: np.ndarray) -> np.ndarray:
        index = int(np.argmin(np.abs(time_s - when)))
        return turned(when - time_s[index], dcm[index] @ vector)

    since = {name: (epoch_utc - orbit.epoch).total_seconds() for name, orbit in CONSTELLATIONS.items()}
    return profiles(design, t, low, axis, to_fixed, since, mu)
