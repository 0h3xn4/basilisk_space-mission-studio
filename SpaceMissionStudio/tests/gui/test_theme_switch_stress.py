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

"""No widget is deleted while Qt restyles the whole application (SRelD
K-44, decision K44-13).

A theme switch sets the application's style sheet. Qt then walks a copy
of the list of all widgets that it made before it started
(``QApplication::setStyle``) and polishes each one. A widget deleted
during that walk stays in the copy, and Qt reads it later: an access
violation in ``QPalette::operator=`` under ``QStyleSheetStyle::polish``
on Windows CI (PR #474, job 153691360173,
``test_pipeline_view.py::test_graph_colours_are_theme_tokens_and_follow_a_theme_change``),
and a segmentation fault in ``QWidget::style()`` on Linux when a script
deletes a widget at that point. Python code runs during the walk (the
app's style, event filters), and Python can delete a widget there: the
cyclic garbage collector frees a dropped widget at any allocation, and a
Python-owned widget goes with its last reference.

``theme.set_app_style_sheet`` keeps every widget alive until the walk is
over. Here a widget's content is replaced on every style change during
the switch, the old content dropped two ways (a reference cycle, and a
top-level window whose last reference goes), with the automatic garbage
collector on, in a child process with the main window, so a crash fails
this test and not the test worker. Before the fix the child saw widgets
destroyed during the restyle (and crashed when one was read later)."""

import os
import sys

import marker_child
import pytest

pytestmark = pytest.mark.requires_gui

SWITCHES = 12  # theme switches in the child (light and dark in turn)

_CHILD = """
import faulthandler
import gc
import os
import sys

faulthandler.dump_traceback_later(120, repeat=True)  # [s] where a slow or hung child is, in its stderr

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QLineEdit, QVBoxLayout, QWidget
from shiboken6 import isValid

from spacemissionstudio.gui.main_window import MainWindow
from spacemissionstudio.gui.theme import apply_theme

SWITCHES = int(sys.argv[1])

app = QApplication([])
gc.enable()  # the automatic collection on, as for a script or a test without a window
apply_theme(app, "light")
window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
window.show()

restyling = [0]
destroyed_in_restyle = []
set_sheet = app.setStyleSheet


def watched(sheet):
    # Qt's own restyle of every widget: no widget may go while it runs.
    restyling[0] += 1
    try:
        set_sheet(sheet)
    finally:
        restyling[0] -= 1


app.setStyleSheet = watched  # apply_theme calls it through the application object


def watch(widget, name):
    widget.destroyed.connect(lambda *_args, name=name: destroyed_in_restyle.append(name) if restyling[0] else None)


class Replacer(QObject):
    # On each style change of its holder, puts new content in the holder,
    # as Python code that rebuilds a view when Qt restyles it would. The old
    # content is dropped: a widget in a reference cycle (only the cyclic
    # collector frees it) and a top-level window whose last reference goes.

    def __init__(self, holder):
        super().__init__(holder)
        self.holder, self.content, self.window, self.made = holder, None, None, 0

    def eventFilter(self, _watched, event):
        if event.type() == QEvent.Type.StyleChange and restyling[0]:
            self.replace()
        return False

    def replace(self):
        old = self.content
        self.made += 1
        content = QWidget(self.holder)
        layout = QVBoxLayout(content)
        for child in (QComboBox(), QLabel("label"), QLineEdit("text")):
            layout.addWidget(child)
            watch(child, f"{type(child).__name__} {self.made}")
        self.holder.layout().addWidget(content)
        content.show()
        watch(content, f"content {self.made}")
        self.content = content
        top = QLabel(f"window {self.made}")
        top.show()
        watch(top, f"window {self.made}")
        self.window = top  # the window before loses its last reference
        if old is not None:
            old.setParent(None)  # Python owns it now
            old.cycle = old  # a reference cycle: freed by the collector only
        # Python code that allocates, as any does: the collector runs.
        for _ in range(3000):
            junk = [object() for _ in range(5)]
            junk.append(junk)


holder = QWidget()
QVBoxLayout(holder)
replacer = Replacer(holder)
holder.installEventFilter(replacer)
replacer.replace()
holder.show()

for switch in range(SWITCHES):
    apply_theme(app, "dark" if switch % 2 == 0 else "light")
    replacer.replace()  # more content to drop in the next switch
assert replacer.made > SWITCHES, replacer.made  # the filter replaced content during the switches
assert destroyed_in_restyle == [], destroyed_in_restyle
assert isValid(window)
print("switched", flush=True)
""" + marker_child.WAIT_TO_BE_STOPPED


def test_widgets_dropped_during_theme_switches_are_not_deleted_during_the_restyle(tmp_path):
    """Theme switches while Python code drops widgets in the middle of
    the restyle: no widget is destroyed during a restyle, and the child
    does not crash. The test stops the child after its marker
    (marker_child, F12-21)."""
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", HOME=str(tmp_path), USERPROFILE=str(tmp_path))
    child = marker_child.run_until_marker(
        [sys.executable, "-X", "faulthandler", "-c", _CHILD, str(SWITCHES)], "switched",
        timeout=300, cwd=tmp_path, env=env)  # [s]
    assert child.marker_seen, child.describe()


def test_a_widget_given_to_delete_later_is_gone_after_a_theme_switch(qapp, restored_theme):
    """With no event loop running (start-up, scripts, tests), a widget
    handed to ``deleteLater`` before a theme switch is deleted before Qt
    restyles: the restyle never meets it."""
    from PySide6.QtWidgets import QLabel
    from shiboken6 import isValid

    from spacemissionstudio.gui import theme

    label = QLabel("replaced")
    label.show()
    label.deleteLater()
    theme.apply_theme(qapp, "dark")
    assert not isValid(label)


def test_the_garbage_collector_is_as_before_after_a_theme_switch(qapp, restored_theme):
    """The restyle holds the automatic garbage collection and gives it
    back as it was: off stays off, on stays on."""
    import gc

    from spacemissionstudio.gui import theme

    was = gc.isenabled()
    try:
        for enabled in (False, True):
            (gc.enable if enabled else gc.disable)()
            theme.apply_theme(qapp, "dark" if enabled else "light")
            assert gc.isenabled() is enabled
    finally:
        (gc.enable if was else gc.disable)()
