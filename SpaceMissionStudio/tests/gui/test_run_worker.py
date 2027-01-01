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
"""Tests for gui.run_worker.RunWorker.

Genuinely exercises the no-Basilisk path in this development sandbox
through a real background QThread (see test_kernel_status_widget.py's
docstring for the same point about kernel status).
"""


import marker_child
import pytest

pytestmark = pytest.mark.requires_gui


def _load_two_body_scenario():
    from pathlib import Path

    from spacemissionstudio.schema import load_scenario

    path = Path(__file__).resolve().parent.parent.parent / "spacemissionstudio" / "scenarios" / "two_body_validation.json"
    return load_scenario(path)


@pytest.mark.usefixtures("basilisk_unavailable")
def test_run_without_basilisk_emits_failed(qtbot):
    """Without Basilisk, the run worker fails saying Basilisk is not
    installed."""
    from spacemissionstudio.gui.run_worker import RunWorker

    worker = RunWorker(_load_two_body_scenario())
    with qtbot.waitSignal(worker.failed, timeout=5000) as blocker:
        worker.start()
    assert worker.wait(5000)  # join it: GC of a still-running QThread aborts the process
    assert "Basilisk is not installed" in blocker.args[0]


@pytest.mark.usefixtures("basilisk_unavailable")
def test_live_run_without_basilisk_emits_failed(qtbot):
    """The live=True path fails the same way as live=False -- the
    ImportError happens before either run()/run_live() is ever reached
    (see RunWorker.run()'s try block).
    """
    from spacemissionstudio.gui.run_worker import RunWorker

    worker = RunWorker(_load_two_body_scenario(), live=True)
    with qtbot.waitSignal(worker.failed, timeout=5000) as blocker:
        worker.start()
    assert worker.wait(5000)  # join it: GC of a still-running QThread aborts the process
    assert "Basilisk is not installed" in blocker.args[0]


@pytest.mark.usefixtures("basilisk_unavailable")
def test_monte_carlo_worker_without_basilisk_emits_failed(qtbot, tmp_path):
    """Without Basilisk, the Monte Carlo worker fails saying Basilisk is not
    installed."""
    from spacemissionstudio.gui.run_worker import MonteCarloWorker
    from spacemissionstudio.schema.scenario import MonteCarloConfig

    scenario = _load_two_body_scenario()
    mc_config = MonteCarloConfig(enabled=True, num_runs=2)
    worker = MonteCarloWorker(scenario, mc_config, tmp_path / "mc")
    with qtbot.waitSignal(worker.failed, timeout=5000) as blocker:
        worker.start()
    assert worker.wait(5000)  # join it: GC of a still-running QThread aborts the process
    assert "Basilisk is not installed" in blocker.args[0]


# -- RunWorker's dispatch/cancellation logic, via a faked engine.service/
# engine.mission_engine (installed into sys.modules before RunWorker.run()'s
# own lazy `from ..engine.service import ...` executes) rather than a real
# Basilisk build -- runs on any machine, with or without Basilisk actually
# installed, unlike the ImportError-path tests above. See run_worker.py's
# own module docstring for the "abort a running simulation" feature this
# is testing the plumbing for.

class _FakeResultSet:
    def __init__(self, series=None):
        self.series = series if series is not None else {"sat-1.position_N": object()}


class _FakeSimulationCancelled(Exception):
    def __init__(self, partial_result):
        super().__init__("cancelled")
        self.partial_result = partial_result


class _FakeMissionEngineCancelled(Exception):
    def __init__(self, partial_result, summary):
        super().__init__("cancelled")
        self.partial_result = partial_result
        self.summary = summary


def _install_fake_engine_service(monkeypatch, run_live_impl):
    import sys
    import types

    class FakeSimulationService:
        def __init__(self, scenario, model_base_dir=None):
            self.scenario = scenario
            self.model_base_dir = model_base_dir

        def run_live(self, on_progress, should_cancel=None):
            return run_live_impl(self, on_progress, should_cancel)

    fake_module = types.ModuleType("spacemissionstudio.engine.service")
    fake_module.SimulationService = FakeSimulationService
    fake_module.SimulationCancelled = _FakeSimulationCancelled
    monkeypatch.setitem(sys.modules, "spacemissionstudio.engine.service", fake_module)
    return fake_module


