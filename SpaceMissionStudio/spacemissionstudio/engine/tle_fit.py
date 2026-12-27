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
"""A two-line element set (TLE) from a run (GMAT review GM-06, decisions
TF-1 to TF-7): the SGP4 mean elements whose orbit stays closest to the
run's positions over a part of it, and how far the TLE is from the run
there and afterwards.

**The fit.** Least squares (Gauss-Newton) on the position differences in
EME2000 at up to :data:`MAX_SAMPLES` times, over the mean motion, the
equinoctial elements, which stay defined for a circular and for an
equatorial orbit, and ``B*``. SGP4 is the ``sgp4`` package's (Vallado et
al. 2006, WGS-72), and TEME is turned to EME2000 as for a TLE that a
scenario starts from (:mod:`engine.tle`). The fit starts from the run's
state at the epoch over one revolution and grows the part four times at a
time, so that a long part does not settle a revolution away.

**B*.** SGP4's drag term also takes up what else changes the period. When
the data cannot tell it from zero (:data:`BSTAR_SIGMAS` standard errors),
it is left at zero and the others are fitted again. So it is for a part
shorter than :data:`BSTAR_PART_S`: there it takes up the effects of the
Earth's gravity that repeat each day, which SGP4 leaves out for a low
orbit, and the TLE runs away after the part.

**The accuracy** is that of the two lines as written, with their rounded
digits: they are read back and flown (:func:`accuracy`).

Basilisk-free.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import numpy as np
from sgp4.api import SGP4_ERRORS, WGS72, Satrec

from ..constants import EARTH_GM_M3_S2
from . import events, time_system, tle
from .trajectory_difference import hermite_states

MAX_SAMPLES = 400  # [-] of the fit
MIN_SAMPLES = 20  # [-]
MAX_ITERATIONS = 15  # [-] for each part
GROWTH = 4.0  # [-] each part of the fit is this many times the one before
BSTAR_SIGMAS = 3.0  # [-] B* counts when it is this many standard errors from zero
BSTAR_PART_S = 1.25 * 86400.0  # [s] the shortest part that B* is fitted to
POOR_FIT_KM = 5.0  # [km] an rms above it gets a note
_DAY_S = 86400.0  # [s]
_BSTAR_SCALE = 1e-4  # [1/Earth radius] what B* is counted in
_SGP4_EPOCH = datetime(1949, 12, 31)  # sgp4init counts its days from here
_ROWS = 14  # [-] at most, of the accuracy table

START, END = "start", "end"


class TLEFitError(ValueError):
    """No TLE can be made; the message says why."""


@dataclass(frozen=True)
class Span:
    """How far the TLE is from the run in one stretch of it."""

    start_s: float  # [s] after the run's epoch
    end_s: float  # [s]
    fitted: bool  # inside the part the TLE was fitted to
    rms_km: float
    largest_km: float
    along_km: float  # the largest along-track difference, with its sign


@dataclass
class Fit:
    line1: str
    line2: str
    spacecraft: str
    epoch_utc: datetime  # the TLE's
    start_s: float  # [s] the part fitted, after the run's epoch
    end_s: float  # [s]
    rms_km: float  # over the part fitted, of the two lines
    bstar_fitted: bool
    spans: list[Span] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        """The three-line form: the name over the two lines."""
        return f"{self.spacecraft[:24]}\n{self.line1}\n{self.line2}\n"


# -- the two lines -----------------------------------------------------------


def _checksum(line: str) -> str:
    return str(sum(int(c) if c.isdigit() else c == "-" for c in line) % 10)


def _exponent(value: float) -> str:
    """``value`` in the TLE's " 12345-6" form: 0.12345e-6."""
    if abs(value) < 1e-14:
        return " 00000+0"
    power = math.floor(math.log10(abs(value))) + 1
    digits = round(abs(value) / 10.0 ** power * 1e5)
    if digits == 100000:
        digits, power = 10000, power + 1
    if power > 9:
        raise TLEFitError("B* does not fit in a TLE")
    if power < -9:
        return " 00000+0"
    return f"{'-' if value < 0.0 else ' '}{digits:05d}{'-' if power <= 0 else '+'}{abs(power)}"


