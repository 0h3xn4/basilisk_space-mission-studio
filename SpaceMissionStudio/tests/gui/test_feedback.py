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
"""Tests for gui.feedback -- the toast/inline-validation UX primitives."""

import pytest

pytestmark = pytest.mark.requires_gui


@pytest.fixture
def window(qtbot):
    from PySide6.QtWidgets import QWidget

    w = QWidget()
    w.resize(600, 400)
    qtbot.addWidget(w)
    w.show()
    return w


def test_show_toast_creates_a_visible_labeled_widget(window):
    """A toast is shown on the window with its text."""
    from spacemissionstudio.gui.feedback import show_toast

    toast = show_toast(window, "Saved scenario.json")

    assert toast.isVisible()
    assert toast.text() == "Saved scenario.json"
    assert toast.parent() is window


def test_show_toast_positions_within_the_window_bottom_right(app_look, window):
    """A toast sits inside the window, at its bottom right."""
    from spacemissionstudio.gui.feedback import show_toast

    toast = show_toast(window, "Saved")

    assert toast.geometry().right() <= window.width()
    assert toast.geometry().bottom() <= window.height()
    # Anchored toward the bottom-right, not floating at the origin.
    assert toast.geometry().left() > window.width() / 2
    assert toast.geometry().top() > window.height() / 2


def test_show_toast_auto_dismisses_after_duration(window, qtbot):
    """A toast hides after its duration."""
    from spacemissionstudio.gui.feedback import show_toast

    toast = show_toast(window, "Saved", duration_ms=50)
    assert toast.isVisible()

    qtbot.wait(200)

    assert not toast.isVisible()


def test_a_toast_fades_out_before_it_is_dismissed_whatever_order_its_timers_fire(window, monkeypatch):
    """A toast's timers of 2 s or more are coarse (Qt's singleShot, 5 %): a
    3 s toast's fade-out at 2850 ms and its dismissal at 3000 ms can fire
    either way round. Fired latest-deadline first, as a coarse timer may,
    the fade-out still comes before the toast hides (CI failed when the
    dismissal came first and the fade-out was skipped)."""
    from spacemissionstudio.gui import feedback

    pending = []

    class _Timers:
        @staticmethod
        def singleShot(ms, callback):  # noqa: N802 -- Qt API name
            pending.append((ms, callback))

    monkeypatch.setattr(feedback, "QTimer", _Timers)
    monkeypatch.setattr(feedback, "reduce_motion", lambda: False)
    toast = feedback.show_toast(window, "Saved", duration_ms=3000)
    fade_in = toast.graphicsEffect()
    effect_when_hidden = []
    toast.hide = lambda: (effect_when_hidden.append(toast.graphicsEffect()), type(toast).hide(toast))
    while pending:
        pending.sort(key=lambda timer: timer[0])
        pending.pop()[1]()  # the latest deadline first
    assert len(effect_when_hidden) == 1
    assert effect_when_hidden[0] is not None and effect_when_hidden[0] is not fade_in  # the fade-out's


def test_multiple_toasts_stack_without_overlapping(app_look, window):
    """Two toasts stack without overlapping."""
    from spacemissionstudio.gui.feedback import show_toast

    first = show_toast(window, "First", duration_ms=10_000)
    second = show_toast(window, "Second", duration_ms=10_000)

    assert first.geometry().bottom() < second.geometry().top() or \
        second.geometry().bottom() < first.geometry().top()


def test_toast_kind_selects_a_different_color(window):
    """A success toast and an error toast look different."""
    from spacemissionstudio.gui.feedback import show_toast

    success = show_toast(window, "ok", kind="success", duration_ms=10_000)
    error = show_toast(window, "bad", kind="error", duration_ms=10_000)

    # The look comes from the application style sheet's QLabel[role="toast"][tone=...] rules.
    assert success.property("tone") != error.property("tone")
    assert success.property("role") == error.property("role") == "toast"


def test_mark_invalid_sets_error_state_and_tooltip(qapp):
    """Marking a field invalid sets its error state and shows the message as
    its tooltip."""
    from PySide6.QtWidgets import QLineEdit

    from spacemissionstudio.gui.feedback import mark_invalid

    field = QLineEdit()
    mark_invalid(field, "must not be empty")

    assert field.property("state") == "error"
    assert field.toolTip() == "must not be empty"


def test_clear_invalid_undoes_mark_invalid(qapp):
    """Clearing an invalid field removes the error state and the message."""
    from PySide6.QtWidgets import QLineEdit

    from spacemissionstudio.gui.feedback import clear_invalid, mark_invalid

    field = QLineEdit()
    mark_invalid(field, "bad value")
    clear_invalid(field)

    assert field.property("state") != "error"
    assert field.toolTip() == ""


def test_clear_invalid_on_an_unmarked_field_is_a_no_op(qapp):
    """Clearing a field that was not marked changes nothing."""
    from PySide6.QtWidgets import QLineEdit

    from spacemissionstudio.gui.feedback import clear_invalid

    field = QLineEdit()
    clear_invalid(field)  # must not raise

    assert field.property("state") != "error"


