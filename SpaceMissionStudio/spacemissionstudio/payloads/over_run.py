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
"""What a payload saw along a run: at each recorded time, where its look
direction meets the ground, how far away and at which angle, how wide the
strip is and how high the Sun stands there. The attitude is the recorded
one. A run without attitude has the payload look down, turned about the
flight direction by its ``off_nadir_deg``.

The ground is the WGS-84 ellipsoid for the Earth and a sphere for another
body, without terrain. The ground speed is from the recorded samples, with
the body's rotation. Clouds do not count."""

from __future__ import annotations

import csv
import io
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np

from .. import constants
from ..analyses.run_geometry import nearest_sample
from ..engine import geodesy
from ..engine.attitude import mrp_to_dcm
from ..operations import geometry as earth_geometry
from ..operations.timebase import TimeBase
from . import outline
from .design import KINDS, AlongRun, Table, Value, design_case, half_angles_deg
from .geometry import SECONDS_PER_DAY, PayloadError

_COARSE_STEP_S = 60.0  # [s] between samples: over it, the speed over the ground is a rough one


@dataclass
class OverRun:
    """One payload on one spacecraft over a run: a value for each time,
    NaN where the payload does not see the ground."""

    payload: str
    spacecraft: str
    time_s: np.ndarray  # (n,) [s]
    latitude_deg: np.ndarray  # of the middle of what it sees, geodetic
    longitude_deg: np.ndarray
    off_nadir_deg: np.ndarray
    incidence_deg: np.ndarray
    slant_range_km: np.ndarray
    resolution_along_m: np.ndarray
    resolution_across_m: np.ndarray
    swath_km: np.ndarray
    area_rate_km2_s: np.ndarray
    sun_elevation_deg: np.ndarray  # of the middle's Sun; NaN: the Sun is not known
    usable: np.ndarray  # (n,) bool: it sees the ground, in enough sunlight where it needs it
    duty_cycle: float
    rate_bps: float
    notes: list = field(default_factory=list)
    images: bool = True  # it makes images of a strip
    ground: bool = True  # it looks at the ground
    stores: bool = True  # its data goes into the memory
    own: AlongRun = field(default_factory=AlongRun)  # what its kind adds

    @property
    def channels(self) -> list:
        """(label, unit, value at each time) of what it has: the columns of the CSV file and of the page's drawing."""
        return [*((label, unit, getattr(self, name)) for name, label, unit in CHANNELS
                  if (self.images or name not in _OF_IMAGES) and (self.ground or name not in _OF_GROUND)), *self.own.channels]

    @property
    def table(self) -> Table | None:
        """The numbers of each region or target, for a kind that has them."""
        return self.own.table

    @property
    def usable_part(self) -> float:
        """[-] The part of the run's time in which the payload can work."""
        return _time_part(self.time_s, self.usable)

    @property
    def work_part(self) -> float:
        """[-] The part in which it works: its duty cycle, or less when it cannot."""
        return min(self.duty_cycle, self.usable_part)

    def value(self, label: str) -> float:
        """One number of :func:`summary`."""
        return next(value.value for value in summary(self) if value.label == label)


#: What every payload has along a run: (attribute, label, unit).
CHANNELS = (
    ("off_nadir_deg", "Angle off nadir", "deg"), ("incidence_deg", "Incidence", "deg"),
    ("slant_range_km", "Slant range", "km"), ("resolution_along_m", "Ground resolution along the flight", "m"),
    ("resolution_across_m", "Ground resolution across", "m"), ("swath_km", "Swath", "km"),
    ("area_rate_km2_s", "Area rate", "km²/s"), ("sun_elevation_deg", "Sun elevation at the place", "deg"),
    ("latitude_deg", "Latitude", "deg"), ("longitude_deg", "Longitude", "deg"),
)
#: and which of them only a payload that looks at the ground, or makes images, has.
_OF_GROUND = ("incidence_deg", "slant_range_km", "latitude_deg", "longitude_deg")
_OF_IMAGES = ("resolution_along_m", "resolution_across_m", "swath_km", "area_rate_km2_s", "sun_elevation_deg")


