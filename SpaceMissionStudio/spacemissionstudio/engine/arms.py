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
r"""
Arms and booms: moving segments on a spacecraft
(``schema.arms``, schema 39, decisions MB-1 to MB-8), built from
Basilisk's own multi-body effectors as ``examples/scenarioRoboticArm.py``
and ``examples/scenarioExtendingBoom.py`` build them.

* A chain of :class:`schema.arms.HingedSegmentConfig` is one
  ``spinningBodyNDOFStateEffector``, a chain of
  :class:`schema.arms.SlidingSegmentConfig` one
  ``linearTranslationNDOFStateEffector`` (their equations: J. Vaz Carneiro,
  C. Allard, H. Schaub, "Effector Dynamics For Sequentially Rotating Rigid
  Body Spacecraft Components", and P. Johnson, J. Vaz Carneiro,
  "Backsubstitution Method For Spacecraft With Generally Translating
  Appendages", as the modules' own pages name them). The segments, the hub, the wheels and every other effector
  move together in one set of equations: the reaction of a move on the
  hub is part of it.
* Each joint has its own profiler, ``prescribedRotation1DOF`` or
  ``prescribedLinearTranslation``: it speeds up at the largest
  acceleration, keeps the largest rate, and slows down. The profile is
  the reference of the joint's spring and damper, which are the motor.
* :class:`MovePlan` gives the profilers their next target when a move of
  the plan starts.

**Deployment** (schema 40), as ``examples/scenarioDeployingPanel.py`` and
the modules' own pages set it up:

* A joint with ``drive`` "spring" has no profiler. Its reference is the
  start until its move, and the move's target from then on, so its spring
  and damper are a spring hinge that is released.
* A spring joint, and one that latches, is held until its move with the
  effector's ``motorLockInMsg``. The lock sets the joint's rate to zero
  and gives the hub nothing for it, so it is used only for a joint that is
  still at its start and at rest.
* A joint latches when it reaches its target (:data:`LATCH_REACH`) or goes
  past it: :class:`MovePlan` gives its body the spring and the damper of
  the latch, which hold it at the angle that it has then. The torque of
  the latch acts on both sides of the joint, so the angular momentum stays
  the same, and what the joint's motion had as energy rings down in the
  latched structure (decision MB-10).
* The plan runs before the dynamics in each tick, as Basilisk's flight
  software does: a release or a latch that a tick makes acts on the step
  that ends at that tick.
* Solar cells on a segment are a ``simpleSolarPanel`` on the segment's own
  state (:func:`build_cells`), as for the flexible solar arrays.

**Frames.** With every joint at zero, each segment's frame S is parallel
to the body frame B, so every vector of the configuration goes into
Basilisk as it is: ``r_SP_P`` is the way from the joint before, and
``r_ScS_S`` from the joint to the center of mass.

**The motor.** ``J_i`` is the inertia of all that joint ``i`` carries
about its axis with every joint at zero (for a slider, the mass that it
carries). The spring is ``k = J_i (2 pi f)^2`` and the damper
``c = 2 zeta J_i (2 pi f)``: ``f`` and ``zeta`` are the frequency and the
damping ratio of the joint with the body held. The motor's torque (or
force) on the joint is ``k (ref - q) + c (ref' - q')``, which the run
records.

The profiler gives the reference once per step of the dynamics task, so
the reference moves in steps. :func:`step_notes` names a step that is long
for the motor.

The mass of the segments is part of ``dry_mass_kg`` and the hub gets the
rest (as for the flexible solar arrays); the flight software's inertia
counts them where they are at the start.

Limits (``docs/models/arms-and-booms.md``): drag, solar radiation pressure
and power do not see the segments, a joint has no end stops or friction,
and a segment is rigid.

Everything above :func:`build` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import numpy as np

from ..schema.arms import all_segments, chains, move_duration
from . import build_journal

#: Task priorities: the plan, then the profilers, then the effectors, all before the panels (50) and the hub (10).
PLAN_PRIORITY = 62
PROFILER_PRIORITY = 60
EFFECTOR_PRIORITY = 55
CELLS_PRIORITY = 50
#: [-] The dynamics step times the fastest of :func:`joint_modes` above which the run is refused. The adaptive
#: integrators shorten their own step, but their first try is the whole step. Runs with rkf78 stopped at 8 and above,
#: with 6 and below they were right (decision MB-5).
FASTEST_PER_STEP = 5.0
#: [-] The dynamics step times the motor's frequency above which the reference's steps show (:func:`step_notes`).
COARSE_STEP = 0.1
#: How near its target ([deg] or [m]) a joint is when it latches (decision MB-10).
LATCH_REACH = {"hinged": 0.05, "sliding": 5.0e-4}
#: The kinds of chain: the spacecraft's field, and the word in the series names and the module tags.
KINDS = (("hinged_segments", "hinged"), ("sliding_segments", "sliding"))


def _unit(vector) -> np.ndarray:
    v = np.asarray(vector, dtype=float)
    return v / np.linalg.norm(v)


def _cross_matrix(v) -> np.ndarray:
    return np.array([[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]])


def rotation(axis, angle_rad: float) -> np.ndarray:
    """The matrix that turns a vector by ``angle_rad`` about the unit
    ``axis``, right hand (Rodrigues)."""
    k = _cross_matrix(axis)
    return np.eye(3) + math.sin(angle_rad) * k + (1.0 - math.cos(angle_rad)) * (k @ k)


def _about_point(mass_kg: float, inertia, offset) -> np.ndarray:
    """[kg*m^2] ``inertia`` about the center of mass, taken to a point
    ``offset`` [m] away from it."""
    r = np.asarray(offset, dtype=float)
    return np.asarray(inertia, dtype=float) + mass_kg * (float(r @ r) * np.eye(3) - np.outer(r, r))


def _inertia(segment) -> np.ndarray:
    return np.asarray(segment.inertia_kg_m2, dtype=float).reshape(3, 3)


def is_hinged(segment) -> bool:
    return hasattr(segment, "initial_angle_deg")


def carried_inertia(chain: list, index: int) -> float:
    """``J`` of joint ``index`` of ``chain`` (its segments, from the body
    outward) with every joint at zero: [kg*m^2] about a hinge line, [kg]
    for a slider."""
    outboard = chain[index:]
    if not is_hinged(chain[index]):
        return float(sum(segment.mass_kg for segment in outboard))
    axis = _unit(chain[index].joint_axis_b)
    at = np.asarray(chain[index].joint_position_b_m, dtype=float)
    total = sum(_about_point(segment.mass_kg, _inertia(segment), np.asarray(segment.center_of_mass_b_m) - at)
                for segment in outboard)
    return float(axis @ total @ axis)


def spring_damper(chain: list, index: int, latched: bool = False) -> tuple[float, float]:
    """``(k, c)`` of the motor or the spring of joint ``index`` (module
    docstring), or of its latch: [N*m/rad] and [N*m*s/rad], or [N/m] and
    [N*s/m]."""
    segment = chain[index]
    frequency_hz, ratio = ((segment.latch_frequency_hz, segment.latch_damping_ratio) if latched
                           else (segment.drive_frequency_hz, segment.drive_damping_ratio))
    w = 2.0 * math.pi * float(frequency_hz)  # [rad/s]
    j = carried_inertia(chain, index)
    return j * w * w, 2.0 * float(ratio) * j * w


def poses(chain: list, positions) -> list[tuple[np.ndarray, np.ndarray]]:
    """Where each segment of ``chain`` is with its joints at ``positions``
    ([deg] or [m]): ``(R, t)``, so that a point ``p`` of the segment in the
    zero pose is at ``R p + t`` in the body frame."""
    found = []
    turn, shift = np.eye(3), np.zeros(3)
    for segment, position in zip(chain, positions):
        axis = _unit(segment.joint_axis_b)
        if is_hinged(segment):
            at = np.asarray(segment.joint_position_b_m, dtype=float)
            own = rotation(axis, math.radians(position))
            shift = shift + turn @ (at - own @ at)
            turn = turn @ own
        else:
            shift = shift + turn @ (axis * float(position))
        found.append((turn, shift))
    return found


def chains_of(sc_config, field_name: str) -> list[list]:
    """The chains of ``sc_config``'s segments in ``field_name``, each a list
    of segments from the body outward."""
    segments = getattr(sc_config, field_name, None) or []
    return [[segments[index] for index in chain] for chain in chains(segments)]


def mass_kg(sc_config) -> float:
    return float(sum(segment.mass_kg for segment in all_segments(sc_config)))


def inertia_kg_m2(sc_config) -> np.ndarray:
    """The segments' inertia about the body origin, each where it is at the
    start of the run."""
    total = np.zeros((3, 3))
    for field_name, _word in KINDS:
        for chain in chains_of(sc_config, field_name):
            for segment, (turn, shift) in zip(chain, poses(chain, [s.start for s in chain])):
                center = turn @ np.asarray(segment.center_of_mass_b_m, dtype=float) + shift
                total += _about_point(segment.mass_kg, turn @ _inertia(segment) @ turn.T, center)
    return total


def bang_duration(segment, distance: float) -> float:
    """[s] ``coastOptionBangDuration`` for a move of ``distance`` ([deg] or
    [m]): how long the joint speeds up when it reaches its largest rate, 0
    when it does not (it then slows down from the middle of the move)."""
    if abs(distance) <= segment.rate_limit ** 2 / segment.acceleration:
        return 0.0
    return segment.rate_limit / segment.acceleration


def _chain_columns(chain: list, positions) -> list[tuple]:
    """For each joint of ``chain`` at ``positions``: ``(axis, point)`` in
    the body frame, and None as the point of a slider."""
    turn, shift = np.eye(3), np.zeros(3)
    found = []
    for segment, (own_turn, own_shift) in zip(chain, poses(chain, positions)):
        point = turn @ np.asarray(segment.joint_position_b_m, dtype=float) + shift if is_hinged(segment) else None
        found.append((turn @ _unit(segment.joint_axis_b), point))
        turn, shift = own_turn, own_shift
    return found


def joint_modes(sc_config, hub_mass_kg: float, opened: bool = False) -> np.ndarray:
    """[1/s] Every ``s`` of the joints' motion about their commands,
    ``exp(s t)``, with the spacecraft free to react: how fast the equations
    of the arms and booms are, which the step of the dynamics must resolve
    (:func:`longest_step`). ``|s|`` can be far above
    ``2 pi drive_frequency_hz``: a light body or a light outer segment
    gives way to the motor. The joints are at their starts, or with
    ``opened`` at their last targets, latched where they latch."""
    mass, springs, dampers = free_matrices(sc_config, hub_mass_kg, opened)
    count = len(springs)
    if not count:
        return np.zeros(0)
    joints = mass[6:, 6:] - mass[6:, :6] @ np.linalg.solve(mass[:6, :6], mass[:6, 6:])
    motion = np.zeros((2 * count, 2 * count))
    motion[:count, count:] = np.eye(count)
    motion[count:, :count] = -np.linalg.solve(joints, np.diag(springs))
    motion[count:, count:] = -np.linalg.solve(joints, np.diag(dampers))
    return np.linalg.eigvals(motion)


def positions_at(chain: list, opened: bool) -> list[float]:
    """The joints of ``chain`` at their starts, or at their last targets."""
    return [segment.moves[-1][1] if opened and segment.moves else segment.start for segment in chain]


def free_matrices(sc_config, hub_mass_kg: float, opened: bool = False) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The mass matrix of a free spacecraft with its arms and booms, and the
    spring and the damper of each joint. The coordinates are the way (0-2)
    and the turn (3-5) of the body about its origin and then the joints,
    chain by chain as :func:`all_chains` gives them."""
    every = all_chains(sc_config)
    count = sum(len(chain) for chain in every)
    # The mass matrix of the hub's translation (0-2) and rotation (3-5) and of the joints, about the body origin.
    mass = np.zeros((6 + count, 6 + count))
    hub_center = np.asarray(sc_config.center_of_mass_b_m, dtype=float)
    bodies: list[tuple] = [(hub_mass_kg, hub_center, np.asarray(sc_config.inertia_kg_m2, dtype=float).reshape(3, 3), [])]
    springs, dampers = np.zeros(count), np.zeros(count)
    first = 0
    for chain in every:
        positions = positions_at(chain, opened)
        columns = _chain_columns(chain, positions)
        for index, (segment, (turn, shift)) in enumerate(zip(chain, poses(chain, positions))):
            center = turn @ np.asarray(segment.center_of_mass_b_m, dtype=float) + shift
            carriers = [(first + k, *columns[k]) for k in range(index + 1)]
            bodies.append((segment.mass_kg, center, turn @ _inertia(segment) @ turn.T, carriers))
            springs[first + index], dampers[first + index] = spring_damper(
                chain, index, latched=opened and segment.latches)
        first += len(chain)
    for body_mass, center, inertia, carriers in bodies:
        linear, angular = moves_of(center, carriers, count)
        mass += body_mass * linear.T @ linear + angular.T @ inertia @ angular
    return mass, springs, dampers