def _install_fake_mission_engine(monkeypatch, run_impl):
    import sys
    import types

    class FakeMissionEngine:
        def __init__(self, scenario, service=None, should_cancel=None, allow_scripts=False, on_step=None):
            self.scenario = scenario
            self.service = service
            self.should_cancel = should_cancel
            self.allow_scripts = allow_scripts

        def run(self):
            return run_impl(self)

    fake_module = types.ModuleType("spacemissionstudio.engine.mission_engine")
    fake_module.MissionEngine = FakeMissionEngine
    fake_module.MissionEngineCancelled = _FakeMissionEngineCancelled
    monkeypatch.setitem(sys.modules, "spacemissionstudio.engine.mission_engine", fake_module)
    return fake_module


def test_run_always_uses_run_live_and_passes_should_cancel(qtbot, monkeypatch):
    """Confirms the non-mission_sequence path is always chunked via
    run_live() now (for cancellability), regardless of live=False -- see
    this module's own docstring on why.
    """
    from spacemissionstudio.gui.run_worker import RunWorker

    calls = {}

    def run_live_impl(service, on_progress, should_cancel):
        calls["should_cancel"] = should_cancel
        on_progress(_FakeResultSet(), 0.5)
        on_progress(_FakeResultSet(), 1.0)
        return _FakeResultSet()

    _install_fake_engine_service(monkeypatch, run_live_impl)
    worker = RunWorker(_load_two_body_scenario(), live=False)

    with qtbot.waitSignal(worker.finished_ok, timeout=5000):
        worker.start()
    qtbot.waitUntil(lambda: not worker.isRunning(), timeout=5000)

    # Bound methods aren't singletons (worker._should_cancel is
    # worker._should_cancel is False in general), so compare what it's
    # bound to/backed by instead of object identity.
    assert calls["should_cancel"].__self__ is worker
    assert calls["should_cancel"].__func__ is type(worker)._should_cancel


def test_live_false_never_emits_progress(qtbot, monkeypatch):
    """A run that is not live signals no progress."""
    from spacemissionstudio.gui.run_worker import RunWorker

    def run_live_impl(service, on_progress, should_cancel):
        on_progress(_FakeResultSet(), 0.5)
        on_progress(_FakeResultSet(), 1.0)
        return _FakeResultSet()

    _install_fake_engine_service(monkeypatch, run_live_impl)
    worker = RunWorker(_load_two_body_scenario(), live=False)
    progress_calls = []
    worker.progress.connect(lambda *a: progress_calls.append(a))

    with qtbot.waitSignal(worker.finished_ok, timeout=5000):
        worker.start()
    qtbot.waitUntil(lambda: not worker.isRunning(), timeout=5000)

    assert progress_calls == []


def test_live_true_emits_progress(qtbot, monkeypatch):
    """A live run signals each progress update."""
    from spacemissionstudio.gui.run_worker import RunWorker

    def run_live_impl(service, on_progress, should_cancel):
        on_progress(_FakeResultSet(), 0.5)
        on_progress(_FakeResultSet(), 1.0)
        return _FakeResultSet()

    _install_fake_engine_service(monkeypatch, run_live_impl)
    worker = RunWorker(_load_two_body_scenario(), live=True)
    progress_calls = []
    worker.progress.connect(lambda *a: progress_calls.append(a))

    with qtbot.waitSignal(worker.finished_ok, timeout=5000):
        worker.start()
    qtbot.waitUntil(lambda: not worker.isRunning(), timeout=5000)

    assert len(progress_calls) == 2


def test_request_cancel_makes_should_cancel_true(qtbot, monkeypatch):
    """A cancel request is seen by the run's cancel check."""
    from spacemissionstudio.gui.run_worker import RunWorker

    seen = []

    def run_live_impl(service, on_progress, should_cancel):
        seen.append(should_cancel())
        return _FakeResultSet()

    _install_fake_engine_service(monkeypatch, run_live_impl)
    worker = RunWorker(_load_two_body_scenario())
    assert worker._should_cancel() is False
    worker.request_cancel()
    assert worker._should_cancel() is True

    with qtbot.waitSignal(worker.finished_ok, timeout=5000):
        worker.start()
    qtbot.waitUntil(lambda: not worker.isRunning(), timeout=5000)
    assert seen == [True]


