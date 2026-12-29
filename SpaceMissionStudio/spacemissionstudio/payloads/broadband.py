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
"""A broadband antenna with several beams: where its beams are on the
ground, and how much each of them can send to the users.

* The beams are a honeycomb around the look direction. Each one has the
  reference pattern of Recommendation ITU-R S.1528 (recommends 1.2).
* Neighbouring beams share the band by colours. Beams of the same colour
  disturb each other.
* The modulation and coding is the fastest one of DVB-S2 and DVB-S2X that
  the signal allows, with the values of Recommendation ITU-R BO.1784.

The model and its limits: ``docs/models/payload-broadband.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..constants import BOLTZMANN_CONSTANT_J_K, SPEED_OF_LIGHT_M_S
from .geometry import PayloadError, View

#: The modulations and codings of DVB-S2 and DVB-S2X that no other one beats: (name, bit/s for each symbol/s, needed
#: signal over noise [dB]), in the order of the speed. Recommendation ITU-R BO.1784-1 (2016), Table 3, systems E1 and E2.
MODCODS = (
    ("QPSK 1/4", 0.49, -2.3), ("QPSK 13/45", 0.57, -2.03), ("QPSK 1/3", 0.66, -1.2), ("QPSK 2/5", 0.79, -0.3),
    ("QPSK 9/20", 0.89, 0.22), ("QPSK 1/2", 0.99, 1.0), ("QPSK 11/20", 1.09, 1.45), ("QPSK 3/5", 1.19, 2.2),
    ("QPSK 2/3", 1.32, 3.1), ("QPSK 3/4", 1.49, 4.0), ("QPSK 4/5", 1.59, 4.7), ("8APSK 5/9", 1.65, 4.73),
    ("8APSK 26/45", 1.71, 5.13), ("8PSK 3/5", 1.78, 5.5), ("16APSK 1/2", 1.97, 5.97), ("16APSK 8/15", 2.10, 6.55),
    ("16APSK 5/9", 2.19, 6.84), ("16APSK 3/5", 2.37, 7.41), ("16APSK 28/45", 2.46, 8.10), ("16APSK 23/36", 2.52, 8.38),
    ("16APSK 2/3", 2.64, 8.43), ("16APSK 25/36", 2.75, 9.27), ("16APSK 13/18", 2.86, 9.71), ("16APSK 3/4", 2.97, 10.2),
    ("16APSK 7/9", 3.08, 10.65), ("16APSK 4/5", 3.17, 11.0), ("32APSK 2/3", 3.29, 11.10), ("16APSK 5/6", 3.30, 11.6),
    ("32APSK 32/45", 3.51, 11.75), ("32APSK 11/15", 3.62, 12.17), ("32APSK 3/4", 3.70, 12.7), ("32APSK 7/9", 3.84, 13.05),
    ("32APSK 4/5", 3.95, 13.6), ("64APSK 32/45", 4.21, 13.98), ("64APSK 11/15", 4.34, 14.81), ("64APSK 7/9", 4.60, 15.47),
    ("64APSK 4/5", 4.74, 15.87), ("64APSK 5/6", 4.93, 16.55),
)
_NEEDED_DB = np.array([needed for _name, _speed, needed in MODCODS])
_SPEED = np.array([0.0, *(speed for _name, speed, _needed in MODCODS)])

_RINGS, _SECTORS = 6, 12  # [-] the parts of a beam's cell
_CHUNK = 400  # [-] times that are computed together
_FINEST_STEP_S = 10.0  # [s] between the times that count along a run
_NOTHING_DB = -300.0


# -- one beam -------------------------------------------------------------------------------------------------------

def half_angle_deg(design) -> float:
    """[deg] From the look direction to the edge of the outer beams."""
    return min(design.beam_deg * (design.rings * design.spacing + 0.5), 89.0)


def antenna_diameter_m(design) -> float:
    """[m] Of a round antenna with this beam: S.1528 has sqrt(1200) wavelengths over the diameter for half of it."""
    return 2.0 * math.sqrt(1200.0) * SPEED_OF_LIGHT_M_S / (design.frequency_ghz * 1e9) / design.beam_deg


def peak_gain_dbi(design) -> float:
    ratio = math.pi * antenna_diameter_m(design) * design.frequency_ghz * 1e9 / SPEED_OF_LIGHT_M_S
    return 10.0 * math.log10(design.antenna_efficiency * ratio ** 2)


def gain_dbi(design, off_axis_deg):
    """[dBi] At this angle from the middle of a beam: the pattern of S.1528 for round beams."""
    peak, side = peak_gain_dbi(design), design.sidelobe_db
    half = design.beam_deg / 2.0
    part = np.maximum(np.abs(off_axis_deg) / half, 1e-9)
    main = peak - 3.0 * np.minimum(part, 2.58) ** 1.5
    falling = np.maximum(peak + side - 25.0 * np.log10(part / 6.32), 0.0)
    far = np.where(np.abs(off_axis_deg) > 90.0, max(15.0 + side + 0.25 * peak, 0.0), np.where(part > 6.32, falling, peak + side))
    return np.where(part <= 2.58, main, far)


def eirp_dbw(design) -> float:
    return 10.0 * math.log10(design.power_w) + peak_gain_dbi(design)


def beam_band_hz(design) -> float:
    """[Hz] That one beam has: the band, shared by the colours, on one or two polarisations."""
    return design.bandwidth_mhz * 1e6 * design.polarisations / design.colours


def speed_of(design, ratio_db):
    """[bit/s] Of a beam whose signal is so far over the noise and the disturbances, with the margin taken off."""
    chosen = np.searchsorted(_NEEDED_DB, ratio_db - design.margin_db, side="right")
    return _SPEED[chosen] * beam_band_hz(design) / (1.0 + design.roll_off)


def modcod_of(design, ratio_db: float) -> str:
    """Its name, or "none"."""
    chosen = int(np.searchsorted(_NEEDED_DB, ratio_db - design.margin_db, side="right"))
    return MODCODS[chosen - 1][0] if chosen else "none"


# -- the honeycomb --------------------------------------------------------------------------------------------------

def honeycomb(design) -> tuple[np.ndarray, np.ndarray]:
    """The beams: their angles [deg] from the look direction (m, 2), to the right and along the flight, from the middle
    out; and their colours (m,)."""
    places = [(i, j) for i in range(-design.rings, design.rings + 1) for j in range(-design.rings, design.rings + 1)
              if abs(i + j) <= design.rings]
    grid = np.array(places)
    angles = design.spacing * design.beam_deg * np.column_stack(
        [grid[:, 0] + grid[:, 1] / 2.0, grid[:, 1] * math.sqrt(3.0) / 2.0])
    i, j = grid[:, 0], grid[:, 1]
    colours = {1: 0 * i, 3: (i + 2 * j) % 3, 4: i % 2 + 2 * (j % 2), 7: (i + 5 * j) % 7}[design.colours]
    order = np.lexsort((np.arctan2(angles[:, 1], angles[:, 0]), np.round(np.hypot(angles[:, 0], angles[:, 1]), 9)))
    return angles[order], colours[order]


def directions(angles_deg: np.ndarray) -> np.ndarray:
    """Unit vectors (..., 3) of these angles, in the axes right, flight, look."""
    away = np.radians(np.hypot(angles_deg[..., 0], angles_deg[..., 1]))
    turn = np.arctan2(angles_deg[..., 1], angles_deg[..., 0])
    return np.stack([np.sin(away) * np.cos(turn), np.sin(away) * np.sin(turn), np.cos(away)], axis=-1)


def levels_db(design, toward: np.ndarray, beams: np.ndarray, colours: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The gain [dBi] of the strongest beam towards each direction (..., 3), and that of all the others with its colour
    together."""
    cosine = np.clip(np.einsum("...i,mi->...m", toward, beams), -1.0, 1.0)
    gain = gain_dbi(design, np.degrees(np.arccos(cosine)))
    own = np.argmax(gain, axis=-1)
    best = np.take_along_axis(gain, own[..., None], axis=-1)[..., 0]
    power = 10.0 ** (gain / 10.0) * (colours == colours[own][..., None])
    others = np.maximum(power.sum(axis=-1) - 10.0 ** (best / 10.0), 0.0)
    return best, 10.0 * np.log10(np.maximum(others, 10.0 ** (_NOTHING_DB / 10.0)))


