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
"""The sensor bench (slice FIL-32, design section 15.1 P2c to P2f): the
spacecraft's sensors of one kind, read by the user's firmware, on a body
whose motion and surroundings the case sets.

There is no spacecraft dynamics: the bench writes the truth into
Basilisk's messages each device step and the sensor modules sample it.
The truth is a body that starts aligned with the inertial frame and
turns at the case's body rate (``rate_rad_s``), exactly over each step;
the acceleration at B (``accel_m_s2``), the Sun's direction (``sun_N``),
the magnetic field (``field_N_T``) and the light (``illumination``) come
from the profile too (:data:`..schema.firmware.SENSOR_TRUTH_SIGNALS`).
In each step:

1. the bench writes the spacecraft's state, the Sun, the shadow and the
   field at the step's time; the sensor modules sample them;
2. the sensor's kit (:mod:`.sensors`) makes the firmware's inputs from
   the modules' outputs, and the case's faults change them
   (:class:`.faults.SensorFaults`);
3. the firmware gets one ``STEP``, and the kit compares its outputs with
   the truth of that time.

Each step's signals are recorded, an array element as ``name[i]``: the
inputs as the firmware read them, its outputs, the truth and the errors.
A failure of the firmware ends the run with
:attr:`SensorBenchResult.error`; it never raises.

In a kit with ``open_loop``, nothing that the firmware does acts on what
it reads. Its Basilisk run then comes first, and the exchange of all
steps is one call in C++ (:meth:`.native.Flight`). An installation without
the part in C++ goes step by step, as the other kits do, with the same
results.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .bench import _close, _start, _timeouts
from . import native
from .device_bridge import DeviceError, DeviceLink
from .faults import SensorFaults, acting_steps
from .guard import Limits
from .sensors.geometry import ORBIT_RADIUS_M, SUN_DISTANCE_M

DEFAULT_SUN_N = (1.0, 0.0, 0.0)
DEFAULT_FIELD_N_T = (0.0, 3.0e-5, 0.0)  # [T]


@dataclass(frozen=True)
class SensorSet:
    """The scenario's sensors of one kind (their ``SensorConfig``)."""

    kind: str
    sensors: tuple

    @property
    def count(self) -> int:
        return len(self.sensors)


def sensors_of(kind: str, maximum: int, sensors) -> SensorSet:
    """The scenario's sensors of ``kind``, 1 to ``maximum``; ``ValueError``
    when there are none or more."""
    found = tuple(s for s in sensors if s.kind == kind)
    if not 1 <= len(found) <= maximum:
        raise ValueError(f"the interface reads 1 to {maximum} {kind.replace('_', ' ')}(s), not {len(found)}")
    return SensorSet(kind, found)


@dataclass
class Truth:
    """The body's motion and surroundings at one step."""

    dcm_BN: np.ndarray  # [-] inertial to body
    omega_B: np.ndarray  # [rad/s]
    accel_B: np.ndarray  # [m/s^2] the acceleration at B, not gravity
    sun_N: np.ndarray  # [-] unit vector
    field_N: np.ndarray  # [T]
    illumination: float  # [-] 1 lit, 0 in shadow
    q_sign: float  # [-] -1 flips the star tracker's quaternion
    dv_B: np.ndarray = field(default_factory=lambda: np.zeros(3))  # [m/s] accumulated in the body frame
    wanted: dict = field(default_factory=dict)  # the profile's values at this step, by signal

    @property
    def sun_B(self) -> np.ndarray:
        return self.dcm_BN @ self.sun_N

    @property
    def field_B(self) -> np.ndarray:
        return self.dcm_BN @ self.field_N


def _vector(wanted: dict, name: str, default) -> np.ndarray:
    return np.asarray([float(wanted.get(f"{name}[{i}]", default[i])) for i in range(3)])


def turned(dcm_BN: np.ndarray, omega_B: np.ndarray, dt: float) -> np.ndarray:
    """``dcm_BN`` after turning at ``omega_B`` for ``dt``: exp(-[w x] dt) C."""
    angle = float(np.linalg.norm(omega_B)) * dt
    if angle == 0.0:
        return dcm_BN.copy()
    e = omega_B / np.linalg.norm(omega_B)
    cross = np.array([[0.0, -e[2], e[1]], [e[2], 0.0, -e[0]], [-e[1], e[0], 0.0]])
    rotation = np.eye(3) - math.sin(angle) * cross + (1.0 - math.cos(angle)) * cross @ cross
    return rotation @ dcm_BN


