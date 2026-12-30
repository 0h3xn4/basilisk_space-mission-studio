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

"""The Basilisk side of a SIL run (:mod:`.runner`): the bridge, a SysModel
right after a spacecraft's last flight-software module, and the reset tap,
last in the task.

The bridge is in C++ (:mod:`.native`). The one here is for an installation
from source without the extension: a run gives the same results, and its
timing has the time of Python in it (decision NP-2)."""

from __future__ import annotations

import ctypes
from functools import partial

from . import native
from .commands import CommandPlan
from .contract import PortSpec
from .session import SimulationSide
from .report import over_the_limit
from .trace import NoRecorder


def bytes_at(address: int, size: int) -> bytes:
    return ctypes.string_at(address, size)


def port_specs(graph, ports) -> list[PortSpec]:
    return [PortSpec(p.name, p.message_type, graph.message_types[p.message_type].size,
                     graph.message_types[p.message_type].hash) for p in ports]


def _bridge_step(bridge, time_ns: int) -> None:
    """One device step of the bridge: a program step, or between program
    steps (:class:`WheelLoop`) the program's last outputs again."""
    bridge.device_steps += 1
    if (bridge.device_steps - 1) % bridge.hold_steps:
        _write_held(bridge, time_ns)
    else:
        bridge._step(time_ns)


def _write_held(bridge, time_ns: int) -> None:
    """The program's last outputs into the modules' output messages, which the actuators read."""
    for (container, payload, address, size, module_id), data in zip(bridge.writers, bridge.held):
        ctypes.memmove(address, data, size)
        container.write(payload, time_ns, module_id)


def _exchange(bridge, time_ns: int) -> None:
    """One program step of the bridge: the RESET first, then the step's
    inputs out (with the boundary faults, slice SW-14), its answer
    compared with the reference, and the commands into the plant."""
    if not bridge.reset_sent:
        bridge.last_sent = ("reset", 0, bridge.reset_tap.time_ns, list(bridge.reset_tap.payloads))
        bridge.session.reset(bridge.reset_tap.time_ns, bridge.reset_tap.payloads)
        bridge.recorder.reset(bridge.reset_tap.time_ns, bridge.reset_tap.payloads)
        bridge.reset_sent = True
    inputs = [bytes_at(a, s) for a, s in bridge.inputs]
    if bridge.faults:
        if bridge.faults.skip(time_ns):
            _write_held(bridge, time_ns)
            return
        inputs = bridge.faults.inputs(time_ns, inputs)
    if bridge.pacer is not None:
        bridge.pacer.wait(time_ns)
    bridge.commands.send(bridge.session, time_ns)
    bridge.steps_sent += 1
    bridge.last_sent = ("step", bridge.steps_sent, time_ns, inputs)
    reply = bridge.session.step(time_ns, inputs)
    reference = [bytes_at(a, s) for a, s in bridge.reference]
    bridge.recorder.step(time_ns, inputs, reply, reference)
    if reply is None:
        bridge.report.dropped_steps += 1
        if len(bridge.report.first_dropped_times_s) < 20:
            bridge.report.first_dropped_times_s.append(time_ns * 1e-9)
    else:
        bridge.comparator.add(time_ns * 1e-9, reply.outputs + reply.telemetry, reference)
        _stop_if_over(bridge.stop_above, bridge.comparator.step_worst)
        bridge.round_trips.append(reply.round_trip_ns)
        bridge.executions.append(reply.execution_ns)
        outputs = bridge.faults.outputs(time_ns, reply.outputs) if bridge.faults else reply.outputs
        for i, payload in enumerate(outputs):
            if payload is not None:
                bridge.held[i] = payload
    _write_held(bridge, time_ns)


def _simulation_class(base: type, bridges: dict) -> type:
    class BridgeSimulation(base):
        """SimBaseClass that adds each bridge right after the model
        whose tag is its key in ``bridges``, at that model's priority."""

        def AddModelToTask(self, TaskName, NewModel, ModelData=None, ModelPriority=-1):  # noqa: N802,N803
            super().AddModelToTask(TaskName, NewModel, ModelData, ModelPriority)
            bridge = bridges.get(str(getattr(NewModel, "ModelTag", "")))
            if bridge is not None and bridge.pending:
                bridge.pending = False
                priority = ModelData if isinstance(ModelData, int) else ModelPriority
                super().AddModelToTask(TaskName, bridge.model, priority)

    return BridgeSimulation


