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

r"""Radio links between two terminals, evaluated after the run (schema 12,
:class:`schema.links.LinkConfig`, decision XL-1).

For each link and each recorded sample of its spacecraft (the
transmitter when it is one, else the receiver), from the recorded
positions and velocities in the central body's inertial frame:

* **light time** ``tau`` [s], one way: the receiver at the sample's time
  ``t``, the transmitter where it was at ``t - tau``. Solved by fixed-point
  iteration (:data:`LIGHT_TIME_ITERATIONS`), the transmitter's state taken
  back by a second-order Taylor step (velocity and acceleration). With
  ``light_time`` false, ``tau = rho / c`` and both ends are at ``t``.
* **range** ``rho = |r_rx(t) - r_tx(t - tau)|`` [m] and **range rate**
  ``rho_dot = n . (v_rx(t) - v_tx(t - tau))`` [m/s], ``n`` the unit vector
  from the transmitter to the receiver.
* **Doppler shift** [Hz], received minus transmitted frequency, from the
  classical one-way Doppler equation for a moving transmitter and receiver,

  .. math:: f_r = f_t \frac{1 - n \cdot v_{rx} / c}{1 - n \cdot v_{tx} / c}

  and its **rate** [Hz/s] (the shift's time derivative, by central
  differences). Special- and general-relativistic terms (order
  :math:`v^2/c^2`, about 1 Hz at S band in low Earth orbit) are left out.
* **in view** [-]: 1 while the line of sight is clear. A ground end
  needs the pass of its station (``<station>.access_to_<spacecraft>.has_access``,
  the geodetic elevation above the station's mask). Between two
  spacecraft, the central body blocks a segment that passes lower than
  its equatorial radius plus ``grazing_altitude_km``. Each body of
  ``occulting_bodies`` blocks every link the same way (its equatorial
  radius, its recorded ephemeris).
* **margin** [dB] while in view (NaN otherwise): the link equation of
  :mod:`engine.link_budget` with fixed gains, at the range; a ground end
  adds the atmosphere's loss at the station's elevation when
  ``link.atmospheric_loss`` chooses a model.
* **link closed** [-]: in view and the margin at least
  ``link.required_margin_db``; **data volume** [bit]: the data sent so far
  at ``data_rate_bps`` while the link is closed (each recording interval
  counts when the link is closed at its start).
* **pointing loss** [dB] (schema 19, decision XL-7), with a body-fixed
  antenna at either end: each such end's boresight is turned into the
  inertial frame by the spacecraft's recorded attitude (the nearest
  sample of ``<spacecraft>.attitude_sigma_BN``), and its gain toward the
  other end falls by ``link.pointing_loss_coeff_db * (angle /
  beamwidth)^2``, at most ``link.max_pointing_loss_db``, the textbook
  main-lobe falloff the ground links use (``engine.link_budget``). The
  margin subtracts it.
* **stored** [bit] (schema 19, decision XL-8), for a link that forwards
  another's data: the data its transmitter has received over that link
  and not sent yet. In each recording interval the link sends at most
  ``data_rate_bps`` while it closes, and never more than it holds; the
  data volume then counts only what was sent.

Numpy only: no Basilisk. The method follows the public equations that the
CommLink note of NASA's 42 simulator also uses; no 42 code is used.
"""

from __future__ import annotations

import numpy as np

from .. import constants
from ..schema.links import SERIES_PREFIX, LinkConfig
from ..schema.scenario import GroundStationConfig, RFLinkConfig
from . import link_budget
from .attitude import mrp_to_dcm
from .results import ResultSet, ResultsError, TimeSeries

C_LIGHT_M_S = constants.SPEED_OF_LIGHT_M_S  # [m/s]
LIGHT_TIME_ITERATIONS = 4  # converges to well under 1 ns for any Solar System link


def _derivative(time_s: np.ndarray, values: np.ndarray) -> np.ndarray:
    """``d values / dt`` per column (central differences, one-sided at the
    ends); samples at a repeated time share their neighbours' value."""
    values = np.asarray(values, dtype=float)
    if len(time_s) < 2:
        return np.zeros_like(values)
    unique_t, index = np.unique(time_s, return_index=True)
    if len(unique_t) < 2:
        return np.zeros_like(values)
    gradient = np.gradient(values[index], unique_t, axis=0)
    if values.ndim == 1:
        return np.interp(time_s, unique_t, gradient)
    return np.column_stack([np.interp(time_s, unique_t, gradient[:, k]) for k in range(values.shape[1])])


