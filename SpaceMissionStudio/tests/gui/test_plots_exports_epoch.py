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
"""Audit 2026-12, fix thread F5: Results › Plots' save buttons (UX-03), the
error that no one sees (UX-03), an epoch with a UTC offset (HF-08), the
visible provenance footer on exported plots (HF-11), the leftover event
notes (UX-16), plots that do not draw (UX-06) and the epoch field's log
noise (X-02). The tests click the buttons and type in the fields, as a user
does (audit CQ-10: a test that called the handler kept UX-03 green)."""

from __future__ import annotations

import logging
import struct

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui

_PAGE_LOAD_TIMEOUT_MS = 30000  # [ms]
_SAVE_TIMEOUT_MS = 30000  # [ms]


def _result(name="demo", n=50):
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    t = np.linspace(0, 3600 * 3, n)
    pos = np.column_stack([np.sin(t / 500), np.cos(t / 500), t * 0.001]) * 7.0e6
    rs = ResultSet(scenario_name=name)
    rs.add(TimeSeries("sat-1.position_N", t, ("x", "y", "z"), pos, units="m"))
    return rs


def _provenance(**changes):
    from spacemissionstudio.engine.results import RunProvenance

    values = dict(spacemissionstudio_version="9.9.9", basilisk_version="2.12.0",
                  run_started_utc="2030-01-01T06:31:02+00:00", integrator="rk4", dynamics_task_rate_s=1.0,
                  scenario_sha256="0123456789abcdef" * 4, scenario_file="leo.json")
    values.update(changes)
    return RunProvenance(**values)


@pytest.fixture
def plots(qtbot):
    from spacemissionstudio.gui.results_widget import ResultsWidget

    widget = ResultsWidget()
    qtbot.addWidget(widget)
    with qtbot.waitExposed(widget):
        widget.show()
    return widget


def _save_to(monkeypatch, path):
    from PySide6.QtWidgets import QFileDialog

    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(path), "")))


def _png_size(data: bytes) -> tuple[int, int]:
    return struct.unpack(">II", data[16:24])


# -- UX-03: Save PNG... ------------------------------------------------------------------------


def test_a_click_on_save_png_saves_the_plot(plots, qtbot, tmp_path, monkeypatch, reported):
    """UX-03: Qt gave the button's ``checked`` to the handler as its format,
    so a click raised AttributeError and saved nothing."""
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(_result())
    path = tmp_path / "plot.png"
    _save_to(monkeypatch, path)
    plots.save_png_button.trigger()
    qtbot.waitUntil(path.exists, timeout=_SAVE_TIMEOUT_MS)
    assert path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    qtbot.waitUntil(lambda: (f"Saved the plot to {path}", "success") in reported, timeout=5000)


def test_a_click_on_save_svg_saves_the_plot(plots, qtbot, tmp_path, monkeypatch):
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(_result())
    path = tmp_path / "plot.svg"
    _save_to(monkeypatch, path)
    plots.save_svg_button.trigger()
    qtbot.waitUntil(path.exists, timeout=_SAVE_TIMEOUT_MS)
    assert "<svg" in path.read_text(encoding="utf-8")


def test_an_uncaught_error_is_said_in_the_window(qtbot, tmp_path, reported):
    """UX-03: an uncaught exception was only logged; the user saw nothing
    happen. Now a toast says so and points to the Log."""
    import sys

    from PySide6.QtWidgets import QMainWindow

    from spacemissionstudio import logging_setup
    from spacemissionstudio.gui import feedback

    logging_setup.configure_logging(log_dir=tmp_path)
    window = QMainWindow()
    qtbot.addWidget(window)
    with qtbot.waitExposed(window):
        window.show()
    window.activateWindow()
    feedback.install_uncaught_report()
    try:
        try:
            raise RuntimeError("a marker error for this test")
        except RuntimeError:
            sys.excepthook(*sys.exc_info())
    finally:
        feedback.uninstall_uncaught_report()
    assert any(kind == "error" and "Something went wrong" in message and "a marker error for this test" in message
               and "Log" in message for message, kind in reported), reported


def test_the_uncaught_report_survives_a_failing_listener(tmp_path):
    """A listener that raises does not hide the error or the others."""
    import sys

    from spacemissionstudio import logging_setup

    logging_setup.configure_logging(log_dir=tmp_path)
    heard = []

    def broken(*_args):
        raise ValueError("listener broken")

    logging_setup.add_uncaught_listener(broken)
    logging_setup.add_uncaught_listener(lambda exc_type, exc, tb: heard.append(str(exc)))
    try:
        try:
            raise RuntimeError("second marker")
        except RuntimeError:
            sys.excepthook(*sys.exc_info())
    finally:
        logging_setup.remove_uncaught_listener(broken)
        logging_setup._uncaught_listeners.clear()
    assert heard == ["second marker"]


