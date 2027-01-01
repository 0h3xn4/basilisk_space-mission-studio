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
Docking and separation (``schema.docking``, schema 41, decisions MB-13 to
MB-18): two spacecraft joined at their ports for a part of the run, with
Basilisk's ``constraintDynamicEffector`` as
``examples/scenarioConstrainedDynamics.py`` sets it up. Its method: J. Vaz
Carneiro, A. Morell, H. Schaub, "Post-Docking Complex Spacecraft Dynamics
Using Baumgarte Stabilization".

* The effector is a spring and a damper between the two ports, and one
  between the two attitudes. It acts on both spacecraft with opposite
  signs, inside one integration: ``syncDynamicsIntegration`` makes the
  spacecraft of a group (:func:`schema.docking.groups`) step together.
* :class:`DockingControl` switches it on when the ports are together, and
  off at the release.
* The push of a separation is a second ``constraintDynamicEffector`` that
  is on for one step of the dynamics. Its rest place is :data:`PUSH_REACH`
  in front of port 1, so it presses the ports apart with a force that is
  constant to a thousandth. It too acts on both ports with opposite signs,
  so the momentum of the pair does not change.

**The stiffness.** A force ``f`` and a torque ``t`` between the ports
accelerate one port relative to the other by ``W (f, t)``, where ``W`` is
the sum of both spacecraft's (:func:`port_compliance`). With the springs
``k_d`` (force) and ``k_a`` (torque) in the ratio that makes both motions
alike, ``k = s d``, the joined pair has the frequencies
``sqrt(s eig(W D))``. ``s`` gives the lowest one the value
``frequency_hz``. The damper is ``2 zeta / w`` times the spring for that
frequency.

A spacecraft counts as one rigid body with its dry mass, and its inertia
at the start of the run as its flight software has it. The push uses the
masses that the spacecraft have at the release.

Everything above :func:`build` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from ..schema.docking import SERIES_PREFIX, groups, placement_order
from ..schema.findings import Finding
from . import arms, build_journal, solar_arrays
from .arms import FASTEST_PER_STEP

#: Task priorities: the control reads the states that the hubs (10) have just made, then the effectors read their
#: switches, so a tick's decision acts from that tick on.
CONTROL_PRIORITY = 9
EFFECTOR_PRIORITY = 8
#: [m] How far in front of port 1 the push has its rest place.
PUSH_REACH = 1000.0
#: [-] The effector multiplies the MRP of the angle and its rate, a quarter of both for small angles.
MRP_PER_ANGLE = 4.0
#: [-] A finding below this ratio of an arm's frequency with a spacecraft on it to that of the arm alone.
SOFT_ARM = 0.5


def _unit(vector) -> np.ndarray:
    v = np.asarray(vector, dtype=float)
    return v / np.linalg.norm(v)


def _skew(v) -> np.ndarray:
    return np.array([[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]])


def _port_axes(axis, up) -> np.ndarray:
    """The port's frame as columns in the body frame: ``axis``, the part of
    ``up`` across it, and their cross product."""
    first = _unit(axis)
    second = _unit(np.asarray(up, dtype=float) - float(np.dot(up, first)) * first)
    return np.column_stack([first, second, np.cross(first, second)])


def joined_attitude(docking) -> np.ndarray:
    """``[B2 B1]``: the attitude of spacecraft 2 in the frame of spacecraft
    1 when joined (a vector in frame 1 times it is the vector in frame 2)."""
    facing = -np.asarray(docking.axis_2_b, dtype=float)  # joined, the way out of port 1
    return _port_axes(facing, docking.up_2_b) @ _port_axes(docking.axis_1_b, docking.up_1_b).T


def port_compliance(mass_kg: float, inertia_kg_m2, center_of_mass_b, port_b, to_common) -> np.ndarray:
    """The accelerations (3 linear, 3 angular) of a free rigid body's port
    for a unit force and a unit torque there, in the common frame
    (``to_common``: from the body frame)."""
    lever = to_common @ (np.asarray(port_b, dtype=float) - np.asarray(center_of_mass_b, dtype=float))
    inertia = to_common @ np.asarray(inertia_kg_m2, dtype=float).reshape(3, 3) @ to_common.T
    turn = np.linalg.inv(inertia)
    cross = _skew(lever)
    found = np.zeros((6, 6))
    found[:3, :3] = np.eye(3) / mass_kg - cross @ turn @ cross
    found[:3, 3:] = -cross @ turn
    found[3:, :3] = turn @ cross
    found[3:, 3:] = turn
    return found


@dataclass
class Body:
    """What the stiffness needs of a spacecraft: its mass, its inertia
    about its center of mass, and that point."""

    mass_kg: float
    inertia_kg_m2: Any
    center_of_mass_b_m: Any


