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
"""The closed loop (design sections 8.5 and 8.6, slice FIL-19): the
firmware on the scenario's own wheels while the scenario flies.

**The run copy.** The scenario itself never changes. Its run copy gets
the device period as its dynamics step, so Basilisk integrates each
wheel at the rate its firmware steps (section 8.6). The flight software
keeps its own period, the scenario's step, which must be a whole number
N of device periods. Basilisk's modules run in the one dynamics task, so
they compute at every device step. :class:`WheelFirmware` takes their
wheel torque command only at every N-th step and holds it in between
(zero-order hold), and ``cmd_seq`` counts up at those steps. That is
what each wheel would see from flight software at the scenario's step.
The results are recorded at the scenario's own step.

**Where the firmware sits.** :class:`WheelFirmware` sits where
``engine.wheel_torque_bias`` sits: between the wheel torque command
(``rwMotorTorque``, the magnetic desaturation, or the torque bias) and
the wheels' ``rwMotorCmdInMsg``, at priority 21, before the wheel
effector (20). Basilisk's ``encoder`` runs just before it. For each wheel
that runs firmware it makes the inputs (the held command, the encoder's
speed, the encoder count, the current sensor), sends one ``STEP`` through
that wheel's :class:`.device_bridge.DeviceLink`, runs the motor drive over
the next device period and writes the drive's torque, as the bench does.
Every other wheel gets the held command as it is. Each step also records
the pointing error (from the guidance message) and each wheel's signals.

A firmware failure stops the run: the model raises, the run ends, and
:class:`ClosedLoopResult` has the error. A run without firmware is built
as before: the service adds the model only when asked (``wheel_plants``).

:class:`WheelFirmware` is in C++ (``cpp/firmware``, see :mod:`.native`).
The one here is for an installation without it, with the same results.
"""

from __future__ import annotations

import copy
import dataclasses
import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import native
from .bench import DRIVE_LIMIT_CODES, PLANT_SIGNALS, WheelLimits, drive_numbers
from .device_bridge import DeviceError, DeviceLink
from .guard import Limits, new_run_dir
from .plants.wheel_drive import DriveParameters, MotorDrive, encoder_count

PRIORITY = 21  # [-] as engine.wheel_torque_bias: before the wheel effector (20), which reads its command
ENCODER_PRIORITY = 22  # [-] before the firmware: it reads the encoder's speed of the same step
CMD_TORQUE = 1  # [-] cmd_mode "torque": the closed loop commands the wheel's torque
#: The signals recorded for each wheel, as "<signal>.<wheel>".
WHEEL_SIGNALS = ("cmd_torque_Nm", "cmd_seq", "speed_meas_rad_s", "wheel_speed_rad_s", "motor_torque_Nm",
                 "motor_current_A", "status_flags", "drive_limits", "step_time_us", "dropped", "unwritten")


class ClosedLoopError(ValueError):
    """The closed loop cannot run as asked; the text says why."""


def pointing_error_deg(sigma_br) -> float:
    """The principal angle of the attitude error ``sigma_BR`` (an MRP) [deg]:
    ``theta = 4 atan |sigma|``."""
    return math.degrees(4.0 * math.atan(float(np.linalg.norm(np.asarray(sigma_br, dtype=float)))))


@dataclass(frozen=True)
class RunCopy:
    """The scenario as the closed loop flies it."""

    scenario: object
    period_ns: int  # [ns] the device period: the copy's dynamics step
    hold_steps: int  # [-] N: device steps per flight-software step
    fsw_step_s: float  # [s] the scenario's own step: the flight software's period
    duration_s: float  # [s]

    @property
    def steps(self) -> int:
        return int(round(self.duration_s * 1e9 / self.period_ns))


