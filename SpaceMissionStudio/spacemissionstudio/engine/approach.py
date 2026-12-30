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
The guided approach of spacecraft 2 to the port of spacecraft 1
(``schema.docking.ApproachConfig``, schema 43, decisions MB-25 to MB-30).

Basilisk's own flight software flies it. ``inertialCartFeedback`` gives the
force from the state of the spacecraft and a reference state, and
``attTrackingError`` the attitude error to a reference attitude. This module
adds what they need for a docking, and nothing of their laws:

* :class:`Path` is the way of port 2 as seen from port 1: from where it is
  at the start of the approach to the standoff point, a wait there, and the
  axis of the port at the closing speed. It is smooth: the speed never
  jumps, and the acceleration only at the ends of a part.
* :func:`reference` turns a point of the path into the position, velocity
  and acceleration of spacecraft 2 that go with the motion of spacecraft 1,
  also when that turns.
* The guidance module writes these references, and the thrust module limits
  the force, holds it back once the ports have joined, and switches the
  attitude guidance: the spacecraft's own mode before the approach, the
  joined attitude during it, no error at all while the two are joined (the
  attitude control then lets go, so it does not work against the control of
  spacecraft 1), and the own mode again after a separation.

The force acts at the center of mass, as an ideal thruster in every
direction (``extForceTorque``). The guidance knows both states exactly.

**The gains.** The position control is a critically damped oscillator of
``frequency_hz``: ``K = m w^2`` and ``P = 2 m w``, with the mass of the
spacecraft.

Everything above :func:`build` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import numpy as np

from .. import constants
from ..schema.findings import Finding
from . import build_journal
from .docking import _port_axes, in_state, joined_attitude
from .docking import module_tag as docking_tag

#: [-] The peak of the speed and of the acceleration of the smooth way between two points at rest, over the mean speed
#: and over the distance divided by the square of the time.
PEAK_SPEED = 1.875
PEAK_ACCELERATION = 10.0 / math.sqrt(3.0)
#: [-] The part of the largest force that the way to the standoff point may take at most, so the control has the rest.
PATH_SHARE = 0.5
#: [-] The angular frequency of the control times the step of the flight software, at most.
CONTROL_PER_STEP = 0.3


