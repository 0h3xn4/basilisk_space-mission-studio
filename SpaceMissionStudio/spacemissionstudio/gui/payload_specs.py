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
"""The rows of a payload's form (:mod:`gui.payload_editor`): the values that
every kind shares, and those of each kind (decision PAY-1)."""

from __future__ import annotations

from dataclasses import dataclass

from ..schema import payloads as schema
from .operations_inputs import Spec

#: The kinds in the order of the Add menu, and in the list.
KIND_LABELS = (("optical", "Camera (sunlight)"), ("infrared", "Thermal infrared camera"), ("radar", "Imaging radar (SAR)"),
               ("receiver", "Signal receiver"), ("occultation", "Weather profiles from GNSS (radio occultation)"))
#: What a new payload of a kind is named after.
NOUNS = {"optical": "camera", "infrared": "infrared", "radar": "radar", "receiver": "receiver", "occultation": "profiler"}
#: The shared values of a new payload that are not the defaults of the record.
NEW: dict[str, dict] = {
    "infrared": {"power_w": 60.0, "standby_power_w": 45.0, "duty_cycle": 0.5},
    "radar": {"off_nadir_deg": 30.0, "power_w": 1500.0, "standby_power_w": 100.0, "duty_cycle": 0.03},
    "receiver": {"power_w": 8.0, "standby_power_w": 1.0, "duty_cycle": 1.0},
    "occultation": {"power_w": 30.0, "standby_power_w": 5.0, "duty_cycle": 1.0},
}
#: Several entries of the Add menu for one kind: (label, noun, the values of its record that are not the defaults).
STARTS: dict[str, tuple] = {
    "receiver": (
        ("Receiver for ships (AIS)", "ships", {}),
        ("Receiver for aircraft (ADS-B)", "aircraft", {
            "frequency_mhz": 1090.0, "tx_power_w": 125.0, "message_ms": 0.12, "message_bits": 112, "interval_s": 0.16,
            "channels": 1, "overlap": 2.0, "rx_gain_dbi": 11.0, "beam_deg": 33.0, "noise_k": 400.0, "bandwidth_khz": 2600.0,
            "snr_db": 9.0, "losses_db": 0.5, "density_per_mkm2": 20.0}),
        ("Receiver for devices on the ground (IoT)", "devices", {
            "frequency_mhz": 868.0, "tx_power_w": 0.025, "message_ms": 682.0, "message_bits": 200, "interval_s": 3600.0,
            "channels": 8, "overlap": 2.0, "rx_gain_dbi": 5.0, "beam_deg": 90.0, "noise_k": 400.0, "bandwidth_khz": 125.0,
            "snr_db": -20.0, "losses_db": 3.0, "density_per_mkm2": 1000.0})),
}


def add_entries() -> list[tuple[str, str, str, dict]]:
    """The entries of the Add menu: (kind, label, noun, the values of its record that are not the defaults)."""
    return [(kind, *start) for kind, label in KIND_LABELS for start in STARTS.get(kind, ((label, NOUNS[kind], {}),))]


SCAN_LABELS = (("line", "Line scan (the flight makes the image)"), ("frame", "Frames (one picture at a time)"))
DETECTOR_LABELS = (("photon", "Cooled (counts photons)"), ("bolometer", "Uncooled (microbolometer)"))
RADAR_LABELS = (("strip", "Strip (the beam stays at its angle)"), ("spotlight", "Spotlight (the beam follows a scene)"))


ANTENNA_LABELS = (("both", "Ahead and behind"), ("fore", "Ahead only (they rise)"), ("aft", "Behind only (they set)"))


def _frame(value_of) -> bool:
    return value_of("optical.scan") == "frame"


def _infrared_frame(value_of) -> bool:
    return value_of("infrared.scan") == "frame"


def _cooled(value_of) -> bool:
    return value_of("infrared.detector") == "photon"


def _uncooled(value_of) -> bool:
    return value_of("infrared.detector") == "bolometer"


def _strip(value_of) -> bool:
    return value_of("radar.mode") == "strip"


def _spotlight(value_of) -> bool:
    return value_of("radar.mode") == "spotlight"