def test_simulation_cancelled_emits_cancelled_signal_with_partial_result(qtbot, monkeypatch):
    """A cancelled run signals cancellation with its partial result and no
    summary."""
    from spacemissionstudio.gui.run_worker import RunWorker

    partial = _FakeResultSet()

    def run_live_impl(service, on_progress, should_cancel):
        on_progress(partial, 0.3)
        raise _FakeSimulationCancelled(partial)

    _install_fake_engine_service(monkeypatch, run_live_impl)
    worker = RunWorker(_load_two_body_scenario())

    with qtbot.waitSignal(worker.cancelled, timeout=5000) as blocker:
        worker.start()
    qtbot.waitUntil(lambda: not worker.isRunning(), timeout=5000)

    assert blocker.args == [partial, None]


def test_mission_sequence_dispatch_passes_should_cancel_to_mission_engine(qtbot, monkeypatch):
    """A mission-sequence run hands the worker's cancel check to the mission
    engine."""
    from spacemissionstudio.gui.run_worker import RunWorker

    from spacemissionstudio.schema.command import Command

    calls = {}

    def run_impl(engine):
        calls["should_cancel"] = engine.should_cancel
        return _FakeResultSet(), object()

    _install_fake_engine_service(monkeypatch, lambda *a: (_ for _ in ()).throw(AssertionError("should not be called")))
    _install_fake_mission_engine(monkeypatch, run_impl)

    scenario = _load_two_body_scenario()
    scenario.mission_sequence = [Command(kind="script_block", params={"code": "pass"})]
    worker = RunWorker(scenario)

    with qtbot.waitSignal(worker.finished_ok, timeout=5000):
        worker.start()
    qtbot.waitUntil(lambda: not worker.isRunning(), timeout=5000)

    # Bound methods aren't singletons (worker._should_cancel is
    # worker._should_cancel is False in general), so compare what it's
    # bound to/backed by instead of object identity.
    assert calls["should_cancel"].__self__ is worker
    assert calls["should_cancel"].__func__ is type(worker)._should_cancel


def test_mission_engine_cancelled_emits_cancelled_signal_with_partial_result_and_summary(qtbot, monkeypatch):
    """A cancelled mission-sequence run signals cancellation with its partial
    result and summary."""
    from spacemissionstudio.gui.run_worker import RunWorker

    from spacemissionstudio.schema.command import Command

    partial = _FakeResultSet()
    summary = object()

    def run_impl(engine):
        raise _FakeMissionEngineCancelled(partial, summary)

    _install_fake_engine_service(monkeypatch, lambda *a: (_ for _ in ()).throw(AssertionError("should not be called")))
    _install_fake_mission_engine(monkeypatch, run_impl)

    scenario = _load_two_body_scenario()
    scenario.mission_sequence = [Command(kind="script_block", params={"code": "pass"})]
    worker = RunWorker(scenario)

    with qtbot.waitSignal(worker.cancelled, timeout=5000) as blocker:
        worker.start()
    qtbot.waitUntil(lambda: not worker.isRunning(), timeout=5000)

    assert blocker.args == [partial, summary]


def test_a_basilisk_exit_during_a_run_is_reported_not_silent(qtbot, monkeypatch):
    """Audit H2: Basilisk's device factories call exit() (SystemExit) on
    settings they refuse. RunWorker caught only Exception, so the thread
    died with no signal and the GUI stayed "running" for ever."""
    from spacemissionstudio.gui.run_worker import RunWorker

    def exits(_service, _on_progress, _should_cancel):
        raise SystemExit(1)

    _install_fake_engine_service(monkeypatch, exits)
    worker = RunWorker(_load_two_body_scenario())
    with qtbot.waitSignal(worker.failed, timeout=5000) as blocker:
        worker.start()
    assert worker.wait(5000)
    assert "Basilisk stopped the run (exit status 1)" in blocker.args[0]


