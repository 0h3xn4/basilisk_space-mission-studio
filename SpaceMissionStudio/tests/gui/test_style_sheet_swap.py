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

"""An application style sheet is never set straight over another (SRelD
K-44, audit 2026-12 CQ-01, decision K44-12).

Qt re-polishes every object in its style-rule cache when one sheet
replaces another (``QStyleSheetStyle::repolish``). After a theme switch
that cache can still hold widgets the switch replaced and deleted, and Qt
reads them: a segmentation fault in ``restored_theme``'s teardown on Linux
CI (job 150607585347, PR #435's job 150706853104) and an access violation
on Windows (job 150002098969). ``theme.set_app_style_sheet`` clears the
sheet first. The steps run in a child process, so a crash fails this test
and not the test worker. With ``app.setStyleSheet(before)`` in place of
the helper, the child crashes (SIGSEGV, every time, Linux, 2026-12-12)."""

import os
import sys

import marker_child
import pytest

pytestmark = pytest.mark.requires_gui

_CHILD = """
import faulthandler
import os
import sys

faulthandler.dump_traceback_later(60, repeat=True)  # [s] where a slow or hung child is, in its stderr

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

from spacemissionstudio.gui.main_window import MainWindow
from spacemissionstudio.gui.theme import apply_theme, set_app_style_sheet

app = QApplication([])
apply_theme(app, "light")
before = app.styleSheet()  # a sheet is set, as an earlier test or the app leaves it
window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
apply_theme(app, "dark")  # the switch replaces some widgets and gives them to deleteLater
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)  # deleted now
set_app_style_sheet(app, before)
assert app.styleSheet() == before
print("restyled", flush=True)
# The restyle is what this checks, so the test stops this process now
# (marker_child, F12-21). At interpreter exit on Windows, Qt WebEngine's
# teardown crashed at times after the line above, and so did this child's
# own TerminateProcess call (F12-13, 2026-12-16).
""" + marker_child.WAIT_TO_BE_STOPPED


def test_a_sheet_put_back_after_a_theme_switch_does_not_crash(tmp_path):
    """Putting the earlier sheet back after a theme switch that deleted
    widgets finishes without a crash. The test then stops the child, so
    Qt WebEngine's exit teardown, which is not what this checks, never
    runs (F12-13, F12-21)."""
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", HOME=str(tmp_path), USERPROFILE=str(tmp_path))
    child = marker_child.run_until_marker([sys.executable, "-X", "faulthandler", "-c", _CHILD], "restyled",
                                          timeout=300, cwd=tmp_path, env=env)  # [s]
    assert child.marker_seen, child.describe()


def test_set_app_style_sheet_sets_the_sheet(qapp, restored_theme):
    """The helper only changes how the sheet is set: the sheet is the one given."""
    from spacemissionstudio.gui.theme import set_app_style_sheet

    set_app_style_sheet(qapp, "QLabel { margin: 0px; }")
    assert qapp.styleSheet() == "QLabel { margin: 0px; }"
    set_app_style_sheet(qapp, "QLabel { margin: 1px; }")
    assert qapp.styleSheet() == "QLabel { margin: 1px; }"
