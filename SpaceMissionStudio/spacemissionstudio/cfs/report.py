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

"""What the link of a run to cFS did. It goes into the results
(``ResultSet.cfs``) and into the run store, so all of it is text and
numbers."""

from __future__ import annotations

from dataclasses import asdict, dataclass

LATE_CLOCK_MS = 1.0  # [ms] between cFS and the run: over this, the report says so (CFS_PLAN.md, section 6.2)
MOST_LATE_STEPS = 0.01  # the part of the steps that may be late without a note


@dataclass(frozen=True)
class MessageSeen:
    """The messages with one ID."""

    id: int
    name: str
    count: int
    octets: int


@dataclass(frozen=True)
class EventSeen:
    """One event of an app of cFS."""

    time_s: float  # of the run, when it arrived
    app: str
    number: int
    kind: str
    text: str


@dataclass(frozen=True)
class CommandSeen:
    """One command that came to the adapter."""

    time_s: float
    text: str  # name and arguments
    result: str
    meaning: str = ""  # the same with the names of the modes, devices and parameters


@dataclass(frozen=True)
class Spread:
    """How long something took, over a run [ms]."""

    count: int = 0
    median_ms: float = 0.0
    p95_ms: float = 0.0
    p99_ms: float = 0.0
    largest_ms: float = 0.0


@dataclass(frozen=True)
class CfsReport:
    """The link of one run."""

    spacecraft: str
    command_port: int
    telemetry_port: int
    version: str  # of cFE; "" when cFS did not answer
    apps: int
    answer_s: float
    problem: str  # at the start
    time_is_set: bool
    paced: bool
    sent: tuple[MessageSeen, ...] = ()
    received: tuple[MessageSeen, ...] = ()
    not_sent: int = 0
    wrong_messages: int = 0
    last_wrong: str = ""
    accepted: int = 0
    refused: int = 0
    commands: tuple[CommandSeen, ...] = ()  # the last of them (CfsBus::LinesKept)
    events: tuple[EventSeen, ...] = ()  # the last of them
    clock_ms: tuple[tuple[float, float], ...] = ()  # [s] of the run, [ms] cFS minus run
    steps_late: int = 0
    steps_early: int = 0
    step_late: Spread = Spread()  # a step's start after its time
    send_late: Spread = Spread()  # the first message of a step after the step's time: the models of the step come first
    in_module: Spread = Spread()  # to send the messages of a step
    round_trip: Spread = Spread()
    late_answers: int = 0
    silent_since_s: float | None = None  # [s] of real time since the last message at the end of the run, when it stopped
    left_out: tuple[str, ...] = ()  # ports that do not go to cFS, and why

    @property
    def notes(self) -> list[str]:
        """What went another way than the user may expect, a sentence each."""
        found = [f"{port} do not go to cFS." if port.endswith("ports") else f"No message to cFS for {port}." for port in self.left_out]
        if self.problem:
            return [self.problem, "The run went on without cFS.", *found]
        if not self.time_is_set:
            found.append("cFS did not take the time of the run. Stored commands run at the wrong time.")
        if self.silent_since_s is not None:
            found.append(f"No message from cFS in the last {self.silent_since_s:.0f} s of the run. The run went on.")
        if self.wrong_messages:
            found.append(f"{self.wrong_messages} message(s) from cFS were wrong and not used. The last: {self.last_wrong}.")
        if self.not_sent:
            found.append(f"The computer did not take {self.not_sent} message(s) for cFS.")
        if self.late_answers:
            found.append(f"{self.late_answers} answer(s) did not come in time. The run went on without them.")
        if self.paced and self.steps_late > MOST_LATE_STEPS * max(self.step_late.count, 1):
            found.append(f"{self.steps_late} of {self.step_late.count} steps started more than 1 ms late, the latest by "
                         f"{self.step_late.largest_ms:.0f} ms. The run was slower than real time there.")
        if self.steps_early:
            found.append(f"{self.steps_early} step(s) started more than 1 ms early: the clock of the computer was moved.")
        worst = max((abs(value) for _, value in self.clock_ms), default=0.0)
        if self.paced and worst > LATE_CLOCK_MS:
            found.append(f"The time of cFS was up to {worst:.1f} ms from that of the run.")
        return found

    def summary_lines(self) -> list[str]:
        """For the command line."""
        if self.problem:
            return [f"cFS and {self.spacecraft}: not connected", *(f"  {note}" for note in self.notes)]
        lines = [f"cFS and {self.spacecraft}: cFE {self.version}, {self.apps} apps, answer in {self.answer_s * 1e3:.1f} ms",
                 f"  {sum(each.count for each in self.sent)} messages sent, {sum(each.count for each in self.received)} received",
                 f"  {self.accepted} command(s) accepted, {self.refused} refused"]
        if self.paced and self.step_late.count:
            lines.append(f"  steps started {self.step_late.median_ms:.2f} ms late (median), 99 % less than "
                         f"{self.step_late.p99_ms:.2f} ms")
        return lines + [f"  {note}" for note in self.notes]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> CfsReport:
        """The report from JSON. Raises TypeError or ValueError when it is none."""
        parts = {"sent": MessageSeen, "received": MessageSeen, "commands": CommandSeen, "events": EventSeen}
        return cls(**{**data, **{name: tuple(kind(**each) for each in data.get(name, ())) for name, kind in parts.items()},
                      **{name: Spread(**data.get(name, {})) for name in ("step_late", "send_late", "in_module", "round_trip")},
                      "clock_ms": tuple((float(at), float(value)) for at, value in data.get("clock_ms", ())),
                      "left_out": tuple(map(str, data.get("left_out", ())))})