CARRIER = (
    Spec("name", "Name", "text", "The name of the payload, for the command line and its files."),
    Spec("spacecraft", "Carried by", "checks", "The spacecraft that carry it. None ticked: every spacecraft.",
         names="spacecraft"),
    Spec("equipment", "Mounted equipment", "names", "A camera or an antenna of the 3D model, for its look direction.",
         names="equipment", blank="(none: the look direction below)"),
    Spec("boresight_b", "Look direction [-] (body frame)", "vector", "Used when no equipment is given.", decimals=4,
         step=0.1, when=lambda value_of: not value_of("equipment")),
    Spec("along_b", "Flight direction [-] (body frame)", "vector", "The body direction that lies along the flight "
         "direction on the ground. A line of pixels, or the strip of a radar, is across it.", decimals=4, step=0.1),
    Spec("", "Design case", "title"),
    Spec("altitude_km", "Altitude [km]", "number", "Not ticked: the mean altitude of the first carrier's orbit.",
         optional=True, low=0.001, high=1.0e6, decimals=3, step=10.0),
    Spec("off_nadir_deg", "Angle off nadir [deg]", "number", "To the right of the flight direction; negative: to the "
         "left.", low=-89.0, high=89.0, decimals=2),
    Spec("power_w", "Power at work [W]", "number", "What it draws while it works.", low=0.0, high=1.0e5, decimals=1,
         step=10.0),
    Spec("standby_power_w", "Power in standby [W]", "number", "What it draws the rest of the time.", low=0.0, high=1.0e5,
         decimals=1, step=10.0),
    Spec("duty_cycle", "Duty cycle [-]", "number", "The part of an orbit in which it works: 0.1 is 10 %.", low=0.0,
         high=1.0, decimals=4, step=0.05),
)

OPTICAL = (
    Spec("", "Camera", "title"),
    Spec("optical.scan", "How it takes images", "choice", "A line scanner has lines of pixels across the flight "
         "direction. A frame camera has a rectangle of pixels.", choices=SCAN_LABELS),
    Spec("optical.aperture_mm", "Aperture", "number", "The diameter of the entrance pupil.", low=0.01, high=2.0e4,
         decimals=2, step=10.0, suffix="mm"),
    Spec("optical.focal_length_mm", "Focal length", "number", "A longer one gives smaller pixels on the ground and a "
         "narrower strip.", low=0.01, high=1.0e6, decimals=2, step=10.0, suffix="mm"),
    Spec("optical.obscuration", "Central obstruction [-]", "number", "The diameter of the secondary mirror over the "
         "aperture's: 0 for a lens.", low=0.0, high=0.95, decimals=3, step=0.05),
    Spec("optical.transmission", "Transmission [-]", "number", "Of the optics with the filter.", low=0.001, high=1.0,
         decimals=3, step=0.05),
    Spec("optical.pixel_pitch_um", "Pixel pitch", "number", "The distance from pixel to pixel. A band can have its own.",
         low=0.01, high=1000.0, decimals=3, suffix="µm"),
    Spec("optical.pixels_across", "Pixels across [-]", "int", "In a line, across the flight direction.", low=1,
         high=1000000, step=100),
    Spec("optical.pixels_along", "Pixels along [-]", "int", "Of a frame, along the flight direction.", low=1,
         high=1000000, step=100, when=_frame),
    Spec("optical.integration_ms", "Integration time [ms]", "number", "In which one stage takes light. Not ticked: the "
         "time in which the image moves by one pixel. A frame camera needs it.", optional=True, low=0.0001, high=1.0e6,
         decimals=4, step=0.1),
    Spec("optical.rate_error_deg_s", "Rate error [deg/s]", "number", "What the pointing turns too much while the pixels "
         "take light.", low=0.0, high=10.0, decimals=6, step=0.001),
    Spec("optical.read_noise_e", "Read noise", "number", "Root mean square, once for each value.", low=0.0, high=1.0e5,
         decimals=2, suffix="e⁻"),
    Spec("optical.dark_current_e_s", "Dark current", "number", "Of a pixel, at the detector's temperature.", low=0.0,
         high=1.0e9, decimals=3, step=10.0, suffix="e⁻/s"),
    Spec("optical.full_well_e", "Full well", "number", "The most electrons that a pixel holds.", low=1.0, high=1.0e10,
         decimals=0, step=1000.0, suffix="e⁻"),
    Spec("optical.bits", "Bits of a pixel [-]", "int", "Of the converter.", low=1, high=32),
    Spec("optical.compression", "Compression [-]", "number", "The data before over the data after: 1 is none.", low=1.0,
         high=1000.0, decimals=2, step=0.5),
    Spec("optical.min_sun_elevation_deg", "Lowest Sun [deg]", "number", "The elevation of the Sun at the place, for a "
         "picture. A lower Sun gives none.", low=-90.0, high=90.0, decimals=1, step=5.0),
)

