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

"""Runs a spacecraft's flight software as an external program,
software-in-the-loop, against the Basilisk dynamics (SRS-F-19).

The scenario runs as it always does (results, plots), with three
additions:

* **The bridge**, a SysModel added right after the spacecraft's last
  flight-software module (:class:`_BridgeSimulation` adds it as the
  service builds the task, so it runs at that module's priority, next in
  order). Each step it reads the inputs as the modules read them, sends
  them to the program, waits for its outputs, compares them with what the
  modules just wrote, and writes the program's actuator commands into
  the modules' output messages, which the actuators read.
* **The reset tap**, last in the task, which keeps the inputs as they
  stand once every model has reset (the program's RESET).
* **The comparison** (:mod:`.report`).

The spacecraft's own modules keep running: they are the reference, and
they see the same inputs as the program. The program flies the
spacecraft through its commands. The same-step latency holds because
:func:`..fsw_export.capture.read_graph` refuses a chain where any model
between the first and the last module would see a difference.
"""

from __future__ import annotations

import contextlib
import copy
import random
import secrets
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

from .. import output_provenance
from ..engine.long_run import PARTIALS_EVERY, PARTIALS_NONE, Partials
from ..hashing import file_sha256  # sil.runner.file_sha256, as callers import it
from . import native
from .bridge import make_classes, port_specs
from .commands import CommandPlan, event_rows
from .contract import CONTRACT_VERSION, UNKNOWN_DIGEST, SilError
from .debug import read_log
from .faults import schedule_for
from .guidance import GuidanceTap
from .pacing import Pacer
from .process import Program, attach_command, attach_hint, check_binary, describe_exit_status
from .report import Comparator, SilFailure, SilReport, payload_values, timing_histogram, timing_summary
from .session import Expected, SimulationSide, Timeouts
from .telemetry_link import PacketTap, TelemetryLink
from .trace import folder_name, recorder, with_trace_log
from .transport import Listener, PipeLink

__all__ = ["LiveState", "OtherProgram", "SilCancelled", "SilLoop", "SilOptions", "SilRunError", "WheelLoop", "attach_command",
           "attach_hint", "check_binary", "check_runnable", "describe_exit_status", "file_sha256", "run_sil"]

#: The note of a run whose program reads sensors (decision CFT-1).
OWN_ESTIMATE = ("the program reads the spacecraft's sensors: its estimates and commands are its own, so the residuals "
                "show how it differs from the app's flight software, not an error. Judge it by the pointing error and "
                "the pass or fail criteria")


@dataclass(frozen=True)
class OtherProgram:
    """The program of another spacecraft of the same run (slice SW-25)."""

    spacecraft: str
    binary: str
    expected_sha256: str | None = None  # as SilOptions.expected_sha256


