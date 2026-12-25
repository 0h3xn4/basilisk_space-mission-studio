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
"""The constants and helpers of :mod:`gui.main_window` and its mixins (audit 2026-12
CQ-08): moved here unchanged so each part of the window imports them."""

from __future__ import annotations

import logging
from pathlib import Path
from ..durations import duration_text
from ..logging_setup import get_log_file_path
from .load_scenario_widget import TEMPLATES_DIR
from .theme import (INSPECTOR_MIN_WINDOW_PX)


_FILE_FILTER = "SpaceMissionStudio scenario (*.json)"


def _in_budgets(path: str) -> bool:
    """Whether a spacecraft field's path is in its ``budgets`` section."""
    return path == "budgets" or path.startswith(("budgets.", "budgets["))


def _is_template(path: Path | None) -> bool:
    """Whether ``path`` is in the built-in templates folder."""
    try:
        return path is not None and Path(path).resolve().parent == TEMPLATES_DIR.resolve()
    except OSError:
        return False
_HISTORY_SETTLE_MS = 400  # [ms] an edit is recorded for undo once typing pauses this long

# [ms] Design-philosophy roadmap item M4 (docs/ux_roadmap.md) -- how
# often _on_autosave_tick() writes a crash-recovery copy of the
# scenario currently being edited, while it's dirty. Not tuned to any
# specific benchmark: frequent enough that a crash loses at most half a
# minute of edits, infrequent enough that the per-tick
# to_scenario()+validate()+JSON-write cost (cheap, but not free) never
# has a chance to matter.
_AUTOSAVE_INTERVAL_MS = 30_000

_logger = logging.getLogger("spacemissionstudio.gui.main_window")  # the name it always logged under
# The Log's record of each run (M5a): start, end, warnings, where it is saved.
_run_logger = logging.getLogger("spacemissionstudio.run")
_RUN_END_STEP_MS = 4  # [ms] between the steps that show a run's end (M6b)
# Why a command is off: its tooltip and its palette entry say it (UI audit UI-40, UI-55).
_NO_SCENARIO_OPEN = "No scenario is open. Open one on Home."
_RUN_GOING = "A run is going. Wait for it to end, or cancel it (Esc)."
_NO_RUN_GOING = "No run is going."
_NO_DEBUG_RUN = "No debug run is going: choose Debug run beside Run, then Run."
_DEBUG_RUNNING = "The debug run is running: pause it first (F6)."
_DEBUG_PAUSED = "The debug run is paused already: continue it (F5) or step it (F10)."
_NO_RUN_SHOWN = "No run is shown: run the scenario, or show a run from Run › History."
_RUN_CANCELLING = "The run is being cancelled: it stops at its next checkpoint."
_NO_OWN_WINDOW = "The view shown has no window of its own: show Results › 3D View or Thermal › Results."
# [-] saveState() version: bump when the docks change, so an old layout is ignored. 6: the docks' own title
# bars and the Inspector's width (UI audit B8); a layout of version 5 opens the default layout.
_LAYOUT_VERSION = 6
# A new window narrower than this, or on a narrower screen, starts with the
# Inspector hidden (G8; UI audit UI-06: from 1440 px, theme.INSPECTOR_MIN_WINDOW_PX):
# beside a 1280 px window's content it took a quarter of the width.
_INSPECTOR_MIN_SCREEN_PX = INSPECTOR_MIN_WINDOW_PX  # [px]


def _duration_text(seconds: float) -> str:
    """A run's length for the top bar: "6 s", "2 min 5 s", "1 h 3 min"
    (durations.duration_text)."""
    return duration_text(seconds)


def _with_log_file_hint(message: str) -> str:
    """Appends where the FULL traceback for ``message`` was just logged
    (see ``logging_setup``'s own module docstring) -- direct user
    feedback that a bare error message with nothing else to go on
    (e.g. a raw C++ exception's ``str()``) left no way to actually
    diagnose an unexpected failure. Falls back to ``message`` unchanged
    if logging was never configured (e.g. a test constructing
    MainWindow directly without going through a real entry point).
    """
    log_file = get_log_file_path()
    if log_file is None:
        return message
    return f"{message}\n\nFull details logged to:\n{log_file}"


_EVENT_WORDS = {"pass": ("pass", "passes"), "eclipse": ("eclipse", "eclipses"), "burn": ("burn", "burns"),
                "thruster firing": ("thruster firing", "thruster firings"), "mode": ("mode change", "mode changes"),
                "downlink": ("downlink", "downlinks"), "blinding": ("blinding", "blindings"),
                "obstruction": ("antenna obstruction", "antenna obstructions"),
                "visible": ("visible pass", "visible passes"),
                "close approach": ("close approach", "close approaches"),
                "link contact": ("link contact", "link contacts")}


def events_summary(result) -> str:
    """ "4 passes, 15 eclipses" for a run's events, "no events" when it had
    none (the post-run toast, docs/ux-audit.md U-21)."""
    from ..engine.events import KINDS, extract_events

    try:
        events = extract_events(result)
    except Exception:  # noqa: BLE001 -- a summary must never turn a finished run into a failure
        _logger.exception("Counting the run's events failed")
        return ""
    counts = {kind: sum(1 for event in events if event.kind == kind) for kind in KINDS}
    parts = [f"{count} {_EVENT_WORDS.get(kind, (kind, kind + 's'))[count != 1]}"
             for kind, count in counts.items() if count]
    return ", ".join(parts) if parts else "no events"


def _join_finished_worker(worker) -> None:
    """Waits out a previous run's QThread that has emitted its terminal
    signal (see :func:`_retire_worker`); closing the window uses it for the
    retired workers. Here the thread is at most microseconds from done, so
    this never blocks noticeably."""
    if worker is not None and worker.isRunning():
        worker.wait()


def _retire_worker(window, worker) -> None:
    """Keep a previous run's QThread alive until it has returned, without
    waiting for it on the GUI thread (audit 2026-12 UX-01).

    A worker emits its terminal signal (finished_ok/failed/cancelled) from
    INSIDE its own ``run()``, so the slot that re-enables Run can execute
    while that thread is still returning. Dropping the last Python
    reference to a still-running QThread makes Qt abort the whole process
    ("QThread: Destroyed while thread is still running") -- found by
    looping the test suite, where exactly that race aborted ~1 run in 3.
    Until 2.24 this called ``QThread.wait()``: when a second run started
    while the first was still going (the stale banner's Re-run), the GUI
    thread then waited for the whole first run. Now the window keeps the
    reference in ``_retired_workers`` and drops it when the thread's own
    ``finished`` signal comes.
    """
    if worker is None or not worker.isRunning():
        return
    retired = window._retired_workers
    retired.append(worker)

    def drop() -> None:
        if worker in retired:
            retired.remove(worker)

    worker.finished.connect(drop)
    if not worker.isRunning():  # it returned between the check and the connection
        drop()
