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
"""A camera for reflected sunlight: what one spectral band gives.

* Ground resolution: ``GSD = R p / f`` along the flight direction, and
  divided by the cosine of the incidence across it.
* Electrons of a pixel: ``S = L dl pi T (1 - eps^2) / (4 N^2 + 1) A t QE n
  l / (h c)`` with the radiance L at the camera, the band's width dl, the
  f-number N, the pixel's area A, the time t of one stage and n stages
  (Fiete and Tantalo, *Optical Engineering* 40(4), 2001; Schott,
  *Remote Sensing: The Image Chain Approach*, 2007).
* Noise: ``sqrt(S + D n t + r^2 + q^2 / 12)``, with the dark current D, the
  read noise r and the step q of the converter.
* Sharpness (MTF) at the Nyquist frequency of the pixels: the optics without
  aberrations (O'Neill 1956, with a central obstruction), the pixel's width,
  and the motion while the pixel takes light. It is an upper limit: focus,
  polish, stray light and vibration lower it.

The model and its limits: ``docs/models/payload-camera.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..constants import PLANCK_CONSTANT_J_S, SPEED_OF_LIGHT_M_S
from .geometry import View


def f_number(design) -> float:
    return design.focal_length_mm / design.aperture_mm


def half_angle_deg(design) -> float:
    """[deg] From the look direction to the end of a line of pixels."""
    return math.degrees(math.atan(design.pixels_across * design.pixel_pitch_um * 1e-3 / 2.0 / design.focal_length_mm))


def half_angle_along_deg(design) -> float:
    """[deg] The same along the flight direction: of a frame, else one pixel's."""
    pixels = design.pixels_along if design.scan == "frame" else 1
    return math.degrees(math.atan(pixels * design.pixel_pitch_um * 1e-3 / 2.0 / design.focal_length_mm))


def smallest_pitch_um(design) -> float:
    """[um] Of the band with the smallest pixels."""
    return min(band.pixel_pitch_um or design.pixel_pitch_um for band in design.bands)


def resolution_m(design, slant_range_m, incidence_deg, _ground_speed_m_s=None, _orbit_speed_m_s=None):
    """[m] What a pixel covers on the ground along and across the flight
    direction, for the band with the smallest pixels (numbers or arrays)."""
    along = slant_range_m * smallest_pitch_um(design) * 1e-3 / design.focal_length_mm
    return along, along / np.cos(np.radians(incidence_deg))


def diffraction_mtf(frequency: float, obscuration: float) -> float:
    """[-] The MTF of a perfect telescope at ``frequency``, a part of its
    cut-off ``1 / (wavelength N)``, with a central obstruction of the
    diameter ``obscuration`` (O'Neill, J. Opt. Soc. Am. 46(4), 1956)."""
    x, eps = float(frequency), float(obscuration)
    if x >= 1.0:
        return 0.0
    whole = 2.0 / math.pi * (math.acos(x) - x * math.sqrt(1.0 - x * x))
    if eps <= 0.0:
        return whole
    y = x / eps
    centre = 2.0 * eps ** 2 / math.pi * (math.acos(y) - y * math.sqrt(1.0 - y * y)) if y < 1.0 else 0.0
    if x <= (1.0 - eps) / 2.0:
        both = -2.0 * eps ** 2
    elif x < (1.0 + eps) / 2.0:
        phi = math.acos((1.0 + eps ** 2 - 4.0 * x * x) / (2.0 * eps))
        both = (2.0 * eps / math.pi * math.sin(phi) + (1.0 + eps ** 2) / math.pi * phi
                - 2.0 * (1.0 - eps ** 2) / math.pi * math.atan((1.0 + eps) / (1.0 - eps) * math.tan(phi / 2.0))
                - 2.0 * eps ** 2)
    else:
        both = 0.0
    return max(0.0, (whole + centre + both) / (1.0 - eps ** 2))


def _sinc(x: float) -> float:
    return math.sin(math.pi * x) / (math.pi * x) if abs(x) > 1e-12 else 1.0


