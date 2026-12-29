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

"""A run and cFS: the settings, the connection, and how it joins the run.

The caller makes a :class:`CfsSession`, gives it to the run
(``SimulationService.cfs``) and closes it after the run::

    with CfsSession(CfsLink(), scenario) as session:
        service.cfs = session
        result = service.run()

A run without one has none of its modules. With one, the modules in C++
(``cpp/cfs/cfsModules.h``) join the run after the seeds are assigned, in two
tasks of their own: the first in a step sets the time of cFS, waits for real
time and takes the commands, the last sends the messages. Without a command
the results are the same, bit for bit. Without an answer from cFS the run
goes on, and the report says so.
"""

from __future__ import annotations

import gc
import logging
import re
from dataclasses import dataclass
from datetime import datetime

from ..ground_link import commands as ground_commands
from ..ground_link import extension
from ..schema.cfs import CfsMissionConfig
from ..schema.scenario import SimSettings
from . import control, flight_software, messages
from .control import ADDRESS, CfsStatus
from .errors import CfsError
from .report import CfsReport, CommandSeen, EventSeen, MessageSeen, Spread

_logger = logging.getLogger(__name__)

COMMAND_PORT, TELEMETRY_PORT = 1234, 2234  # of CI_LAB and TO_LAB in the sample mission
NOT_INSTALLED = ("This installation has no cFS link: its part in C++ comes with the installers for Linux and Windows. "
                 "cpp/README.md says how to build it.")
_FIRST_TASK, _LAST_TASK, _PRIORITY = "cfsCommandTask", "cfsTelemetryTask", 1000
_ACCURACY_NS = 100_000  # [ns] of simSynch: its default of 10 ms starts the steps early (CFS_PLAN.md, section 6.3)
_NO_PACE = 1.0e9  # [-] simulated seconds in a real one: no step waits
_SET_TIME_S = 5.0  # [s] for cFS to take the time of the run
_SILENT_S = 3.0  # [s] the link asks each second; no message for so long: cFS has stopped
_LARGEST_TIME_S = 2 ** 32  # [s] cFS counts its seconds in 32 bits


@dataclass(frozen=True)
class CfsLink:
    """How a run talks to cFS. This belongs to the run, not to the scenario."""

    spacecraft: str | None = None  # whose flight software; None: the only one
    command_port: int = COMMAND_PORT  # where CI_LAB listens
    telemetry_port: int = TELEMETRY_PORT  # where TO_LAB sends
    copy_port: int | None = None  # another program on this computer gets a copy of each message here
    interval_s: float | None = None  # [s] of simulated time between two messages of each port; 0: each step; None: as the scenario says
    pace: bool = True  # at real time; False: as fast as the run goes, for tests with wait_for
    wait_for: int | None = None  # each step waits until cFS sends this message ID
    wait_limit_s: float = 0.5  # [s] and at most so long
    connect_s: float = 5.0  # [s] for the first answer of cFS

    def __post_init__(self):
        ports = [port for port in (self.command_port, self.telemetry_port, self.copy_port) if port is not None]
        for port in ports:
            if not 1 <= port <= 65535:
                raise ValueError(f"port {port} is out of range (1 to 65535)")
        if len(set(ports)) != len(ports):
            raise ValueError("the ports of the link to cFS must be different")
        if self.interval_s is not None and not self.interval_s >= 0.0:
            raise ValueError("the interval between the messages must be 0 s or more")
        if not (self.wait_limit_s > 0.0 and self.connect_s > 0.0):
            raise ValueError("the time to wait for cFS must be more than 0 s")


def seconds_at(mission: CfsMissionConfig, epoch_utc: str) -> int:
    """[s] what the clock of cFS shows at the start of a run."""
    seconds = (datetime.fromisoformat(epoch_utc.replace("Z", "")) - datetime.fromisoformat(mission.epoch)).total_seconds()
    seconds += mission.leap_seconds if mission.time_scale == "TAI" else 0
    if not 0 <= seconds < _LARGEST_TIME_S:
        raise CfsError(f"cFS has no time for {epoch_utc}: it counts from {mission.epoch} in 32 bits. Choose a later "
                       "epoch" if seconds < 0 else f"cFS has no time for {epoch_utc}: it is more than 136 years after "
                       f"{mission.epoch}")
    return round(seconds)


