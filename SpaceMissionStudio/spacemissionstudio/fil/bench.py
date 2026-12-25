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
"""The wheel bench (design sections 8.4 to 8.6): one reaction wheel on a
hub that cannot turn, driven by the user's firmware.

The Basilisk side is the normal run's own wheel: ``build_reaction_wheels``
makes it from the scenario's actuator, on a spacecraft whose hub inertia
is 1e9 kg*m^2, with no orbit environment. The dynamics step is the device
period (section 8.6). One task holds, in this order:

1. ``reactionWheelStateEffector`` (reads the torque of the last step);
2. the spacecraft (integrates to the step's time, then writes the wheel
   speed at that time);
3. Basilisk's ``encoder`` (the measured speed, quantised by the
   encoder's counts);
4. the device model: it makes the firmware's inputs from the profile and
   the sensors, sends one ``STEP``, runs the motor drive over the next
   period with the firmware's outputs and writes the motor torque.

Thus the firmware sees the state at the start of its step, and its
outputs act over the step that follows, as on the real wheel. Every
step's signals are recorded (:class:`BenchResult`). A failure of the
firmware ends the run with :attr:`BenchResult.error`; it never raises.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

import numpy as np

from .device_bridge import DeviceError, DeviceLink
from .faults import BenchFaults
from .guard import Limits
from .plants.wheel_drive import DriveParameters, MotorDrive, encoder_count

HUB_INERTIA_KG_M2 = 1.0e9  # [kg*m^2] the bench's hub: it does not turn
HUB_MASS_KG = 1000.0  # [kg]
DRIVE_LIMIT_CODES = {"duty": 1, "current": 2, "bus headroom": 4}  # bits of the series "drive_limits"
#: The profile's inputs; the bench fills the rest (the sensors and the time).
COMMANDED = ("cmd_mode", "cmd_torque_Nm", "cmd_speed_rad_s", "bus_voltage_V", "temperature_degC")
#: The command "freeze cmd_seq" (design case RW-10): the count stops.
FREEZE_SEQ = "freeze_cmd_seq"


@dataclass(frozen=True)
class WheelLimits:
    """The wheel's own values, as Basilisk's ``rwFactory`` made them."""

    inertia_kg_m2: float  # [kg*m^2] Js
    speed_max_rad_s: float  # [rad/s] Omega_max (inf: none)
    torque_max_Nm: float  # [N*m] u_max (inf: none)


@dataclass
class BenchSetup:
    """One bench run."""

    program: Path  # the firmware program (fil_host)
    interface: object  # fil.interfaces.Interface
    wheel: object  # the scenario's ActuatorConfig (kind "reaction_wheel")
    device: str  # the name the firmware was built for (its HELLO)
    rate_ns: int  # [ns] the device period
    duration_s: float  # [s]
    drive: DriveParameters = field(default_factory=DriveParameters)
    commands: Callable[[float], dict] = lambda t: {}  # the profile: {input: value} at time t [s]
    initial_speed_rad_s: float = 0.0  # [rad/s]
    wheel_index: int = 0
    seed: int = 0  # the current sensor's noise seed
    limits: Limits = field(default_factory=Limits)
    run_dir: Path | None = None
    deadline_s: float | None = None  # [s] a later OUTPUT is a dropped step; None: no deadline
    step_timeout_s: float = 10.0  # [s] no answer at all: the run fails
    link: DeviceLink | None = None  # a started link to reuse (a second RESET; fil.monte_carlo); None: a new process
    faults: tuple = ()  # the case's faults (schema.firmware.BenchFault, slice FIL-42; fil.faults)


@dataclass
class BenchResult:
    """The recorded series (one value per device step, at ``time_s``), the
    error that ended the run early (None: it ran to the end), the
    program's last output and the wheel's limits."""

    series: dict[str, np.ndarray]
    error: str | None
    wheel: WheelLimits
    steps: int
    dropped_steps: int
    unwritten_steps: int
    program_output: str = ""
    measures: list[str] = field(default_factory=list)
    faults: list[dict] = field(default_factory=list)  # each fault and the steps it acted (fil.faults.BenchFaults.rows)

    @property
    def ok(self) -> bool:
        return self.error is None


def _rpm(rad_s: float) -> float:
    return rad_s * 60.0 / (2.0 * math.pi)  # [RPM]


def wheel_config(wheel, initial_speed_rad_s: float = 0.0):
    """A copy of the scenario's wheel that starts at ``initial_speed_rad_s``."""
    bench = copy.deepcopy(wheel)
    bench.params = dict(bench.params)
    bench.params["Omega"] = _rpm(initial_speed_rad_s)  # rwFactory.create() takes [RPM]
    return bench


