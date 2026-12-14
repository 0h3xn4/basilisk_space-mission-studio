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

"""The run state the window shows, and runs whose results are not valid
(audit 2026-12, fix thread F1): Re-run during a run (UX-01), the state
during a run and after New (UX-05), a run that is done with problems
(HF-01), the stale banner over every view of a run (HF-05), Undo back to
the saved state (UX-10) and the three levels of a warning (HF-12)."""

import threading
import time
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import Qt, QThread, Signal

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture(autouse=True)
def _isolated_autosave(tmp_path, monkeypatch):
    """Keep the window's autosave away from the real home directory."""
    from spacemissionstudio.gui import autosave

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")


@pytest.fixture
def window(qtbot, monkeypatch):
    """A main window with template 22 open; closing it discards changes
    (the run store is under the test's home: tests/conftest.py)."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    assert w.open_path(_TEMPLATES / "22_starter_first_leo_satellite.json")
    return w


def _result(name: str, warnings=(), samples: int = 3):
    """A run's result with one position series of ``samples`` samples, 60 s
    apart, and ``warnings``."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    result = ResultSet(scenario_name=name, warnings=list(warnings))
    t_s = np.arange(samples) * 60.0  # [s]
    result.add(TimeSeries("my-sat.position_N", t_s, ("x", "y", "z"), np.full((samples, 3), 7.0e6), units="m"))
    return result


def _finish_a_run(window, warnings=(), samples: int = 3):
    """What a finished run leaves behind, without running Basilisk."""
    window._start_busy("Running...")  # the run's start, as _launch_run makes it
    window._last_run_scenario = window.scenario_editor.to_scenario()
    window._last_run_epoch_utc = window._last_run_scenario.epoch_utc
    window._on_run_finished(_result(window._last_run_scenario.name, warnings, samples))
    window.finish_run_end()  # M6b: the end of a run is shown in steps; take them


def _reentry():
    from spacemissionstudio.engine.findings import Finding

    return Finding("my-sat re-entered: below 100 km at t = 0.00 days -- the run stopped there", "run.reentry_stopped",
                   limit="100 km")


class _BlockingWorker(QThread):
    """A run worker whose run goes on until ``release`` is set (at most 10 s)."""

    instances: list = []
    release = threading.Event()
    progress = Signal(object, float)
    phase = Signal(str)
    fraction = Signal(float)
    finished_ok = Signal(object, object)
    failed = Signal(str)
    cancelled = Signal(object, object)
    refused = Signal(str)
    sil_report = Signal(object, str)

    def __init__(self, scenario, *args, **kwargs):
        super().__init__()
        self.scenario = scenario
        _BlockingWorker.instances.append(self)

    def run(self):
        _BlockingWorker.release.wait(10)  # [s]
        self.cancelled.emit(_result(self.scenario.name), None)

    def request_cancel(self):
        _BlockingWorker.release.set()


@pytest.fixture
def blocking_worker(monkeypatch):
    _BlockingWorker.instances = []
    _BlockingWorker.release = threading.Event()
    from spacemissionstudio.gui import main_window_run  # the code moved there (audit 2026-12 CQ-08)
    monkeypatch.setattr(main_window_run, "RunWorker", _BlockingWorker)
    yield _BlockingWorker
    _BlockingWorker.release.set()
    for worker in _BlockingWorker.instances:
        worker.wait(10000)  # [ms]


# -- UX-01, UX-05: a run going ---------------------------------------------------------------------

def test_re_run_during_a_run_starts_nothing_and_never_blocks(window, blocking_worker, qtbot):
    """UX-01: Re-run on the stale banner during a run froze the window in
    QThread.wait() until the run ended, then started a second, hidden run.
    Now the banner is hidden while a run goes (UX-05), and Run from any
    caller says that a run is going and returns at once: one worker."""
    _finish_a_run(window)
    window.scenario_editor.name_edit.setText("edited")  # the banner offers Re-run
    window.show_view(window.results_widget)
    assert window.stale_results_banner.isVisibleTo(window)
    window.on_run()
    assert len(blocking_worker.instances) == 1 and blocking_worker.instances[0].isRunning()
    assert not window.stale_results_banner.isVisibleTo(window)  # UX-05: not while a run goes

    started = time.monotonic()
    window.stale_results_banner.rerun_button.click()  # as the banner's button would, had it stayed
    window.on_run()
    assert time.monotonic() - started < 2.0  # [s] the worker blocks for 10 s
    assert len(blocking_worker.instances) == 1
    assert window.statusBar().currentMessage().startswith("A run is going")

    window.on_abort_run()
    qtbot.waitUntil(lambda: not window._running, timeout=10000)  # [ms]