def moves_of(point_b, carriers: list, count: int) -> tuple[np.ndarray, np.ndarray]:
    """How the coordinates of :func:`free_matrices` move a point of the
    spacecraft at ``point_b`` and turn what it is on: two matrices of 3
    rows. ``carriers``: ``(joint, axis, point)`` of each joint inboard."""
    linear, angular = np.zeros((3, 6 + count)), np.zeros((3, 6 + count))
    linear[:, :3], linear[:, 3:6], angular[:, 3:6] = np.eye(3), -_cross_matrix(point_b), np.eye(3)
    for column, axis, point in carriers:
        if point is None:
            linear[:, 6 + column] = axis
        else:
            linear[:, 6 + column], angular[:, 6 + column] = np.cross(axis, point_b - point), axis
    return linear, angular


def all_chains(sc_config) -> list[list]:
    """Every chain of ``sc_config``, the hinged ones first."""
    return [chain for field_name, _word in KINDS for chain in chains_of(sc_config, field_name)]


@dataclass
class Place:
    """Where a named segment is among the arms and booms of a spacecraft."""

    chain: list
    index: int  # in the chain, from the body outward
    first: int  # the number of the chain's first joint in :func:`free_matrices`

    @property
    def segment(self):
        return self.chain[self.index]

    @property
    def frame_origin_b(self) -> np.ndarray:
        """[m] The origin of the segment's frame in Basilisk, zero pose: the
        joint of a hinged one, the body origin of a sliding one."""
        return np.asarray(self.segment.joint_position_b_m, dtype=float) if is_hinged(self.segment) else np.zeros(3)

    @property
    def state_output(self) -> str:
        """The effector's message with the inertial state of the segment at
        its center of mass, in the axes of its frame."""
        kind = "spinningBody" if is_hinged(self.segment) else "translatingBody"
        return f"{kind}ConfigLogOutMsgs[{self.index}]"

    def pose(self, opened: bool = False) -> tuple[np.ndarray, np.ndarray]:
        """:func:`poses` of the segment at :func:`positions_at`."""
        return poses(self.chain, positions_at(self.chain, opened))[self.index]

    def carriers(self, opened: bool = False) -> list:
        """The joints that carry the segment, for :func:`moves_of`."""
        columns = _chain_columns(self.chain, positions_at(self.chain, opened))
        return [(self.first + k, *columns[k]) for k in range(self.index + 1)]