@dataclass
class Gains:
    """The springs and dampers of a joined pair."""

    k_d: float  # [N/m]
    c_d: float  # [N*s/m]
    k_a: float  # [N*m/rad]
    c_a: float  # [N*m*s/rad]
    fastest: float  # [1/s] the largest |s| of the pair's motion exp(s t)


def gains(docking, body_1: Body, body_2: Body) -> Gains:
    """The springs and dampers of ``docking`` (module docstring)."""
    return _gains_on(docking, port_compliance(body_1.mass_kg, body_1.inertia_kg_m2, body_1.center_of_mass_b_m,
                                              docking.port_1_b_m, np.eye(3)) + _second_compliance(docking, body_2))


def _second_compliance(docking, body_2: Body) -> np.ndarray:
    """:func:`port_compliance` of spacecraft 2, in the body frame of 1."""
    return port_compliance(body_2.mass_kg, body_2.inertia_kg_m2, body_2.center_of_mass_b_m, docking.port_2_b_m,
                           joined_attitude(docking).T)


def _gains_on(docking, compliance: np.ndarray) -> Gains:
    """The springs and dampers for the ``compliance`` of both ports."""
    linear = 3.0 / float(np.trace(compliance[:3, :3]))  # [kg]
    angular = 3.0 / float(np.trace(compliance[3:, 3:]))  # [kg*m^2]
    scaled = compliance @ np.diag([linear] * 3 + [angular] * 3)
    shares = np.sort(np.linalg.eigvals(scaled).real)
    w = 2.0 * math.pi * docking.frequency_hz  # [rad/s]
    spring = w * w / float(shares[0])  # [1/s^2]
    damper = 2.0 * docking.damping_ratio * spring / w  # [1/s]
    stiffest = float(shares[-1])
    poles = np.roots([1.0, damper * stiffest, spring * stiffest])
    return Gains(k_d=spring * linear, c_d=damper * linear, k_a=spring * angular, c_a=damper * angular,
                 fastest=float(np.max(np.abs(poles))))


# -- a port on an arm or a boom of spacecraft 1 (schema 44, decisions MB-30 to MB-33) --------

def _with_port_1(docking, turn, shift):
    """``docking`` with port 1 turned and shifted into another frame."""
    return replace(docking, port_1_b_m=[float(v) for v in turn @ np.asarray(docking.port_1_b_m, dtype=float) + shift],
                   axis_1_b=[float(v) for v in turn @ np.asarray(docking.axis_1_b, dtype=float)],
                   up_1_b=[float(v) for v in turn @ np.asarray(docking.up_1_b, dtype=float)])


def at_start(docking, config_1):
    """``docking`` with port 1 where it is in the body frame of spacecraft 1
    at the start of the run."""
    if not docking.port_1_segment:
        return docking
    return _with_port_1(docking, *arms.find(config_1, docking.port_1_segment).pose())


def in_state(docking, config_1):
    """``docking`` with port 1 from the point that the state message of what
    carries it gives (:func:`carrier_state`): the body origin of spacecraft
    1, or the center of mass of the segment."""
    if not docking.port_1_segment:
        return docking
    segment = arms.find(config_1, docking.port_1_segment).segment
    return _with_port_1(docking, np.eye(3), -np.asarray(segment.center_of_mass_b_m, dtype=float))


def in_frame(docking, config_1):
    """``docking`` with port 1 in Basilisk's frame of what carries it."""
    if not docking.port_1_segment:
        return docking
    return _with_port_1(docking, np.eye(3), -arms.find(config_1, docking.port_1_segment).frame_origin_b)


def carrier_link(docking, config_1) -> tuple[str, str]:
    """``(tag, output)`` of the state message of what carries port 1."""
    if not docking.port_1_segment:
        return docking.spacecraft_1, "scStateOutMsg"
    place = arms.find(config_1, docking.port_1_segment)
    return arms.effector_tag(docking.spacecraft_1, place.chain), place.state_output


def carrier_state(docking, config_1, first, arm_effector=None):
    """The state message of what carries port 1: the body of spacecraft 1
    (its object ``first``), or a segment of ``arm_effector``."""
    if arm_effector is None:
        return first.scStateOutMsg
    name, _, index = arms.find(config_1, docking.port_1_segment).state_output.partition("[")
    return getattr(arm_effector, name)[int(index[:-1])]


