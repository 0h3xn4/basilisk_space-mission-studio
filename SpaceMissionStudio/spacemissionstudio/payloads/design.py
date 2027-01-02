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

import numpy as np

from .. import constants
from . import altimeter, broadband, infrared, occultation, optical, radar, receiver, surveillance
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
    if math.isnan(value):  # an uncooled detector has no full well
        return "-"
    short = float(f"{value:.4g}")
    return f"{short:.10g}" if short == 0.0 or 1e-4 <= abs(short) < 1e9 else f"{short:.3e}"


@dataclass(frozen=True)
class Table:
    """Numbers for each band, beam or region: ``heads`` are (label, unit, help)."""

    heads: list
    names: list
    rows: list  # list[list[float]], as heads
    of: str = "Band"  # what a row is


@dataclass
class Pattern:
    """What a payload has on the ground in its design case: outlines, in groups that have a colour each."""

    title: str
    outlines_km: list  # (n, 2) arrays: to the right and along the flight, from the point below the spacecraft
    group: list  # the index of the outline's group
    groups: list  # their names


@dataclass
class Places:
    """Places on the ground for a map, in groups that have a colour each."""

    title: str
    latitude_deg: list
    longitude_deg: list
    group: list  # the index of the place's group
    groups: list  # their names
    track_deg: object | None = None  # (n, 2) latitude and longitude of a line on the map


@dataclass
class Part:
    """What one kind of payload gives (:data:`KINDS`)."""

    values: list = field(default_factory=list)
    table: Table | None = None
    rate_bps: float = 0.0  # [bit/s] while it works, after its compression
    notes: list = field(default_factory=list)
    radiated_w: float = 0.0  # [W] that leaves through its antenna while it works, so it is no heat
    pattern: Pattern | None = None


@dataclass
class AlongRun:
    """What a kind adds along a run (:mod:`.over_run`)."""

    channels: list = field(default_factory=list)  # (label, unit, value at each time)
    values: list = field(default_factory=list)  # list[Value]
    table: Table | None = None
    usable: object | None = None  # at each time, whether it can work; None: when it sees the ground with its whole width
    rate_bps: float | None = None  # [bit/s] the mean while it works; None: that of the design case
    notes: list = field(default_factory=list)
    places: Places | None = None  # for the map
    listing: tuple | None = None  # (heads, rows) of its CSV file, for a kind that has events; None: the channels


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
    mean_heat_w: float = 0.0  # [W] the mean power without what it radiates
    pattern: Pattern | None = None  # to draw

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


def _camera_values(design, view: View, picture_bits: float) -> list[Value]:
    """What a camera of each kind has: its optics, and the pictures of one that takes frames."""
    values = [Value("F-number", optical.f_number(design), "", "Focal length over aperture."),
              Value("Field of view", 2.0 * optical.half_angle_deg(design), "deg", "Across the flight direction.")]
    if design.scan == "frame":
        along_m = 2.0 * view.slant_range_m * math.tan(math.radians(optical.half_angle_along_deg(design)))
        values += [Value("Length of a picture", along_m / 1e3, "km", "Along the flight direction."),
                   Value("Data of a picture", picture_bits / 1e9, "Gbit", "All bands, compressed."),
                   Value("Time between pictures", along_m / view.ground_speed_m_s, "s",
                         "For pictures that touch each other.")]
    return values


def _optical_part(payload, view: View) -> Part:
    design = payload.optical
    bands = [optical.band_result(design, band, view) for band in design.bands]
    values = _camera_values(design, view, optical.picture_bits(design))
    rows = [[b.gsd_along_m, b.gsd_across_m, b.line_time_s * 1e3, b.snr, 100.0 * b.full_well_part, b.mtf_along,
             b.mtf_across, b.q, b.rate_bps / 1e6] for b in bands]
    return Part(values, Table(_BAND_HEADS, [b.name for b in bands], rows), sum(b.rate_bps for b in bands),
                optical.notes(design, bands))


_INFRARED_HEADS = [
    ("NEdT", "K", "Noise-equivalent temperature difference: the smallest one that is above the noise. Lower is better."),
    ("Integration time", "ms", "In which a pixel takes light, or the time constant of a microbolometer."),
    ("Full well", "%", "The part of the pixel's capacity that the scene, the optics and the dark current fill."),
    ("Saturates at", "K", "The temperature of a scene that fills the pixel."),
    ("Smallest fire", "m²", "Seen in one pixel, over the noise and the variation of the ground."),
    ("MTF along", "", "Contrast at the Nyquist frequency, with the motion. An upper limit: the optics are perfect."),
    ("Q", "", "Wavelength times f-number over the pixel. Under 2, the pixels limit the resolution, not the optics."),
]


