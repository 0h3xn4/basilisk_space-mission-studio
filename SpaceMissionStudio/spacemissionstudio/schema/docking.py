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

"""Docking and separation in the scenario file (schema 41, decisions MB-13
to MB-18; the approach, schema 43; a port on an arm, schema 44): two spacecraft with a port each, joined at the ports for a part
of the run (:class:`DockingConfig`). ``schema.scenario`` re-exports every
name (audit CQ-08); ``engine.docking`` builds them.

A docking starts joined, or joins during the run when the ports are close
enough. It can separate at a time, with a push between the ports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .arms import all_segments
from .base import _finite_vector, _is_direction_vector, _is_finite_number, _require, name_error

#: The first part of every series a docking records: ``docking.<name>.<field>``.
SERIES_PREFIX = "docking"
#: What a run records for an approach (schema 43) beside the ports.
APPROACH_LEAVES = ("approach_error", "approach_force", "approach_delta_v", "approach_propellant")
#: [-] The sine of the smallest angle between a port's axis and its up direction.
_SMALLEST_SINE = 1.0e-3


@dataclass
class ApproachConfig:
    """The guided approach of spacecraft 2 to the port of spacecraft 1
    (schema 43, ``engine.approach``).

    From ``start_s`` on, spacecraft 2 turns to its joined attitude and
    flies on a straight line, seen from the port, to the point
    ``standoff_m`` in front of it. ``transfer_speed_m_s`` is the peak of
    its speed on that way, less where the force does not suffice. It
    waits there for ``hold_s`` and closes along the axis of the port with
    ``closing_speed_m_s``, until the ports join. Then its thrust ends, and
    its attitude control lets go for as long as the two are joined.

    ``frequency_hz`` is the natural frequency of the position control,
    which is critically damped. ``max_force_n`` limits its force in every
    direction, and ``isp_s`` gives the propellant that it takes."""

    start_s: float = 0.0  # [s] from the start of the run
    standoff_m: float = 5.0  # [m] from port to port
    transfer_speed_m_s: float = 0.1  # [m/s]
    hold_s: float = 120.0  # [s] at the standoff point
    closing_speed_m_s: float = 0.02  # [m/s]
    frequency_hz: float = 0.01  # [Hz]
    max_force_n: float = 1.0  # [N]
    isp_s: float = 220.0  # [s]

    def validate(self, where: str) -> None:
        for key, unit, least, most in (("start_s", "s", 0.0, 1.0e7), ("standoff_m", "m", 0.01, 1000.0),
                                       ("transfer_speed_m_s", "m/s", 1.0e-4, 100.0), ("hold_s", "s", 0.0, 1.0e7),
                                       ("closing_speed_m_s", "m/s", 1.0e-4, 10.0), ("frequency_hz", "Hz", 1.0e-5, 10.0),
                                       ("max_force_n", "N", 1.0e-6, 1.0e5), ("isp_s", "s", 1.0, 1.0e5)):
            value = getattr(self, key)
            _require(_is_finite_number(value) and least <= value <= most,
                     f"{where}.{key} must be in [{least:g}, {most:g}] {unit}")


@dataclass
class DockingConfig:
    """Two spacecraft and the port of each (schema 41, ``engine.docking``).

    A port is a point ``port_b_m`` with two directions in the body frame:
    its axis, which points out of the spacecraft, and its up direction.
    Joined, the two points are at one place, the axes point at each other
    and the up directions agree.

    ``starts_docked`` True places spacecraft 2 on the port of spacecraft 1
    at the start of the run: position, velocity, attitude and rate then
    come from spacecraft 1, and those of its own settings do not count.
    Otherwise the ports join when they are within ``capture_distance_m``
    and ``capture_angle_deg`` of that place, once. ``release_at_s``
    separates them again, and ``separation_speed_m_s`` is the speed that
    the push gives their centers of mass relative to each other.

    ``frequency_hz`` and ``damping_ratio`` are the lowest frequency of the
    joined pair on the stiffness of the port, and its damping.

    ``port_1_segment`` (schema 44) names a segment of an arm or a boom of
    spacecraft 1 that has port 1 and moves it. ``port_1_b_m``, ``axis_1_b``
    and ``up_1_b`` are then in the body frame with every joint at zero, as
    the segments are."""

    name: str
    spacecraft_1: str
    spacecraft_2: str
    port_1_b_m: list = field(default_factory=lambda: [1.0, 0.0, 0.0])  # [m] in the body frame of spacecraft 1
    axis_1_b: list = field(default_factory=lambda: [1.0, 0.0, 0.0])  # [-] out of the port
    up_1_b: list = field(default_factory=lambda: [0.0, 0.0, 1.0])  # [-] agrees with up_2_b when joined
    port_2_b_m: list = field(default_factory=lambda: [-1.0, 0.0, 0.0])  # [m] in the body frame of spacecraft 2
    axis_2_b: list = field(default_factory=lambda: [-1.0, 0.0, 0.0])  # [-] out of the port
    up_2_b: list = field(default_factory=lambda: [0.0, 0.0, 1.0])  # [-]
    starts_docked: bool = True
    capture_distance_m: float = 0.05  # [m] between the ports
    capture_angle_deg: float = 5.0  # [deg] between the attitudes
    release_at_s: float | None = None  # [s] from the start of the run; None: they stay joined
    separation_speed_m_s: float = 0.0  # [m/s] between the centers of mass, from the push
    frequency_hz: float = 0.1  # [Hz] the lowest of the joined pair
    damping_ratio: float = 0.1  # [-]
    approach: ApproachConfig | None = None  # spacecraft 2 flies to the port by itself (schema 43)
    port_1_segment: str = ""  # the segment of an arm or a boom of spacecraft 1 that has its port; empty: the body

    def validate(self, spacecraft_names) -> None:
        problem = name_error("docking", self.name)
        _require(problem is None, problem or "")
        where = f"dockings[{self.name}]"
        for key in ("spacecraft_1", "spacecraft_2"):
            _require(getattr(self, key) in spacecraft_names, f"{where}.{key} {getattr(self, key)!r} is not one of this "
                     f"scenario's spacecraft {sorted(spacecraft_names)}")
        _require(self.spacecraft_1 != self.spacecraft_2, f"{where}: a spacecraft cannot dock with itself")
        for side in ("1", "2"):
            _require(_finite_vector(getattr(self, f"port_{side}_b_m")),
                     f"{where}.port_{side}_b_m must be a finite [x, y, z] in m")
            axis, up = getattr(self, f"axis_{side}_b"), getattr(self, f"up_{side}_b")
            for key, vector in ((f"axis_{side}_b", axis), (f"up_{side}_b", up)):
                _require(_is_direction_vector(vector), f"{where}.{key} must be a non-zero [x, y, z]")
            cross = (axis[1] * up[2] - axis[2] * up[1], axis[2] * up[0] - axis[0] * up[2],
                     axis[0] * up[1] - axis[1] * up[0])
            _require(_length(cross) > _SMALLEST_SINE * _length(axis) * _length(up),
                     f"{where}: up_{side}_b must not be along axis_{side}_b")
        _require(isinstance(self.starts_docked, bool), f"{where}.starts_docked must be true or false")
        _require(isinstance(self.port_1_segment, str), f"{where}.port_1_segment must be the name of a segment, or empty")
        _require(not self.port_1_segment or self.separation_speed_m_s == 0.0,
                 f"{where}: an arm lets go without a push: set separation_speed_m_s to 0")
        self._validate_numbers(where)
        if self.approach is not None:
            _require(isinstance(self.approach, ApproachConfig), f"{where}.approach must be an object, or null")
            _require(not self.starts_docked, f"{where}: an approach needs two spacecraft that are not joined at the start "
                     "of the run (starts_docked false)")
            self.approach.validate(f"{where}.approach")

    def _validate_numbers(self, where: str) -> None:
        for key, most, unit in (("capture_distance_m", 10.0, "m"), ("capture_angle_deg", 90.0, "deg"),
                                ("frequency_hz", 100.0, "Hz")):
            value = getattr(self, key)
            _require(_is_finite_number(value) and 0.0 < value <= most, f"{where}.{key} must be in (0, {most:g}] {unit}")
        _require(_is_finite_number(self.damping_ratio) and 0.0 <= self.damping_ratio <= 10.0,
                 f"{where}.damping_ratio must be in [0, 10]")
        _require(self.release_at_s is None or (_is_finite_number(self.release_at_s) and self.release_at_s >= 0.0),
                 f"{where}.release_at_s must be >= 0 s, or null for no separation")
        _require(_is_finite_number(self.separation_speed_m_s) and 0.0 <= self.separation_speed_m_s <= 100.0,
                 f"{where}.separation_speed_m_s must be in [0, 100] m/s")
        _require(self.separation_speed_m_s == 0.0 or self.release_at_s is not None,
                 f"{where}: separation_speed_m_s needs a release_at_s")


def _length(vector) -> float:
    return math.sqrt(sum(float(v) ** 2 for v in vector))


def placement_order(dockings) -> list:
    """The dockings that start joined, in an order in which spacecraft 1 of
    each has its place before spacecraft 2 gets it."""
    waiting = [docking for docking in dockings if docking.starts_docked]
    ordered: list = []
    while waiting:
        to_place = {docking.spacecraft_2 for docking in waiting}
        ready = [docking for docking in waiting if docking.spacecraft_1 not in to_place]
        if not ready:
            return ordered  # a circle: validate_dockings refuses it
        ordered += ready
        waiting = [docking for docking in waiting if docking not in ready]
    return ordered


def groups(dockings) -> list[list[str]]:
    """The spacecraft that dockings connect, one list of names for each
    group: Basilisk integrates a group together."""
    found: list[list[str]] = []
    for docking in dockings:
        pair = [docking.spacecraft_1, docking.spacecraft_2]
        touching = [group for group in found if any(name in group for name in pair)]
        merged = [name for group in touching for name in group]
        found = [group for group in found if group not in touching]
        found.append(merged + [name for name in pair if name not in merged])
    return found


def validate_dockings(dockings, spacecraft_names, station_names=()) -> None:
    """Every docking, names used once, one place for each spacecraft, and
    no spacecraft or station named :data:`SERIES_PREFIX` (a docking's
    series start with it)."""
    _require(isinstance(dockings, list), "dockings must be a list")
    if not dockings:
        return
    for docking in dockings:
        _require(isinstance(docking, DockingConfig), "each docking must be an object")
        docking.validate(spacecraft_names)
    names = [docking.name.casefold() for docking in dockings]  # they name output files
    _require(len(set(names)) == len(names), "the names of the dockings must be unique, also without their case")
    _require(SERIES_PREFIX not in [*spacecraft_names, *station_names],
             f"a scenario with dockings cannot have a spacecraft or a ground station named {SERIES_PREFIX!r}")
    guided = [docking.spacecraft_2 for docking in dockings if docking.approach is not None]
    _require(len(set(guided)) == len(guided), "a spacecraft can fly only one approach: it is spacecraft 2 of more than "
             "one docking with an approach")
    placed = [docking.spacecraft_2 for docking in dockings if docking.starts_docked]
    for name in placed:
        _require(placed.count(name) == 1, f"{name!r} is spacecraft 2 of more than one docking that starts joined, so it "
                 "would have two places: make it spacecraft 1 of one of them")
    _require(len(placement_order(dockings)) == len(placed),
             "the dockings that start joined put the spacecraft on each other in a circle: one spacecraft must have its "
             "own orbit")


def rename(dockings, old_name: str, new_name: str) -> int:
    """Follow the new name of a spacecraft; returns how many ends changed."""
    changed = 0
    for docking in dockings or []:
        for key in ("spacecraft_1", "spacecraft_2"):
            if getattr(docking, key) == old_name:
                setattr(docking, key, new_name)
                changed += 1
    return changed


def rename_segment(dockings, spacecraft: str, old, new) -> int:
    """Follow a new name of a segment of ``spacecraft``, from its settings
    ``old`` to ``new``: the one segment at the same place with another
    name. Returns how many dockings changed."""
    before, after = ([segment.name for segment in all_segments(config)] for config in (old, new))
    names = [pair for pair in zip(before, after) if pair[0] != pair[1]]
    if len(before) != len(after) or len(names) != 1 or names[0][0] in after:
        return 0
    changed = [docking for docking in dockings or []
               if docking.spacecraft_1 == spacecraft and docking.port_1_segment == names[0][0]]
    for docking in changed:
        docking.port_1_segment = names[0][1]
    return len(changed)


def references(dockings, name: str) -> list[str]:
    """The paths of the dockings' ends that name the spacecraft ``name``."""
    return [f"dockings[{index}] ({docking.name!r}).{key}" for index, docking in enumerate(dockings or [])
            for key in ("spacecraft_1", "spacecraft_2") if getattr(docking, key) == name]


def series_names(docking) -> list[str]:
    """What a run records for a docking."""
    leaves = ["joined", "gap", "misalignment", "force", "torque"]
    if docking.approach is not None:
        leaves += APPROACH_LEAVES
    return [f"{SERIES_PREFIX}.{docking.name}.{leaf}" for leaf in leaves]
