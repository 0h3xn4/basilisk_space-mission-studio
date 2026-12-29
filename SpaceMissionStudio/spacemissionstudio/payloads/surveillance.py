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
"""A camera that watches other satellites and debris: which of them it can
see, by the sunlight that they reflect.

* The target is a sphere that reflects evenly (Lambert), as in
  ``analyses.brightness``. Its magnitude depends on its size, its distance
  and the angle between the Sun and the camera.
* Its light falls on a pixel until the image has moved on, or the exposure
  ends. The sky, the dark current and the read noise are there all the
  time.
* Along a run: a target counts when it is in sunlight, over the Earth's
  limb, away from the Sun, in the picture and bright enough.

The model and its limits: ``docs/models/payload-surveillance.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .. import constants
from ..analyses.brightness import SUN_MAGNITUDE
from ..constants import BOLTZMANN_CONSTANT_J_K, PLANCK_CONSTANT_J_S, SOLAR_FLUX_1AU_W_M2, SPEED_OF_LIGHT_M_S
from . import occultation
from .geometry import PayloadError

_SUN_K = 5772.0  # [K] the Sun's effective temperature (IAU 2015 Resolution B3)
_ARCSEC = math.pi / 648000.0  # [rad]
FINE_STEP_S = 1.0  # [s] between the times at which a run is looked at
_MOST_STEPS = 100_000  # [-] of them


def sunlight_photons(center_nm: float, width_nm: float) -> float:
    """[1/(m^2 s)] Of the Sun at 1 au, in the band: a black body with the Sun's temperature and its whole flux."""
    wavelength = np.linspace(center_nm - width_nm / 2.0, center_nm + width_nm / 2.0, 2001) * 1e-9
    middle, step = (wavelength[1:] + wavelength[:-1]) / 2.0, wavelength[1] - wavelength[0]
    heat = PLANCK_CONSTANT_J_S * SPEED_OF_LIGHT_M_S / (BOLTZMANN_CONSTANT_J_K * _SUN_K)  # [m]
    photons = 2.0 * SPEED_OF_LIGHT_M_S / middle ** 4 / np.expm1(heat / middle)  # [1/(m^2 s sr m)]
    whole = 2.0 * math.pi ** 4 / 15.0 * PLANCK_CONSTANT_J_S * SPEED_OF_LIGHT_M_S ** 2 / heat ** 4  # [W/(m^2 sr)]
    return SOLAR_FLUX_1AU_W_M2 / whole * float(np.sum(photons)) * step


def magnitude(diameter_m, albedo: float, range_m, phase_rad):
    """[mag] Of a sphere that reflects evenly, ``phase_rad`` at the sphere between the Sun and the camera."""
    shape = 2.0 / (3.0 * math.pi ** 2) * (np.sin(phase_rad) + (math.pi - phase_rad) * np.cos(phase_rad))
    ratio = albedo * math.pi * (diameter_m / 2.0) ** 2 * shape / range_m ** 2
    return SUN_MAGNITUDE - 2.5 * np.log10(np.maximum(ratio, 1e-60))


# -- the camera -----------------------------------------------------------------------------------------------------

def pixel_arcsec(design) -> float:
    return design.pixel_pitch_um * 1e-3 / design.focal_length_mm / _ARCSEC


def half_angle_deg(design, pixels: int) -> float:
    """[deg] From the look direction to the edge of the picture."""
    return math.degrees(math.atan(pixels * design.pixel_pitch_um * 1e-3 / 2.0 / design.focal_length_mm))


def electrons_per_s(design, at_magnitude):
    """[e-/s] Of something as bright as this, in all its pixels."""
    area = math.pi / 4.0 * (design.aperture_mm * 1e-3) ** 2 * (1.0 - design.obscuration ** 2)
    photons = sunlight_photons(design.center_nm, design.width_nm) * 10.0 ** (-0.4 * (at_magnitude - SUN_MAGNITUDE))
    return photons * area * design.transmission * design.quantum_efficiency


def background_e(design) -> float:
    """[e-^2] The noise of one pixel without a target, squared: the sky, the dark current, the read and the converter."""
    sky = electrons_per_s(design, design.sky_mag_arcsec2) * pixel_arcsec(design) ** 2
    step = design.full_well_e / 2.0 ** design.bits
    return (sky + design.dark_current_e_s) * design.exposure_s + design.read_noise_e ** 2 + step ** 2 / 12.0


def dwell_s(design, rate_arcsec_s):
    """[s] In which one pixel takes the light of a target that moves over the picture."""
    if design.tracking == "follow":
        return np.full(np.shape(rate_arcsec_s), design.exposure_s) if np.ndim(rate_arcsec_s) else design.exposure_s
    return np.minimum(design.exposure_s, pixel_arcsec(design) / np.maximum(rate_arcsec_s, 1e-9))


def signal_to_noise(design, at_magnitude, rate_arcsec_s):
    """[-] In the brightest pixel, with all the frames that are added."""
    signal = electrons_per_s(design, at_magnitude) * design.energy_part * dwell_s(design, rate_arcsec_s)
    return math.sqrt(design.frames) * signal / np.sqrt(signal + background_e(design))