def _infrared_part(payload, view: View) -> Part:
    design = payload.infrared
    bands = [infrared.band_result(design, band, view) for band in design.bands]
    along, across = infrared.resolution_m(design, view.slant_range_m, view.incidence_deg)
    values = [Value("Pixel along the flight", float(along), "m", "What one pixel covers on the ground."),
              Value("Pixel across", float(across), "m", "The same across the flight direction: longer at a slant."),
              Value("Line time", bands[0].line_time_s * 1e3, "ms", "In which the ground moves by one pixel."),
              *_camera_values(design, view, infrared.picture_bits(design))]
    notes = infrared.notes(design, bands)
    cooler = infrared.cooler_power_w(design)
    if design.detector == "photon":
        values += [Value("Dark current", infrared.dark_current_e_s(design), "e⁻/s", "Of a pixel: yours, or that of a good "
                         "HgCdTe detector at its temperature."),
                   Value("Cooler power", cooler, "W", "That the cooler draws all the time. All of it becomes heat.")]
        for label, power in (("at work", payload.power_w), ("in standby", payload.standby_power_w)):
            if power < cooler:
                notes.append(f"The power {label} of {number_text(power)} W is less than the {number_text(cooler)} W of the "
                             "cooler, which keeps the detector cold all the time.")
    rows = [[b.nedt_k, b.integration_s * 1e3, 100.0 * b.full_well_part, b.saturation_k, b.fire_m2, b.mtf_along, b.q]
            for b in bands]
    return Part(values, Table(_INFRARED_HEADS, [b.name for b in bands], rows), infrared.rate_bps(design, view), notes)


def _receiver_part(payload, view: View) -> Part:
    design = payload.receiver
    found = receiver.receiver_result(design, view)
    values = [Value("Width in reach", found.width_km, "km", "Along the ground, across the flight direction."),
              Value("Area in reach", found.area_km2 / 1e6, "million km²", "At one time."),
              Value("Longest range", found.longest_range_km, "km", "At which a signal is just strong enough."),
              Value("Margin at the edge", found.margin_db, "dB", "Of the signal over the weakest one that it can read, from "
                    "the farthest place that the beam and the elevation allow."),
              Value("Sensitivity", receiver.sensitivity_dbm(design), "dBm", "The weakest signal that it can read."),
              Value("Largest Doppler shift", found.doppler_khz, "kHz", "Up and down, that the receiver must follow."),
              Value("Transmitters in reach", found.in_view, "", "At one time, spread evenly over the globe."),
              Value("Messages read", 100.0 * found.message_part, "%", "The others are lost in collisions."),
              Value("Time in reach", found.pass_s, "s", "Of a place under the flight."),
              Value("Noticed in a pass", 100.0 * found.noticed_part, "%", "The transmitters from which one message or more "
                    "arrives."),
              Value("Most in reach for 90 % noticed", found.most, "", "With more transmitters, more go unnoticed in a pass. "
                    "0: too few messages in a pass.")]
    return Part(values, None, found.rate_bps, list(found.notes))


def _receiver_along(payload, run) -> AlongRun:
    design = payload.receiver
    found = receiver.along_run(design, run.time_s, run.spacecraft_m, run.look, run.radius_m, payload.duty_cycle)
    rate = found.in_view * found.message_part * design.message_bits / design.interval_s
    heads = [("Transmitters", "", "In the region, as typed."), ("In reach", "min/day", "Of one transmitter, in the mean."),
             ("Noticed", "%", "The transmitters from which one message or more arrived in the run."),
             ("Longest gap", "h", "Between two times at which the middle of the region is in reach.")]
    table = Table(heads, [region.name for region in found.regions],
                  [[region.transmitters, region.minutes_per_day, 100.0 * region.noticed_part, region.longest_gap_h]
                   for region in found.regions], "Region")
    return AlongRun(
        [("Transmitters in reach", "", found.in_view), ("Messages read", "%", 100.0 * found.message_part)],
        [Value("Transmitters in reach, most", float(found.in_view.max()), "", "At one time."),
         Value("Transmitters in reach, mean", float(found.in_view.mean()), "", ""),
         Value("Messages read, least", 100.0 * float(found.message_part.min()), "%", "Where most transmitters are."),
         Value("Messages read, mean", 100.0 * float(found.message_part.mean()), "%", "")],
        table if found.regions else None, found.in_view >= 0.0, float(rate.mean()))