def find(sc_config, name: str) -> Place:
    """The segment ``name`` of ``sc_config``. Raises KeyError."""
    first = 0
    for chain in all_chains(sc_config):
        for index, segment in enumerate(chain):
            if segment.name == name:
                return Place(chain, index, first)
        first += len(chain)
    raise KeyError(name)


def longest_step(sc_config, hub_mass_kg: float) -> float:
    """[s] The longest step of the dynamics that the arms and booms take
    (decision MB-5), at their starts and once they are open and latched."""
    modes = joint_modes(sc_config, hub_mass_kg)
    if any(segment.latches for segment in all_segments(sc_config)):
        modes = np.concatenate([modes, joint_modes(sc_config, hub_mass_kg, opened=True)])
    fastest = float(np.max(np.abs(modes), initial=0.0))
    return FASTEST_PER_STEP / fastest if fastest > 0.0 else math.inf


def step_problem(name: str, step_s: float, longest_s: float) -> str:
    """Why a run with a step of ``step_s`` is refused."""
    return (f"{name}: the dynamics step of {step_s:g} s (sim_settings.dynamics_task_rate_s) is too long for the joints of "
            f"its arms and booms: take {_round_down(longest_s):g} s or less, or lower their drive_frequency_hz or "
            "latch_frequency_hz")


def late_moves(sc_config, run_s: float) -> list[str]:
    """One note for each joint whose last move ends after the run."""
    notes = []
    for segment in all_segments(sc_config):
        at = segment.start
        for start_s, target in segment.moves:
            # [s] a spring joint's motion has no set end: its move counts from its release
            end_s = start_s if segment.drive == "spring" else start_s + move_duration(
                target - at, segment.rate_limit, segment.acceleration)
            at = target
        if segment.moves and end_s > run_s:
            notes.append(f"{sc_config.name}: segment {segment.name!r} ends its last move at {end_s:.6g} s, after the "
                         f"end of the run at {run_s:.6g} s")
    return notes


def _round_down(value: float) -> float:
    """``value`` with two digits, rounded down."""
    unit = 10.0 ** (math.floor(math.log10(value)) - 1)
    return float(f"{math.floor(value / unit * (1.0 + 1e-12)) * unit:.2g}")


def step_notes(sc_config, step_s: float) -> list[str]:
    """One note for each joint whose motor is fast for the dynamics step:
    it then follows the steps of its reference (module docstring)."""
    return [f"{sc_config.name}: the motor of segment {segment.name!r} has {segment.drive_frequency_hz:g} Hz, and the "
            f"dynamics step of {step_s:g} s is long for it: during a move the joint follows its command in steps, so "
            f"its rate and torque swing. Take a step of {COARSE_STEP / segment.drive_frequency_hz:.3g} s or less, or a "
            "slower motor"
            for segment in all_segments(sc_config)
            if segment.moves and segment.drive == "motor" and step_s * segment.drive_frequency_hz > COARSE_STEP * (1.0 + 1e-9)]


