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

r"""
Phase 6 (Mission Sequence), part 2: :class:`MissionEngine` walks a
:class:`~spacemissionstudio.schema.Scenario`'s ``mission_sequence`` (built by
``schema/command.py``, Phase 6 part 1) against a real
:class:`~spacemissionstudio.engine.service.SimulationService`, executing each
:class:`~spacemissionstudio.schema.command.Command` in order.

Every Basilisk call sequence below is verified directly against this
checkout's own source or an actually-running official example, not
written from memory:

* Repeated ``ConfigureStopTime()``/``ExecuteSimulation()`` pairs, with
  ``ConfigureStopTime()`` taking an ABSOLUTE cumulative simulation time
  (not a delta) -- ``examples/scenarioOrbitManeuver.py``'s own comment:
  "the total simulation time must be provided, not just the next
  incremental simulation time". ``ExecuteSimulation()`` always resumes
  from ``TotalSim.NextTaskTime``/``CurrentNanos`` rather than restarting
  (see ``SimulationBaseClass.ExecuteSimulation()``'s ``CheckStopCondition()``
  loop) -- already exercised by this project's own, already-passing
  ``engine.service.SimulationService.run_live()`` and
  ``tests/test_service_run_live.py``.
* Impulsive maneuvers: ``scObject.dynManager.getStateObject(scObject.hub.nameOfHubPosition
  /nameOfHubVelocity)`` fetched once, ``simHelpers.EigenVector3d2np(velRef.getState())``
  to read the current velocity as a numpy array, plain numpy arithmetic to
  compute the new velocity, ``velRef.setState(newVelocityNumpyArray)`` to
  apply it -- ``setState()`` accepts a raw numpy array directly (SWIG's
  own typemap converts it), no explicit Eigen-conversion call needed on
  the way in -- all copied from ``examples/scenarioOrbitManeuver.py``'s
  own two maneuver applications, not guessed.
* Finite burns: ``engine.finite_burn_controller``.
* Orbital-event stop conditions (``engine.stop_events``): Basilisk's own
  native event mechanism, ``SimBaseClass.createNewEvent(eventName,
  eventRate, eventActive, conditionFunction=..., terminal=True)`` --
  copied from ``examples/scenarioDragDeorbit.py``'s own
  "Event to terminate the simulation" block (its ``conditionFunction``
  reads the spacecraft's OWN output message directly via
  ``scStateOutMsg.read()``, not a subscribed reader -- also copied from
  there). ``ExecuteSimulation()`` checks every active event on every task
  tick where ``eventRate`` divides evenly (see
  ``EventHandlerClass.shouldBeChecked()``/``ExecuteSimulation()``'s own
  event-checking loop in ``SimulationBaseClass.py``) and sets
  ``scSim.terminate = True`` when a ``terminal=True`` event fires,
  breaking ``ExecuteSimulation()``'s loop early -- no extra plumbing
  needed beyond creating the event before the ``ExecuteSimulation()``
  call that should be interrupted by it. ``ExecuteSimulation()`` itself
  then unconditionally resets ``scSim.terminate`` back to ``False`` as
  its own very last statement before returning -- confirmed directly
  against source (and by a live diagnostic once this was actually run),
  so a caller can never tell whether a terminal event fired by reading
  that flag afterward; :meth:`MissionEngine._run_propagate_event` checks
  the fired event's own ``occurCounter`` instead.

``assignment``/``report``/``if``/``while``/``script_block`` have no
Basilisk-API precedent to verify against -- they are this project's own
design (see each one's own docstring below for the reasoning), scoped as
narrowly as the Phase 6 part 1 schema module's own docstring describes.
"""

from __future__ import annotations

import logging
from typing import Any
from collections.abc import Callable

import numpy as np

from ..schema.epochs import parse_epoch_utc
from ..schema.command import (ECLIPSE_EVENT_KINDS, PASS_EVENT_KINDS, Command, evaluate_condition, is_centered_burn,
                              is_finite_burn, script_blocks)
from ..schema import power_modes
from ..schema.scenario import Scenario, SimSettings
from . import finite_burn, finite_burn_controller, stop_events, time_system
from .mid_step import kepler_shift
from .orbit_maintenance import _rtn_basis, _vnb_basis
from .results import BurnReport, CommandState, CommandSummary, ReportEntry, ResultSet
from .service import SimulationService, raise_clear_execution_error

_logger = logging.getLogger(__name__)

# A `while` command's condition is user-authored and can easily be wrong
# (e.g. a condition that never becomes false because the mission never
# updates the quantity it checks) -- this caps how many times ANY single
# `while` command's body can run before MissionEngine gives up with a
# clear error, rather than hanging the process indefinitely. Generous for
# any real mission (a Command Summary with tens of thousands of report
# rows would already be unusable), tight enough to fail fast on a
# genuinely infinite loop.
_WHILE_MAX_ITERATIONS = 10_000

# propagate.stop_condition == "event" has no natural finite bound (unlike
# "duration"/"epoch") -- an orbit that never reaches the requested event
# (e.g. a hyperbolic escape trajectory asked to find a periapsis it will
# never return to) would otherwise run ExecuteSimulation() forever. This
# multiplies the scenario's own duration_days as a generous safety cap;
# MissionEngineError is raised (not a silent partial result) if the event
# never fires within it.
_EVENT_PROPAGATE_SAFETY_MULTIPLIER = 10.0  # [-]

# One Basilisk run keeps time in nanoseconds and fails past about 104 days
# (SimSettings._MAX_SINGLE_RUN_DAYS); a Mission Sequence is one run, so its
# clock may not pass that limit (audit M3), however its propagates add up.
_MISSION_TIME_LIMIT_MESSAGE = (f"the Mission Sequence would run past {SimSettings._MAX_SINGLE_RUN_DAYS:g} days of "
                               "mission time, the most one Basilisk run can simulate -- shorten its propagates")


def _mission_time_limit_ns() -> int:
    return int(SimSettings._MAX_SINGLE_RUN_DAYS * 86400.0 * 1e9)  # [ns]

# A single propagate command's ExecuteSimulation() call used to run
# straight through to its target time in one shot -- fine with no
# should_cancel callback, but with one (the "abort a running simulation"
# GUI feature), it meant Abort had no effect for as long as that ONE
# command took, which could be minutes of real wall-clock time for a
# multi-day/multi-week propagate segment (a real user report: clicking
# Abort froze with no effect for minutes). Mirrors
# engine.service._LIVE_DEFAULT_FRAMES's reasoning: chunk a should_cancel
# -bearing propagate into roughly this many ExecuteSimulation() calls
# instead, checking should_cancel() after each one -- see _advance_to().
_PROPAGATE_CANCEL_CHECK_FRAMES = 60

