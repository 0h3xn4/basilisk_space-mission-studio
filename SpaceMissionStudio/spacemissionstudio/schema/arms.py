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

"""Arms and booms in the scenario file (schema 39, decisions MB-1 to MB-8):
the moving segments of a spacecraft, each on a joint that turns
(:class:`HingedSegmentConfig`) or slides (:class:`SlidingSegmentConfig`).
``schema.scenario`` re-exports every name (audit CQ-08);
``engine.arms`` builds them.

**One pose describes them.** Every position and direction is in the body
frame with all joints at zero (angle 0, extension 0). Thus an arm is
drawn once, in one pose, and the joints move it from there.

**Chains.** ``attached_to`` names the segment that carries a segment; ""
is the spacecraft's body. A segment carries at most one other: Basilisk's
effectors take a chain, not a tree. A spacecraft can have as many chains
as it needs, each of hinged or of sliding segments only.

**Deployment (schema 40, decisions MB-9 to MB-12).** A segment can be
moved by a released spring in place of a motor (``drive``), can latch when
it reaches its target (``latch_frequency_hz``) and can carry solar cells
(``cell_area_m2``). Thus a stowed solar array is a chain of hinged
segments that open.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .base import _finite_vector, _is_direction_vector, _is_finite_number, _prefixed, _require, name_error

#: The most joints of one chain: the length of Basilisk's lock and torque messages (``MAX_EFF_CNT``).
MAX_CHAIN = 36
_MAX_MASS_KG = 1.0e6  # [kg]
_MAX_INERTIA_KG_M2 = 1.0e9  # [kg*m^2]
_MAX_CELL_AREA_M2 = 1.0e5  # [m^2]
#: What moves a joint: a motor that follows a profile, or a spring that is released (decision MB-9).
DRIVES = ("motor", "spring")


def move_duration(distance: float, max_rate: float, max_acceleration: float) -> float:
    """[s] How long a joint takes for ``distance`` (its size counts) from
    rest to rest: it speeds up at ``max_acceleration``, keeps ``max_rate``
    when it reaches it, and slows down at ``max_acceleration``."""
    distance = abs(float(distance))
    if distance == 0.0:
        return 0.0
    if distance <= max_rate * max_rate / max_acceleration:  # it never reaches the rate
        return 2.0 * math.sqrt(distance / max_acceleration)
    return distance / max_rate + max_rate / max_acceleration


def _smallest_minor(rows, scale: float) -> float:
    """[-] The smallest principal minor of a symmetric 3x3 matrix divided by
    ``scale``: below 0 exactly when an eigenvalue is."""
    m = [[value / scale for value in row] for row in rows]
    pairs = [m[i][i] * m[j][j] - m[i][j] * m[j][i] for i, j in ((0, 1), (0, 2), (1, 2))]
    whole = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
             + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    return min(m[0][0], m[1][1], m[2][2], *pairs, whole)


class _Segment:
    """What the checks of both kinds of segment share. ``_START``,
    ``_RATE`` and ``_ACCELERATION`` name the fields of the joint."""

    _KIND = _START = _RATE = _ACCELERATION = _UNIT = ""
    _RATE_LIMIT = _REACH = 0.0
    _POINTS: tuple[str, ...] = ("center_of_mass_b_m",)
    # The fields of both (declared by the dataclasses below).
    name: str
    attached_to: str
    mass_kg: float
    joint_axis_b: list
    inertia_kg_m2: list
    drive_frequency_hz: float
    drive_damping_ratio: float
    moves: list
    drive: str
    latch_frequency_hz: float
    latch_damping_ratio: float
    cell_area_m2: float
    cell_normal_b: list
    cells_covered_until_move: bool

    @property
    def latches(self) -> bool:
        """Whether the joint latches at the target of its move."""
        return self.latch_frequency_hz > 0.0

    @property
    def held_first(self) -> bool:
        """Whether the joint is locked until its move: one that a spring
        opens, and one that latches (decision MB-9)."""
        return self.latches or self.drive == "spring"

    @property
    def start(self) -> float:
        """The joint at the start of the run ([deg] or [m])."""
        return float(getattr(self, self._START))

    @property
    def rate_limit(self) -> float:
        """The joint's fastest motion ([deg/s] or [m/s])."""
        return float(getattr(self, self._RATE))

    @property
    def acceleration(self) -> float:
        """The joint's acceleration ([deg/s^2] or [m/s^2])."""
        return float(getattr(self, self._ACCELERATION))

    def validate(self, spacecraft_name: str) -> None:
        bad_name = name_error(f"{self._KIND} segment", self.name)
        _require(bad_name is None, _prefixed(spacecraft_name, bad_name or ""))
        where = f"{spacecraft_name}: {self._KIND} segment {self.name!r}"
        _require(isinstance(self.attached_to, str), f"{where}: attached_to must be the name of a segment, or empty")
        _require(_is_finite_number(self.mass_kg) and 0.0 <= self.mass_kg <= _MAX_MASS_KG,
                 f"{where}: mass_kg must be in [0, {_MAX_MASS_KG:g}] kg")
        for key in self._POINTS:
            _require(_finite_vector(getattr(self, key)), f"{where}: {key} must be a finite [x, y, z] in m")
        _require(_is_direction_vector(self.joint_axis_b), f"{where}: joint_axis_b must be a non-zero [x, y, z]")
        self._validate_inertia(where)
        _require(_is_finite_number(self.drive_frequency_hz) and 0.0 < self.drive_frequency_hz <= 100.0,
                 f"{where}: drive_frequency_hz must be in (0, 100] Hz")
        _require(_is_finite_number(self.drive_damping_ratio) and 0.0 <= self.drive_damping_ratio <= 10.0,
                 f"{where}: drive_damping_ratio must be in [0, 10]")
        for key in (self._RATE, self._ACCELERATION):
            value = getattr(self, key)
            _require(_is_finite_number(value) and 0.0 < value <= self._RATE_LIMIT,
                     f"{where}: {key} must be > 0 and at most {self._RATE_LIMIT:g}")
        start = getattr(self, self._START)
        _require(_is_finite_number(start) and abs(start) <= self._REACH,
                 f"{where}: {self._START} must be within {self._REACH:g} {self._UNIT}")
        self._validate_moves(where)
        self._validate_deployment(where)

    def _validate_deployment(self, where: str) -> None:
        """The drive, the latch and the solar cells (schema 40)."""
        _require(self.drive in DRIVES, f"{where}: drive must be one of {', '.join(DRIVES)}, not {self.drive!r}")
        _require(_is_finite_number(self.latch_frequency_hz) and 0.0 <= self.latch_frequency_hz <= 100.0,
                 f"{where}: latch_frequency_hz must be in [0, 100] Hz (0: the joint does not latch)")
        _require(_is_finite_number(self.latch_damping_ratio) and 0.0 <= self.latch_damping_ratio <= 10.0,
                 f"{where}: latch_damping_ratio must be in [0, 10]")
        _require(not self.held_first or len(self.moves) <= 1,
                 f"{where}: a joint that latches or that a spring opens moves once, so moves can have one entry: for more, "
                 "use drive \"motor\" and latch_frequency_hz 0")
        _require(isinstance(self.cells_covered_until_move, bool),
                 f"{where}: cells_covered_until_move must be true or false")
        _require(_is_finite_number(self.cell_area_m2) and 0.0 <= self.cell_area_m2 <= _MAX_CELL_AREA_M2,
                 f"{where}: cell_area_m2 must be in [0, {_MAX_CELL_AREA_M2:g}] m^2")
        _require(_is_direction_vector(self.cell_normal_b), f"{where}: cell_normal_b must be a non-zero [x, y, z]")

    def _validate_inertia(self, where: str) -> None:
        """The inertia of a body: symmetric, positive, and no moment above
        the sum of the other two."""
        inertia = self.inertia_kg_m2
        _require(_finite_vector(inertia, 9), f"{where}: inertia_kg_m2 must be 9 finite numbers (3x3, row by row)")
        _require(all(abs(v) <= _MAX_INERTIA_KG_M2 for v in inertia),
                 f"{where}: inertia_kg_m2 must be at most {_MAX_INERTIA_KG_M2:g} kg*m^2")
        if self.mass_kg == 0.0:
            _require(not any(inertia), f"{where}: a segment without mass has no inertia: set inertia_kg_m2 to zeros")
            return
        rows = [[float(v) for v in inertia[at:at + 3]] for at in (0, 3, 6)]
        scale = max(abs(v) for row in rows for v in row)
        _require(scale > 0.0, f"{where}: inertia_kg_m2 must not be all zeros for a segment with mass")
        _require(all(abs(rows[i][j] - rows[j][i]) <= 1e-9 * scale for i in range(3) for j in range(i)),
                 f"{where}: inertia_kg_m2 must be symmetric")
        half = sum(rows[i][i] for i in range(3)) / 2.0
        # No principal moment above the sum of the other two: half the trace less the matrix has none below 0.
        rest = [[(half if i == j else 0.0) - rows[i][j] for j in range(3)] for i in range(3)]
        _require(_smallest_minor(rows, scale) > 0.0 and _smallest_minor(rest, scale) >= -1e-9,
                 f"{where}: inertia_kg_m2 is not the inertia of a body: its principal moments must be > 0, and none "
                 "above the sum of the other two")

    def _validate_moves(self, where: str) -> None:
        """Each move is ``[time_s, target]``; the next starts after the one
        before has ended."""
        _require(isinstance(self.moves, list) and all(_finite_vector(move, 2) for move in self.moves),
                 f"{where}: moves must be a list of [time in s, target in {self._UNIT}]")
        at, free_s = self.start, 0.0  # [deg] or [m], [s] when the joint is at rest again
        for number, (time_s, target) in enumerate(self.moves, start=1):
            _require(time_s >= 0.0, f"{where}: move {number} starts before the run, at {time_s:g} s")
            _require(abs(target) <= self._REACH,
                     f"{where}: move {number} goes to {target:g} {self._UNIT}: at most {self._REACH:g} {self._UNIT}")
            _require(time_s >= free_s,
                     f"{where}: move {number} starts at {time_s:g} s, but the joint moves until {free_s:.6g} s: start "
                     f"it later, or raise {self._RATE} or {self._ACCELERATION}")
            free_s = time_s + move_duration(target - at, self.rate_limit, self.acceleration)
            at = target

    def commanded(self, time_s: float) -> float:
        """The joint's commanded angle [deg] or extension [m] at ``time_s``:
        a motor's profile, or where a spring pulls the joint."""
        if self.drive == "spring":
            return float(self.moves[0][1] if self.moves and time_s >= self.moves[0][0] else self.start)
        at = self.start
        for start_s, target in self.moves:
            if time_s < start_s:
                break
            distance = abs(target - at)
            total_s = move_duration(distance, self.rate_limit, self.acceleration)  # [s]
            passed_s = time_s - start_s  # [s]
            if passed_s < total_s:
                ramp_s = min(self.rate_limit / self.acceleration, total_s / 2.0)  # [s]
                if passed_s <= ramp_s:
                    done = 0.5 * self.acceleration * passed_s ** 2
                elif passed_s <= total_s - ramp_s:
                    done = self.acceleration * ramp_s * (passed_s - ramp_s / 2.0)
                else:
                    done = distance - 0.5 * self.acceleration * (total_s - passed_s) ** 2
                return at + math.copysign(done, target - at)
            at = target
        return float(at)


