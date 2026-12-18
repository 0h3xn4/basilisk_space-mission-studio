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

"""Radio links between two terminals in the scenario file (schema 11,
decision XL-1): a crosslink between two spacecraft, a downlink from a
spacecraft to a ground station, or an uplink from a station to a
spacecraft. ``schema.scenario`` re-exports every name (audit CQ-08).

A link is evaluated after the run from the recorded positions and
velocities (``engine.links``): range, range rate, one-way light time,
Doppler shift and its rate, line of sight past the central body and the
listed third bodies, the link margin with fixed antenna gains, and the
data volume sent while the link closes. Nothing here changes the
simulation itself.

The idea comes from the communication links of NASA's 42 simulator
(``Inp_CommLink.txt``); the equations are the textbook ones
(docs/models/link-data-and-power.md, "Links between two terminals"). No
42 code or data is used (NOSA 1.3, decision I42-L).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .base import _is_finite_number, _require, name_error

#: What a link is, from what its two ends are (``LinkConfig.kind``).
LINK_KINDS = ("crosslink", "downlink", "uplink")
#: The first part of every series a link records: ``link.<name>.<field>``.
SERIES_PREFIX = "link"


@dataclass
class LinkConfig:
    """One radio link from a transmitter to a receiver; each end is a
    spacecraft or a ground station of the scenario, and at least one is a
    spacecraft. The antennas are taken as pointed at each other: their
    gains are fixed (no pattern, no pointing loss). A ground end sees the
    other end only above its own ``min_elevation_deg`` (the geodetic
    horizon, as a pass); the central body, as a sphere of its equatorial
    radius raised by ``grazing_altitude_km``, blocks a crosslink's line of
    sight, and each body of ``occulting_bodies`` blocks every link."""

    name: str
    transmitter: str  # the spacecraft or ground station that sends
    receiver: str  # the spacecraft or ground station that receives
    frequency_hz: float = 2.2e9  # [Hz] carrier frequency, as transmitted
    tx_power_w: float = 1.0  # [W] transmitter RF output power
    tx_antenna_gain_dbi: float = 0.0  # [dBi] transmit antenna gain toward the receiver
    rx_antenna_gain_dbi: float = 0.0  # [dBi] receive antenna gain toward the transmitter
    system_noise_temp_k: float = 290.0  # [K] receiver system noise temperature
    data_rate_bps: float = 1.0e5  # [bit/s] data rate while the link closes
    implementation_loss_db: float = 2.0  # [dB] combined polarization, cable and implementation loss
    required_ebno_db: float = 6.0  # [dB] required Eb/N0 for the modulation and coding
    # Correct the geometry for the one-way light time: the receiver at the
    # sample's time, the transmitter where it was when the signal left it.
    light_time: bool = True
    # [km] the central body blocks a line of sight that passes lower than
    # this above its equatorial radius (an allowance for the atmosphere).
    grazing_altitude_km: float = 0.0
    # Third bodies that also block the line of sight, as spheres of their
    # equatorial radius: each must be one of gravity.third_body_perturbers
    # (the run records only their ephemerides), e.g. ["moon"].
    occulting_bodies: list = field(default_factory=list)

    def kind(self, spacecraft_names) -> str:
        """``"crosslink"``, ``"downlink"`` or ``"uplink"`` (:data:`LINK_KINDS`)."""
        names = set(spacecraft_names)
        if self.transmitter in names and self.receiver in names:
            return "crosslink"
        return "downlink" if self.transmitter in names else "uplink"

    def validate(self, spacecraft_names, station_names, third_bodies, radii) -> None:
        """Checks the link against the scenario's spacecraft and station
        names, its third bodies and ``radii``, the bodies whose radius the
        app knows (``constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM``)."""
        where = f"links[{self.name}]"
        problem = name_error("link", self.name)
        _require(problem is None, problem or "")
        terminals = list(spacecraft_names) + list(station_names)
        for end in ("transmitter", "receiver"):
            value = getattr(self, end)
            _require(isinstance(value, str) and value in terminals,
                     f"{where}.{end} {value!r} is not one of this scenario's spacecraft or ground stations "
                     f"{sorted(terminals)}")
        _require(self.transmitter != self.receiver, f"{where}: the transmitter and the receiver are the same terminal")
        _require(self.transmitter in spacecraft_names or self.receiver in spacecraft_names,
                 f"{where}: a link between two ground stations is not simulated; one end must be a spacecraft")
        _require(_is_finite_number(self.frequency_hz) and 1.0e6 <= self.frequency_hz <= 1.0e12,
                 f"{where}.frequency_hz must be in [1e6, 1e12] Hz -- check for a units mixup (MHz or GHz)")
        _require(_is_finite_number(self.tx_power_w) and 0.0 < self.tx_power_w <= 1.0e4,
                 f"{where}.tx_power_w must be in (0, 1e4] W -- check for a units mixup (e.g. mW instead of W)")
        for name in ("tx_antenna_gain_dbi", "rx_antenna_gain_dbi"):
            value = getattr(self, name)
            _require(_is_finite_number(value) and -50.0 <= value <= 100.0, f"{where}.{name} must be in [-50, 100] dBi")
        _require(_is_finite_number(self.system_noise_temp_k) and self.system_noise_temp_k > 0,
                 f"{where}.system_noise_temp_k must be > 0 K")
        _require(_is_finite_number(self.data_rate_bps) and self.data_rate_bps > 0,
                 f"{where}.data_rate_bps must be > 0 bit/s")
        _require(_is_finite_number(self.implementation_loss_db) and self.implementation_loss_db >= 0,
                 f"{where}.implementation_loss_db must be >= 0 dB")
        _require(_is_finite_number(self.required_ebno_db), f"{where}.required_ebno_db must be a number")
        _require(isinstance(self.light_time, bool), f"{where}.light_time must be true or false")
        _require(_is_finite_number(self.grazing_altitude_km) and 0.0 <= self.grazing_altitude_km <= 1000.0,
                 f"{where}.grazing_altitude_km must be in [0, 1000] km")
        _require(isinstance(self.occulting_bodies, list)
                 and all(isinstance(body, str) for body in self.occulting_bodies),
                 f"{where}.occulting_bodies must be a list of body names")
        _require(len(self.occulting_bodies) == len(set(self.occulting_bodies)),
                 f"{where}.occulting_bodies names a body twice")
        for body in self.occulting_bodies:
            _require(body in third_bodies,
                     f"{where}.occulting_bodies: {body!r} is not one of gravity.third_body_perturbers "
                     f"{sorted(third_bodies)} -- add it there, so the run records where it is")
            _require(body in radii, f"{where}.occulting_bodies: no radius is known for {body!r}; choose one of "
                                    f"{sorted(b for b in third_bodies if b in radii)}")


def validate_links(links, spacecraft_names, station_names, third_bodies, radii) -> None:
    """Every link valid, with unique names, and no spacecraft or station
    named :data:`SERIES_PREFIX` (a link's series names start with it)."""
    _require(isinstance(links, list), "links must be a list")
    if not links:
        return
    for link in links:
        _require(isinstance(link, LinkConfig), "each link must be an object")
    names = [link.name for link in links]
    _require(len(names) == len(set(names)), f"link names must be unique, got {names}")
    folded = [name.casefold() for name in names if isinstance(name, str)]
    _require(len(folded) == len(set(folded)), f"link names {names} differ only in case; their output files would "
                                              "collide")
    clash = sorted(name for name in list(spacecraft_names) + list(station_names) if name == SERIES_PREFIX)
    _require(not clash, f"a spacecraft or ground station named {SERIES_PREFIX!r} clashes with the links' series "
                        f"names ({SERIES_PREFIX}.<link>.<field>): rename it, or remove the links")
    both = set(spacecraft_names) & set(station_names)
    for link in links:
        for end in (link.transmitter, link.receiver):
            _require(end not in both, f"links[{link.name}]: {end!r} names both a spacecraft and a ground station; "
                                      "rename one, so the link's end is clear")
        link.validate(spacecraft_names, station_names, third_bodies, radii)


def references(links, name: str) -> list[str]:
    """Where the links name the terminal ``name`` (``schema.references``)."""
    return [f"links[{i}] ({link.name!r}).{end}" for i, link in enumerate(links or [])
            for end in ("transmitter", "receiver") if getattr(link, end) == name]


def rename(links, old_name: str, new_name: str) -> int:
    """Each end of a link named ``old_name`` renamed ``new_name``; the count."""
    updated = 0
    for link in links or []:
        for end in ("transmitter", "receiver"):
            if getattr(link, end) == old_name:
                setattr(link, end, new_name)
                updated += 1
    return updated


def series_names(link: LinkConfig) -> list[str]:
    """The series a link records (``engine.links.link_series``)."""
    prefix = f"{SERIES_PREFIX}.{link.name}"
    return [f"{prefix}.{leaf}" for leaf in SERIES_LEAVES]


#: The last part of each series of a link, in the order they are recorded.
SERIES_LEAVES = ("range", "range_rate", "light_time", "doppler", "doppler_rate", "in_view", "margin",
                 "link_closed", "data_volume")
