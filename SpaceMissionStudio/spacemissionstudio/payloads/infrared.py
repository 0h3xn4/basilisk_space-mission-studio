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
"""A thermal infrared camera: the smallest temperature difference that it
sees, its sharpness, the smallest fire, and the power of its cooler.

* Signal of a detector that counts photons: ``pi A t QE / (4 N^2 + 1)`` times
  the photon radiance of a black body (Planck's law) over the band, from the
  scene through the optics and from the warm optics themselves. Its noise is
  the root of all electrons, with the dark current, the read noise and the
  converter. The noise-equivalent temperature difference (NEdT) is the noise
  over the derivative of the signal by the scene's temperature.
* Dark current of a HgCdTe detector without a given one: "Rule 07"
  (Tennant et al., *Journal of Electronic Materials* 37, 2008).
* An uncooled microbolometer: the NEdT of its datasheet, scaled from the
  datasheet's case to this one with the light that reaches it.
* Cooler: ``P = Q (T_hot - T_cold) / T_cold / efficiency``, a part of
  Carnot's limit (Radebaugh, NIST, 2020).

The model and its limits: ``docs/models/payload-infrared.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..constants import BOLTZMANN_CONSTANT_J_K, ELEMENTARY_CHARGE_C, PLANCK_CONSTANT_J_S, SPEED_OF_LIGHT_M_S
from .geometry import View
from .optical import diffraction_mtf, f_number, sinc

_FILL = 0.5  # [-] of the full well, where the app chooses the integration time
_FIRE_SIGMAS = 5.0  # [-] a fire counts as seen when its signal is so many times the noise and the background's variation
_HOTTEST_K = 5000.0  # [K] the saturation temperature is looked for up to here
_DATASHEET_BAND_UM = (8.0, 14.0)  # [um] and the temperature for which a datasheet gives a microbolometer's NEdT
_DATASHEET_K = 300.0


# -- light ----------------------------------------------------------------------------------------------------------

def _integral(values: np.ndarray, x: np.ndarray) -> float:
    return float(np.sum((values[1:] + values[:-1]) / 2.0 * np.diff(x)))


def photon_radiance(temperature_k: float, low_um: float, high_um: float) -> float:
    """[1/(s m^2 sr)] The photons of a black body between two wavelengths."""
    wave = np.linspace(low_um, high_um, 201) * 1e-6
    x = PLANCK_CONSTANT_J_S * SPEED_OF_LIGHT_M_S / (wave * BOLTZMANN_CONSTANT_J_K * temperature_k)
    return _integral(2.0 * SPEED_OF_LIGHT_M_S / wave ** 4 / np.expm1(np.minimum(x, 700.0)), wave)


def _slope(temperature_k: float, low_um: float, high_um: float, photons: bool) -> float:
    """The derivative of the radiance by the temperature: in photons as
    :func:`photon_radiance`, else in energy [W/(m^2 sr K)]."""
    wave = np.linspace(low_um, high_um, 201) * 1e-6
    energy = PLANCK_CONSTANT_J_S * SPEED_OF_LIGHT_M_S / wave
    x = np.minimum(energy / (BOLTZMANN_CONSTANT_J_K * temperature_k), 300.0)
    each = 2.0 * SPEED_OF_LIGHT_M_S / wave ** 4 * x * np.exp(x) / np.expm1(x) ** 2 / temperature_k
    return _integral(each if photons else each * energy, wave)


def rule_07_a_cm2(temperature_k: float, cutoff_um: float) -> float:
    """[A/cm^2] The dark current of a good HgCdTe detector (Tennant et al., 2008)."""
    scale, threshold = 0.200847413564122, 4.63513642316149  # [um]
    wave = cutoff_um
    if cutoff_um < threshold:
        wave = cutoff_um / (1.0 - (scale / cutoff_um - scale / threshold) ** 0.544071281108481)
    exponent = -1.16239134096245 * 1.24 * ELEMENTARY_CHARGE_C / (BOLTZMANN_CONSTANT_J_K * wave * temperature_k)
    return 8367.00001853855 * math.exp(exponent)


def dark_current_e_s(design) -> float:
    """[e-/s] Of a pixel: the design's, else that of Rule 07 with a cut-off at the end of the longest band."""
    if design.dark_current_e_s is not None:
        return design.dark_current_e_s
    cutoff = max(band.center_um + band.width_um / 2.0 for band in design.bands)
    return rule_07_a_cm2(design.detector_k, cutoff) * (design.pixel_pitch_um * 1e-4) ** 2 / ELEMENTARY_CHARGE_C