def _origin() -> list:
    return [0.0, 0.0, 0.0]


def _toward_z() -> list:
    return [0.0, 0.0, 1.0]


@dataclass
class HingedSegmentConfig(_Segment):
    """One segment of a jointed arm (schema 39, ``engine.arms``, decisions
    MB-1 to MB-8): a rigid body that turns about ``joint_axis_b`` (right
    hand) through ``joint_position_b_m``, moved by a motor. Positions and
    directions are in the body frame with every joint at angle 0. Its mass
    and inertia act on the spacecraft: a move of the arm turns the body.

    ``moves`` is the plan, a list of ``[time_s, angle_deg]``. Each move
    starts at its time, speeds up at ``max_acceleration_deg_s2``, turns at
    ``max_rate_deg_s`` at most and stops at its angle. Between moves the
    motor holds the joint. ``drive_frequency_hz`` and
    ``drive_damping_ratio`` say how stiffly the motor follows: a spring and
    a damper between the joint and its command, with the body held and all
    joints at angle 0.

    ``mass_kg`` is part of ``SpacecraftConfig.dry_mass_kg``;
    ``SpacecraftConfig.inertia_kg_m2`` is the body's own, without the
    segments. A segment without mass, with zeros as its inertia, is a joint
    of its own: a shoulder that turns about two axes is a segment without
    mass and one with mass, both at the same place.

    ``drive`` "spring" (schema 40, decision MB-9) is a spring hinge: the
    joint is locked until its one move starts, and then a spring with
    ``drive_frequency_hz`` and a damper with ``drive_damping_ratio`` pull it
    to the angle of the move; ``max_rate_deg_s`` and
    ``max_acceleration_deg_s2`` do not count. With a
    ``latch_frequency_hz``, the joint latches when it first reaches its
    target: from then on a spring and a damper of that frequency and
    ``latch_damping_ratio`` hold it there, the flexing of the deployed
    structure (decision MB-10). A joint that latches or that a spring
    opens is locked until its move, and moves once. With ``cell_area_m2`` and a power model, the segment is a solar
    panel that faces ``cell_normal_b`` and turns with the joints (decision
    MB-11); ``cells_covered_until_move`` leaves it dark until its first
    move starts, as a panel that is folded against another one."""

    name: str
    attached_to: str = ""  # the hinged segment that carries it, or "" for the spacecraft's body
    mass_kg: float = 1.0  # [kg]
    joint_position_b_m: list = field(default_factory=_origin)  # [m] a point on the hinge line
    joint_axis_b: list = field(default_factory=lambda: [0.0, 1.0, 0.0])  # [-] the hinge line's direction
    center_of_mass_b_m: list = field(default_factory=_origin)  # [m] the segment's center of mass
    # [kg*m^2] about its center of mass, body axes, row by row
    inertia_kg_m2: list = field(default_factory=lambda: [0.1, 0.0, 0.0, 0.0, 0.1, 0.0, 0.0, 0.0, 0.1])
    initial_angle_deg: float = 0.0  # [deg] at the start of the run
    max_rate_deg_s: float = 1.0  # [deg/s] the joint's fastest turn
    max_acceleration_deg_s2: float = 0.1  # [deg/s^2]
    drive_frequency_hz: float = 0.1  # [Hz] how stiffly the motor holds the joint, body held
    drive_damping_ratio: float = 1.0  # [-] of that motion
    moves: list = field(default_factory=list)  # [[s, deg], ...] when each move starts, and the angle it goes to
    drive: str = "motor"  # "motor" (follows a profile) or "spring" (released by the move)
    latch_frequency_hz: float = 0.0  # [Hz] of the latched joint, body held; 0: it does not latch
    latch_damping_ratio: float = 0.02  # [-] of the latched joint
    cell_area_m2: float = 0.0  # [m^2] of solar cells on the segment
    cell_normal_b: list = field(default_factory=_toward_z)  # [-] the direction that the cells face, joints at zero
    cells_covered_until_move: bool = False  # the cells make no power before the segment's first move

    _KIND, _START, _RATE, _ACCELERATION = "hinged", "initial_angle_deg", "max_rate_deg_s", "max_acceleration_deg_s2"
    _UNIT, _RATE_LIMIT, _REACH = "deg", 360.0, 3600.0  # [deg/s] and [deg/s^2], [deg]
    _POINTS = ("joint_position_b_m", "center_of_mass_b_m")