@dataclass(frozen=True)
class RunView:
    """What a kind can use for its own numbers along a run (``design.Kind.along``): at each time, in the body's own axes
    and from its centre."""

    time_s: np.ndarray  # (n,)
    spacecraft_m: np.ndarray  # (n, 3)
    look: np.ndarray  # (n, 3) unit vectors
    place_m: np.ndarray  # (n, 3) where the look direction meets the ground; NaN: nowhere
    radius_m: float  # [m] of the body at its equator
    epoch_utc: datetime  # at time 0
    mu: float  # [m^3/s^2]
    position_n: np.ndarray  # (n, 3) [m], inertial, from the body's centre
    velocity_n: np.ndarray  # (n, 3) [m/s]
    flight_n: np.ndarray  # (n, 3) the payload's flight direction, inertial unit vectors
    dcm: np.ndarray  # (n, 3, 3) from the inertial axes to the body's own
    off_nadir_deg: np.ndarray  # (n,) of the look direction
    ellipsoid: geodesy.Ellipsoid
    sun_n: np.ndarray | None  # (n, 3) [m] of the Sun; None: not known
    others: Callable  # () the position and the velocity of each other spacecraft of the run, by its name

    def below(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The geodetic latitude and longitude [deg] of the place straight below, and the height [m] over the ellipsoid."""
        fixed = np.einsum("nij,nj->ni", self.dcm, self.position_n)
        z, around, ratio = fixed[:, 2], np.hypot(fixed[:, 0], fixed[:, 1]), self.ellipsoid.eccentricity_squared
        latitude, axis = np.arctan2(z, around * (1.0 - ratio)), self.ellipsoid.semi_major_axis_m
        for _ in range(8):  # to 1e-9 m for a low orbit
            normal = axis / np.sqrt(1.0 - ratio * np.sin(latitude) ** 2)
            latitude = np.arctan2(z + ratio * normal * np.sin(latitude), around)
        height = (around * np.cos(latitude) + z * np.sin(latitude) - axis * np.sqrt(1.0 - ratio * np.sin(latitude) ** 2))
        return np.degrees(latitude), np.degrees(np.arctan2(fixed[:, 1], fixed[:, 0])), height


def _time_part(t: np.ndarray, mask: np.ndarray) -> float:
    """[-] The part of the time in which ``mask`` holds: each sample stands
    for the time half-way to its neighbours."""
    if len(t) < 2:
        return float(np.mean(mask)) if len(t) else 0.0
    weight = np.gradient(t)
    return float(weight[mask].sum() / weight.sum())


def _unit(vectors: np.ndarray) -> np.ndarray:
    return vectors / np.linalg.norm(vectors, axis=1)[:, None]


def _meet(origin: np.ndarray, direction: np.ndarray, ellipsoid) -> tuple[np.ndarray, np.ndarray]:
    """Where the rays (n, 3) meet the ellipsoid first, and the distance; NaN where they miss."""
    scale = np.array([1.0, 1.0, ellipsoid.semi_major_axis_m / ellipsoid.semi_minor_axis_m]) / ellipsoid.semi_major_axis_m
    o, d = origin * scale, direction * scale
    a, b, c = np.einsum("ni,ni->n", d, d), np.einsum("ni,ni->n", o, d), np.einsum("ni,ni->n", o, o) - 1.0
    under = b * b - a * c
    distance = np.where((under > 0.0) & (b < 0.0), (-b - np.sqrt(np.maximum(under, 0.0))) / a, np.nan)
    distance = np.where(distance > 0.0, distance, np.nan)
    return origin + distance[:, None] * direction, distance


def _samples(result, name: str, body: str):
    """``(t, position, velocity)`` of the spacecraft from the central body."""
    position, velocity = (result.series.get(f"{name}.{part}") for part in ("position_N", "velocity_N"))
    if position is None or velocity is None or len(position.time_s) < 2:
        raise PayloadError(f"{name}: the run recorded no position and velocity")
    t, keep = np.unique(np.asarray(position.time_s, dtype=float), return_index=True)
    r = np.asarray(position.data, dtype=float)[keep]
    centre = result.series.get(f"ephemeris.{body}.position_N")
    if centre is not None:
        r = r - _at(centre, t)
    return t, r, _at(velocity, t)


def _track(result, name: str, body: str, t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Position and velocity of another spacecraft at the times ``t``."""
    when, r, v = _samples(result, name, body)
    return tuple(np.column_stack([np.interp(t, when, data[:, k]) for k in range(3)]) for data in (r, v))


def _at(series, t: np.ndarray) -> np.ndarray:
    data = np.asarray(series.data, dtype=float)
    return np.column_stack([np.interp(t, series.time_s, data[:, k]) for k in range(data.shape[1])])


def _look_axes(result, payload, spacecraft, t, r, v) -> tuple[np.ndarray, np.ndarray, bool]:
    """``(right, look, attitude known)``: unit vectors (n, 3), inertial."""
    attitude = result.series.get(f"{spacecraft.name}.attitude_sigma_BN")
    if attitude is not None and len(attitude.time_s):
        times = np.asarray(attitude.time_s, dtype=float)
        dcm_bn = mrp_to_dcm(np.asarray(attitude.data, dtype=float)[nearest_sample(times, t)])
        _along, right, look = outline.axes(payload, spacecraft)
        return np.einsum("nji,j->ni", dcm_bn, right), np.einsum("nji,j->ni", dcm_bn, look), True
    down = -_unit(r)
    right = _unit(np.cross(down, v))
    angle = np.radians(payload.off_nadir_deg)
    return (np.cos(angle) * right - np.sin(angle) * down, np.cos(angle) * down + np.sin(angle) * right, False)


def _orientation(result, scenario, body: str, t: np.ndarray) -> tuple[np.ndarray, list[str]]:
    dcm = earth_geometry.recorded_dcm(result, body, t)
    if dcm is not None:
        return dcm, []
    if body == "earth":
        return earth_geometry.earth_dcm(scenario.epoch_utc, t), []
    return np.broadcast_to(np.eye(3), (len(t), 3, 3)), [
        f"The run did not record the rotation of {body}: the places are given without it."]


def _sun_from_centre(result, scenario, body: str, t: np.ndarray) -> np.ndarray | None:
    sun = result.series.get("ephemeris.sun.position_N")
    if sun is not None:
        centre = result.series.get(f"ephemeris.{body}.position_N")
        return _at(sun, t) - (_at(centre, t) if centre is not None else 0.0)
    return earth_geometry.erfa_sun(scenario.epoch_utc, t) if body == "earth" else None


def payload_over_run(result, scenario, name: str, spacecraft_name: str) -> OverRun:
    """The payload ``name`` of ``scenario`` on ``spacecraft_name`` along the
    run ``result``. Raises :class:`PayloadError` with the reason when there
    is nothing to show."""
    case = design_case(scenario, name)
    payload = next(item for item in scenario.payloads.items if item.name == name)
    spacecraft = next((sc for sc in payload.carriers(scenario) if sc.name == spacecraft_name), None)
    if spacecraft is None:
        raise PayloadError(f"{spacecraft_name!r} does not carry {name!r}")
    body = scenario.gravity.central_body
    ellipsoid = geodesy.ellipsoid_for(body, constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM[body] * 1e3)
    t, r, v = _samples(result, spacecraft_name, body)
    right, look, pointed = _look_axes(result, payload, spacecraft, t, r, v)
    dcm, notes = _orientation(result, scenario, body, t)
    if not pointed:
        notes.append("The run has no attitude: the payload looks down, with its angle off nadir.")
    if float(np.median(np.diff(t))) > _COARSE_STEP_S:
        notes.append(f"The run has a sample each {float(np.median(np.diff(t))):.0f} s: the area is a rough one.")

    def fixed(vectors):
        return np.einsum("nij,nj->ni", dcm, vectors)

    origin, look_f, right_f = fixed(r), fixed(look), fixed(right)
    place, distance = _meet(origin, look_f, ellipsoid)
    ratio = (ellipsoid.semi_major_axis_m / ellipsoid.semi_minor_axis_m) ** 2
    up = _unit(place * np.array([1.0, 1.0, ratio]))
    incidence = np.degrees(np.arccos(np.clip(-np.einsum("ni,ni->n", up, look_f), -1.0, 1.0)))
    half = np.radians(half_angles_deg(payload)[0])
    ends = [_meet(origin, np.cos(half) * look_f + side * np.sin(half) * right_f, ellipsoid)[0] for side in (-1.0, 1.0)]
    strip = ends[1] - ends[0]
    chord = np.linalg.norm(strip, axis=1)
    swath = 2.0 * ellipsoid.semi_major_axis_m * np.arcsin(np.clip(chord / 2.0 / ellipsoid.semi_major_axis_m, 0.0, 1.0))
    speed = np.linalg.norm(np.cross(np.gradient(place, t, axis=0), strip / chord[:, None]), axis=1)  # [m/s] across the strip
    kind = KINDS[payload.kind]
    orbit_speed = np.linalg.norm(v, axis=1)  # and that of a place which stays at the same angle from the spacecraft:
    ground_speed = orbit_speed * np.einsum("ni,ni->n", place, origin) / np.einsum("ni,ni->n", origin, origin)
    along, across = (kind.resolution_m(payload.design, distance, incidence, ground_speed, orbit_speed)
                     if kind.resolution_m is not None else (np.nan, np.full(t.shape, np.nan)))
    sun_n = _sun_from_centre(result, scenario, body, t)
    elevation = np.full(len(t), np.nan)
    if sun_n is not None:
        elevation = np.degrees(np.arcsin(np.clip(np.einsum("ni,ni->n", _unit(fixed(sun_n) - place), up), -1.0, 1.0)))
    down = -_unit(r)
    off_nadir = np.degrees(np.arccos(np.clip(np.einsum("ni,ni->n", down, look), -1.0, 1.0)))
    usable = np.isfinite(swath) & (off_nadir >= kind.least_off_nadir_deg(payload.design))
    lowest = kind.min_sun_elevation_deg(payload.design)
    if lowest is not None:
        if sun_n is None:
            notes.append("The run did not record the Sun: day and night count alike.")
        else:
            usable &= np.nan_to_num(elevation, nan=-90.0) >= lowest
    own = (kind.along(payload, RunView(
        t, origin, look_f, place, ellipsoid.semi_major_axis_m, TimeBase(scenario.epoch_utc).epoch, case.view.mu_m3_s2, r, v,
        np.cross(right, look), dcm, off_nadir, ellipsoid, sun_n,
        lambda: {sc.name: _track(result, sc.name, body, t) for sc in scenario.spacecraft if sc.name != spacecraft_name}))
           if kind.along is not None else AlongRun())
    notes += own.notes
    if own.usable is not None:
        usable = np.asarray(own.usable, dtype=bool)
    elif not np.isfinite(swath).any():
        notes.append("It never sees the ground with its whole width: check its look direction, and the pointing of "
                     "the spacecraft in the run.")
    elif not usable.any():
        notes.append(f"It sees the ground only where the Sun is lower than {lowest:g} deg." if lowest is not None else
                     f"It must look more than {kind.least_off_nadir_deg(payload.design):.3g} deg to the side, and never does.")
    return OverRun(
        name, spacecraft_name, t, np.degrees(np.arcsin(np.clip(up[:, 2], -1.0, 1.0))),
        np.degrees(np.arctan2(place[:, 1], place[:, 0])),
        off_nadir, incidence, distance / 1e3,
        np.broadcast_to(along, t.shape).astype(float), across, swath / 1e3,
        swath * speed / 1e6 * kind.area_part(payload.design, distance), elevation, usable, payload.duty_cycle,
        case.rate_bps if own.rate_bps is None else own.rate_bps, notes, kind.images, kind.ground, kind.stores,
        own)


def summary(found: OverRun) -> list[Value]:
    """What the run comes to. Ranges are over the time in which the payload can work."""
    days = float(found.time_s[-1] - found.time_s[0]) / SECONDS_PER_DAY
    values = [Value("Time covered", days, "days", "Of the run."),
              Value("Can work", 100.0 * found.usable_part, "%", "It sees the ground, in enough sunlight or far enough to the side where it needs that."),
              Value("Works", 100.0 * found.work_part, "%", "Its duty cycle, or less when it cannot work so long.")]
    if not found.usable.any():
        return values
    if found.images:
        rate = found.area_rate_km2_s[found.usable]
        rate = rate[np.isfinite(rate)]
        mean_rate = float(rate.mean()) if len(rate) else 0.0
        values.append(Value("Area in a day", mean_rate * found.work_part * SECONDS_PER_DAY, "km²/day",
                            "Places seen twice count twice."))
    if found.stores:
        values.append(Value("Data in a day", found.rate_bps * found.work_part * SECONDS_PER_DAY / 1e9, "Gbit",
                            "After the compression."))
    values += found.own.values
    for name, label, unit in CHANNELS[:6] if found.images else ():
        numbers = getattr(found, name)[found.usable]
        values += [Value(f"{label}, least", float(np.min(numbers)), unit), Value(f"{label}, most", float(np.max(numbers)), unit)]
    return values


def csv_text(found: OverRun) -> str:
    """The values at every time as CSV, with the units in the heads; for a kind that has events, one row for each."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    if found.own.listing is not None:
        writer.writerow(found.own.listing[0])
        writer.writerows(found.own.listing[1])
        return out.getvalue()
    writer.writerow(["time [s]", *(f"{label} [{unit}]" if unit else label for label, unit, _data in found.channels), "can work"])
    columns = [found.time_s, *(np.asarray(data) for _label, _unit, data in found.channels)]
    for index, usable in enumerate(found.usable):
        writer.writerow([*("" if np.isnan(column[index]) else f"{float(column[index]):.10g}" for column in columns),
                         "yes" if usable else "no"])
    return out.getvalue()