# -- one band -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class BandResult:
    """What one band gives in the design case."""

    name: str
    line_time_s: float  # [s] in which the ground moves by one pixel
    integration_s: float  # [s] of one read, or the time constant of a microbolometer
    full_well_part: float  # [-] filled by the scene, the optics and the dark current; NaN for a microbolometer
    nedt_k: float  # [K] of the scene's temperature, after the reads are averaged
    saturation_k: float  # [K] of a scene that fills the full well; NaN: over 5000 K, or a microbolometer
    fire_m2: float  # [m^2] the smallest fire
    motion_px: float  # [px] along the flight direction, while a read takes light
    mtf_along: float  # [-] at the Nyquist frequency, an upper limit
    q: float  # [-] wavelength times f-number over the pixel


def _edges_um(band) -> tuple[float, float]:
    return band.center_um - band.width_um / 2.0, band.center_um + band.width_um / 2.0


def _cone(design) -> float:
    """[sr] The solid angle of the light on a pixel, with its cosine."""
    return math.pi * (1.0 - design.obscuration ** 2) / (4.0 * f_number(design) ** 2 + 1.0)


@dataclass(frozen=True)
class _Photons:
    """The electrons for each second of a pixel of a cooled detector."""

    gain: float  # [m^2 sr] pixel, cone and quantum efficiency
    scene: float
    slope: float  # for each kelvin
    others: float  # the warm optics and the dark current


def _photons(design, band) -> _Photons:
    low, high = _edges_um(band)
    gain = (design.pixel_pitch_um * 1e-6) ** 2 * _cone(design) * band.quantum_efficiency
    own = gain * (1.0 - design.transmission) * photon_radiance(design.optics_k, low, high)
    return _Photons(gain * design.transmission, gain * design.transmission * photon_radiance(design.scene_k, low, high),
                    gain * design.transmission * _slope(design.scene_k, low, high, True), own + dark_current_e_s(design))


def _integration_s(design, rate_e_s: float, line_time_s: float) -> float:
    """The design's, else the time that fills half of the full well, but not longer than the line time."""
    if design.integration_ms is not None:
        return design.integration_ms * 1e-3
    half = _FILL * design.full_well_e / rate_e_s
    return min(half, line_time_s) if design.scan == "line" else half


def _saturation_k(design, band, photons: _Photons, integration_s: float) -> float:
    room = design.full_well_e / integration_s - photons.others
    low, high = 1.0, _HOTTEST_K
    edges = _edges_um(band)
    if photons.gain * photon_radiance(high, *edges) < room:
        return math.nan
    for _ in range(60):
        middle = (low + high) / 2.0
        low, high = (middle, high) if photons.gain * photon_radiance(middle, *edges) < room else (low, middle)
    return high


def _bolometer_nedt_k(design, band) -> float:
    """The datasheet's NEdT is for the light of a black body of 300 K from 8 to 14 um through its lens."""
    sheet = _slope(_DATASHEET_K, *_DATASHEET_BAND_UM, False) * math.pi / (4.0 * design.netd_f_number ** 2 + 1.0)
    here = _slope(design.scene_k, *_edges_um(band), False) * _cone(design) * design.transmission
    return design.netd_mk * 1e-3 * sheet / here


def _smallest_fire_m2(design, band, nedt_k: float, pixel_m2: float) -> float:
    """The part of the pixel that a fire must fill, so that its light is 5 times the noise and the variation of the
    background together. At most the whole pixel."""
    photons = design.detector == "photon"
    low, high = _edges_um(band)
    if photons:
        more = photon_radiance(design.fire_k, low, high) - photon_radiance(design.scene_k, low, high)
    else:
        steps = np.linspace(design.scene_k, design.fire_k, 101)
        more = _integral(np.array([_slope(float(step), low, high, False) for step in steps]), steps)
    needed = _FIRE_SIGMAS * math.hypot(nedt_k, design.background_k) * _slope(design.scene_k, low, high, photons)
    return min(1.0, needed / more) * pixel_m2


