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

"""RunWorker/MonteCarloWorker: run :class:`engine.service.SimulationService`/
:func:`engine.monte_carlo.run_monte_carlo` on a background ``QThread`` (the
batch itself in a child process, see :mod:`gui.monte_carlo_process`) so a
(potentially long) propagation or batch never freezes the GUI's event
loop. Importing ``engine.service``/``engine.monte_carlo`` needs a
Basilisk build; when it's missing, each worker reports that clearly via
its own ``failed`` signal -- there is only one error-reporting path for
the caller (``MainWindow``) to handle per worker, whether the problem is
"no Basilisk", a bad scenario, or a Basilisk-internal error.

``RunWorker.run()`` dispatches on ``scenario.mission_sequence`` exactly
like ``cli.py``'s ``cmd_run()`` does: a non-empty sequence runs through
``engine.mission_engine.MissionEngine`` instead of
``SimulationService.run()``/``run_live()`` directly, and ``finished_ok``
always carries both the :class:`engine.results.ResultSet` and (when a
``mission_sequence`` ran) its :class:`engine.results.CommandSummary`, or
``None`` for the summary otherwise.

A Monte Carlo case run again (Results › Monte Carlo › Runs, **Run This
Case**; plan A3) goes through ``RunWorker`` too, with ``case``: the run is
built from the case's ``run<N>.json`` (``engine.monte_carlo.prepare_case``)
and flown, shown and kept like any run. A refused case (the scenario
changed since the batch) is the ``refused`` signal, not ``failed``.

**Abort a running simulation** (direct user feedback: "there should be
an option to abort a running simulation, if needed, without breaking
the tool"): :meth:`RunWorker.request_cancel` sets a
:class:`threading.Event`, checked cooperatively between simulation
chunks (``SimulationService.run_live``'s ``should_cancel``) or between
mission_sequence commands (``MissionEngine``'s ``should_cancel``) --
never via ``QThread.terminate()`` or any other forced kill, which could
leave Basilisk's C++ simulation state mid-mutation and is exactly the
kind of "breaking the tool" this was asked to avoid. Cancellation
therefore always takes effect at the next such checkpoint, not
instantly (there is no hook into the middle of a single
``ExecuteSimulation()`` call -- see both ``should_cancel`` docstrings),
and a cancelled run reports the ``cancelled`` signal with whatever
partial ``ResultSet``/``CommandSummary`` had been produced so far,
rather than silently discarding it.

:class:`PipelineWorker` builds the scenario without a run for Run ›
Pipeline (slice TR-R2-17): the build itself runs in a child process
(:mod:`gui.pipeline_process`), so it shares no Basilisk state with a run
and Cancel ends it at once. It ends with ``finished_ok(record)``,
``failed(reason)`` or ``cancelled``.

:class:`DeepTraceWorker` runs a deep trace (``engine.deep_trace``, slice
TR-R1b-16): the run again to one sample, for the Trace panel's **Trace
inputs at this time**. It reports ``fraction`` as it goes, stops at the
next of its parts on :meth:`DeepTraceWorker.request_cancel`, and ends
with ``finished_ok(DeepTrace)``, ``failed(reason)`` or ``cancelled``.

The non-mission_sequence path now ALWAYS runs through
``SimulationService.run_live()`` (never the plain, non-chunked
``run()``), specifically so it's always cancellable regardless of the
"Live Plot" toggle -- ``self.live`` now only controls whether
``progress`` is actually emitted (i.e. whether the plot redraws as it
goes), not whether the run is chunked at all. ``run_live()``'s own
docstring already notes ``_LIVE_DEFAULT_FRAMES`` (60) bounds this to a
small, fixed number of extra ``ExecuteSimulation()`` calls regardless
of run length -- negligible next to the actual simulated work, so this
applies with no live plot watching just as safely as with one. What is
not negligible is to read the results so far with each chunk: with Live
plot off the worker asks for none, and with it on :class:`PacedPartials`
keeps that reading to a fifth of the run's time (decision FAST-1).
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from ..cfs.errors import CfsError
from ..engine.long_run import PARTIALS_NONE
from ..ground_link.model import GroundLinkError
from ..schema.command import runs_sequence
from .background_threads import FIRST_IMPORTS, import_pandas
from .monte_carlo_process import BatchCancelled, failure_text, run_addition, run_batch
from ..schema.scenario import MonteCarloConfig, Scenario

_logger = logging.getLogger(__name__)


class DebugRequests(QObject):
    """The request queue between the GUI and a debug run's worker (slice
    TR-R5-07, decision DR-13). :meth:`ask` hands a read of the paused run
    (``engine.run_control.messages``, ``read_message``, ...) to the
    session, which runs it on the worker thread (Basilisk is not
    thread-safe); the answer comes back on the GUI thread as
    ``answered(number, result, error)``, the error text empty when it
    worked. A request made while the run is not paused is answered at
    once with the reason. Nothing here waits on the GUI thread."""

    answered = Signal(int, object, str)  # the request's number, its result (None on an error), the error text

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self._numbers = 0

    def ask(self, call) -> int:
        """Send ``call(session)`` to the paused run; returns its number."""
        from ..engine.run_control import DebugError

        self._numbers += 1
        number = self._numbers
        try:
            future = self.session.submit(call)
        except DebugError as error:
            reason = str(error)
            QTimer.singleShot(0, self, lambda: self.answered.emit(number, None, reason))
            return number

        def done(future, number=number) -> None:  # on the worker thread: the signal is queued to the GUI thread
            error = future.exception()
            self.answered.emit(number, None if error is not None else future.result(),
                               "" if error is None else (str(error) or type(error).__name__))

        future.add_done_callback(done)
        return number


def is_missing_reference_data(exc: BaseException) -> bool:
    """Whether a run failed because reference data is not on this computer:
    a support file (``KernelError``) or the space weather. The window then
    offers to fetch it."""
    from ..engine.kernels import KernelError
    from ..engine.spaceweather import SpaceWeatherMissing

    seen = 0
    while exc is not None and seen < 10:  # the service wraps them (raise ... from ...)
        if isinstance(exc, (KernelError, SpaceWeatherMissing)):
            return True
        exc, seen = exc.__cause__, seen + 1
    return False


def _so_far(fraction: float, total_days: float) -> str:
    """``"day 0.40 of 1"``; a run shorter than 0.1 day in minutes or seconds: ``"3.8 of 15 min"``."""
    if total_days >= 0.1:
        decimals = 1 if total_days >= 10.0 else 2  # a 1-day run moves in hundredths of a day
        return f"day {fraction * total_days:.{decimals}f} of {total_days:g}"
    seconds = total_days * 86400.0  # [s]
    size, unit = (60.0, "min") if seconds >= 120.0 else (1.0, "s")
    return f"{fraction * seconds / size:.1f} of {seconds / size:.4g} {unit}"


class PacedPartials:
    """Reads a run's results so far for the Live plot
    (``engine.long_run.Partials``), but only when the last reading took at
    most a fifth of the time since (decision FAST-1). This sets how often
    the plot is drawn, nothing in the run."""

    SHARE = 0.2  # [-] of the run's time, at most

    def __init__(self):
        self._next = 0.0  # [s] the earliest time of the next reading, on the monotonic clock

    def __call__(self, read):
        started = time.monotonic()  # [s]
        if started < self._next:
            return None
        partial = read()
        ended = time.monotonic()  # [s]
        self._next = ended + (ended - started) * (1.0 - self.SHARE) / self.SHARE
        return partial


class RunWorker(QThread):
    finished_ok = Signal(object, object)  # engine.results.ResultSet, Optional[engine.results.CommandSummary]
    failed = Signal(str)
    progress = Signal(object, float)  # engine.results.ResultSet (partial), fraction_complete in [0, 1]
    cancelled = Signal(object, object)  # engine.results.ResultSet (partial), Optional[engine.results.CommandSummary]
    sil_report = Signal(object, str)  # sil.report.SilReport, and the failure message ("" when it ran to the end)
    sil_live = Signal(object)  # sil.runner.LiveState, with each chunk of a SIL run (review FSW-UX-15, slice SW-15)
    # A Monte Carlo case not run again (engine.monte_carlo.MonteCarloCaseRefused: the scenario changed since
    # the batch, or the batch has no such case): why, and what to do. Not a failure of the run.
    refused = Signal(str)
    # What the run is doing ("Propagating: day 0.4 of 1", "Step 2 of 5: ..."), and how far it is in [0, 1]:
    # sent for every run, with Live plot on or off, for the progress strip (docs/ux-audit.md U-19).
    phase = Signal(str)
    fraction = Signal(float)
    # A debug run (engine.run_control, release R5): where and why it stopped; it goes on again; it ended.
    debug_stopped = Signal(object)  # engine.run_control.Stop
    debug_resumed = Signal()
    link_started = Signal(object)  # the ground_link.session.GroundLinkSession of this run: it may be read from now on
    # A run with cFS, in a process of its own (.run_process): what it has for cFS, then what the link does, four times a second.
    cfs_started = Signal(object)  # cfs.flight_software.FlightSoftware
    cfs_seen = Signal(object, str)  # cfs.report.CfsReport, and the last octets of the message chosen, as hexadecimal digits

    def __init__(self, scenario: Scenario, model_base_dir: str | None = None, live: bool = False,
                 parent=None, allow_scripts: bool = False, sil: tuple | None = None, live_feed=None,
                 case: tuple | None = None, service_settings: dict | None = None,
                 debug=None, ground_link=None, cfs=None, in_own_process: bool = False):
        super().__init__(parent)
        self.scenario = scenario
        # A ground_link.session.LinkSettings: the run sends its telemetry to a ground tool and takes its commands.
        self.ground_link = ground_link
        self._session = None  # the GroundLinkSession, while the run goes on
        # A cfs.session.CfsLink: the flight software of a spacecraft is on the Software Bus of a cFS.
        self.cfs = cfs
        self.cfs_message: int | None = None  # the message ID whose values the window shows
        self.cfs_session = None  # the CfsSession, in the process of the run
        self._in_own_process = in_own_process
        # A sweep point's settings of the run's service (engine.sweep_values.SERVICE_VALUES: the density
        # scale), built in as a sweep builds them (engine.sweep.fly); {} for every other run.
        self.service_settings = dict(service_settings or {})
        # An engine.run_control.DebugSession: a debug run (decision TR-4). The run is built and run as a plain
        # run with the session's parts added; its stops come as debug_stopped, on the GUI thread.
        self.debug = debug
        if debug is not None:
            debug.on_stop = self.debug_stopped.emit
            debug.on_resume = self.debug_resumed.emit
        # (batch folder, case number): run that case of a Monte Carlo batch again, as a plain run with
        # its draws and seeds (engine.monte_carlo.prepare_case, plan A3), built as the batch built it.
        self.case = case
        # An engine.live_view.LiveFeed: the 3D View shows the run as it goes
        # (ordinary runs, Mission Sequences, segmented runs; not SIL). Its
        # pacing waits end at once on Cancel.
        self.live_feed = live_feed
        if live_feed is not None:
            live_feed.should_cancel = self._should_cancel
        # (spacecraft name, sil.runner.SilOptions): run that spacecraft's
        # flight software as an external program in the loop (sil.runner).
        self.sil = sil
        # True only after the user confirmed the scenario's script_block
        # code (MainWindow.on_run; SRS-S-03).
        self.allow_scripts = allow_scripts
        self.model_base_dir = model_base_dir  # where a 3D model's relative mesh paths are read from
        # Whether `progress` is actually emitted as the run goes (driving
        # a live-updating plot -- see MainWindow.on_run()/the "Live plot"
        # toggle). No longer decides HOW the run executes -- see this
        # module's own docstring on why the non-mission_sequence path is
        # always chunked via run_live() now, live or not. Qt signals
        # emitted from a QThread are queued to the receiver's own thread
        # automatically (the default AutoConnection), so this is safe to
        # connect straight to GUI-thread slots without extra locking.
        self.live = live
        self.missing_reference_data = False  # it failed for want of data that the window can fetch
        self._cancel_requested = threading.Event()

    def request_cancel(self) -> None:
        """Thread-safe -- called from the GUI thread while this worker's
        run() is executing on its own thread (see this module's own
        docstring for the cooperative-cancellation design and why a
        forced kill was never an option here).
        """
        self._cancel_requested.set()
        if self.cfs_session is not None:
            self.cfs_session.hurry()  # the steps to the next checkpoint do not wait for real time
        if self.live_feed is not None:
            self.live_feed.hurry()
        if self.debug is not None:
            self.debug.cancel()  # a paused debug run goes on to its end at once (TR-R5-04)

    def _should_cancel(self) -> bool:
        return self._cancel_requested.is_set() or (self.debug is not None and self.debug.should_cancel())

    def is_cancelled(self) -> bool:
        """Whether Cancel was asked for."""
        return self._cancel_requested.is_set()

    def own_process_arguments(self) -> dict:
        """What the worker in the process of the run gets, beside the scenario."""
        return {"model_base_dir": self.model_base_dir, "live": self.live, "allow_scripts": self.allow_scripts, "sil": self.sil,
                "cfs": self.cfs}

    def run(self) -> None:
        if self.cfs is not None and not self._in_own_process:
            from .run_process import fly

            try:
                fly(self)
            except Exception as exc:  # noqa: BLE001 -- a process error is reported, never raised into Qt
                _logger.exception("The process of the run failed")
                self.failed.emit(failure_text(exc))
            return
        try:
            if self.cfs is not None:
                self._run_with_cfs()
            elif self.ground_link is None:
                self._run()
            else:
                self._run_with_link()
        finally:
            if self.debug is not None:
                self.debug.ended()

    def _run_with_link(self) -> None:
        from ..ground_link.session import ADDRESS, GroundLinkSession

        def waiting(_spacecraft: str, port: int) -> None:
            self.phase.emit(f"Waiting for a ground tool on {ADDRESS}, port {port}")

        try:
            with FIRST_IMPORTS:  # the session loads Basilisk and the link's extension of it
                self._session = GroundLinkSession(self.ground_link, self._should_cancel, waiting)
        except (GroundLinkError, ImportError) as exc:
            self.failed.emit(str(exc))
            return
        self.link_started.emit(self._session)
        with self._session:
            self._run()

    def _run_with_cfs(self) -> None:
        self.phase.emit("Connecting to cFS")
        try:
            with FIRST_IMPORTS:
                from ..cfs.session import CfsSession
            session = CfsSession(self.cfs, self.scenario)
        except (CfsError, ImportError) as exc:
            self.failed.emit(str(exc))
            return
        with session:
            self.cfs_session = session
            self._run()

    def _end_link(self, result) -> None:
        """The last packets go out, and the results have the counts to the end."""
        if self._session is not None and result is not None:
            self._session.close()
            result.ground_link = self._session.reports()

    def _run(self) -> None:
        if self.case is not None:
            # A case needs Basilisk's Monte Carlo controller, which imports pandas: here, not on the GUI
            # thread, and with FIRST_IMPORTS held (background_threads.import_pandas; the plots wait for it).
            import_pandas()
        try:
            with FIRST_IMPORTS:  # not with a start-up warm-up's imports (SRelD K-44)
                from ..engine import build_journal
                from ..engine.service import SimulationCancelled, SimulationService
        except ImportError as exc:
            self.failed.emit(
                f"Basilisk is not installed/built ({exc}) – cannot run a simulation until it is. "
                'See the user manual, chapter 2, "Install it".'
            )
            return
        case_record = None
        try:
            command_summary = None
            self.phase.emit("Building the simulation in Basilisk")
            if self.sil is not None:
                self._run_sil()
                return
            if self.case is not None:
                from ..engine.monte_carlo import MonteCarloCaseRefused, prepare_case

                try:
                    service, case_record = prepare_case(self.scenario, *self.case, debug=self.debug)
                except MonteCarloCaseRefused as exc:
                    self.refused.emit(str(exc))
                    return
            else:
                scale = self.service_settings.get("density_scale")
                # Only a sweep point of the density scale asks for it: every other run is built as before.
                extra = {"density_scale": True} if scale is not None else {}
                service = SimulationService(self.scenario, model_base_dir=self.model_base_dir, **extra)
                # With the build journal (its public attribute, which build() makes active): the series'
                # lineage takes configured_by from it (decision TR-99).
                service.journal = build_journal.BuildJournal()
                service.live_feed = self.live_feed
                service.ground_link = self._session
                service.cfs = self.cfs_session
                service.debug = self.debug  # None: a normal run, with no debug part (TR-4)
                if scale is not None:  # a sweep point of the density scale (engine.sweep.fly)
                    service.build(initialize=False)
                    service.density_scale.scale = float(scale)  # [-]
                    service.initialize()
            if runs_sequence(self.scenario.mission_sequence):
                from ..engine.mission_engine import MissionEngine, MissionEngineCancelled

                try:
                    result, command_summary = MissionEngine(
                        self.scenario, service=service, should_cancel=self._should_cancel,
                        allow_scripts=self.allow_scripts, on_step=self._on_step,
                    ).run()
                except MissionEngineCancelled as exc:
                    self._end_link(exc.partial_result)
                    self.cancelled.emit(self._marked(exc.partial_result, case_record), exc.summary)
                    return
            else:
                def on_progress(partial, fraction):
                    self._report(fraction, "Propagating")
                    if self.live and partial is not None:
                        self.progress.emit(partial, fraction)

                try:
                    service.partials = PacedPartials() if self.live else PARTIALS_NONE
                    result = service.run_live(on_progress, should_cancel=self._should_cancel)
                except SimulationCancelled as exc:
                    self._end_link(exc.partial_result)
                    self.cancelled.emit(self._marked(exc.partial_result, case_record), None)
                    return
        except (GroundLinkError, CfsError) as exc:  # no ground tool came, or a port is in use: said, and no fault of the app
            self.failed.emit(str(exc))
            return
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- surface ANY failure (Basilisk's exit() too) to the GUI, never end the worker silently
            # Full traceback to the log file/terminal -- see
            # logging_setup's own module docstring for why str(exc) alone
            # (all the GUI's own error dialog ever shows) can be the ONLY
            # information anywhere about a genuinely unexpected failure,
            # with nothing else to go on, unless this is logged here.
            self.missing_reference_data = is_missing_reference_data(exc)
            if not self.missing_reference_data:  # a known cause needs no traceback
                _logger.exception("RunWorker failed")
            self.failed.emit(failure_text(exc))
            return
        self._end_link(result)
        self.finished_ok.emit(self._marked(result, case_record), command_summary)

    @staticmethod
    def _marked(result, case_record):
        """A case's result names its batch in the provenance (``monte_carlo_case``)."""
        if case_record is None:
            return result
        from ..engine.monte_carlo import mark_case

        return mark_case(result, case_record)

    def _report(self, fraction: float, doing: str) -> None:
        """Send the phase ("Propagating: day 0.4 of 1") and the fraction."""
        total_days = float(self.scenario.sim_settings.duration_days)  # [day]
        self.phase.emit(f"{doing}: {_so_far(fraction, total_days)}")
        self.fraction.emit(float(fraction))

    def _on_step(self, number: int, total: int, command) -> None:
        """A Mission Sequence step starts: "Step 2 of 5: Burn 5 m/s on sat-1".
        A debug run can pause here (Run to next command)."""
        from .mission_sequence_editor import step_sentence

        self.phase.emit(f"Step {number} of {total}: {step_sentence(command)}")
        self.fraction.emit((number - 1) / total if total else 0.0)
        if self.debug is not None:
            self.debug.at_command(number, total, command)

    def _run_sil(self) -> None:
        from ..sil.contract import SilError
        from ..engine.monte_carlo import MonteCarloCaseRefused
        from ..sil.runner import SilCancelled, SilRunError, run_sil

        name, options = self.sil
        if self._session is not None:
            options = replace(options, ground_link=self._session)
        if self.cfs_session is not None:
            options = replace(options, cfs=self.cfs_session)
        doing = [f"Propagating with {name}'s flight software in the loop"]

        def on_started(pid: int, hint: str) -> None:
            """Debug mode (review FSW-UX-16): the process ID and how to
            attach stay on the progress strip for the whole run."""
            from ..sil.runner import attach_command

            if not hint:
                return
            _logger.info("SIL %s", hint)
            doing[0] = (f"Debug mode: {name}'s flight software runs through {options.wrapper[0]}, process {pid}"
                        if options.wrapper else
                        f"Debug mode: {name}'s flight software is process {pid}, attach with {attach_command(pid)}")
            self.phase.emit(doing[0])

        def on_progress(partial, fraction):
            self._report(fraction, doing[0])
            if self.live and partial is not None:
                self.progress.emit(partial, fraction)

        try:
            result, report = run_sil(self.scenario, name, options, model_base_dir=self.model_base_dir,
                                     on_progress=on_progress, should_cancel=self._should_cancel,
                                     on_started=on_started, on_live=self.sil_live.emit, case=self.case,
                                     partials=PacedPartials() if self.live else PARTIALS_NONE)
        except MonteCarloCaseRefused as exc:
            self.refused.emit(str(exc))
            return
        except SilCancelled as exc:
            self._end_link(exc.partial_result)
            self.sil_report.emit(exc.report, "")
            self.cancelled.emit(exc.partial_result, None)
            return
        except SilRunError as exc:
            if exc.report is not None:
                self.sil_report.emit(exc.report, str(exc))
            self.failed.emit(f"SIL run failed: {exc}")
            return
        except SilError as exc:
            self.failed.emit(f"SIL run failed: {exc}")
            return
        self._end_link(result)
        for flown in (report, *report.others):
            self._judge(flown, result)
        self._run_checks(report, result, name, options.test_files)
        self.sil_report.emit(report, "")
        self.finished_ok.emit(result, None)

    def _judge(self, report, result) -> None:
        """The scenario's requirement criteria judged on the SIL run (FSW
        review slice SW-11); a failure to judge is the verdict's note."""
        from ..fil.sil_checks import apply

        try:
            apply(report, self.scenario, result)
        except Exception as exc:  # noqa: BLE001 -- the run stands; the table says why it has no verdict
            _logger.exception("judging the SIL criteria failed")
            report.criteria = {"verdict": "error", "error": f"the criteria could not be judged: {exc}", "rows": []}


    def _run_checks(self, report, result, name: str, files) -> None:
        """The user's test files run on the finished run (FSW review slice
        SW-13); the user agreed in the SIL form that their code may run."""
        if not files:
            return
        from ..sil.testing import check_rows, run_test_files, sil_run

        self.phase.emit(f"Running the checks of {', '.join(Path(f).name for f in files)}")
        try:
            report.checks = check_rows(run_test_files(files, sil_run(self.scenario, name, result, report)))
        except Exception as exc:  # noqa: BLE001 -- the run stands; the checks table says why it has no verdict
            _logger.exception("running the SIL checks failed")
            report.checks = [{"file": "", "name": "(the checks)", "verdict": "error",
                              "message": f"the checks could not run: {exc}"}]


