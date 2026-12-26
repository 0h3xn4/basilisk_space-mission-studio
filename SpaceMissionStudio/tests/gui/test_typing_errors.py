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

"""An error the user is still typing shows at the field only (audit 2026-12
VC-06, Burki's decision 2026-12-15).

Selecting a spacecraft's name and pressing Backspace before typing the new
one set off six error signals within a second: a red banner above the form
(it moved the Name field down 34 px while it was typed in), the field's own
message, the Problems panel opening, red badges in the tree, the top bar's
icon and "1 error" in the status bar. Now, while the field with the error
has the focus, only the field shows it. The banner and the counts follow
when the user pauses for about a second or leaves the field; the banner is
under the form, so nothing moves; the Problems panel never opens by
itself.
"""

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATE = "23_starter_complete_small_satellite.json"


@pytest.fixture
def window(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    w.resize(1280, 720)  # [px]
    w.show()
    w.activateWindow()
    qtbot.waitExposed(w)
    assert w.open_path(TEMPLATES_DIR / _TEMPLATE)
    w.problems_dock.hide()
    return w


def _counts_an_error(window) -> bool:
    """The status bar's problem count names an error ("1 error", or "1
    error · 1 warning": template 23's thermal model warns of shaded faces,
    template detail wave 3)."""
    return any(part.endswith(("error", "errors")) for part in window.status_items.problems_button.text().split(" · "))


def _name_field(window, qtbot):
    """The first spacecraft's Name field on its Orbit page, focused."""
    editor = window.scenario_editor
    tree = editor.page_tree
    item = next(item for path, item in tree.paths() if path.endswith(" > Orbit"))
    window.show_view(editor)
    tree.tree.setCurrentItem(item)
    node = editor._spacecraft_nodes[0]
    qtbot.waitUntil(lambda: node.form is not None and node.form.name_edit.isVisible(), timeout=5000)
    field = node.form.name_edit
    # The page's lazy parts come first: on the offscreen platform the hidden windows of its quick widgets
    # take the window's activation as they are made, and with it the focus. Focus the field until it keeps it.
    for _ in range(20):
        window.activateWindow()
        field.setFocus()
        qtbot.wait(300)
        if field.hasFocus():
            break
    assert field.hasFocus()
    return node.form, field


def _y(field, window) -> int:
    return field.mapTo(window, field.rect().topLeft()).y()


def test_a_cleared_name_shows_only_at_the_field_while_typing(window, qtbot, monkeypatch):
    """VC-06: the name cleared, the focus still in the field: after the
    form's debounce only the field shows the error. No banner, no Problems
    panel, no count; the field has not moved."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.feedback import field_error_text

    form, field = _name_field(window, qtbot)
    # As in the pause test below: on the offscreen platform the window loses its activation within about a
    # second of opening a template, and the focus with it (on develop too). Template 23's thermal checks
    # make the form's check slower, so that now happens before the field shows its error: the editor is
    # told the user is still in the field.
    monkeypatch.setattr(window.scenario_editor, "_typing_in", lambda f: f is form)
    top = _y(field, window)
    field.selectAll()
    qtbot.keyClick(field, Qt.Key.Key_Backspace)
    qtbot.waitUntil(lambda: field_error_text(field) != "", timeout=2000)
    assert not form.problem_banner.isVisible()
    assert not window.problems_dock.isVisible()
    assert not _counts_an_error(window)
    assert _y(field, window) == top
    qtbot.keyClicks(field, "sat-a")  # the new name: the error goes, nothing else showed it
    qtbot.waitUntil(lambda: field_error_text(field) == "", timeout=2000)
    assert not form.problem_banner.isVisible() and not window.problems_dock.isVisible()


def test_after_a_pause_the_error_shows_everywhere_but_moves_nothing(window, qtbot, monkeypatch):
    """VC-06: once the user pauses for about a second, the banner and the
    counts show the error; the banner is under the form, so the Name field
    stays where it was, and the Problems panel stays closed."""
    from PySide6.QtCore import Qt

    form, field = _name_field(window, qtbot)
    # The user stays in the field for the whole pause. On the offscreen platform a web view made in the
    # meantime can take the window's activation, and the focus with it, which would show the error at once
    # for another reason (leaving the field): the editor is told the user is still there.
    editor = window.scenario_editor
    monkeypatch.setattr(editor, "_typing_in", lambda f: f is form)
    start = __import__("time").monotonic()
    top = _y(field, window)
    field.selectAll()
    qtbot.keyClick(field, Qt.Key.Key_Backspace)
    qtbot.waitUntil(lambda: form.problem_banner.isVisible(), timeout=4000)
    assert __import__("time").monotonic() - start >= editor.SETTLE_MS / 1000 * 0.9  # after the pause, not before
    assert _counts_an_error(window)
    assert _y(field, window) == top
    banner = form.problem_banner.mapTo(window, form.problem_banner.rect().topLeft()).y()
    assert banner > top  # under the form, not above it
    assert not window.problems_dock.isVisible()


def test_leaving_the_field_shows_the_error_at_once(window, qtbot, monkeypatch):
    """VC-06: the focus leaves the field with the error: the banner and the
    counts show it without waiting for the pause."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.feedback import field_error_text

    form, field = _name_field(window, qtbot)
    editor = window.scenario_editor
    # Only the leaving may show the error: not the end of the pause, which a slow computer can reach first, and
    # not a window activation lost before (see the first test): until then, the user is in the field.
    monkeypatch.setattr(editor, "SETTLE_MS", 60_000)  # [ms]
    with monkeypatch.context() as in_the_field:
        in_the_field.setattr(editor, "_typing_in", lambda f: f is form)
        field.selectAll()
        qtbot.keyClick(field, Qt.Key.Key_Backspace)
        qtbot.waitUntil(lambda: field_error_text(field) != "", timeout=2000)
        assert not form.problem_banner.isVisible()
        window.activateWindow()
        field.setFocus()
        qtbot.waitUntil(field.hasFocus, timeout=2000)
    editor.page_tree.tree.setFocus()
    qtbot.waitUntil(lambda: form.problem_banner.isVisible(), timeout=500)
    assert _counts_an_error(window)


def test_a_save_or_run_shows_an_error_held_while_typing(window, qtbot):
    """VC-06: a run asked for while the error is held still sees it: the
    editor's flush shows it, and the scenario is not valid."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.feedback import field_error_text

    form, field = _name_field(window, qtbot)
    field.selectAll()
    qtbot.keyClick(field, Qt.Key.Key_Backspace)
    qtbot.waitUntil(lambda: field_error_text(field) != "", timeout=2000)
    window.scenario_editor.flush_forms()
    assert form.problem_banner.isVisible()
    assert any(severity == "error" for severity, _text in window.scenario_editor.problems)


def test_the_checks_wait_for_a_pause_in_typing_the_scenario_s_name(qtbot, monkeypatch):
    """RESP-8: letters typed in the General page's name are kept at once;
    the checks and the views that show the scenario follow once, when the
    user pauses or saves. They ran at each letter, which held the window
    for half of the time."""
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.on_new()
    window.show()
    editor, field = window.scenario_editor, window.scenario_editor.name_edit
    window.show_view(editor)
    editor.page_tree.show_page(editor.scenario_page)
    window.activateWindow()
    field.setFocus()
    qtbot.waitUntil(field.hasFocus, timeout=5_000)
    checks, views = [], []
    editor.problems_changed.connect(lambda _rows: checks.append(field.text()))
    monkeypatch.setattr(window.lifetime_widget, "set_scenario", lambda _scenario: views.append(field.text()))
    monkeypatch.setattr(editor, "TYPING_PAUSE_MS", 60_000)  # the pause comes when the test says so
    field.selectAll()
    QTest.keyClicks(field, "Moon")
    assert editor.draft_scenario().name == "Moon" and window._dirty
    assert checks == [] and views == []
    editor.flush_forms()  # as a save or a run
    assert checks == ["Moon"] and views == ["Moon"]
    assert not editor._typing_timer.isActive()

    monkeypatch.setattr(editor, "TYPING_PAUSE_MS", 10)
    QTest.keyClicks(field, "s")
    qtbot.waitUntil(lambda: views[-1] == "Moons", timeout=5_000)
    field.clearFocus()
    field.setText("Mars")  # set by the app: at once
    assert views[-1] == checks[-1] == "Mars"
