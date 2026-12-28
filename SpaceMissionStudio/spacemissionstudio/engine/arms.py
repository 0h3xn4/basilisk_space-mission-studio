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
from typing import Any

import numpy as np

from ..schema.arms import all_segments, chains, move_duration
from . import build_journal

#: Task priorities: the plan, then the profilers, then the effectors, all before the panels (50) and the hub (10).
PLAN_PRIORITY = 62
PROFILER_PRIORITY = 60
EFFECTOR_PRIORITY = 55
#: [-] The dynamics step times :func:`fastest_rate` above which the run is refused. The adaptive integrators shorten
#: their own step, but their first try is the whole step. Runs with rkf78 stopped at 8 and above, with 6 and below they
#: were right (decision MB-5).
FASTEST_PER_STEP = 5.0
#: [-] The dynamics step times the motor's frequency above which the reference's steps show (:func:`step_notes`).
COARSE_STEP = 0.1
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


def spring_damper(chain: list, index: int) -> tuple[float, float]:
    """``(k, c)`` of the motor of joint ``index`` (module docstring):
    [N*m/rad] and [N*m*s/rad], or [N/m] and [N*s/m]."""
    w = 2.0 * math.pi * float(chain[index].drive_frequency_hz)  # [rad/s]
    j = carried_inertia(chain, index)
    return j * w * w, 2.0 * float(chain[index].drive_damping_ratio) * j * w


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


def fastest_rate(sc_config, hub_mass_kg: float) -> float:
    """[1/s] The largest ``|s|`` of the joints' motion about their commands,
    ``exp(s t)``, with every joint at its start and the spacecraft free to
    react: how fast the equations of the arms and booms are, which the step
    of the dynamics must resolve (:data:`FASTEST_PER_STEP`). It can be far
    above ``2 pi drive_frequency_hz``: a light body or a light outer
    segment gives way to the motor."""
    every = [chain for field_name, _word in KINDS for chain in chains_of(sc_config, field_name)]
    count = sum(len(chain) for chain in every)
    if not count:
        return 0.0
    # The mass matrix of the hub's translation (0-2) and rotation (3-5) and of the joints, about the body origin.
    mass = np.zeros((6 + count, 6 + count))
    hub_center = np.asarray(sc_config.center_of_mass_b_m, dtype=float)
    bodies: list[tuple] = [(hub_mass_kg, hub_center, np.asarray(sc_config.inertia_kg_m2, dtype=float).reshape(3, 3), [])]
    springs, dampers = np.zeros(count), np.zeros(count)
    first = 0
    for chain in every:
        positions = [segment.start for segment in chain]
        columns = _chain_columns(chain, positions)
        for index, (segment, (turn, shift)) in enumerate(zip(chain, poses(chain, positions))):
            center = turn @ np.asarray(segment.center_of_mass_b_m, dtype=float) + shift
            carriers = [(first + k, *columns[k]) for k in range(index + 1)]
            bodies.append((segment.mass_kg, center, turn @ _inertia(segment) @ turn.T, carriers))
            springs[first + index], dampers[first + index] = spring_damper(chain, index)
        first += len(chain)
    for body_mass, center, inertia, carriers in bodies:
        linear, angular = np.zeros((3, 6 + count)), np.zeros((3, 6 + count))
        linear[:, :3], linear[:, 3:6], angular[:, 3:6] = np.eye(3), -_cross_matrix(center), np.eye(3)
        for column, axis, point in carriers:
            if point is None:
                linear[:, 6 + column] = axis
            else:
                linear[:, 6 + column], angular[:, 6 + column] = np.cross(axis, center - point), axis
        mass += body_mass * linear.T @ linear + angular.T @ inertia @ angular
    joints = mass[6:, 6:] - mass[6:, :6] @ np.linalg.solve(mass[:6, :6], mass[:6, 6:])
    motion = np.zeros((2 * count, 2 * count))
    motion[:count, count:] = np.eye(count)
    motion[count:, :count] = -np.linalg.solve(joints, np.diag(springs))
    motion[count:, count:] = -np.linalg.solve(joints, np.diag(dampers))
    return float(np.max(np.abs(np.linalg.eigvals(motion))))


