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

"""The end of a run and its record (UI overhaul M5a): a run saved and the
store pruned in a worker, listed at once; Compare refreshed when shown and
Results drawn once; Run > History with each run's status, mode, duration
and provenance; the Log's record of each run."""

import json
import threading
from datetime import datetime
from pathlib import Path

import pytest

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
    """A main window with template 22 open; closing it discards changes."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    assert w.open_path(_TEMPLATES / "22_starter_first_leo_satellite.json")
    qtbot.waitUntil(lambda: not w.run_history.loading, timeout=10000)
    return w


def _finish_a_run(window, warnings=()):
    from spacemissionstudio.engine.results import ResultSet

    from run_driver import start_run

    worker = start_run(window)  # Run, without its thread (audit CQ-10)
    worker.finished_ok.emit(ResultSet(scenario_name=window._last_run_scenario.name, warnings=list(warnings)), None)
    window.finish_run_end()  # M6b: the end of a run is shown in steps; take them


def _saved(window, qtbot):
    qtbot.waitUntil(lambda: not window.run_history.saving, timeout=10000)


# -- the end of a run ------------------------------------------------------------------------------


def test_a_run_is_saved_in_a_worker_and_listed_at_once(window, qtbot, monkeypatch):
    """The run is listed when it ends; it is saved, and the store pruned, in
    another thread, and History says "Saving..." until it is on disk."""
    from spacemissionstudio.engine import run_store

    threads, gate = [], threading.Event()
    real_save = run_store.save

    def slow_save(*args, **kwargs):
        threads.append(threading.current_thread())
        gate.wait(10)
        return real_save(*args, **kwargs)

    monkeypatch.setattr(run_store, "save", slow_save)
    _finish_a_run(window)
    record = window.run_history.runs[-1]
    assert record.number == 1 and record.saved is None
    assert window.history_view.entries()[0].saved == "Saving..."
    gate.set()
    _saved(window, qtbot)
    assert threads and threads[0] is not threading.main_thread()
    assert record.saved is not None
    assert window.history_view.entries()[0].saved == "Saved"


def test_closing_waits_for_a_run_being_saved(window, qtbot, monkeypatch):
    """A run that ended just before the window closes is on disk after it."""
    from spacemissionstudio.engine import run_store

    real_save = run_store.save
    monkeypatch.setattr(run_store, "save", lambda *a, **k: (threading.Event().wait(0.3), real_save(*a, **k))[1])
    _finish_a_run(window)
    record = window.run_history.runs[-1]
    window._mark_clean()
    assert window.close()
    assert record.saved is not None
    assert [saved.number for saved in run_store.load_index(window.run_history.store_root)] == [1]


def test_compare_is_refreshed_when_shown_not_at_the_end_of_a_run(window, monkeypatch):
    """Compare's plot took 58-113 ms at the end of every run: it is
    refreshed when it is shown, once."""
    calls = []
    real = window.compare_widget.set_runs
    monkeypatch.setattr(window.compare_widget, "set_runs", lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    window.show_view(window.results_widget)
    _finish_a_run(window)
    assert calls == []
    window.show_view(window.compare_widget)
    assert calls == [1] and window.compare_widget.run_list.count() == 1


def test_results_are_drawn_once_at_the_end_of_a_run(window, monkeypatch):
    """With nothing compared, keeping the run does not draw the plots a
    second time."""
    from run_driver import start_run

    from spacemissionstudio.engine.results import ResultSet

    worker = start_run(window)  # Run, without its thread (audit CQ-10); it clears the views
    calls = []
    real = window.results_widget._redraw
    monkeypatch.setattr(window.results_widget, "_redraw", lambda: (calls.append(1), real())[1])
    worker.finished_ok.emit(ResultSet(scenario_name=window._last_run_scenario.name), None)
    window.finish_run_end()  # M6b: the end of a run is shown in steps; take them
    assert len(calls) == 1


# -- Run > History ---------------------------------------------------------------------------------


def test_history_lists_a_run_with_its_status_mode_and_duration(window, qtbot):
    """A finished run: Done, Single, "Run 1", how long it took; its
    double-click shows Results. The empty state has Run."""
    view = window.history_view
    assert view.empty.isVisibleTo(view) and not view.table.isVisibleTo(view)
    assert view.empty_run_button.property("variant") != "primary"  # the top bar's Run is the accent (UI-03)
    _finish_a_run(window)
    _saved(window, qtbot)
    entry = view.entries()[0]
    assert (entry.status, entry.mode, entry.number, entry.saved) == ("done", "Single", 1, "Saved")
    assert entry.duration_s is not None and entry.duration_s >= 0  # [s]
    model = view.model
    texts = [model.text(entry, column) for column in range(model.columnCount())]
    assert texts[:4] == ["Done", "Run 1", window._last_run_scenario.name, "Single"]
    assert texts[5].endswith(" s")
    view.table.doubleClicked.emit(view.proxy.index(0, 0))
    assert window.current_view() is window.results_widget


def test_a_failed_run_and_a_batch_are_listed_for_the_session(window):
    """The run store keeps neither: History lists them for the session, a
    failure with its message."""
    from run_driver import start_run

    start_run(window).failed.emit("boom")  # Run, without its thread (audit CQ-10)
    entry = window.history_view.entries()[0]
    assert (entry.status, entry.mode, entry.saved, entry.detail) == ("failed", "Single", "Not kept", "boom")
    assert entry.started_utc.endswith("Z")
    window._add_history_extra("partial", "Monte Carlo", "20 runs, 2 failed; saved in /tmp/batch")
    statuses = [e.status for e in window.history_view.entries()]
    assert sorted(statuses) == ["failed", "partial"]


def test_history_lists_earlier_runs_read_in_a_worker(qtbot, monkeypatch, tmp_path):
    """The runs of an earlier session are read in a worker and listed:
    saved, their mode not recorded."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.engine import run_store
    from spacemissionstudio.engine.results import ResultSet
    from spacemissionstudio.gui.main_window import MainWindow
    from spacemissionstudio.gui.run_history import RunHistory

    earlier = RunHistory(store_root=run_store.default_root())
    earlier.add({"name": "yesterday"}, ResultSet(scenario_name="yesterday"), "",
                finished=datetime(2026, 10, 13, 17, 0), scenario_path=str(tmp_path / "yesterday.json"))
    threads = []
    real = run_store.load_index
    monkeypatch.setattr(run_store, "load_index", lambda root: (threads.append(threading.current_thread()),
                                                               real(root))[1])
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    # Listed with their scenario (the landing page): open one of the same name.
    path = tmp_path / "yesterday.json"
    path.write_text(json.dumps(dict(json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text()),
                                    name="yesterday")), encoding="utf-8")
    assert window.open_path(path)
    qtbot.waitUntil(lambda: bool(window.history_view.entries()), timeout=10000)
    assert threads and threads[0] is not threading.main_thread()
    entry = window.history_view.entries()[0]
    assert (entry.scenario, entry.saved, entry.mode, entry.number) == ("yesterday", "Saved", "", 1)
    assert window.history_view.model.text(entry, 3) == "-"


