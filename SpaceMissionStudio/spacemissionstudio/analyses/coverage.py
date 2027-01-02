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
"""How often a run's spacecraft see each place on the Earth, and how long
the place waits in between (GMAT review GM-02, decisions CV-1 to CV-12).

**The places** are the centres of cells of about equal area: rows of
``cell_deg`` in latitude, each cut into as many cells as its circle holds
(:func:`cells`). Shares are of area.

**What sees a place** (:class:`Look`): a spacecraft at or above an
elevation; also inside a cone straight down, or inside the field of view of
one of its cameras or antennas as it points in the run, or in reach of one of its
payloads (``payloads.sight``, decisions CV-8 to CV-12); and with the Sun up
at the place, when daylight counts. An access lasts while at least
``at_least`` of the spacecraft see the place.

**How it looks.** Each spacecraft moves over the ground in coarse steps of
about 4 deg. A step is looked at finely only for the places its footprint
can reach (:func:`_accesses`): at samples a quarter of the footprint's
radius apart, with the moments of rise and set interpolated between them. A
place in the outermost 0.8 % of a swath can be missed. What sees a place is
one condition or several that hold at once; each has its own moments, so a
payload that sees only a line finds its places too (:func:`_crossings`).

**The numbers** (:class:`Coverage`), for each place:

* the accesses, and the time in view;
* a gap is the time from the end of an access to the start of the next. The
  mean gap is of those only;
* the longest gap also counts the time before the first access and after
  the last: the gap is at least as long as that.
"""

from __future__ import annotations

import csv
import io
import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from .. import constants
from ..engine import geodesy
from ..engine.attitude import mrp_to_dcm
from ..engine.trajectory_difference import hermite_states
from ..operations import geometry

DEFAULT_ELEVATION_DEG = 10.0  # [deg]
DEFAULT_SUN_ELEVATION_DEG = 10.0  # [deg] what an optical camera needs at the place
DEFAULT_CELL_DEG = 2.0  # [deg] 222 km
MAX_CELLS = 70_000  # [-] 1 deg over the whole Earth is 41000
MAX_EVENTS = 40_000_000  # [-] rises and sets, about 1 GB
_COARSE_RAD = 0.066  # [rad] over the ground in a coarse step
_FINE_RAD = 0.0165  # [rad] at most in a fine one
_FINE_PER_RADIUS = 4.0  # [-] fine steps in the radius of the footprint
_LONGEST_FINE_S = 60.0  # [s]
_SHORTEST_FINE_S = 0.1  # [s]
_SLACK_RAD = 0.012  # [rad] of the coarse look: the sphere against the ellipsoid, and the step's curve
_NODE_S = 600.0  # [s]
_ZERO_STEPS = 4  # [-] to a hundredth of a second
_PAYLOAD_ZERO_STEPS = 8  # [-] to some nanoseconds: a line of pixels passes a place in less than a millisecond
_TURN_RAD = 0.035  # [rad] of a payload in a fine step at most
_OFF_NADIR_SLACK_RAD = 0.02  # [rad] how much further it can look between two samples of the attitude
_BLOCK = 2_000_000  # [-] about how many fine samples are looked at together
_RADIUS_M = constants.EARTH_EQUATORIAL_RADIUS_M
_EARTH_RATE_RAD_S = 7.292115e-5  # [rad/s]
_DAY_S = 86400.0  # [s]
_ITEM_KINDS = ("camera", "antenna")  # the mounted items that look at the ground
REACHED_SHARES = (0.5, 0.9, 0.99)  # [-] of the region, whose moment the summary gives


class CoverageError(ValueError):
    """The coverage cannot be computed; the message says why."""


class CoverageCancelled(Exception):
    """The caller does not want the answer any more."""


@dataclass(frozen=True)
class Region:
    """The part of the Earth looked at, and the size of its cells."""

    south_deg: float = -90.0
    north_deg: float = 90.0
    west_deg: float = -180.0
    east_deg: float = 180.0
    cell_deg: float = DEFAULT_CELL_DEG


@dataclass(frozen=True)
class Look:
    """What sees a place (module docstring)."""

    elevation_deg: float = DEFAULT_ELEVATION_DEG
    cone_deg: float | None = None  # [deg] the full angle of a cone straight down
    item: str = ""  # a mounted camera or antenna, as it points in the run
    at_least: int = 1  # [-] spacecraft at once
    sun_elevation_deg: float | None = None  # [deg] the Sun's at the place at least; None: day and night
    spacecraft: tuple[str, ...] = ()  # empty: every spacecraft of the run
    payload: str = ""  # of the scenario's payloads, as it points in the run, with its own limits


WHOLE_EARTH, USUAL_LOOK = Region(), Look()


