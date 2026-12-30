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
B-dot detumble with the magnetic torque rods, then the spacecraft's own
attitude control (``SpacecraftConfig.detumble``; second-pass 42 review
I42-32, decisions BD-1 to BD-8). The idea comes from NASA's 42 simulator
(NOSA 1.3); the law and its gain are published ones, and no 42 code is used.

**The law.** The rods are given the dipole

    m = -(k / |B|^2) dB/dt

``B`` [T] is the field the spacecraft's magnetometer measures in the body
frame, and ``dB/dt`` its change since the last step of the flight
software, divided by the step. A spacecraft that turns sees the field
turn, and the torque ``m x B`` takes out the part of the rate across the
field (Stickler and Alfriend, J. Spacecr. Rockets 13(5), 1976). Each step the body dipole is spread
over the rods by least squares, and scaled down as a whole when one rod
would pass its largest dipole, so its direction stays.

**The gain** ``k`` [N*m*s] is the scenario's ``gain_n_m_s``, or

    k = 2 n (1 + sin xi) J_min

(Avanzini and Giulietti, "Magnetic detumbling of a rigid spacecraft",
J. Guid. Control Dyn. 35(4), 2012, pp. 1326-1334). ``n`` is the orbit's mean motion,
``xi`` its inclination to the geomagnetic equator and ``J_min`` the
smallest principal inertia. The app takes ``xi`` as the orbit's
inclination to the body's equator: the tilt of the dipole is left out.