def _loaded_arm(docking, config_1, config_2, opened: bool):
    """The motion of spacecraft 1 with its joints and of spacecraft 2 about
    their joined pose: the mass matrix, how port 1 moves relative to port 2,
    and the springs and dampers of the joints (``engine.arms.free_matrices``)."""
    hub_kg = float(config_1.dry_mass_kg) - arms.mass_kg(config_1)
    mass_1, springs, dampers = arms.free_matrices(config_1, hub_kg, opened)
    place, body_2 = arms.find(config_1, docking.port_1_segment), body_of(config_2)
    turn, shift = place.pose(opened)
    held = _with_port_1(docking, turn, shift)
    back = joined_attitude(held).T
    lever = back @ (np.asarray(held.port_2_b_m, dtype=float) - np.asarray(body_2.center_of_mass_b_m, dtype=float))
    count = len(mass_1)
    mass = np.zeros((count + 6, count + 6))
    mass[:count, :count] = mass_1
    mass[count:count + 3, count:count + 3] = body_2.mass_kg * np.eye(3)
    mass[count + 3:, count + 3:] = back @ np.asarray(body_2.inertia_kg_m2, dtype=float).reshape(3, 3) @ back.T
    # How port 1 moves relative to port 2, of which the coordinates are the way and the turn of its center of mass.
    apart = np.zeros((6, count + 6))
    apart[:3, :count], apart[3:, :count] = arms.moves_of(np.asarray(held.port_1_b_m), place.carriers(opened), len(springs))
    apart[:3, count:count + 3], apart[:3, count + 3:], apart[3:, count + 3:] = -np.eye(3), _skew(lever), -np.eye(3)
    return mass, apart, springs, dampers


def _modes(mass, stiffness, damping) -> np.ndarray:
    """[1/s] Every ``s`` of ``exp(s t)`` for ``mass x'' + damping x' + stiffness x = 0``."""
    whole = len(mass)
    motion = np.zeros((2 * whole, 2 * whole))
    motion[:whole, whole:] = np.eye(whole)
    motion[whole:, :whole], motion[whole:, whole:] = -np.linalg.solve(mass, stiffness), -np.linalg.solve(mass, damping)
    return np.linalg.eigvals(motion)


def arm_modes(docking, config_1, config_2, found: Gains, opened: bool = False) -> np.ndarray:
    """[1/s] Every ``s`` of the motion ``exp(s t)`` of the joined pair with
    the joints of spacecraft 1 on their motors, at their starts or with
    ``opened`` at their last targets."""
    mass, apart, springs, dampers = _loaded_arm(docking, config_1, config_2, opened)
    stiffness = apart.T @ np.diag([found.k_d] * 3 + [found.k_a] * 3) @ apart
    damping = apart.T @ np.diag([found.c_d] * 3 + [found.c_a] * 3) @ apart
    joints = np.arange(6, 6 + len(springs))
    stiffness[joints, joints] += springs
    damping[joints, joints] += dampers
    return _modes(mass, stiffness, damping)


def config_gains(docking, config_1, config_2) -> Gains:
    """:func:`gains` for the settings of the two spacecraft. For a port on
    an arm, the frequency is that with the joints held where they start, and
    the fastest motion is that of the joints with it."""
    if not docking.port_1_segment:
        return gains(docking, body_of(config_1), body_of(config_2))
    held = at_start(docking, config_1)
    mass, springs, _ = arms.free_matrices(config_1, float(config_1.dry_mass_kg) - arms.mass_kg(config_1))
    linear, angular = arms.moves_of(np.asarray(held.port_1_b_m), [], 0)
    port = np.vstack([linear, angular])
    found = _gains_on(held, port @ np.linalg.solve(mass[:6, :6], port.T) + _second_compliance(held, body_of(config_2)))
    fastest = max(float(np.max(np.abs(arm_modes(docking, config_1, config_2, found, opened)))) for opened in (False, True))
    return replace(found, fastest=max(found.fastest, fastest))


def arm_frequencies(docking, config_1, config_2) -> tuple[float, float]:
    """[Hz] The lowest frequency of the joints of spacecraft 1 on their
    motors where they start, alone and with spacecraft 2 on the port."""
    alone = np.abs(arms.joint_modes(config_1, float(config_1.dry_mass_kg) - arms.mass_kg(config_1)))
    mass, apart, springs, dampers = _loaded_arm(docking, config_1, config_2, opened=False)
    count = 6 + len(springs)  # the ports do not move against each other, so spacecraft 1 gives the motion of spacecraft 2
    whole = np.vstack([np.eye(count), -np.linalg.solve(apart[:, count:], apart[:, :count])])
    joints = np.linalg.inv(whole.T @ mass @ whole)[6:, 6:]  # their inverse mass, with the pair free to react
    loaded = np.abs(_modes(np.linalg.inv(joints), np.diag(springs), np.diag(dampers)))
    return float(np.min(alone)) / (2.0 * math.pi), float(np.min(loaded)) / (2.0 * math.pi)


def longest_step(found: Gains) -> float:
    """[s] The longest step of the dynamics that the joined pair takes, by
    the same rule as an arm's motor (decision MB-5)."""
    return FASTEST_PER_STEP / found.fastest


def push_force(docking, mass_1_kg: float, mass_2_kg: float, step_s: float) -> float:
    """[N] The force of the push, which acts for one step of ``step_s``."""
    reduced = mass_1_kg * mass_2_kg / (mass_1_kg + mass_2_kg)  # [kg]
    return reduced * docking.separation_speed_m_s / step_s


