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

"""The ground link of one run: its settings, its connections, and how it
joins the run.

The caller makes a :class:`GroundLinkSession`, gives it to the run
(``SimulationService.ground_link``) and closes it after the run::

    with GroundLinkSession(LinkSettings(port=10015)) as session:
        service.ground_link = session
        result = service.run()

A run without one is the run it always was: nothing is added. With one, two
modules in C++ join the run after the seeds are assigned, in tasks of their
own. The one that takes commands runs first in a step, the one that sends the
packets last. Without a command the results are the same, bit for bit. With
commands, the record of the run gives the same results again. A long run (``engine.long_run``) has a new
simulation for each segment; the session keeps the connections, the counters
and the clock over all of them. A Monte Carlo batch, a sweep and a solve
have no ground link.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from ..config import registry
from . import commands, extension
from .description import describe
from .model import Description, GroundLinkError, Value
from .report import LinkReport, commands_seen, decode, packets_seen

ADDRESS = "127.0.0.1"  # this computer only (decision TLM-2)
DEFAULT_PORT = 10015
TRANSPORTS = ("tcp", "udp")
#: After every other task of the simulation (engine.service, engine.landmark_navigation).
_TASK, _TASK_PRIORITY = "groundLinkTask", -1000
_COMMAND_TASK = "groundCommandTask"  # before every other task
_LOOK_S = 0.1  # [s] while waiting for the ground tool, between two looks at the cancel flag


@dataclass(frozen=True)
class LinkSettings:
    """How a run talks to the ground tool. They belong to the run, not to
    the scenario (decision GL-8)."""

    # TCP: the ground tool connects to it. UDP: the packets go to it. The next spacecraft: +1. None: no ground tool,
    # for a run that only repeats commands
    port: int | None = DEFAULT_PORT
    transport: str = "tcp"
    interval_s: float | None = None  # [s] of simulation time between two packets of each kind; 0: each step; None: as the scenario says
    wait_s: float = 60.0  # [s] TCP: the first step waits for the ground tool, at most so long; 0: do not wait
    commands: bool = False  # whether the ground tool may send commands
    command_port: int | None = None  # UDP: where the commands arrive. The next spacecraft: +1
    record_dir: str | None = None  # where the commands are recorded, each before it acts; None: only in LinkReport.record
    repeat: tuple[tuple[str, str], ...] = ()  # (spacecraft, text of a record): its commands at their steps again

    def __post_init__(self):
        if self.transport not in TRANSPORTS:
            raise ValueError(f"the ground link has no transport {self.transport!r}, only {' and '.join(TRANSPORTS)}")
        for port in (self.port, self.command_port):
            if port is not None and not 1 <= port <= 65535:
                raise ValueError(f"port {port} is out of range (1 to 65535)")
        if self.port is None and not self.repeat:
            raise ValueError("the ground link needs a port")
        if self.commands and self.transport == "udp" and self.command_port is None:
            raise ValueError("commands over UDP need a second port")
        if self.commands and self.repeat:
            raise ValueError("a run that repeats commands takes no others")
        if self.interval_s is not None and not self.interval_s >= 0.0:
            raise ValueError("the interval between the packets must be 0 s or more")
        if not self.wait_s >= 0.0:
            raise ValueError("the time to wait for the ground tool must be 0 s or more")


def settings_from(text: str) -> LinkSettings:
    """``"tcp:10015"``, ``"udp:10015"`` or, with a port for commands,
    ``"udp:10015:10025"``, as the command line takes it."""
    transport, *ports = text.split(":")
    if not (1 <= len(ports) <= 1 + (transport == "udp") and all(port.isdecimal() for port in ports)):
        raise ValueError(f"{text!r} is not a transport and a port, such as tcp:{DEFAULT_PORT}")
    return LinkSettings(int(ports[0]), transport, command_port=int(ports[1]) if len(ports) == 2 else None)


def record_name(spacecraft: str) -> str:
    """The file with the commands of ``spacecraft``."""
    from ..sil.trace import folder_name

    return f"ground_commands_{folder_name(spacecraft)}.txt"


def unavailable() -> str | None:
    """Why this installation has no ground link; None when it has one."""
    if extension.extension() is not None:
        return None
    return ("This installation has no ground link: its part in C++ comes with the installers for Linux and Windows. "
            "cpp/README.md says how to build it. The files for the ground tool can be written without it.")


class GroundLinkSession:
    """The ground link of one run, from before its first step to after its last."""

    def __init__(self, settings: LinkSettings | None = None, should_cancel: Callable[[], bool] | None = None,
                 on_waiting: Callable[[str, int], None] | None = None):
        """``on_waiting(spacecraft, port)`` is called when the run starts to
        wait for a ground tool; ``should_cancel()`` ends that wait."""
        reason = unavailable()
        if reason is not None:
            raise GroundLinkError(reason)
        self.settings = settings or LinkSettings()
        self._should_cancel, self._on_waiting = should_cancel, on_waiting
        self._links: dict[str, object] = {}  # spacecraft -> GroundLink of the extension
        self._states: dict[str, object] = {}  # spacecraft -> its CommandState
        self._described: dict[str, Description] = {}
        self._modules: list = []  # of the simulation that runs now: Basilisk keeps no reference
        self._start_now = self._closed = False

    def __enter__(self) -> GroundLinkSession:
        return self

    def __exit__(self, *_error) -> None:
        self.close()

    def start_now(self) -> None:
        """Do not wait any longer for a ground tool (from any thread)."""
        self._start_now = True

    def port_of(self, spacecraft: str) -> int | None:
        if self.settings.port is None:
            return None
        return self.settings.port + list(self._links).index(spacecraft)

    def attach(self, service) -> None:
        """Join the simulation that ``service`` has built and not yet
        initialised (``SimulationService.initialize`` calls this after the
        seeds are assigned)."""
        from Basilisk.utilities import macros

        self._modules = []
        offset_ns = round(service.mission_elapsed_offset_s * 1e9)
        sim = service.scSim
        period_ns = macros.sec2nano(service.scenario.sim_settings.dynamics_task_rate_s)
        sim.procList[0].addTask(sim.CreateNewTask(_COMMAND_TASK, period_ns), -_TASK_PRIORITY)
        sim.procList[0].addTask(sim.CreateNewTask(_TASK, period_ns), _TASK_PRIORITY)
        first = not self._links
        if first:
            self._check(service)
        for index, spacecraft in enumerate(service.spacecraft_handles):
            bridge = service.sil_bridges.get(spacecraft)
            found = describe(service, spacecraft, bridge.declared if bridge is not None else None)
            if first:
                self._links[spacecraft] = self._open(index, spacecraft, service)
                self._states[spacecraft] = self._commands(spacecraft, found.description)
                self._described[spacecraft] = found.description
            elif spacecraft not in self._described or self._described[spacecraft].identifier != found.description.identifier:
                raise GroundLinkError(f"the packets of {spacecraft} changed between two segments of the run, "
                                      "so the ground tool's file would be wrong for the rest of it")
            self._add_commands(service, spacecraft, offset_ns, bridge)
            if self.settings.port is not None:
                own = self.settings.interval_s
                module = extension.telemetry(found, self._links[spacecraft], {
                    packet.apid: round((packet.interval_s if own is None else own) * 1e9)
                    for packet in found.description.packets if packet.interval_s is not None}, offset_ns)
                sim.AddModelToTask(_TASK, module)
                self._modules.append(module)
        if first:
            self._wait()

    def _check(self, service) -> None:
        """The records are for spacecraft of this scenario."""
        for spacecraft, _ in self.settings.repeat:
            if spacecraft not in service.spacecraft_handles:
                raise GroundLinkError(f"the commands to repeat are for {spacecraft}, which is not in this scenario")

    def _commands(self, spacecraft: str, description):
        """The commands of the whole run: which there are, and the record."""
        from Basilisk.architecture.bskLogging import BasiliskError

        state = commands.state_of(description)
        state.takeCommands(self.settings.commands)
        try:
            if self.settings.commands and self.settings.record_dir is not None:
                state.recordTo(str(Path(self.settings.record_dir) / record_name(spacecraft)))
            for name, record in self.settings.repeat:
                if name == spacecraft:
                    state.repeat(record)
        except BasiliskError as error:
            self.close()
            raise GroundLinkError(f"{spacecraft}: {error}") from None
        return state

    def _add_commands(self, service, spacecraft: str, offset_ns: int, bridge) -> None:
        """The module that takes the commands, first in the step. Only in a
        run that takes or repeats some do its messages reach other modules."""
        module = extension.extension().GroundCommands()
        module.ModelTag = "GroundCommands"
        module.setLink(self._links[spacecraft], self._states[spacecraft], offset_ns)
        if self.settings.commands or any(name == spacecraft for name, _ in self.settings.repeat):
            self._modules += commands.connect(service, spacecraft, module, service.dyn_task_name, bridge is None)
        if bridge is not None:
            bridge.ground = commands.ProgramCommands(module, self._links[spacecraft])
        service.scSim.AddModelToTask(_COMMAND_TASK, module)
        self._modules.append(module)

    def _open(self, index: int, spacecraft: str, service):
        from Basilisk.architecture.bskLogging import BasiliskError

        from ..engine.time_system import tai_ns_since_1958

        link = extension.extension().GroundLink()
        link.setStart(tai_ns_since_1958(service.scenario.epoch_utc))
        if self.settings.port is None:
            return link
        port = self.settings.port + index
        command_port = self.settings.command_port + index if self.settings.command_port is not None else 0
        if max(port, command_port) > 65535:
            raise GroundLinkError(f"{spacecraft} would have the port {max(port, command_port)}, over 65535: choose a lower first port")
        limit_s = float(registry.value("ground_link.send_limit_s", service.scenario))
        try:
            link.open(self.settings.transport == "tcp", port, command_port, limit_s)
        except BasiliskError as error:
            self.close()
            raise GroundLinkError(str(error)) from None
        return link

    def _wait(self) -> None:
        """For a ground tool on each port. When none has come at the limit, the run does not start: it would
        run to its end and nobody would see it."""
        if self.settings.port is None or self.settings.transport != "tcp" or self.settings.wait_s == 0.0:
            return
        end_s = time.monotonic() + self.settings.wait_s
        for spacecraft, link in self._links.items():
            if self._on_waiting is not None and not link.connected():
                self._on_waiting(spacecraft, self.port_of(spacecraft))
            while not link.waitForGroundTool(_LOOK_S):
                if self._start_now or (self._should_cancel is not None and self._should_cancel()):
                    return
                if time.monotonic() >= end_s:
                    port = self.port_of(spacecraft)
                    self.close()
                    raise GroundLinkError(f"no ground tool connected to {ADDRESS}, port {port}, in "
                                          f"{self.settings.wait_s:g} s. Start it first, or start the run without it.")

    def connected(self) -> dict[str, bool]:
        """Whether a ground tool is connected, for each spacecraft; over UDP nobody can know, and it is True."""
        return {spacecraft: link.connected() for spacecraft, link in self._links.items()}

    def summary_lines(self) -> list[str]:
        """What each link has done, for a person."""
        return [line for report in self.reports() for line in self._lines_of(report)]

    def _lines_of(self, report: LinkReport) -> list[str]:
        lines = []
        if self.settings.port is not None:
            lines.append(f"Ground link of {report.spacecraft} ({self.settings.transport.upper()}, {ADDRESS}, port "
                         f"{report.port}): {report.packets_sent} packets sent, {report.packets_not_sent} not sent")
        for count, text in (
                (report.closed_slow, "closed the connection {} time(s): the ground tool read more slowly than the run sends"),
                (report.closed_invalid, "closed the connection {} time(s): the ground tool sent bytes that are no space "
                                        "packet"),
                (report.commands_late, "{} command(s) came after the last step and did nothing")):
            if count:
                lines.append(f"  {text.format(count)}")
        if self.settings.transport == "udp" and self.settings.port is not None:
            lines.append("  over UDP the run cannot see whether a packet arrived: compare with the sequence counts in the "
                         "ground tool")
        if self.settings.commands or report.commands_refused:
            lines.append(f"  {report.commands_accepted} command(s) accepted, {report.commands_refused} refused")
        if any(name == report.spacecraft for name, _ in self.settings.repeat):
            lines.append(f"Commands of {report.spacecraft} repeated: {report.record.count(chr(10))}"
                         + (f"; {report.commands_not_reached} are after the end of this run" if report.commands_not_reached
                            else ""))
        return lines

    def note(self, result) -> None:
        """Into the results: what the links did, and which commands took part."""
        result.ground_link = [replace(report, state="closed") for report in self.reports()]
        if result.provenance is not None:
            result.provenance = replace(result.provenance, ground_commands=[
                {"spacecraft": report.spacecraft, "record": record_name(report.spacecraft),
                 "sha256": hashlib.sha256(report.record.encode("utf-8")).hexdigest(), "count": report.record.count("\n")}
                for report in result.ground_link if report.record])

    def reports(self) -> list[LinkReport]:
        """What each link has done so far, from any thread."""
        counters = extension.extension().GroundLink
        return [LinkReport(spacecraft, self.port_of(spacecraft), link.counter(counters.PacketsSent),
                           link.counter(counters.PacketsNotSent), link.closedSlow(), link.closedInvalid(),
                           link.counter(counters.CommandsAccepted), link.counter(counters.CommandsRefused),
                           link.commandsLate(), self._states[spacecraft].notReached(), self._states[spacecraft].record(),
                           self.settings.transport if self.settings.port is not None else "",
                           self._state_of(link),
                           any(name == spacecraft for name, _ in self.settings.repeat),
                           packets_seen(description, link, self.settings.interval_s),
                           commands_seen(description, link.lastCommands()))
                for spacecraft, description in list(self._described.items()) for link in [self._links[spacecraft]]]

    def _state_of(self, link) -> str:
        if self._closed:
            return "closed"
        if self.settings.port is None:
            return "repeating"
        if self.settings.transport == "udp":
            return "sending"
        return "connected" if link.connected() else "waiting"

    def values(self, spacecraft: str, apid: int) -> list[tuple[Value, str]]:
        """The values of the last packet of ``apid``, from any thread; ``[]`` before the first."""
        packet = next(packet for packet in self._described[spacecraft].packets if packet.apid == apid)
        return decode(packet, bytes.fromhex(self._links[spacecraft].lastPacketOf(apid)))

    def close(self) -> None:
        """End the connections once the last packets have gone out."""
        self._closed = True
        for link in self._links.values():
            link.close()
        self._modules = []
