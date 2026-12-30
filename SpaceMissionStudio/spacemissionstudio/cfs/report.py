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
FIRST_LIMIT_EVENT = 1000  # the number of the event of LC for its first actionpoint
_EVENT_S, _COMMAND_S = 0.5, 3.0  # [s] an event is so late at most; a command of SC comes so much after it at most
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
class ChangeSeen:
    """One mode change that the app LC of cFS decides, and what the app finds for the same run."""

    text: str
    app_s: float | None = None  # [s] when the app would have made it
    cfs_s: float | None = None  # [s] when the event of LC came
    done_s: float | None = None  # [s] when the command SET_MODE of SC made it


def mode_changes(limits, due: list[tuple[float, int]], events, switches: list[tuple[float, int]],
                 end_s: float) -> tuple[ChangeSeen, ...]:
    """``limits``: ``cfs.stored.Limits``. ``due``: time [s] and transition, when the app would have made a change.
    ``events``: those of cFS. ``switches``: time [s] and mode of each command that was accepted.
    When LC finds two changes at once, SC makes the first, as the app does: the other one is no difference.
    ``end_s``: of the run; LC had no time to find a change just before it."""
    known = {FIRST_LIMIT_EVENT + limit.number: limit for limit in limits.limits}
    found = [(event.time_s, known[event.number]) for event in events if event.app == "LC" and event.number in known]
    rows, made, near_s = [], [], limits.sample_s + _EVENT_S
    for app_s, transition in due:
        match = next(((at, limit) for at, limit in found if limit.transition == transition and abs(at - app_s) <= near_s), None)
        if match is None:
            rows += [ChangeSeen(limits.about(transition), app_s)] if app_s + near_s < end_s else []
        else:
            found.remove(match)
            made.append(match)
            rows.append(ChangeSeen(limits.text(match[1]), app_s, match[0], _done(match, switches)))
    rows += [ChangeSeen(limits.text(limit), None, at, _done((at, limit), switches)) for at, limit in found
             if not any(limit.from_mode == other.from_mode and abs(at - when) <= _EVENT_S for when, other in made)]
    return tuple(sorted(rows, key=lambda row: row.app_s if row.app_s is not None else row.cfs_s))


def _done(found, switches) -> float | None:
    at, limit = found
    return next((when for when, mode in switches if mode == limit.to_mode and 0.0 <= when - at <= _COMMAND_S), None)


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
    changes: tuple[ChangeSeen, ...] = ()  # the mode changes, in a run where LC decides them
    record: str = ""  # the file with the messages of the run (cfs.record); "" when it wrote none
    record_is_whole: bool = True
    repeats: str = ""  # the record that this run repeated in place of a cFS; "" for a run with one
    repeats_run_of: str = ""  # when the run of this record started, UTC
    scenario_changed: bool = False  # it is not that of the record
    record_end_s: float = 0.0
    not_reached: int = 0  # messages of the record after the end of this run

    @property
    def has_started(self) -> bool:
        """Whether the first step is done: it sends SMS_HK. In a run with cFS, commands arrive from then on."""
        return any(each.name == "SMS_HK" for each in self.sent)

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
        found += self._record_notes() + self._change_notes()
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

    def _record_notes(self) -> list[str]:
        found = []
        if not self.record_is_whole:
            found.append(f"The computer could not write all messages into {self.record}. A repeat has only those before.")
        if self.scenario_changed:
            found.append("The scenario is not that of the record. cFS did not see the change: its commands are those of the first run.")
        if self.not_reached:
            found.append(f"{self.not_reached} message(s) of the record are after the end of this run.")
        return found

    def _change_notes(self) -> list[str]:
        """A mode change in cFS that is not that of the scenario: its tables are of an older version, or not there."""
        alone = [each for each in self.changes if each.cfs_s is None]
        extra = [each for each in self.changes if each.app_s is None]
        undone = [each for each in self.changes if each.cfs_s is not None and each.done_s is None]
        found = []
        if alone:
            found.append(f"cFS did not find {len(alone)} mode change(s) of the scenario. The first: {alone[0].text}, at "
                         f"{alone[0].app_s:.1f} s. Write the files again and build cFS with them.")
        if extra:
            found.append(f"cFS found {len(extra)} mode change(s) that the scenario does not have then. The first: {extra[0].text}, "
                         f"at {extra[0].cfs_s:.1f} s.")
        if undone:
            found.append(f"{len(undone)} mode change(s) were found by LC, but no command made them in {_COMMAND_S:g} s. The first: {undone[0].text}, "
                         f"at {undone[0].cfs_s:.1f} s.")
        return found

    def summary_lines(self) -> list[str]:
        """For the command line."""
        if self.problem:
            return [f"cFS and {self.spacecraft}: not connected", *(f"  {note}" for note in self.notes)]
        state = f"repeated from {self.repeats}, without cFS" if self.repeats else f"answer in {self.answer_s * 1e3:.1f} ms"
        lines = [f"cFS and {self.spacecraft}: cFE {self.version}, {self.apps} apps, {state}",
                 f"  {sum(each.count for each in self.sent)} messages sent, {sum(each.count for each in self.received)} received",
                 f"  {self.accepted} command(s) accepted, {self.refused} refused"]
        waits = [each.done_s - each.cfs_s for each in self.changes if each.done_s is not None]
        if waits:
            lines.append(f"  {len(waits)} mode change(s) by the limits of cFS, the command at most {max(waits):.1f} s after LC's decision")
        if self.paced and self.step_late.count:
            lines.append(f"  steps started {self.step_late.median_ms:.2f} ms late (median), 99 % less than "
                         f"{self.step_late.p99_ms:.2f} ms")
        if self.record:
            lines.append(f"  messages written: {self.record}")
        return lines + [f"  {note}" for note in self.notes]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> CfsReport:
        """The report from JSON. Raises TypeError or ValueError when it is none."""
        parts = {"sent": MessageSeen, "received": MessageSeen, "commands": CommandSeen, "events": EventSeen,
                 "changes": ChangeSeen}
        return cls(**{**data, **{name: tuple(kind(**each) for each in data.get(name, ())) for name, kind in parts.items()},
                      **{name: Spread(**data.get(name, {})) for name in ("step_late", "send_late", "in_module", "round_trip")},
                      "clock_ms": tuple((float(at), float(value)) for at, value in data.get("clock_ms", ())),
                      "left_out": tuple(map(str, data.get("left_out", ())))})