**Discrete steps.** The law turns unstable when ``k dt / J_min`` reaches 2
or when the body turns more than half a turn in one step, ``dt`` at least
``pi / |omega|`` (Yadav and Goyal, "Investigation of Instabilities in
Detumbling Algorithms", IEEE Aerospace Conference 2020, arXiv:2009.14292).
:func:`step_notes` names both against the flight software step.

**The hand-over.** While the detumble is active, the wheels get no torque:
:class:`DetumbleController` writes a zero wheel command in place of the
flight software's. When the body rate stays below ``until_rate_deg_s``
for ``hold_s``, the detumble ends for the rest of the run. Then the
wheels get the flight software's command again, and the rods get the
dipoles of magnetic momentum management, or none without it.

Everything above :func:`_make_controller` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math

import numpy as np

#: [-] ``k dt / J_min`` at which the discrete law turns unstable (arXiv:2009.14292, type I).
UNSTABLE_GAIN_STEP = 2.0
#: Task priority: before the wheel effector (20), whose command it writes, like ``engine.wheel_torque_bias``.
PRIORITY = 21


def mean_motion(mu_m3_s2: float, semi_major_axis_m: float) -> float:
    """[rad/s] ``sqrt(mu / a^3)``."""
    return math.sqrt(mu_m3_s2 / semi_major_axis_m ** 3)


def published_gain(mean_motion_rad_s: float, inclination_rad: float, inertia_kg_m2) -> float:
    """[N*m*s] Avanzini and Giulietti's gain ``2 n (1 + sin xi) J_min``
    (module docstring)."""
    inertia = np.asarray(inertia_kg_m2, dtype=float).reshape(3, 3)
    smallest = float(np.min(np.linalg.eigvalsh(0.5 * (inertia + inertia.T))))
    return 2.0 * mean_motion_rad_s * (1.0 + math.sin(abs(inclination_rad))) * smallest


def body_dipole(field_b, field_rate_b, gain: float) -> np.ndarray:
    """[A*m^2] ``-(k / |B|^2) dB/dt``; zero without a field."""
    field = np.asarray(field_b, dtype=float)
    square = float(field @ field)
    if square <= 0.0:
        return np.zeros(3)
    return -(gain / square) * np.asarray(field_rate_b, dtype=float)


def rod_dipoles(dipole_b, rod_axes_b, max_dipoles) -> np.ndarray:
    """[A*m^2] Each rod's dipole: the least-squares split of ``dipole_b``
    over the rods' axes, scaled down as a whole when a rod would pass its
    largest dipole."""
    axes = np.asarray(rod_axes_b, dtype=float).reshape(-1, 3)
    if not len(axes):
        return np.zeros(0)
    dipoles = np.linalg.lstsq(axes.T, np.asarray(dipole_b, dtype=float), rcond=None)[0]
    limits = np.asarray(max_dipoles, dtype=float)
    ratio = float(np.max(np.abs(dipoles) / limits))
    return dipoles / ratio if ratio > 1.0 else dipoles


def step_notes(name: str, gain: float, inertia_kg_m2, step_s: float, rate_deg_s: float | None) -> list[str]:
    """Notes when the flight software step makes the discrete law unstable
    (module docstring): ``k dt / J_min`` of 2 or more, or a start rate
    that turns the body half a turn or more in one step."""
    inertia = np.asarray(inertia_kg_m2, dtype=float).reshape(3, 3)
    smallest = float(np.min(np.linalg.eigvalsh(0.5 * (inertia + inertia.T))))
    notes = []
    product = gain * step_s / smallest
    if product >= UNSTABLE_GAIN_STEP:
        notes.append(f"{name}: the detumble gain times the flight software step over the smallest inertia is "
                     f"{product:.3g}, {UNSTABLE_GAIN_STEP:g} or more: the B-dot law turns unstable; take a "
                     "shorter step or a smaller gain")
    if rate_deg_s is not None and rate_deg_s > 0.0 and step_s >= 180.0 / rate_deg_s:
        notes.append(f"{name}: at {rate_deg_s:.3g} deg/s the body turns half a turn or more in one flight "
                     f"software step of {step_s:g} s: the B-dot law cannot see the field's turn")
    return notes


class Detumble:
    """The detumble's state, Basilisk-free: feed it the body field and the
    body rate each step (:meth:`step`); it gives the body dipole and keeps
    whether the detumble is still active."""

    def __init__(self, gain: float, until_rate_rad_s: float, hold_s: float):
        self.gain = float(gain)  # [N*m*s]
        self.untilRate = float(until_rate_rad_s)  # [rad/s]
        self.holdS = float(hold_s)  # [s]
        self.active = True
        self.endedAt: float | None = None  # [s] when the detumble ended
        self._last: tuple[float, np.ndarray] | None = None  # [s], [T] the last field
        self._calmSince: float | None = None  # [s] since when the rate is below the limit

    def step(self, t: float, field_b, rate_rad_s: float) -> np.ndarray:
        """[A*m^2] The body dipole at time ``t`` [s] for the measured body
        field [T] and the body rate's size [rad/s]; zero once ended or on
        the first step (no field change yet)."""
        field = np.asarray(field_b, dtype=float)
        last, self._last = self._last, (t, field)
        if not self.active:
            return np.zeros(3)
        if rate_rad_s < self.untilRate:
            self._calmSince = t if self._calmSince is None else self._calmSince
            if t - self._calmSince >= self.holdS - 1e-9:
                self.active = False
                self.endedAt = t
                return np.zeros(3)
        else:
            self._calmSince = None
        if last is None or t <= last[0]:
            return np.zeros(3)
        return body_dipole(field, (field - last[1]) / (t - last[0]), self.gain)


def _make_controller():
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import macros

    from .orbit_maintenance import LogThinner

    class DetumbleController(sysModel.SysModel):
        """The detumble in the run (module docstring). Reads the
        magnetometer's body field (``tamInMsg``) and the navigation's rate
        (``navAttInMsg``); writes the rods' dipoles (``mtbCmdOutMsg``) and,
        the wheels' command (``rwMotorTorqueOutMsg``, from ``rwMotorTorqueInMsg``).
        ``mtbPassInMsg``, when linked, gives the rods' dipoles after the
        hand-over (magnetic momentum management)."""

        def __init__(self, name: str, gain: float, until_rate_rad_s: float, hold_s: float, rod_axes_b,
                     max_dipoles, record_interval_s: float = 0.0):
            super().__init__()
            self.ModelTag = name
            self.state = Detumble(gain, until_rate_rad_s, hold_s)
            self.rodAxes = [list(map(float, a)) for a in rod_axes_b]
            self.maxDipoles = [float(m) for m in max_dipoles]
            self.tamInMsg = messaging.TAMSensorBodyMsgReader()
            self.navAttInMsg = messaging.NavAttMsgReader()
            self.mtbPassInMsg = messaging.MTBCmdMsgReader()
            self.rwMotorTorqueInMsg = messaging.ArrayMotorTorqueMsgReader()
            self.mtbCmdOutMsg = messaging.MTBCmdMsg()
            self.rwMotorTorqueOutMsg = messaging.ArrayMotorTorqueMsg()
            self.logThinner = LogThinner(record_interval_s)
            self.tLog: list = []
            self.activeLog: list = []
            self.rateLog: list = []
            self.dipoleLog: list = []

        def Reset(self, CurrentSimNanos):
            self.state = Detumble(self.state.gain, self.state.untilRate, self.state.holdS)
            self.mtbCmdOutMsg.write(messaging.MTBCmdMsgPayload(), CurrentSimNanos, self.moduleID)
            self.rwMotorTorqueOutMsg.write(messaging.ArrayMotorTorqueMsgPayload(), CurrentSimNanos, self.moduleID)

        def UpdateState(self, CurrentSimNanos):
            t = CurrentSimNanos * macros.NANO2SEC  # [s]
            rate = float(np.linalg.norm(np.asarray(self.navAttInMsg().omega_BN_B, dtype=float)))
            dipole = self.state.step(t, np.asarray(self.tamInMsg().tam_B, dtype=float), rate)
            cmd = messaging.MTBCmdMsgPayload()
            if self.state.active:
                cmd.mtbDipoleCmds = list(rod_dipoles(dipole, self.rodAxes, self.maxDipoles))
            elif self.mtbPassInMsg.isLinked() and self.mtbPassInMsg.isWritten():
                cmd.mtbDipoleCmds = list(self.mtbPassInMsg().mtbDipoleCmds)
            self.mtbCmdOutMsg.write(cmd, CurrentSimNanos, self.moduleID)
            wheels = messaging.ArrayMotorTorqueMsgPayload()  # zeros while the detumble is active
            if not self.state.active and self.rwMotorTorqueInMsg.isLinked() and self.rwMotorTorqueInMsg.isWritten():
                wheels.motorTorque = list(self.rwMotorTorqueInMsg().motorTorque)
            self.rwMotorTorqueOutMsg.write(wheels, CurrentSimNanos, self.moduleID)
            if self.logThinner.due(t):
                self.tLog.append(t)
                self.activeLog.append(1.0 if self.state.active else 0.0)
                self.rateLog.append(rate)
                self.dipoleLog.append(float(np.linalg.norm(dipole)))

    return DetumbleController


_CONTROLLER = None


def DetumbleController(name: str, gain: float, until_rate_rad_s: float, hold_s: float, rod_axes_b,  # noqa: N802
                       max_dipoles, record_interval_s: float = 0.0):
    """A detumble controller (built on first use: Basilisk)."""
    global _CONTROLLER
    if _CONTROLLER is None:
        from . import native_modules

        _CONTROLLER = native_modules.of(_make_controller())
    return _CONTROLLER(name, gain, until_rate_rad_s, hold_s, rod_axes_b, max_dipoles, record_interval_s)


def start_gain(mu_m3_s2: float, r_n_m, v_n_m_s, inertia_kg_m2) -> float:
    """[N*m*s] :func:`published_gain` for the orbit of the start state
    (``r``, ``v`` in the body-centred inertial frame, whose z axis is the
    body's pole)."""
    r = np.asarray(r_n_m, dtype=float)
    v = np.asarray(v_n_m_s, dtype=float)
    energy = 0.5 * float(v @ v) - mu_m3_s2 / float(np.linalg.norm(r))  # [m^2/s^2]
    h = np.cross(r, v)
    inclination = math.acos(max(-1.0, min(1.0, float(h[2]) / float(np.linalg.norm(h)))))  # [rad]
    return published_gain(mean_motion(mu_m3_s2, -mu_m3_s2 / (2.0 * energy)), inclination, inertia_kg_m2)


def attach(sim, task_name: str, dyn_task_name: str, tag: str, sc_object, field_model, rods: list, config,
           gain: float, nav_att_msg, command_module, rw_state_effector, mtb_effector=None, mtb_management=None,
           record_interval_s: float = 0.0, at: str = "", rod_indices: list[int] | None = None, nav_link: str = ""):
    """Build the detumble of one spacecraft (module docstring): a noise-free
    magnetometer on the field model (as magnetic momentum management's,
    decision BD-4), the :class:`DetumbleController` in ``task_name`` after
    ``command_module`` (whose ``rwMotorTorqueOutMsg`` it gates), and the
    torque rods' effector unless ``mtb_effector`` exists (then it takes over
    that effector's command and passes on ``mtb_management``'s after the
    hand-over). Returns ``(controller, kept)``; ``kept`` must outlive the
    build (Basilisk keeps no reference to Python-made messages). ``at``
    (``"spacecraft[k]"``) and ``rod_indices`` (the rods' places in its
    actuators) name the scenario's values in the build journal, and
    ``nav_link`` (``"tag.attOutMsg"``) the message ``nav_att_msg``."""
    from Basilisk.architecture import messaging
    from Basilisk.fswAlgorithms import tamComm
    from Basilisk.simulation import MtbEffector, magnetometer

    axes = [list(map(float, unit(rod.params["gtHat_B"]))) for rod in rods]
    limits = [float(rod.params["max_dipole_a_m2"]) for rod in rods]
    kept: list = []
    env_index = len(field_model.scStateInMsgs)
    field_model.addSpacecraftToModel(sc_object.scStateOutMsg)
    tam = magnetometer.Magnetometer()
    tam.ModelTag = f"{tag}_detumbleTAM"
    tam.senNoiseStd = [0.0, 0.0, 0.0]
    tam.stateInMsg.subscribeTo(sc_object.scStateOutMsg)
    tam.magInMsg.subscribeTo(field_model.envOutMsgs[env_index])
    sim.AddModelToTask(dyn_task_name, tam)
    tam_comm = tamComm.tamComm()
    tam_comm.ModelTag = f"{tag}_detumbleTamComm"
    tam_comm.dcm_BS = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
    tam_comm.tamInMsg.subscribeTo(tam.tamDataOutMsg)
    sim.AddModelToTask(task_name, tam_comm)
    controller = DetumbleController(f"{tag}_detumble", gain, math.radians(config.until_rate_deg_s), config.hold_s,
                                    axes, limits, record_interval_s)
    controller.tamInMsg.subscribeTo(tam_comm.tamOutMsg)
    controller.navAttInMsg.subscribeTo(nav_att_msg)
    controller.rwMotorTorqueInMsg.subscribeTo(command_module.rwMotorTorqueOutMsg)
    rw_state_effector.rwMotorCmdInMsg.subscribeTo(controller.rwMotorTorqueOutMsg)
    sim.AddModelToTask(task_name, controller)
    if mtb_effector is None:
        payload = messaging.MTBArrayConfigMsgPayload()
        payload.numMTB = len(axes)
        payload.GtMatrix_B = [a[0] for a in axes] + [a[1] for a in axes] + [a[2] for a in axes]
        payload.maxMtbDipoles = limits
        params_msg = messaging.MTBArrayConfigMsg().write(payload)
        mtb_effector = MtbEffector.MtbEffector()
        mtb_effector.ModelTag = f"{tag}_detumbleMtbEffector"
        sc_object.addDynamicEffector(mtb_effector)
        sim.AddModelToTask(dyn_task_name, mtb_effector)
        mtb_effector.mtbParamsInMsg.subscribeTo(params_msg)
        mtb_effector.magInMsg.subscribeTo(field_model.envOutMsgs[env_index])
        kept += [params_msg, payload, mtb_effector]
    elif mtb_management is not None:
        controller.mtbPassInMsg.subscribeTo(mtb_management.mtbCmdOutMsg)
    mtb_effector.mtbCmdInMsg.subscribeTo(controller.mtbCmdOutMsg)
    kept += [tam, tam_comm]
    from . import build_journal

    if build_journal.enabled():
        _journal(sc_object, field_model, env_index, tam, tam_comm, controller, rw_state_effector,
                 mtb_effector if mtb_management is None else None, axes, limits, at, rod_indices)
        _journal_controller(controller, config, nav_link, command_module, tam_comm, mtb_management, at,
                            rod_indices)
    return controller, kept


def _journal(sc_object, field_model, env_index: int, tam, tam_comm, controller, rw_effector, own_effector,
             axes: list, limits: list, at: str, rod_indices: list[int] | None) -> None:
    """Record what :func:`attach` set on Basilisk's modules (the script
    export and its check, ``engine.script_calls``)."""
    from . import build_journal

    record, default = build_journal.record, build_journal.ENGINE_DEFAULT
    field_link = f"{field_model.ModelTag}.envOutMsgs[{env_index}]"
    record(field_model, f"scStateInMsgs[{env_index}]", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.FIELD,
           f"{at}.detumble (the field at the spacecraft, for its TAM)")
    record(tam, "senNoiseStd", [0.0, 0.0, 0.0], default, "engine.detumble: 0, the detumble's own TAM has no noise "
           "(decision BD-4)", unit="T")
    record(tam, "stateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", default, "engine.detumble: the true state")
    record(tam, "magInMsg", field_link, default, "engine.detumble: the field at the spacecraft")
    record(tam_comm, "dcm_BS", [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0], default,
           "engine.detumble: identity, the TAM's frame is the body frame")
    record(tam_comm, "tamInMsg", f"{tam.ModelTag}.tamDataOutMsg", default, "engine.detumble: the detumble's TAM")
    record(rw_effector, "rwMotorCmdInMsg", f"{controller.ModelTag}.rwMotorTorqueOutMsg", build_journal.FIELD,
           f"{at}.detumble (zero while detumbling, then the flight software's command)")
    if own_effector is None:
        return
    paths = [f"{at}.actuators[{rod_indices[k] if rod_indices else k}]" for k in range(len(axes))]
    record(own_effector, "mtbParamsInMsg.numMTB", len(axes), build_journal.FIELD, ", ".join(paths) + " (one per rod)")
    record(own_effector, "mtbParamsInMsg.GtMatrix_B", [a[0] for a in axes] + [a[1] for a in axes] + [a[2] for a in axes],
           build_journal.FIELD, ", ".join(f"{path}.params.gtHat_B" for path in paths)
           + f" (3 x {len(axes)} by rows: the x of each rod, then y, then z; stand-alone MTBArrayConfigMsg)")
    record(own_effector, "mtbParamsInMsg.maxMtbDipoles", list(limits), build_journal.FIELD,
           ", ".join(f"{path}.params.max_dipole_a_m2" for path in paths) + " (stand-alone MTBArrayConfigMsg)",
           "A*m^2")
    record(own_effector, "mtbParamsInMsg", "stand-alone MTBArrayConfigMsg", default, "engine.detumble: the torque rods")
    record(own_effector, "magInMsg", field_link, default, "engine.detumble: the field at the spacecraft")
    record(own_effector, "mtbCmdInMsg", f"{controller.ModelTag}.mtbCmdOutMsg", default,
           "engine.detumble: the B-dot dipoles")


def _journal_controller(controller, config, nav_link: str, command_module, tam_comm, mtb_management, at: str,
                        rod_indices: list[int] | None) -> None:
    """Record the :class:`DetumbleController`'s values and inputs (the
    script export makes it from them, ``engine.script_calls``)."""
    from . import build_journal

    record, default, field = build_journal.record, build_journal.ENGINE_DEFAULT, build_journal.FIELD
    state = controller.state
    if config.gain_n_m_s is None:
        record(controller, "state.gain", state.gain, default, "engine.detumble.start_gain: 2 n (1 + sin i) J_min "
               "for the start orbit (Avanzini and Giulietti, 2012)", unit="N*m*s")
    else:
        record(controller, "state.gain", state.gain, field, f"{at}.detumble.gain_n_m_s", unit="N*m*s")
    record(controller, "state.untilRate", state.untilRate, field, f"{at}.detumble.until_rate_deg_s (deg/s to rad/s)",
           unit="rad/s")
    record(controller, "state.holdS", state.holdS, field, f"{at}.detumble.hold_s", unit="s")
    record(controller, "state.active", True, default, "engine.detumble: the detumble starts active")
    rods = [f"{at}.actuators[{k}]" for k in (rod_indices or range(len(controller.rodAxes)))]
    record(controller, "rodAxes", [list(a) for a in controller.rodAxes], field,
           ", ".join(f"{rod}.params.gtHat_B" for rod in rods) + " (unit)")
    record(controller, "maxDipoles", list(controller.maxDipoles), field,
           ", ".join(f"{rod}.params.max_dipole_a_m2" for rod in rods), "A*m^2")
    record(controller, "tamInMsg", f"{tam_comm.ModelTag}.tamOutMsg", default, "engine.detumble: the detumble's TAM")
    record(controller, "navAttInMsg", nav_link, default, "engine.detumble: the body rate")
    record(controller, "rwMotorTorqueInMsg", f"{command_module.ModelTag}.rwMotorTorqueOutMsg", default,
           "engine.detumble: the flight software's wheel command, passed on after the hand-over")
    if mtb_management is not None:
        record(controller, "mtbPassInMsg", f"{mtb_management.ModelTag}.mtbCmdOutMsg", default,
               "engine.detumble: momentum management's dipoles, passed on after the hand-over")


def unit(v) -> np.ndarray:
    """``v`` over its length."""
    v = np.asarray(v, dtype=float)
    return v / float(np.linalg.norm(v))


def series(name: str, module) -> list:
    """The detumble's series: ``<name>.detumble.active`` (1 while active),
    ``.body_rate`` [deg/s] and ``.dipole`` [A*m^2], the body dipole asked
    for."""
    from .results import TimeSeries

    t = np.asarray(module.tLog, dtype=float)

    def column(values, scale=1.0):
        return (np.asarray(values, dtype=float) * scale).reshape(-1, 1)

    return [TimeSeries(f"{name}.detumble.active", t, ("active",), column(module.activeLog), units="-"),
            TimeSeries(f"{name}.detumble.body_rate", t, ("rate",), column(module.rateLog, 180.0 / math.pi),
                       units="deg/s"),
            TimeSeries(f"{name}.detumble.dipole", t, ("dipole",), column(module.dipoleLog), units="A*m^2")]


def series_names(name: str) -> list[str]:
    """The names :func:`series` gives (``engine.series_names``)."""
    return [f"{name}.detumble.active", f"{name}.detumble.body_rate", f"{name}.detumble.dipole"]
