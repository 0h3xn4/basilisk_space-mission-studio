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
"""The magnetorquer bench (slice FIL-30, design section 15.1 P2a): the
spacecraft's torque rods on a hub that cannot turn, in a magnetic field
that the case sets, driven by the user's firmware.

The Basilisk side is ``MtbEffector`` with the scenario's rods (their axes
``gtHat_B`` and largest dipoles), on a hub of 1e9 kg*m^2, as in the wheel
bench (:mod:`.bench`). The field comes from the case's profile
(``field_meas_T``, in the body frame, which is the inertial frame on the
bench) and goes to the firmware and to ``MtbEffector`` alike. One task
holds, in this order:

1. the spacecraft, with ``MtbEffector`` as its dynamic effector
   (integrates the step with the dipoles of the last step);
2. ``MtbEffector`` (writes the torque of that step, ``mtbOutMsg``);
3. the device model: it makes the firmware's inputs from the profile and
   the coils, sends one ``STEP``, runs each coil
   (:class:`.plants.mtb_drive.CoilDrive`) over the next period with the
   firmware's outputs and writes the dipoles and the field.

The firmware thus sees the state at the start of its step, and its
outputs act over the step that follows. Each step's signals are recorded,
an array element as ``name[i]``: the inputs as the firmware read them
(with the case's faults, :class:`.faults.RodFaults`) and the true field
as ``field_T``; the torque of a step is read one step
later, so the run takes one more Basilisk step than it has device steps.
A failure of the firmware ends the run with :attr:`MtbBenchResult.error`;
it never raises.

The device model is in C++ (``RodBench`` of ``cpp/firmware``, see
:mod:`.native`). The one here is for an installation without it, with the
same results.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..schema.firmware import CoilParameters
from .bench import HUB_INERTIA_KG_M2, HUB_MASS_KG, _close, _start, _timeouts
from . import native
from .device_bridge import DeviceError, DeviceLink
from .faults import RodFaults, acting_steps
from .guard import Limits
from .interfaces.magnetorquer import RODS_MAX
from .plants.mtb_drive import LIMIT_CODES, CoilDrive

DEFAULT_FIELD_T = (0.0, 3.0e-5, 0.0)  # [T] a LEO field of 30 uT along the hub's y axis
#: The profile's inputs; the bench fills the rest (the coil currents, the time and the command count).
COMMANDED = tuple(f"dipole_cmd_Am2[{i}]" for i in range(RODS_MAX)) + tuple(
    f"field_meas_T[{i}]" for i in range(3)) + ("bus_voltage_V", "temperature_degC")
FREEZE_SEQ = "freeze_cmd_seq"  # the profile's "cmd_seq" segment: the count stops (as RW-10)


@dataclass(frozen=True)
class Rods:
    """The scenario's torque rods, as ``MtbEffector`` gets them."""

    axes: tuple[tuple[float, float, float], ...]  # [-] gtHat_B of each rod
    dipole_max_Am2: tuple[float, ...]  # [A*m^2] each rod's largest dipole

    @property
    def count(self) -> int:
        return len(self.axes)


def rods_of(actuators) -> Rods:
    """The rods of the scenario's ``magnetic_torque_rod`` actuators, at
    most :data:`RODS_MAX`; ``ValueError`` when there are none or more."""
    rods = [a for a in actuators if a.kind == "magnetic_torque_rod"]
    if not 1 <= len(rods) <= RODS_MAX:
        raise ValueError(f"the magnetorquer interface drives 1 to {RODS_MAX} torque rods, not {len(rods)}")
    axes = []
    for rod in rods:
        axis = np.asarray([float(v) for v in rod.params["gtHat_B"]], dtype=float)
        norm = float(np.linalg.norm(axis))
        if axis.shape != (3,) or not norm > 0.0:
            raise ValueError(f"torque rod {rod.name!r}: gtHat_B must be a non-zero 3-vector")
        axes.append(tuple(float(v) for v in axis / norm))
    return Rods(tuple(axes), tuple(float(r.params["max_dipole_a_m2"]) for r in rods))


