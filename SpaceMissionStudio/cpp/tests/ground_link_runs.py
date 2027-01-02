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

"""For the tests of runs with the ground link: a ground tool of the test on a
socket, short runs of templates, and the comparison of two results."""

from __future__ import annotations

import collections
import copy
import socket
import struct
import sys
import threading
import time
from pathlib import Path

from spacemissionstudio.engine.service import SimulationService
from spacemissionstudio.ground_link.events import LINK_STATUS_APID
from spacemissionstudio.ground_link.session import ADDRESS
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.firmware import cut_to_duration

TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


# [s] How long a ground tool of the tests tries to connect. A run opens its ports within a second of its start.
CONNECT_LIMIT_S = 30.0
# [s] One attempt to connect, at most: one that hangs must not use up the whole limit.
ATTEMPT_S = 5.0


def free_port(count: int = 2) -> int:
    """The first of ``count`` ports in a row that nobody uses (a run takes one per spacecraft), for TCP and for UDP:
    the UDP tests send to it. On Windows, a port that TCP may use can be one that UDP may not (WinError 10013, the
    system's excluded port ranges are per protocol; develop C++ run on c1cc77b97, 2026-12-30)."""
    while True:
        with socket.socket() as first:
            first.bind((ADDRESS, 0))
            found = first.getsockname()[1]
            others = [socket.socket() for _ in range(count - 1)]
            datagrams = [socket.socket(socket.AF_INET, socket.SOCK_DGRAM) for _ in range(count)]
            try:
                for offset, other in enumerate(others, start=1):
                    other.bind((ADDRESS, found + offset))
                for offset, datagram in enumerate(datagrams):
                    datagram.bind((ADDRESS, found + offset))
            except (OSError, OverflowError):
                continue
            finally:
                for other in others + datagrams:
                    other.close()
            return found


def connect(port: int, limit_s: float = CONNECT_LIMIT_S, notes: list | None = None):
    """A connection to the run on ``port``, tried until ``limit_s`` has passed; the last error after it. A
    connection whose two ends are the same port is to itself, not to the run: the system gave the attempt
    that port as its own while the run had not opened it yet (TCP's simultaneous open). It is closed and
    tried again. ``notes`` gets what happened, for a test that fails."""
    notes = [] if notes is None else notes
    start_s = time.monotonic()
    tries = 0
    while True:
        tries += 1
        try:
            connection = socket.create_connection((ADDRESS, port), timeout=ATTEMPT_S)
            ends = (connection.getsockname()[1], connection.getpeername()[1])
            if ends[0] != ends[1]:
                connection.settimeout(30.0)
                notes.append(f"connected at try {tries}, {time.monotonic() - start_s:.1f} s, ports {ends}")
                return connection
            connection.close()
            error: OSError = OSError(f"the connection to port {port} came back to itself")
            notes.append(f"try {tries} came back to itself, {time.monotonic() - start_s:.1f} s")
        except OSError as failed:  # the run has not opened its port yet
            error = failed
        if time.monotonic() - start_s > limit_s:
            notes.append(f"gave up after {tries} tries, {time.monotonic() - start_s:.1f} s: {error!r}")
            raise error
        time.sleep(0.01)


class GroundTool:
    """Connects to a run and keeps what it gets; ``then(socket)`` is called once connected. With ``reads`` False it
    reads nothing, and leaves after ``stays_s`` or when ``leave`` is set."""

    def __init__(self, port: int, then=None, reads: bool = True, stays_s: float = 3.0):
        self.data, self.error, self._reads, self._then = b"", None, reads, then
        self.port, self.notes = port, []  # what happened, for a test that fails
        self.leave, self._stays_s = threading.Event(), stays_s
        self._thread = threading.Thread(target=self._work, args=(port,), daemon=True)
        self._thread.start()

    def _work(self, port: int) -> None:
        try:
            connection = connect(port, notes=self.notes)
        except OSError as error:
            self.error = error
            return
        with connection:
            if self._then is not None:
                self._then(connection)
            try:
                while self._reads and (block := connection.recv(65536)):
                    self.data += block
                if not self._reads:
                    self.leave.wait(self._stays_s)  # connected, and deaf
            except OSError as error:
                self.error = error

    def said(self) -> str:
        """What happened to this tool, for a test that fails."""
        return f"port {self.port}: {'; '.join(self.notes) or 'still trying'}; {len(self.data)} bytes; error {self.error!r}"

    def packets(self) -> list[bytes]:
        self._thread.join(30.0)
        assert not self._thread.is_alive()
        return split(self.data)