# -- HF-08: an epoch with a UTC offset -------------------------------------------------------


def test_the_plot_subtitle_gives_t0_in_utc_for_an_offset_epoch(plots, qtbot):
    """HF-08: "08:30:00+02:00" is 06:30 UTC; the subtitle said 08:30 UTC."""
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(_result(), epoch_utc="2030-01-01T08:30:00+02:00")
    title = plots.figure.layout.title.text
    assert "2030-01-01 06:30:00 UTC" in title
    assert "08:30:00" not in title


def test_a_click_on_an_epoch_axis_plot_of_an_offset_epoch_gives_a_time(plots, qtbot):
    """HF-08 (HF-O3): the naive click time minus the aware epoch raised
    TypeError, so the click gave no time at all."""
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(_result(), epoch_utc="2030-01-01T08:30:00+02:00")
    index = plots.x_axis_combo.findData("epoch")
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.x_axis_combo.setCurrentIndex(index)
    elapsed = plots.plot_x_to_elapsed_s("2030-01-01 07:30:00")
    assert elapsed == pytest.approx(3600.0, abs=0.01)  # [s] one hour after 06:30 UTC


def test_the_epoch_field_converts_an_offset_to_utc_when_left(qtbot):
    """HF-08 (owner's decision: rewrite and show the conversion): the field
    labelled "Epoch (UTC)" kept "+02:00"; on leaving it, it now holds the
    same moment in UTC and says what it was converted from."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    editor.epoch_edit.setText("2030-01-01T08:30:00+02:00")
    editor.epoch_edit.editingFinished.emit()
    assert editor.epoch_edit.text() == "2030-01-01T06:30:00Z"
    assert "+02:00" in editor.epoch_note.text()
    assert "2030-01-01T08:30:00+02:00" in editor.epoch_note.text()
    assert not editor.epoch_note.isHidden()
    assert editor._draft_scenario().epoch_utc == "2030-01-01T06:30:00Z"
    editor.epoch_edit.setText("2030-01-02T00:00:00")  # the next edit: the note has said its piece
    assert editor.epoch_note.isHidden()


@pytest.mark.parametrize("text", ["2030-01-01T08:30:00", "2030-01-01T08:30:00Z", "not a date", ""])
def test_the_epoch_field_leaves_utc_and_unreadable_text_as_typed(qtbot, text):
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    editor.epoch_edit.setText(text)
    editor.epoch_edit.editingFinished.emit()
    assert editor.epoch_edit.text() == text
    assert editor.epoch_note.isHidden()


def test_opening_a_file_with_an_offset_epoch_keeps_it_until_edited(qtbot):
    """Opening a file changes nothing in it: only the user's own edit of the
    field converts it."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    scenario = editor._draft_scenario()
    scenario.epoch_utc = "2030-01-01T08:30:00+02:00"
    editor.from_scenario(scenario)
    assert editor.epoch_edit.text() == "2030-01-01T08:30:00+02:00"


# -- X-02: the epoch field's log noise -------------------------------------------------------


