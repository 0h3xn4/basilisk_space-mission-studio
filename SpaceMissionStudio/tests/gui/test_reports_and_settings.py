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


"""Exports › All exports and the M8 settings (UI overhaul M8): every export in
one table with the time this machine last wrote it, a row opening the view
that makes it; the UI scale for the next start and reduce motion for the
toasts."""

import re
from pathlib import Path

import numpy as np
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
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    assert w.open_path(_TEMPLATES / "22_starter_first_leo_satellite.json")
    return w


def test_every_export_is_listed_never_written_at_first(qtbot):
    """The exports of plan §5.3, each with its format, view, destination
    and provenance; none written yet on a new machine."""
    from spacemissionstudio.gui.exports_page import EXPORTS, ExportsPage

    page = ExportsPage()
    qtbot.addWidget(page)
    table = page.table
    assert table.row_count() == len(EXPORTS) == 27
    assert [table.header_text(c) for c in range(table.column_count())] == [
        "Export", "Last written\n[UTC]", "Format", "Made in", "Default destination", "Provenance"]
    names = {table.cell(r, 0) for r in range(table.row_count())}
    assert names == {"Plot data", "Plot image", "Every shown plot", "Reproduction bundle", "Events", "Mission output",
                     "Run comparison",
                     "Monte Carlo runs", "Monte Carlo report", "Lifetime estimate", "Budget", "Budget report", "Design checks", "Model analyses",
                     "Re-entry estimate", "Thermal analysis", "Operations plan", "Operations products",
                     "Plan robustness batch", "Flight software", "SIL report",
                     "Starting orbits", "Ephemeris", "3D model", "Calculation report", "Relative motion"}
    assert all(table.cell(r, 1) == "never" for r in range(table.row_count()))
    assert all(table.cell(r, c) for r in range(table.row_count()) for c in range(6))