@dataclass(frozen=True)
class Cells:
    latitude_deg: np.ndarray  # (n,) of the centres, south to north, each row west to east
    longitude_deg: np.ndarray  # (n,)
    area: np.ndarray  # (n,) [-] share of the region
    row_edges_deg: np.ndarray  # (rows + 1,)
    row_start: np.ndarray  # (rows + 1,) the index of each row's first cell
    region: Region

    def index_at(self, latitude_deg, longitude_deg) -> np.ndarray:
        """The cell of each place, -1 outside the region."""
        latitude, longitude = np.broadcast_arrays(np.asarray(latitude_deg, float), np.asarray(longitude_deg, float))
        region, rows = self.region, len(self.row_start) - 1
        span = region.east_deg - region.west_deg
        row = np.clip(np.searchsorted(self.row_edges_deg, latitude, side="right") - 1, 0, rows - 1)
        count = np.diff(self.row_start)[row]
        east = (longitude - region.west_deg) % 360.0
        column = np.minimum((east / span * count).astype(int), count - 1)
        inside = (latitude >= region.south_deg) & (latitude <= region.north_deg) & (east <= span)
        return np.where(inside, self.row_start[row] + column, -1)


@dataclass
class Coverage:
    """The coverage of :attr:`cells`, one number a cell (module docstring)."""

    cells: Cells
    look: Look
    epoch_utc: str
    spacecraft: list[str]
    start_s: float  # [s] after the epoch
    end_s: float  # [s]
    accesses: np.ndarray  # (n,) [-]
    in_view_s: np.ndarray  # (n,) [s]
    first_s: np.ndarray  # (n,) [s] after the start; inf: never seen
    mean_gap_s: np.ndarray  # (n,) [s]; nan: fewer than two accesses
    longest_gap_s: np.ndarray  # (n,) [s]
    notes: list[str] = field(default_factory=list)

    @property
    def length_s(self) -> float:
        return self.end_s - self.start_s

    @property
    def seen(self) -> np.ndarray:
        return self.accesses > 0

    def average(self, values: np.ndarray, where: np.ndarray | None = None) -> float:
        """The mean over the area of the cells ``where`` a value is (nan: none)."""
        keep = np.isfinite(values) if where is None else np.isfinite(values) & where
        weight = self.cells.area[keep]
        return float(values[keep] @ weight / weight.sum()) if weight.sum() > 0.0 else math.nan

    def seen_share(self) -> float:
        return min(float(self.cells.area[self.seen].sum()), 1.0)

    def reached_s(self, share: float) -> float:
        """[s] after the start, when this share of the region has been seen once (inf: never)."""
        order = np.argsort(self.first_s)
        done = np.cumsum(self.cells.area[order])
        at = int(np.searchsorted(done, share - 1e-9))
        return float(self.first_s[order[at]]) if at < len(order) else math.inf


# -- the places --------------------------------------------------------------


def cells(region: Region) -> Cells:
    """The cells of ``region``, of about ``cell_deg`` squared at the equator."""
    south, north, west, east = region.south_deg, region.north_deg, region.west_deg, region.east_deg
    if not -90.0 <= south < north <= 90.0:
        raise CoverageError("the latitudes must go from south to north, within -90 to 90 deg")
    if not (-180.0 <= west < 360.0 and 0.0 < east - west <= 360.0):
        raise CoverageError("the longitudes must go from west to east, by at most 360 deg")
    if not 0.05 <= region.cell_deg <= 30.0:
        raise CoverageError("the size of a cell must be from 0.05 to 30 deg")
    rows = max(1, math.ceil((north - south) / region.cell_deg - 1e-9))
    edges = np.linspace(south, north, rows + 1)
    middle = 0.5 * (edges[1:] + edges[:-1])
    counts = np.maximum(1, np.rint((east - west) * np.cos(np.radians(middle)) / region.cell_deg)).astype(int)
    if counts.sum() > MAX_CELLS:
        raise CoverageError(f"the region holds {counts.sum():,} cells, and {MAX_CELLS:,} are the most: choose larger "
                            "cells or a smaller region")
    latitude = np.repeat(middle, counts)
    longitude = np.concatenate([west + (np.arange(n) + 0.5) * (east - west) / n for n in counts])
    heights = np.sin(np.radians(edges[1:])) - np.sin(np.radians(edges[:-1]))
    area = np.repeat(heights / heights.sum() / counts, counts)
    return Cells(latitude, (longitude + 180.0) % 360.0 - 180.0, area, edges,
                 np.concatenate([[0], np.cumsum(counts)]), region)


def _sites(places: Cells) -> tuple[np.ndarray, np.ndarray]:
    """``(position [m], up)`` of each place on the WGS-84 ellipsoid, Earth-fixed."""
    position = np.array([geodesy.geodetic_to_pcpf(math.radians(a), math.radians(b), 0.0)
                         for a, b in zip(places.latitude_deg, places.longitude_deg)])
    a, b = np.radians(places.latitude_deg), np.radians(places.longitude_deg)
    return position, np.column_stack([np.cos(a) * np.cos(b), np.cos(a) * np.sin(b), np.sin(a)])


# -- one spacecraft ----------------------------------------------------------


