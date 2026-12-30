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
r"""The attitude timeline (``fsw_mode: "attitudeTimeline"``; decisions
AT-1 to AT-8): a reference attitude from two body axes and two targets,
switched by time and by events.

Each entry of ``SpacecraftConfig.attitude_timeline`` points a primary body
axis :math:`\hat p_B` exactly at a primary target :math:`\hat p_N` and turns
the spacecraft about it so that a secondary body axis :math:`\hat s_B` comes
as close as it can to a secondary target :math:`\hat s_N`. With the triads

.. math::

    \hat t_1 = \hat p_B,\quad \hat t_2 = \frac{\hat p_B \times \hat s_B}{|\hat p_B \times \hat s_B|},
    \quad \hat t_3 = \hat t_1 \times \hat t_2

and :math:`\hat u_{1,2,3}` the same from :math:`\hat p_N, \hat s_N`, the
reference frame R (the body frame when the reference is met) is
:math:`[RN] = [\hat t_1\ \hat t_2\ \hat t_3][\hat u_1\ \hat u_2\ \hat u_3]^T`
(the TRIAD construction; Shuster and Oh, 1981; Markley and Crassidis,
2014, section 5.2).

:class:`AttitudeTimelineReference` is the app's own Python ``SysModel``. It
writes Basilisk's ``AttRefMsg`` (``sigma_RN``, ``omega_RN_N``; ``domega_RN_N``
is zero), which ``attTrackingError`` and ``mrpFeedback`` follow as they do
``hillPoint``'s. It sets the reference, not the attitude: the controller
and the actuators slew. Basilisk is used through its public API only.

**The reference rate** is a central difference of :math:`[RN]` over
:data:`RATE_STEP_S` either side of now, with each position moved along its
velocity (and the spacecraft's velocity along its two-body acceleration),
so it has no lag of one step (decision AT-5).

**Events** (decision AT-3) are edges seen from one step to the next: the
spacecraft enters or leaves the eclipse (sunlight below 1, the rule of
``engine.events``), a pass over a station starts or ends (the station's
geodetic access, ``engine.geodetic_access``), the radial velocity turns
positive (periapsis) or negative (apoapsis). An entry with start
``"time"`` starts once, at its time. The entry that started last is in
force; when several start in one step, the last in the list wins.

**Parallel targets.** When the two targets are within
:data:`PARALLEL_LIMIT_RAD` of each other, the secondary direction of the
step before is kept (or, at the first step, any direction perpendicular to
the primary target), and the step is counted as degenerate (series
``<sc>.attitude_timeline.degenerate``).

The module runs in the dynamics task before ``attTrackingError``. It reads
the access messages, which are built after the spacecraft, from the step
before: a pass event comes at most one dynamics step late (decision AT-6).
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel
from Basilisk.utilities import RigidBodyKinematics as rbk
from Basilisk.utilities import macros

from . import native_modules
from .orbit_maintenance import LogThinner

RATE_STEP_S = 0.5  # [s] half the span of the central difference of the reference
PARALLEL_LIMIT_RAD = 1.0e-6  # [rad] two targets closer than this do not fix the secondary direction
ECLIPSE_SUNLIGHT_BELOW = 1.0  # [-] engine.events' rule: the spacecraft is in eclipse below full sunlight


def unit(vector) -> np.ndarray:
    """``vector`` normalised (a copy)."""
    x, y, z = (float(c) for c in vector)
    norm = math.sqrt(x * x + y * y + z * z)
    return np.array((x / norm, y / norm, z / norm))


def cross(a, b) -> np.ndarray:
    """``a x b`` of two 3-vectors (``np.cross`` costs ten times as much on
    one pair, and the module takes dozens of them each step)."""
    a1, a2, a3 = (float(c) for c in a)
    b1, b2, b3 = (float(c) for c in b)
    return np.array((a2 * b3 - a3 * b2, a3 * b1 - a1 * b3, a1 * b2 - a2 * b1))


def norm(vector) -> float:
    """The length of a 3-vector."""
    x, y, z = (float(c) for c in vector)
    return math.sqrt(x * x + y * y + z * z)


def triad_dcm(primary_b, secondary_b, primary_n, secondary_n) -> np.ndarray:
    """``[RN]``: the frame in which ``primary_b`` lies along ``primary_n`` and
    ``secondary_b`` is as close as it can be to ``secondary_n`` (all unit
    vectors; the two of each pair not parallel)."""
    t1 = unit(primary_b)
    t2 = unit(cross(primary_b, secondary_b))
    t3 = cross(t1, t2)
    u1 = unit(primary_n)
    u2 = unit(cross(primary_n, secondary_n))
    u3 = cross(u1, u2)
    return np.column_stack((t1, t2, t3)) @ np.column_stack((u1, u2, u3)).T


def rate_from_dcms(dcm_before: np.ndarray, dcm_after: np.ndarray, span_s: float) -> np.ndarray:
    """[rad/s] ``omega_RN`` in N from ``[RN]`` at two times ``span_s`` [s]
    apart (the rotation between them, divided by the span)."""
    relative = dcm_after @ dcm_before.T  # [R_after R_before]
    prv = np.asarray(rbk.C2PRV(relative), dtype=float)  # [rad] principal rotation, in R_before
    middle = dcm_before  # the rate is expressed in N through the earlier frame; the error is O(span^2)
    return middle.T @ prv / span_s


class _State:
    """Positions [m] and velocities [m/s] in N at one instant, for one step."""

    def __init__(self, r_sc, v_sc, r_central, v_central):
        self.r_sc = np.asarray(r_sc, dtype=float)
        self.v_sc = np.asarray(v_sc, dtype=float)
        self.r_central = np.asarray(r_central, dtype=float)
        self.v_central = np.asarray(v_central, dtype=float)


class AttitudeTimelineReference(sysModel.SysModel):
    """See the module docstring. Build it with :func:`build`."""

    def __init__(self, name: str, entries: list, mu: float):
        super().__init__()
        self.ModelTag = name
        self.entries = list(entries)  # schema.scenario.AttitudeEntryConfig, in the scenario's order
        self.mu = float(mu)  # [m^3/s^2] of the central body: the spacecraft's acceleration over the rate span

        self.transInMsg = messaging.NavTransMsgReader()  # the spacecraft's navigated position and velocity
        self.attInMsg = messaging.NavAttMsgReader()  # its navigated attitude: the pointing errors only
        self.centralInMsg = messaging.SpicePlanetStateMsgReader()  # the central body, if linked
        self.sunInMsg = messaging.SpicePlanetStateMsgReader()  # the Sun, if a target or event needs it
        self.eclipseInMsg = messaging.EclipseMsgReader()  # the spacecraft's sunlight, for eclipse events
        self.bodyInMsgs: dict[str, Any] = {}  # SPICE body name -> SpicePlanetStateMsgReader
        self.spacecraftInMsgs: dict[str, Any] = {}  # other spacecraft -> SCStatesMsgReader
        self.accessInMsgs: dict[str, Any] = {}  # station -> AccessMsgReader (pass events)
        self.stations: dict[str, np.ndarray] = {}  # station -> [m] position in the central body's frame
        self.attRefOutMsg = messaging.AttRefMsg()

        self.active = -1  # index of the entry in force
        self._started_times: set[int] = set()  # the 'time' entries that have started
        self._previous: dict[str, bool] = {}  # event key -> its state at the step before
        self._previous_radial: float | None = None  # [m^2/s] r.v at the step before
        self._last_secondary_n: np.ndarray | None = None

        self.logThinner = LogThinner()
        self.tLog: list = []
        self.entryLog: list = []  # index of the entry in force
        self.primaryErrorDegLog: list = []  # [deg] primary body axis to its target
        self.secondaryErrorDegLog: list = []  # [deg] secondary body axis to the plane of its target
        self.degenerateLog: list = []  # 1 when the targets were parallel at that step

    limits = RATE_STEP_S, PARALLEL_LIMIT_RAD, ECLIPSE_SUNLIGHT_BELOW

    def named(self) -> dict[str, list[str]]:
        """The names of the targets of each kind that has names."""
        return {kind: named_targets(self.entries, kind) for kind in ("body", "spacecraft", "ground_station")}

    def passes(self) -> list[str]:
        """The stations whose passes start an entry."""
        return pass_stations(self.entries)

    # -- inputs ----------------------------------------------------------
    def _planet(self, reader):
        payload = reader()
        return (np.asarray(payload.PositionVector, dtype=float), np.asarray(payload.VelocityVector, dtype=float),
                np.asarray(payload.J20002Pfix, dtype=float), np.asarray(payload.J20002Pfix_dot, dtype=float))

    def _state(self) -> _State:
        trans = self.transInMsg()
        if self.centralInMsg.isLinked():
            r_c, v_c, _dcm, _dcm_dot = self._planet(self.centralInMsg)
        else:
            r_c, v_c = np.zeros(3), np.zeros(3)
        return _State(trans.r_BN_N, trans.v_BN_N, r_c, v_c)

    def _target_position(self, target, dt: float, state: _State):
        """[m] position in N of a target that is a point, ``dt`` [s] from now, or None."""
        kind = target.kind
        if kind == "sun":
            r, v, _c, _cd = self._planet(self.sunInMsg)
            return r + v * dt
        if kind == "body":
            r, v, _c, _cd = self._planet(self.bodyInMsgs[target.name])
            return r + v * dt
        if kind == "spacecraft":
            payload = self.spacecraftInMsgs[target.name]()
            return np.asarray(payload.r_BN_N, dtype=float) + np.asarray(payload.v_BN_N, dtype=float) * dt
        if kind == "ground_station":
            r_lp_p = self.stations[target.name]
            if self.centralInMsg.isLinked():
                r_c, v_c, dcm, dcm_dot = self._planet(self.centralInMsg)
                return r_c + v_c * dt + (dcm + dcm_dot * dt).T @ r_lp_p
            return r_lp_p.copy()  # unreachable: build() links the central body whenever a station is a target
        if kind == "nadir":
            return state.r_central + state.v_central * dt
        return None

    def _direction(self, target, dt: float, state: _State) -> np.ndarray:
        """Unit direction in N of ``target`` from the spacecraft, ``dt`` [s] from now."""
        r_rel0 = state.r_sc - state.r_central
        v_rel0 = state.v_sc - state.v_central
        accel = -self.mu * r_rel0 / norm(r_rel0) ** 3  # [m/s^2] two-body, over the short span only
        r_sc = state.r_sc + state.v_sc * dt + 0.5 * accel * dt * dt
        if target.kind == "velocity":
            return unit(v_rel0 + accel * dt)
        if target.kind == "orbit_normal":
            return unit(cross(r_rel0 + v_rel0 * dt, v_rel0 + accel * dt))
        if target.kind == "inertial":
            return unit(target.vector_n)
        return unit(self._target_position(target, dt, state) - r_sc)

    def _dcm(self, entry, dt: float, state: _State, degenerate: list) -> np.ndarray:
        primary_n = self._direction(entry.primary_target, dt, state)
        secondary_n = self._direction(entry.secondary_target, dt, state)
        if norm(cross(primary_n, secondary_n)) < PARALLEL_LIMIT_RAD:
            degenerate.append(True)
            last = self._last_secondary_n
            if last is None or norm(cross(primary_n, last)) < PARALLEL_LIMIT_RAD:
                helper = np.eye(3)[int(np.argmin(np.abs(primary_n)))]
                secondary_n = unit(cross(primary_n, helper))
            else:
                secondary_n = last
        elif dt == 0.0:
            self._last_secondary_n = secondary_n
        return triad_dcm(np.asarray(entry.primary_axis_b, dtype=float), np.asarray(entry.secondary_axis_b, dtype=float),
                         primary_n, secondary_n)

    # -- events ----------------------------------------------------------
    def _edges(self, t: float, state: _State) -> dict[str, bool]:
        """Which events happen at this step (``{key: True}``)."""
        happened: dict[str, bool] = {}
        if self.eclipseInMsg.isLinked():
            shaded = float(self.eclipseInMsg().shadowFactor) < ECLIPSE_SUNLIGHT_BELOW
            before = self._previous.get("eclipse")
            if before is not None and shaded != before:
                happened["eclipse_entry" if shaded else "eclipse_exit"] = True
            self._previous["eclipse"] = shaded
        for station, reader in self.accessInMsgs.items():
            if not reader.isWritten():
                continue
            visible = bool(reader().hasAccess)
            key = f"pass:{station}"
            before = self._previous.get(key)
            if before is not None and visible != before:
                happened[f"pass_start:{station}" if visible else f"pass_end:{station}"] = True
            self._previous[key] = visible
        radial = float(np.dot(state.r_sc - state.r_central, state.v_sc - state.v_central))  # [m^2/s]
        if self._previous_radial is not None:
            if self._previous_radial < 0.0 <= radial:
                happened["periapsis"] = True
            elif self._previous_radial > 0.0 >= radial:
                happened["apoapsis"] = True
        self._previous_radial = radial
        return happened

    def _update_active(self, t: float, state: _State) -> None:
        happened = self._edges(t, state)
        for index, entry in enumerate(self.entries):
            if entry.start == "time":
                if index not in self._started_times and t >= float(entry.time_s) - 1.0e-9:
                    self._started_times.add(index)
                    self.active = index
            elif entry.start in ("pass_start", "pass_end"):
                if happened.get(f"{entry.start}:{entry.ground_station}"):
                    self.active = index
            elif happened.get(entry.start):
                self.active = index

    # -- Basilisk --------------------------------------------------------
    def Reset(self, CurrentSimNanos):
        self.active = -1
        self._started_times.clear()
        self._previous.clear()
        self._previous_radial = None
        self._last_secondary_n = None

    def UpdateState(self, CurrentSimNanos):
        t = CurrentSimNanos * macros.NANO2SEC  # [s]
        state = self._state()
        self._update_active(t, state)
        payload = messaging.AttRefMsgPayload()
        degenerate: list = []
        dcm_now = None
        if self.active >= 0:
            entry = self.entries[self.active]
            dcm_now = self._dcm(entry, 0.0, state, degenerate)
            dcm_before = self._dcm(entry, -RATE_STEP_S, state, [])
            dcm_after = self._dcm(entry, RATE_STEP_S, state, [])
            omega = rate_from_dcms(dcm_before, dcm_after, 2.0 * RATE_STEP_S)
            payload.sigma_RN = list(rbk.C2MRP(dcm_now))
            payload.omega_RN_N = list(omega)
            payload.domega_RN_N = [0.0, 0.0, 0.0]
        self.attRefOutMsg.write(payload, CurrentSimNanos, self.moduleID)
        if self.logThinner.due(t):
            self._log(t, degenerate, dcm_now)

    def _log(self, t: float, degenerate: list, dcm_rn) -> None:
        """Records the entry in force and how far each of its body axes is
        from where the reference puts it (the primary: on its target; the
        secondary: in the plane of the two targets, on the secondary
        target's side). Degenerate steps have no secondary error."""
        primary_deg, secondary_deg = math.nan, math.nan
        if dcm_rn is not None and self.attInMsg.isLinked() and self.attInMsg.isWritten():
            entry = self.entries[self.active]
            dcm_bn = np.asarray(rbk.MRP2C(list(self.attInMsg().sigma_BN)), dtype=float)
            primary_deg = _angle_deg(dcm_bn.T @ unit(entry.primary_axis_b), dcm_rn.T @ unit(entry.primary_axis_b))
            if not degenerate:
                secondary_deg = _angle_deg(dcm_bn.T @ unit(entry.secondary_axis_b),
                                           dcm_rn.T @ unit(entry.secondary_axis_b))
        self.tLog.append(t)
        self.entryLog.append(self.active)
        self.primaryErrorDegLog.append(primary_deg)
        self.secondaryErrorDegLog.append(secondary_deg)
        self.degenerateLog.append(1 if degenerate else 0)


def _angle_deg(a, b) -> float:
    """[deg] the angle between two unit vectors."""
    return math.degrees(math.acos(min(1.0, max(-1.0, float(a @ b)))))


def result_series(module: AttitudeTimelineReference, name: str) -> list:
    """The timeline's recorded series (``<sc>.attitude_timeline.*``): the
    entry in force (1 is the first entry of the list, 0 none yet), the
    pointing errors of its two axes [deg] and the degenerate steps (1 when
    the two targets were parallel)."""
    from .results import TimeSeries

    t = np.asarray(module.tLog, dtype=float)
    if not len(t):
        return []
    return [TimeSeries(f"{name}.attitude_timeline.entry", t, ("entry",),
                       (np.asarray(module.entryLog, dtype=float) + 1.0)[:, None], "-"),
            TimeSeries(f"{name}.attitude_timeline.primary_error_deg", t, ("primary_error",),
                       np.asarray(module.primaryErrorDegLog, dtype=float)[:, None], "deg"),
            TimeSeries(f"{name}.attitude_timeline.secondary_error_deg", t, ("secondary_error",),
                       np.asarray(module.secondaryErrorDegLog, dtype=float)[:, None], "deg"),
            TimeSeries(f"{name}.attitude_timeline.degenerate", t, ("degenerate",),
                       np.asarray(module.degenerateLog, dtype=float)[:, None], "-")]


def needs_sun(entries: list) -> bool:
    """True when a target or a start of ``entries`` needs the Sun's ephemeris."""
    return any(e.primary_target.kind == "sun" or e.secondary_target.kind == "sun" or e.start in (
        "eclipse_entry", "eclipse_exit") for e in entries)


def named_targets(entries: list, kind: str) -> list[str]:
    """The names of the ``kind`` targets of ``entries``, each once, in order."""
    names: list[str] = []
    for entry in entries:
        for target in (entry.primary_target, entry.secondary_target):
            if target.kind == kind and target.name not in names:
                names.append(target.name)
    return names


def pass_stations(entries: list) -> list[str]:
    """The stations whose passes start an entry of ``entries``, each once."""
    names: list[str] = []
    for entry in entries:
        if entry.start in ("pass_start", "pass_end") and entry.ground_station not in names:
            names.append(entry.ground_station)
    return names


def build(scSim, task_name: str, tag: str, entries: list, nav, mu: float, central_state_msg=None,
          sun_state_msg=None, eclipse_msg=None, body_state_msgs: dict | None = None,
          station_positions: dict | None = None) -> AttitudeTimelineReference:
    """Builds the reference of ``entries`` for spacecraft ``tag`` and adds it
    to ``task_name``. The spacecraft targets and the pass events are linked
    later, by :func:`link_spacecraft` and :func:`link_access`, when every
    spacecraft and access message exists."""
    body_state_msgs = body_state_msgs or {}
    station_positions = station_positions or {}
    module = native_modules.of(AttitudeTimelineReference)(f"{tag}_attitudeTimeline", entries, mu)
    module.transInMsg.subscribeTo(nav.transOutMsg)
    module.attInMsg.subscribeTo(nav.attOutMsg)
    if central_state_msg is not None:
        module.centralInMsg.subscribeTo(central_state_msg)
    if sun_state_msg is not None and needs_sun(entries):
        module.sunInMsg.subscribeTo(sun_state_msg)
    if eclipse_msg is not None and any(e.start in ("eclipse_entry", "eclipse_exit") for e in entries):
        module.eclipseInMsg.subscribeTo(eclipse_msg)
    for name in named_targets(entries, "body"):
        reader = messaging.SpicePlanetStateMsgReader()
        reader.subscribeTo(body_state_msgs[name])
        module.bodyInMsgs[name] = reader
    for name in named_targets(entries, "ground_station"):
        module.stations[name] = np.asarray(station_positions[name], dtype=float)
    scSim.AddModelToTask(task_name, module)
    return module


def link_spacecraft(module: AttitudeTimelineReference, state_msgs: dict) -> None:
    """Subscribes ``module``'s spacecraft targets to ``state_msgs``
    (``{spacecraft name: scStateOutMsg}``)."""
    for name in named_targets(module.entries, "spacecraft"):
        reader = messaging.SCStatesMsgReader()
        reader.subscribeTo(state_msgs[name])
        module.spacecraftInMsgs[name] = reader


def link_access(module: AttitudeTimelineReference, access_msgs: dict, spacecraft: str) -> None:
    """Subscribes ``module``'s pass events to the stations' access of
    ``spacecraft`` (``access_msgs``: ``{(station, spacecraft): AccessMsg}``)."""
    for station in pass_stations(module.entries):
        reader = messaging.AccessMsgReader()
        reader.subscribeTo(access_msgs[(station, spacecraft)])
        module.accessInMsgs[station] = reader