INFRARED = (
    Spec("", "Infrared camera", "title"),
    Spec("infrared.scan", "How it takes images", "choice", "A line scanner has lines of pixels across the flight "
         "direction. A frame camera has a rectangle of pixels.", choices=SCAN_LABELS),
    Spec("infrared.aperture_mm", "Aperture", "number", "The diameter of the entrance pupil.", low=0.01, high=2.0e4,
         decimals=2, step=10.0, suffix="mm"),
    Spec("infrared.focal_length_mm", "Focal length", "number", "A longer one gives smaller pixels on the ground and a "
         "narrower strip.", low=0.01, high=1.0e6, decimals=2, step=10.0, suffix="mm"),
    Spec("infrared.obscuration", "Central obstruction [-]", "number", "The diameter of the secondary mirror over the "
         "aperture's: 0 for a lens.", low=0.0, high=0.95, decimals=3, step=0.05),
    Spec("infrared.transmission", "Transmission [-]", "number", "Of the optics with the filter. The rest radiates by "
         "itself, as warm as the optics.", low=0.001, high=1.0, decimals=3, step=0.05),
    Spec("infrared.pixel_pitch_um", "Pixel pitch", "number", "The distance from pixel to pixel.", low=0.01, high=1000.0,
         decimals=3, suffix="µm"),
    Spec("infrared.pixels_across", "Pixels across [-]", "int", "In a line, across the flight direction.", low=1,
         high=1000000, step=100),
    Spec("infrared.pixels_along", "Pixels along [-]", "int", "Of a frame, along the flight direction.", low=1,
         high=1000000, step=100, when=_infrared_frame),
    Spec("infrared.bits", "Bits of a pixel [-]", "int", "Of the converter.", low=1, high=32),
    Spec("infrared.compression", "Compression [-]", "number", "The data before over the data after: 1 is none.", low=1.0,
         high=1000.0, decimals=2, step=0.5),
    Spec("", "Detector", "title"),
    Spec("infrared.detector", "Kind of detector", "choice", "A cooled one is more sensitive and faster. An uncooled one "
         "needs no cooler.", choices=DETECTOR_LABELS),
    Spec("infrared.detector_k", "Detector temperature [K]", "number", "That the cooler holds. A warmer one has more dark "
         "current.", low=1.0, high=400.0, decimals=2, step=5.0, when=_cooled),
    Spec("infrared.dark_current_e_s", "Dark current", "number", "Of a pixel. Not ticked: that of a good HgCdTe detector at "
         "its temperature.", optional=True, low=0.0, high=1.0e15, decimals=0, step=1.0e6, suffix="e⁻/s", when=_cooled),
    Spec("infrared.integration_ms", "Integration time [ms]", "number", "Of one read. Not ticked: the time that fills half "
         "of the full well, at most the line time.", optional=True, low=0.0001, high=1.0e6, decimals=4, step=0.1,
         when=_cooled),
    Spec("infrared.read_noise_e", "Read noise", "number", "Root mean square, of one read.", low=0.0, high=1.0e6,
         decimals=1, step=100.0, suffix="e⁻", when=_cooled),
    Spec("infrared.full_well_e", "Full well", "number", "The most electrons that a pixel holds.", low=1.0, high=1.0e12,
         decimals=0, step=1.0e6, suffix="e⁻", when=_cooled),
    Spec("infrared.optics_k", "Temperature of the optics [K]", "number", "Warm optics radiate onto the detector.", low=1.0,
         high=400.0, decimals=1, step=10.0, when=_cooled),
    Spec("infrared.cold_load_w", "Heat to the cooler [W]", "number", "That the cooler takes from the detector and its "
         "surroundings.", low=0.0, high=1000.0, decimals=3, step=0.1, when=_cooled),
    Spec("infrared.reject_k", "Radiator of the cooler [K]", "number", "Where the cooler gives its heat to. The thermal "
         "model has its temperature.", low=100.0, high=400.0, decimals=1, step=5.0, when=_cooled),
    Spec("infrared.cooler_efficiency", "Cooler efficiency [-]", "number", "A part of Carnot's limit: 0.03 to 0.15 for small "
         "coolers.", low=0.001, high=1.0, decimals=3, step=0.01, when=_cooled),
    Spec("infrared.netd_mk", "NEdT of the datasheet", "number", "From 8 to 14 µm, for a scene of 300 K.", low=0.01,
         high=1.0e4, decimals=2, step=5.0, suffix="mK", when=_uncooled),
    Spec("infrared.netd_f_number", "At the f-number [-]", "number", "Of the lens in the datasheet.", low=0.1, high=100.0,
         decimals=2, step=0.1, when=_uncooled),
    Spec("infrared.time_constant_ms", "Time constant [ms]", "number", "In which the detector follows the light.",
         low=0.001, high=1.0e4, decimals=2, step=1.0, when=_uncooled),
    Spec("", "Ground", "title"),
    Spec("infrared.scene_k", "Ground temperature [K]", "number", "For which the smallest temperature difference counts.",
         low=100.0, high=1000.0, decimals=1, step=10.0),
    Spec("infrared.background_k", "Variation of the ground [K]", "number", "From pixel to pixel, root mean square. It can "
         "hide a small fire.", low=0.0, high=100.0, decimals=2, step=0.5),
    Spec("infrared.fire_k", "Fire temperature [K]", "number", "For the smallest fire. A grass fire has about 800 K.",
         low=300.0, high=3000.0, decimals=0, step=50.0),
)