def footprint_rad(radius_m, elevation_deg: float, half_cone_rad: float | None):
    """The angle at the Earth's centre from the sub-satellite point to the
    edge of what is seen from ``radius_m``, on a sphere."""
    elevation = math.radians(elevation_deg)
    reach = np.arccos(np.clip(_RADIUS_M * math.cos(elevation) / radius_m, -1.0, 1.0)) - elevation
    if half_cone_rad is not None and half_cone_rad < math.pi / 2.0:
        sine = radius_m * math.sin(half_cone_rad) / _RADIUS_M
        reach = np.where(sine < 1.0, np.minimum(reach, np.arcsin(np.minimum(sine, 1.0)) - half_cone_rad), reach)
    return np.maximum(reach, 0.0)


class _Earth:
    """The Earth's orientation over the run: the recorded one, or the one
    that the run used, each :data:`_NODE_S` and turned about the pole in
    between (0.1 m on the ground)."""

    def __init__(self, result, epoch_utc: str, start_s: float, end_s: float) -> None:
        self.epoch_utc, self._first = epoch_utc, start_s
        nodes = np.minimum(start_s + _NODE_S * np.arange(math.ceil((end_s - start_s) / _NODE_S) + 1), end_s)
        dcm = geometry.recorded_dcm(result, "earth", nodes)
        self._dcm = dcm if dcm is not None else geometry.earth_dcm(epoch_utc, nodes, end_s)
        self._nodes = nodes

    def fixed(self, t: np.ndarray, vectors_n: np.ndarray) -> np.ndarray:
        """Inertial vectors (n, 3) at ``t`` (n,) in the Earth-fixed frame."""
        node = np.clip(np.rint((t - self._first) / _NODE_S).astype(int), 0, len(self._nodes) - 1)
        x, y, z = np.einsum("nij,nj->ni", self._dcm[node], vectors_n).T
        turned = _EARTH_RATE_RAD_S * (t - self._nodes[node])
        c, s = np.cos(turned), np.sin(turned)
        return np.column_stack([c * x + s * y, c * y - s * x, z])


class _Craft:
    """One spacecraft's place and look direction in the run, Earth-fixed."""

    zero_steps = _ZERO_STEPS

    def __init__(self, result, scenario, spacecraft, look: Look) -> None:
        name = spacecraft.name
        position, velocity = (result.series.get(f"{name}.{part}") for part in ("position_N", "velocity_N"))
        if position is None or velocity is None or len(position.time_s) < 2:
            raise CoverageError(f"{name}: the run recorded no position and velocity")
        self.name, self.look = name, look
        self.lowest_deg = look.elevation_deg  # [deg] above the horizon of a place that it sees
        self.t, keep = np.unique(np.asarray(position.time_s, dtype=float), return_index=True)
        self._r = np.asarray(position.data, dtype=float)[keep]
        centre = result.series.get("ephemeris.earth.position_N")
        if centre is not None:
            self._r = self._r - np.column_stack([np.interp(self.t, centre.time_s, centre.data[:, k]) for k in range(3)])
        self._v = np.column_stack([np.interp(self.t, velocity.time_s, velocity.data[:, k]) for k in range(3)])
        self.half_cone_rad = math.radians(look.cone_deg / 2.0) if look.cone_deg is not None else None
        self._axis_t = self._axis_n = None
        if look.item:
            self._read_item(result, spacecraft, look.item)

    def _read_item(self, result, spacecraft, wanted: str) -> None:
        item = next(one for one in looking_items(spacecraft) if one.name == wanted)
        attitude = result.series.get(f"{self.name}.attitude_sigma_BN")
        if attitude is None:
            raise CoverageError(f"{self.name}: the run recorded no attitude, so it is not known where {wanted} points")
        self.half_cone_rad = math.radians(min(item.field_of_view_deg, 360.0) / 2.0)
        self._axis_t = np.asarray(attitude.time_s, dtype=float)
        axis = np.asarray(item.boresight_b, dtype=float)
        self._axis_n = np.einsum("nji,j->ni", mrp_to_dcm(np.asarray(attitude.data, dtype=float)),
                                 axis / np.linalg.norm(axis))

    @property
    def tilted(self) -> bool:
        """Whether it can look to a side: every place above the elevation can be inside."""
        return self._axis_n is not None

    def _radius_and_rate(self) -> tuple[np.ndarray, np.ndarray]:
        """[m] from the Earth's centre, and [rad/s] over the ground at most."""
        radius = np.linalg.norm(self._r, axis=1)
        return radius, np.linalg.norm(self._v, axis=1) / radius + _EARTH_RATE_RAD_S

    def step_s(self) -> float:
        """[s] the fine step: a part of the footprint, and of the turn of the item."""
        radius, rate = self._radius_and_rate()
        reach = footprint_rad(radius, self.lowest_deg, self.half_cone_rad)
        if not (reach > 0.0).any():
            raise CoverageError(f"{self.name} sees no place at this elevation")
        step = float(np.min(np.minimum(np.where(reach > 0.0, reach, np.inf) / _FINE_PER_RADIUS, _FINE_RAD) / rate))
        if self._axis_n is not None and len(self._axis_t) > 1:
            turned = np.linalg.norm(np.diff(self._axis_n, axis=0), axis=1) / np.diff(self._axis_t)  # [rad/s]
            step = min(step, self.half_cone_rad / _FINE_PER_RADIUS / max(float(turned.max()), 1e-9))
        return min(max(step, _SHORTEST_FINE_S), _LONGEST_FINE_S)

    def at(self, t: np.ndarray, earth: _Earth) -> list[np.ndarray]:
        """What :meth:`sight` needs at ``t``: the place [m] first, then the look direction."""
        r = earth.fixed(t, hermite_states(t, self.t, self._r, self._v)[0])
        axis = -r
        if self._axis_n is not None:
            axis = earth.fixed(t, np.column_stack([np.interp(t, self._axis_t, self._axis_n[:, k]) for k in range(3)]))
        return [r, axis / np.linalg.norm(axis, axis=1)[:, None]]

    def sight(self, sites: np.ndarray, up: np.ndarray) -> _Sight:
        return _Sight(sites, up, self.look, self.half_cone_rad)