def separation(docking, r_1, dcm_1, r_2, dcm_2) -> tuple[np.ndarray, float]:
    """The way [m] from port 1 to port 2, inertial, and the angle [rad]
    between the attitude of spacecraft 2 and the joined one. ``dcm``: from
    the inertial to the body frame."""
    return _apart(np.asarray(docking.port_1_b_m, dtype=float), np.asarray(docking.port_2_b_m, dtype=float),
                  joined_attitude(docking), r_1, dcm_1, r_2, dcm_2)


def _apart(port_1, port_2, joined, r_1, dcm_1, r_2, dcm_2) -> tuple[np.ndarray, float]:
    gap = np.asarray(r_2) + dcm_2.T @ port_2 - np.asarray(r_1) - dcm_1.T @ port_1
    error = dcm_2 @ dcm_1.T @ joined.T
    sine = np.linalg.norm([error[1, 2] - error[2, 1], error[2, 0] - error[0, 2], error[0, 1] - error[1, 0]]) / 2.0
    return gap, math.atan2(sine, (float(np.trace(error)) - 1.0) / 2.0)


def joined_state(docking, r_1, v_1, dcm_1, omega_1) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """``(r, v, dcm, omega)`` of spacecraft 2 joined to spacecraft 1: its
    body origin [m], [m/s] inertial, and its attitude and rate."""
    turn = joined_attitude(docking)
    dcm_2 = turn @ dcm_1
    port_1, port_2 = (np.asarray(p, dtype=float) for p in (docking.port_1_b_m, docking.port_2_b_m))
    way = port_1 - turn.T @ port_2  # [m] from body origin 1 to 2, in frame 1
    return (np.asarray(r_1) + dcm_1.T @ way, np.asarray(v_1) + dcm_1.T @ np.cross(omega_1, way), dcm_2,
            turn @ np.asarray(omega_1, dtype=float))


def body_of(sc_config) -> Body:
    """A spacecraft as :func:`gains` takes it."""
    return Body(float(sc_config.dry_mass_kg), solar_arrays.fsw_inertia_kg_m2(sc_config), sc_config.center_of_mass_b_m)


class _Control:
    """``DockingControl`` of ``cpp/step_modules``, for an install without it
    (decision STEP-1). It switches a docking: joined from the start or from
    the capture on, until the release; then the push, for one step."""

    moduleID: int
    _messaging: Any  # Basilisk's messages

    def __init__(self):
        super().__init__()
        messaging = self._messaging
        self.firstInMsg, self.secondInMsg = messaging.SCStatesMsgReader(), messaging.SCStatesMsgReader()
        self.joinedOutMsg, self.pushOutMsg = messaging.DeviceStatusMsg(), messaging.DeviceStatusMsg()
        self.startsDocked = False
        self.captureDistance, self.captureAngle = 0.0, 0.0  # [m], [rad]
        self.releaseNs = -1  # [ns]; -1: never
        self.separationSpeed = 0.0  # [m/s]
        self._ports: Any = None
        self._joined = self._done = False

    def setPorts(self, port_1, port_2, joined):
        self._ports = np.array(port_1), np.array(port_2), np.array(joined)

    def _switch(self, message, on: bool, now: int) -> None:
        payload = self._messaging.DeviceStatusMsgPayload()
        payload.deviceStatus = int(on)
        message.write(payload, now, self.moduleID)

    def _together(self) -> bool:
        """Whether the ports are close enough to join."""
        import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
        from Basilisk.utilities import RigidBodyKinematics

        one, two = self.firstInMsg(), self.secondInMsg()
        port_1, port_2, joined = self._ports
        gap, angle = _apart(port_1, port_2, joined, one.r_BN_N, RigidBodyKinematics.MRP2C(one.sigma_BN), two.r_BN_N,
                            RigidBodyKinematics.MRP2C(two.sigma_BN))
        return float(np.linalg.norm(gap)) <= self.captureDistance and angle <= self.captureAngle

    def Reset(self, CurrentSimNanos):
        self._joined, self._done = self.startsDocked, False
        if self.startsDocked:
            self.place(CurrentSimNanos)
        self._switch(self.joinedOutMsg, self._joined, CurrentSimNanos)
        self._switch(self.pushOutMsg, False, CurrentSimNanos)

    def UpdateState(self, CurrentSimNanos):
        push = False
        if not self._done and 0 <= self.releaseNs <= CurrentSimNanos:
            push = self._joined and self.separationSpeed > 0.0
            self._joined, self._done = False, True
            if push:
                self.prepare()
        elif not self._done and not self._joined:
            self._joined = self._together()
        self._switch(self.joinedOutMsg, self._joined, CurrentSimNanos)
        self._switch(self.pushOutMsg, push, CurrentSimNanos)

    def place(self, CurrentSimNanos) -> None:
        """At a reset, when spacecraft 2 starts on the port."""

    def prepare(self) -> None:
        """At the release, when a push follows."""


