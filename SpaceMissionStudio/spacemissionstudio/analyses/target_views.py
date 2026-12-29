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
"""When the cameras of a run see the targets of Scenario › Operations
(decisions FOV-6 and FOV-7).

This is where the cameras really looked: the attitude of the run and the
outline of each camera (``engine.footprint``), step by step along the way:
an eighth of the camera's half width on the ground apart, 0.1° at most. It
is not the plan. ``operations.opportunities`` gives the times at which a
spacecraft could take a picture if it turned to the target.

A view starts and ends half way between the step without and the step with
the target in the field of view. A polygon is seen while the camera sees
any of its corners or of its sample points. The ground is the smooth
ellipsoid; clouds and daylight play no part.

:class:`TargetViews` takes the frames of a scene as they come, so a run in
progress and a finished one go the same way. It runs in a worker of the
app, never in a run's step (decision NP-1)."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from ..engine import footprint, geodesy
from ..operations import targets as target_files

MAX_POINTS = 64  # [-] of a polygon's sample points, spread over it
MAX_FRAMES = 200_000  # [-] of a finished run: all its samples, but for very long ones
_PER_HALF_WIDTH = 8  # [-] steps while the ground passes half a field of view
_FINEST_DEG, _COARSEST_DEG = 0.005, 0.1  # [deg] over the ground, between two steps
_BLOCK = 2_000_000  # [-] steps x points looked at together


@dataclass(frozen=True, eq=False)
class GroundTarget:
    """A target on the ground: its points [km], body-fixed, with their
    verticals, and a polygon's corners (latitude, longitude [deg])."""

    name: str
    points_km: np.ndarray  # (k, 3); the first is the aim point
    up: np.ndarray  # (k, 3) [-]
    latitude_deg: float  # [deg] geodetic, of the aim point
    longitude_deg: float  # [deg]
    corners_km: np.ndarray | None = None  # (n, 3) a polygon's


@dataclass
class View:
    """One time that a camera had a target in its field of view."""

    target: str
    spacecraft: str
    camera: str
    start_s: float  # [s]
    end_s: float  # [s]


def _sites(places, altitude_m: float) -> tuple[np.ndarray, np.ndarray]:
    lat, lon = np.radians(np.asarray(places, dtype=float).reshape(-1, 2)).T
    points = np.array([geodesy.geodetic_to_pcpf(a, b, altitude_m) for a, b in zip(lat, lon)]) / 1000.0
    return points, np.column_stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])


def ground_target(target) -> GroundTarget:
    """Of one ``schema.operations.TargetConfig``."""
    latitude, longitude, altitude_m = target_files.aim_point(target)
    places, corners = [(latitude, longitude)], None
    if target.kind == "polygon":
        sample = target_files.sample(target)
        each = max(1, math.ceil(len(sample.latitude_deg) / MAX_POINTS))
        places += list(zip(sample.latitude_deg[::each], sample.longitude_deg[::each]))
        places += [tuple(corner) for corner in target.vertices_deg]
        corners = _sites(target.vertices_deg, altitude_m)[0]
    points, up = _sites(places, altitude_m)
    return GroundTarget(target.name, points, up, latitude, (longitude + 180.0) % 360.0 - 180.0, corners)


def ground_targets(section) -> list[GroundTarget]:
    """The enabled targets of an ``operations`` section that have a place."""
    found = []
    for target in section.targets if section is not None else []:
        try:
            if target.enabled:
                found.append(ground_target(target))
        except (TypeError, ValueError):  # a target that is still being typed in
            continue
    return found


class _Watch:
    """One field of view of one spacecraft: what it had in view last."""

    def __init__(self, craft: int, look: int, count: int) -> None:
        self.craft, self.look = craft, look
        self.seen = np.zeros(count, dtype=bool)
        self.time_s = 0.0  # [s]
        self.open: list[View | None] = [None] * count


