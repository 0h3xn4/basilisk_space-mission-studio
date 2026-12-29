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
"""An altimeter: the height of the sea, the ice or the ground below the
spacecraft, with radar or laser pulses.

* Radar: the echo of a rough sea comes from a disc that the pulse and the
  waves make (the pulse-limited footprint). The steeper its leading edge,
  the more precise the height.
* Laser: the photons that come back from a small spot, and the time that
  each of them can be off.
* The ground track: with the drift of the orbit's plane, the tracks repeat
  after a number of orbits. Their distance at the equator follows from it.

The model and its limits: ``docs/models/payload-altimeter.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .. import constants
from ..constants import BOLTZMANN_CONSTANT_J_K, PLANCK_CONSTANT_J_S, SPEED_OF_LIGHT_M_S
from .geometry import PayloadError, View

_NOISE_K = 290.0  # [K] of the receiver's noise figure
_FWHM = 2.0 * math.sqrt(2.0 * math.log(2.0))  # [-] the full width at half maximum of a Gaussian over its sigma
_ARCSEC = math.pi / 648000.0  # [rad]


# -- radar ----------------------------------------------------------------------------------------------------------

def beam_deg(design) -> float:
    """[deg] The radar antenna's half-power beam, 70 deg times the wavelength over its diameter."""
    return 70.0 * SPEED_OF_LIGHT_M_S / (design.frequency_ghz * 1e9) / design.antenna_diameter_m


def half_angle_deg(design) -> float:
    """[deg] From the middle to the edge of the beam."""
    return beam_deg(design) / 2.0 if design.sensor == "radar" else math.degrees(design.divergence_urad * 1e-6 / 2.0)


def edge_s(design) -> float:
    """[s] How long the echo's leading edge takes: the compressed pulse, stretched by the waves."""
    waves = _FWHM * design.wave_height_m / 4.0 * 2.0 / SPEED_OF_LIGHT_M_S  # the sea's heights have a sigma of a quarter
    return math.hypot(1.0 / (design.bandwidth_mhz * 1e6), waves)


def footprint_m(design, altitude_m: float, radius_m: float) -> float:
    """[m] The diameter of what makes the height: the radar's pulse-limited disc (or its beam, when that is
    smaller), or the laser's spot."""
    if design.sensor == "laser":
        return altitude_m * design.divergence_urad * 1e-6
    pulse = 2.0 * math.sqrt(SPEED_OF_LIGHT_M_S * edge_s(design) * altitude_m / (1.0 + altitude_m / radius_m))
    return min(pulse, altitude_m * math.radians(beam_deg(design)))


def pointing_loss_db(design, off_nadir_deg: float) -> float:
    """[dB] Of the radar's echo from straight below, both ways through a Gaussian beam."""
    return 24.0 * (off_nadir_deg / beam_deg(design)) ** 2


def signal_to_noise_db(design, altitude_m: float, radius_m: float, off_nadir_deg: float) -> float:
    """[dB] Of one compressed radar pulse, at the echo's peak."""
    wavelength = SPEED_OF_LIGHT_M_S / (design.frequency_ghz * 1e9)
    gain = design.antenna_efficiency * (math.pi * design.antenna_diameter_m / wavelength) ** 2
    disc = math.pi * SPEED_OF_LIGHT_M_S * altitude_m / (design.bandwidth_mhz * 1e6) / (1.0 + altitude_m / radius_m)
    losses = design.losses_db + design.noise_figure_db + pointing_loss_db(design, off_nadir_deg)
    ratio = (design.peak_power_w * design.pulse_us * 1e-6 * (gain * wavelength) ** 2 * 10.0 ** (design.backscatter_db / 10.0)
             * disc / ((4.0 * math.pi) ** 3 * altitude_m ** 4 * BOLTZMANN_CONSTANT_J_K * _NOISE_K))
    return 10.0 * math.log10(ratio) - losses


# -- laser ----------------------------------------------------------------------------------------------------------

def photons(design, slant_range_m: float) -> float:
    """[-] That are counted from one pulse: the ground scatters evenly into all directions (Lambert)."""
    sent = design.pulse_energy_uj * 1e-6 * design.wavelength_nm * 1e-9 / (PLANCK_CONSTANT_J_S * SPEED_OF_LIGHT_M_S)
    caught = math.pi / 4.0 * design.telescope_m ** 2 / (math.pi * slant_range_m ** 2)
    return sent * design.reflectance * caught * design.air_transmission ** 2 * design.optics_efficiency * design.detector_efficiency


def photon_m(design, slant_range_m: float) -> float:
    """[m] One standard deviation of the height that one photon gives: the clock, the pulse, and a slope in the spot."""
    pulse = design.pulse_ns * 1e-9 / _FWHM
    spot = slant_range_m * design.divergence_urad * 1e-6 / 4.0  # the spot is 4 sigma wide (1/e^2 of the power)
    slope = 2.0 * spot * math.tan(math.radians(design.slope_deg)) / SPEED_OF_LIGHT_M_S
    return SPEED_OF_LIGHT_M_S / 2.0 * math.sqrt((design.timing_ps * 1e-12) ** 2 + pulse ** 2 + slope ** 2)


# -- the ground track -----------------------------------------------------------------------------------------------

def orbits_per_turn(axis_m: float, inclination_deg: float) -> float:
    """[-] The orbits, from node to node, in one turn of the Earth under the orbit's plane."""
    from ..engine.orbit_finder import secular_rates

    anomaly, perigee, node = secular_rates(axis_m / 1e3, 0.0, math.radians(inclination_deg), 0.0)
    return (anomaly + perigee) / (constants.EARTH_ROTATION_RAD_S - node)