def test_clear_invalid_restores_a_pre_existing_tooltip(qapp):
    """Real audit finding: mark_invalid()/clear_invalid() used to
    unconditionally overwrite/blank the widget's tooltip rather than
    saving/restoring whatever was there before -- a field with its own
    static tooltip (e.g. a units hint) would permanently lose it the
    first time validation ever flagged that field.
    """
    from PySide6.QtWidgets import QLineEdit

    from spacemissionstudio.gui.feedback import clear_invalid, mark_invalid

    field = QLineEdit()
    field.setToolTip("units: km")
    mark_invalid(field, "must not be empty")
    assert field.toolTip() == "must not be empty"

    clear_invalid(field)

    assert field.toolTip() == "units: km"


def test_repeated_mark_invalid_does_not_save_its_own_error_message_as_the_tooltip(qapp):
    """Marking a field twice and clearing it restores its own tooltip, not the
    first error."""
    from PySide6.QtWidgets import QLineEdit

    from spacemissionstudio.gui.feedback import clear_invalid, mark_invalid

    field = QLineEdit()
    field.setToolTip("units: km")
    mark_invalid(field, "first error")
    mark_invalid(field, "second error")
    assert field.toolTip() == "second error"

    clear_invalid(field)

    assert field.toolTip() == "units: km"


# -- an error or a warning stays and leaves a trace (audit 2026-12 VC-05) -------------------

@pytest.fixture
def main_window(qtbot):
    from PySide6.QtWidgets import QMainWindow, QWidget

    w = QMainWindow()
    w.setCentralWidget(QWidget())
    w.resize(800, 500)  # [px]
    qtbot.addWidget(w)
    w.show()
    return w


def test_a_failed_calculation_report_leaves_its_error_in_the_log_and_the_status_bar(main_window, qtbot, caplog,
                                                                                    monkeypatch, tmp_path):
    """VC-05: Exports' calculation report failed. The toast said so for
    2.6 s, and then nothing in the app did: now its text is in the Log and
    in the status bar, where it stays."""
    import logging

    from test_plot_workspace import _result

    from spacemissionstudio.engine import trace_report
    from spacemissionstudio.gui.exports_page import ExportsPage

    def refused(*args, **kwargs):
        raise PermissionError("Permission denied: /reports")

    monkeypatch.setattr(trace_report, "write", refused)
    page = ExportsPage()
    main_window.setCentralWidget(page)
    page.set_run(_result(), "Run 1")
    with caplog.at_level(logging.WARNING, logger="spacemissionstudio.gui"):
        assert page.write_report(tmp_path)
        qtbot.waitUntil(page.report_button.isEnabled, timeout=30000)
    assert any("Calculation report not written: Permission denied" in record.getMessage()
               for record in caplog.records if record.levelno == logging.ERROR)
    assert "Calculation report not written" in main_window.statusBar().currentMessage()


@pytest.mark.parametrize("kind", ["error", "warning"])
def test_an_error_or_warning_toast_stays_at_least_ten_seconds(main_window, monkeypatch, kind):
    """VC-05: an error or a warning stays at least ATTENTION_TOAST_MS
    (10 s), whatever duration the caller asked for; a success keeps its own."""
    from spacemissionstudio.gui import feedback

    pending = []

    class _Timers:
        @staticmethod
        def singleShot(ms, callback):  # noqa: N802 -- Qt API name
            pending.append(ms)

    monkeypatch.setattr(feedback, "QTimer", _Timers)
    feedback.show_toast(main_window, "Export failed", kind=kind)  # the default duration: 2.6 s
    assert max(pending) >= feedback.ATTENTION_TOAST_MS - feedback.TOAST_FADE_MS
    pending.clear()
    feedback.show_toast(main_window, "Saved")
    assert max(pending) < feedback.ATTENTION_TOAST_MS - feedback.TOAST_FADE_MS


def test_an_error_toast_waits_while_the_mouse_is_over_it(main_window, qtbot, monkeypatch):
    """VC-05: an error toast that is due to go stays while the mouse is
    over it, and goes once the mouse has left."""
    from PySide6.QtCore import QPoint

    from spacemissionstudio.gui import feedback

    monkeypatch.setattr(feedback, "ATTENTION_TOAST_MS", 100)  # [ms]
    monkeypatch.setattr(feedback, "_HOVER_CHECK_MS", 50)  # [ms]
    monkeypatch.setattr(feedback, "reduce_motion", lambda: True)
    toast = feedback.show_toast(main_window, "Export failed", kind="error", duration_ms=100)
    over = [True]

    class _Cursor:
        @staticmethod
        def pos():  # over the toast wherever it moved to, or far from it
            return toast.mapToGlobal(toast.rect().center()) if over[0] else QPoint(-1000, -1000)

    monkeypatch.setattr(feedback, "QCursor", _Cursor)
    qtbot.wait(400)
    assert toast.isVisible()
    over[0] = False
    qtbot.waitUntil(lambda: not toast.isVisible(), timeout=2000)


def test_a_reported_error_is_logged_once(main_window, caplog):
    """report() writes the Log and the status bar itself: its toast does
    not write the Log a second time."""
    import logging

    from spacemissionstudio.gui import feedback

    with caplog.at_level(logging.WARNING, logger="spacemissionstudio.gui"):
        feedback.report(main_window, "Could not read a.json", "error")
    assert [record.getMessage() for record in caplog.records].count("Could not read a.json") == 1
