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
"""Flies a scenario of the app with the trial's C++ ground link, without a
change to the app (README.md, "How it works"). ``PYTHONPATH`` must have
the folder of the built extension."""

from __future__ import annotations

import copy
import ctypes
from dataclasses import dataclass, field
from pathlib import Path

import Basilisk  # noqa: F401 -- the package before its parts
import groundLink
from Basilisk.architecture import messaging
from Basilisk.utilities import SimulationBaseClass
from description import STATE_FIELDS, Description, tai_ns, wheel_command

from spacemissionstudio.engine.service import SimulationService
from spacemissionstudio.fsw_export.capture import capture, read_graph
from spacemissionstudio.schema import load_scenario

APP = Path(__file__).resolve().parents[3] / "spacemissionstudio"
TEMPLATE = next((APP / "scenarios" / "templates").glob("07_*.json"))
SPACECRAFT = "sat-1"


@dataclass
class Link:
    """What a run's ground link does; the defaults only send."""

    tcp: bool = False
    port: int = 10015
    command_port: int = 0  # UDP only; 0: no commands
    interval_s: float = 0.0  # [s] between two sets of packets; 0: every step
    record: Path | None = None  # where accepted commands go
    replay: Path | None = None  # repeat this record, listen to nobody
    commands: bool = False
    wait_s: float = 0.0  # [s] for the ground tool to connect (TCP), before the run
    before_run: list = field(default_factory=list)  # called with the Run, in order, before it starts


def scenario(duration_s: float, record_interval_s: float = 0.0):
    found = load_scenario(TEMPLATE)
    found.sim_settings.duration_days = duration_s / 86400.0  # [day]
    found.sim_settings.record_interval_s = record_interval_s  # [s]
    return found


class Run:
    """One run, built and not yet flown."""

    def __init__(self, run_scenario, link: Link | None):
        self.link, self.scenario = link, copy.deepcopy(run_scenario)
        self.telemetry = self.commands = None
        dry = SimulationService(copy.deepcopy(self.scenario))
        dry.build(initialize=False)
        first = str(read_graph(dry, SPACECRAFT).fsw_models[0].ModelTag)
        if link is not None and link.commands:
            self.commands = groundLink.GroundCommands()
            self.commands.ModelTag = "groundCommands"
        self.service = SimulationService(self.scenario, simulation_class=_with_first(first, self.commands))
        self.service.build(initialize=False)
        if link is not None:
            self._connect(link)

    def _connect(self, link: Link) -> None:
        graph = read_graph(self.service, SPACECRAFT)
        handle = self.service._handles[SPACECRAFT]  # noqa: SLF001 -- a trial; the design gives the service a method
        wheels = self.scenario.spacecraft[0].actuators
        self.description = Description(capture(self.scenario, SPACECRAFT, steps=2), (wheel_command(len(wheels)),),
                                       wheel_limit_rad_s=_largest_wheel_speed(handle))
        self.telemetry = groundLink.GroundTelemetry()
        self.telemetry.ModelTag = "groundTelemetry"
        self.service.scSim.AddModelToTask(self.service.dyn_task_name, self.telemetry, -10**5)
        self.description.configure(self.telemetry, _addresses(graph, handle), round(link.interval_s * 1e9))
        if self.commands is not None:
            self.description.configure_commands(self.commands, self.telemetry)
            for model in graph.fsw_models:
                if hasattr(model, "rwAvailInMsg"):
                    model.rwAvailInMsg.subscribeTo(self.commands.rwAvailOutMsg)
            if link.record is not None:
                self.commands.recordTo(str(link.record))
            if link.replay is not None:
                self.commands.replay(str(link.replay))
        self.telemetry.open(link.tcp, link.port, link.command_port, tai_ns(self.scenario.epoch_utc))

    def fly(self, on_progress=None):
        """The results of the run."""
        self.service.initialize()
        if self.link is not None:
            for call in self.link.before_run:
                call(self)
            if self.link.wait_s and not self.telemetry.waitForGroundTool(self.link.wait_s):
                raise TimeoutError(f"no ground tool connected to port {self.link.port} in {self.link.wait_s:g} s")
        return self.service.run_live(on_progress or (lambda *_: None))


def _with_first(tag: str, module):
    """A simulation class that puts ``module`` right before the model ``tag``."""
    class Simulation(SimulationBaseClass.SimBaseClass):
        def AddModelToTask(self, TaskName, NewModel, ModelData=None, ModelPriority=-1):  # noqa: N802,N803
            if module is not None and str(getattr(NewModel, "ModelTag", "")) == tag:
                super().AddModelToTask(TaskName, module, ModelData if isinstance(ModelData, int) else ModelPriority)
            super().AddModelToTask(TaskName, NewModel, ModelData, ModelPriority)

    return Simulation


def _largest_wheel_speed(handle) -> float:
    return min(float(wheel.Omega_max) for wheel in handle.rw_state_effector.ReactionWheelData)  # [rad/s]


def _addresses(graph, handle) -> dict:
    """The addresses of each message and of the written flag in its header."""
    found: dict = {}
    for port in graph.inputs:
        container, address, _ = graph.input_container[port.name]
        found[port.name] = (address, _written_flag(container.headerPointer))
    for port in graph.outputs + graph.telemetry:
        container = graph.output_container[port.producer]
        found[port.name] = (graph.output_sizes[port.producer][0], _written_flag(container.header))
    state = handle.sc_object.scStateOutMsg
    layout = messaging.SCStatesMsgPayload.__dtype__
    found["state"] = (int(state.getPayloadAddress()), 0)
    found["state_fields"] = {name: layout.fields[name][1] for name, *_ in STATE_FIELDS}
    return found


def _written_flag(header) -> int:
    """The address of ``isWritten``, the second number of ``MsgHeader``."""
    address = int(header.this) + 8
    assert ctypes.c_int64.from_address(address).value in (0, 1)  # noqa: S101 -- a trial stops here
    return address


def differences(a, b) -> list[str]:
    """The series of two results that are not the same, bit for bit."""
    names = sorted(set(a.series) ^ set(b.series))
    for name in sorted(set(a.series) & set(b.series)):
        one, two = a.series[name], b.series[name]
        if one.time_s.tobytes() != two.time_s.tobytes() or one.data.tobytes() != two.data.tobytes():
            names.append(name)
    return names