def _control_class():
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import RigidBodyKinematics, macros

    from . import step_modules

    module: Any = step_modules.base("DockingControl", type("DockingControl", (_Control, sysModel.SysModel),
                                                           {"_messaging": messaging}))

    class DockingControlModule(module):
        """Switches a docking. With ``startsDocked`` its reset, which comes
        after the spacecraft's, puts spacecraft 2 on the port of spacecraft
        1. Only the reset and the release run Python, for what they change
        in other modules of Basilisk."""

        pushStep = 0.0  # [s]
        firstMassInMsg: Any = None
        secondMassInMsg: Any = None
        _docking: Any = None  # port 1 from the point that firstInMsg gives (in_state)
        _start: Any = None  # port 1 from the body origin of spacecraft 1, at the start (at_start)
        _first: Any = None
        _second: Any = None
        _push: Any = None

        def __init__(self, name: str, docking, config_1, first, second, push, step_s: float):
            super().__init__()
            self.ModelTag = name
            self.startsDocked = bool(docking.starts_docked)
            self.captureDistance = float(docking.capture_distance_m)
            self.captureAngle = math.radians(docking.capture_angle_deg)
            self.releaseNs = -1 if docking.release_at_s is None else macros.sec2nano(docking.release_at_s)
            self.separationSpeed = float(docking.separation_speed_m_s)
            self.pushStep = float(step_s)
            self._docking, self._start = in_state(docking, config_1), at_start(docking, config_1)
            self.setPorts([float(v) for v in self._docking.port_1_b_m], [float(v) for v in self._docking.port_2_b_m],
                          joined_attitude(self._docking).tolist())
            self._first, self._second, self._push = first, second, push
            self.firstMassInMsg = messaging.SCMassPropsMsgReader()
            self.secondMassInMsg = messaging.SCMassPropsMsgReader()

        def place(self, CurrentSimNanos) -> None:
            """Spacecraft 2 at :func:`joined_state`, and its message with it."""
            def states(craft):
                hub = craft.hub
                return [craft.dynManager.getStateObject(name) for name in
                        (hub.nameOfHubPosition, hub.nameOfHubVelocity, hub.nameOfHubSigma, hub.nameOfHubOmega)]

            r, v, sigma, omega = (np.array(state.getState()).ravel() for state in states(self._first))
            r_2, v_2, dcm_2, omega_2 = joined_state(self._start, r, v, RigidBodyKinematics.MRP2C(sigma), omega)
            for state, value in zip(states(self._second), (r_2, v_2, RigidBodyKinematics.C2MRP(dcm_2), omega_2)):
                state.setState([[float(x)] for x in value])
            self._second.writeOutputStateMessages(CurrentSimNanos)

        def prepare(self) -> None:
            """The force of the push, from the masses at the release."""
            force = push_force(self._docking, self.firstMassInMsg().massSC, self.secondMassInMsg().massSC, self.pushStep)
            self._push.setK_d(force / PUSH_REACH)

    return DockingControlModule


_CONTROL = None


def DockingControl(name: str, docking, config_1, first, second, push, step_s: float):  # noqa: N802 -- a Basilisk module
    """A :class:`DockingControlModule` (built on first use: Basilisk) for
    the spacecraft objects ``first`` and ``second``, with the ``push``
    effector and the step of the dynamics."""
    global _CONTROL
    if _CONTROL is None:
        _CONTROL = _control_class()
    return _CONTROL(name, docking, config_1, first, second, push, step_s)


@dataclass
class Joint:
    """What :func:`build_docking` built for one docking."""

    docking: Any
    control: Any
    port: Any  # the constraintDynamicEffector of the joined ports
    push: Any  # the one of the separation, None without a push
    gains: Gains
    seen: Any  # the docking with port 1 from the point that the state of its carrier gives (in_state)
    first_link: str  # that state, for the journal
    carrier: Any  # its message
    carrier_recorder: Any = None  # of that state, for a port on an arm
    joined_recorder: Any = None
    load_recorder: Any = None
    flight: Any = None  # the approach of spacecraft 2 (engine.approach.Flight)


def module_tag(docking, part: str) -> str:
    """The name of a docking's module; ``part``: Control, Port or Push."""
    return f"{docking.name}Docking{part}"


def _effector(tag: str, docking):
    """A ``constraintDynamicEffector`` between the two ports."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.simulation import constraintDynamicEffector

    effector = constraintDynamicEffector.ConstraintDynamicEffector()
    effector.ModelTag = tag
    effector.setR_P1B1_B1([float(v) for v in docking.port_1_b_m])  # [m]
    effector.setR_P2B2_B2([float(v) for v in docking.port_2_b_m])  # [m]
    return effector


def _joined_mrp(docking) -> list[float]:
    """:func:`joined_attitude` as Modified Rodrigues Parameters."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.utilities import RigidBodyKinematics

    return [float(v) for v in RigidBodyKinematics.C2MRP(joined_attitude(docking))]


