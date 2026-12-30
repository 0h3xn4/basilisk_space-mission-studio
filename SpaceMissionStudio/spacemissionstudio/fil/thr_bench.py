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
"""The thrusters' bench (slice FIL-31, design section 15.1 P2b): the
spacecraft's thrusters on a hub that cannot move, their valves driven by
the user's firmware.

The Basilisk side is ``thrusterDynamicEffector`` with the scenario's
thrusters (their places ``r_B``, directions ``tHat_B`` and full thrusts
``MaxThrust``), linear on and off ramps from the valve's values and no
minimum on-time of its own, on the hub of the wheel bench (:mod:`.bench`).
The bench steps in the valve driver's timer ticks (``tick_s``), and the
device period is a whole number of them. In each device step:

1. the bench makes the firmware's inputs from the case's profile and the
   valves' position switches, and sends one ``STEP``;
2. each tick of the period, each valve (:class:`.plants.valve.ValveDrive`)
   follows its driver; when a valve's future changes, the bench writes
   each open valve's time to its close as Basilisk's on-time command
   (``THRArrayOnTimeCmdMsgPayload``);
3. Basilisk integrates the tick, the hub first, so a command acts from
   the tick it is written in.

A valve open past the step's end gets an on-time to the next step, which
writes it again. Basilisk fires for the on-time, and its ramps follow
the valve's values. Each step's signals are recorded, an array element
as ``name[i]``: the inputs as the firmware read them (with the case's faults, :class:`.faults.ValveFaults`), the
outputs, and the plant: each thruster's impulse in the step and in all,
the impulse the commands asked (in the step and in all: the commands'
on-times at full thrust), the valve's open time and its cycles, and
the force and torque on the hub (averages over the step). A failure of
the firmware shuts every valve and ends the run with
:attr:`ThrBenchResult.error`; it never raises.

The valves and the exchange are in C++ (``ValveBench`` of
``cpp/firmware``, see :mod:`.native`). The ones here are for an
installation without it, with the same results.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..schema.firmware import ValveParameters
from .bench import HUB_INERTIA_KG_M2, HUB_MASS_KG, _close, _start, _timeouts
from . import native
from .device_bridge import DeviceError, DeviceLink
from .faults import ValveFaults, acting_steps
from .guard import Limits
from .interfaces.thruster_valve import NEVER, THRUSTERS_MAX
from .plants.valve import ValveDrive, schedule

#: The profile's inputs; the bench fills the rest (the valves' switches, the time and the command count).
COMMANDED = tuple(f"on_time_cmd_s[{i}]" for i in range(THRUSTERS_MAX)) + ("bus_voltage_V",)
_HELD_S = 1e6  # [s] full thrust after the on ramp, longer than any case (see _ramps)
FREEZE_SEQ = "freeze_cmd_seq"  # the profile's "cmd_seq" segment: the count stops (as RW-10)


@dataclass(frozen=True)
class Thrusters:
    """The scenario's thrusters, as ``thrusterDynamicEffector`` gets them."""

    names: tuple[str, ...]
    places_m: tuple[tuple[float, float, float], ...]  # [m] r_B
    directions: tuple[tuple[float, float, float], ...]  # [-] tHat_B, unit vectors
    thrust_max_N: tuple[float, ...]  # [N] MaxThrust

    @property
    def count(self) -> int:
        return len(self.names)


def thrusters_of(actuators) -> Thrusters:
    """The thrusters of the scenario's ``thruster`` actuators, at most
    :data:`THRUSTERS_MAX`; ``ValueError`` when there are none or more."""
    found = [a for a in actuators if a.kind == "thruster"]
    if not 1 <= len(found) <= THRUSTERS_MAX:
        raise ValueError(f"the thruster valve interface drives 1 to {THRUSTERS_MAX} thrusters, not {len(found)}")
    places, directions = [], []
    for thruster in found:
        place = np.asarray([float(v) for v in thruster.params["r_B"]], dtype=float)
        direction = np.asarray([float(v) for v in thruster.params["tHat_B"]], dtype=float)
        norm = float(np.linalg.norm(direction))
        if place.shape != (3,) or direction.shape != (3,) or not norm > 0.0:
            raise ValueError(f"thruster {thruster.name!r}: r_B and tHat_B must be 3-vectors, tHat_B not zero")
        places.append(tuple(float(v) for v in place))
        directions.append(tuple(float(v) for v in direction / norm))
    return Thrusters(tuple(t.name for t in found), tuple(places), tuple(directions),
                     tuple(float(t.params["MaxThrust"]) for t in found))


