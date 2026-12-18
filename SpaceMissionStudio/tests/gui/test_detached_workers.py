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

"""A page deleted while its worker runs does not end the process (SRelD
K-44, audit 2026-12 CQ-01, decision K44-11).

A worker that is a widget's Qt child is destroyed with the widget, and
Qt ends the process: "QThread: Destroyed while thread '' is still
running". Decisions K44-9 and K44-10 gave 11 modules' workers no parent
(``background_threads.start_detached``). These tests do the same check
for the last seven places: Results › Overview, End of Life (lifetime and
re-entry), Design Checks, Budgets, Plan and the main window's project
jobs. Each worker is held at a gate, so it still runs when the page goes.

Before the fix each test fails at its first assertion (the worker has
the page as its parent and is not held by ``start_detached``), so a
missing fix shows as a failed test, not as a crashed test process."""

import threading
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_MODEL_TEMPLATE = _TEMPLATES / "28_octagonal_bus_3d_model.json"
_LEO_TEMPLATE = _TEMPLATES / "18_leo_station_keeping.json"
_GATE_S = 10  # [s] at most, if a test fails before it opens the gate


def _gated_run(gate, emit=None):
    """A worker ``run`` that waits for ``gate``, then calls ``emit(worker)``
    (a late result or failure, for a page that may be gone)."""

    def run(worker) -> None:
        gate.wait(_GATE_S)
        if emit is not None:
            emit(worker)

    return run


def _assert_detached(worker) -> None:
    from spacemissionstudio.gui import background_threads

    assert worker is not None and worker.isRunning()
    assert worker.parent() is None, "the worker is the page's Qt child: it would be destroyed with the page"
    assert worker in background_threads._DETACHED


def _delete_while_running(qtbot, page, worker, gate) -> None:
    """Delete ``page`` while ``worker`` runs, then let the worker end: the
    process lives, and the worker is let go."""
    from PySide6.QtCore import QCoreApplication, QEvent

    from spacemissionstudio.gui import background_threads

    page.close()
    page.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)  # the page goes; its worker runs on
    gate.set()
    assert worker.wait(20000)  # [ms]
    qtbot.waitUntil(lambda: worker not in background_threads._DETACHED, timeout=5000)  # [ms]


def test_results_overview_deleted_while_it_works_out_the_figures(qtbot, monkeypatch):
    from spacemissionstudio.engine.results import ResultSet
    from spacemissionstudio.gui import results_overview

    gate = threading.Event()
    monkeypatch.setattr(results_overview._SummaryWorker, "run", _gated_run(gate))
    page = results_overview.ResultsOverview()  # not qtbot's: the test deletes it
    page.set_run(ResultSet("demo"), "Run 1")
    worker = page._worker
    _assert_detached(worker)
    _delete_while_running(qtbot, page, worker, gate)


def test_results_overview_still_shows_its_figures(qtbot):
    """The detached worker still gives the live page its figures."""
    from spacemissionstudio.engine.results import ResultSet
    from spacemissionstudio.gui import background_threads
    from spacemissionstudio.gui.results_overview import ResultsOverview

    page = ResultsOverview()
    qtbot.addWidget(page)
    with qtbot.waitSignal(page.summarized, timeout=10000):  # [ms]
        page.set_run(ResultSet("demo"), "Run 1")
        worker = page._worker
    assert not page.pending
    # This page's worker is let go. Not detached_running() == 0: a worker an
    # earlier test in the same process started may still run (Windows CI).
    qtbot.waitUntil(lambda: worker not in background_threads._DETACHED, timeout=5000)  # [ms]


def test_reentry_section_deleted_while_it_estimates(qtbot, monkeypatch):
    from spacemissionstudio.gui import reentry_section
    from spacemissionstudio.schema import load_scenario

    gate = threading.Event()
    monkeypatch.setattr(reentry_section._Worker, "run", _gated_run(gate, lambda w: w.failed.emit("late")))
    page = reentry_section.ReentrySection()
    page.set_scenario(load_scenario(_MODEL_TEMPLATE), _MODEL_TEMPLATE.parent)
    page.compute()
    worker = page._worker
    _assert_detached(worker)
    _delete_while_running(qtbot, page, worker, gate)