RADAR = (
    Spec("", "Radar", "title"),
    Spec("radar.mode", "How it takes images", "choice", "A spotlight image is finer, and each one is a separate scene.",
         choices=RADAR_LABELS),
    Spec("radar.scene_length_km", "Length of a scene [km]", "number", "Along the flight direction.", low=0.01, high=1.0e4,
         decimals=2, when=_spotlight),
    Spec("radar.steering_deg", "Turn of the beam [deg]", "number", "To each side along the flight, while it follows a scene.",
         low=0.0, high=60.0, decimals=3, step=0.1, when=_spotlight),
    Spec("radar.frequency_ghz", "Frequency", "number", "Of the carrier. X band is about 9.65 GHz, C band 5.4 GHz.",
         low=0.1, high=100.0, decimals=4, step=0.1, suffix="GHz"),
    Spec("radar.bandwidth_mhz", "Bandwidth", "number", "Of a pulse. A wider one is finer across the flight, and noisier.",
         low=0.001, high=5000.0, decimals=3, step=10.0, suffix="MHz"),
    Spec("radar.antenna_length_m", "Antenna length [m]", "number", "Along the flight. A shorter one is finer in a strip.",
         low=0.1, high=100.0, decimals=3, step=0.1),
    Spec("radar.antenna_height_m", "Antenna height [m]", "number", "Across it. A lower one gives a wider strip.", low=0.05,
         high=100.0, decimals=3, step=0.1),
    Spec("radar.antenna_efficiency", "Antenna efficiency [-]", "number", "Its gain over the one that its whole area could "
         "have.", low=0.001, high=1.0, decimals=3, step=0.05),
    Spec("radar.peak_power_w", "Peak power [W]", "number", "Radiated in a pulse.", low=0.001, high=1.0e6, decimals=1,
         step=100.0),
    Spec("radar.pulse_duty", "Pulse duty [-]", "number", "The part of the time in which it sends, while it works: 0.1 is "
         "10 %.", low=0.0001, high=0.5, decimals=4, step=0.01),
    Spec("radar.prf_hz", "Pulse repetition", "number", "Not ticked: the lowest one at which all echoes of the strip arrive "
         "between two pulses.", optional=True, low=1.0, high=1.0e6, decimals=1, step=100.0, suffix="Hz"),
    Spec("radar.processed_doppler_hz", "Processed Doppler", "number", "The Doppler bandwidth of a strip. Not ticked: the "
         "whole beam of the antenna.", optional=True, low=1.0, high=1.0e6, decimals=1, step=100.0, suffix="Hz", when=_strip),
    Spec("radar.weighting", "Weighting [-]", "number", "The first number of the Hamming window of the processing: 1 is no "
         "window, 0.6 is less sharp with weaker side lobes.", low=0.5, high=1.0, decimals=3, step=0.05),
    Spec("radar.noise_figure_db", "Noise figure", "number", "Of the receiver.", low=0.0, high=30.0, decimals=2, step=0.5,
         suffix="dB"),
    Spec("radar.losses_db", "Losses", "number", "Of the electronics, the air and the processing, both ways together.",
         low=0.0, high=30.0, decimals=2, step=0.5, suffix="dB"),
    Spec("radar.temperature_k", "Noise temperature [K]", "number", "Of what the antenna sees: 290 K for the ground.",
         low=1.0, high=1.0e4, decimals=1, step=10.0),
    Spec("radar.channels", "Channels [-]", "int", "The polarisations that it receives at the same time.", low=1, high=4),
    Spec("radar.bits", "Bits of a number [-]", "int", "Of the converter. A sample has two numbers.", low=1, high=32),
    Spec("radar.oversampling", "Oversampling [-]", "number", "The sampling rate over the bandwidth.", low=1.0, high=10.0,
         decimals=3, step=0.05),
    Spec("radar.compression", "Compression [-]", "number", "The data before over the data after: 8 bits to 4 is 2.",
         low=1.0, high=1000.0, decimals=2, step=0.5),
)