def link_from(text: str) -> CfsLink:
    """``"127.0.0.1:1234:2234"``, as the command line takes it."""
    found = re.fullmatch(r"([^:]+):(\d+):(\d+)", text)
    if found is None:
        raise ValueError(f"{text!r} is not an address and two ports, such as {ADDRESS}:{COMMAND_PORT}:{TELEMETRY_PORT}")
    if found[1] not in (ADDRESS, "localhost"):
        raise ValueError(f"{found[1]}: cFS must run on this computer ({ADDRESS}). The app does not send to another one")
    return CfsLink(command_port=int(found[2]), telemetry_port=int(found[3]))


def spacecraft_of(scenario, name: str | None) -> str:
    """The spacecraft whose flight software is for cFS: ``name``, or the only one."""
    names = [spacecraft.name for spacecraft in scenario.spacecraft]
    if name is None and len(names) > 1:
        raise CfsError(f"the scenario has {len(names)} spacecraft. Say which one has the flight software for cFS: "
                       f"{', '.join(names)}")
    if name is not None and name not in names:
        raise CfsError(f"the scenario has no spacecraft {name}. It has {', '.join(names)}")
    return name or names[0]


def unavailable() -> str | None:
    """Why this installation has no link to cFS; None when it has one."""
    return None if extension.extension() is not None else NOT_INSTALLED


