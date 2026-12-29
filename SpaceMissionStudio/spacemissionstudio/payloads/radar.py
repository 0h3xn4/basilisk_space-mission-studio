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
"""A radar that makes images (SAR): resolution, noise, ambiguities and data
of one beam that looks to the side.

* Ground resolution: ``0.886 b c / (2 B sin(theta))`` across the flight and
  ``0.886 b v_g / B_d`` along it, with the chirp's bandwidth B, the Doppler
  bandwidth B_d that is processed and the broadening b of the weighting. In
  the spotlight mode the beam turns with the scene, so a place is seen
  longer (:func:`spotlight`).
* Noise-equivalent backscatter: ``256 pi^3 R^3 v sin(theta) k T F L B /
  (P G^2 lambda^3 c)`` with the mean transmitted power P (Villano, *Staggered
  Synthetic Aperture Radar*, 2016, section 2.3.3, and Curlander and
  McDonough, *Synthetic Aperture Radar: Systems and Signal Processing*, 1991).
* Ambiguities: the power of the two-way antenna pattern where the pulse
  repetition folds other places into the image, over that of the image
  (the same, sections 2.3.4 and 2.3.5), for the same backscatter everywhere.

The model and its limits: ``docs/models/payload-radar.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from .. import constants
from .geometry import PayloadError, View

_HALF_POWER = 0.886  # [-] the 3 dB width of a sinc² pattern in units of wavelength over length
_LOWEST_PRF = 1.1  # [-] of the Doppler bandwidth, where the app chooses the pulse repetition
_HIGHEST_PRF = 2.5  # [-] the same
_FOLDS = 20  # [-] ambiguities on each side that are added up


def wavelength_m(design) -> float:
    return constants.SPEED_OF_LIGHT_M_S / (design.frequency_ghz * 1e9)


def half_elevation_deg(design) -> float:
    """[deg] From the look direction to the edge of the beam (3 dB) across the flight direction."""
    return math.degrees(_HALF_POWER * wavelength_m(design) / design.antenna_height_m / 2.0)


def half_azimuth_deg(design) -> float:
    """[deg] The same along the flight direction."""
    return math.degrees(_HALF_POWER * wavelength_m(design) / design.antenna_length_m / 2.0)


def gain(design) -> float:
    """[-] Of the antenna, one way, in the middle of the beam."""
    return (4.0 * math.pi * design.antenna_length_m * design.antenna_height_m * design.antenna_efficiency
            / wavelength_m(design) ** 2)


def mean_power_w(design) -> float:
    """[W] Radiated while the radar works."""
    return design.peak_power_w * design.pulse_duty


def _pattern(length_m: float, wavelength: float, angle_rad) -> np.ndarray:
    """[-] The two-way power pattern of a uniform aperture, 1 in the middle."""
    return np.sinc(length_m / wavelength * np.sin(angle_rad)) ** 4


@lru_cache(maxsize=64)
def broadening(weighting: float) -> float:
    """[-] How much wider the image of a point is with the generalized Hamming
    window ``weighting + (1 - weighting) cos``: 1 without one (1.0)."""
    x = np.linspace(0.0, 2.0, 20001)  # [-] in resolution cells of no window
    response = weighting * np.sinc(x) + (1.0 - weighting) / 2.0 * (np.sinc(x - 1.0) + np.sinc(x + 1.0))
    below = int(np.argmax(np.abs(response / response[0]) < math.sqrt(0.5)))
    return float(2.0 * x[below] / _HALF_POWER)


def doppler_hz(design, orbit_speed_m_s):
    """[Hz] The Doppler bandwidth that is processed (strip): the antenna's own beam where none is given."""
    if design.processed_doppler_hz is not None:
        return design.processed_doppler_hz
    return 2.0 * _HALF_POWER * orbit_speed_m_s / design.antenna_length_m


@dataclass(frozen=True)
class Spotlight:
    """The spotlight mode: what turning the beam gives."""

    factor: float  # [-] how much finer the resolution along the flight is than in a strip
    time_s: float  # [s] that one scene takes


def spotlight(design, slant_range_m, ground_speed_m_s) -> Spotlight:
    """The beam turns back by ``steering_deg`` on each side of the middle while the spacecraft flies past. Its footprint
    then moves slower over the ground, from ``v`` to ``v (W + b) / (W + b + S R)``, with the length W of the scene,
    the footprint b, the whole turn S and the slant range R. A place stays in the beam as much longer."""
    footprint = 2.0 * math.radians(half_azimuth_deg(design)) * slant_range_m
    length = design.scene_length_km * 1e3 + footprint
    turned = 2.0 * math.radians(design.steering_deg) * slant_range_m
    factor = (length + turned) / length
    return Spotlight(factor, length * factor / ground_speed_m_s)