def _angle(radians: float) -> str:
    return f"{round(math.degrees(radians) % 360.0, 4) % 360.0:8.4f}"


def write_lines(satrec: Satrec, epoch: datetime, number: int, designator: str) -> tuple[str, str]:
    """The two lines of ``satrec``, whose epoch is ``epoch`` (UTC)."""
    if not 1957 <= epoch.year <= 2056:
        raise TLEFitError(f"a TLE holds the years 1957 to 2056, and its epoch is in {epoch.year}")
    if not 0 <= number <= 99999:
        raise TLEFitError("the catalogue number must be from 0 to 99999")
    if len(designator) > 8 or not designator.replace(" ", "").isalnum() and designator.strip():
        raise TLEFitError("the international designator has at most 8 letters and digits, for example 98067A")
    day = (epoch - datetime(epoch.year, 1, 1)).total_seconds() / _DAY_S + 1.0
    first = (f"1 {number:05d}U {designator:<8} {epoch.year % 100:02d}{day:012.8f}  .00000000  00000+0 "
             f"{_exponent(satrec.bstar)} 0  999")
    eccentricity = min(round(satrec.ecco * 1e7), 9999999)
    second = (f"2 {number:05d} {math.degrees(satrec.inclo):8.4f} {_angle(satrec.nodeo)} {eccentricity:07d} "
              f"{_angle(satrec.argpo)} {_angle(satrec.mo)} {satrec.no_kozai * 1440.0 / (2.0 * math.pi):11.8f}    0")
    return first + _checksum(first), second + _checksum(second)


# -- SGP4 on the run's times -------------------------------------------------


def _satrec(elements: np.ndarray, epoch: datetime) -> Satrec:
    """SGP4's record of the fit's seven elements (module docstring): the
    mean motion [rad/min], e cos and e sin of the longitude of perigee,
    tan(i/2) cos and sin of the node, the mean longitude [rad], B*."""
    n, k, h, p, q, longitude, drag = elements
    e, perigee, node = math.hypot(k, h), math.atan2(h, k), math.atan2(q, p)
    if e >= 1.0 or n <= 0.0:
        raise TLEFitError("the orbit is not closed")
    turn = 2.0 * math.pi
    record = Satrec()
    record.sgp4init(WGS72, "i", 1, (epoch - _SGP4_EPOCH).total_seconds() / _DAY_S, drag * _BSTAR_SCALE, 0.0, 0.0,
                    e, (perigee - node) % turn, 2.0 * math.atan(math.hypot(p, q)), (longitude - perigee) % turn, n,
                    node % turn)
    return record


def _to_eme2000(epoch: datetime, since_s: np.ndarray, vectors: np.ndarray) -> np.ndarray:
    """TEME vectors (n, 3) at ``since_s`` after ``epoch`` in EME2000: the
    rotation each day, linear between (it turns 0.2 arcsec a day)."""
    days = since_s / _DAY_S
    first = math.floor(days.min())
    nodes = np.arange(first, math.floor(days.max()) + 2)
    matrices = np.array([tle.teme_to_eme2000_matrix(epoch + timedelta(days=float(d))) for d in nodes])
    index = np.clip((days - first).astype(int), 0, len(nodes) - 2)
    part = (days - nodes[index])[:, None, None]
    return np.einsum("nij,nj->ni", (1.0 - part) * matrices[index] + part * matrices[index + 1], vectors)


def _fly(record: Satrec, epoch: datetime, since_s: np.ndarray) -> np.ndarray:
    """SGP4's positions [km], EME2000, at ``since_s`` [s] after the epoch."""
    whole = np.full(len(since_s), record.jdsatepoch)
    error, r, _v = record.sgp4_array(whole, record.jdsatepochF + since_s / _DAY_S)
    if error.any():
        code = int(error[np.flatnonzero(error)[0]])
        raise TLEFitError(f"SGP4 cannot fly this orbit: {SGP4_ERRORS.get(code, f'error {code}')}")
    return _to_eme2000(epoch, since_s, r)


# -- the fit -----------------------------------------------------------------