def _occultation_part(payload, view: View) -> Part:
    design = payload.occultation
    found = occultation.occultation_result(design, view)
    count, duty = len(found.profiles), payload.duty_cycle
    mean_s, mean_km = (sum(getattr(item, name) for item in found.profiles) / count if count else math.nan
                       for name in ("duration_s", "drift_km"))
    values = [Value("Profiles in a day", count * duty, "", "Of all navigation systems, with the duty cycle."),
              Value("Rising", sum(item.rising for item in found.profiles) * duty, "", "Of them, mostly ahead. The others set."),
              Value("Farthest latitude", max((abs(item.latitude_deg) for item in found.profiles), default=math.nan), "deg",
                    "North or south, of a profile."),
              Value("Time of a profile", mean_s, "s", "The mean, from one end of the heights to the other."),
              Value("Movement during a profile", mean_km, "km", "The mean, of the lowest point of the ray over the "
                    "ground: a profile is not vertical."),
              Value("Most at the same time", found.most_at_once, "", "The receiver needs so many channels for them."),
              Value("Vertical resolution", found.vertical_km, "km", "In thin air, for one ray. It is finer in the lowest "
                    "air."),
              Value("Horizontal resolution", found.horizontal_km, "km", "Along the ray, for this vertical resolution.")]
    heads = [("Profiles in a day", "", "With the duty cycle."), ("Rising", "", ""), ("Setting", "", ""),
             ("Time of a profile", "s", "The mean.")]
    rows, names = [], []
    for system in occultation.chosen(design):
        own = [item for item in found.profiles if item.system == system]
        rising = sum(item.rising for item in own)
        names.append(occultation.CONSTELLATIONS[system].label)
        rows.append([len(own) * duty, rising * duty, (len(own) - rising) * duty,
                     sum(item.duration_s for item in own) / len(own) if own else math.nan])
    return Part(values, Table(heads, names, rows, "System"), found.rate_bps, list(found.notes))


def _occultation_along(payload, run) -> AlongRun:
    design = payload.occultation
    found = occultation.along_run(design, run.epoch_utc, run.time_s, run.position_n, run.velocity_n, run.flight_n,
                                  run.dcm, run.mu)
    covered = float(run.time_s[-1] - run.time_s[0])
    days, systems = covered / SECONDS_PER_DAY, occultation.chosen(design)
    names, rows = occultation.band_rows(found, days)
    heads = [("Profiles", "", "In the run."), ("Profiles in a day", "", ""),
             ("Distance", "km", "The mean distance between the places of one day.")]
    so_far = np.searchsorted(np.array([item.time_s for item in found]), run.time_s, side="right").astype(float)
    listing = [[f"{item.time_s:.1f}", occultation.CONSTELLATIONS[item.system].label, item.satellite,
                "rising" if item.rising else "setting", f"{item.latitude_deg:.3f}", f"{item.longitude_deg:.3f}",
                f"{item.azimuth_deg:.2f}", f"{item.duration_s:.1f}", f"{item.drift_km:.1f}"] for item in found]
    return AlongRun(
        [("Profiles so far", "", so_far)],
        [Value("Profiles", len(found), "", "In the whole run, without the duty cycle."),
         Value("Profiles in a day", len(found) / days, "", ""),
         Value("Rising", sum(item.rising for item in found), "", "The others set."),
         Value("Most at the same time", occultation.most_at_once(found), "", "")],
        Table(heads, names, rows, "Latitude"), run.time_s >= 0.0, occultation.mean_rate_bps(design, found, covered),
        [] if found else ["No profile in this run: it is short, or the antennas do not look along the flight."],
        Places("Places of the profiles", [item.latitude_deg for item in found], [item.longitude_deg for item in found],
               [systems.index(item.system) for item in found],
               [occultation.CONSTELLATIONS[system].label for system in systems]),
        (["time [s]", "system", "satellite", "direction", "latitude [deg]", "longitude [deg]", "azimuth from the flight [deg]",
          "time of the profile [s]", "movement [km]"], listing))