def limiting_magnitude(design, rate_arcsec_s):
    """[mag] Of the faintest target that reaches the needed signal over noise."""
    least = design.snr / math.sqrt(design.frames)
    signal = (least ** 2 + math.sqrt(least ** 4 + 4.0 * least ** 2 * background_e(design))) / 2.0
    return -2.5 * np.log10(signal / (electrons_per_s(design, 0.0) * design.energy_part * dwell_s(design, rate_arcsec_s)))


@dataclass(frozen=True)
class SurveillanceResult:
    """What the camera gives for the target of its design case."""

    limit_mag: float
    target_mag: float
    signal_to_noise: float
    smallest_m: float  # the diameter of the smallest sphere, at the same distance and angles
    farthest_km: float  # at which it sees the target, at the same angles and motion
    dwell_s: float
    full_mag: float  # of a target that fills a pixel's full well
    direction_arcsec: float  # the error of a direction, one standard deviation
    rate_bps: float
    notes: tuple


def surveillance_result(design) -> SurveillanceResult:
    """The camera ``design`` (``schema.payloads.SurveillanceConfig``) and the target in it."""
    limit = float(limiting_magnitude(design, design.target_rate_arcsec_s))
    target = float(magnitude(design.target_size_m, design.target_albedo, design.target_range_km * 1e3,
                             math.radians(design.target_phase_deg)))
    reach = 10.0 ** ((limit - target) / 5.0)
    dwell = float(dwell_s(design, design.target_rate_arcsec_s))
    ratio = float(signal_to_noise(design, target, design.target_rate_arcsec_s))
    full = -2.5 * math.log10(design.full_well_e / (electrons_per_s(design, 0.0) * design.energy_part * dwell))
    notes = []
    if ratio < design.snr:
        notes.append(f"The target of the design case is too faint: {target:.1f} mag, and the camera sees {limit:.1f} mag.")
    if target < full:
        notes.append("The target of the design case fills the pixels: use a shorter exposure.")
    return SurveillanceResult(
        limit, target, ratio, design.target_size_m / reach, design.target_range_km * reach, dwell, full,
        pixel_arcsec(design) / math.sqrt(12.0),
        design.pixels_across * design.pixels_along * design.bits / design.frame_time_s / design.compression, tuple(notes))


# -- along a run ----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Watched:
    """One target along a run, at each time that the run was looked at."""

    name: str
    range_m: np.ndarray
    magnitude: np.ndarray  # NaN where it is dark, or behind or before the Earth
    reachable: np.ndarray  # bool: bright enough for a camera that points at it
    detected: np.ndarray  # bool: in the picture, and bright enough there


