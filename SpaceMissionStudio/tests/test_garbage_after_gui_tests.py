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
"""A test without a window finds no widget that a window test dropped (SRelD
K-44, decision K44-20)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent

# Drops a widget in a reference cycle at the end of the window test, and looks for it in the test after it.
_CHILD = """
import gc, sys, weakref
import pytest

left = []

class Drop:
    @pytest.hookimpl(trylast=True)
    def pytest_runtest_call(self, item):
        if "/gui/" in item.path.as_posix():
            from PySide6.QtWidgets import QWidget
            widget = QWidget()
            widget.itself = widget
            left.append(weakref.ref(widget))
            gc.collect()  # it is old now: the automatic collection takes it late
        else:
            print("LEFT", len(left), sum(ref() is not None for ref in left))

sys.exit(pytest.main(["-q", "-s", "-p", "no:cacheprovider", *sys.argv[1:]], plugins=[Drop()]))
"""


@pytest.mark.requires_gui
def test_a_widget_of_a_gui_test_is_gone_before_the_next_test_without_a_window():
    """Basilisk steps in a thread of its own. Python's automatic collection
    ran there and deleted the dialogs of earlier window tests: a
    segmentation fault in ``test_the_cli_seeks_a_goal`` (CI, Linux)."""
    done = subprocess.run(
        [sys.executable, "-c", _CHILD, str(_TESTS / "gui" / "test_collection_on_the_gui_thread.py") +
         "::test_a_test_without_the_mark_collects_on_the_gui_thread_only", str(_TESTS / "test_constants.py")],
        capture_output=True, text=True, timeout=120, cwd=_TESTS.parent, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    assert done.returncode == 0, done.stdout + done.stderr
    lines = [line for line in done.stdout.splitlines() if "LEFT" in line]
    assert lines and "LEFT 1 0" in lines[0], lines
