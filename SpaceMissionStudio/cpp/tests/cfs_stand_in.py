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

"""For the tests of runs with cFS where there is none (Windows): a small
program that speaks the protocol of CI_LAB, TO_LAB, cFE ES and cFE TIME as
the link uses it. It is no cFS. The tests with the real one are in
``test_cfs_real.py``."""

from __future__ import annotations

import collections
import socket
import struct
import threading
import time

from spacemissionstudio.cfs.control import ADDRESS

TIME_COMMANDS, SEND_TIME, TIME = 0x1805, 0x180D, 0x0805
SEND_STATE, STATE, TO_LAB, EVENT = 0x1808, 0x0800, 0x1880, 0x0808
#: What cFE TBL and the apps SC and LC say after a command: message ID and function code -> app and event.
SAID = {(0x18A9, 16): ("SC", "Enable RTS group: FirstID=1"), (0x18A4, 2): ("LC", "Set LC state command: new state = 1"),
        (0x18A4, 5): ("LC", "Reset AP stats command: AP = 65535"), (0x18A4, 3): ("LC", "Set AP state command: AP = 65535"),
        (0x1804, 2): ("CFE_TBL", "Successful load into working buffer"), (0x1804, 4): ("CFE_TBL", "SC validation successful"),
        (0x1804, 5): ("CFE_TBL", "SC Successfully Updated"), (0x18A9, 2): ("SC", "ATS A Execution Started")}


def telemetry(message_id: int, data: bytes, seconds: float = 0.0, count: int = 0) -> bytes:
    whole = int(seconds)
    return struct.pack(">HHHIH4x", message_id, 0xC000 | count, len(data) + 9, whole, int((seconds - whole) * 65536)) + data


def command(message_id: int, function: int, arguments: bytes = b"") -> bytes:
    message = bytearray(struct.pack(">HHHBB", message_id, 0xC000, len(arguments) + 1, function, 0) + arguments)
    checksum = 0xFF
    for octet in message:
        checksum ^= octet
    message[7] = checksum
    return bytes(message)


def message_id(message: bytes) -> int:
    return struct.unpack(">H", message[:2])[0]


def run_time(message: bytes) -> float:
    """[s] the time in the header of a telemetry message."""
    whole, part = struct.unpack(">IH", message[6:12])
    return whole + part / 65536


class StandIn:
    """``on(message)`` gets each message for the bus before TO_LAB sends it on; ``deaf`` makes it silent. As with a cFS
    that has just started, the clock has no 1 Hz signal for ``signal_after_s``."""

    def __init__(self, on=None, signal_after_s: float = 0.0):
        self.signal_s, self.set_s = time.monotonic() + signal_after_s, 0.0
        self._in = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._in.bind((ADDRESS, 0))
        self._in.settimeout(0.05)
        self._in.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 22)
        self.command_port = self._in.getsockname()[1]
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as free:
            free.bind((ADDRESS, 0))
            self.telemetry_port = free.getsockname()[1]
        self.on, self.deaf, self.output = on, False, False
        self.subscribed: set[int] = set()
        self.said = dict(SAID)
        self.seen: dict[int, list[bytes]] = collections.defaultdict(list)
        self.offset_s, self._time_commands = -time.monotonic(), 0  # its clock starts at 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._work, daemon=True)
        self._thread.start()

    def __enter__(self) -> StandIn:
        return self

    def __exit__(self, *_error) -> None:
        self.stop()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(10.0)
        self._in.close()

    def ports(self) -> dict[str, int]:
        return {"command_port": self.command_port, "telemetry_port": self.telemetry_port}

    def send(self, message: bytes) -> None:
        if self.output:
            self._in.sendto(message, (ADDRESS, self.telemetry_port))

    def event(self, app: str, number: int, kind: int, text: str) -> None:
        self.send(telemetry(EVENT, struct.pack("<20sHHII", app.encode(), number, kind, 66, 1) + text.encode().ljust(122, b"\0")))

    def _now(self) -> float:
        return max(time.monotonic() + self.offset_s, 0.0)

    def _work(self) -> None:
        while True:
            last = self._stop.is_set()  # before the wait: a message can come between its end and this question
            try:
                message = self._in.recv(65536)
            except (TimeoutError, ConnectionResetError):  # Windows tells here that nobody listens at the other port
                if last:  # and nothing waits any more
                    return
                continue
            if not self.deaf:
                self._take(message)

    def _take(self, message: bytes) -> None:
        number = message_id(message)
        self.seen[number].append(message)
        if self.on is not None:
            self.on(message)
        if number == TO_LAB and message[6] == 6:
            self.output = True
        elif number == TO_LAB and message[6] == 2:
            self.subscribed.add(struct.unpack("<I", message[8:12])[0])
        elif number == SEND_STATE:
            state = struct.pack("<4x4B8x2Q4I2I", 7, 0, 2, 255, 100, 8192, 79, 1, 2, 2, 5, 14).ljust(168, b"\0")
            self.send(telemetry(STATE, state, self._now()))
        elif number == TIME_COMMANDS:
            self._time_commands += 1
            seconds = sum(value * scale for value, scale in zip(struct.unpack("<2I", message[8:16]), (1.0, 1e-6)))
            if message[6] == 7:
                self.set_s = time.monotonic()
                self.offset_s = seconds - self.set_s
            else:
                self.offset_s += seconds if message[6] == 11 else -seconds
        elif number == SEND_TIME:
            flags = 0x4000 if time.monotonic() < self.signal_s else 0
            self.send(telemetry(TIME, struct.pack("<BxH", self._time_commands % 256, flags).ljust(32, b"\0"), self._now()))
        elif number >> 12 == 1 and (number, message[6]) in self.said:
            app, text = self.said[number, message[6]]
            self.event(app, 1, 3 if "cannot" in text else 2, text)
        if number in self.subscribed:
            self.send(message)


