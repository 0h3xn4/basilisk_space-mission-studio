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
"""The GUI smoke test of an installed package (release workflow, Windows
job; decision F12-22).

The installed package's own Python opens the main window as a child
process: it checks the version and the bundled font, prints a marker,
then waits to be stopped. This script reads the child's output and stops
it from outside when the marker comes (``tests/marker_child.py``, decision
F12-21). How a stopped child would have exited is not part of the check.

Until 2026-12-17 the child ended itself with ``TerminateProcess`` on its
own process, to skip Qt WebEngine's exit teardown on Windows. In the
Windows test jobs that same call hung or crashed after the check had
passed (runs 49775130863 and 49777652313), so the release step now ends
its child as the tests do.

Usage::

    python -I gui_smoke.py INSTALLED_PYTHON VERSION

The child inherits this process's environment and working folder. The
Windows workflows run it twice: without a screen (``QT_QPA_PLATFORM`` is
``offscreen``), and with Windows' own window system (``windows``), which is
what a user gets (decision WIN-9). Exit
status 0 when the child printed its marker; 1 when it ended or hung
before it, with how it ended and its standard error.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

MARKER = "GUI smoke test passed"
TIMEOUT_S = 300.0  # [s] for the child to open the window and print the marker

_MARKER_CHILD = Path(__file__).resolve().parents[1] / "tests" / "marker_child.py"


def _marker_child():
    """``tests/marker_child.py``, loaded from its file: the runner's
    Python has no SpaceMissionStudio installed."""
    spec = importlib.util.spec_from_file_location("marker_child", _MARKER_CHILD)
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("marker_child", module)  # dataclasses looks the module up by name
    spec.loader.exec_module(module)
    return module


def child_code(wait_to_be_stopped: str) -> str:
    """The child's script: open the main window, check it, print the
    marker, wait to be stopped. ``sys.argv[1]`` is the expected version."""
    return f"""
import faulthandler
import os
import sys

faulthandler.dump_traceback_later(120, repeat=True)  # [s] where a slow or hung child is, in its stderr

from PySide6.QtWidgets import QApplication

app = QApplication(sys.argv[:1])
from spacemissionstudio.gui.theme import apply_theme

apply_theme(app)  # as gui/app.py does: registers the bundled fonts
import spacemissionstudio
from spacemissionstudio.gui.main_window import MainWindow

assert spacemissionstudio.__version__ == sys.argv[1], spacemissionstudio.__version__
window = MainWindow()
window.show()
print("GUI started:", spacemissionstudio.__file__, "font", app.font().family(), "on", app.platformName(), flush=True)
assert app.font().family() == "Inter", app.font().family()
print({MARKER!r}, flush=True)
faulthandler.cancel_dump_traceback_later()
# The check has passed: the smoke script stops this process now
# (decisions F12-21, F12-22). It never runs Qt WebEngine's exit teardown.
""" + wait_to_be_stopped


def run(python: str, version: str, *, timeout: float = TIMEOUT_S, **popen_kwargs):
    """Run the child with ``python`` until its marker, its end or
    ``timeout``; a ``marker_child.MarkerRun``."""
    marker_child = _marker_child()
    args = [python, "-I", "-X", "faulthandler", "-c", child_code(marker_child.WAIT_TO_BE_STOPPED), version]
    return marker_child.run_until_marker(args, MARKER, timeout=timeout, **popen_kwargs)


def main(argv: list[str] | None = None) -> int:
    """Run the smoke test; print what the child printed and the verdict."""
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: gui_smoke.py INSTALLED_PYTHON VERSION", file=sys.stderr)
        return 2
    result = run(argv[0], argv[1])
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if not result.marker_seen:
        print(f"GUI smoke test failed: {result.describe()}", file=sys.stderr)
        return 1
    if result.stop_note:  # not part of the check (F12-21)
        print(f"note: the stopped child: {result.stop_note}", file=sys.stderr)
    print(f"GUI smoke test passed in {result.elapsed_s:.1f} s; the child was stopped.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