#: The names of Basilisk's messages and bodies, by the kind of chain.
_NAMES = {
    "hinged": {"body": "getSpinningBody", "state": "spinningBodyOutMsgs", "reference": "spinningBodyRefInMsgs",
               "target": "spinningBodyInMsg", "command": "spinningBodyOutMsg",
               "config": "spinningBodyConfigLogOutMsgs"},
    "sliding": {"body": "getTranslatingBody", "state": "translatingBodyOutMsgs",
                "reference": "translatingBodyRefInMsgs", "target": "linearTranslationRigidBodyInMsg",
                "command": "linearTranslationRigidBodyOutMsg", "config": "translatingBodyConfigLogOutMsgs"},
}
#: What each joint carries (engine.joint_loads).
LOAD_LEAVES = ("joint_force", "joint_torque")
#: Each joint's series: the last part of the name, and the unit.
_SERIES = {"hinged": (("angle", "rad"), ("rate", "rad/s"), ("motor_torque", "N*m")),
           "sliding": (("extension", "m"), ("speed", "m/s"), ("motor_force", "N"))}


@dataclass
class Chain:
    """What :func:`build_chain` built for one chain."""

    kind: str  # "hinged" or "sliding"
    segments: list  # from the body outward
    effector: Any
    plan: Any  # the MovePlan
    profilers: list = field(default_factory=list)  # None for a joint that a spring moves
    state_recorders: list = field(default_factory=list)  # each joint's own position and rate
    command_recorders: list = field(default_factory=list)  # each joint's profile
    #: When a joint is held or latches: what is held, what has latched, and where each joint latched.
    hold_recorders: list = field(default_factory=list)
    panels: list = field(default_factory=list)  # each segment's simpleSolarPanel, None without cells
    power_recorders: list = field(default_factory=list)  # their power, None without cells
    loads: Any = None  # the module of engine.joint_loads

    @property
    def names(self) -> dict[str, str]:
        return _NAMES[self.kind]

    def state_message(self, index: int):
        """The message with a joint's own position and rate."""
        return getattr(self.effector, self.names["state"])[index]

    def command_message(self, index: int):
        """The message with a joint's profile, its motor's reference; for a
        spring, where it pulls the joint."""
        if self.profilers[index] is None:
            return self.plan.targetOutMsgs[index]
        return getattr(self.profilers[index], self.names["command"])


def _column(vector) -> list:
    return [[float(v)] for v in vector]


class _Plan:
    """``MovePlan`` of ``cpp/step_modules``, for an install without it
    (decision STEP-1). At the start of each move it writes the joint's next
    target to its profiler. A joint that a spring opens has no profiler:
    the target is its spring's own reference. It holds the joints that wait
    for their one move, latches those that latch, and tells the cells of
    each segment when they are uncovered."""

    moduleID: int
    _messaging: Any  # Basilisk's messages
    _name: str  # the message with a joint's position
    _field: str  # the position in it

    def __init__(self):
        super().__init__()
        self.lockOutMsg = self._messaging.ArrayEffectorLockMsg()  # the joints held for their move
        self.latchedOutMsg = self._messaging.ArrayEffectorLockMsg()  # the joints that have latched
        self.targetOutMsgs, self.latchOutMsgs, self.jointInMsgs, self.cellsOutMsgs = [], [], [], []
        self._joints: list = []

    def addJoint(self, starts, targets, start):
        self._joints.append(SimpleNamespace(starts=starts, targets=targets, start=start, next=0, held=False, latched=False))
        self.targetOutMsgs.append(getattr(self._messaging, self._name)())
        self.latchOutMsgs.append(getattr(self._messaging, self._name)())  # where the joint latched, its latch's reference
        self.jointInMsgs.append(getattr(self._messaging, f"{self._name}Reader")())  # linked where the joint latches
        self.cellsOutMsgs.append(self._messaging.DeviceStatusMsg())

    def setJoint(self, joint, held, covers, latches, way, reach):
        one = self._joints[joint]
        one.held_first, one.held, one.covers, one.latches, one.way, one.reach = held, held, covers, latches, way, reach

    def _write(self, message, position: float, now: int) -> None:
        """``position`` in [rad] or [m]."""
        payload = getattr(self._messaging, f"{self._name}Payload")()
        setattr(payload, self._field, position)
        message.write(payload, now, self.moduleID)

    def _write_flags(self, now: int) -> None:
        """What is held, what has latched, and whose cells are lit."""
        for flags, message in (([joint.held for joint in self._joints], self.lockOutMsg),
                               ([joint.latched for joint in self._joints], self.latchedOutMsg)):
            payload = self._messaging.ArrayEffectorLockMsgPayload()
            payload.effectorLockFlag = [int(flag) for flag in flags]
            message.write(payload, now, self.moduleID)
        for joint, message in zip(self._joints, self.cellsOutMsgs):
            status = self._messaging.DeviceStatusMsgPayload()
            status.deviceStatus = int(not joint.covers or joint.next > 0)
            message.write(status, now, self.moduleID)

    def Reset(self, CurrentSimNanos):
        for index, joint in enumerate(self._joints):
            joint.next, joint.held, joint.latched = 0, joint.held_first, False
            for message in (self.targetOutMsgs[index], self.latchOutMsgs[index]):
                self._write(message, joint.start, CurrentSimNanos)
        self._write_flags(CurrentSimNanos)

    def UpdateState(self, CurrentSimNanos):
        for index, joint in enumerate(self._joints):
            if joint.next < len(joint.starts) and CurrentSimNanos >= joint.starts[joint.next]:
                self.prepare(index, joint.next)
                self._write(self.targetOutMsgs[index], joint.targets[joint.next], CurrentSimNanos)
                joint.next, joint.held = joint.next + 1, False
            elif joint.next and joint.latches and not joint.latched:
                position = getattr(self.jointInMsgs[index](), self._field)  # [rad] or [m]
                if (joint.targets[0] - position) * joint.way > joint.reach:
                    continue
                self._write(self.latchOutMsgs[index], position, CurrentSimNanos)
                self.hold(index)
                joint.latched = True
        self._write_flags(CurrentSimNanos)

    def prepare(self, joint: int, move: int) -> None:
        """At the start of a move of a joint."""

    def hold(self, joint: int) -> None:
        """Once a joint has latched."""