class MonteCarloWorker(QThread):
    finished_ok = Signal(list)  # list[int] of failed run indices (empty == all succeeded)
    failed = Signal(str)
    cancelled = Signal(int)  # the cases finished before Cancel (audit G3)

    def __init__(self, scenario: Scenario, mc_config: MonteCarloConfig, archive_dir: Path, parent=None,
                 allow_scripts: bool = False, overwrite: bool = False, scenario_file: dict | None = None,
                 add_count: int | None = None, flight_software=None):
        super().__init__(parent)
        # A sil.batch.BatchFlightSoftware: every case flies with external programs in the loop (slice SW-24).
        self.flight_software = flight_software
        # Add cases... (backlog item MC-L2, decision MC-55): add this many cases to the batch in archive_dir
        # (gui.monte_carlo_process.run_addition) instead of running a new batch.
        self.add_count = add_count
        self.scenario = scenario
        self.mc_config = mc_config
        self.archive_dir = archive_dir
        self.scenario_file = scenario_file  # the unchanged file the batch is of (output_provenance.scenario_file_record)
        self.allow_scripts = allow_scripts  # the user agreed to the Mission Sequence's script blocks
        self.overwrite = overwrite  # the user agreed to replace an earlier batch in archive_dir
        self._cancel = False

    def request_cancel(self) -> None:
        """Stop the batch: its child ends the controller's processes; the
        cases finished stay, summarized (gui.monte_carlo_process)."""
        self._cancel = True

    def run(self) -> None:
        # Basilisk's Monte Carlo controller imports pandas: in this thread, with FIRST_IMPORTS held, not on
        # the GUI thread (about 0.25 s once per process; background_threads.import_pandas). A plot that the
        # GUI thread builds meanwhile waits for it (background_threads.wait_for_pandas).
        import_pandas()
        try:
            with FIRST_IMPORTS:  # not with a start-up warm-up's imports (SRelD K-44)
                from ..engine.monte_carlo import MonteCarloError
        except ImportError as exc:
            self.failed.emit(
                f"Basilisk is not installed/built ({exc}) – cannot run Monte Carlo until it is. "
                'See the user manual, chapter 2, "Install it".'
            )
            return
        try:
            # In a child process: Basilisk's controller needs a main thread
            # (gui.monte_carlo_process).
            # The batch's provenance, archive.provenance.json, is written by
            # run_monte_carlo in the child (engine.monte_carlo.archive_record).
            if self.add_count is not None:
                failures = run_addition(self.scenario, self.archive_dir, self.add_count,
                                        allow_scripts=self.allow_scripts, should_cancel=lambda: self._cancel,
                                        scenario_file=self.scenario_file)
            else:
                failures = run_batch(self.scenario, self.mc_config, self.archive_dir,
                                     allow_scripts=self.allow_scripts, overwrite=self.overwrite,
                                     should_cancel=lambda: self._cancel, scenario_file=self.scenario_file,
                                     flight_software=self.flight_software)
        except BatchCancelled as exc:
            self.cancelled.emit(exc.finished)
            return
        except MonteCarloError as exc:
            self.failed.emit(str(exc))
            return
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- surface ANY failure (Basilisk's exit() too) to the GUI, never end the worker silently
            _logger.exception("MonteCarloWorker failed")
            self.failed.emit(failure_text(exc))
            return
        self.finished_ok.emit(failures)


class DeepTraceWorker(QThread):
    """A deep trace on a background thread (module docstring)."""

    finished_ok = Signal(object)  # engine.deep_trace.DeepTrace
    failed = Signal(str)  # why it was refused or failed
    cancelled = Signal()
    fraction = Signal(float)  # how far the run again is, in [0, 1]

    def __init__(self, scenario: Scenario, provenance, series, time_s: float, model_base_dir=None, parent=None):
        super().__init__(parent)
        self.scenario, self.provenance, self.series = scenario, provenance, series
        self.time_s = float(time_s)  # [s]
        self.model_base_dir = model_base_dir
        self._cancel_requested = threading.Event()

    def request_cancel(self) -> None:
        """Thread-safe: the run stops at the next of its parts."""
        self._cancel_requested.set()

    def run(self) -> None:
        try:
            with FIRST_IMPORTS:  # not with a start-up warm-up's imports (SRelD K-44)
                from ..engine import deep_trace, service  # noqa: F401 - Basilisk is imported here, held
        except ImportError as exc:
            self.failed.emit(f"a deep trace needs Basilisk ({exc})")
            return
        try:
            found = deep_trace.inputs_at(self.scenario, self.provenance, self.series, self.time_s,
                                         model_base_dir=self.model_base_dir, on_progress=self.fraction.emit,
                                         should_cancel=self._cancel_requested.is_set)
        except deep_trace.DeepTraceCancelled:
            self.cancelled.emit()
            return
        except deep_trace.DeepTraceError as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:  # noqa: BLE001 - a Basilisk or build error is reported, never raised into Qt
            _logger.exception("The deep trace failed")
            self.failed.emit(str(exc) or type(exc).__name__)
            return
        self.finished_ok.emit(found)


class PipelineWorker(QThread):
    """A build without a run for Run › Pipeline, waited for on a
    background thread (module docstring)."""

    finished_ok = Signal(object)  # the pipeline.json record (engine.pipeline_export), with the build journal
    failed = Signal(str)  # why the build failed
    cancelled = Signal()

    def __init__(self, scenario: Scenario, model_base_dir: str | None = None, parent=None):
        super().__init__(parent)
        self.scenario = scenario
        self.model_base_dir = model_base_dir
        self._cancel_requested = threading.Event()

    def request_cancel(self) -> None:
        """Thread-safe: the build's child process is ended at once."""
        self._cancel_requested.set()

    def run(self) -> None:
        from .pipeline_process import PipelineBuildCancelled, PipelineBuildError, build_record

        try:
            record = build_record(self.scenario, self.model_base_dir, should_cancel=self._cancel_requested.is_set)
        except PipelineBuildCancelled:
            self.cancelled.emit()
            return
        except PipelineBuildError as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:  # noqa: BLE001 -- a process error is reported, never raised into Qt
            _logger.exception("The pipeline build failed")
            self.failed.emit(str(exc) or type(exc).__name__)
            return
        self.finished_ok.emit(record)