RECEIVER = (
    Spec("", "Signals", "title"),
    Spec("receiver.frequency_mhz", "Frequency", "number", "162 MHz for ships, 1090 MHz for aircraft.", low=1.0, high=1.0e5,
         decimals=3, step=1.0, suffix="MHz"),
    Spec("receiver.tx_power_w", "Transmitter power [W]", "number", "Of one ship, aircraft or device.", low=0.0001,
         high=1.0e6, decimals=4, step=1.0),
    Spec("receiver.tx_gain_dbi", "Transmitter antenna gain", "number", "Towards the spacecraft.", low=-50.0, high=80.0,
         decimals=2, step=0.5, suffix="dBi"),
    Spec("receiver.message_ms", "Length of a message [ms]", "number", "The time that it takes.", low=0.0001, high=1.0e6,
         decimals=4, step=1.0),
    Spec("receiver.message_bits", "Bits of a message [-]", "int", "For the data rate.", low=1, high=10000000),
    Spec("receiver.interval_s", "Time between messages [s]", "number", "Of one transmitter, in the mean.", low=0.0001,
         high=1.0e7, decimals=4, step=1.0),
    Spec("receiver.channels", "Channels [-]", "int", "The frequencies that the transmitters share. A message collides only "
         "with those on its own.", low=1, high=100000),
    Spec("receiver.overlap", "Overlap [-]", "number", "The time in which another message hits one, over the length of a "
         "message: 1 for messages in common slots, 2 for messages at any time, 1.6 for ships seen from orbit.", low=1.0,
         high=2.0, decimals=2, step=0.1),
    Spec("receiver.density_per_mkm2", "Transmitters per million km² [-]", "number", "Spread evenly over the globe. Regions "
         "with more follow in the table.", low=0.0, high=1.0e9, decimals=2, step=10.0),
    Spec("", "Receiver", "title"),
    Spec("receiver.rx_gain_dbi", "Antenna gain", "number", "In the whole beam.", low=-50.0, high=80.0, decimals=2, step=0.5,
         suffix="dBi"),
    Spec("receiver.beam_deg", "Beam width [deg]", "number", "From edge to edge. 180 deg sees everything below.", low=0.1,
         high=180.0, decimals=2, step=5.0),
    Spec("receiver.min_elevation_deg", "Lowest elevation [deg]", "number", "Of the spacecraft above the horizon of the "
         "transmitter.", low=0.0, high=89.0, decimals=2, step=1.0),
    Spec("receiver.noise_k", "Noise temperature [K]", "number", "Of the system: the antenna and the receiver.", low=1.0,
         high=1.0e6, decimals=1, step=50.0),
    Spec("receiver.bandwidth_khz", "Bandwidth", "number", "In which the noise counts.", low=0.001, high=1.0e6, decimals=3,
         step=5.0, suffix="kHz"),
    Spec("receiver.snr_db", "Signal over noise", "number", "That a message needs. It is below 0 for LoRa.", low=-50.0,
         high=50.0, decimals=2, step=0.5, suffix="dB"),
    Spec("receiver.losses_db", "Losses", "number", "Polarisation, air and cables.", low=0.0, high=50.0, decimals=2,
         step=0.5, suffix="dB"),
    Spec("receiver.separable", "Messages at the same time [-]", "int", "That the receiver can tell apart: 1 loses each "
         "message that another one overlaps.", low=1, high=100),
)