# assignment.target's second dotted segment (the "controller" a mission
# sequence can vary mid-run) -> the live engine.orbit_maintenance
# controller attribute on _SpacecraftHandle that resolves it. Hand-listed
# (not reflection-based), matching this project's established style for
# every other name-string-to-live-object mapping (schema.references'
# reference sites, engine.fsw's fsw_mode dispatch).
_ASSIGNMENT_CONTROLLERS = {
    "station_keeping": "station_keeping_controller",
    "phasing_keeping": "phasing_keeping_controller",
    "constant_thrust": "constant_thrust_controller",
}

# Third dotted segment (the parameter name) -> the controller's actual
# Python attribute. Deliberately a small, explicit whitelist of the
# knobs that are physically meaningful to vary mid-mission (thrust
# level, specific impulse), not a generic getattr/setattr passthrough --
# matches this schema's existing preference for hand-listed, validated
# surfaces over reflection (see schema/command.py's own docstring on why
# this project avoids reflection-based (de)serialization).
_ASSIGNMENT_ATTRIBUTES = {"thrust_n": "thrustN", "isp_s": "ispS"}


def executed_delta_v(service, spacecraft_name: str, delta_v_n, path: str) -> np.ndarray:
    """[m/s] the delta-V a burn executes for the commanded ``delta_v_n``
    [m/s] (inertial frame): with the spacecraft's execution errors when a
    Monte Carlo run disperses them (``service.burn_errors``, set by
    ``engine.monte_carlo``; decision MC-42), else as commanded."""
    errors = getattr(service, "burn_errors", None) or {}
    if spacecraft_name not in errors:
        return np.asarray(delta_v_n, dtype=float)
    return errors[spacecraft_name].apply(delta_v_n, path)


def apply_burn(service, vel_ref, spacecraft_name: str, r_bn_n, v_bn_n, delta_v_n, path: str) -> None:
    """Adds the executed delta-V of ``delta_v_n`` [m/s] to the velocity, now,
    and tells ``service``, which records the burn (an OEM's segment break,
    audit 2026-12 SIM-04)."""
    executed = executed_delta_v(service, spacecraft_name, delta_v_n, path)  # [m/s]
    vel_ref.setState(v_bn_n + executed)
    record = getattr(service, "record_impulsive_burn", None)
    if callable(record):  # absent on a test double
        record(spacecraft_name, r_bn_n, v_bn_n, executed)


class MissionEngineError(Exception):
    """Raised when a mission_sequence command fails to build or execute --
    always names the specific command (its path within mission_sequence,
    e.g. ``"mission_sequence[2].children[0]"``, and its kind) that failed,
    never a bare exception from deep inside Basilisk or Python's own
    ``eval``/``exec``.
    """


class ScriptsNotAllowedError(MissionEngineError):
    """The mission sequence has ``script_block`` commands and the user has
    not consented to running them (``MissionEngine(allow_scripts=False)``)."""


class MissionEngineCancelled(Exception):
    """Raised by :meth:`MissionEngine.run` when the ``should_cancel``
    callback it was given starts returning ``True`` between commands (see
    ``gui.run_worker.RunWorker.request_cancel`` -- the "abort a running
    simulation" GUI feature; mirrors ``engine.service.SimulationCancelled``,
    the same idea for a plain (non-mission_sequence) run). Carries
    ``partial_result``/``summary``, whatever the mission sequence had
    produced by the time it was cancelled, so the caller can keep/show
    that instead of losing it.
    """

    def __init__(self, partial_result: ResultSet, summary: CommandSummary):
        super().__init__("Mission sequence cancelled by the user")
        self.partial_result = partial_result
        self.summary = summary