def test_a_retired_worker_is_kept_until_its_thread_returns(window, qtbot):
    """UX-01: the window no longer waits for an earlier run's thread on the
    GUI thread; it keeps the thread until the thread's own end, so Qt never
    destroys a running thread."""
    from spacemissionstudio.gui.main_window import _retire_worker

    release = threading.Event()

    class _Lingers(QThread):
        def run(self):
            release.wait(5)  # [s]

    worker = _Lingers()
    worker.start()
    started = time.monotonic()
    _retire_worker(window, worker)
    assert time.monotonic() - started < 1.0  # [s] no wait
    assert worker in window._retired_workers
    release.set()
    qtbot.waitUntil(lambda: worker not in window._retired_workers, timeout=5000)  # [ms]
    _retire_worker(window, None)  # no earlier worker: nothing to keep


def test_the_header_says_which_run_is_going(window, blocking_worker, qtbot):
    """UX-05: during a run the header said "Run N ... done" of the run
    before; now it says the new run is going, and the run's end replaces it."""
    _finish_a_run(window)
    window.on_run()
    assert "running since" in window.top_bar.last_run and window.top_bar.last_run.startswith("Run ")
    window.on_abort_run()
    qtbot.waitUntil(lambda: not window._running, timeout=10000)  # [ms]
    assert "running" not in window.top_bar.last_run and "cancelled" in window.top_bar.last_run


def test_new_clears_the_state_of_the_run_before(window):
    """UX-05: after New the chip still said "Run 1: done", the header the
    run's time, and Results showed the stale banner over empty views."""
    _finish_a_run(window)
    assert "done" in window.run_chip.text()
    window.scenario_editor.name_edit.setText("edited")
    window.on_new()
    assert window.run_chip.state == "idle" and window.run_chip.text() == "No run yet"
    assert window.top_bar.last_run == ""
    window.show_view(window.results_widget)
    window.show_view(window.results_overview)
    assert not window.stale_results_banner.isVisibleTo(window)


# -- HF-01: done with problems ---------------------------------------------------------------------

def test_a_run_whose_results_are_affected_is_done_with_problems(window):
    """HF-01: a run that re-entered at t = 0 showed a green "done". Now the
    chip, the header and Run › History say "done with problems", and a
    banner over the run's views names the finding."""
    _finish_a_run(window, warnings=[_reentry()])
    assert window.run_chip.state == "problems"
    assert "done with problems" in window.run_chip.text()
    assert "done with problems" in window.top_bar.last_run
    window.show_view(window.results_overview)
    banner = window.run_problems_banner
    assert banner.isVisibleTo(window) and "re-entered" in banner.label.text()
    window.show_view(window.scenario_editor)
    assert not banner.isVisibleTo(window)  # not above the editor
    from spacemissionstudio.gui.run_history_view import run_entry

    assert run_entry(window.run_history.runs[-1], "Saved").status == "problems"  # Run › History's row


def test_a_normal_run_is_done(window):
    """HF-01: a run without such a finding is still "done", with no banner."""
    _finish_a_run(window)
    assert window.run_chip.state == "done"
    window.show_view(window.results_overview)
    assert not window.run_problems_banner.isVisibleTo(window)


def test_the_run_length_is_never_missing_and_says_when_a_run_stopped_early():
    """HF-01: a run that stopped at its start had no Run length card (the
    figure was dropped without a sample), so its zeros read as a result.
    Now the card shows 0 h, and stopped early against the scenario's
    duration."""
    from spacemissionstudio.engine import run_summary
    from spacemissionstudio.gui.results_overview import CardLimits, card_status

    figures = {figure.key: figure for figure in run_summary.summarize(_result("s", samples=0))}
    assert figures["run_length"].value == 0.0
    scenario = {"sim_settings": {"duration_days": 1.0, "record_interval_s": 60.0, "dynamics_task_rate_s": 10.0},
                "mission_sequence": []}  # [day], [s]
    limits = CardLimits.of_run(None, scenario)
    assert card_status(figures["run_length"], limits) == "Stopped at 0.00 of 24.00 h"
    full = run_summary.Figure("run_length", "Run length", "h", 24.0 - 60.0 / 3600.0, 2)  # one sample short [h]
    assert card_status(full, limits) is None
    assert card_status(figures["run_length"], CardLimits.of_run(None, scenario | {"mission_sequence": [{}]})) is None