def _short_batch(num_runs: int = 2):
    """Template 09 as a short batch: the GUI's default single thread."""
    import dataclasses
    from pathlib import Path

    from spacemissionstudio.schema import load_scenario

    path = (Path(__file__).resolve().parent.parent.parent / "spacemissionstudio" / "scenarios" / "templates"
            / "09_monte_carlo_dispersion_analysis.json")
    scenario = load_scenario(path)
    scenario.sim_settings.duration_days = 0.01  # [day]
    mc_config = dataclasses.replace(scenario.monte_carlo, num_runs=num_runs, thread_count=1)
    scenario.monte_carlo = mc_config
    return scenario, mc_config


# The GUI thread's part of a batch's or a case's first start, in a fresh
# interpreter (this one has pandas already): make the worker and start it.
# The batch itself is replaced (run_batch), and the case's folder does not
# exist (refused): the workers end by themselves.
_FIRST_START = """
import sys
import time
from pathlib import Path
from PySide6.QtWidgets import QApplication
app = QApplication([])
from spacemissionstudio.gui import run_worker
assert 'pandas' not in sys.modules, 'pandas was loaded before the worker'
run_worker.run_batch = lambda *args, **kwargs: []
start = time.perf_counter()
if sys.argv[1] == 'batch':
    worker = run_worker.MonteCarloWorker(None, None, Path('no-batch'))
else:
    worker = run_worker.RunWorker(None, case=(Path('no-batch'), 1))
worker.start()
took_ms = (time.perf_counter() - start) * 1000.0
assert worker.wait(600000)
print(f"{took_ms:.1f}", 'pandas' in sys.modules and hasattr(sys.modules['pandas'], 'Series'))
"""


@pytest.mark.parametrize("kind", ["batch", "case"])
def test_the_first_batch_or_case_start_keeps_the_gui_thread_under_50_ms(kind):
    """A Monte Carlo batch's worker and a case's worker import pandas (for
    Basilisk's Monte Carlo controller) in their own thread, not on the GUI
    thread: the first start of a process took about 280 ms of the GUI
    thread (design rule 6: 50 ms). The worker still imports it.

    The first start happens once per process, so ``timing.best_of`` cannot
    repeat it in this process: three fresh processes each time it once, and
    the best of the three counts (decision TEST-1)."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    pytest.importorskip("pandas")
    root = Path(__file__).resolve().parents[2]
    took = []  # [ms]
    for _ in range(3):
        done = subprocess.run([sys.executable, "-c", _FIRST_START, kind], cwd=root, capture_output=True, text=True,
                              timeout=600, env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(root)})
        assert done.returncode == 0, done.stderr[-2000:]
        took_ms, imported = done.stdout.split()[-2:]
        took.append(float(took_ms))
        assert imported == "True"
    assert min(took) < 50.0, took  # [ms]


# A plot built on the GUI thread while a worker imports pandas, in a fresh
# interpreter: plotly reads pandas from sys.modules, so a half-made module
# failed it ("partially initialized module 'pandas'", Windows CI).
_PLOT_DURING_IMPORT = """
import os
import sys
import threading
import numpy as np
from PySide6.QtWidgets import QApplication
app = QApplication([])
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui import background_threads
from spacemissionstudio.gui.results_widget import ResultsWidget, warm_up_figures
warm_up_figures()
assert 'pandas' not in sys.modules, 'pandas was loaded before the worker'
t = np.linspace(0, 3600 * 3, 50)
rs = ResultSet(scenario_name="demo")
rs.add(TimeSeries("sat-1.position_N", t, ("x", "y", "z"), np.column_stack([t, t, t]), units="m"))
widget = ResultsWidget()
widget._result = rs
worker = threading.Thread(target=background_threads.import_pandas)  # as a batch's or a case's worker
worker.start()
while 'pandas' not in sys.modules:
    pass
