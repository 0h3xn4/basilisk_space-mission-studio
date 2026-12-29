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
"""A receiver for the signals of ships (AIS), aircraft (ADS-B) or devices on
the ground: who is in reach, how many messages collide, and how surely a
transmitter is noticed.

* Reach: the free-space link closes, the place is in the beam, and the
  spacecraft is high enough above its horizon.
* Collisions: a message is lost when ``separable`` others or more overlap
  it. With N transmitters in reach, each with a message every dT on one of c
  channels, the others that overlap it are ``k t (N - 1) / (dT c)`` in the
  mean (a Poisson number). k is 1 for messages in common slots and 2
  without any (ALOHA). Report ITU-R M.2084 has 1.6 for ships.
* Noticed: at least one message of a transmitter arrives, out of the
  ``T / dT`` that it sends while it is in reach (the same report).

The model and its limits: ``docs/models/payload-receiver.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..constants import BOLTZMANN_CONSTANT_J_K, SPEED_OF_LIGHT_M_S
from .geometry import View

_RINGS, _SECTORS = 40, 36  # [-] the parts of the ground up to the horizon
_REGION_RINGS = ((0.0, 1), (0.35, 6), (0.65, 12), (0.9, 18))  # (part of the radius, points), of about the same area each
_LINE = 4001  # [-] places on a line over the ground
_WIDEST_DEG = 89.0  # [deg] half a beam, for its edge on the ground
_CHUNK = 500  # [-] times that are computed together
_FINEST_STEP_S = 20.0  # [s] between the times that count along a run


# -- the link -------------------------------------------------------------------------------------------------------

def half_angle_deg(design) -> float:
    return min(design.beam_deg / 2.0, _WIDEST_DEG)


def sensitivity_dbm(design) -> float:
    """[dBm] The weakest signal that it can read."""
    noise_w = BOLTZMANN_CONSTANT_J_K * design.noise_k * design.bandwidth_khz * 1e3
    return 10.0 * math.log10(noise_w * 1e3) + design.snr_db


def received_dbm(design, range_m: float) -> float:
    """[dBm] At the receiver, from a transmitter at this distance."""
    spreading = 20.0 * math.log10(4.0 * math.pi * range_m * design.frequency_mhz * 1e6 / SPEED_OF_LIGHT_M_S)
    return (10.0 * math.log10(design.tx_power_w * 1e3) + design.tx_gain_dbi + design.rx_gain_dbi - design.losses_db
            - spreading)


def longest_range_m(design) -> float:
    """[m] At which the signal is just strong enough."""
    return 10.0 ** ((received_dbm(design, 1.0) - sensitivity_dbm(design)) / 20.0)


# -- who is in reach ------------------------------------------------------------------------------------------------

def in_reach(design, spacecraft: np.ndarray, look: np.ndarray, places: np.ndarray) -> np.ndarray:
    """Whether ``places`` (..., m, 3) [m] are in reach of the receiver at ``spacecraft`` (..., 3) that looks along
    ``look`` (..., 3), all from the body's centre. The vertical of a place is its direction from the centre."""
    line = places - spacecraft[..., None, :]
    distance = np.linalg.norm(line, axis=-1)
    line = line / distance[..., None]
    up = places / np.linalg.norm(places, axis=-1)[..., None]
    high = -np.einsum("...i,...i->...", line, up) >= math.sin(math.radians(design.min_elevation_deg))
    beam = np.einsum("...mi,...i->...m", line, look) >= math.cos(math.radians(half_angle_deg(design)))
    return high & beam & (distance <= longest_range_m(design))