def test_reentry_section_failure_is_shown_by_a_method_of_the_page(qtbot, monkeypatch):
    """A failure reaches the live page through its own method, not a
    lambda that holds the page (a lambda still runs after the page is gone)."""
    from spacemissionstudio.gui import reentry_section
    from spacemissionstudio.schema import load_scenario

    gate = threading.Event()
    gate.set()
    monkeypatch.setattr(reentry_section._Worker, "run", _gated_run(gate, lambda w: w.failed.emit("no mesh")))
    page = reentry_section.ReentrySection()
    qtbot.addWidget(page)
    page.set_scenario(load_scenario(_MODEL_TEMPLATE), _MODEL_TEMPLATE.parent)
    page.compute()
    qtbot.waitUntil(lambda: page._worker is None, timeout=10000)  # [ms]
    assert page.result_label.text() == "Could not estimate: no mesh"


def test_lifetime_page_deleted_while_it_estimates(qtbot, monkeypatch):
    from spacemissionstudio.gui import lifetime_widget
    from spacemissionstudio.schema import load_scenario

    gate = threading.Event()
    monkeypatch.setattr(lifetime_widget._LifetimeWorker, "run", _gated_run(gate, lambda w: w.failed.emit("late")))
    page = lifetime_widget.LifetimeWidget()
    page.set_scenario(load_scenario(_LEO_TEMPLATE))
    page.compute()
    worker = page._worker
    _assert_detached(worker)
    _delete_while_running(qtbot, page, worker, gate)


def test_design_checks_page_deleted_while_it_checks(qtbot, monkeypatch):
    from spacemissionstudio.gui import design_checks_widget
    from spacemissionstudio.schema import load_scenario

    gate = threading.Event()
    monkeypatch.setattr(design_checks_widget._Worker, "run", _gated_run(gate, lambda w: w.failed.emit("late")))
    page = design_checks_widget.DesignChecksWidget()
    page.set_scenario(load_scenario(_MODEL_TEMPLATE), _MODEL_TEMPLATE.parent)
    page.check()
    worker = page._worker
    _assert_detached(worker)
    _delete_while_running(qtbot, page, worker, gate)


def test_budget_page_deleted_while_it_computes(qtbot, monkeypatch):
    from spacemissionstudio.gui import budget_widget
    from spacemissionstudio.schema import load_scenario

    gate = threading.Event()
    monkeypatch.setattr(budget_widget._BudgetWorker, "run", _gated_run(gate, lambda w: w.failed.emit("late")))
    page = budget_widget.BudgetWidget()
    page.set_scenario(load_scenario(_LEO_TEMPLATE))
    page.compute()
    worker = page._worker
    _assert_detached(worker)
    _delete_while_running(qtbot, page, worker, gate)


def test_plan_page_deleted_while_a_job_runs_and_its_result_goes_nowhere(qtbot):
    from spacemissionstudio.gui.plan_widget import PlanWidget

    gate = threading.Event()
    received = []
    page = PlanWidget()
    assert page._run("Planning...", lambda: gate.wait(_GATE_S), received.append)
    worker = page._worker
    _assert_detached(worker)
    _delete_while_running(qtbot, page, worker, gate)
    assert received == []  # the page's done() was not called for a page that is gone


def test_plan_page_gives_a_job_s_result_to_its_done(qtbot):
    """The detached worker still hands the live page's job result to its
    ``done``, once, and the page is free for the next job."""
    from spacemissionstudio.gui.plan_widget import PlanWidget

    received = []
    page = PlanWidget()
    qtbot.addWidget(page)
    assert page._run("Planning...", lambda: 42, received.append)
    qtbot.waitUntil(lambda: page._worker is None, timeout=10000)  # [ms]
    assert received == [42]


def test_a_project_job_is_not_the_window_s_child(qtbot, tmp_path, monkeypatch):
    """File › Export project...'s worker has no parent and is held by
    ``start_detached``; it ends the window's busy state as before."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio import project_file
    from spacemissionstudio.gui import background_threads
    from spacemissionstudio.gui.main_window import MainWindow
    from spacemissionstudio.gui.project_file_dialogs import ProjectJob

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    monkeypatch.setattr(project_file, "reference_data_digest", lambda: {"sha256": "0" * 64, "files": 0})
    gate = threading.Event()
    monkeypatch.setattr(ProjectJob, "run", _gated_run(gate, lambda w: w.cancelled.emit()))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    folder = tmp_path / "mission"
    folder.mkdir()
    assert window.export_project(folder, tmp_path / "mission.smsproj")
    job = window._project_job
    try:
        _assert_detached(job)
    finally:
        gate.set()
    qtbot.waitUntil(lambda: window._project_job is None, timeout=10000)  # [ms]
    qtbot.waitUntil(lambda: job not in background_threads._DETACHED, timeout=5000)  # [ms]
    assert window.commands.action("file.export_project").isEnabled()