class _PayloadCraft(_Craft):
    """One spacecraft with one of its payloads (``payloads.sight``). A run
    without an attitude has the payload look down, with its angle off nadir."""

    zero_steps = _PAYLOAD_ZERO_STEPS

    def __init__(self, result, scenario, spacecraft, look: Look) -> None:
        from ..payloads import sight

        super().__init__(result, scenario, spacecraft, look)
        self._payload = next(one for one in sight.covering(scenario) if one.name == look.payload)
        self.limits = sight.limits(self._payload)
        self.lowest_deg = max(look.elevation_deg, self.limits.elevation_deg)
        attitude = result.series.get(f"{self.name}.attitude_sigma_BN")
        self._axes_n = None
        if attitude is not None and len(attitude.time_s):
            try:
                axes = sight.axes(self._payload, spacecraft)
            except sight.PayloadError as exc:
                raise CoverageError(f"{look.payload}: {exc}") from exc
            self._axis_t = np.asarray(attitude.time_s, dtype=float)
            self._axes_n = np.einsum("nji,kj->nki", mrp_to_dcm(np.asarray(attitude.data, dtype=float)), axes)
        self.half_cone_rad = min(self._farthest_off_nadir_rad() + self.limits.corner_rad + _OFF_NADIR_SLACK_RAD, math.pi / 2.0)

    def _farthest_off_nadir_rad(self) -> float:
        """Of the look direction in the run: the places further out need no look."""
        if self._axes_n is None:
            return math.radians(abs(self._payload.off_nadir_deg))
        r = np.column_stack([np.interp(self._axis_t, self.t, self._r[:, k]) for k in range(3)])
        down = -np.einsum("ni,ni->n", r, self._axes_n[:, 2]) / np.linalg.norm(r, axis=1)
        return float(np.arccos(np.clip(down.min(), -1.0, 1.0)))

    def step_s(self) -> float:
        """[s] the fine step. The edges are crossed exactly, so it follows from how much the way of a place
        through the field of view bends in a step: by a small part of the half width."""
        radius, rate = self._radius_and_rate()
        half = self.limits.narrowest_rad
        width = half * (float(radius.min()) / _RADIUS_M - 1.0)  # [rad] at the Earth's centre
        step = min(_FINE_RAD, self.limits.step_rad(width)) / float(rate.max())
        if self._axes_n is not None and len(self._axis_t) > 1:
            turned = np.linalg.norm(np.diff(self._axes_n, axis=0), axis=2).max(axis=1) / np.diff(self._axis_t)  # [rad/s]
            step = min(step, min(_TURN_RAD, self.limits.step_rad(half)) / max(float(turned.max()), 1e-9))
        return min(max(step, _SHORTEST_FINE_S), _LONGEST_FINE_S)

    def at(self, t: np.ndarray, earth: _Earth) -> list[np.ndarray]:
        """The place [m], and the payload's directions along, right and look."""
        r, v = hermite_states(t, self.t, self._r, self._v)
        if self._axes_n is None:
            from ..payloads.sight import looking_down

            axes = looking_down(r, v, self._payload.off_nadir_deg)
        else:
            axes = [np.column_stack([np.interp(t, self._axis_t, self._axes_n[:, row, k]) for k in range(3)])
                    for row in range(3)]
        return [earth.fixed(t, r), *(earth.fixed(t, axis / np.linalg.norm(axis, axis=1)[:, None]) for axis in axes)]

    def notes(self, look: Look, cell_deg: float) -> list[str]:
        """What the payload itself adds to the choices of ``look``."""
        said = self.limits.notes(self._payload.name, look.elevation_deg, look.sun_elevation_deg)
        height = float(np.median(np.linalg.norm(self._r, axis=1))) / _RADIUS_M - 1.0  # [-] of the Earth's radius
        if 2.0 * math.tan(self.limits.half_across_rad) * height < math.radians(cell_deg):
            said.append(f"The strip that {self._payload.name} sees is narrower than a cell: a single place tells little, and "
                        "the numbers of many places together are right. Choose smaller cells to see the strips.")
        if self._axes_n is None:
            said.append(f"The run has no attitude: {self._payload.name} looks down, with its angle off nadir of "
                        f"{self._payload.off_nadir_deg:g} deg.")
        return said

    def sight(self, sites: np.ndarray, up: np.ndarray):
        from ..payloads.sight import Sight

        return Sight(sites, up, self.limits, self.lowest_deg, self.look.sun_elevation_deg)