OCCULTATION = (
    Spec("", "Navigation satellites", "title"),
    Spec("occultation.gps", "GPS", "bool", "24 satellites, in the slots of the GPS performance standard."),
    Spec("occultation.galileo", "Galileo", "bool", "24 satellites, in the slots of its reference constellation."),
    Spec("occultation.glonass", "GLONASS", "bool", "24 satellites, in the slots of its interface document."),
    Spec("occultation.beidou", "BeiDou", "bool", "The 24 satellites in medium orbits. Their places in the orbits are not "
         "published, so only the number of profiles counts."),
    Spec("", "Receiver", "title"),
    Spec("occultation.antennas", "Antennas", "choice", "Along the flight direction, towards the horizon.",
         choices=ANTENNA_LABELS),
    Spec("occultation.azimuth_deg", "Half width of the view [deg]", "number", "To each side of the flight direction.",
         low=1.0, high=90.0, decimals=1, step=5.0),
    Spec("occultation.top_km", "Highest point [km]", "number", "Where a profile begins, or ends when the satellite rises.",
         low=0.1, high=300.0, decimals=1, step=5.0),
    Spec("occultation.bottom_km", "Lowest point [km]", "number", "Where it ends. Real receivers often lose the signal in the "
         "lowest kilometres.", low=0.0, high=300.0, decimals=1, step=1.0),
    Spec("occultation.rate_kbps", "Data of one profile [kbit/s]", "number", "While it is measured.", low=0.001,
         high=1.0e6, decimals=3, step=10.0),
)

#: The rows of each kind's own record.
FORMS = {"optical": OPTICAL, "infrared": INFRARED, "radar": RADAR, "receiver": RECEIVER, "occultation": OCCULTATION}


@dataclass(frozen=True)
class ListColumn:
    """A column of a list's table. ``kind``: "text", "number", "int" or "optional" (a number, or empty for none)."""

    header: str
    field: str
    tip: str
    kind: str = "number"


@dataclass(frozen=True)
class ListSpec:
    """A list in a kind's record, shown as a table. ``new`` is a new row without its name. ``needed``: at
    least one row must be there."""

    field: str
    title: str
    noun: str
    record: type
    columns: tuple
    new: tuple
    needed: bool = False


#: The lists of each kind's own record.
LISTS = {
    "optical": (ListSpec("bands", "Bands", "band", schema.OpticalBandConfig, (
        ListColumn("Name", "name", "The band's name.", "text"),
        ListColumn("Middle [nm]", "center_nm", "The wavelength in the middle of the band."),
        ListColumn("Width [nm]", "width_nm", "The width of the band."),
        ListColumn("Radiance [W/(m² sr µm)]", "radiance_w_m2_sr_um", "The light at the camera for which the "
                   "signal-to-noise ratio counts."),
        ListColumn("Quantum efficiency", "quantum_efficiency", "The electrons for each photon that reaches the pixel."),
        ListColumn("Pixel [µm]", "pixel_pitch_um", "The pixel pitch of this band. Empty: the camera's.", "optional"),
        ListColumn("Stages", "tdi_stages", "The lines that add up the light of one place (TDI): 1 is none.", "int"),
    ), ("665", "30", "100", "0.7", "", "1"), needed=True),),
    "infrared": (ListSpec("bands", "Bands", "band", schema.InfraredBandConfig, (
        ListColumn("Name", "name", "The band's name.", "text"),
        ListColumn("Middle [µm]", "center_um", "The wavelength in the middle of the band."),
        ListColumn("Width [µm]", "width_um", "The width of the band."),
        ListColumn("Quantum efficiency", "quantum_efficiency", "The electrons for each photon that reaches the pixel. An "
                   "uncooled detector does not use it."),
        ListColumn("Reads", "reads", "The values of one place that are averaged: 1 is one.", "int"),
    ), ("10.9", "0.6", "0.6", "1"), needed=True),),
    "receiver": (ListSpec("regions", "Regions with more transmitters", "region", schema.TrafficRegionConfig, (
        ListColumn("Name", "name", "The region's name.", "text"),
        ListColumn("Latitude [deg]", "latitude_deg", "Of its middle, north positive."),
        ListColumn("Longitude [deg]", "longitude_deg", "Of its middle, east positive."),
        ListColumn("Radius [km]", "radius_km", "Along the ground. The transmitters are spread evenly in it."),
        ListColumn("Transmitters", "transmitters", "In the region, over the even spread."),
    ), ("0", "0", "300", "500")),),
}