def _on_grid(series: TimeSeries, time_s: np.ndarray) -> np.ndarray:
    """``series`` (n, k) at ``time_s``: itself on the same grid, else
    interpolated linearly per column."""
    data = np.asarray(series.data, dtype=float)
    if series.time_s.shape == time_s.shape and np.array_equal(series.time_s, time_s):
        return data
    return np.column_stack([np.interp(time_s, series.time_s, data[:, k]) for k in range(data.shape[1])])


def _nearest(series: TimeSeries, time_s: np.ndarray, columns: bool = False) -> np.ndarray:
    """Column 0 of ``series`` (every column with ``columns``) at its
    sample nearest each of ``time_s``."""
    source = np.asarray(series.time_s, dtype=float)
    data = np.asarray(series.data, dtype=float)
    data = data if columns else data[:, 0]
    if source.shape == time_s.shape and np.array_equal(source, time_s):
        return data
    index = np.clip(np.searchsorted(source, time_s), 1, max(len(source) - 1, 1))
    left = np.clip(index - 1, 0, len(source) - 1)
    right = np.clip(index, 0, len(source) - 1)
    return data[np.where(np.abs(source[left] - time_s) <= np.abs(source[right] - time_s), left, right)]


def segment_blocked(start: np.ndarray, end: np.ndarray, centre: np.ndarray, radius_m: float) -> np.ndarray:
    """True where the segment ``start`` to ``end`` (n, 3) passes closer
    than ``radius_m`` to ``centre`` (n, 3 or 3,): the point of the segment
    nearest the centre, clamped to the segment's ends."""
    segment = end - start
    length2 = np.einsum("ij,ij->i", segment, segment)
    with np.errstate(invalid="ignore", divide="ignore"):
        s = np.clip(np.einsum("ij,ij->i", centre - start, segment) / length2, 0.0, 1.0)
    s = np.where(length2 > 0.0, s, 0.0)
    nearest = start + s[:, None] * segment
    return np.linalg.norm(nearest - centre, axis=1) < radius_m