@dataclass(frozen=True)
class BandResult:
    """What one band gives in the design case."""

    name: str
    gsd_along_m: float
    gsd_across_m: float
    line_time_s: float  # [s] in which the ground moves by one pixel
    integration_s: float  # [s] of one stage
    signal_e: float
    noise_e: float
    full_well_part: float  # [-] of the full well that the signal and the dark current fill
    motion_px: float  # [px] along the flight direction, while one stage takes light
    drift_px: float  # [px] by the rate error, while all stages take light
    mtf_along: float  # [-] at the Nyquist frequency, an upper limit
    mtf_across: float
    q: float  # [-] wavelength times f-number over the pixel: under 2, the pixels limit the resolution
    diffraction_m: float  # [m] on the ground, 1.22 wavelength R / D
    rate_bps: float  # [bit/s] after the compression, while the camera works

    @property
    def snr(self) -> float:
        return self.signal_e / self.noise_e

    @property
    def saturated(self) -> bool:
        return self.full_well_part > 1.0


def band_result(design, band, view: View) -> BandResult:
    """``band`` (``schema.payloads.OpticalBandConfig``) of the camera
    ``design`` (``OpticalConfig``) in the case ``view``."""
    pitch_m = (band.pixel_pitch_um or design.pixel_pitch_um) * 1e-6
    focal_m, aperture_m = design.focal_length_mm * 1e-3, design.aperture_mm * 1e-3
    number, wavelength_m, slant = f_number(design), band.center_nm * 1e-9, view.slant_range_m
    along = slant * pitch_m / focal_m
    line_time = along / view.ground_speed_m_s
    integration = design.integration_ms * 1e-3 if design.integration_ms is not None else line_time
    stages = band.tdi_stages
    irradiance = (band.radiance_w_m2_sr_um * band.width_nm * 1e-3 * math.pi * design.transmission
                  * (1.0 - design.obscuration ** 2) / (4.0 * number ** 2 + 1.0))  # [W/m^2] on the pixel
    signal = (irradiance * pitch_m ** 2 * integration * stages * band.quantum_efficiency
              * wavelength_m / (PLANCK_CONSTANT_J_S * SPEED_OF_LIGHT_M_S))
    dark = design.dark_current_e_s * integration * stages
    step = design.full_well_e / 2.0 ** design.bits  # [e-] of the converter
    noise = math.sqrt(signal + dark + design.read_noise_e ** 2 + step ** 2 / 12.0)
    motion = integration / line_time
    drift = math.radians(design.rate_error_deg_s) * (integration + (stages - 1) * line_time) * focal_m / pitch_m
    still = (diffraction_mtf(wavelength_m * number / (2.0 * pitch_m), design.obscuration) * _sinc(0.5)
             * abs(_sinc(drift / 2.0)))
    pixels = design.pixels_across * design.pixel_pitch_um * 1e-6 / pitch_m
    return BandResult(
        band.name, along, along / math.cos(math.radians(view.incidence_deg)), line_time, integration, signal, noise,
        (signal + dark) / design.full_well_e, motion, drift, still * abs(_sinc(motion / 2.0)), still,
        wavelength_m * number / pitch_m, 1.22 * wavelength_m * slant / aperture_m,
        pixels * design.bits / line_time / design.compression)


def picture_bits(design) -> float:
    """[bit] Of one picture of a camera that takes frames, after the compression."""
    camera = design.pixel_pitch_um
    pixels = sum(design.pixels_across * design.pixels_along * (camera / (band.pixel_pitch_um or camera)) ** 2
                 for band in design.bands)
    return pixels * design.bits / design.compression


def notes(design, bands: list[BandResult]) -> list[str]:
    """What the design should not do, in words."""
    found = []
    for band in bands:
        if band.saturated:
            found.append(f"{band.name}: the light fills {100.0 * band.full_well_part:.0f} % of the full well. "
                         "Use a shorter integration time or fewer stages.")
        if design.scan == "line" and band.integration_s > band.line_time_s * (1.0 + 1e-9):
            found.append(f"{band.name}: the integration time is longer than the line time "
                         f"({band.line_time_s * 1e3:.4g} ms), so lines would be lost.")
        elif band.motion_px > 1.0 + 1e-9:
            found.append(f"{band.name}: the image moves {band.motion_px:.3g} pixels while a pixel takes light.")
        if band.drift_px > 0.5:
            found.append(f"{band.name}: the rate error moves the image {band.drift_px:.3g} pixels while the "
                         "stages take light.")
    return found