@dataclass
class ThrBenchSetup:
    """One bench run."""

    program: Path  # the firmware program (fil_host)
    interface: object  # fil.interfaces.Interface (thruster_valve.v1)
    thrusters: Thrusters
    device: str  # the name the firmware was built for (its HELLO)
    rate_ns: int  # [ns] the device period
    duration_s: float  # [s]
    valve: ValveParameters = field(default_factory=ValveParameters)
    commands: Callable[[float], dict] = lambda t: {}  # the profile: {input: value} at time t [s]
    seed: int = 0  # unused: the valves have no noise; kept for the Monte Carlo's adapters
    limits: Limits = field(default_factory=Limits)
    run_dir: Path | None = None
    deadline_s: float | None = None  # [s] a later OUTPUT is a dropped step; None: no deadline
    step_timeout_s: float = 10.0  # [s] no answer at all: the run fails
    link: DeviceLink | None = None  # a started link to reuse; None: a new process
    faults: tuple = ()  # the case's faults (schema.firmware.BenchFault of THRUSTER_FAULT_KINDS)


@dataclass
class ThrBenchResult:
    """The recorded series (one value per device step, at ``time_s``), the
    error that ended the run early (None: it ran to the end), the
    program's last output and the thrusters."""

    series: dict[str, np.ndarray]
    error: str | None
    thrusters: Thrusters
    steps: int
    dropped_steps: int
    unwritten_steps: int
    program_output: str = ""
    measures: list[str] = field(default_factory=list)
    faults: list[dict] = field(default_factory=list)  # each fault and the steps it acted (ValveFaults.rows)

    @property
    def ok(self) -> bool:
        return self.error is None


def _config(setup: ThrBenchSetup, period_ns: int, tick_ns: int) -> dict:
    """The configuration of the interface, from the valve and the thrusters."""
    v = setup.valve
    thrust = list(setup.thrusters.thrust_max_N) + [0.0] * (THRUSTERS_MAX - setup.thrusters.count)
    return {"rate_ns": period_ns, "num_thrusters": setup.thrusters.count, "tick_ns": tick_ns, "max_thrust_N": thrust,
            "min_on_time_s": v.min_on_time_s, "open_delay_s": v.open_delay_s, "close_delay_s": v.close_delay_s,
            "on_ramp_s": v.on_ramp_s, "off_ramp_s": v.off_ramp_s, "pull_in_voltage_V": v.pull_in_voltage_V}


_SHUT = {"open_at_ns": [NEVER] * THRUSTERS_MAX, "close_at_ns": [NEVER] * THRUSTERS_MAX, "status_flags": 0}


class _Basilisk:
    """The hub and ``thrusterDynamicEffector``, stepped one tick at a time."""

    def __init__(self, thrusters: Thrusters, valve: ValveParameters, tick_ns: int, complete: bool = True):
        """``complete``: no other model comes into the task."""
        from Basilisk.architecture import messaging
        from Basilisk.simulation import spacecraft, thrusterDynamicEffector
        from Basilisk.utilities import SimulationBaseClass, simIncludeThruster

        self.sim = SimulationBaseClass.SimBaseClass()
        self.sim.CreateNewProcess("filThrBench").addTask(self.sim.CreateNewTask("filThrBenchTask", tick_ns))
        hub = self.hub = spacecraft.Spacecraft()
        hub.ModelTag = "filThrBenchHub"
        hub.hub.mHub = HUB_MASS_KG
        hub.hub.IHubPntBc_B = (np.eye(3) * HUB_INERTIA_KG_M2).tolist()
        self.sim.AddModelToTask("filThrBenchTask", hub, 30)  # integrates the tick before the command is read
        factory = simIncludeThruster.thrusterFactory()
        for place, direction, thrust in zip(thrusters.places_m, thrusters.directions, thrusters.thrust_max_N):
            factory.create("Blank_Thruster", list(place), list(direction), MaxThrust=float(thrust), MinOnTime=0.0)
        self.effector = thrusterDynamicEffector.ThrusterDynamicEffector()
        self.effector.ModelTag = "filThrBenchThrusters"
        factory.addToSpacecraft(self.effector.ModelTag, self.effector, hub)
        for k in range(thrusters.count):  # by index: SWIG's iterator over thrusterData crashes when it is freed
            _ramps(thrusterDynamicEffector, self.effector.thrusterData[k], valve)
        self.sim.AddModelToTask("filThrBenchTask", self.effector, 20)
        self.payload = messaging.THRArrayOnTimeCmdMsgPayload()
        self.message = messaging.THRArrayOnTimeCmdMsg()
        self.effector.cmdsInMsg.subscribeTo(self.message)
        self.outputs = [self.effector.thrusterOutMsgs[k] for k in range(thrusters.count)]
        self.slots = len(self.payload.OnTimeRequest)
        if complete:
            self.sim.InitializeSimulation()

    def command(self, on_times_s: list[float], time_ns: int) -> None:
        self.payload.OnTimeRequest = list(on_times_s) + [0.0] * (self.slots - len(on_times_s))
        self.message.write(self.payload, time_ns)

    def step_to(self, time_ns: int) -> list[float]:
        """Runs to ``time_ns``; each thruster's thrust factor [-] then."""
        self.sim.ConfigureStopTime(time_ns)
        self.sim.ExecuteSimulation()
        return [float(out.read().thrustFactor) for out in self.outputs]


