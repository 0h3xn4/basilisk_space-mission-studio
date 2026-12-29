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
"""The design case of a payload: what it gives when it looks down from one
altitude (``PayloadConfig.altitude_km``, or the mean altitude of its first
carrier's orbit) at one angle from straight down. For Scenario › Payloads,
the command ``payloads`` and a script. No run is needed.

A kind of payload gives a function to :data:`KINDS`, which returns its part of a :class:`DesignCase`.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from .. import constants
from . import optical
from .geometry import SECONDS_PER_DAY, PayloadError, View

__all__ = ["DesignCase", "PayloadError", "Table", "Value", "design_case", "half_angles_deg", "number_text", "view_of"]


@dataclass(frozen=True)
class Value:
    """One result: its name, its number and unit, and what it says."""

    label: str
    value: float
    unit: str
    help: str = ""


def number_text(value: float) -> str:
    """``value`` with four significant digits, without an exponent where it reads well."""
    short = float(f"{value:.4g}")
    return f"{short:.10g}" if short == 0.0 or 1e-4 <= abs(short) < 1e9 else f"{short:.3e}"


@dataclass(frozen=True)
class Table:
    """Numbers for each band or beam: ``heads`` are (label, unit, help)."""

    heads: list
    names: list
    rows: list  # list[list[float]], as heads


@dataclass
class Part:
    """What one kind of payload gives (:data:`KINDS`)."""

    values: list = field(default_factory=list)
    table: Table | None = None
    rate_bps: float = 0.0  # [bit/s] while it works, after its compression
    notes: list = field(default_factory=list)


@dataclass
class DesignCase:
    """The results of :func:`design_case`."""

    payload: str
    kind: str
    carrier: str
    view: View
    values: list  # list[Value]
    table: Table | None
    rate_bps: float
    mean_power_w: float
    notes: list = field(default_factory=list)

    def value(self, label: str) -> float:
        return next(value.value for value in self.values if value.label == label)


_BAND_HEADS = [
    ("Pixel along", "m", "What one pixel covers on the ground, along the flight direction."),
    ("Pixel across", "m", "The same across the flight direction: longer at a slant."),
    ("Line time", "ms", "In which the ground moves by one pixel."),
    ("SNR", "", "Signal-to-noise ratio for the radiance of the band."),
    ("Full well", "%", "The part of the pixel's capacity that the light fills."),
    ("MTF along", "", "Contrast at the Nyquist frequency, with the motion. An upper limit: the optics are perfect."),
    ("MTF across", "", "The same across the flight direction."),
    ("Q", "", "Wavelength times f-number over the pixel. Under 2, the pixels limit the resolution, not the optics."),
    ("Data rate", "Mbit/s", "While the camera works, after the compression."),
]


def _optical_part(payload, view: View) -> Part:
    design = payload.optical
    bands = [optical.band_result(design, band, view) for band in design.bands]
    values = [Value("F-number", optical.f_number(design), "", "Focal length over aperture."),
              Value("Field of view", 2.0 * optical.half_angle_deg(design), "deg", "Across the flight direction.")]
    if design.scan == "frame":
        along_m = 2.0 * view.slant_range_m * math.tan(math.radians(optical.half_angle_along_deg(design)))
        values += [Value("Length of a picture", along_m / 1e3, "km", "Along the flight direction."),
                   Value("Data of a picture", optical.picture_bits(design) / 1e9, "Gbit", "All bands, compressed."),
                   Value("Time between pictures", along_m / view.ground_speed_m_s, "s",
                         "For pictures that touch each other.")]
    rows = [[b.gsd_along_m, b.gsd_across_m, b.line_time_s * 1e3, b.snr, 100.0 * b.full_well_part, b.mtf_along,
             b.mtf_across, b.q, b.rate_bps / 1e6] for b in bands]
    return Part(values, Table(_BAND_HEADS, [b.name for b in bands], rows), sum(b.rate_bps for b in bands),
                optical.notes(design, bands))


@dataclass(frozen=True)
class Kind:
    """How a kind of payload is computed: ``part(payload, view)``, and
    ``half_angles_deg(design)``: across and along the flight direction."""

    part: Callable
    half_angles_deg: Callable
    #: ``resolution_m(design, slant range [m], incidence [deg])``: along and across the flight direction [m]
    resolution_m: Callable
    #: ``min_sun_elevation_deg(design)``: of the Sun at the place, for a payload that needs daylight; else None
    min_sun_elevation_deg: Callable = lambda _design: None
    #: ``detector(design)``: pixel pitch [um] and focal length [mm], for the planner; None: it takes no pictures
    detector: Callable | None = None


KINDS = {
    "optical": Kind(_optical_part, lambda d: (optical.half_angle_deg(d), optical.half_angle_along_deg(d)),
                    optical.resolution_m, lambda d: d.min_sun_elevation_deg,
                    lambda d: (optical.smallest_pitch_um(d), d.focal_length_mm)),
}


def half_angles_deg(payload) -> tuple[float, float]:
    """[deg] From the look direction to the edges, across and along the flight direction."""
    return KINDS[payload.kind].half_angles_deg(payload.design)


def view_of(scenario, payload) -> tuple[View, str]:
    """The design case's :class:`View`, and the carrier that its altitude
    is from ("" when the payload gives it)."""
    from ..engine.orbit_conversion import OrbitConversionError, central_body_mu, to_classical

    body = scenario.gravity.central_body
    radius_m = constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM[body] * 1e3
    carriers = payload.carriers(scenario)
    try:
        mu = central_body_mu(body)
        if payload.altitude_km is not None:
            return View(payload.altitude_km * 1e3, payload.off_nadir_deg, radius_m, mu), ""
        if not carriers:
            raise PayloadError("there is no spacecraft: give the altitude")
        axis_km = to_classical(carriers[0].orbit, body, scenario.epoch_utc).semi_major_axis_km
    except OrbitConversionError as exc:
        raise PayloadError(f"the altitude of the orbit is not known ({exc}): give the altitude") from exc
    altitude_m = axis_km * 1e3 - radius_m
    if altitude_m <= 0.0:
        raise PayloadError(f"the mean altitude of {carriers[0].name} is below the surface: give the altitude")
    return View(altitude_m, payload.off_nadir_deg, radius_m, mu), carriers[0].name


def design_case(scenario, name: str) -> DesignCase:
    """What the payload ``name`` of ``scenario`` gives in its design case.
    Raises :class:`PayloadError` with the reason when it gives nothing."""
    from ..schema import payloads as schema

    payload = next((item for item in schema.of(scenario) if item.name == name), None)
    if payload is None:
        raise PayloadError(f"the scenario has no payload {name!r}")
    view, carrier = view_of(scenario, payload)
    part = KINDS[payload.kind].part(payload, view)
    across, _along = half_angles_deg(payload)
    swath_m = view.swath_m(across)
    area_km2_s = swath_m * view.ground_speed_m_s / 1e6
    work_s = payload.duty_cycle * view.period_s  # [s] in an orbit
    mean_power = payload.duty_cycle * payload.power_w + (1.0 - payload.duty_cycle) * payload.standby_power_w
    scene_bits = part.rate_bps * swath_m / view.ground_speed_m_s
    values = [
        Value("Altitude", view.altitude_m / 1e3, "km", f"Above the equator's radius{f': the mean one of {carrier}' if carrier else ''}."),
        Value("Slant range", view.slant_range_m / 1e3, "km", "To the middle of what it sees."),
        Value("Incidence", view.incidence_deg, "deg", "Between the line of sight and the vertical at the place."),
        Value("Ground speed", view.ground_speed_m_s / 1e3, "km/s", "Of the place seen, without the body's rotation."),
        Value("Swath", swath_m / 1e3, "km", "The width of the strip on the ground."),
        *part.values,
        Value("Area rate", area_km2_s, "km²/s", "Swath times ground speed, while it works."),
        Value("Area in a day", area_km2_s * payload.duty_cycle * SECONDS_PER_DAY, "km²/day", "With the duty cycle."),
        Value("Data rate", part.rate_bps / 1e6, "Mbit/s", "While it works, after the compression."),
        Value("Data of a square scene", scene_bits / 1e9, "Gbit", "As long as the swath is wide."),
        Value("Data in an orbit", part.rate_bps * work_s / 1e9, "Gbit", "With the duty cycle."),
        Value("Data in a day", part.rate_bps * payload.duty_cycle * SECONDS_PER_DAY / 1e9, "Gbit", "With the duty cycle."),
        Value("Mean power", mean_power, "W", "Over an orbit, with the duty cycle and the standby power."),
        Value("Energy in an orbit", mean_power * view.period_s / 3600.0, "Wh", ""),
    ]
    notes = list(part.notes)
    if view.past_horizon(across):
        notes.append("A part of what it sees is past the horizon.")
    return DesignCase(payload.name, payload.kind, carrier, view, values, part.table, part.rate_bps, mean_power, notes)