def longest_step(sc_config, hub_mass_kg: float) -> float:
    """[s] The longest step of the dynamics that the arms and booms take."""
    fastest = fastest_rate(sc_config, hub_mass_kg)
    return FASTEST_PER_STEP / fastest if fastest > 0.0 else math.inf


def step_problem(name: str, step_s: float, longest_s: float) -> str:
    """Why a run with a step of ``step_s`` is refused."""
    return (f"{name}: the dynamics step of {step_s:g} s (sim_settings.dynamics_task_rate_s) is too long for the motors of "
            f"its arms and booms: take {_round_down(longest_s):g} s or less, or lower their drive_frequency_hz")


def late_moves(sc_config, run_s: float) -> list[str]:
    """One note for each joint whose last move ends after the run."""
    notes = []
    for segment in all_segments(sc_config):
        at = segment.start
        for start_s, target in segment.moves:
            end_s = start_s + move_duration(target - at, segment.rate_limit, segment.acceleration)  # [s]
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
            if segment.moves and step_s * segment.drive_frequency_hz > COARSE_STEP * (1.0 + 1e-9)]


#: The names of Basilisk's messages and bodies, by the kind of chain.
_NAMES = {
    "hinged": {"body": "getSpinningBody", "state": "spinningBodyOutMsgs", "reference": "spinningBodyRefInMsgs",
               "target": "spinningBodyInMsg", "command": "spinningBodyOutMsg"},
    "sliding": {"body": "getTranslatingBody", "state": "translatingBodyOutMsgs",
                "reference": "translatingBodyRefInMsgs", "target": "linearTranslationRigidBodyInMsg",
                "command": "linearTranslationRigidBodyOutMsg"},
}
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
    profilers: list = field(default_factory=list)
    state_recorders: list = field(default_factory=list)  # each joint's own position and rate
    command_recorders: list = field(default_factory=list)  # each joint's profile

    @property
    def names(self) -> dict[str, str]:
        return _NAMES[self.kind]

    def state_message(self, index: int):
        """The message with a joint's own position and rate."""
        return getattr(self.effector, self.names["state"])[index]

    def command_message(self, index: int):
        """The message with a joint's profile, its motor's reference."""
        return getattr(self.profilers[index], self.names["command"])


def _column(vector) -> list:
    return [[float(v)] for v in vector]


def _plan_class():
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import macros

    class MovePlanModule(sysModel.SysModel):
        """The moves of one chain: at the start of each it writes the
        joint's next target to its profiler and sets how long the profiler
        speeds up for it."""

        def __init__(self, name: str, segments: list, profilers: list):
            super().__init__()
            self.ModelTag = name
            self._segments = list(segments)
            self.moves = [[[float(v) for v in move] for move in segment.moves] for segment in segments]
            self._profilers = list(profilers)
            self._hinged = is_hinged(segments[0])
            self._next = [0] * len(segments)  # each joint's next move
            message = messaging.HingedRigidBodyMsg if self._hinged else messaging.LinearTranslationRigidBodyMsg
            self.targetOutMsgs = [message() for _segment in segments]

        def _write(self, index: int, target: float, now: int) -> None:
            if self._hinged:
                payload = messaging.HingedRigidBodyMsgPayload()
                payload.theta = math.radians(target)  # [rad]
            else:
                payload = messaging.LinearTranslationRigidBodyMsgPayload()
                payload.rho = float(target)  # [m]
            self.targetOutMsgs[index].write(payload, now, self.moduleID)

        def Reset(self, CurrentSimNanos):
            self._next = [0] * len(self._segments)
            for index, segment in enumerate(self._segments):
                self._write(index, segment.start, CurrentSimNanos)

        def UpdateState(self, CurrentSimNanos):
            for index, segment in enumerate(self._segments):
                number = self._next[index]
                if number >= len(self.moves[index]) or CurrentSimNanos < macros.sec2nano(self.moves[index][number][0]):
                    continue
                target = self.moves[index][number][1]
                before = self.moves[index][number - 1][1] if number else segment.start
                self._profilers[index].setCoastOptionBangDuration(bang_duration(segment, target - before))
                self._write(index, target, CurrentSimNanos)
                self._next[index] = number + 1

    return MovePlanModule