@dataclass
class SilOptions:
    binary: str
    timeouts: Timeouts = field(default_factory=Timeouts)
    transport: str = "auto"  # "auto", "unix", "tcp" or "pipe" (slice FIL-06: exports with fsw_transport_pipe.c)
    expected_sha256: str | None = None  # what the user agreed to run; checked again before launch
    # Debug mode (FSW-UX-16): no handshake or step time limit and no deadline (``timeouts`` is not used),
    # and the program's process id and an attach command are given to ``on_started``.
    debug: bool = False
    # A command the program is started through, such as ["gdb", "--args"] or ["valgrind"]; implies debug
    # mode. The wrapper gets this process's terminal (stdin and output), so its output is not kept.
    wrapper: list[str] = field(default_factory=list)
    # Where the program's whole output is written and kept; None: a temporary file, kept only when the run
    # fails (its path is in SilFailure.log_path).
    log_path: str | None = None
    # Stop at the first step whose |residual| (in that signal's own unit) is over this (review FSW-UX-15, slice
    # SW-15): a long run that went wrong early ends there, as a failed run with that step's inputs. None: never.
    stop_above: float | None = None
    # Record the run's traces, report and output into this folder (review FSW-UX-11, slice SW-08; sil.trace).
    # None: not recorded.
    trace_dir: str | None = None
    # Python test files (slice SW-13, sil.testing) the caller runs on the finished run: run_sil does not read
    # them. The app's SIL form sets them once the user has agreed that their code may run.
    test_files: tuple[str, ...] = ()
    # Real-time pacing (idea I42-23, sil.pacing): 1 holds each step to the host's clock, 2 twice as fast.
    # None: as fast as the program answers.
    pace: float | None = None
    # The run's messages as CCSDS packets to a UDP port of this computer, for ground software (slice SW-21).
    # None: not sent.
    telemetry: TelemetryLink | None = None
    # The run's ground link (ground_link.session.GroundLinkSession); its packets hold what the programs wrote. None: none.
    ground_link: object | None = None
    # The run's link to NASA cFS (cfs.session.CfsSession), which also keeps the pace. None: none.
    cfs: object | None = None
    # The programs of more spacecraft, flown in the same run (slice SW-25). They take these options too,
    # without the wrapper, the log path, the pacing and the test files, which are the first program's.
    others: tuple[OtherProgram, ...] = ()

    @property
    def debugging(self) -> bool:
        return self.debug or bool(self.wrapper)


@dataclass(frozen=True)
class LiveState:
    """What a SIL run has shown so far, for the live panel (review
    FSW-UX-15, slice SW-15): the steps answered, the simulation time, the
    largest |residual| so far with its signal, time and unit, the limit of
    "stop above", and the sampled residuals and commands
    (:meth:`.report.Comparator.live_result`)."""

    spacecraft: str
    steps: int
    expected_steps: int
    time_s: float  # [s]
    worst: float
    worst_signal: str
    worst_time_s: float  # [s]
    worst_unit: str
    dropped_steps: int
    stop_above: float | None
    result: object  # engine.results.ResultSet


@dataclass
class WheelLoop:
    """Wheel firmware in the same run (firmware in the loop, slice FIL-19,
    owner answer Q4): ``plants`` as ``SimulationService(wheel_plants=...)``,
    on a run copy whose step is the device period. The program still steps
    at the flight software's period, every ``hold_steps`` device steps, and
    its configuration digest is checked against ``scenario``, the scenario
    before the copy."""

    plants: dict
    hold_steps: int
    scenario: object


class SilCancelled(Exception):
    """The user stopped the run; what was simulated and compared so far."""

    def __init__(self, partial_result, report: SilReport):
        super().__init__("SIL run cancelled")
        self.partial_result = partial_result
        self.report = report


class SilRunError(SilError):
    """The run failed; ``report`` holds what was measured and the program's
    output, ``failure`` where and how it failed."""

    def __init__(self, message: str, report: SilReport | None, failure: SilFailure | None = None):
        super().__init__(message)
        self.report = report
        self.failure = failure


def check_runnable(scenario, spacecraft_name: str) -> None:
    """:class:`SilError` when this scenario's spacecraft cannot be run in
    the loop."""
    from ..engine import long_run
    from ..fsw_export.capture import CaptureError, check_exportable

    try:
        check_exportable(scenario, spacecraft_name)
    except CaptureError as exc:
        raise SilError(str(exc)) from None
    if long_run.needs_segments(scenario):
        raise SilError("SIL runs one simulation; this run is longer than one segment. Shorten the duration.")