def ratios_db(design, gain, others, range_m, elevation_deg) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """[dB] The signal over the noise, over the disturbances, and over both together."""
    spreading = 20.0 * np.log10(4.0 * math.pi * range_m * design.frequency_ghz * 1e9 / SPEED_OF_LIGHT_M_S)
    air = design.air_loss_db / np.sin(np.radians(np.maximum(elevation_deg, 5.0)))
    noise = 10.0 * math.log10(BOLTZMANN_CONSTANT_J_K * beam_band_hz(design) / (1.0 + design.roll_off))
    over_noise = (10.0 * math.log10(design.power_w) + gain - design.losses_db - spreading - air + design.terminal_g_t_db_k - noise)
    beside = 10.0 ** ((others - gain) / 10.0) + 10.0 ** (-design.other_disturbance_db / 10.0)
    over_others = -10.0 * np.log10(beside)
    return over_noise, over_others, -10.0 * np.log10(10.0 ** (-over_noise / 10.0) + beside)


# -- the design case ------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Beam:
    """One beam in the design case."""

    colour: int
    off_look_deg: float
    elevation_deg: float  # in its middle; NaN: past the horizon
    over_noise_db: float  # there
    over_others_db: float
    speed_bps: float  # the mean of the parts of its cell
    area_km2: float  # of its cell that has a link
    edge_km: np.ndarray  # (n, 2) where its gain is 3 dB down, to the right and along the flight; NaN: past the horizon


