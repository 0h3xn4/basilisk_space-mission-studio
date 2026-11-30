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

"""A GUI test that opens a modal dialog fails, naming it, instead of
hanging the suite (``tests/gui/conftest.py``, ``_no_blocking_dialogs``).

Found the hard way: a failing label test left the main window with unsaved
changes, and the whole suite hung at its "Unsaved changes" prompt when the
window closed. These tests run small test files in a separate pytest, under
a time limit, with this folder's conftest, and check that each one ends.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_HERE = Path(__file__).resolve().parent
_PROJECT = _HERE.parents[1]

_INNER = '''
import pytest

# Marked as the suite's window tests are, so that the copied conftest
# collects garbage on the GUI thread only (SRelD K-44). Without the mark
# the collector ran in a warm-up thread of the window and crashed the
# inner run on CI (2026-11-30).
pytestmark = pytest.mark.requires_gui


def test_a_failing_test_leaves_unsaved_changes(qtbot):
    from spacemissionstudio.gui.main_window import MainWindow

    window = MainWindow()
    qtbot.addWidget(window)
    window._dirty = True  # the "Unsaved changes" prompt on close
    assert False, "deliberate failure with unsaved changes"


def test_a_slot_opens_an_unexpected_message_box(qtbot):
    from PySide6.QtWidgets import QMessageBox, QPushButton

    button = QPushButton("Run")
    qtbot.addWidget(button)
    button.clicked.connect(lambda: QMessageBox.warning(button, "Cannot run", "Fix the scenario first."))
    button.click()


def test_a_dialog_the_test_replaced_still_works(qtbot, monkeypatch):
    from PySide6.QtWidgets import QDialog, QMessageBox

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    assert QMessageBox.question(None, "Replace?", "Replace it?") == QMessageBox.StandardButton.Yes
    assert QDialog().exec() == QDialog.DialogCode.Accepted
'''


def test_dialogs_fail_the_test_instead_of_hanging_the_suite(tmp_path):
    """Three tests in their own pytest, within 120 s: the one that fails
    with unsaved changes fails for its own reason and its window closes;
    the one whose slot opens a message box fails naming it; a test that
    replaced the dialogs drives them as before."""
    folder = tmp_path / "inner"
    folder.mkdir()
    (folder / "conftest.py").write_text((_HERE / "conftest.py").read_text())
    (folder / "test_inner.py").write_text(_INNER)
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "HOME": str(tmp_path / "home"),
           "PYTHONPATH": os.pathsep.join(filter(None, [str(_PROJECT), os.environ.get("PYTHONPATH")]))}
    done = subprocess.run([sys.executable, "-m", "pytest", str(folder), "-q", "-p", "no:cacheprovider", "-p",  # noqa: S603
                           "no:xdist", "--no-qt-log", "-rf"], capture_output=True, text=True, env=env, cwd=str(tmp_path),
                          timeout=120)
    out = done.stdout + done.stderr
    assert "2 failed, 1 passed" in out, out
    assert "deliberate failure with unsaved changes" in out
    assert "unexpected modal dialog QMessageBox.warning: 'Cannot run'" in out