def _across(axis: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Two unit vectors (n, 3) that are square to each other and to ``axis`` (n, 3)."""
    side = np.cross(axis, np.where(np.abs(axis[:, 2:]) < 0.9, [[0.0, 0.0, 1.0]], [[1.0, 0.0, 0.0]]))
    side /= np.linalg.norm(side, axis=-1)[:, None]
    return side, np.cross(axis, side)


def _cap(design, spacecraft: np.ndarray, look: np.ndarray, radius_m: float) -> tuple[np.ndarray, np.ndarray]:
    """The circle on the ground that holds what the beam sees: its middle as a direction (n, 3), and the cosine of its
    radius at the body's centre (n,). A beam that reaches past the horizon has all up to the horizon."""
    distance = np.linalg.norm(spacecraft, axis=-1)
    middle, cosine = spacecraft / distance[:, None], radius_m / distance
    half, turn = math.radians(half_angle_deg(design)), 2.0 * math.pi * np.arange(24) / 24.0
    side, third = _across(look)
    rays = math.cos(half) * look[:, None, :] + math.sin(half) * (
        np.cos(turn)[None, :, None] * side[:, None, :] + np.sin(turn)[None, :, None] * third[:, None, :])
    rays = np.concatenate([look[:, None, :], rays], axis=1)
    towards = -np.einsum("nmi,ni->nm", rays, spacecraft)
    under = towards ** 2 - (distance ** 2 - radius_m ** 2)[:, None]
    hits = ((under > 0.0) & (towards > 0.0)).all(axis=1)
    if hits.any():
        far = towards[hits] - np.sqrt(under[hits])
        places = (spacecraft[hits][:, None, :] + far[..., None] * rays[hits]) / radius_m
        middle, cosine = middle.copy(), cosine.copy()
        middle[hits] = places[:, 0]
        least = np.einsum("nmi,ni->nm", places[:, 1:], places[:, 0]).min(axis=1)
        cosine[hits] = 1.0 - 1.02 * (1.0 - least)  # and a little more, for the parts of the edge between the rays
    return middle, cosine


def _ground(design, spacecraft: np.ndarray, look: np.ndarray, radius_m: float) -> tuple[np.ndarray, np.ndarray]:
    """Places on the ground (n, m, 3) all over the :func:`_cap` of each of ``spacecraft`` (n, 3), and the area [m^2]
    that each stands for (n,)."""
    middle, least = _cap(design, spacecraft, look, radius_m)
    side, third = _across(middle)
    part = (np.arange(_RINGS) + 0.5) / _RINGS
    cosine = 1.0 - part[None, :] * (1.0 - least[:, None])  # rings of the same area
    sine = np.sqrt(1.0 - cosine ** 2)
    turn = 2.0 * math.pi * (np.arange(_SECTORS) + 0.5) / _SECTORS
    around = np.cos(turn)[None, :, None] * side[:, None, :] + np.sin(turn)[None, :, None] * third[:, None, :]
    places = radius_m * (cosine[:, :, None, None] * middle[:, None, None, :] + sine[:, :, None, None] * around[:, None, :, :])
    area = 2.0 * math.pi * radius_m ** 2 * (1.0 - least) / (_RINGS * _SECTORS)
    return places.reshape(len(spacecraft), -1, 3), area


def area_in_reach_m2(design, spacecraft: np.ndarray, look: np.ndarray, radius_m: float) -> np.ndarray:
    """[m^2] Of the ground, for each of ``spacecraft`` (n, 3)."""
    places, area = _ground(design, spacecraft, look, radius_m)
    return in_reach(design, spacecraft, look, places).sum(axis=-1) * area


def region_places(region, radius_m: float) -> np.ndarray:
    """Places (m, 3) that stand for the transmitters of ``region``, evenly over its circle."""
    latitude, longitude = math.radians(region.latitude_deg), math.radians(region.longitude_deg)
    middle = np.array([math.cos(latitude) * math.cos(longitude), math.cos(latitude) * math.sin(longitude), math.sin(latitude)])
    east = np.array([-math.sin(longitude), math.cos(longitude), 0.0])
    north = np.cross(middle, east)
    places = []
    for part, count in _REGION_RINGS:
        angle = part * region.radius_km * 1e3 / radius_m
        for turn in 2.0 * math.pi * np.arange(count) / count:
            places.append(math.cos(angle) * middle + math.sin(angle) * (math.cos(turn) * east + math.sin(turn) * north))
    return radius_m * np.array(places)


# -- what arrives ---------------------------------------------------------------------------------------------------

def overlapping(design, in_view):
    """[-] The other messages that overlap one message, in the mean (numbers or arrays)."""
    return design.overlap * design.message_ms * 1e-3 * np.maximum(np.asarray(in_view, dtype=float) - 1.0, 0.0) / (
        design.interval_s * design.channels)


def message_arrives(design, in_view):
    """[-] The part of the messages that are read, with ``in_view`` transmitters in reach."""
    others = overlapping(design, in_view)
    each, total = np.exp(-others), 0.0
    for count in range(design.separable):
        total = total + each
        each = each * others / (count + 1.0)
    return total


def noticed(design, in_view, time_s):
    """[-] The part of the transmitters from which one message or more arrives in ``time_s`` in reach. Each sends the
    whole messages that fit, and one more for a part of the transmitters."""
    whole, rest = divmod(time_s / design.interval_s, 1.0)
    lost = 1.0 - message_arrives(design, in_view)
    return 1.0 - lost ** whole * (1.0 - rest * (1.0 - lost))


def most_in_view(design, time_s: float, part: float) -> float:
    """[-] The most transmitters in reach at which ``part`` of them are noticed in ``time_s``."""
    low, high = 1.0, 1.0e9
    if noticed(design, low, time_s) < part:
        return 0.0
    for _ in range(80):
        middle = math.sqrt(low * high)
        low, high = (middle, high) if noticed(design, middle, time_s) >= part else (low, middle)
    return low


@dataclass(frozen=True)
class ReceiverResult:
    """What a receiver gives in the design case, with the transmitters spread evenly."""

    area_km2: float
    width_km: float
    longest_range_km: float
    margin_db: float  # at the farthest place that the beam and the elevation allow
    in_view: float
    message_part: float  # [-] of the messages that are read
    pass_s: float  # [s] that a place under the track is in reach
    noticed_part: float  # [-] in one such pass
    most: float  # [-] transmitters in reach at which 90 % are noticed in one pass
    doppler_khz: float
    rate_bps: float
    notes: tuple


def receiver_result(design, view: View) -> ReceiverResult:
    """The receiver ``design`` (``schema.payloads.ReceiverConfig``) in the case ``view``."""
    orbit = view.radius_m + view.altitude_m
    side = math.radians(view.off_nadir_deg)
    here, look = np.array([[orbit, 0.0, 0.0]]), np.array([[-math.cos(side), 0.0, -math.sin(side)]])
    area = float(area_in_reach_m2(design, here, look, view.radius_m)[0])
    # the lines of places in reach on the ground: across the flight, and along it through the middle of that one
    half = half_angle_deg(design)
    near, far = view.earth_angle_rad(view.off_nadir_deg - half), view.earth_angle_rad(view.off_nadir_deg + half)
    angles = np.linspace(near, far, _LINE)
    across = in_reach(design, here[0], look[0], view.radius_m * np.stack(
        [np.cos(angles), np.zeros_like(angles), -np.sin(angles)], axis=-1))
    width = float(across.mean()) * (far - near)
    middle = float(np.mean(angles[across])) if across.any() else 0.0
    angles = np.linspace(-1.0, 1.0, _LINE) * min(far - near, view.earth_angle_rad(90.0))
    track = view.radius_m * np.stack([np.cos(angles) * math.cos(middle), np.sin(angles),
                                      -np.cos(angles) * math.sin(middle)], axis=-1)
    along = in_reach(design, here[0], look[0], track)
    pass_s = float(along.mean()) * (angles[-1] - angles[0]) / (2.0 * math.pi) * view.period_s
    speed = 2.0 * math.pi * orbit / view.period_s
    lines = track[along] - here[0]
    closing = np.abs(lines[:, 1]) / np.linalg.norm(lines, axis=1) if along.any() else np.zeros(1)
    in_view = design.density_per_mkm2 * area / 1e12
    part = float(message_arrives(design, in_view))
    least = math.radians(design.min_elevation_deg)
    lowest = math.degrees(math.asin(view.radius_m * math.cos(least) / orbit))  # [deg] off nadir, for that elevation
    edge = math.radians(max(min(abs(view.off_nadir_deg) + half_angle_deg(design), lowest), 0.0))
    farthest = orbit * math.cos(edge) - math.sqrt(max(view.radius_m ** 2 - (orbit * math.sin(edge)) ** 2, 0.0))
    reach = longest_range_m(design)
    notes = []
    if area <= 0.0:
        notes.append("No place is in reach: the link does not close. Give the receiver more gain or less noise.")
    elif reach < farthest:
        notes.append(f"The signals of places farther than {reach / 1e3:.0f} km are too weak.")
    return ReceiverResult(
        area / 1e6, width * view.radius_m / 1e3, reach / 1e3,
        received_dbm(design, farthest) - sensitivity_dbm(design), in_view, part, pass_s,
        float(noticed(design, in_view, pass_s)), most_in_view(design, pass_s, 0.9),
        speed * float(closing.max()) / SPEED_OF_LIGHT_M_S * design.frequency_mhz * 1e3,
        in_view * part * design.message_bits / design.interval_s, tuple(notes))


# -- along a run ----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class RegionResult:
    """One region along a run."""

    name: str
    transmitters: float
    minutes_per_day: float  # that a transmitter in it is in reach
    noticed_part: float  # [-] of its transmitters, from which one message or more arrived
    longest_gap_h: float  # between two times in reach, for its middle


@dataclass(frozen=True)
class AlongRun:
    """The receiver along a run: for each time, and for each region."""

    in_view: np.ndarray  # (n,) transmitters in reach
    message_part: np.ndarray  # (n,) of the messages that are read
    regions: list


def along_run(design, time_s: np.ndarray, spacecraft: np.ndarray, look: np.ndarray, radius_m: float,
              duty_cycle: float) -> AlongRun:
    """``spacecraft`` and ``look`` (n, 3) in the body's own axes. The times that count are at least 20 s apart."""
    kept = [0]
    for index in range(1, len(time_s)):
        if time_s[index] - time_s[kept[-1]] >= _FINEST_STEP_S or index == len(time_s) - 1:
            kept.append(index)
    t, here, axis = time_s[kept], spacecraft[kept], look[kept]
    places = [region_places(region, radius_m) for region in design.regions]
    in_view = np.empty(len(t))
    seen = [np.empty((len(t), len(points)), dtype=bool) for points in places]
    for start in range(0, len(t), _CHUNK):
        part = slice(start, start + _CHUNK)
        in_view[part] = design.density_per_mkm2 / 1e12 * area_in_reach_m2(design, here[part], axis[part], radius_m)
        for points, found, region in zip(places, seen, design.regions):
            found[part] = in_reach(design, here[part], axis[part], np.broadcast_to(points, (len(here[part]), *points.shape)))
            in_view[part] += region.transmitters * found[part].mean(axis=1)
    arrives = message_arrives(design, in_view)
    lasts = np.gradient(t)  # [s] that each time stands for
    sent = lasts * duty_cycle / design.interval_s  # messages of one transmitter; under 1, one with this probability
    missed = np.maximum(sent, 1.0) * np.log(np.maximum(1.0 - np.minimum(sent, 1.0) * arrives, 1e-300))
    days = lasts.sum() / 86400.0
    regions = []
    for region, found in zip(design.regions, seen):
        regions.append(RegionResult(
            region.name, region.transmitters, float((found.mean(axis=1) * lasts).sum()) / 60.0 / days,
            float(np.mean(1.0 - np.exp(missed @ found))), _longest_gap_s(t, found[:, 0]) / 3600.0))
    return AlongRun(np.interp(time_s, t, in_view), np.interp(time_s, t, arrives), regions)


def _longest_gap_s(t: np.ndarray, seen: np.ndarray) -> float:
    """[s] The longest time without it, also at the start and the end of the run."""
    marks = np.concatenate([[t[0]], t[seen], [t[-1]]])
    return float(np.diff(marks).max())