def _start_elements(r_m: np.ndarray, v_m_s: np.ndarray, epoch: datetime) -> np.ndarray:
    """The fit's elements from the run's state at the TLE's epoch, taken as mean ones."""
    turn = tle.teme_to_eme2000_matrix(epoch).T
    r, v = turn @ r_m, turn @ v_m_s
    distance, h = float(np.linalg.norm(r)), np.cross(r, v)
    a = 1.0 / (2.0 / distance - float(v @ v) / EARTH_GM_M3_S2)  # [m]
    if a <= 0.0:
        raise TLEFitError("the spacecraft leaves the Earth: a TLE holds a closed orbit")
    w = h / np.linalg.norm(h)
    if w[2] < -0.9999:
        raise TLEFitError("the orbit is equatorial and retrograde: its elements are not defined here")
    p, q = -w[1] / (1.0 + w[2]), w[0] / (1.0 + w[2])  # tan(i/2) times cos and sin of the node
    size = 1.0 + p * p + q * q
    f = np.array([1.0 + p * p - q * q, 2.0 * p * q, -2.0 * q]) / size
    g = np.array([2.0 * p * q, 1.0 - p * p + q * q, 2.0 * p]) / size
    e_vector = np.cross(v, h) / EARTH_GM_M3_S2 - r / distance
    k, eta = float(e_vector @ f), float(e_vector @ g)
    e = math.hypot(k, eta)
    perigee = math.atan2(eta, k)
    true = math.atan2(float(r @ g), float(r @ f)) - perigee
    eccentric = 2.0 * math.atan2(math.sqrt(1.0 - e) * math.sin(true / 2.0), math.sqrt(1.0 + e) * math.cos(true / 2.0))
    longitude = eccentric - e * math.sin(eccentric) + perigee
    return np.array([math.sqrt(EARTH_GM_M3_S2 / a ** 3) * 60.0, k, eta, p, q, longitude, 0.0])


_STEPS = np.array([1e-8, 1e-6, 1e-6, 1e-6, 1e-6, 1e-6, 1e-1])  # of the derivatives


def _improve(elements: np.ndarray, epoch: datetime, since_s: np.ndarray, r_km: np.ndarray, count: int
             ) -> tuple[np.ndarray, float]:
    """Gauss-Newton on the first ``count`` elements; ``(elements, the
    standard error of the last of them)``. A step that makes the fit worse
    is halved."""
    def left(at: np.ndarray) -> np.ndarray:
        return (r_km - _fly(_satrec(at, epoch), epoch, since_s)).ravel()

    here = left(elements)
    error = math.inf
    for _ in range(MAX_ITERATIONS):
        columns = np.empty((len(here), count))
        for k in range(count):
            moved = elements.copy()
            moved[k] += _STEPS[k]
            columns[:, k] = (here - left(moved)) / _STEPS[k]
        size = np.linalg.norm(columns, axis=0)
        size[size == 0.0] = 1.0
        step, _rest, _rank, _s = np.linalg.lstsq(columns / size, here, rcond=1e-12)
        spread = np.linalg.pinv((columns / size).T @ (columns / size), rcond=1e-14)[-1, -1]
        error = math.sqrt(max(float(spread), 0.0) * float(here @ here) / len(here)) / float(size[-1])
        whole = np.zeros(7)
        whole[:count] = step / size
        for _halving in range(12):
            try:
                there = left(elements + whole)
            except TLEFitError:
                whole *= 0.5
                continue
            if there @ there <= here @ here:
                break
            whole *= 0.5
        else:
            return elements, error
        gain = float(here @ here - there @ there)
        elements, here = elements + whole, there
        if gain <= 1e-9 * float(here @ here) or here @ here < 1e-10:
            break
    return elements, error


