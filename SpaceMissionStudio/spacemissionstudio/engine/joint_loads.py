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
The loads in the joints of arms and booms (``engine.arms``; decisions MB-34
to MB-36): the force and the torque that each joint carries from the
segments and from a spacecraft on the arm (``engine.docking``).

Basilisk moves the segments and the hub in one set of equations, in which
the loads between them do not appear. They follow from the motion. Over one
dynamics step ``dt`` a segment of the mass ``m`` with the inertia ``I`` got

    m (v' - v - g dt)    and    I' w' - I w

from the joint before it, less what it gave to the next segment and to a
grabbed spacecraft. So the load of a joint is the sum of these over all
segments outward of it, with the lever arms at the middle of the step, less
the load of the port. ``g dt`` is what Basilisk's gravity gave to the
spacecraft: the change of its speed less that of its accumulated
non-gravitational speed, the same for every part, as in Basilisk's
equations.

The loads are those **on the outer part**, in the axes of the segment. The
torque is about the joint of a hinged segment, and about the center of mass
of a sliding one, which has no point for its joint. About the joint's axis
a hinged segment's torque is that of its motor, and along the axis a
sliding one's force is, which the tests compare.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from . import arms, build_journal

#: After every module that the loads read, in the task of the dynamics; the recorders run at -1.
LOADS_PRIORITY = 1


@dataclass
class _State:
    """The parts of a chain at one time, inertial, from the center of mass
    of the spacecraft."""

    now: int  # [ns]
    speed: np.ndarray  # [m/s] of the spacecraft's center of mass
    pushed: np.ndarray  # [m/s] of it, without gravity
    turns: np.ndarray  # each segment's axes, inertial to its own
    centers: np.ndarray  # [m]
    speeds: np.ndarray  # [m/s]
    spins: np.ndarray  # [N*m*s] I w, inertial
    grips: list  # (index of the segment, force [N], torque about its frame's origin [N*m]) on it


def joint_loads(before: _State, after: _State, masses: np.ndarray, points: np.ndarray,
                origins: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(forces [N], torques [N*m])`` of every joint between two states,
    in the axes of its segment at the middle. ``points``: about which each
    torque is, and ``origins``: the origin of each segment's frame, both in
    [m] from its center of mass, in its axes."""
    dt = (after.now - before.now) * 1.0e-9  # [s]
    count = len(masses)
    gravity = (after.speed - before.speed) - (after.pushed - before.pushed)  # [m/s]

    def middle(offsets):
        return np.array([(before.centers[k] + before.turns[k].T @ offsets[k] + after.centers[k]
                          + after.turns[k].T @ offsets[k]) / 2.0 for k in range(count)])

    centers, about, from_origin = middle(np.zeros((count, 3))), middle(points), middle(origins)
    pushes = masses[:, None] * (after.speeds - before.speeds - gravity) / dt  # [N] that each segment got in all
    twists = (after.spins - before.spins) / dt  # [N*m]
    loads = [(from_origin[k], -(first + second) / 2.0, -(about_1 + about_2) / 2.0, k) for
             (k, first, about_1), (_k, second, about_2) in zip(before.grips, after.grips)]
    loads += [(centers[k], pushes[k], twists[k], k) for k in range(count)]
    forces, torques = np.zeros((count, 3)), np.zeros((count, 3))
    for joint in range(count):
        outer = [(place, force, torque) for place, force, torque, k in loads if k >= joint]
        force_n = sum(force for _place, force, _torque in outer)
        torque_n = sum(np.cross(place - about[joint], force) + torque for place, force, torque in outer)
        turn = (before.turns[joint] + after.turns[joint]) / 2.0
        forces[joint], torques[joint] = turn @ force_n, turn @ torque_n
    return forces, torques


class _Loads:
    """``JointLoads`` of ``cpp/step_modules``, for an install without it
    (decision STEP-1): reads the parts of one chain at the ends of the
    dynamics steps that end at a record time, and keeps the loads of its
    joints (:func:`joint_loads`). The first record has those of the first
    step."""

    # What the Basilisk module (:func:`_module_class`) sets.
    logInterval: float  # [s]
    scInMsg: Any
    segmentInMsgs: list
    gripInMsgs: list
    joinedInMsgs: list
    _messaging: Any

    def __init__(self):
        super().__init__()
        self.logInterval = 0.0
        self.scInMsg = self._messaging.SCStatesMsgReader()
        self.segmentInMsgs, self.gripInMsgs, self.joinedInMsgs = [], [], []
        self._masses, self._inertias, self._points, self._origins, self._ports = [], [], [], [], []
        self._times: list = []  # [s]
        self._forces: list = []  # [N]
        self._torques: list = []  # [N*m]
        self._before: _State | None = None
        self._last: int | None = None  # [ns] the tick before

    def addSegment(self, mass, inertia, point, origin):
        self._masses.append(mass)
        self._inertias.append(np.array(inertia))
        self._points.append(point)
        self._origins.append(origin)
        self.segmentInMsgs.append(self._messaging.SCStatesMsgReader())

    def addPort(self, segment):
        self._ports.append(segment)
        self.gripInMsgs.append(self._messaging.ConstDynEffectorMsgReader())
        self.joinedInMsgs.append(self._messaging.DeviceStatusMsgReader())

    def recordTimes(self):
        return self._times

    def forces(self):
        return np.ravel(self._forces)

    def torques(self):
        return np.ravel(self._torques)

    def Reset(self, CurrentSimNanos):
        self._times, self._forces, self._torques = [], [], []
        self._before, self._last = None, None

    def _grip(self, port, joined, turn) -> tuple[np.ndarray, np.ndarray]:
        """The load of a port on its segment, inertial, nothing while it is open."""
        if not joined().deviceStatus:
            return np.zeros(3), np.zeros(3)
        load = port()
        return -np.array(load.Fc_N), turn.T @ np.array(load.L1_B1)  # Fc_N is the force on the other spacecraft

    def _read(self, now: int) -> _State:
        import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
        from Basilisk.utilities import RigidBodyKinematics

        body, parts = self.scInMsg(), [message() for message in self.segmentInMsgs]
        turns = np.array([RigidBodyKinematics.MRP2C(part.sigma_BN) for part in parts])
        return _State(
            now, np.array(body.v_CN_N), np.array(body.TotalAccumDV_CN_N), turns,
            np.array([np.array(part.r_BN_N) - np.array(body.r_CN_N) for part in parts]),
            np.array([part.v_BN_N for part in parts]),
            np.array([turn.T @ (inertia @ np.array(part.omega_BN_B))
                      for turn, inertia, part in zip(turns, self._inertias, parts)]),
            [(segment, *self._grip(port, joined, turns[segment]))
             for segment, port, joined in zip(self._ports, self.gripInMsgs, self.joinedInMsgs)])

    def UpdateState(self, CurrentSimNanos):
        step = CurrentSimNanos - self._last if self._last is not None else 0  # [ns]
        self._last = CurrentSimNanos
        if self._before is not None and (not self._times or CurrentSimNanos >= self._due()):
            state = self._read(CurrentSimNanos)
            forces, torques = joint_loads(self._before, state, np.array(self._masses), np.array(self._points),
                                          np.array(self._origins))
            if not self._times:
                self._keep(self._before.now, forces, torques)
            if CurrentSimNanos >= self._due():
                self._keep(CurrentSimNanos, forces, torques)
            self._before = state
        if not self._times or CurrentSimNanos + step >= self._due():  # the next step ends at a record time
            if self._before is None or self._before.now != CurrentSimNanos:
                self._before = self._read(CurrentSimNanos)

    def _due(self) -> float:
        """[ns] The next record, by the last one."""
        return (self._times[-1] + self.logInterval - 1.0e-6) * 1.0e9

    def _keep(self, now: int, forces: np.ndarray, torques: np.ndarray) -> None:
        self._times.append(now * 1.0e-9)
        self._forces.append(forces)
        self._torques.append(torques)


def _module_class():
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging, sysModel

    from . import step_modules

    in_python = type("JointLoads", (_Loads, sysModel.SysModel), {"_messaging": messaging})
    module: Any = step_modules.base("JointLoads", in_python)

    class JointLoadsModule(module):
        """The loads in the joints of one chain, at the record times."""

        grippers: list = []  # the segment that has each port

        def __init__(self, name: str, segments: list, grippers: list, record_interval_s: float | None):
            super().__init__()
            self.ModelTag = name
            self.logInterval, self.grippers = float(record_interval_s or 0.0), list(grippers)
            for segment in segments:
                center = np.asarray(segment.center_of_mass_b_m, dtype=float)
                hinged = arms.is_hinged(segment)
                origin = (np.asarray(segment.joint_position_b_m, dtype=float) if hinged else np.zeros(3)) - center
                self.addSegment(float(segment.mass_kg),
                                np.asarray(segment.inertia_kg_m2, dtype=float).reshape(3, 3).tolist(),
                                origin.tolist() if hinged else [0.0, 0.0, 0.0], origin.tolist())
            for segment in grippers:
                self.addPort(int(segment))

    return JointLoadsModule


_CLASS = None


def loads_tag(spacecraft: str, segments: list) -> str:
    return arms.effector_tag(spacecraft, segments) + "_loads"


def build_loads(scSim, task_name: str, tag: str, chain, sc_object, grippers: list, record_interval_s: float | None):
    """The module of ``chain`` (``engine.arms.Chain``) on ``sc_object``, in
    the task. ``grippers``: for each docking with its port on the chain,
    the segment that has it (its place in the chain); :func:`hold` links
    the port."""
    global _CLASS
    if _CLASS is None:
        _CLASS = _module_class()
    module = _CLASS(loads_tag(tag, chain.segments), chain.segments, grippers, record_interval_s)
    module.scInMsg.subscribeTo(sc_object.scStateOutMsg)
    for index in range(len(chain.segments)):
        module.segmentInMsgs[index].subscribeTo(getattr(chain.effector, chain.names["config"])[index])
    scSim.AddModelToTask(task_name, module, LOADS_PRIORITY)
    return module


def hold(module, number: int, joint) -> None:
    """Gives ``module`` the port of its docking ``number``, the built
    ``joint`` (``engine.docking.Joint``)."""
    module.gripInMsgs[number].subscribeTo(joint.port.constraintElements)
    module.joinedInMsgs[number].subscribeTo(joint.control.joinedOutMsg)


def dockings_on(dockings, spacecraft: str, segments: list) -> list[tuple[int, int]]:
    """``(docking, segment)`` for each docking with its port on the chain
    ``segments`` of ``spacecraft``, by their places in both lists."""
    names = [segment.name for segment in segments]
    return [(k, names.index(docking.port_1_segment)) for k, docking in enumerate(dockings or [])
            if docking.spacecraft_1 == spacecraft and docking.port_1_segment in names]


def journal(module, chain, spacecraft: str, at: str) -> None:
    """Record in the build journal what :func:`build_loads` set; ``at``:
    the place of the chain's list in the scenario."""
    record, default = build_journal.record, build_journal.ENGINE_DEFAULT
    record(module, "logInterval", module.logInterval, build_journal.FIELD, "sim_settings.record_interval_s", unit="s")
    record(module, "grippers", module.grippers, build_journal.FIELD, f"{at}, dockings (those with their port on one of the segments)")
    record(module, "scInMsg", f"{spacecraft}.scStateOutMsg", default, "engine.joint_loads: the motion without gravity")
    for index in range(len(module.segmentInMsgs)):
        record(module, f"segmentInMsgs[{index}]", f"{chain.effector.ModelTag}.{chain.names['config']}[{index}]", default,
               "engine.joint_loads: the segment's own state")


def journal_hold(module, number: int, joint, at: str) -> None:
    """The same for :func:`hold`; ``at``: the docking's place in the scenario."""
    record, field_kind = build_journal.record, build_journal.FIELD
    record(module, f"gripInMsgs[{number}]", f"{joint.port.ModelTag}.constraintElements", field_kind, f"{at}.port_1_segment")
    record(module, f"joinedInMsgs[{number}]", f"{joint.control.ModelTag}.joinedOutMsg", field_kind, f"{at}.port_1_segment")


def series(module, name: str, chain) -> list:
    """The load of every joint of ``chain`` on the spacecraft ``name``."""
    from .results import TimeSeries

    t = np.asarray(module.recordTimes(), dtype=float)
    out = []
    for leaf, log, unit in (("joint_force", module.forces(), "N"), ("joint_torque", module.torques(), "N*m")):
        values = np.asarray(log, dtype=float).reshape(len(t), len(chain.segments), 3)
        out += [TimeSeries(f"{name}.{chain.kind}.{segment.name}.{leaf}", t, ("x", "y", "z"), values[:, index], units=unit)
                for index, segment in enumerate(chain.segments)]
    return out
