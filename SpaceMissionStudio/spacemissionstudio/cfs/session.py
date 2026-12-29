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
goes on, and the report says so. A run can write its messages down and
another one repeat them without cFS (:mod:`.record`).
"""

from __future__ import annotations

import gc
import hashlib
import logging
import re
from dataclasses import dataclass, replace
from pathlib import Path

from ..ground_link import commands as ground_commands
from ..ground_link import extension
from ..schema.scenario import SimSettings
from . import control, flight_software, messages, stored
from .control import ADDRESS, CfsStatus
from .errors import CfsError
from .interrupt import Interrupt
from .record import COMMANDS_NAME, Recorded, start as start_record
from .report import CfsReport, CommandSeen, EventSeen, MessageSeen, Spread, mode_changes

_logger = logging.getLogger(__name__)

COMMAND_PORT, TELEMETRY_PORT = 1234, 2234  # of CI_LAB and TO_LAB in the sample mission
NOT_INSTALLED = ("This installation has no cFS link: its part in C++ comes with the installers for Linux and Windows. "
                 "cpp/README.md says how to build it.")
_FIRST_TASK, _LAST_TASK, _PRIORITY = "cfsCommandTask", "cfsTelemetryTask", 1000
_ACCURACY_NS = 100_000  # [ns] of simSynch: its default of 10 ms starts the steps early (CFS_PLAN.md, section 6.3)
_NO_PACE = 1.0e9  # [-] simulated seconds in a real one: no step waits
_SET_TIME_S = 5.0  # [s] for cFS to take the time of the run
_SILENT_S = 3.0  # [s] the link asks each second; no message for so long: cFS has stopped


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
    start_plan: bool = False  # SC loads the stored commands of the plan (cfs.stored) and starts them with the run
    wait_limit_s: float = 0.5  # [s] and at most so long
    connect_s: float = 5.0  # [s] for the first answer of cFS
    record_dir: str | None = None  # the folder for the record of the run (cfs.record); None: the run writes none
    repeat: str | None = None  # a cfs_messages.txt: the run repeats its messages, needs no cFS and does not wait for real time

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
        if self.start_plan and not self.pace:
            raise ValueError("stored commands follow the clock of cFS, so the run must go at real time")

    @property
    def paced(self) -> bool:
        """Whether the run goes at real time."""
        return self.pace and self.repeat is None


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


def _repeating_bus(recorded: Recorded):
    """A ``CfsBus`` that has the messages of the record in place of the sockets."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture.bskLogging import BasiliskError

    reason = unavailable()
    if reason is not None:
        raise CfsError(reason)
    bus = extension.extension().CfsBus()
    try:
        bus.repeat(str(recorded.path))
    except BasiliskError as error:
        raise CfsError(f"{recorded.path}: {error}") from None
    return bus