def test_a_runs_provenance_opens_in_a_popover_and_rows_copy(window, qtbot):
    """Provenance shows the selected run's in a popover; Copy and Ctrl+C put
    the rows on the clipboard as tab-separated text with the header."""
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui.run_history_view import HISTORY_COLUMNS, HistoryEntry

    view = window.history_view
    view.set_entries([HistoryEntry(status="done", scenario="sat", number=4, mode="Single",
                                   started_utc="2026-10-22T10:00:00Z", duration_s=12.5, saved="Saved",
                                   provenance={"basilisk_version": "2.12.0", "integrator": "rkf78"})])
    assert not view.provenance_button.isEnabled()
    view.table.selectRow(0)
    assert view.provenance_button.isEnabled()
    view.provenance_button.click()
    assert view.popover.isVisible() and "basilisk_version: 2.12.0" in view.popover.body.text()
    view.popover.hide()
    view.copy()
    lines = QApplication.clipboard().text().splitlines()
    assert lines[0] == "\t".join(HISTORY_COLUMNS)
    assert lines[1].split("\t")[:6] == ["Done", "Run 4", "sat", "Single", "2026-10-22T10:00:00Z", "13 s"]


# -- the Log -----------------------------------------------------------------------------------------


def test_the_log_records_each_run(window, qtbot, caplog):
    """Start, end with its length, the run's warnings and where it is saved,
    from the GUI (the engine logs nothing during a normal run)."""
    import logging

    caplog.set_level(logging.INFO, logger="spacemissionstudio.run")  # the app logs INFO (logging_setup)
    _finish_a_run(window, warnings=["drag off: the orbit does not decay"])
    _saved(window, qtbot)
    messages = [message for _created, _level, name, message in window.log_widget.records
                if name == "spacemissionstudio.run"]
    assert any(m.startswith("Run 1 done in ") for m in messages)
    assert "Run 1: drag off: the orbit does not decay" in messages
    assert any(m.startswith("Run 1 saved to ") for m in messages)