def band_result(design, band, view: View) -> BandResult:
    """``band`` (``schema.payloads.InfraredBandConfig``) of the camera ``design`` (``InfraredConfig``)."""
    pitch_m = design.pixel_pitch_um * 1e-6
    along = view.slant_range_m * pitch_m / (design.focal_length_mm * 1e-3)
    line_time = along / view.ground_speed_m_s
    wavelength_m = band.center_um * 1e-6
    still = diffraction_mtf(wavelength_m * f_number(design) / (2.0 * pitch_m), design.obscuration) * sinc(0.5)
    if design.detector == "photon":
        photons = _photons(design, band)
        rate = photons.scene + photons.others
        integration = _integration_s(design, rate, line_time)
        electrons = rate * integration
        step = design.full_well_e / 2.0 ** design.bits  # [e-] of the converter
        noise = math.sqrt(electrons + design.read_noise_e ** 2 + step ** 2 / 12.0)
        nedt = noise / (photons.slope * integration)
        filled, saturation = electrons / design.full_well_e, _saturation_k(design, band, photons, integration)
        blur = abs(sinc(integration / line_time / 2.0))
    else:
        integration, filled, saturation = design.time_constant_ms * 1e-3, math.nan, math.nan
        nedt = _bolometer_nedt_k(design, band)
        blur = 1.0 / math.hypot(1.0, math.pi * integration / line_time)  # it follows the light with a delay
    nedt /= math.sqrt(band.reads)
    pixel_m2 = along ** 2 / math.cos(math.radians(view.incidence_deg))
    return BandResult(band.name, line_time, integration, filled, nedt, saturation,
                      _smallest_fire_m2(design, band, nedt, pixel_m2), integration / line_time, still * blur,
                      wavelength_m * f_number(design) / pitch_m)


# -- the camera -----------------------------------------------------------------------------------------------------

def resolution_m(design, slant_range_m, incidence_deg, _ground_speed_m_s=None, _orbit_speed_m_s=None):
    """[m] What a pixel covers along and across the flight direction (numbers or arrays)."""
    along = slant_range_m * design.pixel_pitch_um * 1e-3 / design.focal_length_mm
    return along, along / np.cos(np.radians(incidence_deg))


def cooler_power_w(design) -> float:
    """[W] That the cooler draws all the time: 0 for a microbolometer, or a detector as warm as the radiator."""
    if design.detector != "photon" or design.detector_k >= design.reject_k:
        return 0.0
    return design.cold_load_w * (design.reject_k - design.detector_k) / design.detector_k / design.cooler_efficiency


def rate_bps(design, view: View) -> float:
    """[bit/s] Of a line scanner, after the compression."""
    along = view.slant_range_m * design.pixel_pitch_um * 1e-3 / design.focal_length_mm
    return len(design.bands) * design.pixels_across * design.bits * view.ground_speed_m_s / along / design.compression


def picture_bits(design) -> float:
    """[bit] Of one picture of a camera that takes frames, after the compression."""
    return len(design.bands) * design.pixels_across * design.pixels_along * design.bits / design.compression


def notes(design, bands: list[BandResult]) -> list[str]:
    """What the design should not do, in words."""
    found = []
    for band in bands:
        if band.full_well_part > 1.0:
            found.append(f"{band.name}: the light, the optics and the dark current fill {100.0 * band.full_well_part:.0f} % "
                         "of the full well. Use a shorter integration time or a colder detector.")
        if design.detector == "photon" and design.scan == "line" and band.integration_s > band.line_time_s * (1.0 + 1e-9):
            found.append(f"{band.name}: the integration time is longer than the line time "
                         f"({band.line_time_s * 1e3:.4g} ms), so lines would be lost.")
        elif band.motion_px > 1.0 + 1e-9:
            found.append(f"{band.name}: the image moves {band.motion_px:.3g} pixels while a pixel takes light.")
    return found