class CfsSession:
    """The link of one run, from before its first step to after its last."""

    def __init__(self, link: CfsLink | None, scenario):
        """Raises :class:`CfsError` when the scenario cannot have cFS or the ports are in use."""
        self.link = link or CfsLink()
        self._repeated = Recorded(self.link.repeat) if self.link.repeat is not None else None
        self.spacecraft = spacecraft_of(scenario, self.link.spacecraft or (self._repeated.spacecraft if self._repeated else None))
        self._scenario = scenario
        self._record: Path | None = None  # the file with the messages of this run
        config = flight_software.config_of(scenario, self.spacecraft)
        self._bases = int(config.telemetry_base, 16), int(config.command_base, 16)
        if scenario.sim_settings.duration_days > SimSettings._MAX_SINGLE_RUN_DAYS:
            raise CfsError(f"a run with cFS can be {SimSettings._MAX_SINGLE_RUN_DAYS:g} days long at most")
        self._limits = stored.limits_in(scenario, self.spacecraft)
        self._cfs_decides = config.limits.decided_by == "cfs"
        self._start_s = flight_software.seconds_at(config.mission, scenario.epoch_utc)
        self.bus = open_bus(self.link) if self._repeated is None else _repeating_bus(self._repeated)
        self.status = CfsStatus(problem="The run did not start.")
        self.software: flight_software.FlightSoftware | None = None
        self._flight = self._start = self._commands = self._telemetry = None
        self._plan_runs = False
        self._modules: list = []  # Basilisk keeps no reference
        self._pace = None  # Basilisk's simSynch, in a run at real time
        self._frozen = False  # the garbage collector leaves out what was there before the run
        self._hurried = self._over = False
        self._switch = None  # between the attitude modes; None: the run has none
        self._interrupt = Interrupt(self.bus.stopRun)

    def __enter__(self) -> CfsSession:
        self._interrupt.listen()
        return self

    def __exit__(self, *_error) -> None:
        self.close()
        self._interrupt.close()  # the last: it raises KeyboardInterrupt after Ctrl+C

    def close(self) -> None:
        """The report keeps what it has; the record is whole from now on."""
        if self._plan_runs:  # its commands are not for the next run
            self._plan_runs = False
            self.bus.command(messages.SC_COMMANDS, messages.SC_STOP, "")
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
        if service.ground_link is not None and (service.ground_link.settings.commands or service.ground_link.settings.repeat):
            raise CfsError("commands can come from cFS or from a ground tool, not from both in one run")
        graph = flight_software.graph_of(service, self.spacecraft)
        self.software = flight_software.read(service, self.spacecraft, graph)
        if self._repeated is not None:
            self._repeated.check(self.software)
        sim = service.scSim
        period_ns = macros.sec2nano(service.scenario.sim_settings.dynamics_task_rate_s)
        sim.procList[0].addTask(sim.CreateNewTask(_FIRST_TASK, period_ns), _PRIORITY)
        sim.procList[0].addTask(sim.CreateNewTask(_LAST_TASK, period_ns), -_PRIORITY)
        self._check_limits(service.scenario.sim_settings.dynamics_task_rate_s)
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

    def _check_limits(self, step_s: float) -> None:
        """Whether this run can send LC what the mode changes look at."""
        if not self._cfs_decides:
            return
        if not self.software.modes:
            raise CfsError("cfs.limits.decided_by is cfs, but the user's own program has the modes in this run")
        steps = self._limits.sample_s / step_s
        if abs(steps - round(steps)) > 1e-6 * steps or round(steps) < 1:
            raise CfsError(f"cfs.limits.sample_s is {self._limits.sample_s:g} s. It must be a multiple of the step of the run, "
                           f"{step_s:g} s")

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
            switch.decides = not self._cfs_decides
            self._switch = switch
        self._modules += [flight, *graph.fsw_models]
        return flight

    def _first_modules(self, service):
        """The time of cFS, the pace and the commands, in this order."""
        import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
        from Basilisk.simulation import simSynch

        ext, sim = extension.extension(), service.scSim
        self._start = ext.CfsStart()
        self._start.ModelTag = "CfsStart"
        commands = ext.CfsCommands()
        commands.ModelTag = "CfsCommands"
        commands.configure(self.bus, self._flight)
        sim.AddModelToTask(_FIRST_TASK, self._start, 3)
        if self.link.paced:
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
        if self._switch is not None:
            telemetry.setMonitor(round(self._limits.sample_s * 1e9), len(self._limits.limits) if self._cfs_decides else 0)
        if self.link.wait_for is not None:
            telemetry.waitForAnswer(self.link.wait_for, self.link.wait_limit_s)
        service.scSim.AddModelToTask(_LAST_TASK, telemetry)
        self._modules.append(telemetry)
        return telemetry

    def _set_up(self) -> None:
        """Before the first step: is cFS there, and does it send what the run needs. The objects that Python has by now
        stay for the whole run, so its garbage collector leaves them out: to look at them all takes 0.1 s, and a step
        would wait for it."""
        link = self.link
        if self._repeated is not None:
            self.status = self._repeated.status
            self._start.configure(self.bus, self._start_s, _SET_TIME_S, False)
            return
        gc.collect()
        gc.freeze()
        self._frozen = True
        self.status = control.status(self.bus, link.command_port, link.telemetry_port, link.connect_s)
        if link.record_dir is not None:
            self._record = start_record(link.record_dir, self._scenario, self.software, self.status)
            self.bus.recordTo(str(self._record))
        if self.status.connected:
            control.add_message(self.bus, self.software.command_base)
            if link.wait_for is not None:
                control.add_message(self.bus, link.wait_for)
            if link.pace and (self._cfs_decides or link.start_plan):
                control.add_message(self.bus, messages.SC_WAKEUP)
                self._start.startBefore(messages.SC_WAKEUP)
            if self._cfs_decides:
                control.arm_limits(self.bus, len(self._limits.limits))
            if link.start_plan:
                control.load_plan(self.bus)
                self._start.startSequence(1)
                self._plan_runs = True
            self._start.configure(self.bus, self._start_s, _SET_TIME_S, link.pace)
            _logger.info("%s", self.status.text())
        elif self._cfs_decides or link.start_plan:
            raise CfsError(f"{self.status.problem} This run needs cFS: it {'decides the mode changes' if self._cfs_decides else ''}"
                           f"{' and ' if self._cfs_decides and link.start_plan else ''}"
                           f"{'has the commands of the plan' if link.start_plan else ''}")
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
        return self._repeated is None and self.status.connected and self.bus.silenceS() > _SILENT_S

    def note(self, result) -> None:
        """Into the results, after the last step."""
        self._over = True
        result.cfs = report = self.report()
        commands = self.bus.allCommands().encode("utf-8")
        if self.link.record_dir is not None:
            try:
                (Path(self.link.record_dir) / COMMANDS_NAME).write_bytes(commands)
            except OSError as exc:
                _logger.warning("The commands of cFS were not written: %s", exc)
        if report.accepted and result.provenance is not None:
            result.provenance = replace(result.provenance, ground_commands=[
                {"spacecraft": self.spacecraft, "from": "cFS", "record": COMMANDS_NAME, "sha256": hashlib.sha256(commands).hexdigest(),
                 "count": report.accepted}])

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
            status.problem, self._start.timeIsSet(), link.paced,
            _messages(bus.sent(), names), _messages(bus.received(), names), bus.notSent(), bus.wrongMessages(), bus.lastProblem(),
            self._flight.accepted(), self._flight.refused(), _commands(bus.commands(), self.software), _events(bus.events()),
            tuple((int(at) / 1e9, int(difference) / 1e6) for at, difference in map(str.split, bus.clock().splitlines())),
            self._commands.lateSteps(), 0 if self._hurried else self._commands.earlySteps(), step, sending, module, trip, telemetry.lateAnswers(),
            silence_s if self.silent() else None, self.software.left_out, self._changes(),
            str(self._record or ""), self.bus.recordIsWhole(), **self._repeat_report())

    def _repeat_report(self) -> dict:
        """What the report says about the record that is repeated."""
        if self._repeated is None:
            return {}
        return {"repeats": str(self._repeated.path), "repeats_run_of": self._repeated.written,
                "scenario_changed": not self._repeated.is_of(self._scenario),
                "record_end_s": self.bus.recordEndNs() / 1e9, "not_reached": self.bus.notReached() if self._over else 0}

    def _changes(self) -> tuple:
        """The mode changes that LC decided, beside those that the app would have made. After the run: a step writes the
        logs of the switch."""
        if not (self._cfs_decides and self._over and self._switch is not None):
            return ()
        due, switches = list(self._switch.dueLog), self._switch.switches
        return mode_changes(self._limits, list(zip(due[::2], map(int, due[1::2]))), _events(self.bus.events()),
                            [(at, mode) for at, change, mode in switches if change == -1], max(self._switch.tLog, default=0.0))

    def names(self) -> dict[int, str]:
        """The name of each message ID of the link."""
        first, commands = self._bases
        return {messages.ES_SEND_HOUSEKEEPING: "CFE_ES send housekeeping", messages.ES_HOUSEKEEPING: "CFE_ES housekeeping",
                messages.TO_LAB_COMMANDS: "TO_LAB commands", 0x1805: "CFE_TIME commands", 0x180D: "CFE_TIME send housekeeping",
                0x0805: "CFE_TIME housekeeping", messages.EVENTS: "CFE_EVS event",
                messages.SC_WAKEUP: "SC wakeup", messages.LC_SAMPLE: "LC sample", messages.SC_COMMANDS: "SC commands", messages.LC_COMMANDS: "LC commands",
                messages.TABLE_COMMANDS: "CFE_TBL commands",
                commands: "SMS commands", first + messages.HOUSEKEEPING: "SMS_HK", first + messages.MONITOR: "SMS_MONITOR",
                first + messages.EVENT: "SMS_EVENT",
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