@dataclass
class MtbBenchSetup:
    """One bench run."""

    program: Path  # the firmware program (fil_host)
    interface: object  # fil.interfaces.Interface (magnetorquer.v1)
    rods: Rods
    device: str  # the name the firmware was built for (its HELLO)
    rate_ns: int  # [ns] the device period
    duration_s: float  # [s]
    coil: CoilParameters = field(default_factory=CoilParameters)
    commands: Callable[[float], dict] = lambda t: {}  # the profile: {input: value} at time t [s]
    seed: int = 0  # the current sensors' noise seed
    limits: Limits = field(default_factory=Limits)
    run_dir: Path | None = None
    deadline_s: float | None = None  # [s] a later OUTPUT is a dropped step; None: no deadline
    step_timeout_s: float = 10.0  # [s] no answer at all: the run fails
    link: DeviceLink | None = None  # a started link to reuse; None: a new process
    faults: tuple = ()  # the case's faults (schema.firmware.BenchFault of ROD_FAULT_KINDS; fil.faults.RodFaults)


@dataclass
class MtbBenchResult:
    """The recorded series (one value per device step, at ``time_s``), the
    error that ended the run early (None: it ran to the end), the
    program's last output and the rods."""

    series: dict[str, np.ndarray]
    error: str | None
    rods: Rods
    steps: int
    dropped_steps: int
    unwritten_steps: int
    program_output: str = ""
    measures: list[str] = field(default_factory=list)
    faults: list[dict] = field(default_factory=list)  # each fault and the steps it acted (RodFaults.rows)

    @property
    def ok(self) -> bool:
        return self.error is None


def _config(setup: MtbBenchSetup, period_ns: int) -> dict:
    """The configuration of the interface, from the coil and the rods."""
    c = setup.coil
    maxima = list(setup.rods.dipole_max_Am2) + [0.0] * (RODS_MAX - setup.rods.count)
    per_amp = [c.dipole_per_amp(m) for m in setup.rods.dipole_max_Am2] + [0.0] * (RODS_MAX - setup.rods.count)
    return {"rate_ns": period_ns, "num_rods": setup.rods.count, "dipole_per_amp_Am2_per_A": per_amp,
            "coil_resistance_ohm": c.coil_resistance_ohm, "coil_inductance_H": c.coil_inductance_H,
            "resistance_tempco_per_K": c.resistance_tempco_per_K, "current_max_A": c.current_max_A,
            "dipole_max_Am2": maxima, "pwm_frequency_hz": c.pwm_frequency_hz}


def _array(values: dict, name: str, count: int, default: float) -> list[float]:
    return [float(values.get(f"{name}[{i}]", default)) for i in range(count)]


class _Plant:
    """The coils, their current sensors and the inputs each step."""

    def __init__(self, setup: MtbBenchSetup, rng):
        self.setup = setup
        self.coils = [CoilDrive(setup.coil, m) for m in setup.rods.dipole_max_Am2]
        self.rng = rng
        self.seq = 0
        self.current_meas = [0.0] * RODS_MAX

    def noise(self) -> np.ndarray:
        """The current sensors' noise in one step, a sample for each rod."""
        return self.rng.standard_normal(len(self.coils))

    def inputs(self, time_ns: int) -> dict:
        wanted = dict(self.setup.commands(time_ns * 1e-9))
        if time_ns > 0 and not wanted.get(FREEZE_SEQ):  # a new command each step, as from flight software
            self.seq = (self.seq + 1) % 2 ** 32
        c = self.setup.coil
        return {"time_ns": time_ns, "cmd_seq": self.seq,
                "dipole_cmd_Am2": _array(wanted, "dipole_cmd_Am2", RODS_MAX, 0.0),
                "field_meas_T": [float(wanted.get(f"field_meas_T[{i}]", DEFAULT_FIELD_T[i])) for i in range(3)],
                "bus_voltage_V": float(wanted.get("bus_voltage_V", c.bus_voltage_V)),
                "coil_current_meas_A": list(self.current_meas),
                "temperature_degC": float(wanted.get("temperature_degC", c.temperature_degC))}

    def step(self, outputs: dict, values: dict, period_s: float, open_rods: set[int] = frozenset()) -> list:
        mode = int(outputs["drive_mode"])
        done = [coil.open_step() if i in open_rods else
                coil.step(mode, outputs["duty"][i], int(outputs["polarity"][i]), outputs["current_cmd_A"][i],
                          period_s, values["bus_voltage_V"], values["temperature_degC"])
                for i, coil in enumerate(self.coils)]
        noise = self.noise()
        self.current_meas = [coil.measured_current(float(n)) for coil, n in zip(self.coils, noise)] + [0.0] * (
            RODS_MAX - len(self.coils))
        return done