during = sys.modules['pandas'].__spec__._initializing
widget._figure_json(widget._build_plot("sat-1.position_N"))
worker.join()
print("built", during, hasattr(sys.modules['pandas'], 'Series'), flush=True)
# The figure is what this checks, so the test stops this process now
# (marker_child, F12-21): Qt WebEngine's teardown at interpreter exit
# crashed on Windows after the line above (0xC0000005, 2026-12-27).
""" + marker_child.WAIT_TO_BE_STOPPED


def test_a_plot_built_while_a_worker_imports_pandas_waits_for_the_import():
    """The plots wait for a worker's import of pandas in progress
    (``background_threads.wait_for_pandas``): built in the middle of it,
    the Results page's figure and its JSON come out whole. Without the
    wait, plotly raised "partially initialized module 'pandas'". The test
    then stops the child (F12-21): how it exits is not what this checks."""
    import os
    import sys
    from pathlib import Path

    pytest.importorskip("pandas")
    root = Path(__file__).resolve().parents[2]
    child = marker_child.run_until_marker(
        [sys.executable, "-X", "faulthandler", "-c", _PLOT_DURING_IMPORT], "built", timeout=300, cwd=root,  # [s]
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(root)})
    assert child.marker_seen, child.describe()
    during, imported = child.stdout.split()[-2:]
    assert during == "True"  # the plot was built while the import ran
    assert imported == "True"


def test_a_worker_imports_pandas_with_the_first_imports_lock_held(monkeypatch):
    """``import_pandas`` holds ``FIRST_IMPORTS``: not at the same time as a
    start-up warm-up's imports (SRelD K-44), the figure warm-up's plotly
    work included."""
    import builtins
    import threading

    from spacemissionstudio.gui import background_threads

    held = []
    real_import = builtins.__import__
    this_thread = threading.get_ident()

    def recording_import(name, *args, **kwargs):
        if name == "pandas" and threading.get_ident() == this_thread:  # not another test's worker
            held.append(background_threads.FIRST_IMPORTS.locked())
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", recording_import)
    background_threads.import_pandas()
    assert held and all(held)  # pandas' own modules import it again when it is not loaded yet


@pytest.mark.requires_basilisk
def test_monte_carlo_worker_runs_a_single_thread_batch(qtbot, tmp_path):
    """A batch with one thread succeeds from the GUI's worker thread.
    Basilisk's Monte Carlo controller sets a signal handler in each case,
    which Python allows only on a process's main thread: run on the worker
    QThread itself, every case failed ("signal only works in main thread")."""
    from spacemissionstudio.gui.run_worker import MonteCarloWorker

    scenario, mc_config = _short_batch()
    worker = MonteCarloWorker(scenario, mc_config, tmp_path / "mc")
    failed = []
    worker.failed.connect(failed.append)
    with qtbot.waitSignal(worker.finished_ok, timeout=600000) as blocker:  # [ms]
        worker.start()
    assert worker.wait(60000)  # [ms]
    assert not failed
    assert blocker.args[0] == []  # no failed run
    assert (tmp_path / "mc" / "batch_results.json").is_file()


@pytest.mark.requires_basilisk
def test_monte_carlo_worker_reports_the_batch_error(qtbot, tmp_path):
    """An error the batch raises (here: a folder holding other files)
    reaches the worker's failed signal with its message."""
    from spacemissionstudio.gui.run_worker import MonteCarloWorker

    scenario, mc_config = _short_batch()
    archive = tmp_path / "mc"
    archive.mkdir()
    (archive / "notes.txt").write_text("not a batch", encoding="utf-8")
    worker = MonteCarloWorker(scenario, mc_config, archive)
    with qtbot.waitSignal(worker.failed, timeout=120000) as blocker:  # [ms]
        worker.start()
    assert worker.wait(60000)  # [ms]
    assert "is not empty" in blocker.args[0]


