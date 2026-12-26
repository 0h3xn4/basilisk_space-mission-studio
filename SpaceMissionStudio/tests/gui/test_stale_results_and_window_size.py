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

"""The two blockers fixed first from docs/ux-audit.md: the run views say
when their results are from an earlier version of the scenario (U-20),
and the window fits 1280 x 720, also after a comparison of runs with long
names (U-03)."""

from pathlib import Path

import pytest

from spacemissionstudio.gui.widgets import read_layout_item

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


def _finish_a_run(window):
    """What a finished run leaves behind, without running Basilisk."""
    from spacemissionstudio.engine.results import ResultSet

    from run_driver import start_run

    worker = start_run(window)  # Run, without its thread (audit CQ-10)
    worker.finished_ok.emit(ResultSet(scenario_name=window._last_run_scenario.name), None)
    window.finish_run_end()  # M6b: the end of a run is shown in steps; take them


def test_the_banner_says_when_results_are_from_an_earlier_scenario(window):
    """No banner right after a run. An edit shows it, with Re-run enabled.
    Editing back to the run's scenario hides it, since the comparison is
    by the scenario's SHA-256. An invalid scenario shows it with Re-run
    disabled. Opening another scenario clears the run views and the
    banner."""
    banner = window.stale_results_banner
    assert not banner.isVisibleTo(window)  # no run yet
    _finish_a_run(window)
    assert not banner.isVisibleTo(window)

    name = window.scenario_editor.name_edit
    original = name.text()
    name.setText(original + " (edited)")
    assert banner.isVisibleTo(window)
    assert "previous version" in banner.label.text() and banner.rerun_button.isEnabled()

    name.setText(original)
    assert not banner.isVisibleTo(window)

    window.scenario_editor.epoch_edit.setText("2030-13-45T99:00:00")
    assert banner.isVisibleTo(window)
    assert not banner.rerun_button.isEnabled() and "problem" in banner.label.text()

    assert window.open_path(_TEMPLATES / "01_two_body_circular_orbit.json")
    assert not banner.isVisibleTo(window)


def test_re_run_on_the_banner_starts_a_run(qtbot, monkeypatch):
    """The banner's Re-run button starts a run. The run's worker does not
    start its thread (``run_driver.unstarted_runs``), so no simulation
    starts: a real one would outlive the test and, where the support data
    is missing, open an error dialog nobody answers."""
    from PySide6.QtWidgets import QMessageBox
    from run_driver import unstarted_runs

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(_TEMPLATES / "22_starter_first_leo_satellite.json")
    _finish_a_run(window)
    window.scenario_editor.name_edit.setText("edited")
    with unstarted_runs() as started:
        window.stale_results_banner.rerun_button.click()
    assert len(started) == 1


@pytest.fixture
def app_theme(qapp):
    """The app's own look, as ``gui/app.py`` sets it: the Fusion style and
    the bundled Inter font. Without it a test measures the platform's
    native style and font instead (on Windows 11, 1562 px for the window
    this app shows at 1118 px), which no user of the app sees. Restored
    afterwards for the other tests in the process."""
    from spacemissionstudio.gui.theme import apply_theme

    saved = (qapp.style().name(), qapp.font(), qapp.palette(), qapp.styleSheet())
    apply_theme(qapp)
    yield
    style, font, palette, sheet = saved
    from spacemissionstudio.gui.theme import set_app_style_sheet  # never one sheet straight over another (K-44)
    set_app_style_sheet(qapp, sheet)
    qapp.setStyle(style)
    qapp.setFont(font)
    qapp.setPalette(palette)


