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
"""The messages of a SIL run as CCSDS space packets over UDP, live, for
ground software on the same computer (FSW review slice SW-21): Yamcs,
COSMOS or Open MCT can watch the run. The packets are those of the
export's ``icd.xtce.xml`` (:mod:`..fsw_export.packets`), so a ground tool
reads them with that file and nothing else.

Off by default, and one way: nothing is received. The packets go to
127.0.0.1 only, as the other sockets of the app do
(``docs/reference/network.md``). UDP needs no receiver: without one the
packets are lost and the run is the same.
"""
from __future__ import annotations

import ctypes
import socket
from dataclasses import dataclass

from ..fsw_export.packets import packets
from ..ground_link import extension
from .contract import SilError

ADDRESS = "127.0.0.1"
DEFAULT_INTERVAL_S = 1.0  # [s] of simulation time between two sets of packets


@dataclass(frozen=True)
class TelemetryLink:
    """Where a run's packets go: a UDP ``port`` of this computer, at most
    one set of packets per ``interval_s`` [s] of simulation time (0: each
    step). Each other spacecraft of the run has the next port, because
    their packets have the same identifiers."""

    port: int
    interval_s: float = DEFAULT_INTERVAL_S

    def __post_init__(self):
        if not 1 <= self.port <= 65535:
            raise ValueError(f"UDP port {self.port} is out of range (1 to 65535)")
        if not self.interval_s >= 0.0:
            raise ValueError("the interval between telemetry packets must be 0 s or more")

    def of_spacecraft(self, index: int) -> TelemetryLink:
        """The link of the run's ``index``-th program (0: the first)."""
        if self.port + index > 65535:
            raise SilError(f"the telemetry of {index + 1} programs needs the UDP ports {self.port} to "
                           f"{self.port + index}, which is over 65535: choose a lower port")
        return TelemetryLink(self.port + index, self.interval_s)


class PacketTap:
    """The run's recorder (``inner``), plus a packet per port at each step
    that is due. The inputs are those the program got; its outputs and
    telemetry are its own values, and are left out at a dropped step.

    The ground link's part in C++ makes and sends the packets (decision
    GL-37). An installation without it sends the same bytes from Python."""

    def __init__(self, inner, link: TelemetryLink, graph):
        self.inner, self.link = inner, link
        self.folder = getattr(inner, "folder", None)
        sizes = [graph.message_types[port.message_type].size for port in graph.inputs + graph.outputs + graph.telemetry]
        sender = _NativeSender if extension.extension() is not None else _PythonSender
        self._sender = sender(link, list(zip(packets(graph), sizes, strict=True)))

    def join(self, exchange) -> None:
        """Before the first step of a run whose bridge is in C++: it sends the packets then."""
        self.inner.join(exchange)
        self._sender.join(exchange)

    def reset(self, time_ns: int, payloads) -> None:
        self.inner.reset(time_ns, payloads)

    def step(self, time_ns: int, inputs, reply, reference) -> None:
        self.inner.step(time_ns, inputs, reply, reference)
        if self._sender.due(time_ns):
            self._sender.send(time_ns, [*inputs, *(reply.outputs + reply.telemetry if reply is not None else ())])

    def keep(self, report) -> None:
        self.inner.keep(report)

    def close(self, report) -> None:
        sent, lost = self._sender.close()
        report.telemetry_link = {"address": f"{ADDRESS}:{self.link.port}", "interval_s": self.link.interval_s,
                                 "packets": sent, "not_sent": lost}
        self.inner.close(report)


class _NativeSender:
    """The ground link's module for these packets: Python copies the payloads into its buffer."""

    def __init__(self, link: TelemetryLink, ports):
        self._link = extension.extension().GroundLink()
        self._link.open(False, link.port, 0, 1.0)  # UDP, no commands; the limit is for TCP
        self._module, offsets = extension.port_telemetry(self._link, ports, round(link.interval_s * 1e9))
        self._offsets = [int(offset) for offset in offsets]
        address = self._module.bufferAddress()
        self._places = [(address + offset, size) for offset, (_, size) in zip(offsets, ports, strict=True)]
        self.due = self._module.due

    def join(self, exchange) -> None:
        exchange.setPackets(self._module, self._offsets)

    def send(self, time_ns: int, payloads) -> None:
        for (address, size), payload in zip(self._places, payloads):
            ctypes.memset(address - 8, payload is not None, 1)
            if payload is not None:
                ctypes.memmove(address, payload, size)
        self._module.step(time_ns, len(payloads))

    def close(self) -> tuple[int, int]:
        counters = extension.extension().GroundLink
        self._link.close()
        return self._link.counter(counters.PacketsSent), self._link.counter(counters.PacketsNotSent)


class _PythonSender:
    """For an installation from source without the part in C++."""

    def __init__(self, link: TelemetryLink, ports):
        self._port, self._interval_ns, self._due_ns = link.port, round(link.interval_s * 1e9), 0
        self._packets = [packet for packet, _ in ports]
        self._counts = [0] * len(ports)
        self._sent = self._lost = 0
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def due(self, time_ns: int) -> bool:
        return time_ns >= self._due_ns

    def send(self, time_ns: int, payloads) -> None:
        self._due_ns = time_ns + self._interval_ns
        for k, (packet, payload) in enumerate(zip(self._packets, payloads)):
            data = packet.encode(time_ns, payload, self._counts[k])
            self._counts[k] += 1
            try:
                self._socket.sendto(data, (ADDRESS, self._port))
                self._sent += 1
            except OSError:  # a full buffer or a packet over UDP's size: counted, never a reason to stop the run
                self._lost += 1

    def close(self) -> tuple[int, int]:
        self._socket.close()
        return self._sent, self._lost