def looking_items(spacecraft) -> list:
    """The mounted cameras and antennas of ``spacecraft`` with a boresight and a field of view."""
    from .sky_view import sky_items

    return [item for item in sky_items(spacecraft) if item.kind in _ITEM_KINDS and item.field_of_view_deg]


def item_names(scenario) -> list[str]:
    """The names a :class:`Look` can give as its ``item``, in the scenario's order."""
    return list(dict.fromkeys(item.name for spacecraft in scenario.spacecraft for item in looking_items(spacecraft)))


class _Sight:
    """What a spacecraft sees: :meth:`margin` is 0 or more while it sees a place."""

    def __init__(self, sites: np.ndarray, up: np.ndarray, look: Look, half_cone_rad: float | None) -> None:
        self._sites, self._up = sites, up
        self._elevation = math.sin(math.radians(look.elevation_deg))
        self._cone = math.cos(half_cone_rad) if half_cone_rad is not None else None
        self._sun = math.sin(math.radians(look.sun_elevation_deg)) if look.sun_elevation_deg is not None else None
        self.needs_sun = self._sun is not None

    def margins(self, cell: np.ndarray, r: np.ndarray, axis: np.ndarray, sun: np.ndarray | None = None) -> np.ndarray:
        """``(1, n, k)``: :meth:`margin` as the one condition."""
        return self.margin(cell, r, axis, sun)[None]

    def margin(self, cell: np.ndarray, r: np.ndarray, axis: np.ndarray, sun: np.ndarray | None) -> np.ndarray:
        """For the places ``cell`` (n,) and, each, k moments: the spacecraft
        (n, k, 3) [m], its look direction and the Sun's, Earth-fixed."""
        line = r - self._sites[cell][:, None, :]
        distance = np.sqrt(np.einsum("pkj,pkj->pk", line, line))
        margin = np.einsum("pkj,pj->pk", line, self._up[cell]) / distance - self._elevation
        if self._cone is not None:
            margin = np.minimum(margin, -np.einsum("pkj,pkj->pk", line, axis) / distance - self._cone)
        if self._sun is not None:
            margin = np.minimum(margin, np.einsum("pkj,pj->pk", sun, self._up[cell]) - self._sun)
        return margin