def _altimeter_part(payload, view: View) -> Part:
    design = payload.altimeter
    found = altimeter.altimeter_result(design, view)
    track = found.repeat
    values = [Value("Height error", 100.0 * found.height_m, "cm", "One standard deviation, of all the errors below and those of "
                    "the orbit and the corrections."),
              Value("Height error, noise", 100.0 * found.precision_m, "cm", "Of one height, after its pulses are averaged."),
              Value("Footprint", found.footprint_m, "m", "The diameter of the place that one pulse measures."),
              Value("Distance between heights", found.spacing_m, "m", "Along the track.")]
    if design.sensor == "radar":
        ratio = altimeter.signal_to_noise_db(design, view.altitude_m, view.radius_m, view.off_nadir_deg)
        values += [Value("Beam", altimeter.beam_deg(design), "deg", "At half the power, from edge to edge."),
                   Value("Signal over noise", ratio, "dB", "Of one pulse."),
                   Value("Loss by pointing", altimeter.pointing_loss_db(design, view.off_nadir_deg), "dB", "Of the echo from "
                         "straight below, for the angle off nadir.")]
    else:
        values += [Value("Height error, pointing", 100.0 * found.pointing_m, "cm", "The place moves on the slope."),
                   Value("Error of the place", found.place_m, "m", "One standard deviation, from the pointing."),
                   Value("Photons of a pulse", altimeter.photons(design, view.slant_range_m), "", "Counted, for one beam."),
                   Value("Error of one photon", 100.0 * altimeter.photon_m(design, view.slant_range_m), "cm", "Of the height."),
                   Value("Width of the beams", (design.beams - 1) * design.beam_spacing_km, "km", "Across the flight, from the "
                         "first to the last.")]
    values += [Value("Orbits of the repeat", track.orbits, "", "After them, the track is the same."),
               Value("Time of the repeat", track.days, "days", ""),
               Value("Distance between tracks", track.spacing_km, "km", "Neighbours of one direction, at the equator."),
               Value("Change of the altitude", track.change_km, "km", "For an exact repeat. Without it, the track moves on "
                     "slowly.")]
    return Part(values, None, design.rate_kbps * 1e3, list(found.notes))


def _altimeter_along(payload, run) -> AlongRun:
    design = payload.altimeter
    latitude, longitude, height = run.below()
    radius_km = run.radius_m / 1e3
    heads = [("Crossings", "", "Of this latitude, northward."), ("Mean distance", "km", "Between neighbouring tracks."),
             ("Widest gap", "km", "Between two neighbouring tracks.")]
    names, rows = [], []
    for at in (60, 30, 0, -30, -60):
        found = [item for item in altimeter.crossings(run.time_s, latitude, longitude, at) if item.north]
        names.append(f"{abs(at)} deg {'north' if at > 0 else 'south'}" if at else "Equator")
        rows.append([len(found), *altimeter.gaps_km(found, radius_km)])
    equator = altimeter.crossings(run.time_s, latitude, longitude, 0.0)
    climb = np.gradient(height, run.time_s)
    usable = np.isfinite(run.place_m[:, 0])
    if design.sensor == "radar":
        usable = run.off_nadir_deg <= altimeter.beam_deg(design) / 2.0
    return AlongRun(
        [("Height over the ellipsoid", "km", height / 1e3)],
        [Value("Height over the ellipsoid, least", float(height.min()) / 1e3, "km", ""),
         Value("Height over the ellipsoid, most", float(height.max()) / 1e3, "km", ""),
         Value("Fastest change of the height", float(np.abs(climb).max()), "m/s", "That the altimeter must follow."),
         Value("Angle off nadir, most", float(run.off_nadir_deg.max()), "deg", "")],
        Table(heads, names, rows, "Latitude"), usable, None,
        [] if usable.any() else ["The altimeter never looks down in this run: check its look direction, and the pointing of the "
                                 "spacecraft."],
        Places("The ground track, and where it crosses the equator", [item.latitude_deg for item in equator],
               [item.longitude_deg for item in equator], [0 if item.north else 1 for item in equator],
               ["Northward", "Southward"], np.column_stack([latitude, longitude])))


def _surveillance_part(payload, _view: View) -> Part:
    design = payload.surveillance
    found = surveillance.surveillance_result(design)
    values = [Value("Faintest target", found.limit_mag, "mag", "That it detects, with the motion of the design case. A larger "
                    "number is fainter."),
              Value("Target of the design case", found.target_mag, "mag", "A sphere of its size, in sunlight."),
              Value("Signal over noise", found.signal_to_noise, "", "Of this target, in its brightest pixel."),
              Value("Smallest target", found.smallest_m, "m", "The diameter of the smallest sphere that it detects, at the "
                    "distance and the angles of the design case."),
              Value("Largest distance", found.farthest_km, "km", "At which it detects the target, with the same angles and "
                    "motion."),
              Value("Time on one pixel", found.dwell_s, "s", "Then the target has moved on, or the exposure ends."),
              Value("Brightest target", found.full_mag, "mag", "That does not fill a pixel."),
              Value("Pixel", surveillance.pixel_arcsec(design), "arcsec", ""),
              Value("Error of a direction", found.direction_arcsec, "arcsec", "One standard deviation, from the size of a pixel."),
              Value("Picture across", 2.0 * surveillance.half_angle_deg(design, design.pixels_across), "deg", ""),
              Value("Picture along", 2.0 * surveillance.half_angle_deg(design, design.pixels_along), "deg", "Along the flight "
                    "direction.")]
    return Part(values, None, found.rate_bps, list(found.notes))