def test_an_export_is_logged_and_shown_with_its_time_and_path(qtbot, tmp_path, monkeypatch):
    """Exporting the events records the time (UTC with Z) and the path;
    the page, hidden then, shows it when shown."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.gui import event_timeline_widget
    from spacemissionstudio.gui.exports_page import EXPORTS, ExportsPage

    page = ExportsPage()
    qtbot.addWidget(page)
    timeline = event_timeline_widget.EventTimelineWidget()
    qtbot.addWidget(timeline)
    result = ResultSet("run")
    result.add(TimeSeries("sat-1.position_N", np.array([0.0, 60.0]), ("x", "y", "z"), np.zeros((2, 3)), "m"))
    # A shadow entry, so there is an event to export (Export is off without one).
    result.add(TimeSeries("sat-1.eclipse.illumination_factor", np.array([0.0, 60.0]), ("illumination_factor",),
                          np.array([1.0, 0.0])))
    timeline.set_result(result, "2030-01-01T00:00:00Z")
    target = tmp_path / "events.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(target), "")))
    timeline.export_button.click()
    assert target.is_file()
    page.show()
    qtbot.waitExposed(page)
    when = page.last_written("events_csv")
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", when)
    row = [export.key for export in EXPORTS].index("events_csv")
    assert page.table.cell_tooltip(row, 1) == str(target)
    assert page.last_written("output_csv") == "never"


def test_a_row_opens_the_view_that_makes_it(window):
    """Reports opens on Exports; activating a row shows its view."""
    from spacemissionstudio.gui.exports_page import EXPORTS

    window.shell.show_area("reports")
    assert window.current_view() is window.exports_page
    table = window.exports_page.table
    for key, view in (("events_csv", window.event_timeline_widget), ("plot_png", window.results_widget),
                      ("budget_csv", window.budget_widget),
                      ("sil_report", window.software_workspace.sil_runs_page)):  # Software › SIL runs (SW-10)
        index = table.proxy.index([export.key for export in EXPORTS].index(key), 0)
        table.view.activated.emit(index)
        assert window.current_view() is view, key
    window.show_view(window.flight_software_widget)
    assert window.shell.current_area() == "software" and window.software_workspace.current_page() is \
        window.flight_software_widget


def test_the_ui_scale_is_kept_for_the_next_start(window, monkeypatch):
    """Settings › Appearance › UI scale: remembered, says it applies at the
    next start, and becomes QT_SCALE_FACTOR then, unless the environment
    sets one."""
    from spacemissionstudio.gui import app
    from spacemissionstudio.gui.theme import ui_scale_setting

    settings = window.settings_page
    assert ui_scale_setting() == 100 and settings.ui_scale.currentText() == "100 %"
    settings.ui_scale.setCurrentIndex(settings.ui_scale.findText("125 %"))
    assert ui_scale_setting() == 125 and settings.ui_scale_note.text() == "Applies at the next start."
    environ = {}
    app.apply_ui_scale(environ)
    assert environ == {"QT_SCALE_FACTOR": "1.25", app.SCALE_FROM_SETTING_ENV: "1"}
    environ = {"QT_SCALE_FACTOR": "2"}
    app.apply_ui_scale(environ)
    assert environ == {"QT_SCALE_FACTOR": "2"}  # the user's own wins
    settings.ui_scale.setCurrentIndex(settings.ui_scale.findText("100 %"))
    environ = {}
    app.apply_ui_scale(environ)
    assert environ == {}


def test_the_ui_scale_goes_to_200_percent_and_restart_now_applies_it(window, monkeypatch):
    """UI scale up to 200 %, and Restart now (shown after a change) closes
    the window and starts the app again (audit 2026-12 HF-18). The new app
    reads the setting again, not the scale the old one set from it; a
    scale of the user's own environment still wins."""
    from spacemissionstudio.gui import app, restart
    from spacemissionstudio.gui.theme import ui_scale_setting

    settings = window.settings_page
    assert [settings.ui_scale.itemText(i) for i in range(settings.ui_scale.count())] == \
        ["90 %", "100 %", "110 %", "125 %", "150 %", "175 %", "200 %"]
    assert settings.restart_button.isHidden()
    settings.ui_scale.setCurrentIndex(settings.ui_scale.findText("200 %"))
    assert ui_scale_setting() == 200 and not settings.restart_button.isHidden()
    environ = {"QT_SCALE_FACTOR": "1.25", app.SCALE_FROM_SETTING_ENV: "1"}  # as the old app left it
    app.apply_ui_scale(environ)
    assert environ == {"QT_SCALE_FACTOR": "2", app.SCALE_FROM_SETTING_ENV: "1"}

    started = []
    monkeypatch.setattr(restart, "start_again", lambda: started.append(True) or True)
    monkeypatch.setattr(window, "close", lambda: False)  # the user kept the window (unsaved changes)
    settings.restart_button.click()
    assert started == []
    monkeypatch.setattr(window, "close", lambda: True)
    settings.restart_button.click()
    assert started == [True]
    program, arguments = app.restart_command()
    assert arguments == ["-m", "spacemissionstudio.gui.app"]
    settings.ui_scale.setCurrentIndex(settings.ui_scale.findText("100 %"))


def test_toasts_fade_unless_motion_is_reduced(window, qtbot):
    """A toast fades in over 150 ms and is gone at the same time as
    before; with reduce motion it appears without an effect."""
    from spacemissionstudio.gui.feedback import show_toast
    from spacemissionstudio.gui.theme import reduce_motion

    window.show()
    qtbot.waitExposed(window)
    # 3 s shown: the fade-in's end is seen before the fade-out starts even
    # when a loaded test run stalls the event loop (a 600 ms toast left only
    # 300 ms between them, and a longer stall skipped straight to the fade-out).
    toast = show_toast(window, "Saved", duration_ms=3000)
    assert toast.graphicsEffect() is not None  # fading in
    qtbot.waitUntil(lambda: toast.graphicsEffect() is None, timeout=2500)
    qtbot.waitUntil(lambda: toast.graphicsEffect() is not None, timeout=10000)  # fading out
    qtbot.waitUntil(lambda: not toast.isVisible(), timeout=10000)
    window.settings_page.reduce_motion.setChecked(True)
    assert reduce_motion()
    toast = show_toast(window, "Saved", duration_ms=600)
    assert toast.graphicsEffect() is None and toast.isVisible()
    qtbot.waitUntil(lambda: not toast.isVisible(), timeout=5000)