def _ramps(module, data, valve: ValveParameters) -> None:
    """Linear on and off ramps of ``valve`` on one thruster (none for 0 s).

    The on ramp gets a second point, far away at full thrust. Without it,
    Basilisk (2.12.0 and 2.13.0) keeps its place in the ramp from the last
    time inside it. A second look at the same time then finds the thrust of
    that place again, and a pulse loses up to 7 % (decision B213-8)."""
    for attribute, points in (("ThrusterOnRamp", ((valve.on_ramp_s, 1.0), (valve.on_ramp_s + _HELD_S, 1.0))),
                              ("ThrusterOffRamp", ((valve.off_ramp_s, 0.0),))):
        if points[0][0] <= 0.0:
            continue
        pairs = []
        for seconds, factor in points:
            pair = module.THRTimePair()
            pair.TimeDelta, pair.ThrustFactor, pair.IspFactor = float(seconds), factor, factor
            pairs.append(pair)
        setattr(data, attribute, module.ThrusterTimeVector(pairs))


class _Plant:
    """The valves, the profile's inputs and the sums of a step."""

    def __init__(self, setup: ThrBenchSetup, tick_ns: int, ticks: int):
        self.setup = setup
        self.tick_ns, self.ticks = tick_ns, ticks
        self.valves = [ValveDrive.of(setup.valve, tick_ns * 1e-9) for _ in range(setup.thrusters.count)]
        self.seq = 0
        self.bus_V = setup.valve.bus_voltage_V
        self.total = [0.0] * setup.thrusters.count
        thrust = np.asarray(setup.thrusters.thrust_max_N)[:, None]
        directions = np.asarray(setup.thrusters.directions)
        self.force = thrust * directions  # [N] each thruster's full force on the hub
        self.torque = np.cross(np.asarray(setup.thrusters.places_m), self.force)  # [N*m] about B

    def inputs(self, time_ns: int) -> dict:
        wanted = dict(self.setup.commands(time_ns * 1e-9))
        if time_ns > 0 and not wanted.get(FREEZE_SEQ):  # a new command each step, as from flight software
            self.seq = (self.seq + 1) % 2 ** 32
        self.bus_V = float(wanted.get("bus_voltage_V", self.setup.valve.bus_voltage_V))
        states = [int(v.open) for v in self.valves] + [0] * (THRUSTERS_MAX - len(self.valves))
        return {"time_ns": time_ns, "cmd_seq": self.seq,
                "on_time_cmd_s": [float(wanted.get(f"on_time_cmd_s[{i}]", 0.0)) for i in range(THRUSTERS_MAX)],
                "valve_state": states, "bus_voltage_V": self.bus_V}

    def run_step(self, basilisk: _Basilisk, start_tick: int, outputs: dict, stuck: dict[int, str]) -> dict:
        """The step's ticks with the firmware's ``outputs``; the plant's
        signals of the step."""
        period_ns = self.ticks * self.tick_ns
        spans = [schedule(int(outputs["open_at_ns"][i]), int(outputs["close_at_ns"][i]), period_ns, self.tick_ns)
                 for i in range(len(self.valves))]
        pull_in = self.bus_V >= self.setup.valve.pull_in_voltage_V
        horizon = start_tick + self.ticks + self.valves[0].close_delay + 1 if self.valves else 0
        tick_s = self.tick_ns * 1e-9
        impulse = np.zeros(len(self.valves))
        open_ticks = [0] * len(self.valves)
        for j in range(self.ticks):
            k = start_tick + j
            changed = [valve.tick(k, first <= j < end, pull_in, stuck.get(i))
                       for i, (valve, (first, end)) in enumerate(zip(self.valves, spans))]
            if j == 0 or any(changed):
                basilisk.command([v.on_ticks(k, horizon) * tick_s for v in self.valves], k * self.tick_ns)
            factors = np.asarray(basilisk.step_to(k * self.tick_ns))
            impulse += factors * np.asarray(self.setup.thrusters.thrust_max_N) * tick_s
            for i, valve in enumerate(self.valves):
                open_ticks[i] += valve.open
        self.total = [t + float(i) for t, i in zip(self.total, impulse)]
        duration = self.ticks * tick_s
        fraction = impulse / (np.asarray(self.setup.thrusters.thrust_max_N) * duration)
        return {"impulse_Ns": [float(v) for v in impulse], "impulse_total_Ns": list(self.total),
                "valve_open_s": [n * tick_s for n in open_ticks], "valve_cycles": [v.cycles for v in self.valves],
                "force_N": [float(v) for v in fraction @ self.force], "torque_Nm": [float(v) for v in fraction @ self.torque]}