def _fit_elements(position: Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]], at_s: float, epoch: datetime,
                  start_s: float, end_s: float) -> tuple[np.ndarray, bool]:
    """``(elements, whether B* is fitted)`` over the part ``start_s`` to ``end_s``."""
    r, v = position(np.array([at_s]))
    elements = _start_elements(r[0], v[0], epoch)
    period_s = 2.0 * math.pi / elements[0] * 60.0
    direction = 1.0 if end_s - at_s > at_s - start_s else -1.0
    length = min(period_s, end_s - start_s)
    error = math.inf
    while True:
        times = np.linspace(at_s, at_s + direction * length, MAX_SAMPLES)
        target = position(times)[0] * 1e-3  # [m] -> [km]
        long_enough = length >= BSTAR_PART_S and length > 3.0 * period_s
        elements, error = _improve(elements, epoch, times - at_s, target, 7 if long_enough else 6)
        if length >= end_s - start_s:
            break
        length = min(length * GROWTH, end_s - start_s)
    # What SGP4 leaves out repeats each revolution, so the samples are not independent: four a revolution count.
    error *= math.sqrt(max(3.0 * MAX_SAMPLES / (4.0 * length / period_s), 1.0))
    if long_enough and abs(elements[6]) >= BSTAR_SIGMAS * error:
        return elements, True
    if elements[6] != 0.0:
        elements[6] = 0.0
        elements, _error = _improve(elements, epoch, times - at_s, target, 6)
    return elements, False


