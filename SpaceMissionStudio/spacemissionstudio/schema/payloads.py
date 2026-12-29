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
"""The scenario's ``payloads`` section (schema 45, decisions PAY-1 to PAY-6):
the instruments that a mission is flown for, each carried by one spacecraft
or by several. ``payloads.*`` computes what they give, beside the run; the
section changes nothing in a run.

The section has its own ``version``, as ``operations`` has: a new kind of
payload steps it, and the scenario's own version stays. A payload has the
values that every kind shares (:class:`PayloadConfig`) and one record of its
kind (:data:`KIND_RECORDS`), under the name of the kind.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .base import _is_direction_vector, _is_finite_number, _require, _StructureError, name_error

PAYLOADS_VERSION = 8
SCAN_MODES = ("line", "frame")
RADAR_MODES = ("strip", "spotlight")
OCCULTATION_ANTENNAS = ("both", "fore", "aft")
ALTIMETER_SENSORS = ("radar", "laser")
SURVEILLANCE_TRACKING = ("hold", "follow")
BROADBAND_COLOURS = (1, 3, 4, 7)
INFRARED_DETECTORS = ("photon", "bolometer")
MAX_PAYLOADS = 100
MAX_BANDS = 50
MAX_PLACES = 50  # [-] of a broadband antenna
MAX_TARGETS = 50  # [-] of a surveillance camera
MAX_REGIONS = 50


def _in(record, where: str, name: str, low: float, high: float, unit: str, *, above: bool = False,
        optional: bool = False) -> None:
    """``record.name`` is a number from ``low`` (not itself with ``above``) to ``high``."""
    value = getattr(record, name)
    if value is None and optional:
        return
    ok = _is_finite_number(value) and (low < value if above else low <= value) and value <= high
    _require(ok, f"{where}.{name} must be in {'(' if above else '['}{low:g}, {high:g}] {unit}")


def _count(record, where: str, name: str, low: int, high: int) -> None:
    value = getattr(record, name)
    _require(isinstance(value, int) and not isinstance(value, bool) and low <= value <= high,
             f"{where}.{name} must be a whole number from {low} to {high}")


@dataclass
class OpticalBandConfig:
    """One spectral band of a camera: what light it takes, and the pixels
    that take it."""

    name: str
    center_nm: float = 665.0  # [nm]
    width_nm: float = 30.0  # [nm]
    radiance_w_m2_sr_um: float = 100.0  # [W/(m^2 sr um)] at the camera, for the signal-to-noise ratio
    quantum_efficiency: float = 0.7  # [-] electrons for each photon that reaches the pixel
    pixel_pitch_um: float | None = None  # [um] None: the camera's
    tdi_stages: int = 1  # [-] lines that add up the light of one place

    def validate(self, where: str) -> None:
        problem = name_error("band", self.name)
        _require(problem is None, f"{where}: {problem}")
        where = f"{where}[{self.name}]"
        _in(self, where, "center_nm", 200.0, 20000.0, "nm")
        _in(self, where, "width_nm", 0.0, 10000.0, "nm", above=True)
        _require(self.width_nm < 2.0 * self.center_nm, f"{where}.width_nm must be less than twice its center_nm")
        _in(self, where, "radiance_w_m2_sr_um", 0.0, 1.0e5, "W/(m^2 sr um)", above=True)
        _in(self, where, "quantum_efficiency", 0.0, 1.0, "-", above=True)
        _in(self, where, "pixel_pitch_um", 0.0, 1000.0, "um", above=True, optional=True)
        _count(self, where, "tdi_stages", 1, 1024)


def _example_bands() -> list:
    """Blue, green, red and near infrared, with the reference radiances of Sentinel-2A (docs/models/payload-camera.md)."""
    return [OpticalBandConfig("blue", 490.0, 65.0, 128.0), OpticalBandConfig("green", 560.0, 35.0, 128.0),
            OpticalBandConfig("red", 665.0, 30.0, 108.0), OpticalBandConfig("near infrared", 842.0, 115.0, 103.0)]


@dataclass
class OpticalConfig:
    """A camera for reflected sunlight. ``scan`` "line": lines of pixels
    across the flight direction, and the flight makes the image. "frame":
    a rectangle of pixels takes one picture at a time."""

    scan: str = "line"  # one of SCAN_MODES
    aperture_mm: float = 100.0  # [mm] the diameter of the entrance pupil
    focal_length_mm: float = 500.0  # [mm]
    obscuration: float = 0.0  # [-] the diameter of the central obstruction over the aperture's
    transmission: float = 0.7  # [-] of the optics with the filter
    pixel_pitch_um: float = 7.0  # [um]
    pixels_across: int = 8000  # [-] in a line, across the flight direction
    pixels_along: int = 6000  # [-] of a frame, along the flight direction
    integration_ms: float | None = None  # [ms] of one stage; None: the time in which the image moves one pixel
    rate_error_deg_s: float = 0.0  # [deg/s] what the pointing turns too much while a pixel takes light
    read_noise_e: float = 30.0  # [e-] rms, once for each value: the stages of a line add up before the read
    dark_current_e_s: float = 0.0  # [e-/s] of a pixel, at the detector's temperature
    full_well_e: float = 1.0e5  # [e-]
    bits: int = 12  # [-] for each pixel
    compression: float = 1.0  # [-] the data before over the data after
    min_sun_elevation_deg: float = 10.0  # [deg] of the Sun at the place in view; lower: no picture
    bands: list = field(default_factory=_example_bands)  # list[OpticalBandConfig]

    def validate(self, where: str) -> None:
        _require(self.scan in SCAN_MODES, f"{where}.scan {self.scan!r} must be one of {SCAN_MODES}")
        _in(self, where, "aperture_mm", 0.0, 2.0e4, "mm", above=True)
        _in(self, where, "focal_length_mm", 0.0, 1.0e6, "mm", above=True)
        _in(self, where, "obscuration", 0.0, 0.95, "-")
        _in(self, where, "transmission", 0.0, 1.0, "-", above=True)
        _in(self, where, "pixel_pitch_um", 0.0, 1000.0, "um", above=True)
        _count(self, where, "pixels_across", 1, 1000000)
        _count(self, where, "pixels_along", 1, 1000000)
        _in(self, where, "integration_ms", 0.0, 1.0e6, "ms", above=True, optional=True)
        _require(self.scan == "line" or self.integration_ms is not None,
                 f"{where}.integration_ms is needed: a camera that takes frames has no line time")
        _in(self, where, "rate_error_deg_s", 0.0, 10.0, "deg/s")
        _in(self, where, "read_noise_e", 0.0, 1.0e5, "e-")
        _in(self, where, "dark_current_e_s", 0.0, 1.0e9, "e-/s")
        _in(self, where, "full_well_e", 0.0, 1.0e10, "e-", above=True)
        _count(self, where, "bits", 1, 32)
        _in(self, where, "compression", 1.0, 1000.0, "-")
        _in(self, where, "min_sun_elevation_deg", -90.0, 90.0, "deg")
        _bands(self.bands, OpticalBandConfig, f"{where}.bands")


def _bands(bands, cls, where: str) -> None:
    """One band or more, each valid, with names used once."""
    _require(isinstance(bands, list) and 1 <= len(bands) <= MAX_BANDS, f"{where} must hold 1 to {MAX_BANDS} bands")
    for band in bands:
        _require(isinstance(band, cls), f"{where}: each band must be an object")
        band.validate(where)
    names = [band.name.casefold() for band in bands]
    _require(len(set(names)) == len(names), f"{where}: the names of the bands must be unique, also without their case")


@dataclass
class RadarConfig:
    """A radar that makes images (SAR) with one beam to the side. ``mode``
    "strip": the beam stays at the same angle and the flight makes the
    image. "spotlight": the beam turns with one scene, for a finer image."""

    mode: str = "strip"  # one of RADAR_MODES
    frequency_ghz: float = 9.65  # [GHz]
    antenna_length_m: float = 4.8  # [m] along the flight direction
    antenna_height_m: float = 0.7  # [m] across it
    antenna_efficiency: float = 0.7  # [-] the gain over the one of the whole area
    peak_power_w: float = 2000.0  # [W] radiated in a pulse
    pulse_duty: float = 0.15  # [-] the part of the time between two pulses in which it sends
    bandwidth_mhz: float = 150.0  # [MHz] of a pulse
    prf_hz: float | None = None  # [Hz] the pulse repetition; None: the lowest one with clear echoes
    processed_doppler_hz: float | None = None  # [Hz] of a strip; None: the whole beam of the antenna
    weighting: float = 0.6  # [-] the first number of the Hamming window of the processing; 1: no window
    noise_figure_db: float = 4.0  # [dB] of the receiver
    losses_db: float = 3.0  # [dB] of the electronics, the air and the processing, both ways together
    temperature_k: float = 290.0  # [K] the noise temperature of what the antenna sees
    channels: int = 1  # [-] polarisations that are received
    bits: int = 8  # [-] for each number of a sample, before the compression
    oversampling: float = 1.2  # [-] the sampling rate over the bandwidth
    compression: float = 2.0  # [-] the data before over the data after
    steering_deg: float = 0.75  # [deg] spotlight: the turn of the beam to each side along the flight
    scene_length_km: float = 10.0  # [km] spotlight: along the flight

    def validate(self, where: str) -> None:
        _require(self.mode in RADAR_MODES, f"{where}.mode {self.mode!r} must be one of {RADAR_MODES}")
        _in(self, where, "frequency_ghz", 0.1, 100.0, "GHz")
        _in(self, where, "antenna_length_m", 0.1, 100.0, "m")
        _in(self, where, "antenna_height_m", 0.05, 100.0, "m")
        _in(self, where, "antenna_efficiency", 0.0, 1.0, "-", above=True)
        _in(self, where, "peak_power_w", 0.0, 1.0e6, "W", above=True)
        _in(self, where, "pulse_duty", 0.0, 0.5, "-", above=True)
        _in(self, where, "bandwidth_mhz", 0.0, 5000.0, "MHz", above=True)
        _in(self, where, "prf_hz", 1.0, 1.0e6, "Hz", optional=True)
        _in(self, where, "processed_doppler_hz", 1.0, 1.0e6, "Hz", optional=True)
        _in(self, where, "weighting", 0.5, 1.0, "-")
        _in(self, where, "noise_figure_db", 0.0, 30.0, "dB")
        _in(self, where, "losses_db", 0.0, 30.0, "dB")
        _in(self, where, "temperature_k", 1.0, 10000.0, "K")
        _count(self, where, "channels", 1, 4)
        _count(self, where, "bits", 1, 32)
        _in(self, where, "oversampling", 1.0, 10.0, "-")
        _in(self, where, "compression", 1.0, 1000.0, "-")
        _in(self, where, "steering_deg", 0.0, 60.0, "deg")
        _in(self, where, "scene_length_km", 0.0, 10000.0, "km", above=True)


@dataclass
class InfraredBandConfig:
    """One spectral band of a thermal infrared camera."""

    name: str
    center_um: float = 10.9  # [um]
    width_um: float = 0.6  # [um]
    quantum_efficiency: float = 0.6  # [-] electrons for each photon that reaches the pixel (photon detector)
    reads: int = 1  # [-] values of one place that are averaged

    def validate(self, where: str) -> None:
        problem = name_error("band", self.name)
        _require(problem is None, f"{where}: {problem}")
        where = f"{where}[{self.name}]"
        _in(self, where, "center_um", 1.0, 100.0, "um")
        _in(self, where, "width_um", 0.0, 100.0, "um", above=True)
        _require(self.width_um < 2.0 * self.center_um, f"{where}.width_um must be less than twice its center_um")
        _in(self, where, "quantum_efficiency", 0.0, 1.0, "-", above=True)
        _count(self, where, "reads", 1, 10000)


def _example_infrared_bands() -> list:
    """The two thermal bands of Landsat 8 and 9 (docs/models/payload-infrared.md)."""
    return [InfraredBandConfig("thermal 1", 10.9, 0.6), InfraredBandConfig("thermal 2", 12.0, 1.0)]


@dataclass
class InfraredConfig:
    """A camera for the heat that the ground radiates, by day and night.
    ``detector`` "photon": a cooled one that counts photons. "bolometer": an
    uncooled one that warms up in the light."""

    scan: str = "line"  # one of SCAN_MODES
    detector: str = "photon"  # one of INFRARED_DETECTORS
    aperture_mm: float = 120.0  # [mm] the diameter of the entrance pupil
    focal_length_mm: float = 240.0  # [mm]
    obscuration: float = 0.0  # [-] the diameter of the central obstruction over the aperture's
    transmission: float = 0.7  # [-] of the optics with the filter; the rest of 1 is what the warm optics radiate
    pixel_pitch_um: float = 25.0  # [um]
    pixels_across: int = 1280  # [-] in a line, across the flight direction
    pixels_along: int = 512  # [-] of a frame, along the flight direction
    integration_ms: float | None = None  # [ms] of a read; None: half a full well, at most the line time (photon)
    detector_k: float = 65.0  # [K] (photon)
    dark_current_e_s: float | None = None  # [e-/s] of a pixel; None: that of a HgCdTe detector at detector_k (photon)
    read_noise_e: float = 500.0  # [e-] rms, of a read (photon)
    full_well_e: float = 5.0e6  # [e-] (photon)
    optics_k: float = 290.0  # [K] of the warm optics (photon)
    netd_mk: float = 50.0  # [mK] of the datasheet, from 8 to 14 um at 300 K (bolometer)
    netd_f_number: float = 1.0  # [-] for which the datasheet has it (bolometer)
    time_constant_ms: float = 10.0  # [ms] in which it follows the light (bolometer)
    bits: int = 14  # [-] for each pixel
    compression: float = 1.0  # [-] the data before over the data after
    scene_k: float = 300.0  # [K] of the ground, for the smallest temperature difference
    background_k: float = 1.0  # [K] rms from pixel to pixel of the ground, which can hide a fire
    fire_k: float = 800.0  # [K] of a fire
    cold_load_w: float = 0.5  # [W] that the cooler takes from the detector (photon)
    reject_k: float = 300.0  # [K] of the radiator of the cooler (photon)
    cooler_efficiency: float = 0.05  # [-] of Carnot's limit (photon)
    bands: list = field(default_factory=_example_infrared_bands)  # list[InfraredBandConfig]

    def validate(self, where: str) -> None:
        _require(self.scan in SCAN_MODES, f"{where}.scan {self.scan!r} must be one of {SCAN_MODES}")
        _require(self.detector in INFRARED_DETECTORS,
                 f"{where}.detector {self.detector!r} must be one of {INFRARED_DETECTORS}")
        _in(self, where, "aperture_mm", 0.0, 2.0e4, "mm", above=True)
        _in(self, where, "focal_length_mm", 0.0, 1.0e6, "mm", above=True)
        _in(self, where, "obscuration", 0.0, 0.95, "-")
        _in(self, where, "transmission", 0.0, 1.0, "-", above=True)
        _in(self, where, "pixel_pitch_um", 0.0, 1000.0, "um", above=True)
        _count(self, where, "pixels_across", 1, 1000000)
        _count(self, where, "pixels_along", 1, 1000000)
        _in(self, where, "integration_ms", 0.0, 1.0e6, "ms", above=True, optional=True)
        _in(self, where, "detector_k", 1.0, 400.0, "K")
        _in(self, where, "dark_current_e_s", 0.0, 1.0e15, "e-/s", optional=True)
        _in(self, where, "read_noise_e", 0.0, 1.0e6, "e-")
        _in(self, where, "full_well_e", 0.0, 1.0e12, "e-", above=True)
        _in(self, where, "optics_k", 1.0, 400.0, "K")
        _in(self, where, "netd_mk", 0.0, 1.0e4, "mK", above=True)
        _in(self, where, "netd_f_number", 0.1, 100.0, "-")
        _in(self, where, "time_constant_ms", 0.0, 1.0e4, "ms", above=True)
        _count(self, where, "bits", 1, 32)
        _in(self, where, "compression", 1.0, 1000.0, "-")
        _in(self, where, "scene_k", 100.0, 1000.0, "K")
        _in(self, where, "background_k", 0.0, 100.0, "K")
        _in(self, where, "fire_k", 300.0, 3000.0, "K")
        _require(self.fire_k > self.scene_k, f"{where}.fire_k must be more than scene_k")
        _in(self, where, "cold_load_w", 0.0, 1000.0, "W")
        _in(self, where, "reject_k", 100.0, 400.0, "K")
        _in(self, where, "cooler_efficiency", 0.0, 1.0, "-", above=True)
        _bands(self.bands, InfraredBandConfig, f"{where}.bands")


@dataclass
class TrafficRegionConfig:
    """A circle on the ground with many transmitters, over the even spread
    of :class:`ReceiverConfig`."""

    name: str
    latitude_deg: float = 0.0  # [deg] of its middle
    longitude_deg: float = 0.0  # [deg]
    radius_km: float = 300.0  # [km] along the ground
    transmitters: float = 500.0  # [-] in it

    def validate(self, where: str) -> None:
        problem = name_error("region", self.name)
        _require(problem is None, f"{where}: {problem}")
        where = f"{where}[{self.name}]"
        _in(self, where, "latitude_deg", -90.0, 90.0, "deg")
        _in(self, where, "longitude_deg", -180.0, 360.0, "deg")
        _in(self, where, "radius_km", 0.0, 10000.0, "km")
        _in(self, where, "transmitters", 0.0, 1.0e9, "-")


@dataclass
class ReceiverConfig:
    """A receiver for short messages from many transmitters: ships (AIS),
    aircraft (ADS-B) or devices on the ground. The defaults are those of
    ships (Report ITU-R M.2084)."""

    frequency_mhz: float = 162.0  # [MHz]
    tx_power_w: float = 12.5  # [W] of a transmitter
    tx_gain_dbi: float = 0.0  # [dBi] of its antenna, towards the spacecraft
    message_ms: float = 26.7  # [ms] a message takes
    message_bits: int = 256  # [-]
    interval_s: float = 7.0  # [s] between two messages of one transmitter
    channels: int = 2  # [-] frequencies that the transmitters share
    overlap: float = 1.6  # [-] 1: messages in common slots; 2: at any time (ALOHA)
    rx_gain_dbi: float = 2.0  # [dBi] of the receiver's antenna, in its beam
    beam_deg: float = 180.0  # [deg] the full width of the beam; 178 or more: everything below
    min_elevation_deg: float = 0.0  # [deg] of the spacecraft above the horizon of the transmitter
    noise_k: float = 500.0  # [K] the system noise temperature
    bandwidth_khz: float = 25.0  # [kHz] of the receiver
    snr_db: float = 9.6  # [dB] that a message needs
    losses_db: float = 3.0  # [dB] polarisation, air, cables
    separable: int = 1  # [-] messages at the same time that the receiver can tell apart
    density_per_mkm2: float = 50.0  # [-] transmitters for each million km^2, spread evenly
    regions: list = field(default_factory=list)  # list[TrafficRegionConfig]

    def validate(self, where: str) -> None:
        _in(self, where, "frequency_mhz", 1.0, 1.0e5, "MHz")
        _in(self, where, "tx_power_w", 0.0, 1.0e6, "W", above=True)
        _in(self, where, "tx_gain_dbi", -50.0, 80.0, "dBi")
        _in(self, where, "message_ms", 0.0, 1.0e6, "ms", above=True)
        _count(self, where, "message_bits", 1, 10000000)
        _in(self, where, "interval_s", 0.0, 1.0e7, "s", above=True)
        _require(self.message_ms * 1e-3 <= self.interval_s, f"{where}.interval_s must not be less than message_ms")
        _count(self, where, "channels", 1, 100000)
        _in(self, where, "overlap", 1.0, 2.0, "-")
        _in(self, where, "rx_gain_dbi", -50.0, 80.0, "dBi")
        _in(self, where, "beam_deg", 0.1, 180.0, "deg")
        _in(self, where, "min_elevation_deg", 0.0, 89.0, "deg")
        _in(self, where, "noise_k", 1.0, 1.0e6, "K")
        _in(self, where, "bandwidth_khz", 0.0, 1.0e6, "kHz", above=True)
        _in(self, where, "snr_db", -50.0, 50.0, "dB")
        _in(self, where, "losses_db", 0.0, 50.0, "dB")
        _count(self, where, "separable", 1, 100)
        _in(self, where, "density_per_mkm2", 0.0, 1.0e9, "-")
        _require(isinstance(self.regions, list) and len(self.regions) <= MAX_REGIONS,
                 f"{where}.regions must hold at most {MAX_REGIONS} regions")
        for region in self.regions:
            _require(isinstance(region, TrafficRegionConfig), f"{where}.regions: each region must be an object")
            region.validate(f"{where}.regions")
        names = [region.name.casefold() for region in self.regions]
        _require(len(set(names)) == len(names), f"{where}.regions: the names must be unique, also without their case")


@dataclass
class OccultationConfig:
    """A receiver that measures profiles of the air with the signals of
    navigation satellites (GNSS) which rise or set behind the Earth."""

    gps: bool = True
    galileo: bool = True
    glonass: bool = False
    beidou: bool = False
    antennas: str = "both"  # one of OCCULTATION_ANTENNAS
    azimuth_deg: float = 55.0  # [deg] to each side of the flight axis, in which an antenna hears a satellite
    top_km: float = 80.0  # [km] the height at which a profile begins
    bottom_km: float = 0.0  # [km] and where it ends
    rate_kbps: float = 100.0  # [kbit/s] of the data of one profile, while it is measured

    def validate(self, where: str) -> None:
        for name in ("gps", "galileo", "glonass", "beidou"):
            _require(isinstance(getattr(self, name), bool), f"{where}.{name} must be true or false")
        _require(self.gps or self.galileo or self.glonass or self.beidou, f"{where}: choose a navigation system")
        _require(self.antennas in OCCULTATION_ANTENNAS, f"{where}.antennas must be one of {list(OCCULTATION_ANTENNAS)}")
        _in(self, where, "azimuth_deg", 0.0, 90.0, "deg", above=True)
        _in(self, where, "top_km", 0.0, 300.0, "km", above=True)
        _in(self, where, "bottom_km", 0.0, 300.0, "km")
        _require(self.bottom_km < self.top_km, f"{where}.bottom_km must be less than top_km")
        _in(self, where, "rate_kbps", 0.0, 1.0e6, "kbit/s", above=True)


@dataclass
class AltimeterConfig:
    """An altimeter, with radar or laser pulses. The defaults of the radar
    are those of Poseidon-3B on Jason-3, and those of the laser are close to
    a strong beam of ATLAS on ICESat-2."""

    sensor: str = "radar"  # one of ALTIMETER_SENSORS
    prf_hz: float = 2000.0  # [Hz] pulses in a second
    output_hz: float = 1.0  # [Hz] heights in a second: the pulses between them are averaged
    pointing_arcsec: float = 360.0  # [arcsec] how well the direction is known, 1 sigma
    orbit_error_cm: float = 1.5  # [cm] of the height of the orbit, 1 sigma
    other_error_cm: float = 2.5  # [cm] of the corrections for the air, the tides and the waves, 1 sigma
    repeat_turns: int = 10  # [-] turns of the Earth under the orbit's plane after which the track repeats: about days
    rate_kbps: float = 25.0  # [kbit/s] of its data
    # radar
    frequency_ghz: float = 13.575  # [GHz]
    bandwidth_mhz: float = 320.0  # [MHz]
    pulse_us: float = 105.0  # [us]
    peak_power_w: float = 7.0  # [W]
    antenna_diameter_m: float = 1.2  # [m]
    antenna_efficiency: float = 0.6  # [-]
    noise_figure_db: float = 3.5  # [dB]
    losses_db: float = 2.0  # [dB] both ways together
    backscatter_db: float = 11.0  # [dB] of the sea from straight above
    wave_height_m: float = 2.0  # [m] the significant wave height
    # laser
    wavelength_nm: float = 532.0  # [nm]
    pulse_energy_uj: float = 120.0  # [uJ] of one beam
    pulse_ns: float = 1.5  # [ns] full width at half maximum
    divergence_urad: float = 35.0  # [urad] of the beam, full angle
    telescope_m: float = 0.8  # [m]
    optics_efficiency: float = 0.4  # [-]
    detector_efficiency: float = 0.15  # [-]
    timing_ps: float = 480.0  # [ps] of the detector and the clock for one photon, 1 sigma
    reflectance: float = 0.9  # [-] of the ground: 0.9 for snow
    air_transmission: float = 0.8  # [-] one way
    slope_deg: float = 1.0  # [deg] of the ground
    beams: int = 1  # [-]
    beam_spacing_km: float = 3.3  # [km] between them, across the flight

    def validate(self, where: str) -> None:
        _require(self.sensor in ALTIMETER_SENSORS, f"{where}.sensor must be one of {list(ALTIMETER_SENSORS)}")
        _in(self, where, "prf_hz", 0.0, 1.0e8, "Hz", above=True)
        _in(self, where, "output_hz", 0.0, 1.0e8, "Hz", above=True)
        _require(self.output_hz <= self.prf_hz, f"{where}.output_hz must not be more than prf_hz")
        _in(self, where, "pointing_arcsec", 0.0, 36000.0, "arcsec")
        _in(self, where, "orbit_error_cm", 0.0, 1.0e5, "cm")
        _in(self, where, "other_error_cm", 0.0, 1.0e5, "cm")
        _count(self, where, "repeat_turns", 1, 1000)
        _in(self, where, "rate_kbps", 0.0, 1.0e7, "kbit/s", above=True)
        _in(self, where, "frequency_ghz", 0.1, 300.0, "GHz")
        _in(self, where, "bandwidth_mhz", 0.0, 1.0e5, "MHz", above=True)
        _in(self, where, "pulse_us", 0.0, 1.0e5, "us", above=True)
        _in(self, where, "peak_power_w", 0.0, 1.0e6, "W", above=True)
        _in(self, where, "antenna_diameter_m", 0.01, 100.0, "m")
        _in(self, where, "antenna_efficiency", 0.0, 1.0, "-", above=True)
        _in(self, where, "noise_figure_db", 0.0, 50.0, "dB")
        _in(self, where, "losses_db", 0.0, 50.0, "dB")
        _in(self, where, "backscatter_db", -50.0, 60.0, "dB")
        _in(self, where, "wave_height_m", 0.0, 50.0, "m")
        _in(self, where, "wavelength_nm", 100.0, 20000.0, "nm")
        _in(self, where, "pulse_energy_uj", 0.0, 1.0e9, "uJ", above=True)
        _in(self, where, "pulse_ns", 0.0, 1.0e6, "ns", above=True)
        _in(self, where, "divergence_urad", 0.0, 1.0e5, "urad", above=True)
        _in(self, where, "telescope_m", 0.001, 100.0, "m")
        _in(self, where, "optics_efficiency", 0.0, 1.0, "-", above=True)
        _in(self, where, "detector_efficiency", 0.0, 1.0, "-", above=True)
        _in(self, where, "timing_ps", 0.0, 1.0e6, "ps")
        _in(self, where, "reflectance", 0.0, 1.0, "-", above=True)
        _in(self, where, "air_transmission", 0.0, 1.0, "-", above=True)
        _in(self, where, "slope_deg", 0.0, 80.0, "deg")
        _count(self, where, "beams", 1, 1000)
        _in(self, where, "beam_spacing_km", 0.0, 1000.0, "km")


@dataclass
class SpaceTargetConfig:
    """Another satellite or a piece of debris on a circular orbit, for a
    :class:`SurveillanceConfig` along a run."""

    name: str
    size_m: float = 1.0  # [m] the diameter of a sphere that is as bright
    altitude_km: float = 800.0  # [km] above the equator's radius
    inclination_deg: float = 98.0  # [deg]
    raan_deg: float = 0.0  # [deg] the right ascension of the ascending node, at the start of the run
    latitude_arg_deg: float = 0.0  # [deg] the angle from the node, at the start of the run

    def validate(self, where: str) -> None:
        problem = name_error("target", self.name)
        _require(problem is None, f"{where}: {problem}")
        where = f"{where}[{self.name}]"
        _in(self, where, "size_m", 0.0, 1.0e4, "m", above=True)
        _in(self, where, "altitude_km", 100.0, 1.0e6, "km")
        _in(self, where, "inclination_deg", 0.0, 180.0, "deg")
        _in(self, where, "raan_deg", -360.0, 360.0, "deg")
        _in(self, where, "latitude_arg_deg", -360.0, 360.0, "deg")


@dataclass
class SurveillanceConfig:
    """A camera that watches other satellites and debris in sunlight. The
    defaults of the camera are close to one detector of the Space-Based
    Visible sensor on the satellite MSX."""

    tracking: str = "hold"  # "hold": the camera keeps its direction, and targets make streaks; "follow": it turns with one
    aperture_mm: float = 150.0  # [mm]
    focal_length_mm: float = 450.0  # [mm]
    obscuration: float = 0.0  # [-] the diameter of the central obstruction over the aperture's
    transmission: float = 0.7  # [-] of the optics
    pixel_pitch_um: float = 27.0  # [um]
    pixels_across: int = 420  # [-] across the flight direction
    pixels_along: int = 420  # [-]
    center_nm: float = 700.0  # [nm] the middle of its band
    width_nm: float = 500.0  # [nm]
    quantum_efficiency: float = 0.28  # [-] the mean in the band
    energy_part: float = 0.5  # [-] of the light of a point that falls on its brightest pixel
    exposure_s: float = 0.4  # [s] of one frame
    frame_time_s: float = 1.0  # [s] from frame to frame
    frames: int = 1  # [-] that are added along the way of the target
    read_noise_e: float = 6.0  # [e-] rms
    dark_current_e_s: float = 18.0  # [e-/s] of a pixel
    full_well_e: float = 1.0e5  # [e-]
    bits: int = 12  # [-] for each pixel
    compression: float = 1.0  # [-] the data before over the data after
    snr: float = 6.0  # [-] the signal over noise that a detection needs
    sky_mag_arcsec2: float = 22.0  # [mag/arcsec^2] of the sky behind the targets
    min_limb_deg: float = 5.0  # [deg] the least angle of the line of sight over the Earth's limb
    min_sun_deg: float = 45.0  # [deg] the least angle from the Sun
    target_size_m: float = 3.0  # [m] the diameter of a sphere that is as bright as the target
    target_albedo: float = 0.175  # [-] the part of the light that it reflects
    target_range_km: float = 36000.0  # [km]
    target_phase_deg: float = 60.0  # [deg] at the target, between the Sun and the camera
    target_rate_arcsec_s: float = 15.0  # [arcsec/s] over the stars
    targets: list = field(default_factory=list)  # list[SpaceTargetConfig]

    def validate(self, where: str) -> None:
        _require(self.tracking in SURVEILLANCE_TRACKING, f"{where}.tracking must be one of {list(SURVEILLANCE_TRACKING)}")
        _in(self, where, "aperture_mm", 0.0, 2.0e4, "mm", above=True)
        _in(self, where, "focal_length_mm", 0.0, 1.0e6, "mm", above=True)
        _in(self, where, "obscuration", 0.0, 0.95, "-")
        _in(self, where, "transmission", 0.0, 1.0, "-", above=True)
        _in(self, where, "pixel_pitch_um", 0.0, 1000.0, "um", above=True)
        _count(self, where, "pixels_across", 1, 1000000)
        _count(self, where, "pixels_along", 1, 1000000)
        _in(self, where, "center_nm", 200.0, 5000.0, "nm")
        _in(self, where, "width_nm", 0.0, 5000.0, "nm", above=True)
        _require(self.width_nm < 2.0 * self.center_nm - 200.0, f"{where}: the band must begin above 100 nm")
        _in(self, where, "quantum_efficiency", 0.0, 1.0, "-", above=True)
        _in(self, where, "energy_part", 0.0, 1.0, "-", above=True)
        _in(self, where, "exposure_s", 0.0, 1.0e5, "s", above=True)
        _in(self, where, "frame_time_s", 0.0, 1.0e6, "s", above=True)
        _require(self.exposure_s <= self.frame_time_s, f"{where}.exposure_s must not be more than frame_time_s")
        _count(self, where, "frames", 1, 100000)
        _in(self, where, "read_noise_e", 0.0, 1.0e5, "e-")
        _in(self, where, "dark_current_e_s", 0.0, 1.0e9, "e-/s")
        _in(self, where, "full_well_e", 0.0, 1.0e10, "e-", above=True)
        _count(self, where, "bits", 1, 32)
        _in(self, where, "compression", 1.0, 1000.0, "-")
        _in(self, where, "snr", 0.1, 1000.0, "-")
        _in(self, where, "sky_mag_arcsec2", 0.0, 40.0, "mag/arcsec^2")
        _in(self, where, "min_limb_deg", 0.0, 90.0, "deg")
        _in(self, where, "min_sun_deg", 0.0, 180.0, "deg")
        _in(self, where, "target_size_m", 0.0, 1.0e4, "m", above=True)
        _in(self, where, "target_albedo", 0.0, 1.0, "-", above=True)
        _in(self, where, "target_range_km", 0.0, 1.0e7, "km", above=True)
        _in(self, where, "target_phase_deg", 0.0, 179.0, "deg")
        _in(self, where, "target_rate_arcsec_s", 0.0, 1.0e6, "arcsec/s")
        _require(isinstance(self.targets, list) and len(self.targets) <= MAX_TARGETS,
                 f"{where}.targets must hold at most {MAX_TARGETS} targets")
        for item in self.targets:
            _require(isinstance(item, SpaceTargetConfig), f"{where}.targets: each target must be an object")
            item.validate(f"{where}.targets")
        names = [item.name.casefold() for item in self.targets]
        _require(len(set(names)) == len(names), f"{where}.targets: the names must be unique, also without their case")


@dataclass
class UserPlaceConfig:
    """A place on the ground with users of a :class:`BroadbandConfig`."""

    name: str
    latitude_deg: float = 0.0  # [deg]
    longitude_deg: float = 0.0  # [deg]

    def validate(self, where: str) -> None:
        problem = name_error("place", self.name)
        _require(problem is None, f"{where}: {problem}")
        _in(self, f"{where}[{self.name}]", "latitude_deg", -90.0, 90.0, "deg")
        _in(self, f"{where}[{self.name}]", "longitude_deg", -180.0, 360.0, "deg")


@dataclass
class BroadbandConfig:
    """An antenna with several beams that sends to users on the ground. Its
    beams are a honeycomb around the look direction. The user terminal has
    the values that del Portillo et al. (2019) give for OneWeb."""

    frequency_ghz: float = 13.5  # [GHz] of the link to the users
    bandwidth_mhz: float = 1000.0  # [MHz] of the whole band, on one polarisation
    polarisations: int = 2  # [-] that carry signals of their own: 1 or 2
    colours: int = 4  # [-] one of BROADBAND_COLOURS: the parts into which the band is cut for neighbouring beams
    roll_off: float = 0.1  # [-] the part of the band that the edges of the signal's spectrum take
    rings: int = 2  # [-] of beams around the first one: 0 is one beam, 1 is 7, 2 is 19, 3 is 37
    beam_deg: float = 5.0  # [deg] the full width of a beam where its gain is 3 dB down
    spacing: float = 0.866  # [-] the angle between neighbouring beams over beam_deg
    antenna_efficiency: float = 0.6  # [-]
    sidelobe_db: float = -20.0  # [dB] the level of the first side lobes over the peak gain
    power_w: float = 2.5  # [W] that one beam sends
    losses_db: float = 2.5  # [dB] between the amplifier and the antenna, with the back-off
    terminal_g_t_db_k: float = 12.9  # [dB/K] the user terminal's gain over its noise temperature
    air_loss_db: float = 0.35  # [dB] of the air, straight up
    margin_db: float = 1.0  # [dB] kept for rain, and for a modem that is not ideal
    other_disturbance_db: float = 20.0  # [dB] the signal over the disturbances that are not from the same colour
    min_elevation_deg: float = 25.0  # [deg] of the spacecraft above the user's horizon
    user_mbps: float = 50.0  # [Mbit/s] that one user gets
    places: list = field(default_factory=list)  # list[UserPlaceConfig]

    def validate(self, where: str) -> None:
        _in(self, where, "frequency_ghz", 0.1, 300.0, "GHz")
        _in(self, where, "bandwidth_mhz", 0.0, 1.0e6, "MHz", above=True)
        _count(self, where, "polarisations", 1, 2)
        _require(self.colours in BROADBAND_COLOURS and not isinstance(self.colours, (bool, float)),
                 f"{where}.colours must be one of {list(BROADBAND_COLOURS)}")
        _in(self, where, "roll_off", 0.0, 1.0, "-")
        _count(self, where, "rings", 0, 6)
        _in(self, where, "beam_deg", 0.05, 60.0, "deg")
        _in(self, where, "spacing", 0.3, 3.0, "-")
        _require(self.rings * self.spacing * self.beam_deg < 90.0, f"{where}: the outer beams must be less than 90 deg from the "
                                                                   "look direction: use fewer rings or narrower beams")
        _in(self, where, "antenna_efficiency", 0.0, 1.0, "-", above=True)
        _in(self, where, "sidelobe_db", -30.0, -15.0, "dB")
        _in(self, where, "power_w", 0.0, 1.0e6, "W", above=True)
        _in(self, where, "losses_db", 0.0, 50.0, "dB")
        _in(self, where, "terminal_g_t_db_k", -50.0, 60.0, "dB/K")
        _in(self, where, "air_loss_db", 0.0, 50.0, "dB")
        _in(self, where, "margin_db", 0.0, 50.0, "dB")
        _in(self, where, "other_disturbance_db", 0.0, 100.0, "dB")
        _in(self, where, "min_elevation_deg", 0.0, 89.0, "deg")
        _in(self, where, "user_mbps", 0.0, 1.0e6, "Mbit/s", above=True)
        _require(isinstance(self.places, list) and len(self.places) <= MAX_PLACES,
                 f"{where}.places must hold at most {MAX_PLACES} places")
        for item in self.places:
            _require(isinstance(item, UserPlaceConfig), f"{where}.places: each place must be an object")
            item.validate(f"{where}.places")
        names = [item.name.casefold() for item in self.places]
        _require(len(set(names)) == len(names), f"{where}.places: the names must be unique, also without their case")


#: The kinds of payload, each with the record of its own values.
KIND_RECORDS = {"optical": OpticalConfig, "radar": RadarConfig, "infrared": InfraredConfig, "receiver": ReceiverConfig,
                "occultation": OccultationConfig, "altimeter": AltimeterConfig,
                "surveillance": SurveillanceConfig, "broadband": BroadbandConfig}
#: The version of the section that brought each kind: a file has the lowest one that its payloads need.
_KIND_SINCE = {"optical": 1, "radar": 2, "infrared": 3, "receiver": 4, "occultation": 5, "altimeter": 6, "surveillance": 7, "broadband": 8}
PAYLOAD_KINDS = tuple(KIND_RECORDS)
#: The records of a kind that are lists: (kind, field, the record of an item).
_KIND_LISTS = (("optical", "bands", OpticalBandConfig), ("infrared", "bands", InfraredBandConfig),
               ("receiver", "regions", TrafficRegionConfig), ("surveillance", "targets", SpaceTargetConfig),
               ("broadband", "places", UserPlaceConfig))


@dataclass
class PayloadConfig:
    """One payload and who carries it.

    Its look direction is that of ``equipment``, a camera or an antenna of
    the carrier's 3D model, else ``boresight_b``. ``along_b`` is the
    direction in the body frame that lies along the flight direction on the
    ground, across which a line of pixels or a beam is long.

    ``altitude_km`` and ``off_nadir_deg`` are the case that the design's
    numbers are for. The run has its own altitude and pointing."""

    name: str
    kind: str = "optical"  # one of PAYLOAD_KINDS
    spacecraft: list = field(default_factory=list)  # the names of its carriers; empty: every spacecraft
    equipment: str = ""  # a camera or an antenna of the carrier's 3D model; empty: boresight_b
    boresight_b: list = field(default_factory=lambda: [0.0, 0.0, 1.0])  # [-] the look direction without equipment
    along_b: list = field(default_factory=lambda: [1.0, 0.0, 0.0])  # [-] the flight direction
    altitude_km: float | None = None  # [km] above the equator's radius; None: the first carrier's mean altitude
    off_nadir_deg: float = 0.0  # [deg] to the right of the ground track; negative: to the left
    power_w: float = 0.0  # [W] while it works
    standby_power_w: float = 0.0  # [W] while it does not
    duty_cycle: float = 0.1  # [-] the part of an orbit in which it works
    optical: OpticalConfig | None = None  # of kind "optical"
    radar: RadarConfig | None = None  # of kind "radar"
    infrared: InfraredConfig | None = None  # of kind "infrared"
    receiver: ReceiverConfig | None = None  # of kind "receiver"
    occultation: OccultationConfig | None = None  # of kind "occultation"
    altimeter: AltimeterConfig | None = None  # of kind "altimeter"
    surveillance: SurveillanceConfig | None = None  # of kind "surveillance"
    broadband: BroadbandConfig | None = None  # of kind "broadband"

    @property
    def design(self):
        """The record of its kind."""
        return getattr(self, self.kind)

    def carriers(self, scenario) -> list:
        """The spacecraft of ``scenario`` that carry it."""
        return [sc for sc in scenario.spacecraft if not self.spacecraft or sc.name in self.spacecraft]

    def validate(self, scenario) -> None:
        problem = name_error("payload", self.name)
        _require(problem is None, problem or "")
        where = f"payloads.items[{self.name}]"
        _require(self.kind in PAYLOAD_KINDS, f"{where}.kind {self.kind!r} must be one of {PAYLOAD_KINDS}")
        names = [sc.name for sc in scenario.spacecraft]
        _require(isinstance(self.spacecraft, list) and all(name in names for name in self.spacecraft)
                 and len(set(self.spacecraft)) == len(self.spacecraft),
                 f"{where}.spacecraft must be names of this scenario's spacecraft {names}, each once")
        self._validate_direction(where, scenario)
        _in(self, where, "altitude_km", 0.0, 1.0e6, "km", above=True, optional=True)
        _in(self, where, "off_nadir_deg", -89.0, 89.0, "deg")
        _in(self, where, "power_w", 0.0, 1.0e5, "W")
        _in(self, where, "standby_power_w", 0.0, 1.0e5, "W")
        _in(self, where, "duty_cycle", 0.0, 1.0, "-")
        for kind, cls in KIND_RECORDS.items():
            record = getattr(self, kind)
            if kind == self.kind:
                _require(isinstance(record, cls), f"{where} is of kind {kind!r}: it needs the object {kind!r}")
                record.validate(f"{where}.{kind}")
            else:
                _require(record is None, f"{where} is of kind {self.kind!r}: remove its {kind!r}")

    def _validate_direction(self, where: str, scenario) -> None:
        _require(isinstance(self.equipment, str), f"{where}.equipment must be a name or empty")
        if self.equipment:
            for sc in self.carriers(scenario):
                items = sc.model.equipment if sc.model is not None else []
                _require(any(item.name == self.equipment and item.kind in ("camera", "antenna") for item in items),
                         f"{where}.equipment {self.equipment!r} is not a camera or an antenna of the 3D model of "
                         f"{sc.name!r}")
        for name in ("boresight_b", "along_b"):
            _require(_is_direction_vector(getattr(self, name)), f"{where}.{name} must be a non-zero, finite [x, y, z]")
        if not self.equipment:
            a, b = (_unit(getattr(self, name)) for name in ("boresight_b", "along_b"))
            _require(abs(sum(x * y for x, y in zip(a, b))) < 0.999,
                     f"{where}: along_b must not point along the look direction")


def _unit(vector) -> list[float]:
    norm = sum(float(v) ** 2 for v in vector) ** 0.5
    return [float(v) / norm for v in vector]


@dataclass
class PayloadsConfig:
    """The section: its version and the payloads."""

    version: int = PAYLOADS_VERSION
    items: list = field(default_factory=list)  # list[PayloadConfig]

    def payload(self, name: str) -> PayloadConfig | None:
        return next((item for item in self.items if item.name == name), None)

    def validate(self, scenario) -> None:
        _require(self.version == PAYLOADS_VERSION, f"payloads.version must be {PAYLOADS_VERSION}, got {self.version!r}")
        _require(isinstance(self.items, list) and len(self.items) <= MAX_PAYLOADS,
                 f"payloads.items must be a list of at most {MAX_PAYLOADS} payloads")
        for item in self.items:
            _require(isinstance(item, PayloadConfig), "each payload must be an object")
            item.validate(scenario)
        names = [item.name.casefold() for item in self.items]  # they name output files
        _require(len(set(names)) == len(names), "the names of the payloads must be unique, also without their case")


def of(scenario) -> list:
    """The payloads of ``scenario``, or none."""
    section = getattr(scenario, "payloads", None)
    return section.items if section is not None else []


def _migrated(data: dict, where: str) -> dict:
    """The section's JSON in the version of this app."""
    version = data.get("version", PAYLOADS_VERSION)
    _require(isinstance(version, int) and not isinstance(version, bool) and 1 <= version,
             f"{where}.version must be a whole number from 1")
    _require(version <= PAYLOADS_VERSION, f"{where}.version {version} is newer than this app reads "
                                          f"({PAYLOADS_VERSION}): update SpaceMissionStudio to open the file")
    data["version"] = PAYLOADS_VERSION
    return data


