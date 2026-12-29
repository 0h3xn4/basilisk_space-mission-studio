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

A run without one is the run it always was: nothing is added. With one, a
module in C++ joins the run after the seeds are assigned, in a task of its
own that runs last in a step. It reads messages and writes none, so the
results are the same, bit for bit. A long run (``engine.long_run``) has a new
simulation for each segment; the session keeps the connections, the counters
and the clock over all of them. A Monte Carlo batch, a sweep and a solve
have no ground link.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from ..config import registry
from . import extension
from .description import describe

ADDRESS = "127.0.0.1"  # this computer only (decision TLM-2)
DEFAULT_PORT = 10015
TRANSPORTS = ("tcp", "udp")
#: After every other task of the simulation (engine.service, engine.landmark_navigation).
_TASK, _TASK_PRIORITY = "groundLinkTask", -1000
_LOOK_S = 0.1  # [s] while waiting for the ground tool, between two looks at the cancel flag


class GroundLinkError(Exception):
    """The ground link cannot be used; the text says why."""


@dataclass(frozen=True)
class LinkSettings:
    """How a run talks to the ground tool. They belong to the run, not to
    the scenario (decision GL-8)."""

    port: int = DEFAULT_PORT  # TCP: the ground tool connects to it. UDP: the packets go to it. The next spacecraft: +1
    transport: str = "tcp"
    interval_s: float = 1.0  # [s] of simulation time between two packets of a kind; 0: each step
    wait_s: float = 60.0  # [s] TCP: the first step waits for the ground tool, at most so long; 0: do not wait

    def __post_init__(self):
        if self.transport not in TRANSPORTS:
            raise ValueError(f"the ground link has no transport {self.transport!r}, only {' and '.join(TRANSPORTS)}")
        if not 1 <= self.port <= 65535:
            raise ValueError(f"port {self.port} is out of range (1 to 65535)")
        if not self.interval_s >= 0.0:
            raise ValueError("the interval between the packets must be 0 s or more")
        if not self.wait_s >= 0.0:
            raise ValueError("the time to wait for the ground tool must be 0 s or more")


@dataclass(frozen=True)
class LinkReport:
    """What the link of one spacecraft did."""

    spacecraft: str
    port: int
    packets_sent: int
    packets_not_sent: int
    closed_slow: int  # connections that ended because the ground tool was too slow
    closed_invalid: int  # and because it sent bytes that are no packet


def settings_from(text: str, wait_s: float = LinkSettings.wait_s) -> LinkSettings:
    """``"tcp:10015"`` or ``"udp:10015"``, as the command line takes it."""
    transport, separator, port = text.partition(":")
    if not (separator and port.isdecimal()):
        raise ValueError(f"{text!r} is not a transport and a port, such as tcp:{DEFAULT_PORT}")
    return LinkSettings(int(port), transport, wait_s=wait_s)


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
        self._identifiers: dict[str, int] = {}
        self._modules: list = []  # of the simulation that runs now: Basilisk keeps no reference
        self._start_now = False

    def __enter__(self) -> GroundLinkSession:
        return self

    def __exit__(self, *_error) -> None:
        self.close()

    def start_now(self) -> None:
        """Do not wait any longer for a ground tool (from any thread)."""
        self._start_now = True

    def port_of(self, spacecraft: str) -> int:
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
        sim.procList[0].addTask(sim.CreateNewTask(_TASK, period_ns), _TASK_PRIORITY)
        first = not self._links
        for index, spacecraft in enumerate(service.spacecraft_handles):
            found = describe(service, spacecraft)
            if first:
                self._links[spacecraft] = self._open(index, spacecraft, service)
                self._identifiers[spacecraft] = found.description.identifier
            elif self._identifiers.get(spacecraft) != found.description.identifier:
                raise GroundLinkError(f"the packets of {spacecraft} changed between two segments of the run, "
                                      "so the ground tool's file would be wrong for the rest of it")
            interval_ns = round(self.settings.interval_s * 1e9)
            module = extension.telemetry(found, self._links[spacecraft],
                                         {packet.apid: interval_ns for packet in found.description.packets}, offset_ns)
            sim.AddModelToTask(_TASK, module)
            self._modules.append(module)
        if first:
            self._wait()

    def _open(self, index: int, spacecraft: str, service):
        from Basilisk.architecture.bskLogging import BasiliskError

        from ..engine.time_system import tai_ns_since_1958

        port = self.settings.port + index
        if port > 65535:
            raise GroundLinkError(f"{spacecraft} would have the port {port}, over 65535: choose a lower first port")
        link = extension.extension().GroundLink()
        link.setStart(tai_ns_since_1958(service.scenario.epoch_utc))
        limit_s = float(registry.value("ground_link.send_limit_s", service.scenario))
        try:
            link.open(self.settings.transport == "tcp", port, 0, limit_s)
        except BasiliskError as error:
            self.close()
            raise GroundLinkError(str(error)) from None
        return link

    def _wait(self) -> None:
        """For a ground tool on each port. When none has come at the limit, the run does not start: it would
        run to its end and nobody would see it."""
        if self.settings.transport != "tcp" or self.settings.wait_s == 0.0:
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
        lines = []
        for report in self.reports():
            lines.append(f"Ground link of {report.spacecraft} ({self.settings.transport.upper()}, {ADDRESS}, port "
                         f"{report.port}): {report.packets_sent} packets sent, {report.packets_not_sent} not sent")
            if report.closed_slow:
                lines.append(f"  closed the connection {report.closed_slow} time(s): the ground tool read more slowly "
                             "than the run sends")
            if report.closed_invalid:
                lines.append(f"  closed the connection {report.closed_invalid} time(s): the ground tool sent bytes that "
                             "are no space packet")
            if self.settings.transport == "udp":
                lines.append("  over UDP the run cannot see whether a packet arrived: compare with the sequence counts "
                             "in the ground tool")
        return lines

    def reports(self) -> list[LinkReport]:
        """What each link has done so far."""
        counters = extension.extension().GroundLink
        return [LinkReport(spacecraft, self.port_of(spacecraft), link.counter(counters.PacketsSent),
                           link.counter(counters.PacketsNotSent), link.closedSlow(), link.closedInvalid())
                for spacecraft, link in self._links.items()]

    def close(self) -> None:
        """End the connections once the last packets have gone out."""
        for link in self._links.values():
            link.close()
        self._modules = []
