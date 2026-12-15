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
import subprocess
import sys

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
# The restyle is what this checks. At interpreter exit on Windows, Qt
# WebEngine's teardown (DLL detach) crashed at times on the CrBrowserMain
# thread after the line above (access violation, no Python frame; SIL stress
# job 151391700981, 2026-12-14). TerminateProcess skips that teardown, as
# os._exit does on Linux (F10 did the same for the release GUI smoke test).
if sys.platform == "win32":
    import ctypes
    kernel32 = ctypes.windll.kernel32
    kernel32.TerminateProcess(kernel32.GetCurrentProcess(), 0)
os._exit(0)
"""


def test_a_sheet_put_back_after_a_theme_switch_does_not_crash(tmp_path):
    """Putting the earlier sheet back after a theme switch that deleted
    widgets finishes without a crash; the child then ends without Qt
    WebEngine's exit teardown, which is not what this checks (F12-13)."""
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", HOME=str(tmp_path), USERPROFILE=str(tmp_path))
    try:
        child = subprocess.run([sys.executable, "-X", "faulthandler", "-c", _CHILD], cwd=tmp_path, env=env,
                               capture_output=True, text=True, timeout=300)  # [s]
    except subprocess.TimeoutExpired as hung:  # once, on a loaded Windows runner at 300 s (2026-12-14)
        output = [text.decode("utf-8", "replace") if isinstance(text, bytes) else text or ""
                  for text in (hung.stdout, hung.stderr)]
        raise AssertionError(f"the child ran longer than {hung.timeout:g} s; it printed {output[0]!r}; "
                             f"its stacks (every 60 s):\n{output[1][-6000:]}") from None
    assert "restyled" in child.stdout, child.stderr[-4000:]
    assert child.returncode == 0, child.stderr[-4000:]


def test_set_app_style_sheet_sets_the_sheet(qapp, restored_theme):
    """The helper only changes how the sheet is set: the sheet is the one given."""
    from spacemissionstudio.gui.theme import set_app_style_sheet

    set_app_style_sheet(qapp, "QLabel { margin: 0px; }")
    assert qapp.styleSheet() == "QLabel { margin: 0px; }"
    set_app_style_sheet(qapp, "QLabel { margin: 1px; }")
    assert qapp.styleSheet() == "QLabel { margin: 1px; }"