class Kinematics:
    """The truth, step by step, from the profile."""

    def __init__(self, commands: Callable[[float], dict]):
        self.commands = commands
        self.truth: Truth | None = None

    def at(self, t: float, dt: float) -> Truth:
        wanted = dict(self.commands(t))
        sun = _vector(wanted, "sun_N", DEFAULT_SUN_N)
        norm = float(np.linalg.norm(sun))
        sun = sun / norm if norm > 0.0 else np.asarray(DEFAULT_SUN_N)
        if self.truth is None:
            dcm, dv = np.eye(3), np.zeros(3)
        else:
            dcm = turned(self.truth.dcm_BN, self.truth.omega_B, dt)
            dv = self.truth.dv_B + _vector(wanted, "accel_m_s2", (0.0, 0.0, 0.0)) * dt  # over the period to t
        self.truth = Truth(dcm, _vector(wanted, "rate_rad_s", (0.0, 0.0, 0.0)),
                           _vector(wanted, "accel_m_s2", (0.0, 0.0, 0.0)), sun,
                           _vector(wanted, "field_N_T", DEFAULT_FIELD_N_T),
                           float(wanted.get("illumination", 1.0)), float(wanted.get("q_sign", 1.0)), dv, wanted)
        return self.truth


class Links:
    """The truth's Basilisk messages, written each step."""

    def __init__(self):
        from Basilisk.architecture import messaging

        self.state_payload, self.state = messaging.SCStatesMsgPayload(), messaging.SCStatesMsg()
        self.sun_payload, self.sun = messaging.SpicePlanetStateMsgPayload(), messaging.SpicePlanetStateMsg()
        self.eclipse_payload, self.eclipse = messaging.EclipseMsgPayload(), messaging.EclipseMsg()
        self.field_payload, self.field = messaging.MagneticFieldMsgPayload(), messaging.MagneticFieldMsg()

    def write(self, truth: Truth, time_ns: int) -> None:
        from Basilisk.utilities import RigidBodyKinematics as rbk

        place = np.array([ORBIT_RADIUS_M, 0.0, 0.0])
        s = self.state_payload
        s.r_BN_N, s.sigma_BN = list(place), list(rbk.C2MRP(truth.dcm_BN))
        s.omega_BN_B, s.nonConservativeAccelpntB_B = list(truth.omega_B), list(truth.accel_B)
        s.TotalAccumDVBdy = s.TotalAccumDV_BN_B = list(truth.dv_B)
        self.state.write(s, time_ns)
        self.sun_payload.PositionVector = list(place + SUN_DISTANCE_M * truth.sun_N)
        self.sun.write(self.sun_payload, time_ns)
        self.eclipse_payload.illuminationFactor = truth.illumination
        self.eclipse.write(self.eclipse_payload, time_ns)
        self.field_payload.magField_N = list(truth.field_N)
        self.field.write(self.field_payload, time_ns)


@dataclass
class SensorBenchSetup:
    """One bench run."""

    program: Path  # the firmware program (fil_host)
    interface: object  # fil.interfaces.Interface
    sensors: SensorSet
    device: str  # the name the firmware was built for (its HELLO)
    rate_ns: int  # [ns] the device period
    duration_s: float  # [s]
    parameters: object = None  # the kit's plant parameters (schema.firmware); None: their defaults
    commands: Callable[[float], dict] = lambda t: {}  # the profile: {signal: value} at time t [s]
    seed: int = 0  # the sensors' noise seed
    limits: Limits = field(default_factory=Limits)
    run_dir: Path | None = None
    deadline_s: float | None = None  # [s] a later OUTPUT is a dropped step; None: no deadline
    step_timeout_s: float = 10.0  # [s] no answer at all: the run fails
    link: DeviceLink | None = None  # a started link to reuse; None: a new process
    faults: tuple = ()  # the case's faults (schema.firmware.BenchFault of SENSOR_FAULT_KINDS)