@dataclass
class SlidingSegmentConfig(_Segment):
    """One segment of a telescopic boom (schema 39, ``engine.arms``,
    decisions MB-1 to MB-8): a rigid body that slides along
    ``joint_axis_b``, moved by a motor. As :class:`HingedSegmentConfig`,
    with an extension in place of the angle: positions are in the body
    frame with every joint at extension 0, and ``moves`` is a list of
    ``[time_s, extension_m]``."""

    name: str
    attached_to: str = ""  # the sliding segment that carries it, or "" for the spacecraft's body
    mass_kg: float = 1.0  # [kg]
    joint_axis_b: list = field(default_factory=lambda: [1.0, 0.0, 0.0])  # [-] the direction it extends in
    center_of_mass_b_m: list = field(default_factory=_origin)  # [m] the segment's center of mass
    # [kg*m^2] about its center of mass, body axes, row by row
    inertia_kg_m2: list = field(default_factory=lambda: [0.1, 0.0, 0.0, 0.0, 0.1, 0.0, 0.0, 0.0, 0.1])
    initial_extension_m: float = 0.0  # [m] at the start of the run
    max_speed_m_s: float = 0.05  # [m/s] the joint's fastest motion
    max_acceleration_m_s2: float = 0.005  # [m/s^2]
    drive_frequency_hz: float = 0.1  # [Hz] how stiffly the motor holds the joint, body held
    drive_damping_ratio: float = 1.0  # [-] of that motion
    moves: list = field(default_factory=list)  # [[s, m], ...] when each move starts, and the extension it goes to
    drive: str = "motor"  # "motor" (follows a profile) or "spring" (released by the move)
    latch_frequency_hz: float = 0.0  # [Hz] of the latched joint, body held; 0: it does not latch
    latch_damping_ratio: float = 0.02  # [-] of the latched joint
    cell_area_m2: float = 0.0  # [m^2] of solar cells on the segment
    cell_normal_b: list = field(default_factory=_toward_z)  # [-] the direction that the cells face, joints at zero
    cells_covered_until_move: bool = False  # the cells make no power before the segment's first move

    _KIND, _START, _RATE, _ACCELERATION = "sliding", "initial_extension_m", "max_speed_m_s", "max_acceleration_m_s2"
    _UNIT, _RATE_LIMIT, _REACH = "m", 10.0, 1000.0  # [m/s] and [m/s^2], [m]