_HELD = {"drive_mode": 0, "duty": [0.0] * RODS_MAX, "polarity": [0] * RODS_MAX, "current_cmd_A": [0.0] * RODS_MAX,
         "status_flags": 0}


def run_mtb_bench(setup: MtbBenchSetup) -> MtbBenchResult:
    """Runs ``setup``; a firmware failure is :attr:`MtbBenchResult.error`."""
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.simulation import MtbEffector, spacecraft
    from Basilisk.utilities import SimulationBaseClass

    from ..engine.seeds import derived_seed

    period_ns = int(setup.rate_ns)
    period_s = period_ns * 1e-9
    steps = int(round(setup.duration_s / period_s))
    rods = setup.rods
    sim = SimulationBaseClass.SimBaseClass()
    process = sim.CreateNewProcess("filMtbBench")
    process.addTask(sim.CreateNewTask("filMtbBenchTask", period_ns))
    hub = spacecraft.Spacecraft()
    hub.ModelTag = "filMtbBenchHub"
    hub.hub.mHub = HUB_MASS_KG
    hub.hub.IHubPntBc_B = (np.eye(3) * HUB_INERTIA_KG_M2).tolist()
    sim.AddModelToTask("filMtbBenchTask", hub, 10)
    params = messaging.MTBArrayConfigMsgPayload()
    params.numMTB = rods.count
    params.GtMatrix_B = [a[0] for a in rods.axes] + [a[1] for a in rods.axes] + [a[2] for a in rods.axes]
    params.maxMtbDipoles = list(rods.dipole_max_Am2)
    params_msg = messaging.MTBArrayConfigMsg().write(params)
    command_payload = messaging.MTBCmdMsgPayload()
    command_msg = messaging.MTBCmdMsg().write(command_payload)
    field_payload = messaging.MagneticFieldMsgPayload()
    field_payload.magField_N = list(DEFAULT_FIELD_T)
    field_msg = messaging.MagneticFieldMsg().write(field_payload)
    effector = MtbEffector.MtbEffector()
    effector.ModelTag = "filMtbBenchRods"
    effector.mtbCmdInMsg.subscribeTo(command_msg)
    effector.mtbParamsInMsg.subscribeTo(params_msg)
    effector.magInMsg.subscribeTo(field_msg)
    hub.addDynamicEffector(effector)
    sim.AddModelToTask("filMtbBenchTask", effector, 9)

    owned = setup.link is None
    link = setup.link if not owned else DeviceLink(setup.program, setup.interface, setup.device, period_ns,
                                                   setup.limits, setup.run_dir, _timeouts(setup))
    recorder = _Recorder(steps + 1)
    plant = _Plant(setup, np.random.default_rng(derived_seed(int(setup.seed), f"filMtbBench_{setup.device}_current")))
    faults = RodFaults(setup.faults, rods.count)
    if native.there():
        error = _start(link) if owned else None
        if error is None:
            error = _run_in_cpp(setup, link, sim, effector, plant, faults, steps + 1, recorder)
        return _finish(link, owned, error, recorder, rods, faults)

    class Device(sysModel.SysModel):
        def __init__(self):
            super().__init__()
            self.ModelTag = "filMtbBenchDevice"
            self.failure: str | None = None
            self.held = dict(_HELD)

        def UpdateState(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            time_ns = int(CurrentSimNanos)
            if time_ns > 0:  # the torque of the step before, with its dipoles
                recorder.torque(list(effector.mtbOutMsg.read().mtbNetTorque_B))
            if self.failure is not None or time_ns > steps * period_ns:
                return
            try:
                self._step(time_ns)
            except DeviceError as exc:
                self.failure = str(exc)
                command_payload.mtbDipoleCmds = [0.0] * len(command_payload.mtbDipoleCmds)
                command_msg.write(command_payload, time_ns, self.moduleID)

        def _step(self, time_ns: int) -> None:
            values = plant.inputs(time_ns)  # the truth: the coils and MtbEffector get it
            seen = faults.inputs(time_ns * 1e-9, values, period_s)  # what the firmware reads
            if time_ns == 0:  # as the SIL bridge: RESET, then the first STEP at the same time
                link.reset(0, _config(setup, period_ns), seen)
            reply = link.step(time_ns, seen)
            if reply.outputs is not None:
                self.held = reply.outputs
            done = plant.step(self.held, values, period_s, faults.open_rods(time_ns * 1e-9))
            dipoles = [d.dipole_Am2 for d in done]
            command_payload.mtbDipoleCmds = dipoles + [0.0] * (len(command_payload.mtbDipoleCmds) - len(dipoles))
            command_msg.write(command_payload, time_ns, self.moduleID)
            field_payload.magField_N = values["field_meas_T"]
            field_msg.write(field_payload, time_ns, self.moduleID)
            recorder.add(time_ns, seen, self.held, reply, done, values["field_meas_T"])

    device = Device()
    sim.AddModelToTask("filMtbBenchTask", device, 5)
    error = _start(link) if owned else None
    if error is None:
        sim.InitializeSimulation()
        for k in range(1, steps + 2):  # one more step for the last step's torque
            sim.ConfigureStopTime(k * period_ns)
            sim.ExecuteSimulation()
            if device.failure is not None:
                break
        error = device.failure
    return _finish(link, owned, error, recorder, rods, faults)


def _finish(link: DeviceLink, owned: bool, error: str | None, recorder: _Recorder, rods: Rods, faults: RodFaults) -> MtbBenchResult:
    output = link.output_tail()
    measures = list(link.guarded.measures) if link.guarded is not None else []
    if owned:
        error = _close(link, error)
    return MtbBenchResult(recorder.series(), error, rods, recorder.count, recorder.dropped, recorder.unwritten, output,
                          measures, faults.rows())


#: What the model in C++ adds to each step's record for each rod.
_ROD_SIGNALS = ("coil_current_A", "coil_current_mean_A", "dipole_Am2", "coil_voltage_V", "power", "drive_limits")


def _coil_numbers(coil: CoilDrive) -> list[float]:
    """A rod for C++ (``RodBench::addRod``)."""
    p = coil.p
    return [float(v) for v in (p.coil_resistance_ohm, p.coil_inductance_H, p.resistance_tempco_per_K, p.current_max_A, p.duty_max,
                               p.current_lag_s, p.current_noise_A, p.current_step_A, coil.dipole_max_Am2, coil.dipole_per_amp)]


def _run_in_cpp(setup: MtbBenchSetup, link: DeviceLink, sim, effector, plant: _Plant, faults: RodFaults, steps: int,
                recorder: _Recorder) -> str | None:
    """The run with the device model in C++: what stopped it, or None."""
    period_ns = int(setup.rate_ns)
    signals = [f"{name}[{i}]" for i in range(setup.rods.count) for name in _ROD_SIGNALS] + [f"torque_Nm[{i}]" for i in range(3)]
    flight = native.Flight(link, _config(setup, period_ns), held=_HELD, plant=signals)
    planned = native.table([native.flat(setup.interface, "inputs", plant.inputs(k * period_ns)) for k in range(steps)])
    noise = native.table([plant.noise() for _ in range(steps)])

    device = native.module("RodBench", "filMtbBenchDevice")
    device.setLink(flight.link)
    for coil in plant.coils:
        device.addRod(_coil_numbers(coil))
    device.setInputs(native.address(planned), steps, period_ns)
    device.setNoise(native.address(noise), steps)
    device.setPlaces(native.places(flight.inputs, ("coil_current_meas_A", "field_meas_T", "bus_voltage_V", "temperature_degC")),
                     native.places(flight.outputs, ("drive_mode", "duty", "polarity", "current_cmd_A")))
    active = _set_faults(faults, flight, device, steps, period_ns)
    device.torqueInMsg.subscribeTo(effector.mtbOutMsg)
    effector.mtbCmdInMsg.subscribeTo(device.dipoleOutMsg)
    effector.magInMsg.subscribeTo(device.fieldOutMsg)
    sim.AddModelToTask("filMtbBenchTask", device, 5)
    error = native.fly(sim, flight, steps, period_ns)  # one more step for the last step's torque
    faults.count(active, flight.count("Begun"), flight.count("Recorded"))
    recorder.load(flight, period_ns, setup.rods.count, planned)
    return error


def _set_faults(faults: RodFaults, flight: native.Flight, device, steps: int, period_ns: int) -> list[np.ndarray]:
    """The faults for C++; for each, the steps in which it acts."""
    active = [acting_steps(fault, steps, period_ns) for fault in faults.faults]
    for fault, acts in zip(faults.faults, active, strict=True):
        if fault.kind == "bit_flip":
            flight.flip(fault.signal, fault.bit, acts)
        elif fault.kind == "current_bias":
            for rod in faults.rods_of(fault):
                flight.fault("Bias", f"coil_current_meas_A[{rod}]", fault.value, acts)
        elif fault.kind == "coil_open":
            for rod in faults.rods_of(fault):
                for first, end in native.spans(acts):
                    device.addOpenCoil(rod, first, end)
        else:
            for i in range(3):
                flight.fault("Off" if fault.kind == "magnetometer_off" else "Stuck", f"field_meas_T[{i}]", 0.0, acts)
    return active


class _Recorder:
    """The series, one value per device step; an array element is ``name[i]``."""

    def __init__(self, capacity: int):
        self.data: dict[str, np.ndarray] = {}
        self.capacity = capacity
        self.count = 0
        self.dropped = 0
        self.unwritten = 0

    def _put(self, k: int, name: str, value) -> None:
        if isinstance(value, (list, tuple)):
            for i, item in enumerate(value):
                self._put(k, f"{name}[{i}]", item)
            return
        if name not in self.data:
            self.data[name] = np.full(self.capacity, np.nan)
        self.data[name][k] = float(value)

    def add(self, time_ns: int, inputs: dict, outputs: dict, reply, done: list, field_T: list) -> None:
        k = self.count
        if k >= self.capacity:
            return
        row = {"time_s": time_ns * 1e-9, **{n: v for n, v in inputs.items() if n != "time_ns"}, **outputs,
               "field_T": field_T,
               "coil_current_A": [d.current_A for d in done], "coil_current_mean_A": [d.mean_current_A for d in done],
               "dipole_Am2": [d.dipole_Am2 for d in done], "coil_voltage_V": [d.voltage_V for d in done],
               "coil_power_W": sum(d.power_W for d in done),
               "drive_limits": [sum(LIMIT_CODES[n] for n in d.limits) for d in done],
               "current_limited": float(any("current" in d.limits for d in done)),
               "dropped": float(bool(reply.dropped)), "unwritten": float(bool(reply.unwritten))}
        self.dropped += bool(reply.dropped)
        self.unwritten += bool(reply.unwritten)
        if not reply.dropped:
            row.update(step_time_us=reply.execution_ns * 1e-3, round_trip_us=reply.round_trip_ns * 1e-3)
        row.update(reply.telemetry or {})
        for name, value in row.items():
            self._put(k, name, value)
        self.count += 1

    def torque(self, torque_B: list) -> None:
        """The torque of the last recorded step [N*m], from ``MtbEffector``."""
        if 0 < self.count <= self.capacity:
            self._put(self.count - 1, "torque_Nm", [float(v) for v in torque_B[:3]])

    def load(self, flight: native.Flight, period_ns: int, rods: int, planned: np.ndarray) -> None:
        """The record of a run in C++."""
        self.count, self.dropped, self.unwritten = flight.steps, flight.count("Dropped"), flight.count("Unwritten")
        record = flight.record()
        first = flight.inputs.index("field_meas_T[0]")
        plant = {f"field_T[{i}]": planned[:self.count, first + i].copy() for i in range(3)}
        for name in _ROD_SIGNALS:
            columns = [record[f"{name}[{i}]"] for i in range(rods)]
            if name == "power":
                # Python's own sum, as in :meth:`add`: it keeps what the rounding of each step loses.
                plant["coil_power_W"] = np.array([sum(powers) for powers in zip(*(c.tolist() for c in columns), strict=True)])
            else:
                plant.update({f"{name}[{i}]": column for i, column in enumerate(columns)})
        limits = [record[f"drive_limits[{i}]"].astype(int) & LIMIT_CODES["current"] for i in range(rods)]
        plant["current_limited"] = np.any(limits, axis=0).astype(float)
        self.data = flight.series(record, period_ns, [n for n in flight.inputs if n != "time_ns"] + flight.outputs, plant)
        if self.data:
            self.data.update({name: record[name] for name in (f"torque_Nm[{i}]" for i in range(3))})

    def series(self) -> dict[str, np.ndarray]:
        return {name: values[:self.count].copy() for name, values in self.data.items()}


def dipole_max(rods: Rods) -> float:
    """The largest dipole of the rods, the profile's ``dipole_max`` scale."""
    return max(rods.dipole_max_Am2) if rods.dipole_max_Am2 else math.nan