def light_time_geometry(r_rx: np.ndarray, v_rx: np.ndarray, r_tx: np.ndarray, v_tx: np.ndarray, a_tx: np.ndarray,
                        light_time: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """``(tau [s], transmitter position at t - tau [m], its velocity [m/s],
    unit vector transmitter to receiver)`` for each sample (module
    docstring). Without ``light_time`` the transmitter stays at ``t``."""
    tau = np.linalg.norm(r_rx - r_tx, axis=1) / C_LIGHT_M_S  # [s]
    r_sent, v_sent = r_tx, v_tx
    if light_time:
        for _ in range(LIGHT_TIME_ITERATIONS):
            back = tau[:, None]
            r_sent = r_tx - v_tx * back + 0.5 * a_tx * back ** 2
            tau = np.linalg.norm(r_rx - r_sent, axis=1) / C_LIGHT_M_S
        v_sent = v_tx - a_tx * tau[:, None]
    offset = r_rx - r_sent
    distance = np.linalg.norm(offset, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        unit = offset / distance[:, None]
    return tau, r_sent, v_sent, unit


def doppler_shift_hz(frequency_hz: float, unit: np.ndarray, v_tx: np.ndarray, v_rx: np.ndarray) -> np.ndarray:
    """Received minus transmitted frequency [Hz] (classical one-way Doppler,
    ``unit`` from the transmitter to the receiver)."""
    receding_rx = np.einsum("ij,ij->i", unit, v_rx) / C_LIGHT_M_S
    approaching_tx = np.einsum("ij,ij->i", unit, v_tx) / C_LIGHT_M_S
    return frequency_hz * ((1.0 - receding_rx) / (1.0 - approaching_tx) - 1.0)


def budget_parts(link: LinkConfig) -> tuple[RFLinkConfig, GroundStationConfig]:
    """The link as :mod:`engine.link_budget`'s transmitter and receiver
    records, so both use one link equation."""
    transmitter = RFLinkConfig(tx_power_w=link.tx_power_w, frequency_hz=link.frequency_hz,
                               data_rate_bps=link.data_rate_bps, tx_antenna_gain_dbi=link.tx_antenna_gain_dbi,
                               implementation_loss_db=link.implementation_loss_db,
                               required_ebno_db=link.required_ebno_db)
    receiver = GroundStationConfig(name=link.receiver, latitude_deg=0.0, longitude_deg=0.0,
                                   rx_antenna_gain_dbi=link.rx_antenna_gain_dbi,
                                   system_noise_temp_k=link.system_noise_temp_k)
    return transmitter, receiver


class _Terminal:
    """One end of a link on the link's time grid: position, velocity and
    acceleration [m, m/s, m/s^2]; ``station`` is its name for a ground end."""

    def __init__(self, position: np.ndarray, velocity: np.ndarray, acceleration: np.ndarray,
                 station: str | None = None):
        self.position, self.velocity, self.acceleration, self.station = position, velocity, acceleration, station


def _terminal(result: ResultSet, name: str, spacecraft_names: set, time_s: np.ndarray) -> _Terminal:
    if name in spacecraft_names:
        position = result.series.get(f"{name}.position_N")
        velocity = result.series.get(f"{name}.velocity_N")
        if position is None or velocity is None:
            raise ResultsError(f"link end {name!r}: the run recorded no position or velocity")
        v = _on_grid(velocity, time_s)
        return _Terminal(_on_grid(position, time_s), v, _derivative(time_s, v))
    station = result.series.get(f"{name}.station.position_N")
    if station is None:
        raise ResultsError(f"link end {name!r}: the run recorded no station position ({name}.station.position_N)")
    r = _on_grid(station, time_s)
    v = _derivative(time_s, r)
    return _Terminal(r, v, _derivative(time_s, v), station=name)


def off_boresight_deg(result: ResultSet, spacecraft: str, boresight_b, toward_n: np.ndarray,
                      time_s: np.ndarray) -> np.ndarray:
    """The angle [deg] between a body-fixed boresight ``boresight_b`` and
    the unit vectors ``toward_n`` (n, 3) in the inertial frame, at each
    time of ``time_s``, from the nearest sample of the spacecraft's
    recorded attitude. Raises ResultsError when the run has none."""
    attitude = result.series.get(f"{spacecraft}.attitude_sigma_BN")
    if attitude is None:
        raise ResultsError(f"{spacecraft!r}: a body-fixed antenna needs the run's attitude "
                           f"({spacecraft}.attitude_sigma_BN), which this run did not record")
    b = np.asarray(boresight_b, dtype=float)
    b = b / np.linalg.norm(b)
    sigma = _nearest(attitude, time_s, columns=True)[:, :3]  # MRPs don't interpolate: the nearest sample
    boresight_n = np.einsum("nji,j->ni", mrp_to_dcm(sigma), b)  # [NB] b = [BN]^T b
    cosine = np.einsum("ni,ni->n", boresight_n, toward_n)
    return np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0)))


def pointing_loss_db(off_deg: np.ndarray, beamwidth_deg: float, scenario=None) -> np.ndarray:
    """``min(L_max, k (angle / beamwidth)^2)`` [dB] (``link.pointing_loss_coeff_db``
    and ``link.max_pointing_loss_db``)."""
    coefficient = link_budget.rule("pointing_loss_coeff_db", scenario)  # [dB]
    return np.minimum(link_budget.rule("max_pointing_loss_db", scenario),
                      coefficient * (np.asarray(off_deg, dtype=float) / float(beamwidth_deg)) ** 2)


def forwarded(time_s: np.ndarray, closed: np.ndarray, rate_bps: float, received_bit: np.ndarray
              ) -> tuple[np.ndarray, np.ndarray]:
    """(the data sent so far [bit], the data held and not sent [bit]) of a
    store-and-forward link (decision XL-8): in each interval it sends at
    most ``rate_bps`` while closed at the interval's start, and no more
    than it held at the start plus what came in during the interval
    (``received_bit``, the data received so far, on the same times)."""
    n = len(time_s)
    sent, stored = np.zeros(n), np.zeros(n)
    incoming = np.diff(np.asarray(received_bit, dtype=float), prepend=received_bit[0] if n else 0.0)
    capacity = np.zeros(n)
    if n > 1:
        capacity[1:] = rate_bps * np.diff(time_s) * closed[:-1]
    held = max(float(received_bit[0]), 0.0) if n else 0.0  # [bit] what came in before the first sample
    total = 0.0
    if n:
        stored[0] = held
    for k in range(1, n):
        available = held + max(float(incoming[k]), 0.0)
        out = min(float(capacity[k]), available)
        held = available - out
        total += out
        sent[k], stored[k] = total, held
    return sent, stored