def open_bus(link: CfsLink, listen: bool = True):
    """The sockets (``CfsBus``). Not ``listen``: only to send."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture.bskLogging import BasiliskError

    reason = unavailable()
    if reason is not None:
        raise CfsError(reason)
    bus = extension.extension().CfsBus()
    try:
        bus.open(link.command_port, link.telemetry_port if listen else 0, link.copy_port or 0)
    except BasiliskError as error:
        text = str(error)
        raise CfsError(f"Port {link.telemetry_port} is in use by another program, for example a ground tool. Close it, or "
                       f"give it a copy of the messages at another port ({text})" if "in use" in text else text) from None
    return bus


class CfsSession:
    """The link of one run, from before its first step to after its last."""

    def __init__(self, link: CfsLink | None, scenario):
        """Raises :class:`CfsError` when the scenario cannot have cFS or the ports are in use."""
        self.link = link or CfsLink()
        self.spacecraft = spacecraft_of(scenario, self.link.spacecraft)
        config = flight_software.config_of(scenario, self.spacecraft)
        self._bases = int(config.telemetry_base, 16), int(config.command_base, 16)
        if scenario.sim_settings.duration_days > SimSettings._MAX_SINGLE_RUN_DAYS:
            raise CfsError(f"a run with cFS can be {SimSettings._MAX_SINGLE_RUN_DAYS:g} days long at most")
        self._start_s = seconds_at(config.mission, scenario.epoch_utc)
        self.bus = open_bus(self.link)
        self.status = CfsStatus(problem="The run did not start.")
        self.software: flight_software.FlightSoftware | None = None
        self._flight = self._start = self._commands = self._telemetry = None
        self._modules: list = []  # Basilisk keeps no reference
        self._pace = None  # Basilisk's simSynch, in a run at real time
        self._frozen = False  # the garbage collector leaves out what was there before the run
        self._hurried = False

    def __enter__(self) -> CfsSession:
        return self

    def __exit__(self, *_error) -> None:
        self.close()

    def close(self) -> None:
        self.bus.close()
        if self._frozen:
            self._frozen = False
            gc.unfreeze()

    # -- into the run ---------------------------------------------------------

    def attach(self, service) -> None:
        """Join the simulation that ``service`` has built and not yet initialised."""
        import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
        from Basilisk.utilities import macros

        if self._telemetry is not None:
            raise CfsError("a run with cFS cannot have segments")
        if service.ground_link is not None and service.ground_link.settings.commands:
            raise CfsError("commands can come from cFS or from a ground tool, not from both in one run")
        graph = flight_software.graph_of(service, self.spacecraft)
        self.software = flight_software.read(service, self.spacecraft, graph)
        sim = service.scSim
        period_ns = macros.sec2nano(service.scenario.sim_settings.dynamics_task_rate_s)
        sim.procList[0].addTask(sim.CreateNewTask(_FIRST_TASK, period_ns), _PRIORITY)
        sim.procList[0].addTask(sim.CreateNewTask(_LAST_TASK, period_ns), -_PRIORITY)
        self._flight = self._flight_software(service, graph)
        self._commands = commands = self._first_modules(service)
        self._telemetry = self._last_module(service)
        bridge = service.sil_bridges.get(self.spacecraft)
        if bridge is not None:
            bridge.take_commands_from(commands)
            self._flight.setProgram(bridge.model)
        self._modules += ground_commands.connect(service, self.spacecraft, _Connected(commands, self._flight),
                                                 service.dyn_task_name, self.software.wheels > 0)
        self._set_up()

    def _flight_software(self, service, graph):
        """What the commands act on."""
        flight = extension.extension().CfsFlightSoftware(self.software.command_base, self.software.telemetry_base)
        for module in graph.fsw_models:
            flight.addModule(module)
        for port in graph.outputs:
            flight.addOutput(*graph.output_sizes[port.producer])
        flight.setCanDisable(self.software.can_disable)
        flight.setWheels(self.software.wheels)
        for parameter in self.software.parameters:
            flight.addParameter(parameter.address)
        for command in self.software.program:
            flight.addProgramCommand(command.name, command.arguments)
        switch = service.spacecraft_handles[self.spacecraft].mode_manager
        if self.software.modes:
            flight.setModes(switch, len(switch.names))
        self._modules += [flight, *graph.fsw_models]
        return flight

    def _first_modules(self, service):
        """The time of cFS, the pace and the commands, in this order."""
        from Basilisk.simulation import simSynch

        ext, sim = extension.extension(), service.scSim
        self._start = ext.CfsStart()
        self._start.ModelTag = "CfsStart"
        commands = ext.CfsCommands()
        commands.ModelTag = "CfsCommands"
        commands.configure(self.bus, self._flight)
        sim.AddModelToTask(_FIRST_TASK, self._start, 3)
        if self.link.pace:
            pace = simSynch.ClockSynch()
            pace.ModelTag = "cfsPace"
            pace.accelFactor = 1.0  # [-]
            pace.accuracyNanos = _ACCURACY_NS
            self._pace = pace
            sim.AddModelToTask(_FIRST_TASK, pace, 2)
            self._modules.append(pace)
        sim.AddModelToTask(_FIRST_TASK, commands, 1)
        self._modules += [self._start, commands]
        return commands

    def _last_module(self, service):
        telemetry = extension.extension().CfsTelemetry()
        telemetry.ModelTag = "CfsTelemetry"
        telemetry.configure(self.bus, self._flight)
        for port in self.software.ports:
            # A step that waits for a port needs it in each step.
            interval_s = port.interval_s if self.link.interval_s is None else self.link.interval_s
            telemetry.addMessage(port.id, port.payload, port.octets, port.written,
                                 0 if port.id == self.link.wait_for else round(interval_s * 1e9))
        telemetry.setHousekeeping(1_000_000_000)
        if self.link.wait_for is not None:
            telemetry.waitForAnswer(self.link.wait_for, self.link.wait_limit_s)
        service.scSim.AddModelToTask(_LAST_TASK, telemetry)
        self._modules.append(telemetry)
        return telemetry

    def _set_up(self) -> None:
        """Before the first step: is cFS there, and does it send what the run needs. The objects that Python has by now
        stay for the whole run, so its garbage collector leaves them out: to look at them all takes 0.1 s, and a step
        would wait for it."""
        gc.collect()
        gc.freeze()
        self._frozen = True
        link = self.link
        self.status = control.status(self.bus, link.command_port, link.telemetry_port, link.connect_s)
        if self.status.connected:
            control.add_message(self.bus, self.software.command_base)
            if link.wait_for is not None:
                control.add_message(self.bus, link.wait_for)
            self._start.configure(self.bus, self._start_s, _SET_TIME_S, link.pace)
            _logger.info("%s", self.status.text())
        else:
            _logger.warning("%s The run goes on without cFS", self.status.problem)

    def hurry(self) -> None:
        """The run was cancelled: its steps do not wait for real time any more. From any thread."""
        self._hurried = True
        if self._pace is not None:
            self._pace.accelFactor = _NO_PACE

    # -- what it did ----------------------------------------------------------

    @property
    def attached(self) -> bool:
        """Whether :meth:`report` has something to say."""
        return self._telemetry is not None and self._start is not None

    def last_message(self, message_id: int) -> str:
        """The octets of the last message with this ID, as hexadecimal digits; "" when there was none. From any thread."""
        return self.bus.lastMessage(message_id)

    def silent(self) -> bool:
        """Whether cFS has stopped, from any thread."""
        return self.status.connected and self.bus.silenceS() > _SILENT_S

    def note(self, result) -> None:
        """Into the results."""
        result.cfs = self.report()

    def report(self) -> CfsReport:
        """What the link has done so far, from any thread."""
        names = self.names()
        link, status, bus, telemetry = self.link, self.status, self.bus, self._telemetry
        kinds = extension.extension().CfsTelemetry
        step, sending, module, trip = (Spread(int(found[0]), *found[1:]) for found in (
            self._commands.spread(), *(telemetry.spread(which) for which in (kinds.SendLate, kinds.TimeInModule, kinds.RoundTrip))))
        silence_s = bus.silenceS()
        return CfsReport(
            self.spacecraft, link.command_port, link.telemetry_port, status.version, status.apps, status.answer_s,
            status.problem, self._start.timeIsSet(), link.pace,
            _messages(bus.sent(), names), _messages(bus.received(), names), bus.notSent(), bus.wrongMessages(), bus.lastProblem(),
            self._flight.accepted(), self._flight.refused(), _commands(bus.commands(), self.software), _events(bus.events()),
            tuple((int(at) / 1e9, int(difference) / 1e6) for at, difference in map(str.split, bus.clock().splitlines())),
            self._commands.lateSteps(), 0 if self._hurried else self._commands.earlySteps(), step, sending, module, trip, telemetry.lateAnswers(),
            silence_s if self.silent() else None, self.software.left_out)

    def names(self) -> dict[int, str]:
        """The name of each message ID of the link."""
        first, commands = self._bases
        return {messages.ES_SEND_HOUSEKEEPING: "CFE_ES send housekeeping", messages.ES_HOUSEKEEPING: "CFE_ES housekeeping",
                messages.TO_LAB_COMMANDS: "TO_LAB commands", 0x1805: "CFE_TIME commands", 0x180D: "CFE_TIME send housekeeping",
                0x0805: "CFE_TIME housekeeping", 0x0808: "CFE_EVS event",
                commands: "SMS commands", first + messages.HOUSEKEEPING: "SMS_HK", first + messages.EVENT: "SMS_EVENT",
                first + messages.PARAMETER: "SMS_PARAMETER", **{port.id: port.name for port in self.software.ports}}

    def summary_lines(self) -> list[str]:
        """What the link has done, for a person."""
        return self.report().summary_lines() if self._telemetry is not None else []


class _Connected:
    """``GroundCommands`` for ``ground_link.commands.connect``: the message of the wheels and the list of devices."""

    def __init__(self, commands, flight):
        self.rwAvailOutMsg = commands.rwAvailOutMsg
        self.addDevice = flight.addDevice


def _messages(text: str, names: dict[int, str]) -> tuple[MessageSeen, ...]:
    return tuple(MessageSeen(int(number), names.get(int(number), ""), int(count), int(octets))
                 for number, count, octets, *_ in map(str.split, text.splitlines()))


def _commands(text: str, software) -> tuple[CommandSeen, ...]:
    found = []
    for line in text.splitlines():
        at, _, rest = line.partition(" ")
        what, _, result = rest.partition(": ")
        found.append(CommandSeen(int(at) / 1e9, what, result, flight_software.meaning(what, software)))
    return tuple(found)


def _events(text: str) -> tuple[EventSeen, ...]:
    found = []
    for line in text.splitlines():
        at, app, number, kind, words = line.split(" ", 4)
        found.append(EventSeen(int(at) / 1e9, app, int(number), messages.EVENT_KINDS.get(int(kind), kind), words))
    return tuple(found)
