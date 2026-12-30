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
"""Flies the finite burns of the Mission Sequence in the simulation
(decisions FB-1 to FB-8): :class:`FiniteBurnController`, a Python model
beside the spacecraft, sets the force of Basilisk's ``extForceTorque`` on
the hub at each dynamics step. A run builds it only for a spacecraft that
the sequence gives a finite burn (``schema.command.finite_burn_spacecraft``), so
every other run stays as it was.

**The force of a step** is the one that gives the step exactly the delta-V
of the rocket equation: the hub keeps the mass of the step's start for the
whole step (as with the other controllers here), and the thrust is scaled
by ``m0 / m_mean`` for it. The last step holds only what is left of the
burn, so the delta-V and the propellant of a burn do not depend on the
step. The propellant leaves ``hub.mHub`` when the step has been flown.

``engine.mission_engine`` starts a burn (:meth:`FiniteBurnController.start`)
and runs the simulation to its end; the controller then stops by itself.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import sysModel
from Basilisk.simulation import extForceTorque
from Basilisk.utilities import macros

from . import build_journal, finite_burn, native_orbit_control
from .mid_step import kepler_shift
from .orbit_maintenance import LogThinner, _rtn_basis, _vnb_basis

#: What is left of a burn below this is nothing: rounding of the clock.
_DONE_M_S = 1.0e-12  # [m/s]


def frame_direction(frame: str, components, r_m, v_m_s) -> np.ndarray:
    """``components`` along the axes of ``frame`` ("inertial", "vnb", "rtn") at a state, in inertial axes."""
    if frame == "inertial":
        return np.asarray(components, dtype=float)
    axes = _vnb_basis(r_m, v_m_s) if frame == "vnb" else _rtn_basis(r_m, v_m_s)
    return sum(float(part) * axis for part, axis in zip(components, axes))


class FiniteBurnController(sysModel.SysModel):
    """The finite burns of one spacecraft: idle until :meth:`start`."""

    def __init__(self, name: str, mu_m3_s2: float):
        super().__init__()
        self.ModelTag = name
        self.mu = mu_m3_s2  # [m^3/s^2]
        self.scObject: Any = None  # the spacecraft, whose hub loses the propellant
        self.extForceEffector: Any = None  # its own extForceTorque
        self.logThinner = LogThinner()  # see sim_settings.record_interval_s
        self._left_m_s = 0.0  # [m/s] delta-V still to give
        self._thrust_n = self._isp_s = 0.0  # [N], [s]
        self._components, self._frame = np.zeros(3), "inertial"  # the direction, a unit vector in the frame
        self._loss_m_s: float | None = None  # [m/s] of the burn under way, added when it ends
        self._step_s = 0.0  # [s] the dynamics step
        self._step_start_s: float | None = None  # [s] when the force now set began
        self._step = (0.0, 0.0)  # delta-V [m/s] and propellant [kg] of the step being flown
        self._booked_kg = 0.0  # [kg] taken from the hub since the spacecraft's last step
        self._was_burning = False
        self.delta_v_m_s = self.propellant_used_kg = self.gravity_loss_m_s = 0.0  # of all burns so far
        self.tLog: list = []
        self.burnOnLog: list = []
        self.thrustLog: list = []
        self.deltaVLog: list = []
        self.propellantUsedLog: list = []
        self.gravityLossLog: list = []

    @property
    def burning(self) -> bool:
        return self._step_start_s is not None

    def state(self) -> tuple[np.ndarray, np.ndarray]:
        """Position [m] and velocity [m/s] from the integrator, inertial."""
        manager, hub = self.scObject.dynManager, self.scObject.hub
        return (np.array(manager.getStateObject(hub.nameOfHubPosition).getState(), dtype=float).reshape(3),
                np.array(manager.getStateObject(hub.nameOfHubVelocity).getState(), dtype=float).reshape(3))

    def mass_kg(self) -> float:
        """The whole spacecraft's mass [kg], now: Basilisk's total of the hub
        and its state effectors at the last step, less the propellant booked
        since; the hub's alone before the run's first step."""
        total = float(self.scObject.scMassOutMsg.read().massSC)
        return total - self._booked_kg if total > 0.0 else float(self.scObject.hub.mHub)

    def start(self, t_s: float, delta_v: float, frame: str, direction, thrust_n: float, isp_s: float, step_s: float,
              loss_m_s: float | None) -> None:
        """Ignition at ``t_s`` [s], now: ``delta_v`` [m/s] along the unit
        vector ``direction`` of ``frame`` ("inertial": held; "vnb", "rtn":
        it turns with the orbit), with dynamics steps of ``step_s`` [s]."""
        self._left_m_s, self._frame, self._components = float(delta_v), frame, np.asarray(direction, dtype=float)
        self._thrust_n, self._isp_s, self._step_s, self._loss_m_s = float(thrust_n), float(isp_s), step_s, loss_m_s
        if not self.tLog or self.tLog[-1] < t_s:
            self._log(t_s, burn_on=0.0)
        self._set_step(t_s)

    def _set_step(self, t_s: float) -> None:
        """The force of the step from ``t_s`` [s]."""
        mass = self.mass_kg()
        whole = finite_burn.delta_v_m_s(self._step_s, mass, self._thrust_n, self._isp_s)  # [m/s]
        step_dv = min(self._left_m_s, whole)
        self._step = (step_dv, finite_burn.propellant_kg(step_dv, mass, self._isp_s))
        self._step_start_s = t_s
        r_m, v_m_s = kepler_shift(*self.state(), self.mu, 0.5 * self._step_s)  # the frame at the middle of the step
        pointing = frame_direction(self._frame, self._components, r_m, v_m_s)
        self.extForceEffector.extForce_N = (mass * step_dv / self._step_s * pointing).tolist()

    def _flown(self, t_s: float) -> None:
        """Books the step just flown."""
        step_dv, propellant = self._step
        self.delta_v_m_s += step_dv
        self.propellant_used_kg += propellant
        self.scObject.hub.mHub -= propellant
        # A spacecraft of the hub alone keeps the mass of its last step for the next one, so take it over now.
        self.scObject.updateSCMassProps(t_s)
        self._booked_kg = propellant
        self._left_m_s -= step_dv

    def _stop(self) -> None:
        self._step_start_s, self._left_m_s = None, 0.0
        self.extForceEffector.extForce_N = [0.0, 0.0, 0.0]
        self.gravity_loss_m_s += self._loss_m_s or 0.0

    def Reset(self, CurrentSimNanos):
        self._step_start_s, self._left_m_s = None, 0.0
        if self.extForceEffector is not None:
            self.extForceEffector.extForce_N = [0.0, 0.0, 0.0]

    def UpdateState(self, CurrentSimNanos):
        t_s = CurrentSimNanos * macros.NANO2SEC  # [s]
        self._booked_kg = 0.0
        if not self.burning:
            due = self.logThinner.due(t_s)
            if due or self._was_burning:
                self._log(t_s, burn_on=0.0)
            self._was_burning = False
            return
        if t_s <= self._step_start_s:  # the run's first tick: nothing flown yet
            return
        flown_n = self._thrust_n
        self._flown(t_s)
        if self._left_m_s > _DONE_M_S:
            self._set_step(t_s)
        else:
            self._stop()
        self._was_burning = True
        self._log(t_s, burn_on=1.0, thrust_n=flown_n)

    def _log(self, t_s: float, burn_on: float, thrust_n: float = 0.0) -> None:
        self.tLog.append(t_s)
        self.burnOnLog.append(burn_on)
        self.thrustLog.append(thrust_n)
        self.deltaVLog.append(self.delta_v_m_s)
        self.propellantUsedLog.append(self.propellant_used_kg)
        self.gravityLossLog.append(self.gravity_loss_m_s)


def build(scSim, task_name: str, tag: str, sc_object, mu_m3_s2: float, sc_index: int = 0) -> FiniteBurnController:
    """The controller of the spacecraft ``tag`` and its own
    ``extForceTorque``, on ``task_name``. ``sc_index`` is for the build
    journal only."""
    thruster = extForceTorque.ExtForceTorque()
    thruster.ModelTag = f"{tag}FiniteBurnThruster"
    sc_object.addDynamicEffector(thruster)
    scSim.AddModelToTask(task_name, thruster, native_orbit_control.ORBIT_FORCE_PRIORITY)
    controller = native_orbit_control.orbit_controller(FiniteBurnController)(f"{tag}FiniteBurn", mu_m3_s2)
    controller.extForceEffector = thruster
    controller.scObject = sc_object
    if build_journal.enabled():
        build_journal.record(controller, "mu", mu_m3_s2, build_journal.FIELD,
                             "gravity.central_body (the gravity body's mu)", "m^3/s^2")
        build_journal.record(controller, "extForceEffector", thruster.ModelTag, build_journal.ENGINE_DEFAULT,
                             f"spacecraft[{sc_index}]: the finite burns of the mission_sequence (maneuver.burn)")
    scSim.AddModelToTask(task_name, controller)
    return controller


def steps_of(burn_time_s: float, step_s: float) -> int:
    """The dynamics steps a burn takes: the last one may be part of a step."""
    return max(1, math.ceil(burn_time_s / step_s - 1.0e-9))