def fit(result, scenario, spacecraft: str, start_s: float | None = None, end_s: float | None = None,
        epoch_at: str = START, number: int = 99999, designator: str = "") -> Fit:
    """A TLE of ``spacecraft`` from the part ``start_s`` to ``end_s`` [s] of
    ``result``, a run of ``scenario`` (None: the start, and three days or
    the end), with its epoch at the ``start`` or the ``end`` of the part."""
    if scenario.gravity.central_body != "earth":
        raise TLEFitError("a TLE is an orbit around the Earth, and the scenario has another central body")
    series, speed = (result.series.get(f"{spacecraft}.{part}") for part in ("position_N", "velocity_N"))
    if series is None or speed is None:
        raise TLEFitError(f"the run recorded no position and velocity of {spacecraft!r}")
    times, keep = np.unique(np.asarray(series.time_s, dtype=float), return_index=True)
    r = np.asarray(series.data, dtype=float)[keep]
    v = np.column_stack([np.interp(times, speed.time_s, speed.data[:, k]) for k in range(3)])
    centre = result.series.get("ephemeris.earth.position_N")
    if centre is not None:
        r = r - np.column_stack([np.interp(times, centre.time_s, centre.data[:, k]) for k in range(3)])
    first = float(times[0]) if start_s is None else max(float(start_s), float(times[0]))
    last = min(float(times[-1]), first + 3.0 * _DAY_S) if end_s is None else min(float(end_s), float(times[-1]))
    inside = int(np.count_nonzero((times >= first) & (times <= last)))
    if inside < MIN_SAMPLES:
        raise TLEFitError(f"the part to fit holds {inside} samples of the run, and a fit needs {MIN_SAMPLES}: choose a "
                          "longer part, or record more often")

    def position(at: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return hermite_states(at, times, r, v)

    # The TLE's epoch has 8 decimals of a day (0.9 ms): the fit is for that moment, not the sample's.
    wanted = time_system.elapsed_to_utc(scenario.epoch_utc, [first if epoch_at == START else last])[0]
    day = (wanted - datetime(wanted.year, 1, 1)).total_seconds() / _DAY_S
    epoch = datetime(wanted.year, 1, 1) + timedelta(days=round(day, 8))
    at_s = (first if epoch_at == START else last) + (epoch - wanted).total_seconds()
    elements, with_drag = _fit_elements(position, at_s, epoch, first, last)
    line1, line2 = write_lines(_satrec(elements, epoch), epoch, number, designator)
    found = Fit(line1, line2, spacecraft, epoch, first, last, 0.0, with_drag)
    record = tle.parse(line1, line2)
    found.rms_km, found.spans, stopped = accuracy(record, epoch, at_s, times, r, v, first, last)
    if stopped:
        found.notes.append(stopped)
    _add_notes(found, result, 2.0 * math.pi / record.no_kozai * 60.0)
    return found


def _add_notes(found: Fit, result, period_s: float) -> None:
    burns = sum(event.kind == events.BURN and event.spacecraft == found.spacecraft
                and event.start_s < found.end_s and event.end_s > found.start_s
                for event in events.extract_events(result))
    if burns:
        found.notes.append(f"The spacecraft burns {burns} time{'s' if burns > 1 else ''} in the part fitted. A TLE "
                           "cannot follow a burn: fit a part between two burns.")
    if found.end_s - found.start_s < period_s:
        found.notes.append("The part fitted is shorter than one revolution: the TLE is good near it only.")
    if found.end_s - found.start_s < BSTAR_PART_S:
        found.notes.append(f"B* is 0: a part shorter than {BSTAR_PART_S / _DAY_S:g} days cannot show the drag.")
    elif not found.bstar_fitted:
        found.notes.append("B* is 0: the part fitted does not show drag.")
    if found.rms_km > POOR_FIT_KM and not burns:
        found.notes.append(f"The fit leaves {found.rms_km:.1f} km rms. SGP4 does not have the forces of the run: fit a "
                           "shorter part.")


def _span_length_s(length_s: float) -> float:
    """A round length [s] that cuts ``length_s`` in at most :data:`_ROWS`."""
    for hours in (1, 2, 3, 6, 12, 24, 48, 72, 120, 240, 480, 720):
        if length_s <= _ROWS * hours * 3600.0:
            return hours * 3600.0
    return length_s / _ROWS


def accuracy(record: Satrec, epoch: datetime, at_s: float, times: np.ndarray, r: np.ndarray, v: np.ndarray,
             first: float, last: float) -> tuple[float, list[Span], str]:
    """``(rms over the part fitted [km], the spans of the whole run, a note
    where SGP4 stops)`` of the TLE ``record``, whose epoch is ``at_s``."""
    whole = np.full(len(times), record.jdsatepoch)
    error, place, _v = record.sgp4_array(whole, record.jdsatepochF + (times - at_s) / _DAY_S)
    good = error == 0
    off = _to_eme2000(epoch, times - at_s, np.nan_to_num(place)) - r * 1e-3  # [km]
    distance = np.linalg.norm(off, axis=1)
    out = r / np.linalg.norm(r, axis=1)[:, None]
    across = np.cross(r, v)
    along = np.einsum("ni,ni->n", off, np.cross(across / np.linalg.norm(across, axis=1)[:, None], out))
    fitted = good & (times >= first) & (times <= last)
    length = _span_length_s(float(times[-1] - times[0]))
    spans = []
    for start in np.arange(times[0], times[-1], length):
        here = good & (times >= start) & (times <= start + length)
        # A span that the fitted part ends in is cut there, so no row mixes the two.
        for low, high in _cut(start, min(start + length, float(times[-1])), first, last):
            part = here & (times >= low) & (times <= high)
            if np.any(part) and high > low:
                worst = along[part][np.argmax(np.abs(along[part]))]
                spans.append(Span(float(low), float(high), bool(low >= first and high <= last),
                                  float(np.sqrt(np.mean(distance[part] ** 2))), float(distance[part].max()),
                                  float(worst)))
    stopped = "" if good.all() else (f"SGP4 stops {(times[~good][0] - at_s) / _DAY_S:.1f} days after the TLE's epoch: "
                                     f"{SGP4_ERRORS.get(int(error[~good][0]), 'an error')}.")
    return float(np.sqrt(np.mean(distance[fitted] ** 2))), spans, stopped


def _cut(low: float, high: float, first: float, last: float) -> list[tuple[float, float]]:
    edges = [low, *(edge for edge in (first, last) if low < edge < high), high]
    return list(zip(edges[:-1], edges[1:]))


HEADERS = ("From [d]", "To [d]", "Part", "RMS [km]", "Largest [km]", "Along-track [km]")
#: What the numbers leave out, shown with them (docs/models).
LIMITS = ("An estimate from a simulation, not a tracked orbit: SGP4 leaves out forces of the run, so the error grows "
          "with the days after the part fitted.")
NUMERIC = (0, 1, 3, 4, 5)


def rows(found: Fit) -> list[tuple[str, ...]]:
    """The accuracy table: days after the run's epoch."""
    return [(f"{s.start_s / _DAY_S:.3f}", f"{s.end_s / _DAY_S:.3f}", "fitted" if s.fitted else "not fitted",
             f"{s.rms_km:.3f}", f"{s.largest_km:.3f}", f"{s.along_km:+.3f}") for s in found.spans]