@dataclass
class SensorBenchResult:
    """The recorded series (one value per device step, at ``time_s``), the
    error that ended the run early (None: it ran to the end), the
    program's last output and the sensors."""

    series: dict[str, np.ndarray]
    error: str | None
    sensors: SensorSet
    steps: int
    dropped_steps: int
    unwritten_steps: int
    program_output: str = ""
    measures: list[str] = field(default_factory=list)
    faults: list[dict] = field(default_factory=list)  # each fault and the steps it acted (SensorFaults.rows)

    @property
    def ok(self) -> bool:
        return self.error is None


def kit_of(setup: SensorBenchSetup):
    """The sensor kit of the setup's interface (:mod:`.sensors`)."""
    from .sensors import kit

    return kit(setup.interface.kind)(setup.sensors, setup.parameters, setup.seed)


def run_sensor_bench(setup: SensorBenchSetup) -> SensorBenchResult:
    """Runs ``setup``; a firmware failure is :attr:`SensorBenchResult.error`."""
    from Basilisk.utilities import SimulationBaseClass

    period_ns = int(setup.rate_ns)
    period_s = period_ns * 1e-9
    steps = int(round(setup.duration_s / period_s))
    sim = SimulationBaseClass.SimBaseClass()
    sim.CreateNewProcess("filSensorBench").addTask(sim.CreateNewTask("filSensorBenchTask", period_ns))
    links = Links()
    try:
        kit = kit_of(setup)
    except ValueError as exc:  # a plant that cannot be built: the heaters' thermal model (slice FIL-34)
        return SensorBenchResult({}, str(exc), setup.sensors, 0, 0, 0)
    kit.build(sim, "filSensorBenchTask", links)
    kinematics = Kinematics(setup.commands)
    faults = SensorFaults(setup.faults, kit.fault_arrays)
    owned = setup.link is None
    link = setup.link if not owned else DeviceLink(setup.program, setup.interface, setup.device, period_ns,
                                                   setup.limits, setup.run_dir, _timeouts(setup))
    recorder = _Recorder(steps)
    error = _start(link) if owned else None
    held: dict | None = None
    prepare = getattr(kit, "prepare", None)  # a kit that writes its own messages before the modules run
    if error is None:
        first = kinematics.at(0.0, period_s)
        links.write(first, 0)
        if prepare is not None:
            prepare(first, 0, True)
        sim.InitializeSimulation()
        kinematics.truth = None
    if native.there() and getattr(kit, "open_loop", False):
        if error is None:
            error = _run_in_cpp(setup, link, sim, kit, _Motion(kinematics, links), faults, steps, recorder)
        steps = 0
    for k in range(steps if error is None else 0):
        time_ns = k * period_ns
        truth = kinematics.at(time_ns * 1e-9, period_s)
        links.write(truth, time_ns)
        if prepare is not None:
            prepare(truth, time_ns, False)
        sim.ConfigureStopTime(time_ns)
        sim.ExecuteSimulation()
        values = kit.inputs(time_ns, truth)
        seen = faults.inputs(time_ns * 1e-9, values, period_s)  # what the firmware reads
        try:
            if k == 0:  # as the SIL bridge: RESET, then the first STEP at the same time
                link.reset(0, kit.config(period_ns), seen)
            reply = link.step(time_ns, seen)
        except DeviceError as exc:
            error = str(exc)
            break
        held = reply.outputs if reply.outputs is not None else held
        recorder.add(time_ns, seen, held or {}, reply, kit.record(truth, held or {}))
    output = link.output_tail()
    measures = list(link.guarded.measures) if link.guarded is not None else []
    if owned:
        error = _close(link, error)
    return SensorBenchResult(recorder.series(), error, setup.sensors, recorder.count, recorder.dropped,
                             recorder.unwritten, output, measures, faults.rows())


@dataclass
class _Motion:
    """The truth of a run and its messages."""

    kinematics: Kinematics
    links: Links

    def at(self, time_ns: int, period_s: float) -> Truth:
        truth = self.kinematics.at(time_ns * 1e-9, period_s)
        self.links.write(truth, time_ns)
        return truth