def test_the_log_copies_what_it_shows(window, caplog):
    """Copy puts the selection, or every record shown, on the clipboard."""
    import logging

    from PySide6.QtWidgets import QApplication

    caplog.set_level(logging.INFO, logger="spacemissionstudio.run")
    logging.getLogger("spacemissionstudio.run").info("Run 9 done in 1.0 s: test, 0 series")
    window.log_widget.copy()
    assert "Run 9 done in 1.0 s" in QApplication.clipboard().text()


# -- pinned runs and the pruning notice (audit HF-07) ----------------------------------------------


def test_run_history_pins_a_saved_run(window, qtbot, monkeypatch):
    """Run › History's Pin keeps the selected run whatever the limits: its
    Saved column says so and the button turns into Unpin."""
    from spacemissionstudio.gui import main_window_run_views as module

    toasts = []
    monkeypatch.setattr(module, "show_toast", lambda _w, text, kind="info", **_k: toasts.append((text, kind)))
    _finish_a_run(window)
    view = window.history_view
    view.table.selectRow(0)
    assert not view.pin_button.isEnabled() or window.run_history.saving  # not on disk yet: nothing to pin
    _saved(window, qtbot)
    view.table.selectRow(0)
    assert view.pin_button.isEnabled() and view.pin_button.text() == "Pin"
    view.pin_button.click()
    record = window.run_history.runs[-1]
    assert record.pinned and view.entries()[0].saved == "Saved, pinned"
    assert toasts[-1][0].endswith("is pinned: it is never deleted to make room")
    view.table.selectRow(0)
    assert view.pin_button.text() == "Unpin"
    view.pin_button.click()
    assert not record.pinned and view.entries()[0].saved == "Saved"


def test_pruned_runs_are_named_in_a_toast_and_the_log(window, monkeypatch, caplog):
    """The run store's limits never delete a run silently: a toast names the
    oldest and how many more, the Log names each one."""
    import logging

    from spacemissionstudio.gui import main_window_run_views as module

    toasts = []
    monkeypatch.setattr(module, "show_toast", lambda _w, text, kind="info", **_k: toasts.append((text, kind)))
    with caplog.at_level(logging.INFO):
        window.run_history.pruned.emit(["Run 1 (13 Oct 12:19): baseline", "Run 2 (13 Oct 12:20): other"])
    assert toasts and "Run 1 (13 Oct 12:19) and 1 more" in toasts[-1][0] and "Pin a run" in toasts[-1][0]
    assert any("Run 1 (13 Oct 12:19): baseline; Run 2 (13 Oct 12:20): other" in r.getMessage()
               for r in caplog.records)