def area_part(design, slant_range_m):
    """[-] The part of the strip under the flight that is in an image: 1 for a strip. Between two spotlight scenes the
    beam turns forward again."""
    if design.mode != "spotlight":
        return 1.0
    scene = design.scene_length_km * 1e3
    return scene / (scene + 2.0 * (math.radians(half_azimuth_deg(design)) + math.radians(design.steering_deg)) * slant_range_m)


def resolution_m(design, slant_range_m, incidence_deg, ground_speed_m_s, orbit_speed_m_s):
    """[m] Along and across the flight direction on the ground (numbers or arrays)."""
    wide = _HALF_POWER * broadening(design.weighting)
    along = wide * ground_speed_m_s / doppler_hz(design, orbit_speed_m_s)
    if design.mode == "spotlight":
        along = along / spotlight(design, slant_range_m, ground_speed_m_s).factor
    slant = wide * constants.SPEED_OF_LIGHT_M_S / (2.0 * design.bandwidth_mhz * 1e6)
    with np.errstate(divide="ignore"):
        return along, slant / np.sin(np.radians(incidence_deg))


def _at(view: View, off_nadir_deg: float) -> View:
    return View(view.altitude_m, off_nadir_deg, view.radius_m, view.mu_m3_s2)


def edges(design, view: View) -> tuple[View, View]:
    """The near and the far edge of the beam. A radar cannot look straight down: both sides would fall together."""
    side, half = abs(view.off_nadir_deg), half_elevation_deg(design)
    if side <= half:
        raise PayloadError(f"a radar looks to the side: its beam reaches {half:.3g} deg from its middle, so the angle off "
                           "nadir must be larger")
    if side + half >= view.horizon_deg:
        raise PayloadError(f"the beam reaches the horizon, which is {view.horizon_deg:.2f} deg off nadir")
    return _at(view, side - half), _at(view, side + half)


def nesz_db(design, place: View, orbit_speed_m_s: float, off_middle_deg: float) -> float:
    """[dB] The backscatter that gives as much signal as noise at ``place``, ``off_middle_deg`` from the beam's middle."""
    pattern = float(_pattern(design.antenna_height_m, wavelength_m(design), math.radians(off_middle_deg)))
    losses = 10.0 ** ((design.noise_figure_db + design.losses_db) / 10.0)
    noise = (256.0 * math.pi ** 3 * place.slant_range_m ** 3 * orbit_speed_m_s * math.sin(math.radians(place.incidence_deg))
             * constants.BOLTZMANN_CONSTANT_J_K * design.temperature_k * losses * design.bandwidth_mhz * 1e6)
    signal = (mean_power_w(design) * gain(design) ** 2 * pattern * wavelength_m(design) ** 3 * constants.SPEED_OF_LIGHT_M_S)
    return 10.0 * math.log10(noise / signal)


def azimuth_ambiguity_db(design, prf_hz: float, orbit_speed_m_s: float) -> float:
    """[dB] The power that the pulse repetition folds into the processed Doppler band, over that of the band."""
    half = doppler_hz(design, orbit_speed_m_s) / 2.0
    f = np.linspace(-half, half, 401)
    wavelength = wavelength_m(design)

    def power(shift_hz: float) -> float:
        return float(np.sum(_pattern(design.antenna_length_m, wavelength,
                                     np.clip(wavelength * (f + shift_hz) / (2.0 * orbit_speed_m_s), -1.0, 1.0))))

    folded = sum(power(sign * m * prf_hz) for m in range(1, _FOLDS + 1) for sign in (-1.0, 1.0))
    return 10.0 * math.log10(folded / power(0.0))


def range_ambiguity_db(design, view: View, prf_hz: float) -> float:
    """[dB] The echoes of earlier and later pulses from other distances on the same side, over the echo from the beam's
    middle, for the same backscatter everywhere."""
    side = math.radians(abs(view.off_nadir_deg))
    orbit, step = view.radius_m + view.altitude_m, constants.SPEED_OF_LIGHT_M_S / (2.0 * prf_hz)
    horizon = math.sqrt(orbit ** 2 - view.radius_m ** 2)
    folds = np.arange(-math.floor((view.slant_range_m - view.altitude_m) / step),
                      math.floor((horizon - view.slant_range_m) / step) + 1)
    slant = view.slant_range_m + folds[folds != 0] * step
    if not len(slant):
        return -math.inf
    nadir = np.arccos(np.clip((orbit ** 2 + slant ** 2 - view.radius_m ** 2) / (2.0 * orbit * slant), -1.0, 1.0))
    incidence = np.arcsin(np.clip(orbit / view.radius_m * np.sin(nadir), -1.0, 1.0))
    strength = _pattern(design.antenna_height_m, wavelength_m(design), nadir - side) / (slant ** 3 * np.sin(incidence))
    own = 1.0 / (view.slant_range_m ** 3 * math.sin(math.radians(view.incidence_deg)))
    return 10.0 * math.log10(max(float(np.sum(strength)) / own, 1e-30))


