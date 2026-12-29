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
"""Flies template 07 of the app with the trial's C++ link to cFS, without a
change to the app (README.md, "How it works"). ``PYTHONPATH`` must have the
folder of the built extension."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import Basilisk  # noqa: F401 -- the package before its parts
import cfsTrial
from Basilisk.utilities import SimulationBaseClass

from spacemissionstudio.engine.service import SimulationService
from spacemissionstudio.fsw_export.capture import read_graph
from spacemissionstudio.schema import load_scenario

APP = Path(__file__).resolve().parents[3] / "spacemissionstudio"
TEMPLATE = next((APP / "scenarios" / "templates").glob("07_*.json"))
SPACECRAFT = "sat-1"
FIRST_PORT_ID = 0x0A02  # 0x0A01 is the monitor message
LARGEST = 768 - 16  # [octets] what CI_LAB takes, less the header
LEAP_SECONDS = 37  # [s] TAI - UTC, the number that the sample mission is built with


@dataclass
class Link:
    """What the link does; the defaults only send, as fast as the run goes."""

    command_port: int = 1234
    telemetry_port: int = 2234
    copy_port: int = 0
    set_up: bool = True
    limits: bool = False  # the monitor message for LC
    pace: bool = False
    answer_port: str = ""  # wait in each step for the echo of this port
    answer_limit_s: float = 0.5


def scenario(duration_s: float, step_s: float = 1.0):
    found = load_scenario(TEMPLATE)
    found.sim_settings.duration_days = duration_s / 86400.0  # [day]
    found.sim_settings.dynamics_task_rate_s = step_s  # [s]
    return found


def cfs_seconds(epoch_utc: str) -> int:
    """[s] the time of the sample mission (TAI from 1980-01-01) at a scenario's epoch."""
    return round((datetime.fromisoformat(epoch_utc) - datetime(1980, 1, 1)).total_seconds()) + LEAP_SECONDS


class Run:
    """One run, built and not yet flown."""

    def __init__(self, run_scenario, link: Link | None):
        self.link, self.scenario = link, copy.deepcopy(run_scenario)
        self.telemetry = self.commands = None
        self.too_large: list[str] = []
        self.ports: dict[str, tuple[int, int]] = {}  # name: message ID, size
        dry = SimulationService(copy.deepcopy(self.scenario))
        dry.build(initialize=False)
        first = str(read_graph(dry, SPACECRAFT).fsw_models[0].ModelTag)
        if link is not None:
            self.commands = cfsTrial.CfsCommands()
            self.commands.ModelTag = "cfsCommands"
        self.service = SimulationService(self.scenario, simulation_class=_with_first(first, self.commands))
        self.service.build(initialize=False)
        if link is not None:
            self._connect(link)

    def _connect(self, link: Link) -> None:
        graph = read_graph(self.service, SPACECRAFT)
        self.telemetry = cfsTrial.CfsTelemetry()
        self.telemetry.ModelTag = "cfsTelemetry"
        self.telemetry.open(link.command_port, link.telemetry_port, link.copy_port)
        self.commands.connect(self.telemetry)
        for number, (name, address, size, written) in enumerate(_ports(graph)):
            if size > LARGEST:
                self.too_large.append(f"{name} ({size} octets)")
                continue
            self.ports[name] = (FIRST_PORT_ID + number, size)
            self.telemetry.addPort(FIRST_PORT_ID + number, address, size, written)
        for model in graph.fsw_models:
            if hasattr(model, "rwAvailInMsg"):
                model.rwAvailInMsg.subscribeTo(self.commands.rwAvailOutMsg)
            if hasattr(model, "attGuidanceOutMsg"):
                self.telemetry.guidInMsg.subscribeTo(model.attGuidanceOutMsg)
        self.telemetry.pace, self.telemetry.sampleLimits = link.pace, link.limits
        if link.answer_port:
            self.telemetry.waitForAnswer(self.ports[link.answer_port][0], link.answer_limit_s)
        self.service.scSim.AddModelToTask(self.service.dyn_task_name, self.telemetry, -10**5)

    def fly(self):
        """The results of the run."""
        self.service.initialize()
        if self.link is not None and self.link.set_up:
            if not self.telemetry.setUpCfs(cfs_seconds(self.scenario.epoch_utc), 5.0):
                print("cFS does not answer; the run goes on without it")  # noqa: T201
        return self.service.run_live(lambda *_: None)


def _with_first(tag: str, module):
    """A simulation class that puts ``module`` right before the model ``tag``."""
    class Simulation(SimulationBaseClass.SimBaseClass):
        def AddModelToTask(self, TaskName, NewModel, ModelData=None, ModelPriority=-1):  # noqa: N802,N803
            if module is not None and str(getattr(NewModel, "ModelTag", "")) == tag:
                super().AddModelToTask(TaskName, module, ModelData if isinstance(ModelData, int) else ModelPriority)
            super().AddModelToTask(TaskName, NewModel, ModelData, ModelPriority)

    return Simulation


def _ports(graph) -> list[tuple[str, int, int, int]]:
    """Name, address and size of each port's message, and the address of the written flag in its header."""
    found = []
    for port in graph.inputs:
        container, address, size = graph.input_container[port.name]
        found.append((port.name, address, size, int(container.headerPointer.this) + 8))
    for port in graph.outputs + graph.telemetry:
        address, size = graph.output_sizes[port.producer]
        found.append((port.name, address, size, int(graph.output_container[port.producer].header.this) + 8))
    return found


def differences(a, b) -> list[str]:
    """The series of two results that are not the same, bit for bit."""
    names = sorted(set(a.series) ^ set(b.series))
    for name in sorted(set(a.series) & set(b.series)):
        one, two = a.series[name], b.series[name]
        if one.time_s.tobytes() != two.time_s.tobytes() or one.data.tobytes() != two.data.tobytes():
            names.append(name)
    return names
