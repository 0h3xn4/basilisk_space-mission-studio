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

"""Radio links between two terminals in the scenario file (schema 12,
decision XL-1): a crosslink between two spacecraft, a downlink from a
spacecraft to a ground station, or an uplink from a station to a
spacecraft. ``schema.scenario`` re-exports every name (audit CQ-08).

A link is evaluated after the run from the recorded positions and
velocities (``engine.links``): range, range rate, one-way light time,
Doppler shift and its rate, line of sight past the central body and the
listed third bodies, the link margin, and the data volume sent while the
link closes. Nothing here changes the simulation itself.

Schema 18 (follow-up FU-XL, decisions XL-7 to XL-9) adds, each written
only when set: a body-fixed antenna at a spacecraft end (its boresight
in the body frame and its half-power beamwidth; the gain then falls off
with the angle to the other end, read from the run's attitude), and
store-and-forward (``forward_from``: the link sends only what its
transmitter received over another link and has not sent yet).

The idea comes from the communication links of NASA's 42 simulator
(``Inp_CommLink.txt``); the equations are the textbook ones
(docs/models/link-data-and-power.md, "Links between two terminals"). No
42 code or data is used (NOSA 1.3, decision I42-L).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .base import _is_direction_vector, _is_finite_number, _require, name_error

#: What a link is, from what its two ends are (``LinkConfig.kind``).
LINK_KINDS = ("crosslink", "downlink", "uplink")
#: The first part of every series a link records: ``link.<name>.<field>``.
SERIES_PREFIX = "link"
#: The fields schema 19 added, written only when set (decisions XL-7, XL-8).
OPTIONAL_FIELDS = ("tx_antenna_boresight_b", "tx_antenna_beamwidth_deg", "rx_antenna_boresight_b",
                   "rx_antenna_beamwidth_deg", "forward_from")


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
    # A body-fixed antenna at a spacecraft end (schema 19, decision XL-7):
    # its boresight in the body frame and its half-power beamwidth [deg],
    # both or neither. The gain toward the other end then falls by
    # link.pointing_loss_coeff_db * (angle / beamwidth)^2 dB, at most
    # link.max_pointing_loss_db, the angle read from the run's attitude.
    # None: the antenna points at the other end (no loss), as before.
    tx_antenna_boresight_b: list | None = None
    tx_antenna_beamwidth_deg: float | None = None
    rx_antenna_boresight_b: list | None = None
    rx_antenna_beamwidth_deg: float | None = None
    # Store-and-forward (schema 19, decision XL-8): the name of another
    # link whose receiver is this link's transmitter, a spacecraft. This
    # link then sends only the data that came in over that link and has
    # not been sent yet; None: it sends at data_rate_bps whenever it closes.
    forward_from: str | None = None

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
        for end, terminal in (("tx", self.transmitter), ("rx", self.receiver)):
            boresight = getattr(self, f"{end}_antenna_boresight_b")
            beamwidth = getattr(self, f"{end}_antenna_beamwidth_deg")
            if boresight is None and beamwidth is None:
                continue
            _require(boresight is not None and beamwidth is not None,
                     f"{where}: {end}_antenna_boresight_b and {end}_antenna_beamwidth_deg go together (a body-fixed "
                     "antenna needs both)")
            _require(terminal in spacecraft_names,
                     f"{where}: {end}_antenna_boresight_b is for a spacecraft end; a ground station tracks its "
                     f"spacecraft ({terminal!r} is a station)")
            _require(_is_direction_vector(boresight),
                     f"{where}.{end}_antenna_boresight_b must be a non-zero, finite [x, y, z] in the body frame")
            _require(_is_finite_number(beamwidth) and 0.0 < beamwidth <= 180.0,
                     f"{where}.{end}_antenna_beamwidth_deg must be in (0, 180] deg")
        _require(self.forward_from is None or isinstance(self.forward_from, str),
                 f"{where}.forward_from must be the name of another link or empty")

    @property
    def antenna_ends(self) -> tuple[str, ...]:
        """``"tx"`` and/or ``"rx"``: the ends with a body-fixed antenna."""
        return tuple(end for end in ("tx", "rx") if getattr(self, f"{end}_antenna_boresight_b") is not None)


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
    by_name = {link.name: link for link in links}
    for link in links:
        if link.forward_from is None:
            continue
        source = by_name.get(link.forward_from)
        if source is None or source is link:
            _require(False, f"links[{link.name}].forward_from {link.forward_from!r} is not another link of this "
                            f"scenario {sorted(n for n in names if n != link.name)}")
            continue
        _require(source.receiver == link.transmitter,
                 f"links[{link.name}]: it forwards the data of {source.name!r}, so its transmitter must be that "
                 f"link's receiver {source.receiver!r}, not {link.transmitter!r}")
        _require(link.transmitter in spacecraft_names,
                 f"links[{link.name}]: only a spacecraft stores and forwards ({link.transmitter!r} is a station)")
    for link in links:  # no loop of forwarding: each chain ends at a link that forwards nothing
        seen = {link.name}
        step = link
        while step.forward_from is not None:
            step = by_name[step.forward_from]
            _require(step.name not in seen, f"links[{link.name}]: forward_from goes round in a loop ({step.name!r})")
            seen.add(step.name)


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
    return [f"{prefix}.{leaf}" for leaf in leaves(link)]


def leaves(link: LinkConfig) -> tuple[str, ...]:
    """The last parts of a link's series: :data:`SERIES_LEAVES`, then
    ``pointing_loss`` with a body-fixed antenna and ``stored`` with
    store-and-forward (decisions XL-7, XL-8)."""
    extra = (("pointing_loss",) if link.antenna_ends else ()) + (("stored",) if link.forward_from else ())
    return SERIES_LEAVES + extra


def compact(record: dict) -> dict:
    """A link's saved record without the schema 19 fields left unset."""
    for name in OPTIONAL_FIELDS:
        if record.get(name) is None:
            record.pop(name, None)
    return record


#: The last part of each series of a link, in the order they are recorded.
SERIES_LEAVES = ("range", "range_rate", "light_time", "doppler", "doppler_rate", "in_view", "margin",
                 "link_closed", "data_volume")