def test_run_anyway_is_asked_for_an_initial_state_that_cannot_be_flown(window, blocking_worker, monkeypatch):
    """HF-01 (b): a perigee below the surface started a run that stopped at
    once. Now Run asks "Run anyway?" first; No starts nothing."""
    from PySide6.QtWidgets import QMessageBox

    asked = []

    def answer(*args, **kwargs):
        asked.append(args[1])
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", staticmethod(answer))
    window.scenario_editor.from_scenario(_scenario_with_semi_major_axis(window, 550.0))  # [km]
    window.scenario_editor.revalidate()
    window.on_run()
    assert asked == ["Run anyway?"] and not blocking_worker.instances


def _scenario_with_semi_major_axis(window, semi_major_axis_km: float):
    import dataclasses

    scenario = window.scenario_editor.to_scenario()
    spacecraft = scenario.spacecraft[0]
    orbit = dataclasses.replace(spacecraft.orbit, semi_major_axis_km=semi_major_axis_km)  # [km]
    return dataclasses.replace(scenario, spacecraft=[dataclasses.replace(spacecraft, orbit=orbit)])


# -- HF-05: the stale banner over every view of a run ----------------------------------------------

@pytest.mark.parametrize("view", ["results_overview", "mission_view_widget", "exports_page", "thermal_widget"])
def test_the_stale_banner_shows_over_every_view_of_a_run(window, view):
    """HF-05: Results › Overview (the tab Results opens on), the 3D View and
    Exports › All exports showed an older run's figures with no banner, and so
    did Run › Thermal, which is solved on the last run (HF-02). The
    header also says that the run shown is older than the scenario."""
    _finish_a_run(window)
    window.scenario_editor.name_edit.setText("edited")
    window.show_view(getattr(window, view))
    assert window.stale_results_banner.isVisibleTo(window)
    assert "older than the scenario" in window.top_bar.detail_label.text()


@pytest.mark.parametrize("view_id", ["3d_view", "map", "thermal"])
def test_a_view_of_a_run_in_its_own_window_carries_the_banners(window, view_id):
    """HF-05 (the part #428 left): the 3D View, the Map and Run › Thermal
    in their own window showed an older or affected run with no banner,
    since the main window's banners sit above its own work area. Now each
    such window has both, whatever the main window shows, and they go
    when the view is back in the main window."""
    _finish_a_run(window, warnings=[_reentry()])
    view = window.breakouts.detach(view_id)
    stale, problems = window.window_banners[view_id]
    assert problems.isVisibleTo(view) and "re-entered" in problems.label.text()
    assert not stale.isVisibleTo(view)
    window.show_view(window.scenario_editor)
    window.scenario_editor.name_edit.setText("edited")
    assert not window.stale_results_banner.isVisibleTo(window)  # not above the editor in the main window
    assert stale.isVisibleTo(view) and stale.rerun_button.isEnabled()
    assert "previous version" in stale.label.text()
    assert all(banner.isHidden() for other, pair in window.window_banners.items() if other != view_id
               for banner in pair)  # the docked views' own pairs: the main window's pair is theirs
    window.breakouts.attach(view_id)
    assert not stale.isVisibleTo(view) and not problems.isVisibleTo(view)


# -- UX-10: Undo back to the saved state ----------------------------------------------------------

def test_undo_back_to_the_opened_state_is_not_unsaved(window):
    """UX-10: undoing every edit still said "Unsaved changes"."""
    editor = window.scenario_editor
    editor.name_edit.setText("edited")
    window._history_timer.stop()
    window._record_history()
    assert window._dirty
    window.undo_action.trigger()
    assert not window._dirty and window.top_bar.save_state != "Unsaved changes"
    window.redo_action.trigger()
    assert window._dirty


# -- HF-12: three levels --------------------------------------------------------------------------

def test_warnings_have_three_levels_and_notes_are_not_counted(qtbot):
    """HF-12: four routine warnings on every run hid the one that matters.
    A known approximation is a Note (listed last, not counted); a finding
    that affects the results is listed first."""
    from spacemissionstudio.engine.findings import Finding
    from spacemissionstudio.gui.workspace_panels import ProblemsWidget

    widget = ProblemsWidget()
    qtbot.addWidget(widget)
    counts = []
    widget.counts_changed.connect(lambda errors, warnings: counts.append((errors, warnings)))
    note = Finding("Earth orientation: IAU rotation model, no IERS data installed", "earth_orientation.none")
    widget.set_problems([("warning", note, str(note)), ("warning", "a plain warning", "a plain warning"),
                         ("warning", _reentry(), str(_reentry()))])
    assert counts[-1] == (0, 2)
    assert [row[0] for row in widget.shown_rows()] == ["Results affected", "Warning", "Note"]
    for row in range(3):  # each level's icon paints in its theme colour (a wrong token raised in paint())
        index = widget.proxy.index(row, 0)
        assert not index.data(Qt.ItemDataRole.DecorationRole).pixmap(16, 16).isNull()  # [px]