@pytest.mark.requires_basilisk
def test_the_monte_carlo_worker_adds_cases_to_a_batch_or_leaves_it_as_it_was(qtbot, tmp_path):
    """Add cases... (backlog item MC-L2, decision MC-55): the worker adds
    the cases in a child process (Basilisk's controller needs a main
    thread) and the summary holds them. Cancelled, the batch is as it was
    and the folder of the cases being added is gone."""
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.gui.monte_carlo_process import ADDING_FOLDER
    from spacemissionstudio.gui.run_worker import MonteCarloWorker

    scenario, mc_config = _short_batch()
    folder = tmp_path / "mc"
    worker = MonteCarloWorker(scenario, mc_config, folder)
    with qtbot.waitSignal(worker.finished_ok, timeout=600000):  # [ms]
        worker.start()
    assert worker.wait(60000)  # [ms]

    adding = MonteCarloWorker(scenario, mc_config, folder, add_count=1)
    failed = []
    adding.failed.connect(failed.append)
    with qtbot.waitSignal(adding.finished_ok, timeout=600000) as blocker:  # [ms]
        adding.start()
    assert adding.wait(60000) and not failed  # [ms]
    assert blocker.args[0] == [] and mcr.load(folder).runs == [0, 1, 2]

    cancelled = MonteCarloWorker(scenario, mc_config, folder, add_count=2)
    with qtbot.waitSignal(cancelled.cancelled, timeout=120000):  # [ms]
        cancelled.start()
        cancelled.request_cancel()  # long before the child has imported Basilisk
    assert cancelled.wait(60000)  # [ms]
    assert mcr.load(folder).runs == [0, 1, 2] and not (folder / ADDING_FOLDER).exists()
    assert mcr.folder_state(folder) == "batch"


@pytest.mark.requires_basilisk
def test_monte_carlo_child_logs_reach_this_process(tmp_path, caplog):
    """An unexpected error in the child process comes back as a
    BatchProcessError, and the child's log record of it reaches this
    process's loggers (the Log view and the log file listen there)."""
    import logging

    from spacemissionstudio.gui.monte_carlo_process import BatchProcessError, run_batch

    scenario, _mc_config = _short_batch()
    caplog.set_level(logging.INFO)
    with pytest.raises(BatchProcessError):
        run_batch(scenario, None, tmp_path / "mc")  # no config: run_monte_carlo raises AttributeError
    assert any(record.name == "spacemissionstudio.gui.monte_carlo_process"
               and "Monte Carlo batch failed" in record.getMessage() for record in caplog.records)


def _written_runs(archive) -> int:
    """How many of a batch's ``run<i>.data`` files are completely written.
    Basilisk's controller opens the gzip file, then pickles into it, so
    the file is there (and ``monte_carlo_results.finished_cases`` counts
    it) while it is
    still being written. A file is complete when its whole gzip stream,
    end marker and checksum included, reads back, and holds something. Just
    after the controller opens it, the file is still empty (the gzip header
    waits in the writer's buffer), and Python's gzip reads an empty file as
    an empty stream without an error: counted as complete, a cancel then left
    no run and no summary (CI, Windows, 2026-12-19). Nothing is unpickled."""
    import gzip
    import zlib

    complete = 0
    for path in archive.glob("run*.data"):
        size = 0
        try:
            with gzip.open(path) as stream:
                while chunk := stream.read(1 << 20):
                    size += len(chunk)
        except (OSError, EOFError, zlib.error):  # not complete yet
            continue
        complete += size > 0
    return complete