def _dot(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.einsum("ij,ij->i", a, b)


def _unit(vectors: np.ndarray) -> np.ndarray:
    return vectors / np.linalg.norm(vectors, axis=1)[:, None]


def fine_times(time_s: np.ndarray) -> np.ndarray:
    """[s] The times at which to look at a run: a target can cross the picture between two of its samples."""
    whole = float(time_s[-1] - time_s[0])
    return np.linspace(time_s[0], time_s[-1], int(min(max(whole / FINE_STEP_S, len(time_s) - 1), _MOST_STEPS)) + 1)


def between(time_s: np.ndarray, position: np.ndarray, velocity: np.ndarray, at_s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Position and velocity between the samples, by the cubic through both (Hermite)."""
    index = np.clip(np.searchsorted(time_s, at_s, side="right") - 1, 0, len(time_s) - 2)
    step = (time_s[index + 1] - time_s[index])[:, None]
    x = (at_s - time_s[index])[:, None] / step
    p0, p1, v0, v1 = position[index], position[index + 1], velocity[index] * step, velocity[index + 1] * step
    place = (1 + 2 * x) * (1 - x) ** 2 * p0 + x * (1 - x) ** 2 * v0 + x ** 2 * (3 - 2 * x) * p1 + x ** 2 * (x - 1) * v1
    speed = (6 * x * (x - 1) * (p0 - p1) + (1 - x) * (1 - 3 * x) * v0 + x * (3 * x - 2) * v1) / step
    return place, speed


def turned_axes(time_s: np.ndarray, axes: np.ndarray, at_s: np.ndarray) -> np.ndarray:
    """Unit vectors (n, 3) between the samples."""
    return _unit(np.column_stack([np.interp(at_s, time_s, axes[:, k]) for k in range(3)]))


def clear_of_glare(design, position: np.ndarray, direction: np.ndarray, sun: np.ndarray, radius_m: float) -> np.ndarray:
    """Whether the camera at ``position`` can look along ``direction``: over the Earth's limb, and away from the Sun."""
    limb = np.arcsin(np.clip(radius_m / np.linalg.norm(position, axis=1), 0.0, 1.0))
    down = np.arccos(np.clip(-_dot(_unit(position), direction), -1.0, 1.0))
    aside = np.arccos(np.clip(_dot(_unit(sun - position), direction), -1.0, 1.0))
    return (down - limb >= math.radians(design.min_limb_deg)) & (aside >= math.radians(design.min_sun_deg))


def in_sunlight(position: np.ndarray, sun: np.ndarray, radius_m: float) -> np.ndarray:
    """Whether a place is outside of the Earth's shadow, a cylinder."""
    toward = _unit(sun)
    along = _dot(position, toward)
    return (along > 0.0) | (np.linalg.norm(position - along[:, None] * toward, axis=1) > radius_m)


def orbit_of(target, t: np.ndarray, mu: float) -> tuple[np.ndarray, np.ndarray]:
    """[m], [m/s] The circular orbit of a ``schema.payloads.SpaceTargetConfig``, with the drift by J2."""
    axis = (constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM["earth"] + target.altitude_km) * 1e3
    rates = occultation.drift_rad_s(axis, target.inclination_deg, mu)

    def at(when):
        return occultation.circular_orbit(axis, target.inclination_deg, target.raan_deg, target.latitude_arg_deg, rates, when)

    return at(t), at(t + 0.5) - at(t - 0.5)


def watch(design, run, t: np.ndarray, target: tuple, size_m: float, name: str) -> Watched:
    """One target: ``target`` is its position and velocity at ``t`` and ``run`` those of the camera, with its axes and
    the Sun's place, at the same times (:class:`Camera`)."""
    line, moving = target[0] - run.position, target[1] - run.velocity
    distance = np.linalg.norm(line, axis=1)
    direction = line / distance[:, None]
    turn = (moving - _dot(moving, direction)[:, None] * direction) / distance[:, None]  # [rad/s] against the stars
    phase = np.arccos(np.clip(-_dot(direction, _unit(run.sun - target[0])), -1.0, 1.0))
    seen = in_sunlight(target[0], run.sun, run.radius_m) & clear_of_glare(design, run.position, direction, run.sun, run.radius_m)
    bright = np.where(seen, magnitude(size_m, design.target_albedo, distance, phase), np.nan)
    needed = design.snr
    ratio = signal_to_noise(design, np.nan_to_num(bright, nan=99.0), np.linalg.norm(turn, axis=1) / _ARCSEC)
    x, y, z = (_dot(direction, axis) for axis in (run.right, run.flight, run.look))
    inside = ((z > 0.0) & (np.abs(x) <= z * math.tan(math.radians(half_angle_deg(design, design.pixels_across))))
              & (np.abs(y) <= z * math.tan(math.radians(half_angle_deg(design, design.pixels_along)))))
    over = np.hypot(np.gradient(x, t), np.gradient(y, t)) / _ARCSEC  # [arcsec/s] in the picture, near its middle
    held = signal_to_noise(design, np.nan_to_num(bright, nan=99.0), over)
    detected = seen & inside & (held >= needed)
    return Watched(name, distance, bright, detected | (seen & (ratio >= needed)), detected)


@dataclass(frozen=True)
class Camera:
    """Where the camera is and looks, and where the Sun is: inertial, from the Earth's centre."""

    position: np.ndarray
    velocity: np.ndarray
    right: np.ndarray
    flight: np.ndarray
    look: np.ndarray
    sun: np.ndarray
    radius_m: float


def along_run(design, run) -> tuple[np.ndarray, Camera, list[Watched]]:
    """All targets along the run ``run`` (``over_run.RunView``): the other spacecraft in it, and those of the design."""
    if not math.isclose(run.mu, constants.EARTH_GM_M3_S2, rel_tol=1e-3):
        raise PayloadError("the targets of a surveillance camera are computed for orbits around the Earth only")
    if run.sun_n is None:
        raise PayloadError("the run did not record the Sun")
    t = fine_times(run.time_s)
    look_n = np.einsum("nji,nj->ni", run.dcm, run.look)
    look, flight = turned_axes(run.time_s, look_n, t), turned_axes(run.time_s, run.flight_n, t)
    right = _unit(np.cross(look, flight))
    sun = np.column_stack([np.interp(t, run.time_s, run.sun_n[:, k]) for k in range(3)])
    camera = Camera(*between(run.time_s, run.position_n, run.velocity_n, t), right, np.cross(right, look), look, sun, run.radius_m)
    found = [watch(design, camera, t, between(run.time_s, *track, t), design.target_size_m, name) for name, track in run.others().items()]
    found += [watch(design, camera, t, orbit_of(item, t, run.mu), item.size_m, item.name) for item in design.targets]
    return t, camera, found


def nearest(times: np.ndarray, at_s: np.ndarray) -> np.ndarray:
    """The index of the time in the even ``times`` that is nearest to each of ``at_s``."""
    return np.clip(np.rint((at_s - times[0]) / (times[1] - times[0])).astype(int), 0, len(times) - 1)


def spells(mask: np.ndarray) -> int:
    """[-] How many times in a row it is true."""
    return int(np.count_nonzero(np.diff(np.concatenate([[False], mask]).astype(int)) == 1))