def _plan_class(hinged: bool):
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import macros

    from . import step_modules

    name, message, value = (("HingedMovePlan", "HingedRigidBodyMsg", "theta") if hinged else
                            ("SlidingMovePlan", "LinearTranslationRigidBodyMsg", "rho"))
    names = _NAMES["hinged" if hinged else "sliding"]
    base: Any = step_modules.base(name, type(name, (_Plan, sysModel.SysModel),
                                             {"_messaging": messaging, "_name": message, "_field": value}))

    def si(position: float) -> float:
        return math.radians(position) if hinged else float(position)

    class MovePlanModule(base):
        """The moves of one chain. Only the start of a move and a latch run
        Python, for what they change in other modules of Basilisk."""

        moves: list = []
        springs: list = []
        latches: list = []  # each joint's spring and damper once it has latched, None when it does not latch
        coversCells: list = []
        _segments: list = []
        _profilers: list = []
        _effector: Any = None

        def __init__(self, name: str, segments: list, profilers: list, effector):
            super().__init__()
            self.ModelTag = name
            self._segments, self._profilers, self._effector = list(segments), list(profilers), effector
            self.moves = [[[float(v) for v in move] for move in segment.moves] for segment in segments]
            self.springs = [segment.drive == "spring" for segment in segments]
            self.latches = [list(spring_damper(segments, index, latched=True)) if segment.latches else None
                            for index, segment in enumerate(segments)]
            self.coversCells = [bool(segment.cells_covered_until_move) for segment in segments]
            for index, segment in enumerate(segments):
                moves = self.moves[index]
                self.addJoint([macros.sec2nano(start_s) for start_s, _target in moves],
                              [si(target) for _start_s, target in moves], si(segment.start))
                # Past its target from the start's side, or nearer than the reach: so the latch finds it.
                way = math.copysign(1.0, moves[0][1] - segment.start) if moves else 1.0
                self.setJoint(index, bool(segment.held_first), self.coversCells[index], self.latches[index] is not None,
                              way, si(LATCH_REACH["hinged" if hinged else "sliding"]))

        def prepare(self, joint: int, move: int) -> None:
            """How long the joint's profiler speeds up for the move."""
            if self.springs[joint]:
                return
            before = self.moves[joint][move - 1][1] if move else self._segments[joint].start
            distance = self.moves[joint][move][1] - before
            self._profilers[joint].setCoastOptionBangDuration(bang_duration(self._segments[joint], distance))

        def hold(self, joint: int) -> None:
            """The latch: a stiff spring where the joint is, so it adds no
            energy."""
            body = getattr(self._effector, names["body"])(joint)
            body.setK(self.latches[joint][0])
            body.setC(self.latches[joint][1])
            getattr(self._effector, names["reference"])[joint].subscribeTo(self.latchOutMsgs[joint])

    return MovePlanModule


_PLANS: dict = {}  # the classes, for hinged and for sliding joints


def MovePlan(name: str, segments: list, profilers: list, effector):  # noqa: N802 -- a Basilisk module
    """A :class:`MovePlanModule` (built on first use: Basilisk)."""
    hinged = is_hinged(segments[0])
    if hinged not in _PLANS:
        _PLANS[hinged] = _plan_class(hinged)
    return _PLANS[hinged](name, segments, profilers, effector)


def make_effector(tag: str, segments: list):
    """The Basilisk effector of one chain (module docstring), without its
    references."""
    if is_hinged(segments[0]):
        return _hinged_effector(tag, segments)
    return _sliding_effector(tag, segments)


def _hinged_effector(tag: str, segments: list):
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.simulation import spinningBodyNDOFStateEffector

    effector = spinningBodyNDOFStateEffector.SpinningBodyNDOFStateEffector()
    effector.ModelTag = tag
    effector.setNameOfThetaState(f"{tag}Theta")  # Basilisk's default names count effectors
    effector.setNameOfThetaDotState(f"{tag}ThetaDot")
    before = np.zeros(3)  # [m] the joint before, zero pose; the first counts from the body origin
    for index, segment in enumerate(segments):
        at = np.asarray(segment.joint_position_b_m, dtype=float)
        k, c = spring_damper(segments, index)
        body = spinningBodyNDOFStateEffector.SpinningBody()
        body.setMass(float(segment.mass_kg))  # [kg]
        body.setISPntSc_S(_inertia(segment).tolist())  # [kg*m^2]
        body.setDCM_S0P(np.eye(3).tolist())
        body.setR_SP_P(_column(at - before))  # [m]
        body.setR_ScS_S(_column(np.asarray(segment.center_of_mass_b_m, dtype=float) - at))  # [m]
        body.setSHat_S(_column(_unit(segment.joint_axis_b)))
        body.setThetaInit(math.radians(segment.start))  # [rad]
        body.setThetaDotInit(0.0)  # [rad/s]
        body.setK(k)  # [N*m/rad]
        body.setC(c)  # [N*m*s/rad]
        effector.addSpinningBody(body)
        before = at
    return effector


def _sliding_effector(tag: str, segments: list):
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.simulation import linearTranslationNDOFStateEffector

    effector = linearTranslationNDOFStateEffector.LinearTranslationNDOFStateEffector()
    effector.ModelTag = tag
    effector.setNameOfRhoState(f"{tag}Rho")
    effector.setNameOfRhoDotState(f"{tag}RhoDot")
    for index, segment in enumerate(segments):
        k, c = spring_damper(segments, index)
        body = linearTranslationNDOFStateEffector.TranslatingBody()
        body.setMass(float(segment.mass_kg))  # [kg]
        body.setIPntFc_F(_inertia(segment).tolist())  # [kg*m^2]
        body.setDCM_FP(np.eye(3).tolist())
        body.setR_F0P_P(_column(np.zeros(3)))  # [m] every frame F0 is at the body origin
        body.setR_FcF_F(_column(np.asarray(segment.center_of_mass_b_m, dtype=float)))  # [m]
        body.setFHat_P(_column(_unit(segment.joint_axis_b)))
        body.setRhoInit(float(segment.start))  # [m]
        body.setRhoDotInit(0.0)  # [m/s]
        body.setK(k)  # [N/m]
        body.setC(c)  # [N*s/m]
        effector.addTranslatingBody(body)
    return effector