def run_thr_bench(setup: ThrBenchSetup) -> ThrBenchResult:
    """Runs ``setup``; a firmware failure is :attr:`ThrBenchResult.error`."""
    period_ns = int(setup.rate_ns)
    tick_ns = round(setup.valve.tick_s * 1e9)
    if tick_ns <= 0 or period_ns % tick_ns:
        return ThrBenchResult({}, f"the device period ({period_ns} ns) is not a whole number of ticks "
                                  f"({tick_ns} ns)", setup.thrusters, 0, 0, 0)
    ticks = period_ns // tick_ns
    steps = int(round(setup.duration_s * 1e9 / period_ns))
    basilisk = _Basilisk(setup.thrusters, setup.valve, tick_ns, complete=not native.there())
    owned = setup.link is None
    link = setup.link if not owned else DeviceLink(setup.program, setup.interface, setup.device, period_ns,
                                                   setup.limits, setup.run_dir, _timeouts(setup))
    plant = _Plant(setup, tick_ns, ticks)
    faults = ValveFaults(setup.faults, setup.thrusters.count)
    recorder = _Recorder(steps)
    error = _start(link) if owned else None
    if native.there():
        if error is None:
            error = _run_in_cpp(setup, link, basilisk, plant, faults, steps, recorder)
        return _finish(link, owned, error, recorder, setup.thrusters, faults)
    held = dict(_SHUT)
    asked = [0.0] * setup.thrusters.count  # [N*s] the impulse the commands asked so far
    for k in range(steps if error is None else 0):
        time_ns = k * period_ns
        values = plant.inputs(time_ns)
        seen = faults.inputs(time_ns * 1e-9, values, period_ns * 1e-9)  # what the firmware reads
        try:
            if k == 0:  # as the SIL bridge: RESET, then the first STEP at the same time
                link.reset(0, _config(setup, period_ns, tick_ns), seen)
            reply = link.step(time_ns, seen)
        except DeviceError as exc:
            error = str(exc)
            plant.run_step(basilisk, k * ticks, _SHUT, faults.stuck(time_ns * 1e-9))  # the valves shut
            break
        if reply.outputs is not None:
            held = reply.outputs
        done = plant.run_step(basilisk, k * ticks, held, faults.stuck(time_ns * 1e-9))
        commanded = [f * c for f, c in zip(setup.thrusters.thrust_max_N, values["on_time_cmd_s"])]
        asked = [a + c for a, c in zip(asked, commanded)]
        recorder.add(time_ns, seen, held, reply, {**done, "impulse_cmd_Ns": commanded, "impulse_cmd_total_Ns": asked})
    return _finish(link, owned, error, recorder, setup.thrusters, faults)


def _finish(link: DeviceLink, owned: bool, error: str | None, recorder: _Recorder, thrusters: Thrusters,
            faults: ValveFaults) -> ThrBenchResult:
    output = link.output_tail()
    measures = list(link.guarded.measures) if link.guarded is not None else []
    if owned:
        error = _close(link, error)
    return ThrBenchResult(recorder.series(), error, thrusters, recorder.count, recorder.dropped, recorder.unwritten, output,
                          measures, faults.rows())


#: What the model in C++ adds to each step's record for each thruster.
_VALVE_SIGNALS = ("impulse_Ns", "open_ticks", "valve_cycles")