def make_classes():
    """The Basilisk-side classes, defined only once Basilisk is imported:
    the bridge, the reset tap and the simulation."""
    from Basilisk.utilities import SimulationBaseClass

    simulation = partial(_simulation_class, SimulationBaseClass.SimBaseClass)
    if native.there():
        return native.NativeBridge, native.NativeResetTap, simulation
    return *_classes_in_python(), simulation


def _classes_in_python() -> tuple[type, type]:
    """The bridge and the reset tap of an installation without the C++ part (decision CFS-46)."""
    from Basilisk.architecture import messaging, sysModel

    class Unseeded(sysModel.SysModel):
        """A module without a random seed of its own. Basilisk's Monte Carlo
        draws one seed for each module that has ``RNGSeed``, in order, so a
        module of the loop that had one would change every draw after it."""

        @property
        def RNGSeed(self):  # noqa: N802 -- Basilisk's name
            raise AttributeError("a module of the SIL loop has no random seed")

    class Bridge(Unseeded):
        def __init__(self):
            super().__init__()
            self.ModelTag = "silBridge"
            self.pending = True  # not yet in the task
            self.failure: BaseException | None = None
            self.session: SimulationSide | None = None
            self.stop_above: float | None = None
            self.recorder = NoRecorder()
            self.faults = None
            self.commands = CommandPlan()
            self.declared: list = []  # the commands the program takes

        @property
        def model(self):
            """The module of the task."""
            return self

        def collect(self) -> None:
            """Each step has already put its values where the report reads them."""

        def close(self) -> None:
            """There is nothing to end."""

        def configure(self, graph, session, comparator, reset_tap, report, stop_above=None, recorder=None,
                      hold_steps: int = 1, faults=None, pacer=None, commands=None, expected_steps: int = 0):
            self.session, self.comparator, self.reset_tap, self.report = session, comparator, reset_tap, report
            self.faults = faults  # sil.faults.FaultSchedule, or None (slice SW-14)
            self.commands = commands or CommandPlan()  # sil.commands (slice SW-19)
            self.pacer = pacer  # sil.pacing.Pacer, or None: as fast as the program answers (I42-23)
            self.hold_steps = int(hold_steps)  # device steps per program step (WheelLoop); 1: every step
            self.device_steps = 0
            self.stop_above = stop_above
            self.recorder = recorder or NoRecorder()
            self.inputs = [graph.input_source[p.name] for p in graph.inputs]
            keys = [p.producer for p in graph.outputs + graph.telemetry]
            self.reference = [graph.output_sizes[k] for k in keys]
            self.writers = []
            for port in graph.outputs:
                container = graph.output_container[port.producer]
                producer = next(m for m in graph.fsw_models if graph.names[id(m)] == port.producer.split(".")[0])
                payload = getattr(messaging, f"{port.message_type}MsgPayload")()
                self.writers.append((container, payload, int(payload.this), graph.message_types[port.message_type].size,
                                     int(producer.moduleID)))
            self.held = [bytes(size) for _, _, _, size, _ in self.writers]
            self.reset_sent = False
            # What was sent last, for the failure report: ("reset" or "step", step number, time [ns], inputs)
            self.last_sent: tuple[str, int, int, list] | None = None
            self.steps_sent = 0
            self.round_trips: list[int] = []
            self.executions: list[int] = []

        def UpdateState(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            if self.session is None or self.failure is not None:
                return
            try:
                _bridge_step(self, int(CurrentSimNanos))
            except BaseException as exc:
                self.failure = exc
                raise

        def _step(self, time_ns: int) -> None:
            _exchange(self, time_ns)

    return Bridge, _reset_tap_class(Unseeded)


def _reset_tap_class(base: type) -> type:
    class ResetTap(base):
        """Last in the task: the inputs once every model has reset."""

        def __init__(self, graph):
            super().__init__()
            self.ModelTag = "silBridgeResetTap"
            self.model = self  # the module of the task
            self.graph = graph
            self.payloads: list[bytes | None] = []
            self.time_ns = 0
            self.done = False

        def Reset(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            if self.done:
                return
            self.done = True
            self.time_ns = int(CurrentSimNanos)
            for port in self.graph.inputs:
                container, address, size = self.graph.input_container[port.name]
                written = bool(container.headerPointer.isWritten)
                self.payloads.append(bytes_at(address, size) if written else None)

    return ResetTap


def _stop_if_over(limit: float | None, step_worst: tuple[float, str]) -> None:
    """Raises :class:`SilError` when the step's largest |residual| is over
    the "stop above" ``limit`` (review FSW-UX-15, slice SW-15)."""
    if limit is not None and step_worst[0] > limit:
        raise over_the_limit(limit, step_worst)