def run_bench(setup: BenchSetup) -> BenchResult:
    """Runs ``setup``; a firmware failure is :attr:`BenchResult.error`."""
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.simulation import encoder, spacecraft
    from Basilisk.utilities import SimulationBaseClass

    from ..engine.fsw import build_reaction_wheels
    from ..engine.seeds import derived_seed

    period_ns = int(setup.rate_ns)
    period_s = period_ns * 1e-9
    steps = int(round(setup.duration_s / period_s))
    sim = SimulationBaseClass.SimBaseClass()
    process = sim.CreateNewProcess("filBench")
    process.addTask(sim.CreateNewTask("filBenchTask", period_ns))
    hub = spacecraft.Spacecraft()
    hub.ModelTag = "filBenchHub"
    hub.hub.mHub = HUB_MASS_KG
    hub.hub.IHubPntBc_B = (np.eye(3) * HUB_INERTIA_KG_M2).tolist()
    factory, wheels, _ = build_reaction_wheels(sim, "filBenchTask", "filBench", hub,
                                               [wheel_config(setup.wheel, setup.initial_speed_rad_s)])
    made = next(iter(factory.rwList.values()))
    limits = WheelLimits(float(made.Js), float(made.Omega_max) if made.Omega_max > 0.0 else math.inf,
                         float(made.u_max) if made.u_max > 0.0 else math.inf)
    sim.AddModelToTask("filBenchTask", hub, 10)
    torque_msg = messaging.ArrayMotorTorqueMsg()
    torque_payload = messaging.ArrayMotorTorqueMsgPayload()
    torque_msg.write(torque_payload)
    wheels.rwMotorCmdInMsg.subscribeTo(torque_msg)
    sensor = encoder.Encoder()
    sensor.ModelTag = "filBenchEncoder"
    sensor.clicksPerRotation = int(setup.drive.encoder_counts_per_rev)
    sensor.numRW = 1
    sensor.rwSpeedInMsg.subscribeTo(wheels.rwSpeedOutMsg)
    sim.AddModelToTask("filBenchTask", sensor, 6)

    owned = setup.link is None
    link = setup.link if not owned else DeviceLink(setup.program, setup.interface, setup.device, period_ns,
                                                   setup.limits, setup.run_dir, _timeouts(setup))
    recorder = _Recorder(steps + 1)
    drive = MotorDrive(setup.drive)
    faults = BenchFaults(setup.faults)
    hold = partial(_hold_wheel, hub, wheels)  # a seized wheel (slice FIL-42)
    rng = np.random.default_rng(derived_seed(int(setup.seed), f"filBench_{setup.device}_current"))

    class Device(sysModel.SysModel):
        def __init__(self):
            super().__init__()
            self.ModelTag = "filBenchDevice"
            self.failure: str | None = None
            self.seq = 0
            self.angle = 0.0  # [rad]
            self.last_speed = float(setup.initial_speed_rad_s)
            self.held = {"drive_mode": 0, "current_cmd_A": 0.0, "voltage_cmd_V": 0.0, "status_flags": 0}
            self.current_meas = 0.0  # [A]

        def UpdateState(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            if self.failure is not None:
                return
            try:
                self._step(int(CurrentSimNanos))
            except DeviceError as exc:
                self.failure = str(exc)
                torque_payload.motorTorque = [0.0] * 36
                torque_msg.write(torque_payload, int(CurrentSimNanos), self.moduleID)


        def _inputs(self, time_ns: int) -> dict:
            t = time_ns * 1e-9
            wanted = dict(setup.commands(t))
            speed = float(wheels.rwSpeedOutMsg.read().wheelSpeeds[0])
            self.angle += 0.5 * (self.last_speed + speed) * period_s if time_ns > 0 else 0.0
            self.last_speed = speed
            values = {"cmd_mode": 0, "cmd_torque_Nm": 0.0, "cmd_speed_rad_s": 0.0,
                      "bus_voltage_V": setup.drive.bus_voltage_V, "temperature_degC": setup.drive.temperature_degC}
            values.update({k: wanted[k] for k in COMMANDED if k in wanted})
            if time_ns > 0 and not wanted.get(FREEZE_SEQ):  # a new command each step, as from flight software
                self.seq = (self.seq + 1) % 2 ** 32
            values.update(time_ns=time_ns, cmd_seq=self.seq,
                          speed_meas_rad_s=float(sensor.rwSpeedOutMsg.read().wheelSpeeds[0]),
                          encoder_count=encoder_count(self.angle, setup.drive.encoder_counts_per_rev),
                          current_meas_A=self.current_meas)
            return faults.inputs(t, values, period_s) | {"_speed": speed}

        def _step(self, time_ns: int) -> None:
            values = self._inputs(time_ns)
            speed = values.pop("_speed")
            if time_ns == 0:  # as the SIL bridge: RESET, then the first STEP at the same time
                link.reset(0, _config(setup, limits, period_ns), values)
            reply = link.step(time_ns, values)
            if reply is not None and reply.outputs is not None:
                self.held = reply.outputs
            outputs = self.held
            done = drive.step(int(outputs["drive_mode"]), outputs["current_cmd_A"], outputs["voltage_cmd_V"], speed,
                              period_s, values["bus_voltage_V"])
            self.current_meas = drive.measured_current(float(rng.standard_normal()))
            torque = faults.wheel_torque(time_ns * 1e-9, done.torque_Nm, speed, limits.inertia_kg_m2, period_s, hold)
            torque_payload.motorTorque = [torque] + [0.0] * 35
            torque_msg.write(torque_payload, time_ns, self.moduleID)
            recorder.add(time_ns, values, speed, outputs, reply, done)

    device = Device()
    sim.AddModelToTask("filBenchTask", device, 5)
    error = _start(link) if owned else None
    if error is None:
        sim.InitializeSimulation()
        for k in range(1, steps + 1):  # step by step, so a failure stops the run at once
            sim.ConfigureStopTime(k * period_ns)
            sim.ExecuteSimulation()
            if device.failure is not None:
                break
        error = device.failure
    output = link.output_tail()
    measures = list(link.guarded.measures) if link.guarded is not None else []
    if owned:
        error = _close(link, error)
    return BenchResult(recorder.series(), error, limits, recorder.count, recorder.dropped, recorder.unwritten, output, measures,
                       faults.rows())


def _hold_wheel(hub, wheels) -> None:
    """A seized wheel (slice FIL-42): its speed state set to 0 rad/s."""
    hub.dynManager.getStateObject(wheels.nameOfReactionWheelOmegasState).setState([[0.0]])


def _start(link: DeviceLink) -> str | None:
    """Starts the program: None, or why it did not start."""
    try:
        link.start()
    except DeviceError as exc:
        return str(exc)
    return None


def _close(link: DeviceLink, error: str | None) -> str | None:
    """Stops the program: the run's error, or one when it did not end cleanly."""
    reason = link.close()
    if error is None and link.guarded is not None and link.guarded.process.returncode not in (0, None):
        return f"the firmware did not end cleanly: {reason}"
    return error


def _timeouts(setup: BenchSetup):
    from ..sil.session import Timeouts

    return Timeouts(handshake_s=20.0, step_s=setup.step_timeout_s, deadline_s=setup.deadline_s)  # [s]


def _config(setup: BenchSetup, limits: WheelLimits, period_ns: int) -> dict:
    """The configuration of design section 8.2, from the plant and the wheel."""
    p = setup.drive
    big = 3.0e38  # [-] a float32 stand-in for "no limit"
    return {"rate_ns": period_ns, "kt_Nm_per_A": p.kt_Nm_per_A, "ke_V_s_per_rad": p.ke_V_s_per_rad,
            "winding_resistance_ohm": p.winding_resistance_ohm, "winding_inductance_H": p.winding_inductance_H,
            "current_max_A": p.current_max_A, "wheel_inertia_kg_m2": limits.inertia_kg_m2,
            "speed_max_rad_s": min(limits.speed_max_rad_s, big), "torque_max_Nm": min(limits.torque_max_Nm, big),
            "encoder_counts_per_rev": int(p.encoder_counts_per_rev), "wheel_index": int(setup.wheel_index)}


class _Recorder:
    """The series, one value per device step."""

    _NAMES = ("time_s", "cmd_mode", "cmd_seq", "cmd_torque_Nm", "cmd_speed_rad_s", "bus_voltage_V",
              "temperature_degC", "speed_meas_rad_s", "encoder_count", "current_meas_A", "wheel_speed_rad_s",
              "drive_mode", "current_cmd_A", "voltage_cmd_V", "status_flags", "motor_current_A",
              "motor_current_mean_A", "motor_torque_Nm", "motor_voltage_V", "electric_power_W", "bus_current_A",
              "drive_limits", "current_limited", "step_time_us", "round_trip_us", "dropped", "unwritten")

    def __init__(self, capacity: int):
        self.data = {name: np.full(capacity, np.nan) for name in self._NAMES}
        self.telemetry: dict[str, np.ndarray] = {}
        self.capacity = capacity
        self.count = 0
        self.dropped = 0
        self.unwritten = 0

    def add(self, time_ns: int, inputs: dict, speed: float, outputs: dict, reply, done) -> None:
        k = self.count
        if k >= self.capacity:
            return
        row = {"time_s": time_ns * 1e-9, "wheel_speed_rad_s": speed, "motor_current_A": done.current_A,
               "motor_current_mean_A": done.mean_current_A, "motor_torque_Nm": done.torque_Nm,
               "motor_voltage_V": done.voltage_V, "electric_power_W": done.power_W,
               "bus_current_A": done.bus_current_A,
               "drive_limits": sum(DRIVE_LIMIT_CODES[name] for name in done.limits),
               "current_limited": float("current" in done.limits)}  # the driver's own current limit acted
        row.update({name: inputs[name] for name in ("cmd_mode", "cmd_seq", "cmd_torque_Nm", "cmd_speed_rad_s",
                                                     "bus_voltage_V", "temperature_degC", "speed_meas_rad_s",
                                                     "encoder_count", "current_meas_A")})
        row.update({name: outputs[name] for name in ("drive_mode", "current_cmd_A", "voltage_cmd_V", "status_flags")})
        dropped, unwritten = bool(reply.dropped), bool(reply.unwritten)
        self.dropped += dropped
        self.unwritten += unwritten
        row.update(dropped=float(dropped), unwritten=float(unwritten))
        if not reply.dropped:
            row.update(step_time_us=reply.execution_ns * 1e-3, round_trip_us=reply.round_trip_ns * 1e-3)
        for name, value in row.items():
            self.data[name][k] = value
        if reply.telemetry:
            for name, value in reply.telemetry.items():
                items = value if isinstance(value, list) else [value]
                for i, item in enumerate(items):
                    key = f"{name}[{i}]" if isinstance(value, list) else name
                    if key not in self.telemetry:
                        self.telemetry[key] = np.full(self.capacity, np.nan)
                    self.telemetry[key][k] = item
        self.count += 1

    def series(self) -> dict[str, np.ndarray]:
        out = {name: values[:self.count].copy() for name, values in self.data.items()}
        out.update({name: values[:self.count].copy() for name, values in self.telemetry.items()})
        return out