def test_typing_an_epoch_writes_no_traceback_per_keystroke(qtbot, caplog):
    """X-02: each keystroke of a half-typed epoch logged a DEBUG traceback
    ("check data coverage could not run")."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    caplog.set_level(logging.DEBUG)
    caplog.clear()
    for end in range(1, len("2030-01-01T00:00:00") + 1):
        editor.epoch_edit.setText("2030-01-01T00:00:00"[:end])
        editor.revalidate()
    tracebacks = [record for record in caplog.records if record.exc_info]
    assert not tracebacks, [record.getMessage() for record in tracebacks]


# -- UX-16: event notes --------------------------------------------------------------------------


def _many_eclipses(plots, monkeypatch, count=452):
    from spacemissionstudio.engine import events as event_model
    from spacemissionstudio.gui import results_widget

    eclipses = [event_model.Event(event_model.ECLIPSE, "sat-1", float(i), float(i) + 0.5, "Eclipse") for i in range(count)]
    monkeypatch.setattr(results_widget.ResultsWidget, "_events", lambda self: eclipses)


def test_an_event_note_shows_once_for_several_plots(plots, qtbot, monkeypatch):
    """UX-16: two plots of one spacecraft gave the same note twice."""
    from spacemissionstudio.engine.results import TimeSeries

    _many_eclipses(plots, monkeypatch)
    result = _result()
    t = result.series["sat-1.position_N"].time_s
    result.add(TimeSeries("sat-1.altitude", t, ("altitude",), np.full((len(t), 1), 5.0e5), units="m"))
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(result)
    plots.catalog.toggled.emit("sat-1.altitude", True)  # its tick in the catalog
    qtbot.waitUntil(lambda: len(plots.shown_plots()) == 2, timeout=5000)
    notes = plots.events_note.notes
    assert len(notes) == 1 and "Eclipses of sat-1: 452" in notes[0], notes


def test_event_notes_go_with_the_result(plots, qtbot, monkeypatch):
    """UX-16: after New the note of the last run stayed above an empty grid."""
    _many_eclipses(plots, monkeypatch)
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(_result())
    assert plots.events_note.notes
    plots.set_result(None)
    assert plots.events_note.notes == []
    assert plots.events_note.isHidden()


# -- HF-11: a visible provenance footer on exported plots ---------------------------------------


def test_the_footer_names_the_run_its_scenario_and_versions():
    from spacemissionstudio import output_provenance

    record = _provenance().to_dict()
    lines = output_provenance.footer_lines(record, scenario_name="LEO demo", run_name="Run 4")
    text = " ".join(lines)
    for part in ("LEO demo", "leo.json", "Run 4", "2030-01-01 06:31 UTC", "SpaceMissionStudio 9.9.9",
                 "Basilisk 2.12.0", "scenario 01234567"):
        assert part in text, (part, lines)
    assert "0123456789abcdef0123" not in text  # the first 8 characters of the hash only


def test_the_footer_leaves_out_what_the_record_does_not_hold():
    from spacemissionstudio import output_provenance

    record = _provenance(scenario_file="", scenario_sha256="").to_dict()
    text = " ".join(output_provenance.footer_lines(record, scenario_name="demo"))
    assert "()" not in text and "Run " not in text.replace("Run 2030", "") and "scenario " not in text


def test_a_saved_png_has_a_visible_footer_by_default(plots, qtbot, tmp_path, monkeypatch):
    """HF-11 (owner's decision: on by default, with a setting): the image
    itself names its run, so a pasted copy still can be traced. The image
    is the plot with a footer band under it."""
    from spacemissionstudio.gui import export_settings

    result = _result("LEO demo")
    result.provenance = _provenance()
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(result)
    assert export_settings.plot_footer() is True
    with_footer = tmp_path / "with.png"
    _save_to(monkeypatch, with_footer)
    plots.save_png_button.trigger()
    qtbot.waitUntil(with_footer.exists, timeout=_SAVE_TIMEOUT_MS)
    qtbot.waitUntil(lambda: plots._png_poll_state is None, timeout=5000)

    export_settings.set_plot_footer(False)
    without = tmp_path / "without.png"
    _save_to(monkeypatch, without)
    plots.save_png_button.trigger()
    qtbot.waitUntil(without.exists, timeout=_SAVE_TIMEOUT_MS)

    (w1, h1), (w2, h2) = _png_size(with_footer.read_bytes()), _png_size(without.read_bytes())
    assert w1 == w2
    assert h1 > h2  # the footer band
    from spacemissionstudio import output_provenance

    assert output_provenance.png_provenance(with_footer.read_bytes())["scenario_file"] == "leo.json"


def test_a_saved_svg_carries_the_footer_as_text(plots, qtbot, tmp_path, monkeypatch):
    result = _result("LEO demo")
    result.provenance = _provenance()
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(result)
    path = tmp_path / "plot.svg"
    _save_to(monkeypatch, path)
    plots.save_svg_button.trigger()
    qtbot.waitUntil(path.exists, timeout=_SAVE_TIMEOUT_MS)
    svg = path.read_text(encoding="utf-8")
    body = svg.split("</metadata>", 1)[-1]  # the drawing, not the hidden record
    assert "LEO demo" in body and "scenario 01234567" in body


def test_export_all_puts_the_footer_on_every_image(plots, qtbot, tmp_path):
    result = _result("LEO demo")
    result.provenance = _provenance()
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(result)
    plots.export_all(tmp_path, "svg")
    qtbot.waitUntil((tmp_path / "provenance.json").exists, timeout=_SAVE_TIMEOUT_MS)
    images = sorted(tmp_path.glob("*.svg"))
    assert images
    for image in images:
        assert "scenario 01234567" in image.read_text(encoding="utf-8").split("</metadata>", 1)[-1]


@pytest.mark.web_plots
def test_the_shown_plot_is_unchanged_by_a_footer_export(plots, qtbot, tmp_path, monkeypatch):
    """The footer goes on the exported copy, not on the plot on screen."""
    result = _result("LEO demo")
    result.provenance = _provenance()
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(result)
    path = tmp_path / "plot.png"
    _save_to(monkeypatch, path)
    plots.save_png_button.trigger()
    qtbot.waitUntil(path.exists, timeout=_SAVE_TIMEOUT_MS)
    shown = []
    plots.web_view.page().runJavaScript(
        "JSON.stringify((document.getElementById('grid').children[0].layout.annotations || [])"
        ".map(function(a) { return a.text; }))", shown.append)
    qtbot.waitUntil(lambda: bool(shown), timeout=5000)
    assert "scenario 01234567" not in shown[0]


def test_the_settings_page_turns_the_footer_off(qtbot):
    from spacemissionstudio.gui import export_settings
    from spacemissionstudio.gui.main_window import MainWindow

    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    page = window.settings_page
    assert page.plot_footer.isChecked()
    page.plot_footer.setChecked(False)
    assert export_settings.plot_footer() is False
    page.plot_footer.setChecked(True)
    assert export_settings.plot_footer() is True


# -- UX-06: plots that do not draw ------------------------------------------------------------


def _flat_image(width=400, height=300):
    from PySide6.QtGui import QColor, QImage

    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor(255, 255, 255))
    return image


@pytest.mark.web_plots
def test_a_plot_area_of_one_colour_says_the_plots_did_not_draw(plots, qtbot, monkeypatch):
    """UX-06: with no usable GPU compositor (Xvfb and llvmpipe in the audit)
    every plot area stayed white with no message. The view is grabbed after
    the draw; one flat colour, checked again later, gives a warning that
    names the setting."""
    from spacemissionstudio.gui import results_widget

    monkeypatch.setattr(results_widget, "_DRAW_CHECK_DELAYS_MS", (10, 10, 10))  # [ms]
    monkeypatch.setattr(plots.web_view, "grab", lambda *a: _FlatPixmap())
    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(_result())
    qtbot.waitUntil(lambda: not plots.draw_note.isHidden(), timeout=5000)
    assert "Draw plots without GPU compositing" in plots.draw_note.notes[0]
    plots.set_result(None)
    assert plots.draw_note.isHidden()


class _FlatPixmap:
    def toImage(self):  # noqa: N802 -- QPixmap's name
        return _flat_image()


@pytest.mark.web_plots
def test_a_drawn_plot_gives_no_draw_warning(plots, qtbot, monkeypatch):
    """The real view, grabbed after a real draw, is not taken for blank (on
    each CI platform: a false warning would send users to a setting they do
    not need)."""
    from spacemissionstudio.gui import results_widget

    with qtbot.waitSignal(plots.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        plots.set_result(_result())
    checks = []
    real = results_widget._looks_blank
    monkeypatch.setattr(results_widget, "_looks_blank", lambda image: checks.append(real(image)) or checks[-1])
    plots._start_draw_checks(True)
    qtbot.waitUntil(lambda: bool(checks) and (not checks[-1] or not plots._draw_checks_left), timeout=15000)
    assert checks[-1] is False, "the drawn plot was taken for blank"
    assert plots.draw_note.isHidden()


def test_the_software_plots_setting_adds_the_compositing_flag(monkeypatch):
    import os

    from spacemissionstudio.gui import webengine_setup

    monkeypatch.delenv("QTWEBENGINE_CHROMIUM_FLAGS", raising=False)
    monkeypatch.delenv(webengine_setup.SOFTWARE_PLOTS_ENV, raising=False)
    webengine_setup.configure()
    assert webengine_setup.SOFTWARE_COMPOSITING_FLAG not in os.environ["QTWEBENGINE_CHROMIUM_FLAGS"].split()
    webengine_setup.set_software_plots(True)
    monkeypatch.delenv("QTWEBENGINE_CHROMIUM_FLAGS")
    webengine_setup.configure()
    assert webengine_setup.SOFTWARE_COMPOSITING_FLAG in os.environ["QTWEBENGINE_CHROMIUM_FLAGS"].split()
    webengine_setup.set_software_plots(False)
    monkeypatch.setenv(webengine_setup.SOFTWARE_PLOTS_ENV, "1")
    monkeypatch.delenv("QTWEBENGINE_CHROMIUM_FLAGS")
    webengine_setup.configure()
    assert webengine_setup.SOFTWARE_COMPOSITING_FLAG in os.environ["QTWEBENGINE_CHROMIUM_FLAGS"].split()


def test_the_settings_page_sets_software_plots_for_the_next_start(qtbot):
    from spacemissionstudio.gui import webengine_setup
    from spacemissionstudio.gui.main_window import MainWindow

    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    page = window.settings_page
    assert not page.software_plots.isChecked()
    page.software_plots.setChecked(True)
    assert webengine_setup.software_plots() is True
    assert page.software_plots_note.text() == "Applies at the next start."