def chains(segments) -> list[list[int]]:
    """The chains of ``segments`` as their places in the list, each from
    the body outward, in the order of their first segments. Call it on
    validated segments."""
    carried = {segment.attached_to: index for index, segment in enumerate(segments) if segment.attached_to}
    found = []
    for index, segment in enumerate(segments):
        if segment.attached_to:
            continue
        chain = [index]
        while segments[chain[-1]].name in carried:
            chain.append(carried[segments[chain[-1]].name])
        found.append(chain)
    return found


def all_segments(sc) -> list:
    """Every moving segment of a spacecraft, hinged ones first."""
    return [*(getattr(sc, "hinged_segments", None) or []), *(getattr(sc, "sliding_segments", None) or [])]


def validate_segments(sc) -> None:
    """A spacecraft's arms and booms: each segment, names used once, and
    chains that Basilisk can carry (decision MB-3)."""
    for segment in all_segments(sc):
        segment.validate(sc.name)
    names = [segment.name for segment in all_segments(sc)]
    _require(len(set(names)) == len(names), f"{sc.name}: the names of the hinged and sliding segments must be unique")
    for segments in (sc.hinged_segments, sc.sliding_segments):
        known = {segment.name: segment for segment in segments}
        carried: dict[str, str] = {}
        for segment in segments:
            where = f"{sc.name}: {segment._KIND} segment {segment.name!r}"
            at = segment.attached_to
            if not at:
                continue
            _require(at in known, f"{where}: attached_to {at!r} is not one of the {segment._KIND} segments of this "
                     "spacecraft (hinged and sliding segments cannot be mixed in one chain)")
            _require(at not in carried, f"{where}: {at!r} already carries {carried.get(at)!r}: a segment carries one "
                     "other at most; attach a second arm to the body")
            carried[at] = segment.name
        found = chains(segments)
        _require(sum(len(chain) for chain in found) == len(segments),
                 f"{sc.name}: some segments carry each other in a circle: attach the first segment of a chain to the "
                 "body")
        for chain in found:
            last = segments[chain[-1]]
            _require(len(chain) <= MAX_CHAIN, f"{sc.name}: the chain that ends with {last.name!r} has {len(chain)} "
                     f"segments, at most {MAX_CHAIN}")
            _require(last.mass_kg > 0.0, f"{sc.name}: {last._KIND} segment {last.name!r} is the last of its chain and "
                     "needs a mass_kg > 0")


def compact(sc: dict) -> None:
    """Leave empty lists of segments out of a saved spacecraft: they are
    written only when set (schema 39), so a scenario without them saves,
    and hashes, as before."""
    for name in ("hinged_segments", "sliding_segments"):
        if not sc.get(name):
            sc.pop(name, None)