def _run_in_cpp(setup: SensorBenchSetup, link: DeviceLink, sim, kit, motion: _Motion, faults: SensorFaults, steps: int,
                recorder: _Recorder) -> str | None:
    """The run of a kit with ``open_loop``: what stopped it, or None."""
    period_ns = int(setup.rate_ns)
    rows, seen = [], []  # each step's inputs, and the kit with the truth of that time
    for k in range(steps):
        time_ns = k * period_ns
        truth = motion.at(time_ns, period_ns * 1e-9)
        sim.ConfigureStopTime(time_ns)
        sim.ExecuteSimulation()
        rows.append(native.flat(setup.interface, "inputs", kit.inputs(time_ns, truth)))
        seen.append((copy.copy(kit), truth))
    planned = native.table(rows)
    flight = native.Flight(link, kit.config(period_ns))
    active = [acting_steps(fault, steps, period_ns) for fault in faults.faults]
    for fault, acts in zip(faults.faults, active, strict=True):
        if fault.kind == "bit_flip":
            flight.flip(fault.signal, fault.bit, acts)
            continue
        for name in kit.fault_arrays:  # a scalar, such as a sample counter, only with a fault of every element
            numbers = [n for n in flight.inputs if n.split("[")[0] == name]
            for number in numbers if fault.unit is None else [f"{name}[{fault.unit}]"] if len(numbers) > 1 else []:
                flight.fault("Off" if fault.kind == "sensor_off" else "Stuck", number, 0.0, acts)
    error = None
    try:
        with flight.failures():
            if steps:
                flight.link.fly(native.address(planned), steps, period_ns)
    except DeviceError as exc:
        error = str(exc)
    faults.count(active, flight.count("Begun"))
    recorder.load(flight, period_ns, seen)
    return error


class _Recorder:
    """The series, one value per device step; an array element is ``name[i]``."""

    def __init__(self, capacity: int):
        self.data: dict[str, np.ndarray] = {}
        self.capacity = capacity
        self.count = 0
        self.dropped = 0
        self.unwritten = 0

    def _put(self, k: int, name: str, value) -> None:
        if isinstance(value, (list, tuple, np.ndarray)):
            for i, item in enumerate(value):
                self._put(k, f"{name}[{i}]", item)
            return
        if name not in self.data:
            self.data[name] = np.full(self.capacity, np.nan)
        self.data[name][k] = float(value)

    def add(self, time_ns: int, inputs: dict, outputs: dict, reply, plant: dict) -> None:
        k = self.count
        if k >= self.capacity:
            return
        row = {"time_s": time_ns * 1e-9, **{n: v for n, v in inputs.items() if n != "time_ns"}, **outputs, **plant,
               "dropped": float(bool(reply.dropped)), "unwritten": float(bool(reply.unwritten))}
        self.dropped += bool(reply.dropped)
        self.unwritten += bool(reply.unwritten)
        if not reply.dropped:
            row.update(step_time_us=reply.execution_ns * 1e-3, round_trip_us=reply.round_trip_ns * 1e-3)
        row.update(reply.telemetry or {})
        for name, value in row.items():
            self._put(k, name, value)
        self.count += 1

    def load(self, flight: native.Flight, period_ns: int, seen: list) -> None:
        """The record of a run in C++, with what each step's kit has to it."""
        self.count, self.dropped, self.unwritten = flight.steps, flight.count("Dropped"), flight.count("Unwritten")
        self.capacity = self.count
        record = flight.record()
        answered = np.logical_or.accumulate((record["dropped"] == 0.0) & (record["unwritten"] == 0.0))  # there was an output
        for k, (kit, truth) in enumerate(seen[:self.count]):
            outputs = flight.group("outputs", record, k) if answered[k] else {}
            for name, value in kit.record(truth, outputs).items():
                self._put(k, name, value)
        kept = [n for n in flight.inputs if n != "time_ns"] + (flight.outputs if answered.any() else [])
        self.data = flight.series(record, period_ns, kept, self.data)

    def series(self) -> dict[str, np.ndarray]:
        return {name: values[:self.count].copy() for name, values in self.data.items()}