def _pointing_loss(result: ResultSet, link: LinkConfig, unit: np.ndarray, t: np.ndarray, scenario) -> np.ndarray:
    """[dB] The pointing loss of the link's body-fixed antennas, both ends
    added (decision XL-7), on ``t``; ``unit`` points from the transmitter
    to the receiver."""
    pointing = np.zeros(len(t))
    for end in link.antenna_ends:
        terminal = link.transmitter if end == "tx" else link.receiver
        toward = unit if end == "tx" else -unit  # from this end to the other
        off = off_boresight_deg(result, terminal, getattr(link, f"{end}_antenna_boresight_b"), toward, t)
        pointing += pointing_loss_db(off, getattr(link, f"{end}_antenna_beamwidth_deg"), scenario)
    return pointing


def _data_volume(link: LinkConfig, t: np.ndarray, closed: np.ndarray,
                 received: TimeSeries | None) -> tuple[np.ndarray, np.ndarray | None]:
    """[bit] The data the link has sent by each time of ``t``, and its
    store (None unless it forwards another link's data, decision XL-8)."""
    n = len(t)
    if link.forward_from is not None:
        if received is None:
            raise ResultsError(f"link {link.name!r} forwards {link.forward_from!r}, whose data volume is missing")
        incoming = np.interp(t, received.time_s, received.data[:, 0]) if n else np.zeros(0)  # [bit]
        return forwarded(t, closed, link.data_rate_bps, incoming)
    volume = np.zeros(n)
    if n > 1:
        volume[1:] = np.cumsum(link.data_rate_bps * np.diff(t) * closed[:-1])  # [bit]
    return volume, None


def link_series(result: ResultSet, link: LinkConfig, spacecraft_names, central_radius_m: float,
                scenario=None, received: TimeSeries | None = None) -> list[TimeSeries]:
    """The series of one link (:func:`schema.links.leaves`), named
    ``link.<name>.<leaf>``; ``received`` is the data volume of the link
    it forwards (``forward_from``). Raises ResultsError when the run lacks
    a series the link needs."""
    spacecraft_names = set(spacecraft_names)
    grid_owner = link.transmitter if link.transmitter in spacecraft_names else link.receiver
    grid = result.series.get(f"{grid_owner}.position_N")
    if grid is None:
        raise ResultsError(f"link {link.name!r}: the run recorded no position of {grid_owner!r}")
    t = np.asarray(grid.time_s, dtype=float)
    tx = _terminal(result, link.transmitter, spacecraft_names, t)
    rx = _terminal(result, link.receiver, spacecraft_names, t)
    n = len(t)
    if n == 0:
        tau = range_m = range_rate = doppler = np.zeros(0)
        in_view = np.zeros(0, dtype=bool)
        r_sent = unit = np.zeros((0, 3))
    else:
        tau, r_sent, v_sent, unit = light_time_geometry(rx.position, rx.velocity, tx.position, tx.velocity,
                                                        tx.acceleration, link.light_time)
        range_m = np.linalg.norm(rx.position - r_sent, axis=1)  # [m]
        range_rate = np.einsum("ij,ij->i", unit, rx.velocity - v_sent)  # [m/s]
        doppler = doppler_shift_hz(link.frequency_hz, unit, v_sent, rx.velocity)  # [Hz]
        in_view = np.ones(n, dtype=bool)
    ground = tx.station or rx.station
    elevation = None
    if ground is not None:
        prefix = f"{ground}.access_to_{grid_owner}"
        access = result.series.get(f"{prefix}.has_access")
        if access is None:
            raise ResultsError(f"link {link.name!r}: the run recorded no pass of {grid_owner!r} over {ground!r}")
        if n:
            in_view &= _nearest(access, t) > 0.5
        elevation_series = result.series.get(f"{prefix}.elevation")
        elevation = np.degrees(_nearest(elevation_series, t)) if elevation_series is not None and n else None
    elif n:
        radius = central_radius_m + link.grazing_altitude_km * 1e3  # [m]
        in_view &= ~segment_blocked(r_sent, rx.position, np.zeros(3), radius)
    for body in link.occulting_bodies:
        ephemeris = result.series.get(f"ephemeris.{body}.position_N")
        if ephemeris is None:
            raise ResultsError(f"link {link.name!r}: the run recorded no ephemeris of {body!r}")
        if n:
            body_radius = constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM[body] * 1e3  # [m]
            in_view &= ~segment_blocked(r_sent, rx.position, _on_grid(ephemeris, t), body_radius)

    margin = np.full(n, np.nan)
    if n:
        transmitter, receiver = budget_parts(link)
        at_one_metre = link_budget.margin_at_one_metre_db(transmitter, receiver)  # [dB]
        loss = link_budget.atmospheric_loss_function(transmitter, scenario) if ground is not None else None
        seen = np.nonzero(in_view)[0]
        margin[seen] = at_one_metre - 20.0 * np.log10(range_m[seen])
        if loss is not None:
            if elevation is None:
                raise ResultsError(f"link {link.name!r}: link.atmospheric_loss needs the station's elevation")
            margin[seen] -= np.array([loss(float(elevation[i])) for i in seen])
    pointing = _pointing_loss(result, link, unit, t, scenario)
    margin -= pointing
    required = link_budget.rule("required_margin_db", scenario)  # [dB]
    with np.errstate(invalid="ignore"):
        closed = in_view & (margin >= required)
    volume, stored = _data_volume(link, t, closed, received)
    rate = _derivative(t, doppler) if n else np.zeros(0)  # [Hz/s]
    prefix = f"{SERIES_PREFIX}.{link.name}"
    values: list[tuple[str, np.ndarray, str]] = [
        ("range", range_m, "m"), ("range_rate", range_rate, "m/s"), ("light_time", tau, "s"),
        ("doppler", doppler, "Hz"), ("doppler_rate", rate, "Hz/s"), ("in_view", in_view.astype(float), "-"),
        ("margin", margin, "dB"), ("link_closed", closed.astype(float), "-"), ("data_volume", volume, "bit")]
    if link.antenna_ends:
        values.append(("pointing_loss", pointing, "dB"))
    if stored is not None:
        values.append(("stored", stored, "bit"))
    return [TimeSeries(f"{prefix}.{leaf}", t, (leaf,), np.asarray(data, dtype=float).reshape(-1, 1), units=unit)
            for leaf, data, unit in values]