def test_a_run_file_still_being_written_is_not_counted_as_written(tmp_path):
    """The causes of the cancel test's flakes, without a batch: a run file
    just opened (still empty) or whose gzip stream is not closed yet is
    there for ``finished_cases`` but not complete; once closed it is both."""
    import gzip
    import os

    from spacemissionstudio.engine import monte_carlo_results

    with open(tmp_path / "run0.data", "wb") as raw:
        stream = gzip.GzipFile(fileobj=raw, mode="wb")
        assert (tmp_path / "run0.data").stat().st_size == 0  # the header waits in the buffer
        assert monte_carlo_results.finished_cases(tmp_path) == 1
        assert _written_runs(tmp_path) == 0  # an empty file reads as an empty gzip stream
        stream.write(os.urandom(200_000))  # incompressible: most of it reaches the file before the close
        stream.flush()
        assert monte_carlo_results.finished_cases(tmp_path) == 1
        assert _written_runs(tmp_path) == 0
        stream.close()
    assert monte_carlo_results.finished_cases(tmp_path) == _written_runs(tmp_path) == 1


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("threads", [1, 2])
def test_a_monte_carlo_batch_can_be_cancelled_keeping_the_runs_finished(tmp_path, threads):
    """Audit G3: a batch could not be cancelled, and the window would not
    close while it ran. Cancel ends the batch's child and the processes
    the controller started from it (its pool with 2 threads); the runs
    finished stay, summarized for the Monte Carlo view, with none listed as
    failed (the ones not finished were stopped).

    The test cancels once one run file is completely written, not as soon
    as one is there: a cancel while the only file was half written left no
    complete run and no summary (CI, 2026-12-12, test (2/2))."""
    import dataclasses

    from spacemissionstudio.engine import monte_carlo_results
    from spacemissionstudio.gui.monte_carlo_process import BatchCancelled, run_batch

    scenario, mc_config = _short_batch(num_runs=12)
    mc_config = dataclasses.replace(mc_config, thread_count=threads)
    scenario.monte_carlo = mc_config
    archive = tmp_path / "mc"
    with pytest.raises(BatchCancelled) as stopped:
        run_batch(scenario, mc_config, archive, should_cancel=lambda: _written_runs(archive) >= 1)
    batch = monte_carlo_results.load(archive)
    assert 1 <= stopped.value.finished == len(batch.runs) < 12
    assert batch.failed == []
    assert monte_carlo_results.finished_cases(archive) < 12


def _parent_of_a_sleeper(pid_queue, cancel_event):
    """A child that starts a grandchild, as the controller starts its pool,
    and waits for Cancel as the batch's child does."""
    import multiprocessing
    import threading
    import time

    from spacemissionstudio.gui import monte_carlo_process

    sleeper = multiprocessing.get_context("spawn").Process(target=time.sleep, args=(60.0,))
    sleeper.start()
    pid_queue.put(sleeper.pid)
    threading.Thread(target=monte_carlo_process._stop_on, args=(cancel_event,), daemon=True).start()
    time.sleep(60.0)


def test_cancel_ends_the_processes_the_batch_started_too():
    """The batch's child ends every process it started before it exits
    (a terminated child would leave the controller's pool running)."""
    import multiprocessing
    import os
    import time

    from spacemissionstudio.gui import monte_carlo_process

    context = multiprocessing.get_context("spawn")
    pid_queue, cancel_event = context.Queue(), context.Event()
    child = context.Process(target=_parent_of_a_sleeper, args=(pid_queue, cancel_event))
    child.start()
    sleeper_pid = pid_queue.get(timeout=30.0)
    cancel_event.set()
    child.join(30.0)
    assert child.exitcode == monte_carlo_process._CANCELLED_EXIT

    def alive(pid: int) -> bool:
        if os.name == "nt":  # os.kill(pid, 0) would end it there, not ask
            import ctypes

            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                return False
            code = ctypes.c_ulong()
            kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            kernel32.CloseHandle(handle)
            return code.value == 259  # STILL_ACTIVE
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        return True

    deadline = time.monotonic() + 10.0
    while alive(sleeper_pid) and time.monotonic() < deadline:
        time.sleep(0.1)
    assert not alive(sleeper_pid)


def _a_batch_whose_pool_replaces_a_worker_after_cancel(scenario, mc_config, archive_dir, allow_scripts, overwrite,
                                                       log_queue, result_queue, cancel_event=None,
                                                       scenario_file=None):
    """Stands in for the batch's child (``monte_carlo_process._child``) in a
    spawned process: one pool worker runs, and when Cancel's thread has
    taken its list of processes, the pool starts a replacement that is not
    in that list, as ``multiprocessing.Pool`` replaced the worker that the
    thread ended (the hang of 2026-11-23)."""
    import multiprocessing
    import threading
    import time
    from pathlib import Path

    from spacemissionstudio.gui import monte_carlo_process

    context = multiprocessing.get_context("spawn")
    worker = context.Process(target=time.sleep, args=(60.0,))
    worker.start()
    take_list = multiprocessing.active_children

    def list_then_a_replacement():
        listed = take_list()
        replacement = context.Process(target=time.sleep, args=(60.0,))
        replacement.start()
        Path(archive_dir, "replacement.pid").write_text(str(replacement.pid), encoding="utf-8")
        return listed

    multiprocessing.active_children = list_then_a_replacement  # in this stand-in process only
    threading.Thread(target=monte_carlo_process._stop_on, args=(cancel_event,), name="cancel", daemon=True).start()
    Path(archive_dir, "running").write_text("", encoding="utf-8")
    time.sleep(60.0)