# -- a program of the user in place of the flight software -----------------------------------------------------------------

_PROGRAM = '''
import fsw_ports
import sms_sil


class FlightSoftware:
    COMMANDS = {"torque": 1, "safe": 0}

    def reset(self, inputs, time_s):
        self.torque = 0.0
        sms_sil.event("warning" if time_s else "info", "reset", f"at {time_s:g}")

    def step(self, inputs, outputs, time_s):
        outputs["rwMotorTorque_rwMotorTorqueOutMsg"].motorTorque = [self.torque]

    def command(self, name, arguments, time_s):
        if name == "torque" and abs(arguments[0]) > 0.01:
            return "over the limit"
        self.torque = arguments[0] if name == "torque" else 0.0


if __name__ == "__main__":
    sms_sil.main(FlightSoftware, fsw_ports, name="mine")
'''


def own_program(flown, folder) -> str:
    """The starter in Python for the first spacecraft, exported into ``folder``, with the flight software above in it."""
    from spacemissionstudio.fsw_export.records import export_flight_software

    export_flight_software(flown, flown.spacecraft[0].name, folder, steps=5)
    path = folder / "python" / "fsw_starter.py"
    path.write_text(_PROGRAM, encoding="utf-8")
    return str(path)


# -- mode changes and a plan for a run of some seconds ---------------------------------------------------------------------


def with_changes(flown, decided_by: str = "cfs"):
    """Template 56 with changes by time: to ``charge`` 4 s after the start and back 3 s later, each held for a while."""
    craft = flown.spacecraft[0]
    first, second = craft.flight_software.transitions
    first.signal, first.test, first.value, first.hold_s = "time_in_mode_s", "above", 2.0, 2.0  # [s]
    second.signal, second.test, second.value, second.hold_s = "time_in_mode_s", "above", 2.5, 0.0  # [s]
    craft.cfs.limits.decided_by = decided_by
    return flown


def with_plan(flown, times_s: list[tuple[float, float]]):
    """``flown`` (template 56) without mode changes of its own, and a plan that points to the Sun between ``times_s``."""
    from spacemissionstudio.operations.plan import Activity, Plan
    from spacemissionstudio.schema.operations import ActivityTypeConfig, HorizonConfig, OperationsConfig, SpacecraftPlanningConfig

    craft, start = flown.spacecraft[0], flown.epoch_utc
    for never in craft.flight_software.transitions:
        never.signal, never.test, never.value = "time_s", "above", 1.0e9  # [s]
    craft.cfs.limits.decided_by = "app"
    end = start[:-1].replace("00:00:0", "00:20:0") + start[-1]
    flown.operations = OperationsConfig(
        horizon=HorizonConfig(start, end), activity_types=[ActivityTypeConfig("bask", "calibration", "sun", duration_s=1.0)],
        spacecraft=[SpacecraftPlanningConfig(craft.name, default_pointing="nadir")])
    activities = [Activity(f"bask-{place}", craft.name, "bask", "calibration", start_s, end_s, pointing="sun")
                  for place, (start_s, end_s) in enumerate(times_s, 1)]
    return Plan(start, 0.0, 1200.0, activities=activities)