def add_to(result: ResultSet, scenario, central_radius_m: float) -> None:
    """Every link of ``scenario`` evaluated on ``result``, its series
    added; a link that forwards another's data after that one."""
    names = [sc.name for sc in scenario.spacecraft]
    for link in forwarding_order(scenario.links):
        received = None
        if link.forward_from is not None:
            received = result.series.get(f"{SERIES_PREFIX}.{link.forward_from}.data_volume")
        for series in link_series(result, link, names, central_radius_m, scenario, received):
            result.add(series)


def forward_again(result: ResultSet, scenario) -> None:
    """The data volume and store of each store-and-forward link made again
    over the whole of a run split into segments (``engine.long_run``),
    from its ``link_closed`` and its source's data volume, so the store
    carries over from one segment to the next (decision XL-8)."""
    for link in forwarding_order(getattr(scenario, "links", []) or []):
        if link.forward_from is None:
            continue
        prefix = f"{SERIES_PREFIX}.{link.name}"
        closed = result.series.get(f"{prefix}.link_closed")
        received = result.series.get(f"{SERIES_PREFIX}.{link.forward_from}.data_volume")
        if closed is None or received is None:
            continue
        t = closed.time_s
        incoming = np.interp(t, received.time_s, received.data[:, 0]) if len(t) else np.zeros(0)  # [bit]
        volume, stored = forwarded(t, closed.data[:, 0] > 0.5, link.data_rate_bps, incoming)
        for leaf, data in (("data_volume", volume), ("stored", stored)):
            result.series[f"{prefix}.{leaf}"] = TimeSeries(f"{prefix}.{leaf}", t, (leaf,), data.reshape(-1, 1),
                                                           units="bit")


def forwarding_order(links) -> list[LinkConfig]:
    """``links`` in their order, except that each comes after the link it
    forwards (validation rules out a loop)."""
    by_name = {link.name: link for link in links}
    ordered: list[LinkConfig] = []

    def place(link: LinkConfig) -> None:
        if link in ordered:
            return
        if link.forward_from in by_name:
            place(by_name[link.forward_from])
        ordered.append(link)

    for link in links:
        place(link)
    return ordered


def needed_stations(scenario) -> list[str]:
    """The ground stations whose inertial position the links need recorded."""
    spacecraft = {sc.name for sc in scenario.spacecraft}
    found: list[str] = []
    for link in getattr(scenario, "links", []):
        for end in (link.transmitter, link.receiver):
            if end not in spacecraft and end not in found:
                found.append(end)
    return found


def needed_bodies(scenario) -> list[str]:
    """The third bodies whose ephemeris the links need recorded."""
    found: list[str] = []
    for link in getattr(scenario, "links", []):
        for body in link.occulting_bodies:
            if body not in found:
                found.append(body)
    return found