def make_profiler(tag: str, segment):
    """The Basilisk profiler of one joint."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    if is_hinged(segment):
        from Basilisk.simulation import prescribedRotation1DOF

        profiler = prescribedRotation1DOF.PrescribedRotation1DOF()
        profiler.setRotHat_M(_column(_unit(segment.joint_axis_b)))
        profiler.setThetaInit(math.radians(segment.start))  # [rad]
        profiler.setThetaDDotMax(math.radians(segment.acceleration))  # [rad/s^2]
    else:
        from Basilisk.simulation import prescribedLinearTranslation

        profiler = prescribedLinearTranslation.PrescribedLinearTranslation()
        profiler.setTransHat_M(_column(_unit(segment.joint_axis_b)))
        profiler.setTransPosInit(float(segment.start))  # [m]
        profiler.setTransAccelMax(segment.acceleration)  # [m/s^2]
    profiler.ModelTag = tag
    return profiler


def build(scSim, task_name: str, tag: str, sc_config, sc_object, record, sc_index: int = 0) -> list[Chain]:
    """Adds every chain of ``sc_config`` to ``sc_object``, with a recorder
    (``record`` of a message) of each joint's motion and of its profile.
    ``tag`` is the spacecraft's name; ``sc_index`` (its place in the
    scenario) is for the build journal."""
    built = []
    for field_name, _word in KINDS:
        for number, places in enumerate(chains(getattr(sc_config, field_name, None) or [])):
            chain = build_chain(scSim, task_name, tag, sc_config, sc_object, field_name, number)
            for index in range(len(chain.segments)):
                for message, recorders in ((chain.state_message(index), chain.state_recorders),
                                           (chain.command_message(index), chain.command_recorders)):
                    recorder = record(message)
                    scSim.AddModelToTask(task_name, recorder)
                    recorders.append(recorder)
            if any(segment.held_first for segment in chain.segments):
                for message in (chain.plan.lockOutMsg, chain.plan.latchedOutMsg, *chain.plan.latchOutMsgs):
                    recorder = record(message)
                    scSim.AddModelToTask(task_name, recorder)
                    chain.hold_recorders.append(recorder)
            built.append(chain)
            if build_journal.enabled():
                _journal(chain, [f"spacecraft[{sc_index}].{field_name}[{at}]" for at in places])
    return built


def _tag(spacecraft: str, segment, part: str = "") -> str:
    return f"{spacecraft}{'Hinged' if is_hinged(segment) else 'Sliding'}{part}_{segment.name}"


def effector_tag(spacecraft: str, chain: list) -> str:
    """The tag of the effector of ``chain``: named after its first segment."""
    return _tag(spacecraft, chain[0])


def profiler_tag(spacecraft: str, segment) -> str:
    return _tag(spacecraft, segment, "Profile")


def build_chain(scSim, task_name: str, tag: str, sc_config, sc_object, field_name: str, number: int) -> Chain:
    """Builds the chain ``number`` (:func:`chains_of`) of ``field_name`` on
    ``sc_object``: the effector, a profiler for each joint that a motor
    moves and the plan of the moves, wired and in the task."""
    segments = chains_of(sc_config, field_name)[number]
    effector = make_effector(effector_tag(tag, segments), segments)
    sc_object.addStateEffector(effector)
    # In the task too: its UpdateState reads the references and writes its messages.
    scSim.AddModelToTask(task_name, effector, EFFECTOR_PRIORITY)
    profilers = [None if segment.drive == "spring" else make_profiler(profiler_tag(tag, segment), segment)
                 for segment in segments]
    plan = MovePlan(_tag(tag, segments[0], "Plan"), segments, profilers, effector)
    scSim.AddModelToTask(task_name, plan, PLAN_PRIORITY)
    chain = Chain(dict(KINDS)[field_name], segments, effector, plan, profilers)
    if any(segment.held_first for segment in segments):
        effector.motorLockInMsg.subscribeTo(plan.lockOutMsg)
        for index, segment in enumerate(segments):
            if segment.latches:
                plan.jointInMsgs[index].subscribeTo(chain.state_message(index))
    for index, profiler in enumerate(profilers):
        if profiler is not None:
            scSim.AddModelToTask(task_name, profiler, PROFILER_PRIORITY)
            getattr(profiler, chain.names["target"]).subscribeTo(plan.targetOutMsgs[index])
        getattr(effector, chain.names["reference"])[index].subscribeTo(chain.command_message(index))
    return chain


def panel_tag(spacecraft: str, segment) -> str:
    return _tag(spacecraft, segment, "Cells")


def build_cells(scSim, task_name: str, tag: str, built: list[Chain], record, battery, sun_state_msg, eclipse_msg,
                panel_efficiency: float, links: dict | None = None, sc_index: int = 0) -> list:
    """The solar cells of the segments of ``built`` (:func:`build`): a
    ``simpleSolarPanel`` on each segment with a ``cell_area_m2``, which
    feeds ``battery``. ``links`` (the journal's names of ``sun_state_msg``
    and ``eclipse_msg`` as ``"sun"`` and ``"eclipse"``) and ``sc_index``
    are for the build journal. Returns the panels."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.simulation import simpleSolarPanel

    made = []
    for chain in built:
        for index, segment in enumerate(chain.segments):
            panel = recorder = None
            if segment.cell_area_m2 > 0.0:
                panel = simpleSolarPanel.SimpleSolarPanel()
                panel.ModelTag = panel_tag(tag, segment)
                panel.setPanelParameters([float(v) for v in _unit(segment.cell_normal_b)], float(segment.cell_area_m2),
                                         panel_efficiency)
                panel.stateInMsg.subscribeTo(getattr(chain.effector, chain.names["config"])[index])
                panel.sunInMsg.subscribeTo(sun_state_msg)
                if eclipse_msg is not None:
                    panel.sunEclipseInMsg.subscribeTo(eclipse_msg)
                if segment.cells_covered_until_move:
                    panel.nodeStatusInMsg.subscribeTo(chain.plan.cellsOutMsgs[index])
                scSim.AddModelToTask(task_name, panel, CELLS_PRIORITY)
                battery.addPowerNodeToModel(panel.nodePowerOutMsg)
                if build_journal.enabled():
                    _journal_cells(panel, chain, index, battery, sc_index, links or {})
                recorder = record(panel.nodePowerOutMsg)
                scSim.AddModelToTask(task_name, recorder)
                made.append(panel)
            chain.panels.append(panel)
            chain.power_recorders.append(recorder)
    return made