@dataclass(frozen=True)
class Repeat:
    """The ground track that repeats after ``turns`` turns of the Earth under the orbit's plane."""

    orbits: int
    turns: int
    days: float
    spacing_km: float  # between neighbouring tracks of one direction, at the equator
    change_km: float  # of the mean altitude, for an exact repeat


def repeat(axis_m: float, inclination_deg: float, turns: int) -> Repeat:
    """The nearest repeat of the orbit with the mean semi-major axis ``axis_m`` after ``turns``."""
    if not 0.0 < inclination_deg < 180.0:
        raise PayloadError("the orbit is in the equator: its ground track has no spacing")
    orbits = max(round(orbits_per_turn(axis_m, inclination_deg) * turns), 1)
    exact = axis_m
    for _ in range(20):
        found = orbits_per_turn(exact, inclination_deg)
        step = exact * 2.0 / 3.0 * (found * turns / orbits - 1.0)  # the orbits go with the axis to the power of -3/2
        exact += step
        if abs(step) < 1e-3:
            break
    from ..engine.orbit_finder import secular_rates

    node = secular_rates(exact / 1e3, 0.0, math.radians(inclination_deg), 0.0)[2]
    days = turns * 2.0 * math.pi / (constants.EARTH_ROTATION_RAD_S - node) / 86400.0
    around = 2.0 * math.pi * constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM["earth"]
    return Repeat(orbits, turns, days, around / (orbits // math.gcd(orbits, turns)), (exact - axis_m) / 1e3)


# -- the design case ------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class AltimeterResult:
    """What an altimeter gives in the design case."""

    footprint_m: float
    precision_m: float  # of one height, from the noise
    place_m: float  # that the pointing error moves the spot
    pointing_m: float  # the error of the height from it, on the slope
    height_m: float  # all errors together
    spacing_m: float  # between two heights along the track
    repeat: Repeat
    notes: tuple


def altimeter_result(design, view: View) -> AltimeterResult:
    """The altimeter ``design`` (``schema.payloads.AltimeterConfig``) in the case ``view``."""
    if not math.isclose(view.mu_m3_s2, constants.EARTH_GM_M3_S2, rel_tol=1e-3):
        raise PayloadError("the ground track of an altimeter is computed for the Earth only")
    averaged = max(design.prf_hz / design.output_hz, 1.0)
    pointing = design.pointing_arcsec * _ARCSEC
    notes = []
    if design.sensor == "radar":
        ratio = 10.0 ** (signal_to_noise_db(design, view.altitude_m, view.radius_m, view.off_nadir_deg) / 10.0)
        precision = SPEED_OF_LIGHT_M_S / 2.0 * edge_s(design) * (1.0 + 1.0 / ratio) / math.sqrt(averaged)
        place = pointing_m = 0.0  # the first echo comes from the nearest place, wherever in the beam it is
        if view.off_nadir_deg > beam_deg(design) / 2.0:
            notes.append(f"The place below is outside the beam of {beam_deg(design):.2f} deg: a radar altimeter must look down.")
        if ratio < 1.0:
            notes.append("One echo is weaker than the noise.")
    else:
        count = photons(design, view.slant_range_m)
        precision = photon_m(design, view.slant_range_m) / math.sqrt(max(count * averaged, 1e-9))
        place = view.slant_range_m * pointing / math.cos(math.radians(view.incidence_deg))
        pointing_m = place * abs(math.tan(math.radians(design.slope_deg)) + math.tan(math.radians(view.incidence_deg)))
        if count * averaged < 3.0:
            notes.append("Fewer than 3 photons make one height. Give fewer heights in a second, or a stronger laser.")
    whole = math.sqrt(precision ** 2 + pointing_m ** 2 + (design.orbit_error_cm / 100.0) ** 2
                      + (design.other_error_cm / 100.0) ** 2)
    axis = view.mean_axis_m or view.radius_m + view.altitude_m
    return AltimeterResult(
        footprint_m(design, view.altitude_m if design.sensor == "radar" else view.slant_range_m, view.radius_m), precision,
        place, pointing_m, whole, view.ground_speed_m_s / design.output_hz, repeat(axis, view.inclination_deg, design.repeat_turns),
        tuple(notes))


# -- along a run ----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Crossing:
    """Where the ground track crosses a latitude."""

    time_s: float
    latitude_deg: float
    longitude_deg: float
    north: bool


def crossings(time_s: np.ndarray, latitude_deg: np.ndarray, longitude_deg: np.ndarray, at_deg: float) -> list[Crossing]:
    """Every time the track goes over the latitude ``at_deg``."""
    value = latitude_deg - at_deg
    found = []
    for index in np.flatnonzero((value[:-1] < 0.0) != (value[1:] < 0.0)):
        part = value[index] / (value[index] - value[index + 1])
        step = (longitude_deg[index + 1] - longitude_deg[index] + 180.0) % 360.0 - 180.0
        found.append(Crossing(float(time_s[index] + part * (time_s[index + 1] - time_s[index])), at_deg,
                              float((longitude_deg[index] + part * step + 180.0) % 360.0 - 180.0), bool(value[index] < 0.0)))
    return found


def gaps_km(found: list[Crossing], radius_km: float) -> tuple[float, float]:
    """[km] The mean and the widest distance between neighbouring crossings of one latitude, once around the Earth."""
    if not found:
        return math.nan, math.nan
    longitudes = np.sort([item.longitude_deg for item in found])
    gaps = np.diff(np.append(longitudes, longitudes[0] + 360.0))
    along = math.radians(1.0) * radius_km * math.cos(math.radians(found[0].latitude_deg))
    return float(gaps.mean()) * along, float(gaps.max()) * along