def _port_effector(docking, found: Gains):
    """The spring and the damper of the joined ports."""
    port = _effector(module_tag(docking, "Port"), docking)
    port.setSigma_B2B1Init(_joined_mrp(docking))
    port.setK_d(found.k_d)
    port.setK_a(MRP_PER_ANGLE * found.k_a)
    if found.c_d > 0.0:  # it takes no 0, which is what it has unset
        port.setC_d(found.c_d)
        port.setC_a(MRP_PER_ANGLE * found.c_a)
    return port


def _push_effector(docking):
    """The push of the separation; None without one."""
    if docking.separation_speed_m_s <= 0.0:
        return None
    push = _effector(module_tag(docking, "Push"), docking)
    push.setR_P2P1_B1Init([float(v) for v in PUSH_REACH * _unit(docking.axis_1_b)])  # [m]
    push.setK_d(1.0)  # [N/m] until the control sets it at the release
    return push


def build_docking(scSim, task_name: str, docking, config_1, config_2, first, second, lead, step_s: float,
                  arm_effector=None) -> Joint:
    """The modules of one docking between the spacecraft objects ``first``
    and ``second``, in the task and wired. ``lead`` is the object that
    integrates their group (:func:`schema.docking.groups`): the first of
    it in the task, so that every message of the group is of one time.
    ``arm_effector``: the effector of the arm that carries port 1."""
    for craft in (first, second):
        if craft is not lead and not craft.isDynamicsSynced:
            lead.syncDynamicsIntegration(craft)
            build_journal.record(craft, "isDynamicsSynced", True, build_journal.ENGINE_DEFAULT,
                                 f"engine.docking: {lead.ModelTag} integrates both spacecraft in one step")
    found = config_gains(docking, config_1, config_2)
    local = in_frame(docking, config_1)
    port, push = _port_effector(local, found), _push_effector(docking)
    control = DockingControl(module_tag(docking, "Control"), docking, config_1, first, second, push, step_s)
    control.firstInMsg.subscribeTo(carrier_state(docking, config_1, first, arm_effector))
    control.secondInMsg.subscribeTo(second.scStateOutMsg)
    control.firstMassInMsg.subscribeTo(first.scMassOutMsg)
    control.secondMassInMsg.subscribeTo(second.scMassOutMsg)
    scSim.AddModelToTask(task_name, control, CONTROL_PRIORITY)
    for effector, switch in ((port, control.joinedOutMsg), (push, control.pushOutMsg)):
        if effector is not None:
            effector.effectorStatusInMsg.subscribeTo(switch)
            if arm_effector is None:
                first.addDynamicEffector(effector)
            else:
                arm_effector.addDynamicEffector(effector, arms.find(config_1, docking.port_1_segment).index + 1)
            second.addDynamicEffector(effector)
            scSim.AddModelToTask(task_name, effector, EFFECTOR_PRIORITY)
    return Joint(docking, control, port, push, found, in_state(docking, config_1),
                 ".".join(carrier_link(docking, config_1)), carrier_state(docking, config_1, first, arm_effector))


def step_problem(docking, step_s: float, longest_s: float) -> str:
    """The message for a step of the dynamics that is too long."""
    return (f"docking {docking.name!r}: a dynamics step of {step_s:g} s is too long for the joined ports, which take "
            f"{longest_s:.3g} s at most -- shorten sim_settings.dynamics_task_rate_s or lower frequency_hz or damping_ratio")


#: What a Monte Carlo dispersion can change that spacecraft 2 of a docking that starts joined gets from spacecraft 1.
_PLACED_QUANTITIES = ("orbit_elements", "attitude_sigma_bn", "angular_rate_bn_b")