def _journal_cells(panel, chain: Chain, index: int, battery, sc_index: int, links: dict) -> None:
    """Record in the build journal the panel of one segment's cells and the
    battery input that it feeds."""
    record, default = build_journal.record, build_journal.ENGINE_DEFAULT
    segment = chain.segments[index]
    at = f"spacecraft[{sc_index}].{chain.kind}_segments ({segment.name})"
    record(panel, "nHat_B", [float(row[0]) for row in panel.nHat_B], build_journal.FIELD, f"{at}.cell_normal_b (unit)")
    record(panel, "panelArea", panel.panelArea, build_journal.FIELD, f"{at}.cell_area_m2", unit="m^2")
    record(panel, "panelEfficiency", panel.panelEfficiency, build_journal.FIELD,
           f"spacecraft[{sc_index}].power.panel_efficiency")
    record(panel, "stateInMsg", f"{chain.effector.ModelTag}.{chain.names['config']}[{index}]", default,
           "engine.arms: the segment's own state")
    if links.get("sun") is not None:
        record(panel, "sunInMsg", links["sun"], default, "engine.arms: the Sun's position")
    if links.get("eclipse") is not None:
        record(panel, "sunEclipseInMsg", links["eclipse"], default, "engine.arms: this spacecraft's eclipse output")
    if segment.cells_covered_until_move:
        record(panel, "nodeStatusInMsg", f"{chain.plan.ModelTag}.cellsOutMsgs[{index}]", build_journal.FIELD,
               f"{at}.cells_covered_until_move")
    record(battery, "addPowerNodeToModel", f"{panel.ModelTag}.nodePowerOutMsg", build_journal.FIELD,
           f"{at}.cell_area_m2")


def _journal(chain: Chain, places: list[str]) -> None:
    """Record in the build journal what :func:`build_chain` set on the
    modules of ``chain``; ``places``: each segment's place in the
    scenario."""
    record, field_kind = build_journal.record, build_journal.FIELD
    hinged = chain.kind == "hinged"
    spring_unit, damper_unit = ("N*m/rad", "N*m*s/rad") if hinged else ("N/m", "N*s/m")
    start = "initial_angle_deg (deg to rad)" if hinged else "initial_extension_m"
    every = f"{places[0].rsplit('[', 1)[0]} (the segments that this joint carries)"
    made_by = "engine.arms.build_chain"
    record(chain.plan, "effector", chain.effector.ModelTag, build_journal.ENGINE_DEFAULT, made_by)
    if any(segment.held_first for segment in chain.segments):
        record(chain.effector, "motorLockInMsg", f"{chain.plan.ModelTag}.lockOutMsg", field_kind,
               ", ".join(f"{at}.drive, {at}.latch_frequency_hz" for at in places)
               + " (a joint that moves once is held until its move)")
    before = np.zeros(3)
    for index, (segment, at) in enumerate(zip(chain.segments, places)):
        body = f"{chain.names['body']}({index})"
        center = np.asarray(segment.center_of_mass_b_m, dtype=float)
        k, c = spring_damper(chain.segments, index)
        record(chain.effector, f"{body}.setMass", float(segment.mass_kg), field_kind, f"{at}.mass_kg", unit="kg")
        record(chain.effector, f"{body}.{'setISPntSc_S' if hinged else 'setIPntFc_F'}",
               [float(v) for v in segment.inertia_kg_m2], field_kind, f"{at}.inertia_kg_m2", unit="kg*m^2")
        if hinged:
            joint = np.asarray(segment.joint_position_b_m, dtype=float)
            record(chain.effector, f"{body}.setR_SP_P", [float(v) for v in joint - before], field_kind,
                   f"{at}.joint_position_b_m (from the joint before)", unit="m")
            record(chain.effector, f"{body}.setR_ScS_S", [float(v) for v in center - joint], field_kind,
                   f"{at}.center_of_mass_b_m, {at}.joint_position_b_m (from the joint)", unit="m")
            before = joint
        else:
            record(chain.effector, f"{body}.setR_FcF_F", [float(v) for v in center], field_kind,
                   f"{at}.center_of_mass_b_m", unit="m")
        record(chain.effector, f"{body}.{'setSHat_S' if hinged else 'setFHat_P'}",
               [float(v) for v in _unit(segment.joint_axis_b)], field_kind, f"{at}.joint_axis_b (unit)")
        first = math.radians(segment.start) if hinged else segment.start
        record(chain.effector, f"{body}.{'setThetaInit' if hinged else 'setRhoInit'}", first, field_kind,
               f"{at}.{start}", unit="rad" if hinged else "m")
        motor = f"{at}.drive_frequency_hz, {every}"
        record(chain.effector, f"{body}.setK", k, field_kind, motor, unit=spring_unit)
        record(chain.effector, f"{body}.setC", c, field_kind, f"{at}.drive_damping_ratio, {motor}", unit=damper_unit)
        rate = f"{at}.{'max_rate_deg_s' if hinged else 'max_speed_m_s'}"
        record(chain.plan, f"moves[{index}]", chain.plan.moves[index], field_kind,
               f"{at}.moves, {rate} (each target goes to the joint at its time)")
        for key, value, name in (("springs", chain.plan.springs, "drive (spring)"),
                                 ("latches", chain.plan.latches,
                                  f"latch_frequency_hz, {at}.latch_damping_ratio (the spring and damper of the latch)"),
                                 ("coversCells", chain.plan.coversCells, "cells_covered_until_move")):
            record(chain.plan, f"{key}[{index}]", value[index], field_kind, f"{at}.{name}")
        if chain.plan.jointInMsgs[index].isLinked():
            record(chain.plan, f"jointInMsgs[{index}]",
                   f"{chain.effector.ModelTag}.{chain.names['state']}[{index}]", build_journal.ENGINE_DEFAULT,
                   "engine.arms: the joint latches when it reaches its target")
        if chain.profilers[index] is None:
            record(chain.effector, f"{chain.names['reference']}[{index}]", f"{chain.plan.ModelTag}.targetOutMsgs[{index}]",
                   field_kind, f"{at}.drive (the spring pulls to the target)")
        else:
            _journal_profiler(chain, index, at, first, made_by)