def from_dict(data, where: str, record, records, fields_of) -> PayloadsConfig:
    """The section read from its JSON object, with the scenario loader's
    record builders (``schema.operations.from_dict``)."""
    data = _migrated(fields_of(data, where), where)
    items = data.pop("items", [])
    if not isinstance(items, list):
        raise _StructureError(f"{where}.items must be a list ([...])")
    data["items"] = [_item(item, f"{where}.items[{index}]", record, records, fields_of)
                     for index, item in enumerate(items)]
    return record(PayloadsConfig, data, where)


def _item(data, where: str, record, records, fields_of) -> PayloadConfig:
    data = fields_of(data, where)
    for kind, cls in KIND_RECORDS.items():
        if data.get(kind) is None:
            continue
        own = fields_of(data[kind], f"{where}.{kind}")
        for list_kind, name, item_cls in _KIND_LISTS:
            if list_kind == kind and name in own:
                own[name] = records(item_cls, own[name], f"{where}.{kind}.{name}")
        data[kind] = record(cls, own, f"{where}.{kind}")
    return record(PayloadConfig, data, where)


def compact(section: dict) -> dict:
    """The saved form of the section (``dataclasses.asdict``): without the
    records of other kinds and the values that are not given, in the lowest
    version that has its kinds, so that an earlier app opens it too."""
    items = []
    for item in section["items"]:
        item = {key: value for key, value in item.items() if value is not None}
        for kind in KIND_RECORDS:
            if kind in item:
                item[kind] = _given(item[kind])
        items.append(item)
    return {"version": max((_KIND_SINCE.get(item["kind"], PAYLOADS_VERSION) for item in items), default=1), "items": items}


def _given(value):
    """``value`` without the entries of its objects that are None."""
    if isinstance(value, dict):
        return {key: _given(inner) for key, inner in value.items() if inner is not None}
    return [_given(inner) for inner in value] if isinstance(value, list) else value


def references(section: PayloadsConfig | None, name: str) -> list[str]:
    """The paths of the payloads that name the spacecraft ``name``."""
    return [f"payloads.items[{index}] ({item.name!r}).spacecraft" for index, item in
            enumerate(section.items if section is not None else []) if name in item.spacecraft]


def rename(section: PayloadsConfig | None, old_name: str, new_name: str) -> int:
    """The payloads follow a renamed spacecraft; returns how many changed."""
    changed = [item for item in (section.items if section is not None else []) if old_name in item.spacecraft]
    for item in changed:
        item.spacecraft = [new_name if name == old_name else name for name in item.spacecraft]
    return len(changed)