class Commander(GroundTool):
    """A ground tool that sends each of ``commands`` once it sees the packet
    LINK_STATUS of its step: ``(step, bytes)`` in the order of the steps."""

    def __init__(self, port: int, step_s: float, commands):
        self._waiting = [(round(step * step_s * 1e9), data) for step, data in commands]
        super().__init__(port, then=self._talk)

    def _talk(self, connection) -> None:
        looked = 0
        while self._waiting and (block := connection.recv(65536)):
            self.data += block
            while len(self.data) >= looked + 6:
                octets = struct.unpack_from(">H", self.data, looked + 4)[0] + 7
                if len(self.data) < looked + octets:
                    break
                packet, looked = self.data[looked:looked + octets], looked + octets
                now_ns = struct.unpack(">Q", packet[14:22])[0]
                while self._waiting and apid(packet) == LINK_STATUS_APID and now_ns >= self._waiting[0][0]:
                    connection.sendall(self._waiting.pop(0)[1])


def split(data: bytes) -> list[bytes]:
    packets, at = [], 0
    while at < len(data):
        octets = struct.unpack_from(">H", data, at + 4)[0] + 7
        packets.append(data[at:at + octets])
        at += octets
    assert at == len(data)
    return packets


def apid(packet: bytes) -> int:
    return struct.unpack(">H", packet[:2])[0] & 0x7FF


def counts_are_complete(packets: list[bytes]) -> None:
    """The sequence count of each APID starts at 0 and misses none."""
    seen: dict[int, int] = {}
    for packet in packets:
        count = struct.unpack(">H", packet[2:4])[0] & 0x3FFF
        assert count == seen.get(apid(packet), 0) & 0x3FFF
        seen[apid(packet)] = seen.get(apid(packet), 0) + 1


def scenario(number: str, steps: int):
    path = next(TEMPLATES.glob(f"{number}_*.json"))
    found = load_scenario(path)
    found.sim_settings.duration_days = steps * found.sim_settings.dynamics_task_rate_s / 86400.0  # [day]
    found.sim_settings.record_interval_s = 0.0  # [s]
    found.mission_sequence = []
    cut_to_duration(found)
    return found


def fly(run_scenario, session=None):
    service = SimulationService(copy.deepcopy(run_scenario), model_base_dir=str(TEMPLATES))
    service.ground_link = session
    return service.run()


def differences(a, b) -> list[str]:
    """The series of two results that are not the same, bit for bit."""
    assert a.series.keys() == b.series.keys()
    return [name for name in a.series if a.series[name].time_s.tobytes() != b.series[name].time_s.tobytes()
            or a.series[name].data.tobytes() != b.series[name].data.tobytes()]


def python_in_the_steps(run, at_least: int, leave_out: tuple[str, ...] = ()) -> dict[tuple[str, str], int]:
    """How often each Python function runs while ``run()`` goes on, of those that run ``at_least`` so many times, outside the
    test's own threads and the files whose path has a text of ``leave_out``. Basilisk steps in a thread of its own:
    ``sys.setprofile`` does not see it, ``sys.monitoring`` does."""
    watch, tool, called = sys.monitoring, 3, collections.Counter()
    own = {thread.ident for thread in threading.enumerate()}

    def start(code, _offset) -> None:
        if threading.get_ident() not in own and not any(text in code.co_filename for text in leave_out):
            called[Path(code.co_filename).name, code.co_qualname] += 1

    watch.use_tool_id(tool, "Python in the steps")
    try:
        watch.register_callback(tool, watch.events.PY_START, start)
        watch.set_events(tool, watch.events.PY_START)
        run()
    finally:
        watch.set_events(tool, 0)
        watch.free_tool_id(tool)
    return {function: count for function, count in called.items() if count >= at_least}
