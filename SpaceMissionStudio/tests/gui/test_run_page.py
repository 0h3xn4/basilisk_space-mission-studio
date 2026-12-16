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

"""Run > Run (UI overhaul M5b): the run mode as a segmented control in the
Run area's header, and on one page what the next run uses -- Live plot
for a single run, the archive folder of a Monte
Carlo batch (remembered per scenario), the spacecraft and program of a
SIL run."""

import sys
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
    return w


def test_the_mode_is_chosen_in_one_place_and_the_page_follows(window):
    """The run mode is chosen beside the top bar's Run only (audit 2026-12
    UX-12: it was also a segmented control in the Run area's header). The
    page names the mode, says where it is chosen and shows its options."""
    page = window.run_page
    assert not hasattr(window, "run_mode_control")
    assert page.stack.currentWidget() is page.pages["single"]
    assert page.mode_label.text().startswith("Mode: Single run, chosen beside Run in the top bar.")
    window.monte_carlo_action.trigger()  # the top bar's menu
    assert window.run_mode == "monte_carlo" and window.run_mode_button.text().startswith("Monte Carlo")
    assert page.stack.currentWidget() is page.pages["monte_carlo"] and page.mode_label.text().startswith(
        "Mode: Monte Carlo")
    window.set_run_mode("sil")
    assert page.stack.currentWidget() is page.pages["sil"]


def test_live_plot_is_one_setting_on_the_page_and_in_the_palette(window):
    """The page's Live plot box and the Live plot command are one setting."""
    check, action = window.run_page.live_plot_check, window.live_plot_action
    check.setChecked(not action.isChecked())
    assert action.isChecked() is check.isChecked()
    action.trigger()
    assert check.isChecked() is action.isChecked()


def test_the_monte_carlo_folder_is_used_without_asking_and_remembered_per_scenario(window, monkeypatch, tmp_path):
    """A folder in the field starts the batch without the folder picker; it
    is remembered for that scenario, not for another one."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui.run_worker import MonteCarloWorker

    def no_picker(*_args, **_kwargs):
        raise AssertionError("the folder picker opened")

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(no_picker))
    monkeypatch.setattr(MonteCarloWorker, "start", lambda self: None)  # no batch is flown
    mc = _TEMPLATES / "09_monte_carlo_dispersion_analysis.json"
    assert window.open_path(mc)
    window.set_run_mode("monte_carlo")
    archive = tmp_path / "mc_archive"
    window.run_page.archive_edit.setText(str(archive))
    window.run_page.archive_edit.editingFinished.emit()
    window.on_run()
    assert window._mc_worker is not None and window._mc_worker.archive_dir == archive
    window._mc_worker = None
    window._set_running(False)
    window._dirty = False
    assert window.open_path(_TEMPLATES / "22_starter_first_leo_satellite.json")
    assert window.run_page.archive_dir() == ""  # another scenario, its own folder
    assert window.open_path(mc)
    assert window.run_page.archive_dir() == str(archive)


def test_an_empty_monte_carlo_folder_falls_back_to_the_picker(window, monkeypatch, tmp_path):
    """With no folder on the page, Run asks for one, and the page keeps it."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui.run_worker import MonteCarloWorker

    archive = tmp_path / "picked"
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(archive)))
    monkeypatch.setattr(MonteCarloWorker, "start", lambda self: None)
    assert window.open_path(_TEMPLATES / "09_monte_carlo_dispersion_analysis.json")
    window.set_run_mode("monte_carlo")
    assert window.run_page.archive_dir() == ""
    window.on_run()
    assert window._mc_worker.archive_dir == archive and window.run_page.archive_dir() == str(archive)


def test_sil_without_a_program_says_what_to_do(window, monkeypatch):
    """A SIL run whose program is not chosen and confirmed does not start;
    a toast says where to choose it and the page shows the form."""
    from spacemissionstudio.gui import fsw_workbench_widget

    monkeypatch.setattr(fsw_workbench_widget, "exportable_reason", lambda scenario, spacecraft: None)
    toasts, runs = [], []
    from spacemissionstudio.gui import main_window_run  # the code moved there (audit 2026-12 CQ-08)
    monkeypatch.setattr(main_window_run, "show_toast", lambda parent, text, **k: toasts.append(text))
    monkeypatch.setattr(window, "_launch_run", lambda sil=None: runs.append(sil))
    window.set_run_mode("sil")
    window.on_run()
    assert runs == [] and window.current_view() is window.run_page
    assert window.run_page.sil_combo.currentText() == "my-sat" and window.run_page.sil_form is not None
    assert toasts and "Browse..." in toasts[-1]  # the field on this page (review FSW-UX-04)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_a_refused_sil_run_shows_its_reason_on_the_flight_software_page(window, monkeypatch, tmp_path):
    """Review FSW-UX-09 (slice SW-01): a SIL run refused on Run, or by the
    runner before it started (its worker fails before any report), shows
    in the comparison panel with its full reason, not "No SIL run yet"."""
    from spacemissionstudio.gui import fsw_workbench_widget, main_window_run
    from spacemissionstudio.gui.run_worker import RunWorker

    monkeypatch.setattr(fsw_workbench_widget, "exportable_reason", lambda scenario, spacecraft: None)
    monkeypatch.setattr(main_window_run, "show_toast", lambda parent, text, **k: None)
    monkeypatch.setattr(RunWorker, "start", lambda self: None)  # no run is flown
    window.set_run_mode("sil")
    window.on_run()
    panel = window.flight_software_widget.comparison
    assert window._run_worker is None
    assert panel.title_label.text() == "my-sat: SIL run not started" and "Browse..." in panel.status_label.text()
    program = tmp_path / "fsw_host"
    program.write_bytes(b"#!/bin/sh\nexit 0\n")
    program.chmod(0o755)
    window.run_page.sil_form.path_edit.setText(str(program))
    window.run_page.sil_form.consent_check.setChecked(True)
    window.on_run()
    assert window._run_worker is not None and window._run_worker.sil is not None
    window._run_worker.failed.emit(f"SIL run failed: {program} is not executable")  # as the runner refuses
    assert panel.title_label.text() == "my-sat: SIL run not started"
    assert panel.status_label.text() == f"{program} is not executable."
    assert window.current_view() is window.software_workspace.sil_runs_page  # Software › SIL runs (SW-10)


def test_saving_ends_the_not_saved_line_of_an_export(window, tmp_path):
    """Review FSW-UX-05 (slice SW-02): a save (every path to a clean
    state) tells the Flight Software page that its records are saved."""
    widget = window.flight_software_widget
    widget._unsaved.add("my-sat")
    window._save_to(tmp_path / "saved.json")
    assert not widget._unsaved
