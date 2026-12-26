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
"""How long the app takes to show Home (start-up review 2026-12, START-1;
the home screen review's target: Home shown in under 1.5 s). Offscreen::

    QT_QPA_PLATFORM=offscreen python scripts/measure_start_up.py [--runs 3]

Starts the app's window as ``gui/app.py`` does (the theme, then
``MainWindow(defer_areas=True)``), once per run, each in a new process,
and prints, from the start of the process: the imports, the first screen
built, the first screen painted (the moment the rest of the window starts
to build) and the whole window built; then the longest step of the rest,
which holds the window (decision RESP-6). ``--at-once`` builds the window in
one step, as before START-1. No start-up question, no recovery check.

The numbers are this machine's, software rendered; compare runs on one
machine, not across machines.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

START = time.monotonic()  # [s] the process start, near enough: before the imports

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

RUN_LIMIT_S = 300  # [s] one start, in its own process


def _one_start(at_once: bool) -> None:
    """Start the window once and print its times (in the child process)."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui.theme import apply_theme

    app = QApplication(sys.argv[:1])
    apply_theme(app)
    from spacemissionstudio.gui import main_window

    marks: dict[str, float] = {}
    steps: list[float] = []  # [s] each step of the rest, on the GUI thread

    def timed(build):
        def timed_build(window) -> None:
            start = time.monotonic()
            marks.setdefault("painted", start - START)
            build(window)
            steps.append(time.monotonic() - start)
            if window.fully_built:
                marks.setdefault("built", time.monotonic() - START)
        return timed_build

    for name in ("finish_building", "_build_some_more"):
        setattr(main_window.MainWindow, name, timed(getattr(main_window.MainWindow, name)))
    imported = time.monotonic() - START
    window = main_window.MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False,
                                    defer_areas=not at_once)
    first = time.monotonic() - START
    window.show()

    def report() -> None:
        if at_once:  # painted once the event loop runs, whole from the start
            marks["painted"] = marks["built"] = time.monotonic() - START
        painted = marks["painted"]
        print(f"imports {imported:.2f} s, first screen {first:.2f} s, painted {painted:.2f} s, "
              f"whole window {marks['built']:.2f} s, longest step {max(steps, default=0.0):.2f} s", flush=True)
        app.quit()

    if at_once:
        QTimer.singleShot(0, report)  # the first event loop turn, after the window is painted
    else:
        window.when_built(report)
    app.exec()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="How long the app takes to show Home.")
    parser.add_argument("--runs", type=int, default=3, help="starts, each in its own process")
    parser.add_argument("--at-once", action="store_true", help="build the window in one step (before START-1)")
    parser.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.child:
        _one_start(args.at_once)
        return 0
    command = [sys.executable, str(Path(__file__).resolve()), "--child"] + (["--at-once"] if args.at_once else [])
    for _ in range(args.runs):
        result = subprocess.run(command, capture_output=True, text=True, timeout=RUN_LIMIT_S, check=False)
        lines = [line for line in result.stdout.splitlines() if line.startswith("imports ")]
        print(lines[-1] if lines else f"no result (status {result.returncode}): {result.stderr[-500:]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