def findings(scenario) -> list[Finding]:
    """What a run with the dockings of ``scenario`` cannot do or does not
    use: a step that it refuses, a separation after its end, two attitude
    controls on one joined pair, a dispersion of a state that the port
    gives."""
    configs = {sc.name: sc for sc in scenario.spacecraft}
    run_s = float(scenario.sim_settings.duration_days) * 86400.0  # [s]
    step_s = float(scenario.sim_settings.dynamics_task_rate_s)
    dispersed = [(d.spacecraft, d.quantity) for d in getattr(scenario.monte_carlo, "dispersions", None) or []]
    found = []
    for docking in scenario.dockings:
        one, two = configs[docking.spacecraft_1], configs[docking.spacecraft_2]
        longest_s = longest_step(config_gains(docking, one, two))
        if step_s > longest_s:
            found.append(Finding(step_problem(docking, step_s, longest_s), "docking.step_too_large",
                                 actual=f"{step_s:g} s", limit=f"{longest_s:.3g} s"))
        if docking.port_1_segment:
            alone_hz, loaded_hz = arm_frequencies(docking, one, two)
            if loaded_hz < SOFT_ARM * alone_hz:
                found.append(Finding(f"docking {docking.name!r}: with {two.name} on {docking.port_1_segment!r} the joints "
                                     f"of {one.name} swing at {loaded_hz:.2g} Hz, alone at {alone_hz:.2g} Hz: their "
                                     "motors are weak for this load", "docking.soft_arm",
                                     actual=f"{loaded_hz:.2g} Hz", limit=f"{SOFT_ARM * alone_hz:.2g} Hz"))
        if docking.release_at_s is not None and docking.release_at_s >= run_s:
            found.append(Finding(f"docking {docking.name!r}: the separation at {docking.release_at_s:g} s is after the "
                                 f"end of the run at {run_s:g} s", "docking.late_release"))
        both = all(sc.fsw_mode is not None or sc.comms_pointing is not None for sc in (one, two))
        if both and docking.approach is None:  # an approach frees spacecraft 2 when the ports join
            found.append(Finding(f"docking {docking.name!r}: {one.name} and {two.name} both control their attitude while "
                                 "they are joined, so the two controls work against each other", "docking.two_controls"))
        if docking.starts_docked:
            found += [Finding(f"docking {docking.name!r}: the dispersion of {two.name}.{quantity} has no effect, "
                              f"{one.name} gives {two.name} its place at the start", "docking.dispersion_unused")
                      for name, quantity in dispersed if name == two.name and quantity in _PLACED_QUANTITIES]
    return found


def build(scSim, task_name: str, scenario, objects: dict, record, chains: dict | None = None) -> list[Joint]:
    """Every docking of ``scenario`` between the spacecraft ``objects`` (by
    name), with its recorders (``record`` of a message). ``chains``: the
    built arms and booms (``engine.arms.Chain``) by spacecraft. Raises ValueError
    when the dynamics step is too long for one."""
    names = [sc.name for sc in scenario.spacecraft]
    configs = {sc.name: sc for sc in scenario.spacecraft}
    step_s = float(scenario.sim_settings.dynamics_task_rate_s)
    leads = {name: min(group, key=names.index) for group in groups(scenario.dockings) for name in group}
    placed = placement_order(scenario.dockings)  # their resets run in this order
    built = []
    for docking in [*placed, *(d for d in scenario.dockings if not d.starts_docked)]:
        one, two = docking.spacecraft_1, docking.spacecraft_2
        arm = None
        if docking.port_1_segment:
            tag, _ = carrier_link(docking, configs[one])
            arm = next(chain.effector for chain in (chains or {})[one] if chain.effector.ModelTag == tag)
        joint = build_docking(scSim, task_name, docking, configs[one], configs[two], objects[one], objects[two],
                              objects[leads[one]], step_s, arm)
        longest_s = longest_step(joint.gains)
        if step_s > longest_s:
            raise ValueError(step_problem(docking, step_s, longest_s))
        joint.joined_recorder = record(joint.control.joinedOutMsg)
        joint.load_recorder = record(joint.port.constraintElements)
        if arm is not None:
            joint.carrier_recorder = record(joint.carrier)
            scSim.AddModelToTask(task_name, joint.carrier_recorder)
        for recorder in (joint.joined_recorder, joint.load_recorder):
            scSim.AddModelToTask(task_name, recorder)
        built.append(joint)
        if build_journal.enabled():
            _journal(joint, f"dockings[{scenario.dockings.index(docking)}]", leads[one])
    return built