def _surveillance_along(payload, run) -> AlongRun:
    design = payload.surveillance
    t, camera, targets = surveillance.along_run(design, run)
    step_min = (t[1] - t[0]) / 60.0
    clear = surveillance.clear_of_glare(design, camera.position, camera.look, camera.sun, camera.radius_m)
    back = np.interp(run.time_s, t, clear.astype(float)) >= 0.5
    heads = [("Times detected", "", "How often it comes into the picture, bright enough."),
             ("Detected", "min", "In the picture, and bright enough."),
             ("Reachable", "min", "Bright enough for a camera that points at it."),
             ("Brightest", "mag", "In sunlight, over the limb and away from the Sun. A smaller number is brighter."),
             ("Closest", "km", "At any time of the run.")]
    rows, channels = [], []
    for item in targets:
        lit = np.isfinite(item.magnitude)
        rows.append([surveillance.spells(item.detected), float(step_min * np.count_nonzero(item.detected)),
                     float(step_min * np.count_nonzero(item.reachable)), float(np.nanmin(item.magnitude)) if lit.any() else math.nan,
                     float(item.range_m.min()) / 1e3])
        near = surveillance.nearest(t, run.time_s)
        channels += [(f"Magnitude of {item.name}", "mag", item.magnitude[near]),
                     (f"Distance of {item.name}", "km", item.range_m[near] / 1e3)]
    notes = []
    if not targets:
        notes.append("There are no targets: add some to the table, or another spacecraft to the scenario.")
    elif not clear.any():
        notes.append("The camera always looks at the Earth or too close to the Sun: check its look direction.")
    if t[1] - t[0] > 2.0 * surveillance.FINE_STEP_S:
        notes.append(f"The long run is looked at each {t[1] - t[0]:.0f} s: short detections can be missed.")
    return AlongRun(channels, [Value("Targets", len(targets), "", "The other spacecraft of the scenario, and those of the table."),
                               Value("Targets detected", sum(row[0] > 0 for row in rows), "", ""),
                               Value("Targets reachable", sum(row[2] > 0 for row in rows), "", "With a camera that points at them.")],
                    Table(heads, [item.name for item in targets], rows, "Target") if targets else None, back, None, notes)


def _broadband_part(payload, view: View) -> Part:
    design = payload.broadband
    found = broadband.broadband_result(design, view)
    sent = len(found.beams) * design.power_w
    first = found.beams[0]
    values = [Value("Beams", len(found.beams), "", ""),
              Value("Capacity", found.speed_bps / 1e9, "Gbit/s", "Of all beams together, with users spread evenly on the ground."),
              Value("Users at a time", found.speed_bps / (design.user_mbps * 1e6), "", "That get their speed at the same time."),
              Value("Ground covered", found.area_km2, "km²", "By the cells of all beams that have a link."),
              Value("Width of the first beam", found.middle_width_km, "km", "On the ground, where its gain is 3 dB down."),
              Value("Band of a beam", broadband.beam_band_hz(design) / 1e6, "MHz", "On all its polarisations."),
              Value("Peak gain", broadband.peak_gain_dbi(design), "dBi", "Of one beam."),
              Value("Antenna diameter", broadband.antenna_diameter_m(design), "m", "Of a round antenna with such a beam."),
              Value("Radiated power of a beam", broadband.eirp_dbw(design), "dBW", "Power times gain (EIRP), before the losses."),
              Value("Signal over noise", first.over_noise_db, "dB", "In the middle of the first beam."),
              Value("Signal over disturbances", first.over_others_db, "dB", "There, from the beams of the same colour and the "
                    "other causes."),
              Value("Least elevation", found.lowest_elevation_deg, "deg", "Of the spacecraft, in the middle of a beam with a "
                    "link."),
              Value("Radio power", sent, "W", "Of all beams.")]
    heads = [("Colour", "", "The part of the band. Beams of the same colour disturb each other."),
             ("Off the look direction", "deg", ""), ("Elevation", "deg", "Of the spacecraft, in the middle of the beam."),
             ("Signal over noise", "dB", "In the middle of the beam."),
             ("Signal over disturbances", "dB", "In the middle of the beam."),
             ("Capacity", "Mbit/s", "The mean of the cell."), ("Ground covered", "km²", "Of its cell.")]
    rows = [[beam.colour + 1, beam.off_look_deg, beam.elevation_deg, beam.over_noise_db, beam.over_others_db,
             beam.speed_bps / 1e6, beam.area_km2] for beam in found.beams]
    notes = list(found.notes)
    if payload.power_w < sent:
        notes.append(f"The beams send {sent:.4g} W, more than the power of the payload at work.")
    whole = [index for index, beam in enumerate(found.beams) if np.isfinite(beam.edge_km).all()]
    pattern = Pattern("The beams on the ground, where their gain is 3 dB down", [found.beams[index].edge_km for index in whole],
                      [found.beams[index].colour for index in whole], [f"Colour {k + 1}" for k in range(design.colours)])
    return Part(values, Table(heads, [str(index + 1) for index in range(len(rows))], rows, "Beam"), 0.0, notes,
                min(sent, payload.power_w), pattern)


