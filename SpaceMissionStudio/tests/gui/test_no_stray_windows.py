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

"""No widget shows as a window of its own while the window is built.

A widget made visible before it has a parent (``label.setVisible(True)``
before ``layout.addWidget(label)``) is a top-level window for that
moment: it is shown, then hidden again when the layout takes it. A shown
window takes the activation, and with it the focus of the field the user
types in. On the offscreen platform this failed
``test_typing_errors.py`` now and then (the spacecraft form's later
sections are built while the Name field has the focus); on Windows a new
top-level window is activated too. Each widget is now placed first and
made visible after (decision STRAY-1).

The test builds the whole window as a user meets it: start-up, a template
opened, every area shown and every section of the spacecraft form built.
"""

import traceback

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATE = "23_starter_complete_small_satellite.json"


class _StrayWindows:
    """Records each widget the app shows with no parent that is not a
    window by design (a dialog, a main window, a menu, a pop-up or a
    tooltip), with the app's line that showed it. It watches the Python
    calls that show a widget: an application-wide event filter in Python
    crashed PySide while the web views were made."""

    def __init__(self, monkeypatch) -> None:
        from PySide6.QtWidgets import QWidget

        self.found: list[str] = []
        for name, shows in (("setVisible", bool), ("setHidden", lambda hidden: not hidden), ("show", None)):
            original = getattr(QWidget, name)

            def watched(widget, *args, _original=original, _shows=shows):
                if _shows is None or _shows(args[0]):
                    self.check(widget)
                return _original(widget, *args)

            monkeypatch.setattr(QWidget, name, watched)

    def check(self, widget) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QDialog, QMainWindow, QMenu

        if widget.parent() is not None or widget.isVisible():
            return
        if isinstance(widget, (QDialog, QMainWindow, QMenu)):
            return
        if widget.windowType() in (Qt.WindowType.Popup, Qt.WindowType.ToolTip, Qt.WindowType.SplashScreen):
            return
        lines = [line.strip().splitlines()[0].split("SpaceMissionStudio/")[-1] for line in traceback.format_stack()[:-2]
                 if "spacemissionstudio" in line and "tests" not in line.split(",")[0]]
        self.found.append(f"{type(widget).__name__} shown by {lines[-1] if lines else 'Qt'}")


def test_no_widget_shows_as_a_window_of_its_own_while_the_window_is_built(qtbot, monkeypatch):
    """STRAY-1: from start-up to every section of the spacecraft form, no
    widget is shown before it has a parent."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    strays = _StrayWindows(monkeypatch)
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.resize(1280, 720)  # [px]
    window.show()
    qtbot.waitExposed(window)
    window.finish_building()
    assert window.open_path(TEMPLATES_DIR / _TEMPLATE)
    for area_id in list(window.shell.areas):
        if area_id != "help":  # Help opens the manual, not an area
            window.shell.show_area(area_id)
            qtbot.wait(50)
    editor = window.scenario_editor
    window.show_view(editor)
    for node in editor._spacecraft_nodes:
        editor.page_tree.tree.setCurrentItem(next(item for path, item in editor.page_tree.paths()
                                                  if path.endswith(" > Orbit")))
        qtbot.waitUntil(lambda node=node: node.form is not None, timeout=5000)
        node.form.build_sections()
        qtbot.waitUntil(lambda node=node: not node.form._pending_sections, timeout=10_000)
    qtbot.wait(200)  # what the builds queued
    assert not strays.found, "\n".join(dict.fromkeys(strays.found))