def _journal(joint: Joint, at: str, lead: str) -> None:
    """Record in the build journal what :func:`build_docking` set; ``at``
    is the docking's place in the scenario."""
    record, field_kind, default = build_journal.record, build_journal.FIELD, build_journal.ENGINE_DEFAULT
    docking, control, made_by = joint.docking, joint.control, "engine.docking.build_docking"
    stiffness = f"{at}.frequency_hz (the lowest of the joined pair, from both masses, inertias and ports)"
    damping = f"{at}.damping_ratio, {at}.frequency_hz"
    record(control, "port", joint.port.ModelTag, default, made_by)
    record(control, "lead", lead, default, "engine.docking: the spacecraft that integrates the group")
    for key, value, name, unit in (
            ("startsDocked", control.startsDocked, "starts_docked", ""),
            ("captureDistance", control.captureDistance, "capture_distance_m", "m"),
            ("captureAngle", control.captureAngle, "capture_angle_deg (deg to rad)", "rad"),
            ("releaseNs", control.releaseNs, "release_at_s (s to ns; -1: never)", "ns"),
            ("separationSpeed", control.separationSpeed, "separation_speed_m_s", "m/s")):
        record(control, key, value, field_kind, f"{at}.{name}", unit=unit)
    record(control, "pushStep", control.pushStep, field_kind, "sim_settings.dynamics_task_rate_s", unit="s")
    for key, link in (("firstInMsg", joint.first_link), ("secondInMsg", f"{docking.spacecraft_2}.scStateOutMsg"),
                      ("firstMassInMsg", f"{docking.spacecraft_1}.scMassOutMsg"),
                      ("secondMassInMsg", f"{docking.spacecraft_2}.scMassOutMsg")):
        record(control, key, link, field_kind, f"{at}.spacecraft_{'1' if key.startswith('first') else '2'}")
    for effector, switch in ((joint.port, "joinedOutMsg"), (joint.push, "pushOutMsg")):
        if effector is None:
            continue
        record(effector, "setR_P1B1_B1", np.asarray(effector.getR_P1B1_B1(), dtype=float).ravel().tolist(), field_kind,
               f"{at}.port_1_b_m" + (" (from the origin of the segment's frame)" if docking.port_1_segment else ""), unit="m")
        record(effector, "setR_P2B2_B2", [float(v) for v in docking.port_2_b_m], field_kind, f"{at}.port_2_b_m", unit="m")
        record(effector, "effectorStatusInMsg", f"{control.ModelTag}.{switch}", default, made_by)
    record(joint.port, "setSigma_B2B1Init", _joined_mrp(docking), field_kind,
           f"{at}.axis_1_b, {at}.up_1_b, {at}.axis_2_b, {at}.up_2_b (the attitude of spacecraft 2 to 1, as MRP)")
    record(joint.port, "setK_d", joint.gains.k_d, field_kind, stiffness, unit="N/m")
    record(joint.port, "setK_a", MRP_PER_ANGLE * joint.gains.k_a, field_kind, stiffness, unit="N*m")
    if joint.gains.c_d > 0.0:
        record(joint.port, "setC_d", joint.gains.c_d, field_kind, damping, unit="N*s/m")
        record(joint.port, "setC_a", MRP_PER_ANGLE * joint.gains.c_a, field_kind, damping, unit="N*m*s")
    if joint.push is not None:
        record(control, "push", joint.push.ModelTag, default, made_by)
        record(joint.push, "setR_P2P1_B1Init", [float(v) for v in PUSH_REACH * _unit(docking.axis_1_b)], default,
               f"engine.docking.PUSH_REACH along {at}.axis_1_b", unit="m")


def series(built: list[Joint], states: dict) -> list:
    """The time series of every docking (``schema.docking.series_names``).
    ``states``: each spacecraft's state recorder, by name."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.utilities import RigidBodyKinematics

    from .results import TimeSeries

    out = []
    for joint in built:
        docking, prefix = joint.seen, f"{SERIES_PREFIX}.{joint.docking.name}"
        one, two = joint.carrier_recorder or states[docking.spacecraft_1], states[docking.spacecraft_2]
        t = np.asarray(one.times(), dtype=float) * 1.0e-9  # [s]
        gaps, angles, forces, torques = (np.zeros(len(t)) for _ in range(4))
        port_1, port_2 = (np.asarray(p, dtype=float) for p in (docking.port_1_b_m, docking.port_2_b_m))
        turn = joined_attitude(docking)
        force_n, about_origin = np.asarray(joint.load_recorder.Fc_N), np.asarray(joint.load_recorder.L2_B2)
        for k, (r_1, sigma_1, r_2, sigma_2) in enumerate(zip(np.asarray(one.r_BN_N), np.asarray(one.sigma_BN),
                                                            np.asarray(two.r_BN_N), np.asarray(two.sigma_BN))):
            dcm_2 = RigidBodyKinematics.MRP2C(sigma_2)
            gap, angles[k] = _apart(port_1, port_2, turn, r_1, RigidBodyKinematics.MRP2C(sigma_1), r_2, dcm_2)
            gaps[k], forces[k] = np.linalg.norm(gap), np.linalg.norm(force_n[k])
            torques[k] = np.linalg.norm(about_origin[k] - np.cross(port_2, dcm_2 @ force_n[k]))  # at the port
        joined = np.asarray(joint.joined_recorder.deviceStatus, dtype=float)
        forces, torques = forces * joined, torques * joined  # the effector's load before the first switch acts on nothing
        for leaf, values, unit in (("joined", joined, "-"), ("gap", gaps, "m"),
                                   ("misalignment", np.degrees(angles), "deg"), ("force", forces, "N"),
                                   ("torque", torques, "N*m")):
            out.append(TimeSeries(f"{prefix}.{leaf}", t, (leaf,), values.reshape(-1, 1), units=unit))
        if joint.flight is not None:
            out += joint.flight.series(prefix, float(t[np.argmax(joined > 0.0)]) if joined.any() else math.inf)
    return out