def _accesses(craft: _Craft, earth: _Earth, sites: np.ndarray, up: np.ndarray, start_s: float, end_s: float,
              cancelled: Callable[[], bool]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The rises and sets of ``craft``: ``(cell, time [s], +1 or -1)``."""
    fine = craft.step_s()
    rate = float(np.max(np.linalg.norm(craft._v, axis=1) / np.linalg.norm(craft._r, axis=1))) + _EARTH_RATE_RAD_S
    per = max(1, int(_COARSE_RAD / (rate * fine)))  # fine steps in a coarse one
    steps = max(1, math.ceil((end_s - start_s) / (per * fine)))
    fine = (end_s - start_s) / (steps * per)
    largest = float(np.linalg.norm(craft._r, axis=1).max())
    reach = float(footprint_rad(largest, craft.lowest_deg, None if craft.tilted else craft.half_cone_rad))
    # From the middle of a coarse step: the edge of the footprint, half the way of the step, and the slack.
    near = math.cos(min(reach + 0.5 * rate * per * fine + _SLACK_RAD, math.pi))
    directions = (sites / np.linalg.norm(sites, axis=1)[:, None]).astype(np.float32)
    block = int(np.clip(_BLOCK / (len(sites) * (1.0 - near) / 2.0 * (per + 1) + 1.0), 1, 512))
    sight, found = craft.sight(sites, up), []
    for first in range(0, steps, block):
        if cancelled():
            raise CoverageCancelled
        many = min(block, steps - first)
        t = start_s + fine * np.arange(first * per, (first + many) * per + 1)
        tracks = craft.at(t, earth)
        if sight.needs_sun:
            sun = earth.fixed(t, geometry.erfa_sun(earth.epoch_utc, t))
            tracks.append(sun / np.linalg.norm(sun, axis=1)[:, None])
        middle = tracks[0][per // 2::per][:many]
        middle = (middle / np.linalg.norm(middle, axis=1)[:, None]).astype(np.float32)
        cell, step = np.nonzero(directions @ middle.T >= near)
        if not len(cell):
            continue
        index = step[:, None] * per + np.arange(per + 1)  # (pairs, per + 1) into t
        margins = sight.margins(cell, *(track[index] for track in tracks))

        def zero(part, low, high, pair, k, cell=cell, index=index, tracks=tracks):
            def between(share):
                at = [_between(track, index[pair, k], share)[:, None, :] for track in tracks]
                return sight.margins(cell[pair], *at)[part, :, 0]

            return _zero(low, high, between, craft.zero_steps)

        found.extend(_crossings(cell, index, margins, t, fine, zero, first == 0, first + many == steps))
    if not found:
        return np.zeros(0, int), np.zeros(0), np.zeros(0, np.int8)
    return tuple(np.concatenate(part) for part in zip(*found))


def _between(track: np.ndarray, first: np.ndarray, share: np.ndarray) -> np.ndarray:
    """``track`` (n, 3) at ``share`` of the step after each sample
    ``first``, on the parabola through three samples (some metres)."""
    if len(track) < 3:
        return track[first] + share[:, None] * (track[first + 1] - track[first])
    base = np.clip(first - 1, 0, len(track) - 3)
    x = first - base + share
    weights = ((x - 1.0) * (x - 2.0) / 2.0, x * (2.0 - x), x * (x - 1.0) / 2.0)
    return sum(weight[:, None] * track[base + k] for k, weight in enumerate(weights))


def _crossings(cell, index, margins, t, fine: float, zero: Callable, is_first: bool, is_last: bool) -> list[tuple]:
    """The rises and sets in one block, as :func:`_accesses` gives them, from
    ``margins`` (conditions, pairs, samples). A place in view at the run's
    start rises there, one at its end sets there. In a step, a place is in
    view from the last condition that begins to hold to the first that ends;
    it can come and go between two samples. ``zero(part, low, high, pair,
    k)``: when the condition ``part`` changes, as a share of the step."""
    holds = margins >= 0.0
    inside = holds.all(axis=0)
    pair, k = np.nonzero((holds[..., :-1] | holds[..., 1:]).all(axis=0) & ~(inside[:, :-1] & inside[:, 1:]))
    start, end = np.zeros(len(pair)), np.ones(len(pair))
    for part, margin in enumerate(margins):
        low, high = margin[pair, k], margin[pair, k + 1]
        for edge, changes, later in ((start, (low < 0.0) & (high >= 0.0), np.maximum),
                                     (end, (low >= 0.0) & (high < 0.0), np.minimum)):
            if changes.any():
                edge[changes] = later(edge[changes], zero(part, low[changes], high[changes], pair[changes], k[changes]))
    was, stays = inside[pair, k], inside[pair, k + 1]
    seen = was | stays | (end > start)
    out = []
    for sign, edge, keep in ((1, start, seen & ~was), (-1, end, seen & ~stays)):
        when = t[index[pair[keep], k[keep]]] + fine * edge[keep]
        out.append((cell[pair[keep]], when, np.full(len(when), sign, np.int8)))
    if is_first:
        begins = (index[:, 0] == 0) & inside[:, 0]
        out.append((cell[begins], np.full(int(begins.sum()), t[0]), np.ones(int(begins.sum()), np.int8)))
    if is_last:
        ends = (index[:, -1] == len(t) - 1) & inside[:, -1]
        out.append((cell[ends], np.full(int(ends.sum()), t[-1]), np.full(int(ends.sum()), -1, np.int8)))
    return out


def _zero(low, high, between: Callable, steps: int) -> np.ndarray:
    """The share of each step at which the margin, ``low`` at its start and
    ``high`` at its end, is 0 (false position, Illinois). ``between(share)``:
    the margin inside the steps."""
    left, right = np.zeros(len(low)), np.ones(len(low))
    low, high = low.copy(), high.copy()
    share = left
    for _ in range(steps):
        share = (left * high - right * low) / (high - low)
        value = between(share)
        same = (value >= 0.0) == (low >= 0.0)  # the zero lies after this moment
        left, right = np.where(same, share, left), np.where(same, right, share)
        low, high = np.where(same, value, low / 2.0), np.where(same, high / 2.0, value)
    return share


# -- all of them -------------------------------------------------------------


def _together(cell: np.ndarray, when: np.ndarray, sign: np.ndarray, at_least: int
              ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(cell, start [s], end [s])`` of the times with ``at_least``
    spacecraft at once, by cell and time. A set and a rise at one moment
    leave no gap."""
    order = np.lexsort((-sign, when, cell))
    cell, when, sign = cell[order], when[order], sign[order]
    depth = np.cumsum(sign, dtype=np.int64)  # it comes back to 0 at the end of each cell
    rise = (sign > 0) & (depth == at_least)
    fall = (sign < 0) & (depth == at_least - 1)
    keep = when[fall] > when[rise]
    return cell[rise][keep], when[rise][keep], when[fall][keep]


def _numbers(count: int, cell, start, end, first_s: float, last_s: float) -> dict:
    """The arrays of :class:`Coverage` from the accesses of ``count`` cells."""
    accesses = np.bincount(cell, minlength=count)
    in_view = np.bincount(cell, weights=end - start, minlength=count)
    first, last = np.full(count, math.inf), np.full(count, -math.inf)
    np.minimum.at(first, cell, start)
    np.maximum.at(last, cell, end)
    same = cell[1:] == cell[:-1]
    gap, of = (start[1:] - end[:-1])[same], cell[1:][same]
    longest = np.where(accesses > 0, np.maximum(first - first_s, last_s - last), last_s - first_s)
    np.maximum.at(longest, of, gap)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = np.bincount(of, weights=gap, minlength=count) / np.bincount(of, minlength=count)
    return {"accesses": accesses, "in_view_s": in_view, "first_s": first - first_s, "mean_gap_s": mean,
            "longest_gap_s": longest}


def _covering(scenario) -> list:
    from ..payloads.sight import covering

    return covering(scenario)


def payload_names(scenario) -> list[str]:
    """The names a :class:`Look` can give as its ``payload``, in the scenario's order."""
    return [payload.name for payload in _covering(scenario) if payload.carriers(scenario)]


def _those_with(have: list, chosen: list, look: Look, nothing: str) -> list:
    """``have``, the spacecraft of ``chosen`` that can look so; refused when one that was asked for cannot."""
    if not have or look.spacecraft and len(have) < len(chosen):
        raise CoverageError(f"{next(sc.name for sc in chosen if sc not in have)} has {nothing}")
    return have


def check(look: Look, region: Region, scenario) -> tuple[list, Cells]:
    """The spacecraft to look from and the places. Choices that cannot be
    answered are refused here, before a run."""
    if scenario.gravity.central_body != "earth":
        raise CoverageError("coverage is computed on the Earth, and the scenario has another central body")
    if not 0.0 <= look.elevation_deg < 90.0:
        raise CoverageError("the elevation must be from 0 to below 90 deg")
    if look.cone_deg is not None and not 0.0 < look.cone_deg <= 180.0:
        raise CoverageError("the cone must be above 0 and at most 180 deg")
    if look.sun_elevation_deg is not None and not -90.0 <= look.sun_elevation_deg < 90.0:
        raise CoverageError("the elevation of the Sun must be from -90 to below 90 deg")
    unknown = [name for name in look.spacecraft if name not in {sc.name for sc in scenario.spacecraft}]
    if unknown:
        raise CoverageError(f"the scenario has no spacecraft {unknown[0]!r}")
    chosen = [sc for sc in scenario.spacecraft if not look.spacecraft or sc.name in look.spacecraft]
    if look.item:
        have = [sc for sc in chosen if any(item.name == look.item for item in looking_items(sc))]
        chosen = _those_with(have, chosen, look, f"no camera or antenna {look.item!r} with a field of view")
    if look.payload:
        if look.item or look.cone_deg is not None:
            raise CoverageError("a payload has its own field of view: leave out the cone, the camera and the antenna")
        names = {name for payload in _covering(scenario) if payload.name == look.payload
                 for name in (sc.name for sc in payload.carriers(scenario))}
        have = [sc for sc in chosen if sc.name in names]
        chosen = _those_with(have, chosen, look, f"no payload {look.payload!r} that covers the ground")
    if not 1 <= look.at_least <= len(chosen):
        raise CoverageError(f"{look.at_least} spacecraft at once are asked for, and {len(chosen)} are looked from")
    return chosen, cells(region)


def of_run(result, scenario, look: Look = USUAL_LOOK, region: Region = WHOLE_EARTH,
           cancelled: Callable[[], bool] = lambda: False) -> Coverage:
    """The coverage of ``region`` in ``result``, a run of ``scenario``."""
    chosen, places = check(look, region, scenario)
    sites, up = _sites(places)
    craft = [(_PayloadCraft if look.payload else _Craft)(result, scenario, sc, look) for sc in chosen]
    start_s, end_s = max(float(one.t[0]) for one in craft), min(float(one.t[-1]) for one in craft)
    if end_s <= start_s:
        raise CoverageError("the run holds no time that all its spacecraft share")
    earth = _Earth(result, scenario.epoch_utc, start_s, end_s)
    found, total = [], 0
    for one in craft:
        found.append(_accesses(one, earth, sites, up, start_s, end_s, cancelled))
        total += len(found[-1][0])
        if total > MAX_EVENTS:
            raise CoverageError("too many accesses for the memory: choose larger cells, a smaller region or a shorter "
                                "run")
    cell, start, end = _together(*(np.concatenate(part) for part in zip(*found)), look.at_least)
    coverage = Coverage(places, look, scenario.epoch_utc, [one.name for one in craft], start_s, end_s,
                        **_numbers(len(sites), cell, start, end, start_s, end_s))
    if look.payload:
        coverage.notes += craft[0].notes(look, region.cell_deg)
    seen = coverage.accesses[coverage.seen]
    if not len(seen):
        coverage.notes.append("No place of the region is seen in this run.")
    elif float(np.median(seen)) < 3.0:
        coverage.notes.append("Most places are seen once or twice only: the gaps depend on where the run ends. Run for "
                              "longer.")
    return coverage


# -- as text -----------------------------------------------------------------

HEADERS = ("Latitude [°]", "Seen [%]", "Accesses [1/d]", "In view [min/d]", "Mean gap [h]", "Longest gap [h]")
#: What the numbers leave out, shown with them (docs/models).
LIMITS = ("A calculation on a clear, smooth Earth: clouds, terrain and the refraction of the air are not in it, and "
          "neither is what a camera can do in a day.")
NUMERIC = (1, 2, 3, 4, 5)


def _band_deg(region: Region) -> float:
    height = region.north_deg - region.south_deg
    return next((band for band in (10.0, 5.0, 2.0, 1.0) if height / band >= 4.0), height)


def rows(found: Coverage) -> list[tuple[str, ...]]:
    """The numbers of each band of latitude, north first."""
    region, band = found.cells.region, _band_deg(found.cells.region)
    edges = np.arange(math.floor(region.south_deg / band) * band, region.north_deg - 1e-9, band)
    out = []
    for low in edges[::-1]:
        inside = (found.cells.latitude_deg >= low) & (found.cells.latitude_deg < low + band)
        if not inside.any():
            continue
        area = found.cells.area[inside]
        south, north = max(low, region.south_deg), min(low + band, region.north_deg)
        out.append((f"{south:g} to {north:g}", f"{100.0 * area[found.seen[inside]].sum() / area.sum():.1f}",
                    *_texts(found, inside)))
    return out


def _three(value: float) -> str:
    """``value`` with two decimals, or three figures below 1. The time in view of a camera that takes lines is far less."""
    if 0.0 < value < 1e-5:
        return f"{value:.1e}"
    decimals = 2 if not 0.0 < value < 0.995 else min(1 - math.floor(math.log10(value)) + 1, 6)
    return f"{value:.{decimals}f}"


def _texts(found: Coverage, inside: np.ndarray) -> tuple[str, str, str, str]:
    """Accesses, time in view, mean gap (averages) and longest gap of the cells ``inside``."""
    days = found.length_s / _DAY_S
    gap = found.average(found.mean_gap_s, inside)
    seen = inside & found.seen
    longest = float(found.longest_gap_s[seen].max()) if seen.any() else math.nan
    return (_three(found.average(found.accesses / days, inside)),
            _three(found.average(found.in_view_s / 60.0 / days, inside)),
            "" if math.isnan(gap) else _three(gap / 3600.0), "" if math.isnan(longest) else _three(longest / 3600.0))


def summary(found: Coverage) -> list[tuple[str, str, str]]:
    """The region as a whole: ``(name, value, unit)``."""
    everywhere = np.ones(len(found.accesses), dtype=bool)
    accesses, in_view, gap, longest = _texts(found, everywhere)
    out = [("Seen at least once", f"{100.0 * found.seen_share():.1f}", "%"), ("Accesses", accesses, "1/d"),
           ("Time in view", in_view, "min/d"), ("Mean gap", gap or "none", "h" if gap else ""),
           ("Longest gap of a seen place", longest or "none", "h" if longest else "")]
    for share in REACHED_SHARES:
        when = found.reached_s(share)
        reached = math.isfinite(when)
        out.append((f"{100.0 * share:g} % seen after", _three(when / 3600.0) if reached else "not in this run",
                    "h" if reached else ""))
    return out


#: What a map can show: ``(key, name, unit)``.
QUANTITIES = (("longest", "Longest gap", "h"), ("mean", "Mean gap", "h"), ("accesses", "Accesses", "1/d"),
              ("in_view", "Time in view", "min/d"), ("first", "First seen after", "h"))


def values(found: Coverage, key: str) -> np.ndarray:
    """The quantity ``key`` of :data:`QUANTITIES` of each cell, in its unit; nan: none."""
    days = found.length_s / _DAY_S
    value = {"longest": found.longest_gap_s / 3600.0, "mean": found.mean_gap_s / 3600.0,
             "accesses": found.accesses / days, "in_view": found.in_view_s / 60.0 / days,
             "first": found.first_s / 3600.0}[key]
    return np.where(found.seen & np.isfinite(value), value, np.nan)


def place_text(found: Coverage, cell: int) -> str:
    """One place, for a tooltip: a line each of where, how often and how long."""
    latitude, longitude = found.cells.latitude_deg[cell], found.cells.longitude_deg[cell]
    where = (f"{abs(latitude):.1f}° {'N' if latitude >= 0 else 'S'}, "
             f"{abs(longitude):.1f}° {'E' if longitude >= 0 else 'W'}")
    if not found.accesses[cell]:
        return f"{where}\nNot seen in this run"
    lines = [where]
    for key, name, unit in QUANTITIES:
        value = values(found, key)[cell]
        if math.isfinite(value):
            lines.append(f"{name}: {_three(float(value))} {unit}")
    return "\n".join(lines)


def csv_text(found: Coverage) -> str:
    """One row a cell, for a spreadsheet or a map."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(("latitude_deg", "longitude_deg", "area_share", "accesses", "in_view_s", "first_access_s",
                     "mean_gap_s", "longest_gap_s"))
    for k in range(len(found.accesses)):
        first, mean = found.first_s[k], found.mean_gap_s[k]
        writer.writerow((f"{found.cells.latitude_deg[k]:.4f}", f"{found.cells.longitude_deg[k]:.4f}",
                         f"{found.cells.area[k]:.6e}", int(found.accesses[k]), f"{found.in_view_s[k]:.1f}",
                         f"{first:.1f}" if math.isfinite(first) else "", f"{mean:.1f}" if math.isfinite(mean) else "",
                         f"{found.longest_gap_s[k]:.1f}"))
    return out.getvalue()