class MissionEngine:
    """Walks ``scenario.mission_sequence`` against a
    :class:`~spacemissionstudio.engine.service.SimulationService`, one
    :class:`~spacemissionstudio.schema.command.Command` at a time, in order.

    Construct with an already-validated ``scenario`` (``scenario.validate()``
    -- or, for collecting every problem at once,
    ``schema.validation.validate_all()`` -- is assumed to have already
    been called, exactly the same precondition :class:`SimulationService`
    itself has). Pass an existing ``service`` to reuse one that was
    already built (e.g. with Monte Carlo dispersions already applied, see
    ``engine/monte_carlo.py``'s ``build(initialize=False)`` pattern) --
    otherwise a fresh one is created and built automatically on
    :meth:`run`.
    """

    def __init__(self, scenario: Scenario, service: SimulationService | None = None,
                 should_cancel: Callable[[], bool] | None = None, allow_scripts: bool = False,
                 on_step: Callable[[int, int, Command], None] | None = None):
        self.scenario = scenario
        # Called before each enabled top-level command with (its number from
        # 1, how many enabled top-level commands there are, the command): the
        # GUI's progress strip shows "Step 2 of 5: ..." from it.
        self._on_step = on_step
        # script_block runs unrestricted Python from the scenario file: it
        # runs only when the caller has the user's explicit consent
        # (SRS-S-03; CLI --allow-scripts, GUI confirmation).
        self.allow_scripts = allow_scripts
        self.service = service or SimulationService(scenario)
        self._should_cancel = should_cancel
        self._event_counter = 0
        self._centered_next: Command | None = None  # the centred burn right after the step that runs now (FB-4)
        # The cumulative REQUESTED mission time [ns] each propagate command's
        # absolute ConfigureStopTime() target is built from -- deliberately
        # NOT read back from scSim.TotalSim.CurrentNanos after each call.
        # Confirmed directly against sim_model.cpp: CurrentNanos is set to
        # NextTaskTime, i.e. it snaps DOWN to the last task-grid point <=
        # the requested stop time (SimBaseClass.CheckStopCondition() keeps
        # stepping only "while NextTaskTime <= StopTime"), so a requested
        # duration that isn't an exact multiple of dynamics_task_rate_s
        # loses up to one tick every time. Basing each new segment's target
        # on CurrentNanos would silently COMPOUND that loss across segments
        # (three chained propagate commands ending up short of where one
        # equivalent-duration propagate would land) -- caught by this
        # project's own test_multiple_propagate_segments_accumulate_not_restart
        # once actually run against a real Basilisk build. propagate's
        # "event" stop condition is the one exception (see
        # _run_propagate_event): there is no requested target to track, so
        # it re-syncs this to the ACTUAL (grid-snapped) firing time instead.
        self._elapsed_ns = 0

    def run(self) -> tuple[ResultSet, CommandSummary]:
        """Builds (if not already built) the underlying
        :class:`SimulationService` and executes ``scenario.mission_sequence``
        in order, returning ``(result, summary)``. An empty
        ``mission_sequence`` (the default -- see ``schema/command.py``'s
        own docstring on why this is additive/backward-compatible)
        executes zero commands, so ``ExecuteSimulation()`` is never called
        and the returned :class:`ResultSet`'s series are all EMPTY --
        confirmed directly (not assumed): ``InitializeSimulation()`` alone
        produces zero recorded samples, not one, since a recorder only
        gets its first sample once the simulation has actually ticked.
        Callers that want the pre-Phase-6 "just propagate for
        ``sim_settings.duration_days``" behavior should keep using
        :meth:`SimulationService.run` directly, not this class.

        Raises :class:`MissionEngineCancelled` (carrying whatever partial
        ``ResultSet``/``CommandSummary`` exist so far) if this instance
        was constructed with a ``should_cancel`` callback that starts
        returning ``True`` -- checked between top-level commands (and,
        since a ``while`` body re-enters :meth:`_run_commands` once per
        iteration, between iterations too), AND, since a single
        ``propagate`` command can itself take minutes of real wall-clock
        time (long enough that waiting for it to finish made Abort look
        broken), during one too: a ``propagate`` command's
        ``ExecuteSimulation()`` call is chunked into roughly
        ``_PROPAGATE_CANCEL_CHECK_FRAMES`` pieces (see :meth:`_advance_to`)
        with a ``should_cancel()`` check between each, the same
        chunk-boundary granularity ``engine.service.SimulationService.
        run_live``'s own ``should_cancel`` already has for the
        non-mission_sequence path.
        """
        blocks = script_blocks(self.scenario.mission_sequence)
        if blocks and not self.allow_scripts:
            raise ScriptsNotAllowedError(
                f"{', '.join(path for path, _ in blocks)}: script_block runs unrestricted Python from the "
                "scenario file, so it runs only with your explicit consent -- check the code, then use "
                "--allow-scripts (CLI) or confirm when asked (GUI)")
        if self.service.scSim is None:
            self.service.build()
        summary = CommandSummary()
        self._run_commands(self.scenario.mission_sequence, summary, "mission_sequence")
        return self.service._extract_results(), summary

    # -- command tree walking ------------------------------------------------

    def _run_commands(self, commands: list[Command], summary: CommandSummary, path: str) -> None:
        top_level = path == "mission_sequence"
        total = sum(1 for command in commands if command.enabled)
        step = 0
        for i, command in enumerate(commands):
            if not command.enabled:  # left out, as if commented out; keeps the other commands' paths
                continue
            if self._should_cancel is not None and self._should_cancel():
                raise MissionEngineCancelled(self.service._extract_results(), summary)
            step += 1
            if top_level and self._on_step is not None:
                self._on_step(step, total, command)
            after = next((c for c in commands[i + 1:] if c.enabled), None)
            self._centered_next = after if after is not None and is_centered_burn(after) else None
            self._run_command(command, summary, f"{path}[{i}]")

    def _run_command(self, command: Command, summary: CommandSummary, path: str) -> None:
        handler = {
            "propagate": self._run_propagate,
            "maneuver": self._run_maneuver,
            "lambert_transfer": self._run_lambert_transfer,
            "assignment": self._run_assignment,
            "report": self._run_report,
            "if": self._run_if,
            "while": self._run_while,
            "script_block": self._run_script_block,
        }.get(command.kind)
        if handler is None:  # unreachable if Command.validate() passed
            raise MissionEngineError(f"{path}: unknown command kind {command.kind!r}")
        summary.commands_executed += 1
        try:
            handler(command, summary, path)
        except MissionEngineError:
            raise
        except MissionEngineCancelled:
            # Raised by a should_cancel() checkpoint possibly several
            # levels down the command tree (e.g. inside a `while` loop's
            # children -- see _run_commands()) -- must propagate to run()
            # unchanged, not get wrapped into a MissionEngineError by the
            # generic handler below, or RunWorker's
            # `except MissionEngineCancelled` would never see it and a
            # user-requested abort would be reported as a simulation
            # failure instead of a clean cancellation.
            raise
        except Exception as exc:
            raise MissionEngineError(f"{path} ({command.kind}): {exc}") from exc
        if command.label:
            summary.command_states[command.label] = self._command_state()

    def _command_state(self) -> CommandState:
        """Every spacecraft's state now, from its integrator (UXR-S6)."""
        from Basilisk.utilities import macros, simHelpers

        sim = self.service.scSim
        if sim is None:  # built by run() before any command: never
            raise MissionEngineError("the simulation is not built")
        positions, velocities = {}, {}
        for name, handle in self.service.spacecraft_handles.items():
            sc_object: Any = handle.sc_object
            hub = sc_object.hub
            manager = sc_object.dynManager
            positions[name] = simHelpers.EigenVector3d2np(
                manager.getStateObject(hub.nameOfHubPosition).getState()).copy()  # [m]
            velocities[name] = simHelpers.EigenVector3d2np(
                manager.getStateObject(hub.nameOfHubVelocity).getState()).copy()  # [m/s]
        return CommandState(sim.TotalSim.CurrentNanos * macros.NANO2SEC, positions, velocities)

    # -- propagate -------------------------------------------------------------

    def _run_propagate(self, command: Command, summary: CommandSummary, path: str) -> None:
        from Basilisk.utilities import macros

        stop_condition = command.params.get("stop_condition", "duration")
        lead_s = self._lead_s(path)  # [s] a centred burn comes next: stop half its burn time early
        if stop_condition == "duration":
            target_ns = self._elapsed_ns + macros.sec2nano(command.params["duration_days"] * 86400.0)
            self._advance_to(self._led(target_ns, lead_s, path), summary)
        elif stop_condition == "epoch":
            stop_epoch_utc = command.params["stop_epoch_utc"]
            # The simulation counts TDB seconds since the epoch (engine.time_system):
            # the target is the TDB time between the two UTC epochs, leap seconds
            # between them included. In 1.3.1 and earlier it was their UTC calendar
            # difference, short by any leap second in between (audit 3.13).
            target_ns = macros.sec2nano(time_system.tdb_seconds_between(parse_epoch_utc(self.scenario.epoch_utc),
                                                                        parse_epoch_utc(stop_epoch_utc)))
            if target_ns <= self._elapsed_ns:
                raise MissionEngineError(
                    f"{path}: propagate.stop_epoch_utc {stop_epoch_utc!r} is not after the current mission "
                    "time -- stop_epoch_utc is an absolute epoch, not an offset"
                )
            self._advance_to(self._led(target_ns, lead_s, path), summary)
        else:  # "event" -- validated by Command.validate()
            self._run_propagate_event(command, summary, path, lead_s)

    def _lead_s(self, path: str) -> float:
        """Half the burn time [s] of the centred burn right after this
        propagate, with the spacecraft's mass now; 0 without one."""
        burn = self._centered_next
        if burn is None:
            return 0.0
        return 0.5 * self._finite_burn_plan(burn, path)[1]

    def _led(self, target_ns: int, lead_s: float, path: str) -> int:
        """``target_ns`` less ``lead_s``; refused when that is before now."""
        from Basilisk.utilities import macros

        early_ns = target_ns - macros.sec2nano(lead_s)
        if lead_s > 0.0 and early_ns < self._elapsed_ns:
            raise MissionEngineError(f"{path}: the centered burn after this propagate would have to start "
                                     f"{lead_s:.0f} s before its end, which is before this step begins -- propagate "
                                     "longer, or use timing 'start'")
        return early_ns

    def _advance_to(self, target_ns: int, summary: CommandSummary) -> None:
        """Runs the simulation from ``self._elapsed_ns`` up to
        ``target_ns``. With no ``should_cancel`` callback (the default),
        this is exactly the previous behavior -- one
        ``ConfigureStopTime()``/``ExecuteSimulation()`` pair, no extra
        overhead. With one, the call is chunked into roughly
        ``_PROPAGATE_CANCEL_CHECK_FRAMES`` pieces instead (its own
        comment explains why), raising :class:`MissionEngineCancelled`
        between chunks exactly like :meth:`_run_commands` does between
        commands -- ``self._elapsed_ns`` is kept in sync with whatever
        was actually simulated so far either way, so a cancelled (or
        completed) chunk never loses track of the mission clock.
        """
        if target_ns > _mission_time_limit_ns():
            raise MissionEngineError(_MISSION_TIME_LIMIT_MESSAGE)
        if self._should_cancel is None:
            self.service.check_stop_time(target_ns)
            self.service.scSim.ConfigureStopTime(target_ns)
            try:
                self.service.scSim.ExecuteSimulation()
            except RuntimeError as exc:
                self.service.log_last_known_state()
                raise_clear_execution_error(exc)
            self._elapsed_ns = target_ns
            return

        from Basilisk.utilities import macros

        remaining_ns = target_ns - self._elapsed_ns
        if remaining_ns <= 0:
            self._elapsed_ns = target_ns
            return
        step_ns = max(
            1,
            max(macros.sec2nano(self.scenario.sim_settings.dynamics_task_rate_s),
                remaining_ns // _PROPAGATE_CANCEL_CHECK_FRAMES),
        )
        next_stop_ns = min(self._elapsed_ns + step_ns, target_ns)
        while True:
            self.service.check_stop_time(next_stop_ns)
            self.service.scSim.ConfigureStopTime(next_stop_ns)
            try:
                self.service.scSim.ExecuteSimulation()
            except RuntimeError as exc:
                # See raise_clear_execution_error's own docstring: how far
                # the mission clock actually got before this narrows down
                # which command/tick triggered the divergence.
                _logger.error(
                    "_advance_to: ExecuteSimulation failed at t=%.1f s (target %.1f s)",
                    next_stop_ns * macros.NANO2SEC, target_ns * macros.NANO2SEC,
                )
                self.service.log_last_known_state()
                raise_clear_execution_error(exc)
            self._elapsed_ns = next_stop_ns
            if self._should_cancel():
                raise MissionEngineCancelled(self.service._extract_results(), summary)
            if next_stop_ns >= target_ns:
                break
            next_stop_ns = min(next_stop_ns + step_ns, target_ns)

    def _run_propagate_event(self, command: Command, summary: CommandSummary, path: str, lead_s: float = 0.0) -> None:
        """``propagate.stop_condition == "event"``: runs until the named
        spacecraft's event, checked every dynamics step: a state event
        (``engine.stop_events``: an apsis, a node, a true anomaly, a height,
        a distance, a latitude), the start or end of a pass over
        ``ground_station`` (its ``groundLocation`` access turning on or
        off), or of an eclipse (any shading, as in the Events tab). With
        ``lead_s`` [s], a state event is looked for that much ahead, on the
        two-body orbit from the state of the step (a centred burn, FB-4)."""
        from Basilisk.utilities import macros

        spacecraft_name = command.params["spacecraft"]
        event_kind = command.params["event_kind"]
        handle = self.service.spacecraft_handles.get(spacecraft_name)
        if handle is None:
            raise MissionEngineError(
                f"{path}: propagate stop_condition='event' names unknown spacecraft {spacecraft_name!r}"
            )
        # A new watch, and a new event name (self._event_counter), at each call: a step inside a `while` starts
        # afresh each time, and Basilisk's createNewEvent() silently ignores a name it already has.
        condition = (self._switch_condition(command, handle, path)
                     if event_kind in PASS_EVENT_KINDS + ECLIPSE_EVENT_KINDS
                     else self._state_condition(command, handle, lead_s))

        self._event_counter += 1
        event_name = f"missionEngine_event_{self._event_counter}"
        self.service.scSim.createNewEvent(
            event_name,
            macros.sec2nano(self.scenario.sim_settings.dynamics_task_rate_s),
            True,
            conditionFunction=condition,
            terminal=True,
        )

        cap_days = max(self.scenario.sim_settings.duration_days, 1.0) * _EVENT_PROPAGATE_SAFETY_MULTIPLIER  # [d]
        cap_ns = min(self._elapsed_ns + macros.sec2nano(cap_days * 86400.0), _mission_time_limit_ns())
        if cap_ns <= self._elapsed_ns:
            raise MissionEngineError(_MISSION_TIME_LIMIT_MESSAGE)
        cap_days = (cap_ns - self._elapsed_ns) * macros.NANO2SEC / 86400.0  # [d] what is actually searched
        if self._should_cancel is None:
            # The space weather is checked where the search stopped: the cap
            # is a bound, rarely reached, not where the run goes.
            self.service.check_stop_time(cap_ns, space_weather=False)
            self.service.scSim.ConfigureStopTime(cap_ns)
            try:
                self.service.scSim.ExecuteSimulation()
            except RuntimeError as exc:
                self.service.log_last_known_state()
                raise_clear_execution_error(exc)
            self.service.check_space_weather(self.service.scSim.TotalSim.CurrentNanos)
        else:
            # Same reasoning as _advance_to() -- the safety cap above can
            # be many days of simulated (and possibly minutes of real
            # wall-clock) time, so a single unchunked ExecuteSimulation()
            # call up to it would be just as unresponsive to Abort as a
            # long duration/epoch propagate was. The registered event
            # (createNewEvent() above) stays active across chunk
            # boundaries -- it can still fire mid-chunk and end this
            # ExecuteSimulation() call early exactly as it would in one
            # unchunked call -- so chunking never delays detecting it,
            # only adds a should_cancel() checkpoint between chunks.
            #
            # Deliberately sized off the SCENARIO's own duration_days,
            # not cap_days (which is that same duration multiplied by
            # _EVENT_PROPAGATE_SAFETY_MULTIPLIER=10 -- a rarely-hit upper
            # bound on the search, not a meaningful step size): sizing
            # off cap_days would make each chunk ~10x too coarse relative
            # to how far into a real mission this event realistically
            # fires, right back to the same "Abort does nothing for a
            # long time" problem this whole fix exists for.
            typical_days = max(self.scenario.sim_settings.duration_days, 1.0)  # [d]
            step_ns = max(
                1,
                max(macros.sec2nano(self.scenario.sim_settings.dynamics_task_rate_s),
                    macros.sec2nano(typical_days * 86400.0) // _PROPAGATE_CANCEL_CHECK_FRAMES),
            )
            next_stop_ns = min(self._elapsed_ns + step_ns, cap_ns)
            while True:
                self.service.check_stop_time(next_stop_ns)
                self.service.scSim.ConfigureStopTime(next_stop_ns)
                try:
                    self.service.scSim.ExecuteSimulation()
                except RuntimeError as exc:
                    _logger.error(
                        "_run_propagate_event: ExecuteSimulation failed at t=%.1f s (cap %.1f s)",
                        next_stop_ns * macros.NANO2SEC, cap_ns * macros.NANO2SEC,
                    )
                    self.service.log_last_known_state()
                    raise_clear_execution_error(exc)
                if self.service.scSim.eventMap[event_name].occurCounter > 0:
                    break
                if self._should_cancel():
                    raise MissionEngineCancelled(self.service._extract_results(), summary)
                if next_stop_ns >= cap_ns:
                    break
                next_stop_ns = min(next_stop_ns + step_ns, cap_ns)

        # NOT scSim.terminate: confirmed directly against SimulationBaseClass.py
        # that ExecuteSimulation() unconditionally resets it to False as its
        # own very last statement, whether the loop broke early because a
        # terminal event fired or ran to natural completion -- checking it
        # here would always read False regardless of what actually happened
        # (caught by a live diagnostic once this was actually run: the event
        # demonstrably DID fire and stop the sim at the exact right instant,
        # yet this check still claimed it hadn't). The event's own
        # occurCounter (incremented inside EventHandlerClass.checkEvent()
        # only when its conditionFunction actually returns True) is the
        # real signal.
        if self.service.scSim.eventMap[event_name].occurCounter == 0:
            over = f" over {command.params['ground_station']!r}" if event_kind in PASS_EVENT_KINDS else ""
            raise MissionEngineError(
                f"{path}: propagate stop_condition='event' ({event_kind}{over}) for spacecraft {spacecraft_name!r} "
                f"did not occur within the {cap_days:.1f}-day safety cap"
            )
        # Unlike duration/epoch, there is no "requested" target here -- the
        # event fired at whatever (task-grid-snapped) instant Basilisk
        # actually detected it, so that IS the new baseline, not something
        # to track separately.
        self._elapsed_ns = self.service.scSim.TotalSim.CurrentNanos

    def _switch_condition(self, command: Command, handle, path: str) -> Callable:
        """The event condition of the start or end of a pass or an eclipse:
        its message turning on or off. One already under way when the
        propagate starts is not its start: the first sample only seeds it."""
        event_kind = command.params["event_kind"]
        message: Any
        if event_kind in PASS_EVENT_KINDS:
            station = command.params["ground_station"]
            message = self.service._access_out_msgs.get((station, handle.sc_object.ModelTag))
            if message is None:
                raise MissionEngineError(
                    f"{path}: propagate stop_condition='event' names unknown ground station {station!r}"
                )

            def is_on() -> bool:
                return bool(message.read().hasAccess)
        else:
            message = handle.eclipse_out_msg
            if message is None:
                raise MissionEngineError(f"{path}: this run has no eclipse model for "
                                         f"{command.params['spacecraft']!r}: add 'sun' to the third-body perturbers")

            def is_on() -> bool:
                return float(message.read().shadowFactor) < 1.0

        starts = event_kind.endswith("_start")
        seen: dict[str, bool | None] = {"previous": None}

        def condition(_parent_sim, is_on=is_on, handle=handle, starts=starts, seen=seen) -> bool:
            if seen["previous"] is None and not len(handle.recorder.times()):
                return False  # before the run's first step the message holds nothing yet
            now, previous = is_on(), seen["previous"]
            seen["previous"] = now
            return previous is not None and now != previous and now == starts

        return condition

    def _mu_m3_s2(self) -> float:
        """The central body's gravitational parameter [m^3/s^2] of the run."""
        if self.service.mu is None:
            raise MissionEngineError("the run has no central body yet")
        return float(self.service.mu)

    def _now_ns(self) -> int:
        """The simulation's clock [ns]."""
        sim: Any = self.service.scSim
        return int(sim.TotalSim.CurrentNanos)

    def _state_condition(self, command: Command, handle, lead_s: float) -> Callable:
        """The event condition of a state event (``engine.stop_events``)."""
        central = self.scenario.gravity.central_body
        mu = self._mu_m3_s2()
        planets: Any = self.service._planet_state_out_msgs
        body = stop_events.Body(central, mu, self.service.central_radius_m,
                                lambda: np.array(planets[central].read().J20002Pfix, dtype=float).reshape(3, 3))
        shift = (lambda r, v: kepler_shift(r, v, mu, lead_s)) if lead_s > 0.0 else None
        crossing = stop_events.Crossing(command.params["event_kind"], command.params, body, shift)

        def condition(_parent_sim, handle=handle, crossing=crossing) -> bool:
            payload = handle.sc_object.scStateOutMsg.read()
            return crossing.passed(np.array(payload.r_BN_N), np.array(payload.v_BN_N))

        return condition

    # -- maneuver ----------------------------------------------------------

    def _burn_controller(self, command: Command, path: str) -> Any:
        """The controller that flies the spacecraft's finite burns."""
        spacecraft_name = command.params["spacecraft"]
        handle = self.service.spacecraft_handles.get(spacecraft_name)
        if handle is None:
            raise MissionEngineError(f"{path}: maneuver names unknown spacecraft {spacecraft_name!r}")
        if handle.finite_burn_controller is None:  # built for every enabled finite burn: never
            raise MissionEngineError(f"{path}: this run was built without {spacecraft_name!r}'s finite burns")
        return handle.finite_burn_controller

    def _finite_burn_plan(self, command: Command, path: str) -> tuple[float, float, float]:
        """(delta-V [m/s], burn time [s], mass [kg]) of the finite burn
        ``command`` with the spacecraft's mass now, as commanded."""
        params = command.params
        mass = self._burn_controller(command, path).mass_kg()
        thrust, isp = float(params["thrust_n"]), float(params["isp_s"])
        if params.get("burn_time_s") is not None:
            time_s = float(params["burn_time_s"])
            delta_v = finite_burn.delta_v_m_s(time_s, mass, thrust, isp)
        else:
            delta_v = float(np.linalg.norm(np.array(params["delta_v_m_s"], dtype=float)))
            time_s = finite_burn.burn_time_s(delta_v, mass, thrust, isp)
        try:
            finite_burn.check_mass(delta_v, mass, isp)
        except finite_burn.FiniteBurnError as exc:
            raise MissionEngineError(f"{path}: {command.params['spacecraft']!r}: {exc}") from exc
        return delta_v, time_s, mass

    def _run_finite_burn(self, command: Command, summary: CommandSummary, path: str) -> None:
        """A ``maneuver`` with ``burn`` "finite": ignition now, thrust until
        the delta-V is given, with the simulation running meanwhile
        (``engine.finite_burn_controller``). The direction is the frame's at
        the planned point: here, or half the burn time on for a centred
        burn. ``steering`` "frame" keeps it in the frame, else it stays
        inertial."""
        from Basilisk.utilities import macros

        params = command.params
        controller = self._burn_controller(command, path)
        commanded, time_s, mass = self._finite_burn_plan(command, path)
        thrust, isp = float(params["thrust_n"]), float(params["isp_s"])
        frame, mu = params.get("frame", "inertial"), self._mu_m3_s2()
        r_m, v_m_s = controller.state()
        planned = kepler_shift(r_m, v_m_s, mu, 0.5 * time_s) if is_centered_burn(command) else (r_m, v_m_s)
        given = np.array(params["delta_v_m_s"], dtype=float)
        pointing = finite_burn_controller.frame_direction(frame, given / np.linalg.norm(given), *planned)
        executed = executed_delta_v(self.service, params["spacecraft"], commanded * pointing, path)  # [m/s]
        delta_v = float(np.linalg.norm(executed))
        if delta_v == 0.0:  # a Monte Carlo draw of -100 %: the burn does not happen
            return
        held, components = "inertial", executed / delta_v
        if params.get("steering", "inertial") == "frame" and frame != "inertial":
            axes = _vnb_basis(*planned) if frame == "vnb" else _rtn_basis(*planned)
            held, components = frame, np.array([np.dot(components, axis) for axis in axes])
        time_s = finite_burn.burn_time_s(delta_v, mass, thrust, isp)
        loss = finite_burn.gravity_loss_m_s(
            r_m, v_m_s, planned, mu, delta_v, mass, thrust, isp,
            lambda r, v: finite_burn_controller.frame_direction(held, components, r, v))

        step_s = self.scenario.sim_settings.dynamics_task_rate_s
        start_ns = self._now_ns()
        used_before = controller.propellant_used_kg
        controller.start(start_ns * macros.NANO2SEC, delta_v, held, components, thrust, isp, step_s, loss)
        step_ns = macros.sec2nano(step_s)
        self._elapsed_ns = start_ns  # the last step reached, which a requested time may lie past
        self._advance_to(start_ns + finite_burn_controller.steps_of(time_s, step_s) * step_ns, summary)
        while controller.burning:  # a rounding of the last step, or a mass another controller changed
            self._advance_to(self._elapsed_ns + step_ns, summary)
        summary.burns.append(BurnReport(
            label=command.label, spacecraft=params["spacecraft"], start_s=start_ns * macros.NANO2SEC,
            burn_time_s=time_s, delta_v_m_s=delta_v, propellant_kg=controller.propellant_used_kg - used_before,
            gravity_loss_m_s=loss))

    def _run_maneuver(self, command: Command, summary: CommandSummary, path: str) -> None:
        from Basilisk.utilities import simHelpers

        if is_finite_burn(command):
            self._run_finite_burn(command, summary, path)
            return
        spacecraft_name = command.params["spacecraft"]
        handle = self.service.spacecraft_handles.get(spacecraft_name)
        if handle is None:
            raise MissionEngineError(f"{path}: maneuver names unknown spacecraft {spacecraft_name!r}")

        delta_v_m_s = np.array(command.params["delta_v_m_s"], dtype=float)  # [m/s]
        frame = command.params.get("frame", "inertial")

        pos_ref = handle.sc_object.dynManager.getStateObject(handle.sc_object.hub.nameOfHubPosition)
        vel_ref = handle.sc_object.dynManager.getStateObject(handle.sc_object.hub.nameOfHubVelocity)
        r_bn_n = simHelpers.EigenVector3d2np(pos_ref.getState())  # [m]
        v_bn_n = simHelpers.EigenVector3d2np(vel_ref.getState())  # [m/s]

        if frame == "inertial":
            delta_v_n = delta_v_m_s
        else:
            basis = _vnb_basis if frame == "vnb" else _rtn_basis  # "rtn" -- validated by Command.validate()
            axis1, axis2, axis3 = basis(r_bn_n, v_bn_n)
            delta_v_n = delta_v_m_s[0] * axis1 + delta_v_m_s[1] * axis2 + delta_v_m_s[2] * axis3

        apply_burn(self.service, vel_ref, spacecraft_name, r_bn_n, v_bn_n, delta_v_n, path)

    # -- lambert_transfer ----------------------------------------------------

    def _run_lambert_transfer(self, command: Command, summary: CommandSummary, path: str) -> None:
        """Solves for the impulsive delta-V that takes the spacecraft from
        its CURRENT state (read live, like ``maneuver``) to
        ``params['target_position_m']`` after ``params['time_of_flight_s']``,
        via Basilisk's own ``lambertPlanner`` -> ``lambertSolver`` ->
        ``lambertValidator`` chain (confirmed against
        ``examples/scenarioLambertSolver.py``'s own usage), then applies it
        immediately the same way ``_run_maneuver`` does -- this command
        always burns NOW; ``time_of_flight_s`` is purely "how long until
        arrival", not a separate delay before the burn.

        Run in a throwaway, single-task, 2-tick mini ``SimBaseClass`` (not
        the live ``self.service.scSim``) fed a literal snapshot of the
        current truth state -- ``lambertValidator`` only reports a
        convergence a solution needs at least 2 ticks of IDENTICAL input to
        satisfy (confirmed directly against lambertValidator.cpp: its own
        convergence check compares each tick's delta-V against the
        PREVIOUS tick's, zero-initialized at ``Reset()``, so a single tick
        always reads unconverged) -- a real, deterministic requirement of
        the module itself, not a workaround for noise. Confirmed directly
        against a real Basilisk build (matching
        ``examples/scenarioLambertSolver.py``'s own configuration almost
        exactly) that the resulting delta-V, applied at the maneuver point
        and propagated forward by ``time_of_flight_s``, lands within
        floating-point noise of the target position.
        """
        from Basilisk.architecture import messaging
        from Basilisk.fswAlgorithms import lambertPlanner, lambertSolver, lambertValidator
        from Basilisk.utilities import SimulationBaseClass, macros, simHelpers

        spacecraft_name = command.params["spacecraft"]
        handle = self.service.spacecraft_handles.get(spacecraft_name)
        if handle is None:
            raise MissionEngineError(f"{path}: lambert_transfer names unknown spacecraft {spacecraft_name!r}")
        if self.service.mu is None:
            raise MissionEngineError(f"{path}: lambert_transfer needs a central-body gravitational parameter")

        target_position_m = np.array(command.params["target_position_m"], dtype=float)
        time_of_flight_s = float(command.params["time_of_flight_s"])
        num_revolutions = int(command.params.get("num_revolutions", 0))
        max_distance_target_m = float(command.params.get("max_distance_target_m", 1000.0))
        min_orbit_radius_m = float(command.params.get("min_orbit_radius_m", 0.0))

        pos_ref = handle.sc_object.dynManager.getStateObject(handle.sc_object.hub.nameOfHubPosition)
        vel_ref = handle.sc_object.dynManager.getStateObject(handle.sc_object.hub.nameOfHubVelocity)
        r_bn_n = simHelpers.EigenVector3d2np(pos_ref.getState())  # [m]
        v_bn_n = simHelpers.EigenVector3d2np(vel_ref.getState())  # [m/s]

        lamSim = SimulationBaseClass.SimBaseClass()
        lam_task_name = "lambertTask"
        lam_process = lamSim.CreateNewProcess("lambertProcess")
        # Same cadence as examples/scenarioLambertSolver.py's fswStep --
        # arbitrary (this mini-sim never propagates dynamics), just needs
        # to be fast enough that 2 ticks complete well within
        # time_of_flight_s/maneuverTime=0 (irrelevant here either way).
        lam_process.addTask(lamSim.CreateNewTask(lam_task_name, macros.sec2nano(30.0)))

        nav_state = messaging.NavTransMsgPayload()
        nav_state.r_BN_N = list(r_bn_n)
        nav_state.v_BN_N = list(v_bn_n)
        nav_msg = messaging.NavTransMsg().write(nav_state)

        lam_planner = lambertPlanner.LambertPlanner()
        lam_planner.ModelTag = "lambertPlanner"
        lam_planner.setR_TN_N(target_position_m)
        lam_planner.setFinalTime(time_of_flight_s)
        lam_planner.setManeuverTime(0.0)  # burn now -- see docstring
        lam_planner.setMu(self.service.mu)
        lam_planner.setNumRevolutions(num_revolutions)
        lam_planner.navTransInMsg.subscribeTo(nav_msg)

        lam_solver = lambertSolver.LambertSolver()
        lam_solver.ModelTag = "lambertSolver"
        lam_solver.lambertProblemInMsg.subscribeTo(lam_planner.lambertProblemOutMsg)

        lamSim.AddModelToTask(lam_task_name, lam_planner, 98)
        lamSim.AddModelToTask(lam_task_name, lam_solver, 97)

        # With whole revolutions on the way two orbits reach the target in time (validation EV-2): both are
        # tried, and the one with the smaller burn flies.
        validators, recorders = [], []
        for solution in (1, 2) if num_revolutions else (1,):
            lam_validator = lambertValidator.LambertValidator()
            lam_validator.ModelTag = f"lambertValidator{solution}"
            lam_validator.setLambertSolutionSpecifier(solution)
            lam_validator.setFinalTime(time_of_flight_s)
            lam_validator.setManeuverTime(0.0)
            lam_validator.setMaxDistanceTarget(max_distance_target_m)
            lam_validator.setMinOrbitRadius(min_orbit_radius_m)
            lam_validator.setUncertaintyStates(np.zeros((6, 6)))
            lam_validator.setUncertaintyDV(0.0)
            lam_validator.setDvConvergenceTolerance(1.0)
            lam_validator.navTransInMsg.subscribeTo(nav_msg)
            lam_validator.lambertProblemInMsg.subscribeTo(lam_planner.lambertProblemOutMsg)
            lam_validator.lambertPerformanceInMsg.subscribeTo(lam_solver.lambertPerformanceOutMsg)
            lam_validator.lambertSolutionInMsg.subscribeTo(lam_solver.lambertSolutionOutMsg)
            lamSim.AddModelToTask(lam_task_name, lam_validator, 96)
            validators.append(lam_validator)
            recorders.append((lam_validator.dvBurnCmdOutMsg.recorder(), lam_validator.lambertValidatorOutMsg.recorder()))
            for recorder in recorders[-1]:
                lamSim.AddModelToTask(lam_task_name, recorder)

        lamSim.InitializeSimulation()
        lamSim.ConfigureStopTime(macros.sec2nano(60.0))  # 2 identical ticks -- see docstring
        lamSim.ExecuteSimulation()

        failed_fields = [
            "failedValidLambert", "failedNumIterationsLambert", "failedXToleranceLambert",
            "failedXSolutionConvergence", "failedDvSolutionConvergence",
            "failedDistanceTargetConstraint", "failedOrbitRadiusConstraint",
        ]
        found = []
        for commands, checks in recorders:
            last_failures = {f: int(getattr(checks, f)[-1]) for f in failed_fields}
            if not any(last_failures.values()):
                found.append(np.array(commands.dvInrtlCmd)[-1])
        if not found:
            reasons = ", ".join(f for f, failed in last_failures.items() if failed)
            raise MissionEngineError(
                f"{path}: lambert_transfer found no valid Delta-V solution for spacecraft "
                f"{spacecraft_name!r} -- lambertValidator reported: {reasons}"
            )

        delta_v_n = min(found, key=np.linalg.norm)
        apply_burn(self.service, vel_ref, spacecraft_name, r_bn_n, v_bn_n, delta_v_n, path)

    # -- assignment ----------------------------------------------------------

    def _run_assignment(self, command: Command, summary: CommandSummary, path: str) -> None:
        """Varies a live controller parameter mid-mission (e.g. reducing
        station-keeping thrust for a later mission phase) -- this
        project's own design, scoped to the specific knobs listed in
        ``_ASSIGNMENT_ATTRIBUTES`` (see that constant's comment for why
        this is a hand-listed whitelist rather than generic attribute
        access). ``assignment.target`` is ``"<spacecraft>.<controller>.<parameter>"``,
        e.g. ``"sat-1.station_keeping.thrust_n"``. ``"<spacecraft>.power.mode"``
        sets the system mode the spacecraft is in (``schema.power_modes``).
        """
        target = command.params["target"]
        value = command.params["value"]
        parts = target.split(".")
        if len(parts) != 3:
            raise MissionEngineError(
                f"{path}: assignment.target {target!r} must have exactly 3 dotted segments "
                "('<spacecraft>.<controller>.<parameter>', e.g. 'sat-1.station_keeping.thrust_n')"
            )
        spacecraft_name, controller_key, parameter_key = parts

        handle = self.service.spacecraft_handles.get(spacecraft_name)
        if handle is None:
            raise MissionEngineError(f"{path}: assignment.target names unknown spacecraft {spacecraft_name!r}")
        if target == power_modes.mode_target(spacecraft_name):
            self._set_power_mode(handle, spacecraft_name, value, path)
            return

        controller_attr = _ASSIGNMENT_CONTROLLERS.get(controller_key)
        if controller_attr is None:
            raise MissionEngineError(
                f"{path}: assignment.target names controller {controller_key!r}, must be one of "
                f"{sorted([*_ASSIGNMENT_CONTROLLERS, power_modes.TARGET_CONTROLLER])}"
            )
        controller = getattr(handle, controller_attr)
        if controller is None:
            raise MissionEngineError(
                f"{path}: spacecraft {spacecraft_name!r} has no {controller_key} configured (assignment.target "
                f"{target!r})"
            )

        live_attr = _ASSIGNMENT_ATTRIBUTES.get(parameter_key)
        if live_attr is None:
            raise MissionEngineError(
                f"{path}: assignment.target names parameter {parameter_key!r}, must be one of "
                f"{sorted(_ASSIGNMENT_ATTRIBUTES)}"
            )
        setattr(controller, live_attr, float(value))

    def _set_power_mode(self, handle, spacecraft_name: str, mode, path: str) -> None:
        """Puts the spacecraft in the system mode ``mode`` of its power
        budget from now on (``engine.power_modes``)."""
        from Basilisk.utilities import macros

        from .power_modes import PowerModeError

        if handle.run_power is None:
            raise MissionEngineError(f"{path}: the run of {spacecraft_name!r} does not follow its power budget "
                                     "(budgets.run), so it has no system mode to set")
        sim: Any = self.service.scSim  # built: a command runs in the simulation
        try:
            handle.run_power.set_mode(mode, sim.TotalSim.CurrentNanos * macros.NANO2SEC)
        except PowerModeError as exc:
            raise MissionEngineError(f"{path}: {exc}") from exc

    # -- report ----------------------------------------------------------------

    def _run_report(self, command: Command, summary: CommandSummary, path: str) -> None:
        """Snapshots the CURRENT (most recently recorded) value of each
        requested series -- deliberately not the whole time history
        ``ResultSet`` already carries (that's always available from
        :meth:`run`'s own return value); a report command's job is to
        capture "what were these values at the moment this ran", matching
        GMAT's ``Report`` command semantics, the closest real-world
        analogue for this command kind.
        """
        from Basilisk.utilities import macros

        result = self.service._extract_results()
        requested = command.params.get("series", [])
        names = requested if requested else sorted(result.series)
        missing = [name for name in names if name not in result.series]
        if missing:
            raise MissionEngineError(f"{path}: report.series names not found in the result set: {missing}")

        # A recorder only gets its first sample once ExecuteSimulation() has
        # actually ticked at least once (InitializeSimulation() alone does
        # NOT produce one -- confirmed directly, not assumed: see the
        # ResultSet-construction fix in engine/results.py's TimeSeries), so
        # a report command placed before any propagate command has ever run
        # has nothing to snapshot yet. A clear, specific error beats a bare
        # IndexError from indexing an empty array.
        empty = [name for name in names if len(result.series[name].time_s) == 0]
        if empty:
            raise MissionEngineError(
                f"{path}: report.series {empty} have no recorded samples yet -- add a propagate command before "
                "this report (a recorder's first sample only exists once the simulation has actually run, not "
                "just been built)"
            )

        snapshot = {name: np.array(result.series[name].data[-1]) for name in names}
        t_s = self.service.scSim.TotalSim.CurrentNanos * macros.NANO2SEC
        summary.reports.append(ReportEntry(label=command.label, t_s=t_s, values=snapshot))

    # -- if / while --------------------------------------------------------

    def _run_if(self, command: Command, summary: CommandSummary, path: str) -> None:
        if self._evaluate_condition(command.params["condition"], path):
            self._run_commands(command.children, summary, f"{path}.children")

    def _run_while(self, command: Command, summary: CommandSummary, path: str) -> None:
        iterations = 0
        while self._evaluate_condition(command.params["condition"], path):
            self._run_commands(command.children, summary, f"{path}.children[{iterations}]")
            iterations += 1
            if iterations > _WHILE_MAX_ITERATIONS:
                raise MissionEngineError(
                    f"{path}: while loop exceeded {_WHILE_MAX_ITERATIONS} iterations -- its condition never "
                    "became false (a likely infinite loop, not a slow one)"
                )

    def _evaluate_condition(self, expression: str, path: str) -> bool:
        # Not eval(): see schema.command.evaluate_condition (finding S-02).
        try:
            return bool(evaluate_condition(expression, self._script_context()))
        except Exception as exc:
            raise MissionEngineError(f"{path}: condition {expression!r} failed to evaluate: {exc}") from exc

    def _script_context(self) -> dict[str, Any]:
        """Read-only-by-convention namespace exposed to ``if``/``while``
        conditions and ``script_block`` code: ``t_s`` (elapsed mission
        time [s]) and ``spacecraft`` (``{name: {"r_BN_N", "v_BN_N",
        "altitude_m", "mass_kg"}}`` for every spacecraft, read directly off
        each one's live ``scStateOutMsg``/``hub.mHub`` -- this project's
        own design, not a Basilisk API (there is no Basilisk concept of a
        user-scriptable mission condition); intentionally narrow rather
        than exposing every possible quantity, matching this schema's
        general preference for a small, explicit, well-documented surface
        over a generic passthrough.
        """
        from Basilisk.utilities import macros

        central_body_name = self.scenario.gravity.central_body
        central_body_radius_m = self.service.grav_factory.gravBodies[central_body_name].radEquator  # [m]

        spacecraft: dict[str, dict[str, Any]] = {}
        for name, handle in self.service.spacecraft_handles.items():
            payload = handle.sc_object.scStateOutMsg.read()
            r_bn_n = np.array(payload.r_BN_N)
            v_bn_n = np.array(payload.v_BN_N)
            spacecraft[name] = {
                "r_BN_N": r_bn_n,
                "v_BN_N": v_bn_n,
                "altitude_m": float(np.linalg.norm(r_bn_n)) - central_body_radius_m,
                "mass_kg": handle.sc_object.hub.mHub,
            }

        return {
            "t_s": self.service.scSim.TotalSim.CurrentNanos * macros.NANO2SEC,
            "duration_days": self.scenario.sim_settings.duration_days,
            "spacecraft": spacecraft,
        }

    # -- script_block --------------------------------------------------------

    def _run_script_block(self, command: Command, summary: CommandSummary, path: str) -> None:
        """Executes ``script_block.code`` as full, unrestricted Python
        (``exec`` with real builtins, not a sandbox) against
        :meth:`_script_context` plus ``service``/``scenario``/``summary``.

        This is a deliberate trust boundary, not an oversight: a
        ``script_block`` command is authored by whoever writes the
        mission sequence, exactly like a GMAT/FreeFlyer script command
        (or, for that matter, the Python scenario scripts this whole
        checkout's ``examples/`` directory already consists of) -- only
        run a scenario file you trust, the same rule that already applies
        to running any Python script at all. :meth:`run` refuses to start
        a sequence containing one unless ``allow_scripts`` is set, so a
        scenario from someone else cannot run code without the user
        knowing (SRS-S-03).
        """
        # One namespace, used as globals: with separate globals and locals, a
        # function in the script cannot see spacecraft, t_s and the rest
        # (audit L1).
        context: dict[str, Any] = {"__builtins__": __builtins__, **self._script_context()}
        context["service"] = self.service
        context["scenario"] = self.scenario
        context["summary"] = summary
        try:
            exec(command.params["code"], context)  # noqa: S102 -- by design, after consent (run())
        except Exception as exc:
            raise MissionEngineError(f"{path}: script_block raised {type(exc).__name__}: {exc}") from exc