def _clear(prf_hz, near_s: float, far_s: float, nadir_s: float, duty: float):
    """Whether the echoes from ``near_s`` to ``far_s`` [s] arrive between two pulses, and apart from the strong echo
    from straight below at ``nadir_s`` (numbers or arrays of the pulse repetition)."""
    pulse = duty / prf_hz
    start = np.mod(near_s, 1.0 / prf_hz)
    end = start + (far_s - near_s) + pulse
    below = np.mod(nadir_s, 1.0 / prf_hz)
    apart = np.ones(np.shape(prf_hz), dtype=bool)
    for turn in (-1, 0, 1):
        first = below + turn / prf_hz
        apart &= (first + 2.0 * pulse <= start) | (first >= end)
    return (start >= pulse) & (end <= 1.0 / prf_hz) & apart


def choose_prf_hz(design, view: View, near: View, far: View, orbit_speed_m_s: float) -> tuple[float, bool]:
    """``(pulse repetition, whether the echoes are clear)``: the design's, else the lowest from 1.1 times the antenna's
    Doppler bandwidth with clear echoes, else that lowest."""
    delays = [2.0 * r / constants.SPEED_OF_LIGHT_M_S for r in (near.slant_range_m, far.slant_range_m, view.altitude_m)]
    if design.prf_hz is not None:
        return design.prf_hz, bool(_clear(design.prf_hz, *delays, design.pulse_duty))
    band = max(doppler_hz(design, orbit_speed_m_s), 2.0 * _HALF_POWER * orbit_speed_m_s / design.antenna_length_m)
    prf = np.arange(_LOWEST_PRF * band, _HIGHEST_PRF * band, max(1.0, band / 2000.0))
    good = _clear(prf, *delays, design.pulse_duty)
    return (float(prf[int(np.argmax(good))]), True) if good.any() else (float(prf[0]), False)


@dataclass(frozen=True)
class RadarResult:
    """What a radar gives in the design case."""

    along_m: float
    across_near_m: float
    across_far_m: float
    prf_hz: float
    clear: bool  # the echoes arrive between two pulses
    nesz_middle_db: float
    nesz_worst_db: float  # at the edges of the beam
    azimuth_ambiguity_db: float
    range_ambiguity_db: float
    rate_bps: float  # while it takes data, after the compression
    scene_s: float  # [s] that a scene takes in the spotlight mode, else 0
    notes: tuple


def rate_bps(design, prf_hz: float, near: View, far: View) -> float:
    """[bit/s] Of the echoes of the beam: two numbers for each sample, for each channel, after the compression."""
    window = 2.0 * (far.slant_range_m - near.slant_range_m) / constants.SPEED_OF_LIGHT_M_S + design.pulse_duty / prf_hz
    samples = window * design.oversampling * design.bandwidth_mhz * 1e6
    return 2.0 * design.bits * samples * prf_hz * design.channels / design.compression


def radar_result(design, view: View) -> RadarResult:
    """The radar ``design`` (``schema.payloads.RadarConfig``) in the case ``view``."""
    near, far = edges(design, view)
    speed = (view.radius_m + view.altitude_m) * 2.0 * math.pi / view.period_s  # [m/s] in the orbit
    prf, clear = choose_prf_hz(design, view, near, far, speed)
    along, across_near = resolution_m(design, view.slant_range_m, near.incidence_deg, view.ground_speed_m_s, speed)
    across_far = resolution_m(design, view.slant_range_m, far.incidence_deg, view.ground_speed_m_s, speed)[1]
    half = half_elevation_deg(design)
    doppler = doppler_hz(design, speed)
    notes = []
    if not clear:
        notes.append("The echoes of the strip arrive while the radar sends, or with the echo from straight below. Change "
                     "the pulse repetition, the angle off nadir or the height of the antenna.")
    if prf < doppler:
        notes.append(f"The pulse repetition is less than the processed Doppler bandwidth of {doppler:.4g} Hz, so the "
                     "image folds onto itself.")
    least = 2.0 * _HALF_POWER * speed / design.antenna_length_m
    if design.processed_doppler_hz is not None and design.processed_doppler_hz > 1.05 * least:
        notes.append(f"The processed Doppler bandwidth is wider than the antenna's beam of {least:.4g} Hz.")
    return RadarResult(
        float(along), float(across_near), float(across_far), prf, clear, nesz_db(design, view, speed, 0.0),
        max(nesz_db(design, place, speed, half) for place in (near, far)), azimuth_ambiguity_db(design, prf, speed),
        range_ambiguity_db(design, view, prf), rate_bps(design, prf, near, far),
        spotlight(design, view.slant_range_m, view.ground_speed_m_s).time_s if design.mode == "spotlight" else 0.0,
        tuple(notes))