class _Flight:
    """One spacecraft's program in the run: its process, its link, its
    bridge in the simulation, and its report. The steps of its life are
    the methods, in order; :class:`SilLoop` takes every flight through each
    of them."""

    def __init__(self, spacecraft: str, options: SilOptions):
        """The program checked, before anything is built."""
        self.spacecraft = spacecraft
        self.binary = check_binary(options.binary)
        self.options = options = with_trace_log(options)
        self.sha256 = file_sha256(self.binary)
        if options.expected_sha256 is not None and self.sha256 != options.expected_sha256:
            raise SilError(f"{self.binary} changed after you confirmed it (SHA-256 {self.sha256[:16]}..., confirmed "
                           f"{options.expected_sha256[:16]}...); start the run again")
        if options.wrapper and shutil.which(options.wrapper[0]) is None:
            raise SilError(f"the wrapper {options.wrapper[0]} was not found")
        self.timeouts = Timeouts.debug() if options.debugging else options.timeouts
        self.session: SimulationSide | None = None
        self.listener = self.program = self.record = None
        self.failed = False

    def prepare(self, service, bridge, graph, reset_tap, flown, hold: int, notes: list[str], duration_s: float) -> None:
        """What the run expects of the program, from the built simulation."""
        from ..fsw_export.digest import fsw_config_digest

        self.bridge, self.graph, self.reset_tap, self.flown, self.hold = bridge, graph, reset_tap, flown, hold
        rate_ns = graph.rate_ns * hold  # [ns] the program's period
        self.expected = Expected(port_specs(graph, graph.inputs), port_specs(graph, graph.outputs),
                                 port_specs(graph, graph.telemetry), rate_ns, port_specs(graph, graph.sensors))
        self.report = SilReport(spacecraft=self.spacecraft, binary=str(self.binary), binary_sha256=self.sha256,
                                fsw_name="", fsw_config_digest="",
                                scenario_config_digest=fsw_config_digest(flown, self.spacecraft),
                                contract_version=CONTRACT_VERSION, rate_ns=rate_ns, address_kind="",
                                warnings=list(notes), provenance=output_provenance.scenario_record(flown))
        self.layouts = {name: mtype.layout for name, mtype in graph.message_types.items()}
        self.faults = _faults(flown, self.spacecraft, self.expected, self.layouts, self.report)
        self.expected_steps = int(duration_s * 1e9 // rate_ns) + 1
        self.comparator = Comparator(self.expected.outputs, self.expected.telemetry, self.layouts,
                                     self.expected_steps)
        service.scSim.AddModelToTask(getattr(service, "fsw_task_name", service.dyn_task_name), reset_tap.model, -10**6)

    def start(self, on_started) -> None:
        """The link opened and the program started."""
        transport = self.options.transport
        try:
            self.listener = PipeLink() if transport == "pipe" else Listener(transport)
        except OSError as exc:  # no socket could be opened: a SilError like the rest, not a raw OSError (L23)
            raise SilError(f"could not open the link for the flight software ({transport}): {exc}") from exc
        self.report.address_kind = self.listener.kind
        if native.there():
            of = native.NativeTransport
            self.listener.transport_of = of.of_pipes if self.listener.kind == PipeLink.kind else of.of_socket
        self.token = secrets.token_hex(16)
        # Again, right before the start: building the simulation above takes seconds, and a program swapped in
        # meanwhile must not run (security analysis S-15).
        if file_sha256(self.binary) != self.sha256:
            self.listener.close()
            raise SilError(f"{self.binary} changed after you confirmed it (while the simulation was being built); "
                           "start the run again")
        self.program = _start(self.binary, self.listener, self.token, self.options, on_started)

    def _open_record(self) -> None:
        """What keeps the run's messages, whose inputs are known only once the program has said what it reads."""
        self.record = GuidanceTap(recorder(self.options, self.expected, self.report), self.expected.inputs,
                                  list(self.expected.outputs) + list(self.expected.telemetry), self.layouts)
        if self.options.telemetry is not None:
            self.record = PacketTap(self.record, self.options.telemetry, self.graph)

    def _take_sensors(self) -> None:
        """The sensors that the program reads, as inputs of the simulation too."""
        read = {port.name for port in self.expected.inputs}
        sensors = [port for port in self.graph.sensors if port.name in read]
        by_name = {port.name: port for port in self.graph.inputs + sensors}
        self.graph.inputs[:] = [by_name[port.name] for port in self.expected.inputs]
        for signal in self.faults.keep_inputs(self.expected.inputs):
            self.report.warnings.append(f"the fault on {signal} does nothing: the program does not read this sensor")
        if sensors:
            self.report.warnings.append(OWN_ESTIMATE)

    def connect(self, cancel: Callable[[], bool]) -> None:
        """The program's ``HELLO`` checked and the bridge made ready."""
        program, report = self.program, self.report

        def gone() -> str | None:
            reason = program.exit_reason()
            return reason or ("stopped before the flight software connected" if cancel() else None)

        try:
            transport = self.listener.accept(self.timeouts.handshake_s, gone)
        except SilError as exc:
            raise SilError(f"{self.binary.name} did not connect: {exc}") from None
        self.session = SimulationSide(transport, self.token, self.expected, self.timeouts,
                                      lambda: program.exit_reason(wait_s=2.0), should_stop=cancel)
        hello = self.session.handshake()
        self._take_sensors()
        self._open_record()
        report.fsw_name = hello.name
        report.contract_version = hello.version
        report.fsw_config_digest = hello.config_digest
        if hello.config_digest == UNKNOWN_DIGEST:
            report.warnings.append("not exported from SpaceMissionStudio (no configuration digest)")
        elif hello.config_digest != report.scenario_config_digest:
            report.warnings.append("stale export: built from another configuration than this scenario's")
        self.bridge.declared = list(hello.commands)
        commands = _commands(self.flown, self.spacecraft)
        note = commands.check(hello)
        if note:
            report.warnings.append(note)
        options = self.options
        self.bridge.configure(self.graph, self.session, self.comparator, self.reset_tap, report, options.stop_above,
                              self.record, self.hold, self.faults, Pacer(options.pace) if options.pace else None,
                              commands, self.expected_steps)

    def cancelled(self) -> None:
        _finish(self.report, self.bridge, self.comparator)
        self.report.warnings.append("cancelled before the end")
        self.session.bye()
        self.program.stop(self.timeouts.bye_s)

    def complete(self, result, cancel: Callable[[], bool]) -> None:
        """The run reached its end: the report finished, the program told so."""
        _finish(self.report, self.bridge, self.comparator)
        self.record.keep(self.report)
        self.report.completed = True
        if result.provenance is not None:  # the run flown: the SIL copy, without its sequence or Monte Carlo
            self.report.provenance["run"] = result.provenance_record()
        self.session.bye()
        # Our end closes first: the program then sees the link end and exits
        # at once (fsw_transport_socket.c reads to the end before it closes,
        # so its last frame is never lost; audit M15).
        self.session.transport.close()
        # A wrapper (a debugger) may stay open after the program has ended: wait until the engineer quits it.
        self.program.stop(None if self.options.wrapper else self.timeouts.bye_s, cancel)
        self.report.debug = read_log(self.program.log_path)

    def stop_failed(self, reason: str, cancel: Callable[[], bool]) -> None:
        """The run failed, here or in another flight: the program told and
        stopped, and what was measured so far put into the report."""
        if self.session is not None:
            self.session.send_error(f"the simulation stopped the run: {reason}")
            self.session.transport.close()
        _finish(self.report, self.bridge, self.comparator)
        self.program.stop(None if self.options.wrapper else 0.5, cancel)
        self.report.log_tail = self.program.log_tail()
        self.report.debug = read_log(self.program.log_path)

    def fail(self, message: str) -> SilFailure:
        """Where this flight failed; its program's output is kept."""
        self.failed = True
        failure = _failure(self.bridge, self.program, self.graph, self.layouts)
        failure.message = _failure_message(message, failure, self.program)
        failure.log_path = self.program.close(keep_log=True)
        self.report.failure = failure  # in memory only: the report's JSON has it as its first warning
        return failure

    def close(self) -> None:
        """Whatever is still open; safe at every point of the flight's life."""
        if self.program is not None:
            self.program.stop(0.5)
            if not self.report.log_tail:
                self.report.log_tail = self.program.log_tail()
        if self.session is not None:
            self.session.transport.close()
        if self.listener is not None:
            self.listener.close()
        if self.program is not None and not self.failed:
            self.program.close(keep_log=False)
        if self.record is None and self.program is not None:
            self._open_record()  # a program that never connected: its report is kept too
        if self.record is not None:
            self.record.close(self.report)
        if self.program is not None:
            self.bridge.close()


def _flights(spacecraft_name: str, options: SilOptions) -> list[_Flight]:
    """The first program's flight, then one per :class:`OtherProgram`."""
    names = [spacecraft_name, *(o.spacecraft for o in options.others)]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise SilError(f"{twice[0]} is given more than one program")
    flights = [_Flight(spacecraft_name, options)]
    folders = {}
    for k, other in enumerate(options.others, start=1):
        folder = folder_name(other.spacecraft)
        folders[other.spacecraft] = folder if folder not in folders.values() else f"{folder}_{k}"
        flights.append(_Flight(other.spacecraft, replace(
            options, binary=other.binary, expected_sha256=other.expected_sha256, debug=options.debugging, wrapper=[],
            log_path=None, pace=None, test_files=(), others=(),
            telemetry=options.telemetry.of_spacecraft(k) if options.telemetry is not None else None,
            trace_dir=str(Path(options.trace_dir) / folders[other.spacecraft]) if options.trace_dir else None)))
    return flights


class SilLoop:
    """The flights of one SIL run and the simulation they fly in, in three
    steps: :meth:`service` gives the simulation to build, :meth:`built`
    puts the flights into it once it is built, and :meth:`fly` runs it.
    :func:`run_sil` takes them in one go. A Monte Carlo case
    (:mod:`.batch`) sets its drawn values between the last two."""

    def __init__(self, scenario, spacecraft_name: str, options: SilOptions, flown=None, hold_steps: int = 1):
        """``flown``: the scenario the reports are of, when ``scenario`` is
        a run copy of it (:class:`WheelLoop`)."""
        if options.cfs is not None and options.pace is not None:
            raise SilError("a run with cFS is at real time by itself: leave out the pace")
        self.options = options
        self.flights = _flights(spacecraft_name, options)
        for flight in self.flights:
            check_runnable(scenario, flight.spacecraft)
        self.flown, self.hold_steps = scenario if flown is None else flown, hold_steps
        self.run, self.notes = _sil_copy(scenario, options)

    def service(self, _scenario=None, **settings):
        """The run's ``SimulationService``, not built yet, that puts each
        bridge after its spacecraft's last flight-software module.
        ``settings`` as the service's; the scenario is the run copy."""
        from ..engine.service import SimulationService
        from ..fsw_export.capture import CaptureError, read_graph

        bridge_class, self._reset_tap_class, simulation_class = make_classes()
        with _same_random_numbers():  # a Monte Carlo case draws what it draws without the program
            dry = SimulationService(copy.deepcopy(self.run))
            dry.build(initialize=False)
        try:
            self._tags = [read_graph(dry, f.spacecraft).last_tag for f in self.flights]
        except CaptureError as exc:
            raise SilError(str(exc)) from None
        self._bridges = {tag: bridge_class() for tag in self._tags}
        return SimulationService(self.run, simulation_class=simulation_class(self._bridges), **settings)

    def built(self, service) -> None:
        """``service`` is built and not initialized: each flight is made
        ready for it."""
        from ..fsw_export.capture import CaptureError, read_graph

        for tag, bridge in self._bridges.items():
            if bridge.pending:
                raise SilError(f"the SIL bridge could not be placed after {tag}")
        try:
            graphs = [read_graph(service, f.spacecraft) for f in self.flights]
        except CaptureError as exc:
            raise SilError(str(exc)) from None
        duration_s = self.run.sim_settings.duration_days * 86400.0  # [s]
        for flight, tag, graph in zip(self.flights, self._tags, graphs):
            flight.prepare(service, self._bridges[tag], graph, self._reset_tap_class(graph), self.flown,
                           self.hold_steps, self.notes, duration_s)
        self.flights[0].report.others = [f.report for f in self.flights[1:]]

    @property
    def bridges(self) -> dict:
        """The bridge of each program, by its spacecraft."""
        return {flight.spacecraft: flight.bridge for flight in self.flights}

    def ask_programs(self) -> None:
        """Starts each program until it has said which commands it takes
        (``bridge.declared``), and ends it: no step is flown."""
        try:
            for flight in self.flights:
                flight.start(None)
                flight.connect(lambda: False)
        finally:
            for flight in reversed(self.flights):
                flight.close()

    def fly(self, service, on_progress: Callable | None = None, should_cancel: Callable[[], bool] | None = None,
            on_started: Callable[[int, str], None] | None = None,
            on_live: Callable[[LiveState], None] | None = None, partials: Partials = PARTIALS_EVERY):
        """The programs started and the run flown to its end, as
        :func:`run_sil` says. No program is left running."""
        from ..engine.service import SimulationCancelled

        flights, main = self.flights, self.flights[0]
        cancel = should_cancel or (lambda: False)
        try:
            for flight in flights:
                flight.start(on_started)
            flight = main
            try:
                for flight in flights:
                    flight.connect(cancel)
                service.ground_link, service.cfs, service.sil_bridges = self.options.ground_link, self.options.cfs, self.bridges
                _initialize(service)
                progress = _with_live(on_progress, on_live, main.bridge, main.spacecraft, main.comparator, main.report,
                                      main.expected_steps, self.options.stop_above)
                try:
                    try:
                        service.partials = partials if on_progress is not None else PARTIALS_NONE
                        result = service.run_live(progress, should_cancel=should_cancel)
                    finally:
                        for each in flights:
                            each.bridge.collect()
                except SimulationCancelled as exc:
                    for flight in flights:
                        flight.cancelled()
                    raise SilCancelled(exc.partial_result, main.report) from None
                except Exception as exc:  # noqa: BLE001 -- the bridge's own failure is the one to report
                    flight = next((f for f in flights if f.bridge.failure is not None), main)
                    if flight.bridge.failure is not None:
                        raise SilError(str(flight.bridge.failure)) from None
                    raise SilError(f"the simulation failed: {exc}") from None
                for flight in flights:
                    flight.complete(result, cancel)
                return result, main.report
            except SilError as exc:
                raise _failed_run(flights, flight, str(exc), cancel) from None
        finally:
            for flight in reversed(flights):  # the first last: its record's report holds the others'
                flight.close()


def _initialize(service) -> None:
    """The run made ready; a link that cannot open ends it like a program that does not connect."""
    from ..cfs.errors import CfsError
    from ..ground_link.model import GroundLinkError

    try:
        service.initialize()
    except (GroundLinkError, CfsError) as exc:
        raise SilError(str(exc)) from None


@contextlib.contextmanager
def _same_random_numbers():
    """The global random generators are afterwards as before."""
    numpy_state, state = np.random.get_state(), random.getstate()
    try:
        yield
    finally:
        np.random.set_state(numpy_state)
        random.setstate(state)


def run_sil(scenario, spacecraft_name: str, options: SilOptions, model_base_dir: str | None = None,
            on_progress: Callable | None = None, should_cancel: Callable[[], bool] | None = None,
            on_started: Callable[[int, str], None] | None = None, on_live: Callable[[LiveState], None] | None = None,
            wheel_loop: WheelLoop | None = None, case: tuple[str | Path, int] | None = None,
            partials: Partials = PARTIALS_EVERY):
    """Runs ``scenario`` with ``spacecraft_name``'s flight software in
    ``options.binary`` (``model_base_dir`` as for ``SimulationService``). Returns ``(ResultSet, SilReport)``; raises
    :class:`SilRunError` (with the report so far and a :class:`SilFailure`) when the run fails, and
    :class:`SilCancelled` when ``should_cancel`` stops it. ``on_started(pid, text)`` is called once the
    program has started, in debug mode with the text of :func:`attach_hint`. ``on_live(LiveState)`` is called
    with each progress chunk (review FSW-UX-15, slice SW-15). ``wheel_loop`` flies wheel firmware in the
    same run: ``scenario`` is then its run copy (see :class:`WheelLoop`).

    ``options.others`` flies the programs of more spacecraft in the same run (slice SW-25), each at its own
    place in the step. The report is the first program's; its ``others`` are theirs, in the same order.
    ``on_live`` tells the first program's state.

    ``partials`` says what ``on_progress`` gets (``engine.long_run``).

    ``case``, ``(batch folder, case number)``: that case of a Monte Carlo batch, with its drawn values
    (slice SW-24); ``MonteCarloCaseRefused`` as ``engine.monte_carlo.prepare_case`` says."""
    if wheel_loop is not None:
        loop = SilLoop(scenario, spacecraft_name, options, wheel_loop.scenario, wheel_loop.hold_steps)
    else:
        loop = SilLoop(scenario, spacecraft_name, options)
    record = None
    if case is None:
        service = loop.service(model_base_dir=model_base_dir,
                               wheel_plants=wheel_loop.plants if wheel_loop is not None else None)
        service.build(initialize=False)
    else:
        from ..engine.monte_carlo import mark_case, prepare_case

        service, record = prepare_case(scenario, *case, service_class=loop.service)
        loop.notes.append(f"case {case[1]} of the Monte Carlo batch in {case[0]}, with its drawn values")
    loop.built(service)
    result, report = loop.fly(service, on_progress, should_cancel, on_started, on_live, partials)
    if record is not None:
        mark_case(result, record)
    return result, report


def _failed_run(flights: list[_Flight], failing: _Flight, reason: str, cancel) -> SilRunError:
    """The error of a run that ``failing`` stopped. With several programs,
    the message names its spacecraft and each other report says why it ends."""
    for flight in [failing, *(f for f in flights if f is not failing)]:
        flight.stop_failed(reason, cancel)
        if flight is not failing:
            flight.report.warnings.append(f"stopped with the run: the flight software of {failing.spacecraft} failed")
    failure = failing.fail(reason)
    message = failure.message if len(flights) == 1 else f"{failing.spacecraft}: {failure.message}"
    return SilRunError(message, flights[0].report, failure)


def _start(binary: Path, listener, token: str, options: SilOptions,
           on_started: Callable[[int, str], None] | None) -> Program:
    """The program started (through the wrapper, if any); ``on_started``
    told its process id, with the attach command in debug mode."""
    try:
        program = Program(binary, listener.address, token, options.wrapper, options.log_path,
                           listener.popen_options())
    except OSError as exc:
        listener.close()
        raise SilError(f"could not start {binary.name}: {exc}") from None
    listener.started()
    if on_started is not None:
        on_started(program.pid, attach_hint(program.pid, options.wrapper) if options.debugging else "")
    return program


def _with_live(on_progress, on_live, bridge, spacecraft: str, comparator: Comparator, report: SilReport,
               expected_steps: int, stop_above: float | None):
    """``on_progress`` for ``run_live``, telling ``on_live`` the state first."""
    def progress(partial, fraction):
        if on_live is not None:
            bridge.collect()
            worst, name, at, unit = comparator.worst
            on_live(LiveState(spacecraft, comparator.steps, expected_steps, comparator.last_time_s, worst, name,
                              at, unit, report.dropped_steps, stop_above, comparator.live_result(spacecraft)))
        if on_progress is not None:
            on_progress(partial, fraction)

    return progress


def _sil_copy(scenario, options: SilOptions):
    """The scenario as SIL runs it (no sequence, no Monte Carlo) and the
    notes that say what differs."""
    from ..schema.command import runs_sequence

    run = copy.deepcopy(scenario)
    notes = []
    if runs_sequence(run.mission_sequence):
        notes.append("mission sequence not run in SIL: the set duration only")
    run.mission_sequence = []
    if run.monte_carlo.enabled:
        notes.append("Monte Carlo off in SIL: one nominal run")
        run.monte_carlo.enabled = False
    if options.debugging:
        notes.append("debug mode: no handshake or step time limit and no deadline; the timing is not "
                     "representative")
    return run, notes


def _failure_message(message: str, failure: SilFailure, program: Program) -> str:
    """``message`` with how the program ended and where, when it does not
    say so yet: "... ended with segmentation fault (SIGSEGV, signal 11)
    (at t = 100.1 s, step 1001)"."""
    if failure.exit_text and not program.stopped_by_us and failure.exit_text not in message \
            and f"status {failure.exit_status}" not in message:
        message += f"; {'the wrapper' if program.wrapper else 'the program'} ended with {failure.exit_text}"
    where = failure.where()
    if where and "t = " not in message:
        message += f" ({where})"
    return message


def _failure(bridge, program: Program, graph, layouts: dict) -> SilFailure:
    """Where the run failed, from what the bridge sent last."""
    status = program.exit_status()
    failure = SilFailure(phase="start", exit_status=status,
                         exit_text="" if program.stopped_by_us else describe_exit_status(status))
    last = getattr(bridge, "last_sent", None)
    if last is None:  # before the RESET: at the start, the connection or the handshake
        return failure
    phase, step, time_ns, inputs = last
    failure.phase, failure.time_s = phase, time_ns / 1e9  # [s]
    failure.step = step if phase == "step" else None
    try:
        from ..fsw_export.documents import payload_units

        units = {p.message_type: payload_units(p.message_type) for p in graph.inputs}
        failure.last_inputs = payload_values(port_specs(graph, graph.inputs), layouts, inputs, units)
    except Exception:  # noqa: BLE001 -- the failure report must not fail itself; the inputs are extra
        failure.last_inputs = []
    return failure


def _faults(scenario, spacecraft: str, expected: Expected, layouts: dict, report: SilReport):
    """The scenario's boundary faults for the run (slice SW-14); a run with
    faults says so in its first warning."""
    faults = schedule_for(scenario, spacecraft, expected.inputs + expected.offered, expected.outputs, layouts)
    if faults:
        report.warnings.append(f"run with {len(faults.active)} fault(s) at the boundary from the scenario: the "
                               "residuals show what they changed")
    return faults


def _commands(scenario, spacecraft: str) -> CommandPlan:
    """The scenario's commands to ``spacecraft``'s program (slice SW-19)."""
    section = getattr(scenario, "firmware", None)
    setup = section.sil_setup(spacecraft) if section is not None else None
    return CommandPlan(setup.commands if setup is not None else ())


def _finish(report: SilReport, bridge, comparator: Comparator) -> None:
    comparator.finish(report)
    faults = getattr(bridge, "faults", None)
    if faults:
        report.faults = faults.rows()
    pacer = getattr(bridge, "pacer", None)
    if pacer is not None:
        report.pacing = pacer.summary()
    report.commands = bridge.commands.rows
    bridge.commands.write(bridge.recorder.folder)
    if bridge.session is not None:
        report.events, report.events_left_out = event_rows(bridge.session.events), bridge.session.events_left_out
    if getattr(bridge, "resets_again", 0) and bridge.recorder.folder is not None:
        report.warnings.append(f"cFS reset the program {bridge.resets_again} time(s) during the run. The recorded inputs do not have "
                               "this, so a test with them alone gives other results from there on")
    report.steps = comparator.steps + report.dropped_steps
    report.late_replies = bridge.session.late_replies if bridge.session is not None else 0
    report.round_trip = timing_summary(getattr(bridge, "round_trips", []))
    report.execution = timing_summary(getattr(bridge, "executions", []))
    report.histograms = {"round_trip": timing_histogram(getattr(bridge, "round_trips", [])),
                         "execution": timing_histogram(getattr(bridge, "executions", []))}