def _broadband_along(payload, run) -> AlongRun:
    design = payload.broadband
    latitude, longitude, _height = run.below()
    track = np.column_stack([latitude, longitude])
    usable = np.isfinite(run.place_m[:, 0])
    if not design.places:
        return AlongRun([], [], None, usable, 0.0, ["There are no places: add some to the table to see when they have a link."],
                        Places("The ground track", [], [], [], [], track))
    t, speeds = broadband.along_run(design, run)
    heads = [("Times served", "", "Passes with a link."), ("Served", "min", "The time with a link."),
             ("Longest wait", "min", "Without a link, also before the first and after the last one."),
             ("Mean speed", "Mbit/s", "Of the beam, while there is a link."), ("Fastest", "Mbit/s", "Of the beam.")]
    weight = np.gradient(t) if len(t) > 1 else np.ones(1)
    rows, channels = [], []
    for index, place in enumerate(design.places):
        speed = speeds[:, index]
        linked = speed > 0.0
        rows.append([surveillance.spells(linked), float(weight[linked].sum()) / 60.0, broadband.longest_wait_s(t, linked) / 60.0,
                     float(np.average(speed[linked], weights=weight[linked])) / 1e6 if linked.any() else math.nan,
                     float(speed.max()) / 1e6])
        channels.append((f"Speed at {place.name}", "Mbit/s", np.interp(run.time_s, t, speed) / 1e6))
    served = [int(row[0] == 0) for row in rows]
    return AlongRun(channels, [Value("Places served", served.count(0), "", f"Of {len(served)}.")],
                    Table(heads, [place.name for place in design.places], rows, "Place"), usable, 0.0, [],
                    Places("The places of the users, and the ground track", [place.latitude_deg for place in design.places],
                           [place.longitude_deg for place in design.places], served, ["Served", "Never served"], track))


def _radar_part(payload, view: View) -> Part:
    design = payload.radar
    found = radar.radar_result(design, view)
    radiated = radar.mean_power_w(design)
    values = [Value("Resolution along the flight", found.along_m, "m", "On the ground, one look."),
              Value("Resolution across, near", found.across_near_m, "m", "On the ground, at the near edge of the strip."),
              Value("Resolution across, far", found.across_far_m, "m", "The same at the far edge."),
              Value("Noise-equivalent backscatter", found.nesz_middle_db, "dB", "NESZ in the middle of the beam: ground that "
                    "scatters less is lost in the noise. Lower is better."),
              Value("Noise-equivalent backscatter, worst", found.nesz_worst_db, "dB", "The same at the edges of the beam."),
              Value("Azimuth ambiguities", found.azimuth_ambiguity_db, "dB", "False images from ahead and behind, over the "
                    "true one."),
              Value("Range ambiguities", found.range_ambiguity_db, "dB", "False images from nearer and farther places, over "
                    "the true one, in the middle of the beam."),
              Value("Pulse repetition", found.prf_hz, "Hz", "Yours, or the lowest one with clear echoes."),
              Value("Radiated power", radiated, "W", "The mean while it works: the peak power times the pulse duty.")]
    notes = list(found.notes)
    if found.scene_s > 0.0:
        values += [Value("Time of a scene", found.scene_s, "s", "The beam turns for so long."),
                   Value("Data of a scene", found.rate_bps * found.scene_s / 1e9, "Gbit", "After the compression.")]
    if payload.power_w < radiated:
        notes.append(f"The power at work of {number_text(payload.power_w)} W is less than the {number_text(radiated)} W that "
                     "the radar radiates. Type the electrical power of the radar.")
    return Part(values, None, found.rate_bps, notes, min(radiated, payload.power_w))


