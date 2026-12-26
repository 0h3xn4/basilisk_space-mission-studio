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

import socket
from dataclasses import dataclass

from ..fsw_export.packets import packets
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
    telemetry are its own values, and are left out at a dropped step."""

    def __init__(self, inner, link: TelemetryLink, graph):
        self.inner, self.link = inner, link
        self.folder = getattr(inner, "folder", None)
        self._packets = packets(graph)
        self._interval_ns = round(link.interval_s * 1e9)
        self._due_ns: int | None = None
        self._counts = [0] * len(self._packets)
        self.sent = self.lost = 0
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def reset(self, time_ns: int, payloads) -> None:
        self.inner.reset(time_ns, payloads)

    def step(self, time_ns: int, inputs, reply, reference) -> None:
        self.inner.step(time_ns, inputs, reply, reference)
        if self._due_ns is not None and time_ns < self._due_ns:
            return
        self._due_ns = time_ns + self._interval_ns
        payloads = [*inputs, *(reply.outputs + reply.telemetry if reply is not None else ())]
        for k, (packet, payload) in enumerate(zip(self._packets, payloads)):
            data = packet.encode(time_ns, payload, self._counts[k])
            self._counts[k] += 1
            try:
                self._socket.sendto(data, (ADDRESS, self.link.port))
                self.sent += 1
            except OSError:  # a full buffer or a packet over UDP's size: counted, never a reason to stop the run
                self.lost += 1

    def keep(self, report) -> None:
        self.inner.keep(report)

    def close(self, report) -> None:
        self._socket.close()
        report.telemetry_link = {"address": f"{ADDRESS}:{self.link.port}", "interval_s": self.link.interval_s,
                                 "packets": self.sent, "not_sent": self.lost}
        self.inner.close(report)