class Path:
    """The way of port 2 as seen from port 1, in the frame of port 1 (its
    axis, its up direction and the third one) over the time [s] since the
    start of the approach.

    ``place`` [m] and ``speed`` [m/s] are those at that start, and
    ``acceleration`` [m/s^2] is what the largest force can give."""

    def __init__(self, approach, place, speed, acceleration: float):
        self.start, self.speed = np.asarray(place, dtype=float), np.asarray(speed, dtype=float)
        self.standoff = np.array([approach.standoff_m, 0.0, 0.0])
        distance = float(np.linalg.norm(self.standoff - self.start))
        self.transfer_s = max(PEAK_SPEED * distance / approach.transfer_speed_m_s,
                              math.sqrt(PEAK_ACCELERATION * distance / (PATH_SHARE * acceleration)),
                              # the speed at the start stops within the share of the force too
                              float(np.linalg.norm(self.speed)) * 3.0 / (PATH_SHARE * acceleration))
        self.close_s = self.transfer_s + approach.hold_s
        self.closing = approach.closing_speed_m_s
        self.ramp_s = max(PEAK_SPEED * self.closing / (PATH_SHARE * acceleration),
                          1.0 / (2.0 * math.pi * approach.frequency_hz))

    def at(self, t: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The place [m], the speed [m/s] and the acceleration [m/s^2]."""
        if t < self.transfer_s:
            return self._transfer(t)
        zero = np.zeros(3)
        if t < self.close_s:
            return self.standoff, zero, zero
        along, speed, acceleration = self._closing(t - self.close_s)
        if along >= self.standoff[0]:  # at the port, where the ports should have joined
            return zero, zero, zero
        axis = np.array([-1.0, 0.0, 0.0])
        return self.standoff + along * axis, speed * axis, acceleration * axis

    def _transfer(self, t: float):
        """The polynomial of fifth degree with the place and the speed of
        the start, and the standoff point at rest."""
        span, way = self.transfer_s, self.standoff - self.start
        x, drift = t / span, self.speed * span
        a, b, c = 10.0 * way - 6.0 * drift, -15.0 * way + 8.0 * drift, 6.0 * way - 3.0 * drift
        place = self.start + drift * x + a * x ** 3 + b * x ** 4 + c * x ** 5
        speed = (drift + 3.0 * a * x ** 2 + 4.0 * b * x ** 3 + 5.0 * c * x ** 4) / span
        return place, speed, (6.0 * a * x + 12.0 * b * x ** 2 + 20.0 * c * x ** 3) / span ** 2

    def _closing(self, t: float) -> tuple[float, float, float]:
        """The way, the speed and the acceleration towards the port: the
        speed grows smoothly over ``ramp_s`` and then stays."""
        if t >= self.ramp_s:
            return self.closing * (t - 0.5 * self.ramp_s), self.closing, 0.0
        x = t / self.ramp_s
        return (self.closing * self.ramp_s * (x ** 3 - 0.5 * x ** 4), self.closing * (3.0 * x ** 2 - 2.0 * x ** 3),
                self.closing * 6.0 * (x - x ** 2) / self.ramp_s)


def seen_from_port(docking, r_1, v_1, dcm_1, omega_1, r_2, v_2) -> tuple[np.ndarray, np.ndarray]:
    """Where port 2 is [m] and how fast it moves [m/s], as seen from port 1
    in its frame, when spacecraft 2 has its joined attitude and turns with
    spacecraft 1. ``dcm_1``: from the inertial to the body frame."""
    return _seen(_port_axes(docking.axis_1_b, docking.up_1_b), _offset(docking), r_1, v_1, dcm_1, omega_1, r_2, v_2)


def _seen(axes, offset, r_1, v_1, dcm_1, omega_1, r_2, v_2) -> tuple[np.ndarray, np.ndarray]:
    way = dcm_1 @ (np.asarray(r_2) - np.asarray(r_1))
    speed = dcm_1 @ (np.asarray(v_2) - np.asarray(v_1)) - np.cross(omega_1, way)
    return axes.T @ (way - offset), axes.T @ speed


def _offset(docking) -> np.ndarray:
    """The way [m] from body origin 1 to 2 when joined, in body frame 1."""
    return (np.asarray(docking.port_1_b_m, dtype=float)
            - joined_attitude(docking).T @ np.asarray(docking.port_2_b_m, dtype=float))


def reference(docking, place, speed, acceleration, r_1, v_1, a_1, dcm_1, omega_1):
    """The inertial position, velocity and acceleration of spacecraft 2 for
    a point of the path. ``a_1``: the acceleration of spacecraft 1."""
    return _reference(_port_axes(docking.axis_1_b, docking.up_1_b), _offset(docking), place, speed, acceleration,
                      r_1, v_1, a_1, dcm_1, omega_1)


def _reference(axes, offset, place, speed, acceleration, r_1, v_1, a_1, dcm_1, omega_1):
    way, along, change = offset + axes @ place, axes @ speed, axes @ acceleration
    omega = np.asarray(omega_1, dtype=float)
    return (np.asarray(r_1) + dcm_1.T @ way,
            np.asarray(v_1) + dcm_1.T @ (along + np.cross(omega, way)),
            np.asarray(a_1) + dcm_1.T @ (change + 2.0 * np.cross(omega, along) + np.cross(omega, np.cross(omega, way))))


def control_gains(approach, mass_kg: float) -> tuple[float, float]:
    """``K`` [N/m] and ``P`` [N*s/m] of the position control."""
    w = 2.0 * math.pi * approach.frequency_hz  # [rad/s]
    return mass_kg * w * w, 2.0 * mass_kg * w


def longest_step(approach) -> float:
    """[s] The longest step of the flight software for the control."""
    return CONTROL_PER_STEP / (2.0 * math.pi * approach.frequency_hz)


def propellant_kg(mass_kg: float, delta_v_m_s, isp_s: float):
    """[kg] What a spacecraft of ``mass_kg`` takes for ``delta_v_m_s``."""
    return mass_kg * (1.0 - np.exp(-np.asarray(delta_v_m_s) / (isp_s * constants.STANDARD_GRAVITY_M_S2)))


class _Guidance:
    """``ApproachGuidance`` of ``cpp/step_modules``, for an install without
    it (decision STEP-1): writes the references of the approach, and what
    Basilisk's laws read with them, the state and the mass of the
    spacecraft."""

    moduleID: int
    _messaging: Any  # Basilisk's messages

    def __init__(self):
        super().__init__()
        messaging = self._messaging
        self.targetInMsg, self.ownInMsg = messaging.SCStatesMsgReader(), messaging.SCStatesMsgReader()
        self.massInMsg = messaging.SCMassPropsMsgReader()
        self.navOutMsg, self.refOutMsg = messaging.NavTransMsg(), messaging.TransRefMsg()
        self.attRefOutMsg, self.configOutMsg = messaging.AttRefMsg(), messaging.VehicleConfigMsg()
        self.startNs, self.mu, self.logInterval = 0, 0.0, 0.0  # [ns], [m^3/s^2], [s]
        self._ports: Any = None
        self._approach: Any = None
        self._path: Path | None = None
        self._times: list = []  # [s]
        self._errors: list = []  # [m]

    def setPort(self, axes, offset, joined):
        self._ports = np.array(axes), np.array(offset), np.array(joined)

    def setApproach(self, standoff, transfer_speed, hold, closing_speed, frequency, max_force):
        self._approach = SimpleNamespace(
            standoff_m=standoff, transfer_speed_m_s=transfer_speed, hold_s=hold, closing_speed_m_s=closing_speed,
            frequency_hz=frequency, max_force_n=max_force)

    def recordTimes(self):
        return self._times

    def errors(self):
        return self._errors

    def _mass(self, now: int) -> float:
        mass = float(self.massInMsg().massSC) if self.massInMsg.isWritten() else 0.0
        payload = self._messaging.VehicleConfigMsgPayload()
        payload.massSC = mass if mass > 0.0 else 1.0  # [kg] the control asks for a mass before the first step
        self.configOutMsg.write(payload, now, self.moduleID)
        return float(payload.massSC)

    def Reset(self, CurrentSimNanos):
        self._path = None
        self._times, self._errors = [], []
        self._mass(CurrentSimNanos)

    def UpdateState(self, CurrentSimNanos):
        import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
        from Basilisk.utilities import RigidBodyKinematics

        mass, (axes, offset, joined) = self._mass(CurrentSimNanos), self._ports
        target, own = self.targetInMsg(), self.ownInMsg()
        r_1, v_1, omega_1 = (np.array(x) for x in (target.r_BN_N, target.v_BN_N, target.omega_BN_B))
        r_2, v_2 = np.array(own.r_BN_N), np.array(own.v_BN_N)
        dcm_1 = RigidBodyKinematics.MRP2C(target.sigma_BN)
        nav = self._messaging.NavTransMsgPayload()
        nav.r_BN_N, nav.v_BN_N = r_2.tolist(), v_2.tolist()
        self.navOutMsg.write(nav, CurrentSimNanos, self.moduleID)
        attitude = self._messaging.AttRefMsgPayload()
        attitude.sigma_RN = [float(v) for v in RigidBodyKinematics.C2MRP(joined @ dcm_1)]
        attitude.omega_RN_N = (dcm_1.T @ omega_1).tolist()
        self.attRefOutMsg.write(attitude, CurrentSimNanos, self.moduleID)
        since = (CurrentSimNanos - self.startNs) * 1.0e-9  # [s]
        ref, error = self._messaging.TransRefMsgPayload(), 0.0
        if since >= 0.0:
            if self._path is None:
                place, speed = _seen(axes, offset, r_1, v_1, dcm_1, omega_1, r_2, v_2)
                self._path = Path(self._approach, place, speed, self._approach.max_force_n / mass)
            a_1 = -self.mu * r_1 / np.linalg.norm(r_1) ** 3
            r, v, a = _reference(axes, offset, *self._path.at(since), r_1, v_1, a_1, dcm_1, omega_1)
            ref.r_RN_N, ref.v_RN_N, ref.a_RN_N = r.tolist(), v.tolist(), a.tolist()
            error = float(np.linalg.norm(r_2 - r))
        now_s = CurrentSimNanos * 1.0e-9
        if not self._times or now_s - self._times[-1] >= self.logInterval - 1.0e-6:
            self._times.append(now_s)
            self._errors.append(error)
        self.refOutMsg.write(ref, CurrentSimNanos, self.moduleID)


class _Thrust:
    """``ApproachThrust`` of ``cpp/step_modules``, for an install without it
    (decision STEP-1): limits the force of the position control and lets it
    act only in the approach, and says which attitude guidance is in
    force."""

    moduleID: int
    _messaging: Any  # Basilisk's messages

    def __init__(self):
        super().__init__()
        messaging = self._messaging
        self.ownInMsg, self.massInMsg = messaging.SCStatesMsgReader(), messaging.SCMassPropsMsgReader()
        self.forceInMsg, self.joinedInMsg = messaging.CmdForceInertialMsgReader(), messaging.DeviceStatusMsgReader()
        self.ownGuidInMsg, self.dockGuidInMsg = messaging.AttGuidMsgReader(), messaging.AttGuidMsgReader()
        self.forceOutMsg, self.torqueOutMsg = messaging.CmdForceInertialMsg(), messaging.CmdTorqueBodyMsg()
        self.attGuidOutMsg = messaging.AttGuidMsg()
        self.startNs, self.maxForce, self.logInterval = 0, 0.0, 0.0  # [ns], [N], [s]
        self._forget()

    def _forget(self) -> None:
        self._was_joined, self._delta_v = False, 0.0  # [m/s]
        self._held = 0.0  # [m/s^2] the acceleration that the last command gives
        self._last: int | None = None  # [ns]
        self._times: list = []  # [s]
        self._forces: list = []  # [N]
        self._delta_vs: list = []  # [m/s]

    def recordTimes(self):
        return self._times

    def forces(self):
        return self._forces

    def deltaVs(self):
        return self._delta_vs

    def Reset(self, CurrentSimNanos):
        self._forget()
        self.forceOutMsg.write(self._messaging.CmdForceInertialMsgPayload(), CurrentSimNanos, self.moduleID)
        self.torqueOutMsg.write(self._messaging.CmdTorqueBodyMsgPayload(), CurrentSimNanos, self.moduleID)
        self.attGuidOutMsg.write(self._messaging.AttGuidMsgPayload(), CurrentSimNanos, self.moduleID)

    def _guidance(self, flies: bool, joined: bool):
        """The attitude guidance in force (module docstring)."""
        if joined:
            free = self._messaging.AttGuidMsgPayload()
            free.omega_RN_B = list(self.ownInMsg().omega_BN_B)
            return free
        return self.dockGuidInMsg() if flies else self.ownGuidInMsg()

    def UpdateState(self, CurrentSimNanos):
        import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
        from Basilisk.utilities import RigidBodyKinematics

        joined = bool(self.joinedInMsg().deviceStatus)
        self._was_joined = self._was_joined or joined
        flies = CurrentSimNanos >= self.startNs and not self._was_joined
        self.attGuidOutMsg.write(self._guidance(flies, joined), CurrentSimNanos, self.moduleID)
        force = np.array(self.forceInMsg().forceRequestInertial) if flies else np.zeros(3)  # [N]
        size = float(np.linalg.norm(force))
        if size > self.maxForce:
            force, size = force * (self.maxForce / size), self.maxForce
        body, state = self.massInMsg(), self.ownInMsg()
        command = self._messaging.CmdForceInertialMsgPayload()
        command.forceRequestInertial = force.tolist()
        self.forceOutMsg.write(command, CurrentSimNanos, self.moduleID)
        torque = self._messaging.CmdTorqueBodyMsgPayload()  # about the body's origin, so that the force acts at the
        torque.torqueRequestBody = np.cross(np.array(body.c_B),  # center of mass
                                            RigidBodyKinematics.MRP2C(state.sigma_BN) @ force).tolist()
        self.torqueOutMsg.write(torque, CurrentSimNanos, self.moduleID)
        self._keep(CurrentSimNanos, size, float(body.massSC))

    def _keep(self, now: int, size: float, mass: float) -> None:
        """The force and the velocity change so far, at the record interval."""
        self._delta_v += self._held * (now - (self._last if self._last is not None else now)) * 1.0e-9
        if not self._times or now * 1.0e-9 - self._times[-1] >= self.logInterval - 1.0e-6:
            self._times.append(now * 1.0e-9)
            self._forces.append(size)
            self._delta_vs.append(self._delta_v)
        self._held, self._last = size / mass, now


def _classes():
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging, sysModel

    from . import step_modules

    def base(name: str, in_python: type) -> Any:
        return step_modules.base(name, type(name, (in_python, sysModel.SysModel), {"_messaging": messaging}))

    guidance: Any = base("ApproachGuidance", _Guidance)
    thrust: Any = base("ApproachThrust", _Thrust)

    class ApproachGuidanceModule(guidance):
        """Writes the references of the approach."""

        def __init__(self, name: str, docking, config_1, mu: float, record_interval_s: float | None):
            super().__init__()
            self.ModelTag = name
            self.logInterval = float(record_interval_s or 0.0)
            way, held = docking.approach, in_state(docking, config_1)
            self.startNs, self.mu = round(way.start_s * 1.0e9), float(mu)
            self.setPort(_port_axes(held.axis_1_b, held.up_1_b).tolist(), _offset(held).tolist(),
                         joined_attitude(held).tolist())
            self.setApproach(float(way.standoff_m), float(way.transfer_speed_m_s), float(way.hold_s),
                             float(way.closing_speed_m_s), float(way.frequency_hz), float(way.max_force_n))

    class ApproachThrustModule(thrust):
        """Limits the force of the approach and switches the attitude guidance."""

        def __init__(self, name: str, docking, record_interval_s: float | None):
            super().__init__()
            self.ModelTag = name
            self.startNs = round(docking.approach.start_s * 1.0e9)
            self.maxForce, self.logInterval = float(docking.approach.max_force_n), float(record_interval_s or 0.0)

    return ApproachGuidanceModule, ApproachThrustModule


_CLASSES = None


def _modules():
    """The two module classes (built on first use: Basilisk)."""
    global _CLASSES
    if _CLASSES is None:
        _CLASSES = _classes()
    return _CLASSES


def guidance_module(name: str, docking, config_1, mu: float, record_interval_s: float | None):
    """The Basilisk module that flies the path of ``docking.approach`` to
    the port of spacecraft 1 (its settings ``config_1``)."""
    return _modules()[0](name, docking, config_1, mu, record_interval_s)


def thrust_module(name: str, docking, record_interval_s: float | None):
    """The Basilisk module that limits and switches the approach's force."""
    return _modules()[1](name, docking, record_interval_s)


@dataclass
class Flight:
    """What :func:`build` made for one approach."""

    docking: Any
    guidance: Any
    law: Any  # inertialCartFeedback
    tracking: Any  # attTrackingError to the joined attitude
    thrust: Any
    effector: Any  # the extForceTorque that acts on spacecraft 2
    mass_kg: float  # of spacecraft 2, for the propellant

    def series(self, prefix: str, joined_at_s: float = math.inf) -> list:
        """The distance from the path, the force, the velocity change and
        the propellant of the approach. The path ends when the ports join,
        at ``joined_at_s``: from then on the distance is 0."""
        from .results import TimeSeries

        log, path = self.thrust, self.guidance
        error = np.where(np.asarray(path.recordTimes()) < joined_at_s, np.asarray(path.errors(), dtype=float), 0.0)
        times, delta_v = log.recordTimes(), np.asarray(log.deltaVs(), dtype=float)  # [s], [m/s]
        used = propellant_kg(self.mass_kg, delta_v, self.docking.approach.isp_s)
        return [TimeSeries(f"{prefix}.{leaf}", np.asarray(times, dtype=float), (leaf,),
                           np.asarray(values, dtype=float).reshape(-1, 1), units=unit)
                for leaf, times, values, unit in (
                    ("approach_error", path.recordTimes(), error, "m"), ("approach_force", times, log.forces(), "N"),
                    ("approach_delta_v", times, delta_v, "m/s"), ("approach_propellant", times, used, "kg"))]


def module_tag(docking, part: str) -> str:
    """The name of an approach's module."""
    return f"{docking.name}Approach{part}"


def step_problem(docking, step_s: float) -> str:
    """The message for a step of the flight software that is too long."""
    return (f"docking {docking.name!r}: a flight software step of {step_s:g} s is too long for the position control of "
            f"the approach, which takes {longest_step(docking.approach):.3g} s at most -- shorten the step of the flight "
            "software or lower approach.frequency_hz")


def findings(scenario) -> list[Finding]:
    """What a run cannot do with the approaches of ``scenario``."""
    run_s, step_s = float(scenario.sim_settings.duration_days) * 86400.0, scenario.sim_settings.fsw_rate_s()  # [s]
    found = []
    for docking in scenario.dockings:
        if docking.approach is None:
            continue
        longest_s = longest_step(docking.approach)
        if step_s > longest_s:
            found.append(Finding(step_problem(docking, step_s), "docking.approach_step",
                                 actual=f"{step_s:g} s", limit=f"{longest_s:.3g} s"))
        if docking.approach.start_s >= run_s:
            found.append(Finding(f"docking {docking.name!r}: the approach starts at {docking.approach.start_s:g} s, after "
                                 f"the end of the run at {run_s:g} s", "docking.late_approach"))
    return found


def build(scSim, fsw_task: str, dyn_task: str, docking, configs, craft, nav, own_guid_msg, mu: float,
          record_interval_s: float | None) -> Flight:
    """The modules of the approach that ``craft``, spacecraft 2 of
    ``docking``, flies: in the flight software's task between the guidance
    (``own_guid_msg``) and the controller, which reads
    ``flight.thrust.attGuidOutMsg`` in its place. ``configs``: the settings
    of spacecraft 1 and 2. :func:`connect` adds spacecraft 1."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.fswAlgorithms import attTrackingError, inertialCartFeedback
    from Basilisk.simulation import extForceTorque

    guidance = guidance_module(module_tag(docking, "Guidance"), docking, configs[0], mu, record_interval_s)
    guidance.ownInMsg.subscribeTo(craft.scStateOutMsg)
    guidance.massInMsg.subscribeTo(craft.scMassOutMsg)
    law = inertialCartFeedback.InertialCartFeedback()
    law.ModelTag = module_tag(docking, "Control")
    k, p = control_gains(docking.approach, float(configs[1].dry_mass_kg))
    law.setK((k * np.eye(3)).ravel().tolist())
    law.setP((p * np.eye(3)).ravel().tolist())
    law.setMu(float(mu))
    law.deputyNavInMsg.subscribeTo(guidance.navOutMsg)
    law.deputyRefInMsg.subscribeTo(guidance.refOutMsg)
    law.deputyVehicleConfigInMsg.subscribeTo(guidance.configOutMsg)
    tracking = attTrackingError.attTrackingError()
    tracking.ModelTag = module_tag(docking, "Attitude")
    tracking.attNavInMsg.subscribeTo(nav.attOutMsg)
    tracking.attRefInMsg.subscribeTo(guidance.attRefOutMsg)
    thrust = thrust_module(module_tag(docking, "Thrust"), docking, record_interval_s)
    for reader, message in ((thrust.ownInMsg, craft.scStateOutMsg), (thrust.massInMsg, craft.scMassOutMsg),
                            (thrust.forceInMsg, law.forceOutMsg), (thrust.dockGuidInMsg, tracking.attGuidOutMsg),
                            (thrust.ownGuidInMsg, own_guid_msg)):
        reader.subscribeTo(message)
    for module in (guidance, law, tracking, thrust):
        scSim.AddModelToTask(fsw_task, module)
    effector = extForceTorque.ExtForceTorque()
    effector.ModelTag = module_tag(docking, "Force")
    effector.cmdForceInertialInMsg.subscribeTo(thrust.forceOutMsg)
    effector.cmdTorqueInMsg.subscribeTo(thrust.torqueOutMsg)
    craft.addDynamicEffector(effector)
    scSim.AddModelToTask(dyn_task, effector)
    return Flight(docking, guidance, law, tracking, thrust, effector, float(configs[1].dry_mass_kg))


def journal(flight: Flight, at: str, sc_at: str, target_link: str, nav_tag: str, own_guid_link: str) -> None:
    """Record in the build journal what :func:`build` and :func:`connect`
    set. ``at`` and ``sc_at``: the places of the docking and of spacecraft 2
    in the scenario; ``target_link``: what carries port 1; ``own_guid_link``: the guidance of the spacecraft."""
    record, field_kind, default = build_journal.record, build_journal.FIELD, build_journal.ENGINE_DEFAULT
    docking, guidance, law, thrust = flight.docking, flight.guidance, flight.law, flight.thrust
    two, made_by = docking.spacecraft_2, "engine.approach.build"
    gains = f"{at}.approach.frequency_hz, {sc_at}.dry_mass_kg"
    for module in (guidance, thrust):
        record(module, "startNs", module.startNs, field_kind, f"{at}.approach.start_s (s to ns)", unit="ns")
        record(module, "logInterval", module.logInterval, field_kind, "sim_settings.record_interval_s", unit="s")
    record(guidance, "mu", guidance.mu, field_kind, "gravity.central_body (its GM)", unit="m^3/s^2")
    record(thrust, "maxForce", thrust.maxForce, field_kind, f"{at}.approach.max_force_n", unit="N")
    for key, getter, unit in (("setK", law.getK, "N/m"), ("setP", law.getP, "N*s/m")):
        record(law, key, [float(v) for v in np.asarray(getter()).ravel()], field_kind, gains, unit=unit)
    record(law, "setMu", law.getMu(), field_kind, "gravity.central_body (its GM)", unit="m^3/s^2")
    for module, key, link in (
            (guidance, "targetInMsg", target_link), (guidance, "ownInMsg", f"{two}.scStateOutMsg"),
            (guidance, "massInMsg", f"{two}.scMassOutMsg"), (law, "deputyNavInMsg", f"{guidance.ModelTag}.navOutMsg"),
            (law, "deputyRefInMsg", f"{guidance.ModelTag}.refOutMsg"),
            (law, "deputyVehicleConfigInMsg", f"{guidance.ModelTag}.configOutMsg"),
            (flight.tracking, "attNavInMsg", f"{nav_tag}.attOutMsg"),
            (flight.tracking, "attRefInMsg", f"{guidance.ModelTag}.attRefOutMsg"),
            (thrust, "ownInMsg", f"{two}.scStateOutMsg"), (thrust, "massInMsg", f"{two}.scMassOutMsg"),
            (thrust, "forceInMsg", f"{law.ModelTag}.forceOutMsg"),
            (thrust, "dockGuidInMsg", f"{flight.tracking.ModelTag}.attGuidOutMsg"),
            (thrust, "ownGuidInMsg", own_guid_link),
            (thrust, "joinedInMsg", f"{docking_tag(docking, 'Control')}.joinedOutMsg")):
        record(module, key, link, field_kind if key in ("targetInMsg", "ownInMsg") else default,
               f"{at}.spacecraft_{'1' if key == 'targetInMsg' else '2'}" if key in ("targetInMsg", "ownInMsg") else made_by)
    for key, output in (("cmdForceInertialInMsg", "forceOutMsg"), ("cmdTorqueInMsg", "torqueOutMsg")):
        record(flight.effector, key, f"{thrust.ModelTag}.{output}", field_kind,
               f"{sc_at}.dry_mass_kg, {at}.approach (the force that moves this mass along the path)")


def connect(flight: Flight, target_msg, control) -> None:
    """Gives the approach the state of what carries port 1 and the state of
    the ports from ``control`` (``engine.docking``)."""
    flight.guidance.targetInMsg.subscribeTo(target_msg)
    flight.thrust.joinedInMsg.subscribeTo(control.joinedOutMsg)