def test_the_window_fits_1280_by_720_after_a_comparison(app_theme, window, qtbot):
    """A result on show (its export buttons visible) and two runs of a
    scenario with a long name, so Results shows "Compare with". The
    window's minimum size, in the app's own style and font, still fits
    1280 x 720, so resizing it there works. Before the fix a real run's
    window could not go below 1516 x 758: the End of Life form forced the
    height; the run label in the combo, on the same row as the export
    buttons, the width."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    window.show()
    window.show_view(window.results_widget)
    name = "22 - Starter: your first LEO satellite, with a much longer name than usual"
    result = ResultSet(scenario_name=name)
    result.add(TimeSeries("my-sat.position_N", [0.0, 60.0], ("x", "y", "z"),  # [s]
                          [[6928.0e3, 0.0, 0.0], [6927.0e3, 450.0e3, 0.0]], units="m"))  # [m]
    window.results_widget.set_result(result, "2030-01-01T08:30:00")
    window.run_history.add({"name": name}, result, "2030-01-01T08:30:00")
    second = window.run_history.add({"name": name}, result, "2030-01-01T08:30:00")
    window.results_widget.set_runs(window.run_history.runs, second)
    assert window.results_widget.compare_combo.isVisible() and window.results_widget.export_menu_button.isVisible()
    qtbot.wait(100)  # [ms] let the layouts take in the new widgets before measuring

    hint = window.minimumSizeHint()
    assert hint.width() <= 1280 and hint.height() <= 720, hint
    window.resize(1280, 720)  # [px]
    assert (window.width(), window.height()) == (1280, 720)


def test_the_window_fits_1280_by_720_with_provenance_and_warning_lines(app_theme, window, qtbot):
    """A real run's provenance line and a warning under the Results toolbar,
    each one line at the window's width, after two runs. Before the fix
    each counted as four or five lines in the window's minimum height
    (Qt measures a wrapped label at its narrowest), and a session's second
    run made the window 744 px tall."""
    from spacemissionstudio.engine.results import ResultSet, RunProvenance, TimeSeries

    window.show()
    window.show_view(window.results_widget)
    result = ResultSet(scenario_name="22 - Starter: your first LEO satellite",
                       provenance=RunProvenance("3.0.0", "2.12.0", "2026-10-14T09:17:00+00:00", "rkf78", 30.0),
                       warnings=["space weather uses MSFC's prediction (oct2026f10-prd.txt), 50th percentile "
                                 "F10.7 and Ap"])
    result.add(TimeSeries("my-sat.position_N", [0.0, 60.0], ("x", "y", "z"),  # [s]
                          [[6928.0e3, 0.0, 0.0], [6927.0e3, 450.0e3, 0.0]], units="m"))  # [m]
    window.results_widget.set_result(result, "2030-01-01T08:30:00")
    window.run_history.add({"name": result.scenario_name}, result, "2030-01-01T08:30:00")
    second = window.run_history.add({"name": result.scenario_name}, result, "2030-01-01T08:30:00")
    window.results_widget.set_runs(window.run_history.runs, second)
    assert window.results_widget.provenance_label.text() and window.results_widget.run_warning_rows()
    qtbot.wait(100)  # [ms] let the layouts take in the new widgets before measuring

    hint = window.minimumSizeHint()
    assert hint.height() <= 720, hint
    window.resize(1280, 720)  # [px]
    assert (window.width(), window.height()) == (1280, 720)
    rw = window.results_widget
    for note in (rw.provenance_label,):
        least = read_layout_item(rw.layout(), lambda item: item.minimumSize(), rw.layout().indexOf(note))
        assert least.height() <= 2 * note.fontMetrics().lineSpacing() + 4, note.text()  # [px]
        assert note.height() >= note.fontMetrics().height()  # still shown in full at the window's width


def test_exports_of_a_run_older_than_the_editor_say_so(window):
    """Audit HF-05 (b): after an edit, the shown run's provenance records
    "scenario_matches_editor": false, an exported image's footer starts with
    STALE and Exports › All exports says so; editing back clears all three."""
    from spacemissionstudio.engine.results import ResultSet, RunProvenance

    from run_driver import start_run

    worker = start_run(window)  # Run, without its thread (audit CQ-10)
    worker.finished_ok.emit(ResultSet(scenario_name=window._last_run_scenario.name,
                                      provenance=RunProvenance("3.0.0", "2.12.0", "2026-12-01T00:00:00Z", "rk4", 10.0)),
                            None)
    window.finish_run_end()
    result = window.results_widget._result
    assert result.scenario_matches_editor is True
    assert result.provenance_record()["scenario_matches_editor"] is True
    assert not window.exports_page.stale_note.isVisibleTo(window.exports_page)
    name = window.scenario_editor.name_edit
    original = name.text()
    name.setText(original + " (edited)")
    assert result.scenario_matches_editor is False
    assert result.provenance_record()["scenario_matches_editor"] is False
    assert window.exports_page.stale_note.isVisibleTo(window.exports_page)
    assert window.results_widget.export_footer_lines()[0].startswith("STALE")
    name.setText(original)
    assert result.scenario_matches_editor is True and not window.results_widget.export_footer_lines()[0].startswith(
        "STALE")
    assert not window.exports_page.stale_note.isVisibleTo(window.exports_page)