_PLAN = None


def MovePlan(name: str, segments: list, profilers: list):  # noqa: N802 -- a Basilisk module
    """A :class:`MovePlanModule` (built on first use: Basilisk)."""
    global _PLAN
    if _PLAN is None:
        _PLAN = _plan_class()
    return _PLAN(name, segments, profilers)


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
    ``sc_object``: the effector, a profiler for each joint and the plan of
    the moves, wired and in the task."""
    segments = chains_of(sc_config, field_name)[number]
    effector = make_effector(effector_tag(tag, segments), segments)
    sc_object.addStateEffector(effector)
    # In the task too: its UpdateState reads the references and writes its messages.
    scSim.AddModelToTask(task_name, effector, EFFECTOR_PRIORITY)
    profilers = [make_profiler(profiler_tag(tag, segment), segment) for segment in segments]
    plan = MovePlan(_tag(tag, segments[0], "Plan"), segments, profilers)
    scSim.AddModelToTask(task_name, plan, PLAN_PRIORITY)
    chain = Chain(dict(KINDS)[field_name], segments, effector, plan, profilers)
    for index, profiler in enumerate(profilers):
        scSim.AddModelToTask(task_name, profiler, PROFILER_PRIORITY)
        getattr(profiler, chain.names["target"]).subscribeTo(plan.targetOutMsgs[index])
        getattr(effector, chain.names["reference"])[index].subscribeTo(chain.command_message(index))
    return chain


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
    before = np.zeros(3)
    for index, (segment, at) in enumerate(zip(chain.segments, places)):
        record(chain.plan, f"profilers[{index}]", chain.profilers[index].ModelTag, build_journal.ENGINE_DEFAULT, made_by)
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
        profiler = chain.profilers[index]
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
        rate = f"{at}.{'max_rate_deg_s' if hinged else 'max_speed_m_s'}"
        record(chain.plan, f"moves[{index}]", chain.plan.moves[index], field_kind,
               f"{at}.moves, {rate} (each target goes to the profiler at its time)")
        record(profiler, chain.names["target"], f"{chain.plan.ModelTag}.targetOutMsgs[{index}]",
               build_journal.ENGINE_DEFAULT, "engine.arms: the target of the joint's move")
        record(chain.effector, f"{chain.names['reference']}[{index}]", f"{profiler.ModelTag}.{chain.names['command']}",
               build_journal.ENGINE_DEFAULT, "engine.arms: the motor follows the profile")


def _result(chain: Chain, index: int):
    """``(time [s], position, rate, command, motor)`` of a joint from its
    recorders, in [rad] or [m]; ``motor``: the torque [N*m] or force [N]."""
    state, command = chain.state_recorders[index], chain.command_recorders[index]
    names = ("theta", "thetaDot") if chain.kind == "hinged" else ("rho", "rhoDot")
    q, qd = (np.asarray(getattr(state, name), dtype=float).reshape(-1) for name in names)
    r, rd = (np.asarray(getattr(command, name), dtype=float).reshape(-1) for name in names)
    k, c = spring_damper(chain.segments, index)
    return np.asarray(state.times(), dtype=float) * 1.0e-9, q, qd, r, k * (r - q) + c * (rd - qd)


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
    return out


def series_names(name: str, sc_config) -> list[str]:
    """What :func:`series` gives for ``sc_config``, in order."""
    return [f"{name}.{kind}.{segment.name}.{leaf}" for field_name, kind in KINDS
            for chain in chains_of(sc_config, field_name) for segment in chain for leaf, _unit_text in _SERIES[kind]]