def _no_summary(*_args):
    """Stands in for the cancelled batch's summary child: nothing to summarize."""


def _running(pid: int) -> bool:
    """Whether process ``pid`` still runs (a zombie does not)."""
    import os

    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return code.value == 259  # STILL_ACTIVE
    try:
        with open(f"/proc/{pid}/stat", encoding="ascii") as stat:
            return stat.read().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False
    except OSError:  # no /proc (macOS)
        pass
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def test_a_cancelled_batch_leaves_no_process_that_its_pool_started_late(tmp_path, monkeypatch):
    """The hang of 2026-11-23 (``docs/DECISIONS.md``): Cancel's thread in
    the batch's child ended the processes in its list, but the controller's
    process pool started a replacement worker meanwhile. That worker
    outlived the child, waited for work for ever and kept the resource
    tracker and the test run's output open, so a run piped to a filter did
    not end. The batch's child has a process group of its own (Windows: a
    job), which ends with the batch."""
    import os
    import signal
    import time
    from types import SimpleNamespace

    from spacemissionstudio.gui import monte_carlo_process
    from spacemissionstudio.gui.monte_carlo_process import BatchCancelled, run_batch

    monkeypatch.setattr(monte_carlo_process, "_child", _a_batch_whose_pool_replaces_a_worker_after_cancel)
    monkeypatch.setattr(monte_carlo_process, "_summary_child", _no_summary)
    with pytest.raises(BatchCancelled):
        run_batch(None, SimpleNamespace(num_runs=1), tmp_path,
                  should_cancel=lambda: (tmp_path / "running").exists())
    replacement = int((tmp_path / "replacement.pid").read_text(encoding="utf-8"))
    try:
        deadline = time.monotonic() + 10.0
        while _running(replacement) and time.monotonic() < deadline:
            time.sleep(0.1)
        assert not _running(replacement)
    finally:
        if _running(replacement):  # the test failed: do not leave it waiting
            os.kill(replacement, signal.SIGTERM)


def test_the_results_for_the_live_plot_are_read_for_a_fifth_of_the_time(monkeypatch):
    """A reading of 1 s is followed by 4 s without one (decision FAST-1)."""
    from types import SimpleNamespace

    from spacemissionstudio.gui import run_worker

    now = [100.0]  # [s]
    monkeypatch.setattr(run_worker, "time", SimpleNamespace(monotonic=lambda: now[0]))
    paced = run_worker.PacedPartials()

    def read():
        now[0] += 1.0  # [s]
        return now[0]

    given = []
    for _ in range(20):
        given.append(paced(read))
        now[0] += 0.5  # [s] a part of the run
    assert [k for k, partial in enumerate(given) if partial is not None] == [0, 8, 16]


@pytest.mark.parametrize("live", [True, False])
def test_the_worker_asks_for_the_results_on_the_way_only_for_the_live_plot(qtbot, monkeypatch, live):
    """With the Live plot on, the run reads its results as often as is cheap;
    with it off, only at the end (decision FAST-1). A part without results
    signals no progress."""
    from spacemissionstudio.gui.run_worker import PacedPartials, RunWorker

    asked = []

    def run_live_impl(service, on_progress, should_cancel):
        asked.append(service.partials)
        on_progress(None, 0.5)
        on_progress(_FakeResultSet(), 1.0)
        return _FakeResultSet()

    _install_fake_engine_service(monkeypatch, run_live_impl)
    worker = RunWorker(_load_two_body_scenario(), live=live)
    progress_calls = []
    worker.progress.connect(lambda *a: progress_calls.append(a))
    with qtbot.waitSignal(worker.finished_ok, timeout=5000):
        worker.start()
    qtbot.waitUntil(lambda: not worker.isRunning(), timeout=5000)
    assert isinstance(asked[0], PacedPartials) if live else asked == ["none"]
    assert len(progress_calls) == int(live)