@dataclass(frozen=True)
class BroadbandResult:
    """What the antenna gives in the design case."""

    beams: list
    speed_bps: float
    area_km2: float
    middle_width_km: float
    lowest_elevation_deg: float
    modcod: str  # in the middle of the first beam
    notes: tuple


def _ground(toward: np.ndarray, view: View) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Where lines of sight (..., 3), in the axes right, flight, look, meet the round Earth: the distance [m], the
    elevation [deg] of the spacecraft there, and the place [km] to the right and along the flight of the point below."""
    nadir, orbit = math.radians(view.off_nadir_deg), view.radius_m + view.altitude_m
    right, flight = toward[..., 0], toward[..., 1]
    down = toward[..., 2] * math.cos(nadir) - right * math.sin(nadir)
    aside = toward[..., 2] * math.sin(nadir) + right * math.cos(nadir)
    under = view.radius_m ** 2 - orbit ** 2 * (1.0 - down ** 2)
    distance = np.where((under > 0.0) & (down > 0.0), orbit * down - np.sqrt(np.maximum(under, 0.0)), np.nan)
    sine = (orbit * down - distance) / view.radius_m
    away = np.arccos(np.clip((orbit - distance * down) / view.radius_m, -1.0, 1.0)) * view.radius_m / 1e3
    flat = np.maximum(np.hypot(aside, flight), 1e-12)
    return distance, np.degrees(np.arcsin(np.clip(sine, -1.0, 1.0))), np.stack([away * aside / flat, away * flight / flat], axis=-1)


def _cell(design) -> tuple[np.ndarray, np.ndarray]:
    """Parts of a beam's cell: their angles [deg] from its middle (n, 2), and the solid angle that each stands for."""
    radius = design.spacing * design.beam_deg * math.sqrt(math.sqrt(3.0) / 2.0 / math.pi)  # a circle as large as the hexagon
    part = np.sqrt((np.arange(_RINGS) + 0.5) / _RINGS) * radius
    turn = 2.0 * math.pi * (np.arange(_SECTORS) + 0.5) / _SECTORS
    angles = np.stack([np.outer(part, np.cos(turn)), np.outer(part, np.sin(turn))], axis=-1).reshape(-1, 2)
    return angles, np.full(len(angles), math.pi * math.radians(radius) ** 2 / len(angles))