class TargetViews:
    """The views of ``targets`` in a scene, frame by frame (module docstring)."""

    def __init__(self, targets: list[GroundTarget]) -> None:
        self.targets = targets
        self.views: list[View] = []
        self.frames = 0  # [-] done
        self._watches: list[_Watch] | None = None
        if targets:
            self._points = np.concatenate([target.points_km for target in targets])
            self._up = np.concatenate([target.up for target in targets])
            self._first = np.cumsum([0] + [len(target.points_km) for target in targets[:-1]])
            self._directions = self._points / np.linalg.norm(self._points, axis=1)[:, None]

    def extend(self, scene, cancelled: Callable[[], bool] = lambda: False) -> None:
        """Go on with the frames that ``scene`` has beyond those done."""
        stop = len(scene.times_s)
        if self._watches is None:
            self._watches = [_Watch(c, k, len(self.targets)) for c, craft in enumerate(scene.crafts)
                             if self.targets and footprint.looks_down(scene, craft) for k in range(len(craft.looks))]
        for watch in self._watches:
            craft = scene.crafts[watch.craft]
            look, near = craft.looks[watch.look], self._near(scene, craft, self.frames, stop)
            edges = np.flatnonzero(np.diff(np.concatenate([[False], near, [False]]).astype(np.int8)))
            for first, last in zip(edges[0::2] + self.frames, edges[1::2] + self.frames):
                if first > self.frames:
                    self._forget(watch)
                self._look(scene, craft, look, watch, int(first), int(last), cancelled)
            if not len(near) or not near[-1]:
                self._forget(watch)
        self.frames = stop

    def _near(self, scene, craft, start: int, stop: int) -> np.ndarray:
        """The frames from which, or on the way to which, a target could be above the horizon."""
        first = max(start - 1, 0)
        at, _dcm = footprint.standpoints(scene, craft, np.arange(first, stop))
        away = np.linalg.norm(at, axis=1)
        directions = at / away[:, None]
        body = footprint.ellipsoid(scene)
        reach = np.arccos(np.clip(body.polar_km / away, -1.0, 1.0))
        way = np.arccos(np.clip(np.sum(directions[1:] * directions[:-1], axis=1), -1.0, 1.0))
        around = np.maximum(np.concatenate([way, [0.0]]), np.concatenate([[0.0], way]))
        a_block = max(1, _BLOCK // len(self._points))  # [-] frames
        nearest = np.concatenate([(directions[k:k + a_block] @ self._directions.T).max(axis=1)
                                  for k in range(0, len(directions), a_block)] or [np.zeros(0)])
        close = nearest >= np.cos(np.minimum(reach + around + 0.01, np.pi))
        close[1:] |= close[:-1]  # the way from a frame to the next belongs to the next
        return close[start - first:]

    def _step_deg(self, scene, craft, look, start: int, stop: int) -> float:
        """How far to go over the ground at once: a part of the narrower half width of the field of view."""
        if look.horizon_deg is not None:
            return _COARSEST_DEG
        half = float(np.arccos(np.clip(np.max(look.directions_b @ look.axis_b), -1.0, 1.0)))
        height = float(np.linalg.norm(craft.position_km[start:stop], axis=1).min()) - scene.body_radius_km
        width = math.degrees(math.tan(min(half, 1.0)) * max(height, 1.0) / scene.body_radius_km)
        return min(max(width / _PER_HALF_WIDTH, _FINEST_DEG), _COARSEST_DEG)

    def _look(self, scene, craft, look, watch: _Watch, start: int, stop: int, cancelled) -> None:
        step = self._step_deg(scene, craft, look, start, stop)
        a_block = max(1, _BLOCK // len(self._points))  # [-] steps
        for first in range(start, stop, 64):
            at, dcm, joined, time_s = footprint.strip_standpoints(scene, craft, first, min(first + 64, stop), step)
            for k in range(0, len(at), a_block):
                if cancelled():
                    return
                part = slice(k, k + a_block)
                seen = footprint.sees(look, at[part], dcm[part], self._points, self._up)
                self._note(craft, look, watch, np.logical_or.reduceat(seen, self._first, axis=1), joined[part],
                           time_s[part])

    def _note(self, craft, look, watch: _Watch, seen: np.ndarray, joined: np.ndarray, time_s: np.ndarray) -> None:
        """Rows of steps, whether each target (columns) is seen."""
        before = np.concatenate([watch.seen[None], seen[:-1]]) & joined[:, None]
        times = np.concatenate([[watch.time_s], time_s])
        half_way = np.where(joined, 0.5 * (times[:-1] + times[1:]), time_s)
        lost = np.concatenate([watch.seen[None], seen[:-1]]) & ~(seen & joined[:, None])
        for row, k in zip(*np.nonzero(lost | (seen & ~before))):  # by time
            if lost[row, k]:
                view = watch.open[k]
                view.end_s = float(half_way[row] if joined[row] else times[row])
                watch.open[k] = None
            if seen[row, k] and not before[row, k]:
                view = View(self.targets[k].name, craft.name, look.name, float(half_way[row]), float(half_way[row]))
                watch.open[k] = view
                self.views.append(view)
        watch.seen, watch.time_s = seen[-1], float(time_s[-1])
        for k in np.flatnonzero(watch.seen):
            watch.open[k].end_s = watch.time_s

    @staticmethod
    def _forget(watch: _Watch) -> None:
        watch.seen = np.zeros_like(watch.seen)
        watch.open = [None] * len(watch.open)


def run_scene(scenario, result):
    """The scene of a finished run at all its samples (:data:`MAX_FRAMES`)."""
    from ..engine import scene3d

    return scene3d.build_scene(scenario, result, max_frames=MAX_FRAMES)


def add_run(found: TargetViews, scenario, result, cancelled: Callable[[], bool] = lambda: False) -> None:
    """Look for the targets of ``found`` in a finished run."""
    if found.targets and any(footprint.ground_looks(spacecraft, scenario) for spacecraft in scenario.spacecraft):
        found.extend(run_scene(scenario, result), cancelled)


def of_run(scenario, result, targets: list[GroundTarget] | None = None,
           cancelled: Callable[[], bool] = lambda: False) -> list[View]:
    """The views of ``targets`` (None: the enabled ones of the scenario's
    operations section) in a finished run, by time."""
    targets = ground_targets(getattr(scenario, "operations", None)) if targets is None else targets
    found = TargetViews(targets)
    add_run(found, scenario, result, cancelled)
    return sorted(found.views, key=lambda view: (view.start_s, view.target))