def _run_in_cpp(setup: ThrBenchSetup, link: DeviceLink, basilisk: _Basilisk, plant: _Plant, faults: ValveFaults, steps: int,
                recorder: _Recorder) -> str | None:
    """The run with the valves and the exchange in C++: what stopped it, or None."""
    period_ns, count = int(setup.rate_ns), setup.thrusters.count
    signals = [f"{name}[{i}]" for i in range(count) for name in _VALVE_SIGNALS]
    flight = native.Flight(link, _config(setup, period_ns, plant.tick_ns), held=_SHUT, plant=signals)
    planned = native.table([native.flat(setup.interface, "inputs", plant.inputs(k * period_ns)) for k in range(steps)])

    bench = native.module("ValveBench", "filThrBenchValves")
    bench.setLink(flight.link)
    for thrust, output in zip(setup.thrusters.thrust_max_N, basilisk.outputs, strict=True):
        bench.addThruster(float(thrust), native.message_address(output, "thrustFactor"))
    bench.setValves(plant.valves[0].open_delay, plant.valves[0].close_delay, float(setup.valve.pull_in_voltage_V))
    bench.setInputs(native.address(planned), steps, plant.tick_ns, plant.ticks)
    bench.setPlaces(native.places(flight.inputs, ("valve_state", "bus_voltage_V")),
                    native.places(flight.outputs, ("open_at_ns", "close_at_ns")))
    active = [acting_steps(fault, steps, period_ns) for fault in faults.faults]
    for fault, acts in zip(faults.faults, active, strict=True):
        if fault.kind == "bit_flip":
            flight.flip(fault.signal, fault.bit, acts)
            continue
        for valve in range(count) if fault.unit is None else (fault.unit,):
            for first, end in native.spans(acts):
                bench.addStuckValve(valve, fault.kind == "valve_stuck_open", first, end)
    end = native.module("ValveBenchEnd", "filThrBenchEnd")
    end.setBench(bench)
    basilisk.effector.cmdsInMsg.subscribeTo(bench.onTimeOutMsg)
    basilisk.sim.AddModelToTask("filThrBenchTask", bench, 40)  # before the hub, so that a command acts from its tick
    basilisk.sim.AddModelToTask("filThrBenchTask", end, 5)
    error = native.fly(basilisk.sim, flight, steps * plant.ticks - 1, plant.tick_ns)
    faults.count(active, flight.count("Begun"))
    recorder.load(flight, setup, plant, planned)
    return error


def _each_step(fractions: np.ndarray, effect: np.ndarray) -> np.ndarray:
    """``effect`` of all thrusters in each step, one step at a time: a product of the whole arrays rounds in another way."""
    return np.array([fraction @ effect for fraction in fractions]).reshape(len(fractions), 3)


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

    def load(self, flight: native.Flight, setup: ThrBenchSetup, plant: _Plant, planned: np.ndarray) -> None:
        """The record of a run in C++, with the sums and the forces that :meth:`_Plant.run_step` and the loop make."""
        self.count, self.dropped, self.unwritten = flight.steps, flight.count("Dropped"), flight.count("Unwritten")
        record, units = flight.record(), range(setup.thrusters.count)
        tick_s, thrust = plant.tick_ns * 1e-9, np.asarray(setup.thrusters.thrust_max_N)
        impulse, open_ticks, cycles = (np.stack([record[f"{name}[{i}]"] for i in units], axis=1) for name in _VALVE_SIGNALS)
        fraction = impulse / (thrust * (plant.ticks * tick_s))
        first = flight.inputs.index("on_time_cmd_s[0]")
        asked = thrust * planned[:self.count, first:first + len(units)]
        made = {}
        for name, values in (("impulse_Ns", impulse), ("impulse_total_Ns", np.cumsum(impulse, axis=0)),
                             ("valve_open_s", open_ticks * tick_s), ("valve_cycles", cycles),
                             ("force_N", _each_step(fraction, plant.force)), ("torque_Nm", _each_step(fraction, plant.torque)),
                             ("impulse_cmd_Ns", asked), ("impulse_cmd_total_Ns", np.cumsum(asked, axis=0))):
            made.update({f"{name}[{i}]": values[:, i].copy() for i in range(values.shape[1])})
        self.data = flight.series(record, int(setup.rate_ns), [n for n in flight.inputs if n != "time_ns"] + flight.outputs, made)

    def series(self) -> dict[str, np.ndarray]:
        return {name: values[:self.count].copy() for name, values in self.data.items()}