def broadband_result(design, view: View) -> BroadbandResult:
    """The antenna ``design`` (``schema.payloads.BroadbandConfig``) in the case ``view``."""
    angles, colours = honeycomb(design)
    middles = directions(angles)
    cell, solid = _cell(design)
    turn = 2.0 * math.pi * np.arange(49) / 48.0
    rim = design.beam_deg / 2.0 * np.column_stack([np.cos(turn), np.sin(turn)])
    found = []
    for index, angle in enumerate(angles):
        toward = directions(np.concatenate([[angle], angle + cell]))
        distance, elevation, _place = _ground(toward, view)
        gain, others = levels_db(design, toward, middles, colours)
        over_noise, over_others, both = ratios_db(design, gain, others, distance, elevation)
        speed = np.where(elevation >= design.min_elevation_deg, speed_of(design, np.nan_to_num(both, nan=_NOTHING_DB)), 0.0)[1:]
        area = np.nan_to_num(solid * distance[1:] ** 2 / np.sin(np.radians(elevation[1:])))
        linked = area[speed > 0.0].sum()
        found.append(Beam(int(colours[index]), float(np.hypot(*angle)), float(elevation[0]), float(over_noise[0]),
                          float(over_others[0]), float((speed * area).sum() / linked) if linked else 0.0, linked / 1e6,
                          _ground(directions(angle + rim), view)[2]))
    served = [beam for beam in found if beam.speed_bps > 0.0]
    if not served:
        raise PayloadError("no beam has a link: the signal is too weak, or the beams are too close to the horizon")
    notes = []
    if len(served) < len(found):
        notes.append(f"{len(found) - len(served)} of the {len(found)} beams have no link.")
    both = -10.0 * math.log10(10.0 ** (-found[0].over_noise_db / 10.0) + 10.0 ** (-found[0].over_others_db / 10.0)) \
        if math.isfinite(found[0].over_noise_db) else _NOTHING_DB
    across = found[0].edge_km[:, 0]
    return BroadbandResult(found, sum(beam.speed_bps for beam in served), float(sum(beam.area_km2 for beam in served)),
                           float(across.max() - across.min()), min(beam.elevation_deg for beam in served),
                           modcod_of(design, both), tuple(notes))


# -- along a run ----------------------------------------------------------------------------------------------------

def longest_wait_s(time_s: np.ndarray, linked: np.ndarray) -> float:
    """[s] The longest time without a link, also before the first and after the last one."""
    if not linked.any():
        return float(time_s[-1] - time_s[0])
    ends = np.concatenate([[time_s[0]], time_s[linked], [time_s[-1]]])
    return float(np.diff(ends).max())


def along_run(design, run) -> tuple[np.ndarray, np.ndarray]:
    """[s], [bit/s] The times that count, and the speed (n, m) of the beam that sees each place of ``design.places``."""
    from ..engine import geodesy

    step = max(int(_FINEST_STEP_S / max(float(np.median(np.diff(run.time_s))), 1e-9)), 1)
    chosen = np.arange(0, len(run.time_s), step)
    points = np.array([geodesy.geodetic_to_pcpf(math.radians(place.latitude_deg), math.radians(place.longitude_deg), 0.0,
                                                run.ellipsoid) for place in design.places]).reshape(-1, 3)
    flat = (run.ellipsoid.semi_major_axis_m / run.ellipsoid.semi_minor_axis_m) ** 2
    up = points * np.array([1.0, 1.0, flat])
    up /= np.linalg.norm(up, axis=1)[:, None]
    angles, colours = honeycomb(design)
    middles, speeds = directions(angles), np.zeros((len(chosen), len(points)))
    least = float(gain_dbi(design, design.spacing * design.beam_deg / math.sqrt(3.0)))  # at the corners of a beam's cell
    for start in range(0, len(chosen), _CHUNK):
        rows = chosen[start:start + _CHUNK]
        flight = np.einsum("nij,nj->ni", run.dcm[rows], run.flight_n[rows])
        axes = np.stack([np.cross(run.look[rows], flight), flight, run.look[rows]], axis=1)
        line = points[None, :, :] - run.spacecraft_m[rows][:, None, :]
        distance = np.linalg.norm(line, axis=-1)
        line /= distance[..., None]
        elevation = np.degrees(np.arcsin(np.clip(-np.einsum("nmi,mi->nm", line, up), -1.0, 1.0)))
        gain, others = levels_db(design, np.einsum("nki,nmi->nmk", axes, line), middles, colours)
        both = ratios_db(design, gain, others, distance, elevation)[2]
        linked = (elevation >= design.min_elevation_deg) & (gain >= least - 1e-9)
        speeds[start:start + len(rows)] = np.where(linked, speed_of(design, both), 0.0)
    return run.time_s[chosen], speeds