@dataclass(frozen=True)
class Kind:
    """How a kind of payload is computed: ``part(payload, view)``, and
    ``half_angles_deg(design)``: across and along the flight direction."""

    part: Callable
    half_angles_deg: Callable
    #: ``resolution_m(design, slant range [m], incidence [deg], ground speed [m/s], orbit speed [m/s])``: along and
    #: across the flight direction [m]
    resolution_m: Callable | None = None
    #: ``min_sun_elevation_deg(design)``: of the Sun at the place, for a payload that needs daylight; else None
    min_sun_elevation_deg: Callable = lambda _design: None
    #: ``detector(design)``: pixel pitch [um] and focal length [mm], for the planner; None: it takes no pictures
    detector: Callable | None = None
    #: ``least_off_nadir_deg(design)``: for a payload that looks to the side
    least_off_nadir_deg: Callable = lambda _design: 0.0
    #: ``area_part(design, slant range [m])``: of the strip under the flight, for a payload that leaves gaps in it
    area_part: Callable = lambda _design, _slant_range_m: 1.0
    #: whether it makes images of a strip: a resolution, an area for each second
    images: bool = True
    #: ``along(payload, run)``: an :class:`AlongRun` of its own, from an ``over_run.RunView``
    along: Callable | None = None
    #: whether it looks at the ground: a distance, a place, an incidence
    ground: bool = True
    #: whether its data goes into the memory of the spacecraft
    stores: bool = True
    #: the form of its field of view on the globe and the map: "rectangle", "round", or "" for one that is not drawn
    outline: str = ""
    #: the form of what it covers in ``analyses.coverage``: "rectangle", "round", or "" for a kind that does not
    #: cover the ground (:mod:`.sight`)
    covers: str = ""
    #: ``min_elevation_deg(design)``: of the spacecraft above the horizon of a place that it serves
    min_elevation_deg: Callable = lambda _design: 0.0
    #: ``longest_range_m(design)``: to a place that it serves; None: no limit
    longest_range_m: Callable = lambda _design: None