def run_copy(scenario, rate_ns: int, duration_s: float | None = None) -> RunCopy:
    """The run copy of ``scenario`` for a device period of ``rate_ns``,
    ``duration_s`` long (None: the scenario's duration). No sequence and
    no Monte Carlo, as a SIL run."""
    run = copy.deepcopy(scenario)
    settings = run.sim_settings
    fsw_ns = round(settings.dynamics_task_rate_s * 1e9)  # [ns]
    period_ns = int(rate_ns)
    if period_ns <= 0 or fsw_ns % period_ns:
        raise ClosedLoopError(f"the flight software's step ({settings.dynamics_task_rate_s:g} s, the scenario's "
                              f"dynamics step) must be a whole number of device steps ({period_ns * 1e-9:g} s): "
                              "change the scenario's step or the firmware's rate")
    duration = settings.duration_days * 86400.0 if duration_s is None else float(duration_s)  # [s]
    if not duration > 0.0:
        raise ClosedLoopError("the closed loop needs a duration above 0 s")
    run.mission_sequence = []
    run.monte_carlo.enabled = False
    run.firmware = None  # the copy flies; its firmware section is the run's own business
    record_s = settings.effective_record_interval_s()  # [s] the scenario's samples, not one per device step
    settings.dynamics_task_rate_s = period_ns * 1e-9
    settings.record_interval_s = record_s
    settings.duration_days = duration / 86400.0
    return RunCopy(run, period_ns, fsw_ns // period_ns, fsw_ns * 1e-9, duration)


@dataclass
class Firmware:
    """One wheel's firmware: the program built for that wheel."""

    wheel: str  # the actuator's name, as the program's HELLO gives it
    program: Path


@dataclass
class ClosedLoopSetup:
    """One closed-loop run."""

    scenario: object
    spacecraft: str
    firmware: list  # list[Firmware]
    interface: object  # fil.interfaces.Interface
    rate_ns: int  # [ns] the device period
    drive: DriveParameters = field(default_factory=DriveParameters)
    duration_s: float | None = None  # [s] None: the scenario's
    seed: int = 0  # the current sensors' noise seed
    limits: Limits = field(default_factory=Limits)
    run_dir: Path | None = None
    step_timeout_s: float = 10.0  # [s] no answer at all: the run fails
    model_base_dir: str | None = None
    reference: bool = False  # no firmware: the scenario's own run at its own step, with the pointing error recorded
    # Where the drive's parameters come from, for the build journal (FT23-5): the scenario path of the project's
    # plant ("firmware.projects[0].plant") and the keys it sets; every other parameter is the drive's default.
    plant_path: str = ""
    plant_keys: tuple[str, ...] = ()


@dataclass
class ClosedLoopResult:
    """The run's results (None when it failed), the recorded series (one
    value per device step, at ``time_s``), the error that ended it (None:
    it ran to the end) and what the run copy changed."""

    result: object | None  # engine.results.ResultSet
    series: dict[str, np.ndarray]
    error: str | None
    copy: RunCopy
    wheels: dict[str, WheelLimits]
    dropped_steps: int = 0
    unwritten_steps: int = 0
    program_output: dict[str, str] = field(default_factory=dict)
    elapsed_s: float = 0.0  # [s] wall-clock time of the run
    provenance: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.error is None

    @property
    def steps(self) -> int:
        return int(self.series["time_s"].size) if "time_s" in self.series else 0


def estimate_run_time(elapsed_s: float, steps_done: int, steps_total: int) -> float | None:
    """[s] The run time that the steps so far point to (design section
    8.6: measured from the first 100 steps); None before the first step."""
    if steps_done <= 0:
        return None
    return elapsed_s / steps_done * steps_total


def _limits_of(made) -> WheelLimits:
    return WheelLimits(float(made.Js), float(made.Omega_max) if made.Omega_max > 0.0 else math.inf,
                       float(made.u_max) if made.u_max > 0.0 else math.inf)


class _Series:
    """The recorded series: the pointing error and each wheel's signals."""

    def __init__(self, capacity: int, wheels: list[str]):
        self.capacity = capacity
        names = ["time_s", "pointing_error_deg"] + [f"{s}.{w}" for w in wheels for s in WHEEL_SIGNALS]
        self.data = {name: np.full(capacity, np.nan) for name in names}
        self.count = 0

    def add(self, row: dict) -> None:
        if self.count >= self.capacity:
            return
        for name, value in row.items():
            self.data[name][self.count] = value
        self.count += 1

    def series(self) -> dict[str, np.ndarray]:
        return {name: values[:self.count].copy() for name, values in self.data.items()}


def _make_model_class():
    """:class:`WheelFirmware`, made on first use (Basilisk is imported
    only by a run)."""
    from Basilisk.architecture import messaging, sysModel

    class WheelFirmware(sysModel.SysModel):
        """The firmware between the wheel torque command and the wheels."""

        def __init__(self, name: str, wheels: list[str], links: dict, run: _Run):
            super().__init__()
            self.ModelTag = name
            self.wheel_names = wheels
            self.links = links  # {wheel index: DeviceLink}
            self.run = run
            self.cmdInMsg = messaging.ArrayMotorTorqueMsgReader()
            self.guid_msg = None  # the guidance message, read without a subscription (see _Plant)
            self.speedInMsg = messaging.RWSpeedMsgReader()
            self.measInMsg = messaging.RWSpeedMsgReader()
            self.cmdOutMsg = messaging.ArrayMotorTorqueMsg()
            self.failure: str | None = None

        def Reset(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            self.run.reset_state(len(self.wheel_names))
            self.cmdOutMsg.write(messaging.ArrayMotorTorqueMsgPayload(), CurrentSimNanos, self.moduleID)

        def UpdateState(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            time_ns = int(CurrentSimNanos)
            payload = messaging.ArrayMotorTorqueMsgPayload()
            try:
                payload.motorTorque = self.run.step(self, time_ns, list(payload.motorTorque))
            except DeviceError as exc:
                self.failure = str(exc)
                raise
            except Exception as exc:  # noqa: BLE001 -- named, so the run's error says what broke
                self.failure = f"the firmware model failed: {type(exc).__name__}: {exc}"
                raise
            self.cmdOutMsg.write(payload, time_ns, self.moduleID)

    return WheelFirmware


class _Run:
    """The state of one closed-loop run that the model steps."""

    def __init__(self, setup: ClosedLoopSetup, copy_: RunCopy, wheels: list, made: list):
        self.setup = setup
        self.copy = copy_
        self.wheels = wheels  # the spacecraft's reaction wheels (ActuatorConfig), in the effector's order
        self.limits = {w.name: _limits_of(m) for w, m in zip(wheels, made)}
        self.period_s = copy_.period_ns * 1e-9
        self.drives: dict[int, MotorDrive] = {}
        self.series = _Series(copy_.steps + 2, [wheels[i].name for i in self.firmware_indices()])
        self.reset_state(len(wheels))

    def firmware_indices(self) -> list[int]:
        names = {f.wheel for f in self.setup.firmware}
        return [k for k, wheel in enumerate(self.wheels) if wheel.name in names]

    def reset_state(self, count: int) -> None:
        from ..engine.seeds import derived_seed

        drive = self.setup.drive
        self.steps = 0
        self.seq = 0
        self.held_cmd = [0.0] * count  # [N*m] the flight software's last command, held
        self.angle = [0.0] * count  # [rad]
        self.last_speed: list[float | None] = [None] * count
        self.outputs = {k: {"drive_mode": 0, "current_cmd_A": 0.0, "voltage_cmd_V": 0.0, "status_flags": 0}
                        for k in self.firmware_indices()}
        self.current_meas = dict.fromkeys(self.firmware_indices(), 0.0)  # [A]
        self.drives = {k: MotorDrive(drive) for k in self.firmware_indices()}
        self.rngs = {k: np.random.default_rng(derived_seed(int(self.setup.seed),
                                                           f"filClosedLoop_{self.wheels[k].name}_current"))
                     for k in self.firmware_indices()}
        self.dropped = 0
        self.unwritten = 0

    def _sample_command(self, model) -> None:
        """The command of each flight-software step, and a new ``cmd_seq``.
        The modules run after the wheels in the task, so the command read at
        step k is the one written at step k-1: the one of a flight-software
        step is read at the step after it, as the wheel effector reads it in
        a normal run, and acts from the same time."""
        if self.steps == 0 or (self.steps - 1) % self.copy.hold_steps:
            return
        torque = list(model.cmdInMsg().motorTorque) if model.cmdInMsg.isWritten() else []  # [N*m]
        self.held_cmd = [torque[k] if k < len(torque) else 0.0 for k in range(len(self.wheels))]
        self.seq = (self.seq + 1) % 2 ** 32

    def step(self, model, time_ns: int, out: list) -> list:
        self._sample_command(model)
        speeds = list(model.speedInMsg().wheelSpeeds)  # [rad/s]
        measured = list(model.measInMsg().wheelSpeeds)  # [rad/s] the encoder's
        # The modules first write the guidance in step 0, after this model (see _sample_command).
        guid = model.guid_msg.read() if model.guid_msg is not None and self.steps > 0 else None
        row = {"time_s": time_ns * 1e-9,
               "pointing_error_deg": pointing_error_deg(guid.sigma_BR) if guid is not None else math.nan}
        for k in range(len(self.wheels)):
            out[k] = self.held_cmd[k]
        for k in self.firmware_indices():
            out[k] = self._wheel(model, k, time_ns, speeds[k], measured[k], row)
        self.series.add(row)
        self.steps += 1
        return out

    def _wheel(self, model, k: int, time_ns: int, speed: float, measured: float, row: dict) -> float:
        drive_p = self.setup.drive
        name = self.wheels[k].name
        last = self.last_speed[k]
        if last is not None:
            self.angle[k] += 0.5 * (last + speed) * self.period_s
        self.last_speed[k] = speed
        inputs = {"cmd_mode": CMD_TORQUE, "cmd_torque_Nm": self.held_cmd[k], "cmd_speed_rad_s": 0.0,
                  "bus_voltage_V": drive_p.bus_voltage_V, "temperature_degC": drive_p.temperature_degC,
                  "time_ns": time_ns, "cmd_seq": self.seq, "speed_meas_rad_s": measured,
                  "encoder_count": encoder_count(self.angle[k], drive_p.encoder_counts_per_rev),
                  "current_meas_A": self.current_meas[k]}
        link: DeviceLink = model.links[k]
        if self.steps == 0:  # as the bench: RESET, then the first STEP at the same time
            link.reset(time_ns, self._config(k), inputs)
        reply = link.step(time_ns, inputs)
        if reply.outputs is not None:
            self.outputs[k] = reply.outputs
        outputs = self.outputs[k]
        done = self.drives[k].step(int(outputs["drive_mode"]), outputs["current_cmd_A"], outputs["voltage_cmd_V"],
                                   speed, self.period_s, drive_p.bus_voltage_V)
        self.current_meas[k] = self.drives[k].measured_current(float(self.rngs[k].standard_normal()))
        self.dropped += bool(reply.dropped)
        self.unwritten += bool(reply.unwritten)
        values = {"cmd_torque_Nm": self.held_cmd[k], "cmd_seq": self.seq, "speed_meas_rad_s": measured,
                  "wheel_speed_rad_s": speed, "motor_torque_Nm": done.torque_Nm, "motor_current_A": done.current_A,
                  "status_flags": outputs["status_flags"],
                  "drive_limits": sum(DRIVE_LIMIT_CODES[n] for n in done.limits),
                  "step_time_us": math.nan if reply.dropped else reply.execution_ns * 1e-3,
                  "dropped": float(reply.dropped), "unwritten": float(reply.unwritten)}
        row.update({f"{signal}.{name}": value for signal, value in values.items()})
        return done.torque_Nm

    def _config(self, k: int) -> dict:
        p = self.setup.drive
        wheel = self.limits[self.wheels[k].name]
        big = 3.0e38  # [-] a float32 stand-in for "no limit"
        return {"rate_ns": self.copy.period_ns, "kt_Nm_per_A": p.kt_Nm_per_A, "ke_V_s_per_rad": p.ke_V_s_per_rad,
                "winding_resistance_ohm": p.winding_resistance_ohm, "winding_inductance_H": p.winding_inductance_H,
                "current_max_A": p.current_max_A, "wheel_inertia_kg_m2": wheel.inertia_kg_m2,
                "speed_max_rad_s": min(wheel.speed_max_rad_s, big), "torque_max_Nm": min(wheel.torque_max_Nm, big),
                "encoder_counts_per_rev": int(p.encoder_counts_per_rev), "wheel_index": int(k)}


class _NativeRun(_Run):
    """The same with the model in C++: what it needs, and its record."""

    def __init__(self, setup: ClosedLoopSetup, copy_: RunCopy, wheels: list, made: list):
        super().__init__(setup, copy_, wheels, made)
        self.flights: dict[int, native.Flight] = {}
        self.model = None

    def make_model(self, tag: str, links: dict, guid_msg):
        """The model with the started ``links``."""
        model = self.model = native.module("WheelFirmware", tag)
        model.setRun(len(self.wheels), self.copy.period_ns, self.copy.hold_steps)
        steps = self.copy.steps + 2
        for k, link in links.items():
            flight = self.flights[k] = native.Flight(link, self._config(k), held={}, plant=PLANT_SIGNALS,
                                                     keep=WHEEL_SIGNALS)
            p = self.setup.drive
            inputs = native.flat(self.setup.interface, "inputs", {
                "cmd_mode": CMD_TORQUE, "bus_voltage_V": p.bus_voltage_V, "temperature_degC": p.temperature_degC})
            noise = self.rngs[k].standard_normal(steps)
            model.addFirmware(k, flight.link, drive_numbers(p), inputs, native.address(noise), steps)
            model.setPlaces(native.places(flight.inputs, ("time_ns", "cmd_seq", "cmd_torque_Nm", "speed_meas_rad_s",
                                                          "encoder_count", "current_meas_A", "bus_voltage_V")),
                            native.places(flight.outputs, ("drive_mode", "current_cmd_A", "voltage_cmd_V")))
        if guid_msg is not None:
            model.setAttitudeError(native.message_address(guid_msg, "sigma_BR"))
        return model

    def failure(self) -> str | None:
        """Why a program stopped the run, or None."""
        for flight in self.flights.values():
            problem = flight.problem()
            if problem is not None:
                return str(problem)
        return None

    def load(self) -> None:
        """The record of the run into :attr:`series` and the counters."""
        if self.model is None:
            return
        steps = int(self.model.steps())
        error = np.empty(steps)
        if steps:
            self.model.copyPointingError(native.address(error))
        self.series.count = steps
        self.series.data = {"time_s": native.times(steps, self.copy.period_ns), "pointing_error_deg": error}
        for k in self.firmware_indices():
            flight = self.flights[k]
            self.dropped += flight.count("Dropped")
            self.unwritten += flight.count("Unwritten")
            self.series.data.update({f"{name}.{self.wheels[k].name}": values for name, values in flight.record().items()})


def _wheels_of(scenario, name: str) -> list:
    craft = next((sc for sc in scenario.spacecraft if sc.name == name), None)
    if craft is None:
        raise ClosedLoopError(f"the scenario has no spacecraft {name!r}")
    wheels = [a for a in craft.actuators if a.kind == "reaction_wheel"]
    if not wheels:
        raise ClosedLoopError(f"{name} has no reaction wheels: the closed loop runs the wheel firmware on them")
    if craft.fsw_mode is None:
        raise ClosedLoopError(f"{name} has no attitude flight software (fsw_mode): nothing commands its wheels")
    return wheels


def _check_firmware(setup: ClosedLoopSetup, wheels: list) -> None:
    names = [w.name for w in wheels]
    if not setup.firmware and not setup.reference:
        raise ClosedLoopError("no wheel runs firmware: name at least one")
    for item in setup.firmware:
        if item.wheel not in names:
            raise ClosedLoopError(f"{setup.spacecraft} has no wheel {item.wheel!r} (it has {', '.join(names)})")


def _prepare(setup: ClosedLoopSetup):
    """The run copy and the checked setup (without firmware for a reference run)."""
    wheels = _wheels_of(setup.scenario, setup.spacecraft)
    _check_firmware(setup, wheels)
    step_ns = round(setup.scenario.sim_settings.dynamics_task_rate_s * 1e9)
    copy_ = run_copy(setup.scenario, step_ns if setup.reference else setup.rate_ns, setup.duration_s)
    if setup.reference:
        setup = copy.copy(setup)
        setup.firmware = []
    return setup, copy_


class _Plant:
    """The factory the service calls (``wheel_plants``), and what it made:
    the run's state, the model, and one started link per firmware wheel."""

    def __init__(self, setup: ClosedLoopSetup, copy_: RunCopy):
        self.setup, self.copy = setup, copy_
        self.run_dir = Path(setup.run_dir) if setup.run_dir is not None else new_run_dir()
        self.links: dict[int, DeviceLink] = {}
        self.run: _Run | None = None
        self.model = None

    def __call__(self, sim, task_name, tag, rw_configs, command_msg, rw_state_effector, guid_msg):
        from Basilisk.simulation import encoder

        setup = self.setup
        made = [rw_state_effector.ReactionWheelData[k] for k in range(len(rw_configs))]
        self.run = (_NativeRun if native.there() else _Run)(setup, self.copy, list(rw_configs), made)
        for k in self.run.firmware_indices():
            item = next(f for f in setup.firmware if f.wheel == rw_configs[k].name)
            self.links[k] = DeviceLink(item.program, setup.interface, item.wheel, self.copy.period_ns, setup.limits,
                                       self.run_dir / item.wheel, _timeouts(setup))
            self.links[k].start()
        sensor = encoder.Encoder()
        sensor.ModelTag = f"{tag}_filEncoder"
        sensor.clicksPerRotation = int(setup.drive.encoder_counts_per_rev)
        sensor.numRW = len(rw_configs)
        sensor.rwSpeedInMsg.subscribeTo(rw_state_effector.rwSpeedOutMsg)
        sim.AddModelToTask(task_name, sensor, ENCODER_PRIORITY)
        # The guidance is read, not subscribed: a subscription would make it a flight-software output in the SIL's
        # graph of ports, which the program does not have.
        if isinstance(self.run, _NativeRun):
            model = self.run.make_model(f"{tag}_wheelFirmware", self.links, guid_msg)
        else:
            model = _make_model_class()(f"{tag}_wheelFirmware", [w.name for w in rw_configs], self.links, self.run)
            model.guid_msg = guid_msg
        model.cmdInMsg.subscribeTo(command_msg)
        model.speedInMsg.subscribeTo(rw_state_effector.rwSpeedOutMsg)
        model.measInMsg.subscribeTo(sensor.rwSpeedOutMsg)
        sim.AddModelToTask(task_name, model, PRIORITY)
        self.sensor, self.model = sensor, model  # they must outlive the build
        _journal(setup, sensor, model)
        return model

    def failure(self) -> str | None:
        if isinstance(self.run, _NativeRun):
            return self.run.failure()
        return self.model.failure if self.model is not None else None

    def close(self, error: str | None) -> tuple[dict[str, str], str | None]:
        """Stops every program: their last output, and the error (a program
        that did not end cleanly is one)."""
        outputs = {link.device: link.output_tail() for link in self.links.values()}
        for link in self.links.values():
            reason = link.close()
            guarded = link.guarded
            if error is None and guarded is not None and guarded.process.returncode not in (0, None):
                error = f"the firmware of {link.device} did not end cleanly: {reason}"
        return outputs, error

    def result(self, result, error: str | None, outputs: dict, started: float) -> ClosedLoopResult:
        run = self.run
        if isinstance(run, _NativeRun):
            run.load()
        provenance = _provenance(self.setup, self.copy)
        provenance["firmware"]["isolation"] = sorted({m for link in self.links.values() if link.guarded is not None
                                                      for m in link.guarded.measures})
        if result is not None and result.provenance is not None:  # the run's own record (design section 14)
            result.provenance = dataclasses.replace(result.provenance, firmware=dict(provenance["firmware"]))
        if result is not None and self.model is not None:
            mark_external_programs(getattr(result, "pipeline", None), self.model.ModelTag, self.setup, provenance)
        series = run.series.series() if run is not None else {"time_s": np.array([])}
        return ClosedLoopResult(result if error is None else None, series, error, self.copy,
                                run.limits if run is not None else {}, run.dropped if run is not None else 0,
                                run.unwritten if run is not None else 0, outputs, time.monotonic() - started,
                                provenance)


def run_closed_loop(setup: ClosedLoopSetup, on_progress: Callable | None = None,
                    should_cancel: Callable[[], bool] | None = None) -> ClosedLoopResult:
    """Runs ``setup`` with the scenario's own flight software. A firmware
    failure is :attr:`ClosedLoopResult.error`; a setup that cannot run
    raises :class:`ClosedLoopError`. With ``setup.reference`` it runs the
    scenario at its own step with no firmware, and records the same
    pointing error (case RW-12's reference)."""
    from ..engine import long_run
    from ..engine.service import SimulationCancelled, SimulationService

    setup, copy_ = _prepare(setup)
    plant = _Plant(setup, copy_)
    service = SimulationService(copy_.scenario, model_base_dir=setup.model_base_dir,
                                wheel_plants={setup.spacecraft: plant}, journal=True)  # FT23-5: the run's journal
    started = time.monotonic()
    error = None
    result = None
    try:
        service.build(initialize=False)
        service.initialize()
        service.partials = long_run.PARTIALS_EVERY if on_progress else long_run.PARTIALS_NONE
        result = service.run_live(on_progress or (lambda partial, fraction: None), should_cancel=should_cancel)
    except DeviceError as exc:
        error = str(exc)
    except SimulationCancelled:
        error = "cancelled before the end"
    except Exception as exc:  # noqa: BLE001 -- the firmware's own failure is the one to report
        error = plant.failure() or f"the simulation failed: {exc}"
    finally:
        outputs, error = plant.close(error)
    return plant.result(result, error, outputs, started)


def run_with_flight_software(setup: ClosedLoopSetup, options, on_progress: Callable | None = None,
                             should_cancel: Callable[[], bool] | None = None):
    """Runs ``setup`` with the spacecraft's attitude flight software as the
    program of ``options`` (a :class:`..sil.runner.SilOptions`), in one SIL
    run with the wheel firmware (owner answer Q4). The program steps at the
    scenario's step. Returns ``(ClosedLoopResult, SilReport or None)``; a
    failure of the program or of a firmware is the result's error."""
    from ..sil.contract import SilError
    from ..sil.runner import SilCancelled, SilRunError, WheelLoop, run_sil

    setup, copy_ = _prepare(setup)
    plant = _Plant(setup, copy_)
    loop = WheelLoop({setup.spacecraft: plant}, copy_.hold_steps, setup.scenario)
    started = time.monotonic()
    error, result, report = None, None, None
    try:
        result, report = run_sil(copy_.scenario, setup.spacecraft, options, setup.model_base_dir, on_progress,
                                 should_cancel, wheel_loop=loop)
    except DeviceError as exc:
        error = str(exc)
    except SilCancelled as exc:
        error, report = "cancelled before the end", exc.report
    except SilRunError as exc:
        error, report = plant.failure() or str(exc), exc.report
    except SilError as exc:
        error = plant.failure() or str(exc)
    finally:
        outputs, error = plant.close(error)
    return plant.result(result, error, outputs, started), report


def judged_series(result: ClosedLoopResult) -> tuple[dict[str, np.ndarray], str | None]:
    """The series a case judges and the wheel they are of: the pointing
    error, and the signals of the firmware wheel that came nearest its
    speed limit under their bench names (``wheel_speed_rad_s``, ...).
    Each wheel's own series stay as ``<signal>.<wheel>``."""
    series = dict(result.series)
    nearest, worst = None, -1.0
    for name, wheel in result.wheels.items():
        speeds = series.get(f"wheel_speed_rad_s.{name}")
        if speeds is None or not speeds.size:
            continue
        fraction = float(np.nanmax(np.abs(speeds))) / wheel.speed_max_rad_s if math.isfinite(
            wheel.speed_max_rad_s) else 0.0
        if fraction > worst:
            nearest, worst = name, fraction
    if nearest is not None:
        series.update({signal: series[f"{signal}.{nearest}"] for signal in WHEEL_SIGNALS})
    return series, nearest


def as_bench(result: ClosedLoopResult):
    """``result`` as a :class:`.bench.BenchResult`, so the report and the
    page show a closed-loop case as they show a bench case (the wheel
    nearest its limit; see :func:`judged_series`)."""
    from .bench import BenchResult

    series, nearest = judged_series(result)
    wheel = result.wheels.get(nearest) if nearest is not None else None
    output = "\n".join(f"--- {name} ---\n{text}" for name, text in result.program_output.items() if text)
    return BenchResult(series, result.error, wheel or WheelLimits(0.0, math.inf, math.inf), result.steps,
                       result.dropped_steps, result.unwritten_steps, output)


def _timeouts(setup: ClosedLoopSetup):
    from ..sil.session import Timeouts

    return Timeouts(handshake_s=20.0, step_s=setup.step_timeout_s)  # [s]


def _journal(setup: ClosedLoopSetup, sensor, model) -> None:
    """The build journal's entries of the encoder and the firmware model
    (FT23-5, design section 14): each drive parameter with its source, the
    project's plant field or the drive's default, and each wheel's
    program by its SHA-256 and build key."""
    from ..engine import build_journal as journal

    if not journal.enabled():
        return

    def source(key: str) -> tuple[str, str]:
        if setup.plant_path and key in setup.plant_keys:
            return journal.FIELD, f"{setup.plant_path}.{key}"
        return journal.ENGINE_DEFAULT, f"fil.plants.wheel_drive.DriveParameters.{key}"

    kind, detail = source("encoder_counts_per_rev")
    journal.record(sensor, "clicksPerRotation", int(setup.drive.encoder_counts_per_rev), kind, detail)
    journal.record(sensor, "numRW", int(sensor.numRW), journal.ENGINE_DEFAULT, "the spacecraft's reaction wheels")
    for key, value in dataclasses.asdict(setup.drive).items():
        kind, detail = source(key)
        journal.record(model, f"drive.{key}", value, kind, detail)
    for item in setup.firmware:
        journal.record(model, f"programs[{item.wheel}]", _sha256(item.program), journal.PARAMETER,
                       f"the firmware built for {item.wheel}, build key {build_key_of(item.program) or '-'}")


def build_key_of(program: Path) -> str:
    """The build key of an app-built program: its build folder's
    ``build.json`` (``builds/<key>/``), "" for a program built elsewhere."""
    import json

    for folder in list(Path(program).parents)[:3]:
        record = folder / "build.json"
        if record.is_file():
            try:
                return str(json.loads(record.read_text(encoding="utf-8")).get("build_key", ""))
            except (OSError, ValueError):
                return ""
    return ""


def _sha256(program: Path) -> str:
    from ..hashing import file_sha256

    return file_sha256(program) if Path(program).is_file() else ""


def mark_external_programs(pipeline: dict | None, tag: str, setup: ClosedLoopSetup, provenance: dict) -> None:
    """Mark the firmware model in the run's ``pipeline.json`` record as a
    node of external programs (FT23-5, design section 14): its module gets
    ``external_programs``, one per wheel: ``wheel``, ``program_sha256``,
    ``build_key`` and ``interface``. Nothing when the run kept no record."""
    if not pipeline:
        return
    programs = provenance["firmware"]["programs"]
    for module in pipeline.get("modules", ()):
        if module.get("tag") == tag:
            module["external_programs"] = [
                {"wheel": f.wheel, "program_sha256": programs.get(f.wheel, {}).get("sha256", ""),
                 "build_key": build_key_of(f.program),
                 "interface": f"{setup.interface.kind} v{setup.interface.version}"} for f in setup.firmware]


def _provenance(setup: ClosedLoopSetup, copy_: RunCopy) -> dict:
    """What the run copy changed and what ran (design section 8.6: the
    run's provenance, under ``firmware``)."""
    from ..hashing import file_sha256

    return {"firmware": {
        "spacecraft": setup.spacecraft,
        "interface": {"kind": setup.interface.kind, "version": setup.interface.version},
        "dynamics_step_s": copy_.period_ns * 1e-9, "scenario_step_s": copy_.fsw_step_s,
        "flight_software_period_steps": copy_.hold_steps, "duration_s": copy_.duration_s,
        "programs": {f.wheel: {"path": str(f.program), "sha256": file_sha256(f.program)
                               if Path(f.program).is_file() else ""} for f in setup.firmware}}}


__all__ = ["ClosedLoopError", "ClosedLoopResult", "ClosedLoopSetup", "Firmware", "RunCopy", "as_bench",
           "estimate_run_time", "judged_series", "pointing_error_deg", "run_closed_loop", "run_copy",
           "run_with_flight_software"]