def _journal_profiler(chain: Chain, index: int, at: str, first: float, made_by: str) -> None:
    """Record in the build journal the profiler of a joint that a motor
    moves; ``at`` is the segment's place, ``first`` where the joint starts."""
    record, field_kind = build_journal.record, build_journal.FIELD
    hinged = chain.kind == "hinged"
    segment, profiler = chain.segments[index], chain.profilers[index]
    start = "initial_angle_deg (deg to rad)" if hinged else "initial_extension_m"
    record(chain.plan, f"profilers[{index}]", profiler.ModelTag, build_journal.ENGINE_DEFAULT, made_by)
    record(profiler, "setRotHat_M" if hinged else "setTransHat_M",
           [float(v) for v in _unit(segment.joint_axis_b)], field_kind, f"{at}.joint_axis_b (unit)")
    record(profiler, "setThetaInit" if hinged else "setTransPosInit", first, field_kind, f"{at}.{start}",
           unit="rad" if hinged else "m")
    if hinged:
        record(profiler, "setThetaDDotMax", math.radians(segment.acceleration), field_kind,
               f"{at}.max_acceleration_deg_s2 (deg/s^2 to rad/s^2)", unit="rad/s^2")
    else:
        record(profiler, "setTransAccelMax", segment.acceleration, field_kind, f"{at}.max_acceleration_m_s2",
               unit="m/s^2")
    record(profiler, chain.names["target"], f"{chain.plan.ModelTag}.targetOutMsgs[{index}]",
           build_journal.ENGINE_DEFAULT, "engine.arms: the target of the joint's move")
    record(chain.effector, f"{chain.names['reference']}[{index}]", f"{profiler.ModelTag}.{chain.names['command']}",
           build_journal.ENGINE_DEFAULT, "engine.arms: the motor follows the profile")


def _result(chain: Chain, index: int):
    """``(time [s], position, rate, command, motor)`` of a joint from its
    recorders, in [rad] or [m]; ``motor``: the torque [N*m] or force [N] of
    its motor or spring, and of its latch once it has latched."""
    state, command = chain.state_recorders[index], chain.command_recorders[index]
    names = ("theta", "thetaDot") if chain.kind == "hinged" else ("rho", "rhoDot")
    q, qd = (np.asarray(getattr(state, name), dtype=float).reshape(-1) for name in names)
    r, rd = (np.asarray(getattr(command, name), dtype=float).reshape(-1) for name in names)
    k, c = spring_damper(chain.segments, index)
    motor = k * (r - q) + c * (rd - qd)
    if chain.segments[index].latches:
        latched = _flags(chain.hold_recorders[1], index) > 0.0
        at = np.asarray(getattr(chain.hold_recorders[2 + index], names[0]), dtype=float).reshape(-1)
        k, c = spring_damper(chain.segments, index, latched=True)
        motor = np.where(latched, k * (at - q) - c * qd, motor)
    return np.asarray(state.times(), dtype=float) * 1.0e-9, q, qd, r, motor


def _flags(recorder, index: int) -> np.ndarray:
    """One joint's flag in the records of an ``ArrayEffectorLockMsg``."""
    return np.asarray(recorder.effectorLockFlag, dtype=float).reshape(len(recorder.times()), -1)[:, index]


def series(name: str, built: list[Chain]) -> list:
    """The time series of every joint (:func:`series_names`)."""
    from .results import TimeSeries

    out = []
    for chain in built:
        (position, position_unit), (rate, rate_unit), (motor, motor_unit) = _SERIES[chain.kind]
        for index, segment in enumerate(chain.segments):
            t, q, qd, r, load = _result(chain, index)
            prefix = f"{name}.{chain.kind}.{segment.name}"
            out += [TimeSeries(f"{prefix}.{position}", t, (position, "command"), np.column_stack([q, r]),
                               units=position_unit),
                    TimeSeries(f"{prefix}.{rate}", t, (rate,), qd.reshape(-1, 1), units=rate_unit),
                    TimeSeries(f"{prefix}.{motor}", t, (motor,), load.reshape(-1, 1), units=motor_unit)]
            if segment.held_first:
                out.append(TimeSeries(f"{prefix}.hold", t, ("held", "latched"),
                                      np.column_stack([_flags(recorder, index) for recorder in chain.hold_recorders[:2]]),
                                      units="-"))
            power = chain.power_recorders[index] if chain.power_recorders else None
            if power is not None:
                out.append(TimeSeries(f"{prefix}.power", np.asarray(power.times(), dtype=float) * 1.0e-9, ("power",),
                                      np.asarray(power.netPower, dtype=float).reshape(-1, 1), units="W"))
    return out


def _segment_leaves(kind: str, segment, power: bool) -> list[str]:
    """The last parts of a segment's series names, in order."""
    return [*(leaf for leaf, _unit_text in _SERIES[kind]), *LOAD_LEAVES, *(["hold"] if segment.held_first else []),
            *(["power"] if power and segment.cell_area_m2 > 0.0 else [])]


def series_names(name: str, sc_config) -> list[str]:
    """What :func:`series` gives for ``sc_config``, in order."""
    power = getattr(sc_config, "power", None) is not None
    return [f"{name}.{kind}.{segment.name}.{leaf}" for field_name, kind in KINDS
            for chain in chains_of(sc_config, field_name) for segment in chain
            for leaf in _segment_leaves(kind, segment, power)]