KINDS = {
    "optical": Kind(_optical_part, lambda d: (optical.half_angle_deg(d), optical.half_angle_along_deg(d)),
                    optical.resolution_m, lambda d: d.min_sun_elevation_deg,
                    lambda d: (optical.smallest_pitch_um(d), d.focal_length_mm), outline="rectangle",
                    covers="rectangle"),
    "infrared": Kind(_infrared_part, lambda d: (optical.half_angle_deg(d), optical.half_angle_along_deg(d)),
                     infrared.resolution_m, detector=lambda d: (d.pixel_pitch_um, d.focal_length_mm),
                     outline="rectangle", covers="rectangle"),
    "radar": Kind(_radar_part, lambda d: (radar.half_elevation_deg(d), radar.half_azimuth_deg(d)), radar.resolution_m,
                  least_off_nadir_deg=radar.half_elevation_deg, area_part=radar.area_part, outline="rectangle",
                  covers="rectangle"),
    "receiver": Kind(_receiver_part, lambda d: (receiver.half_angle_deg(d), receiver.half_angle_deg(d)), images=False,
                     along=_receiver_along, covers="round", min_elevation_deg=lambda d: d.min_elevation_deg,
                     longest_range_m=receiver.longest_range_m),
    "occultation": Kind(_occultation_part, lambda d: (min(d.azimuth_deg, 89.0), 1.0), images=False, along=_occultation_along),
    "altimeter": Kind(_altimeter_part, lambda d: (altimeter.half_angle_deg(d), altimeter.half_angle_deg(d)), images=False,
                      along=_altimeter_along, outline="round"),
    "surveillance": Kind(_surveillance_part, lambda d: (surveillance.half_angle_deg(d, d.pixels_across),
                                                        surveillance.half_angle_deg(d, d.pixels_along)), images=False,
                         along=_surveillance_along, ground=False),
    "broadband": Kind(_broadband_part, lambda d: (broadband.half_angle_deg(d), broadband.half_angle_deg(d)), images=False,
                      along=_broadband_along, stores=False, outline="round", covers="round",
                      min_elevation_deg=lambda d: d.min_elevation_deg),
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
            return View(payload.altitude_km * 1e3, payload.off_nadir_deg, radius_m, mu, *_plane(scenario, carriers)), ""
        if not carriers:
            raise PayloadError("there is no spacecraft: give the altitude")
        axis_km = to_classical(carriers[0].orbit, body, scenario.epoch_utc).semi_major_axis_km
    except OrbitConversionError as exc:
        raise PayloadError(f"the altitude of the orbit is not known ({exc}): give the altitude") from exc
    altitude_m = axis_km * 1e3 - radius_m
    if altitude_m <= 0.0:
        raise PayloadError(f"the mean altitude of {carriers[0].name} is below the surface: give the altitude")
    return View(altitude_m, payload.off_nadir_deg, radius_m, mu, *_plane(scenario, carriers),
                _mean_axis_m(scenario, carriers[0])), carriers[0].name


def _mean_axis_m(scenario, carrier) -> float:
    """[m] The semi-major axis of the orbit without its swing by J2 in an orbit (Brouwer's first-order term)."""
    from ..engine.orbit_conversion import to_classical

    body = scenario.gravity.central_body
    orbit = to_classical(carrier.orbit, body, scenario.epoch_utc)
    axis, radius = orbit.semi_major_axis_km * 1e3, constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM[body] * 1e3
    latitude = math.radians(orbit.arg_periapsis_deg + orbit.true_anomaly_deg)
    tilt, form = math.sin(math.radians(orbit.inclination_deg)) ** 2, 1.0 - orbit.eccentricity ** 2
    near = ((1.0 + orbit.eccentricity * math.cos(math.radians(orbit.true_anomaly_deg))) / form) ** 3  # (axis over distance)^3
    swing = near * (1.0 - 1.5 * tilt + 1.5 * tilt * math.cos(2.0 * latitude)) - (1.0 - 1.5 * tilt) / form ** 1.5
    return axis - constants.CENTRAL_BODY_J2.get(body, 0.0) * radius ** 2 / axis * swing


def _plane(scenario, carriers: list) -> tuple[float, float]:
    """[deg] The inclination and the node of the first carrier's orbit; a polar orbit without one."""
    from ..engine.orbit_conversion import to_classical

    if not carriers:
        return 90.0, 0.0
    orbit = to_classical(carriers[0].orbit, scenario.gravity.central_body, scenario.epoch_utc)
    return orbit.inclination_deg, orbit.raan_deg


def _strip_values(payload, view: View, part: Part) -> list[Value]:
    """What a payload that makes images of a strip has around the values of its own."""
    swath_m = view.swath_m(half_angles_deg(payload)[0])
    area_km2_s = swath_m * view.ground_speed_m_s / 1e6 * KINDS[payload.kind].area_part(payload.design, view.slant_range_m)
    return [
        Value("Swath", swath_m / 1e3, "km", "The width of the strip on the ground."),
        *part.values,
        Value("Area rate", area_km2_s, "km²/s", "While it works."),
        Value("Area in a day", area_km2_s * payload.duty_cycle * SECONDS_PER_DAY, "km²/day", "With the duty cycle."),
        Value("Data of a square scene", part.rate_bps * swath_m ** 2 / 1e6 / area_km2_s / 1e9, "Gbit",
              "As long as the swath is wide.")]


def design_case(scenario, name: str) -> DesignCase:
    """What the payload ``name`` of ``scenario`` gives in its design case.
    Raises :class:`PayloadError` with the reason when it gives nothing."""
    from ..schema import payloads as schema

    payload = next((item for item in schema.of(scenario) if item.name == name), None)
    if payload is None:
        raise PayloadError(f"the scenario has no payload {name!r}")
    view, carrier = view_of(scenario, payload)
    kind = KINDS[payload.kind]
    part = kind.part(payload, view)
    across, _along = half_angles_deg(payload)
    work_s = payload.duty_cycle * view.period_s  # [s] in an orbit
    mean_power = payload.duty_cycle * payload.power_w + (1.0 - payload.duty_cycle) * payload.standby_power_w
    values = [
        Value("Altitude", view.altitude_m / 1e3, "km", f"Above the equator's radius{f': the mean one of {carrier}' if carrier else ''}."),
        *([Value("Slant range", view.slant_range_m / 1e3, "km", "To the middle of what it sees."),
           Value("Incidence", view.incidence_deg, "deg", "Between the line of sight and the vertical at the place."),
           Value("Ground speed", view.ground_speed_m_s / 1e3, "km/s", "Of the place seen, without the body's rotation.")]
          if kind.ground else ()),
        *(_strip_values(payload, view, part) if kind.images else part.values),
        *([Value("Data rate", part.rate_bps / 1e6, "Mbit/s", "While it works, after the compression."),
           Value("Data in an orbit", part.rate_bps * work_s / 1e9, "Gbit", "With the duty cycle."),
           Value("Data in a day", part.rate_bps * payload.duty_cycle * SECONDS_PER_DAY / 1e9, "Gbit", "With the duty cycle.")]
          if kind.stores else ()),
        Value("Mean power", mean_power, "W", "Over an orbit, with the duty cycle and the standby power."),
        Value("Energy in an orbit", mean_power * view.period_s / 3600.0, "Wh", ""),
    ]
    notes = list(part.notes)
    if kind.images and view.past_horizon(across):
        notes.append("A part of what it sees is past the horizon.")
    return DesignCase(payload.name, payload.kind, carrier, view, values, part.table, part.rate_bps, mean_power, notes,
                      mean_power - payload.duty_cycle * part.radiated_w, part.pattern)
