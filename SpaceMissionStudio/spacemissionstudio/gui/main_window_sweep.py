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

"""The main window's side of parameter sweeps (UXR-S4 part 2): the Sweep
run mode, Results › Sweep and what its buttons do. The pages are in
:mod:`gui.sweep_editor` and :mod:`gui.sweep_results_widget`.

Kept out of ``main_window.py``: the window builds the page
(:func:`build_sweep_results`), and its Run, Cancel and close call the
functions here. A sweep runs as a Monte Carlo batch does: one at a time,
with the window's progress strip and Cancel, and nothing else runs
meanwhile.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox

from ..schema.command import script_blocks
from ..schema.scenario import ScenarioValidationError
from .feedback import report, show_toast
from .sweep_results_widget import SweepResultsWidget, SweepWorker

_logger = logging.getLogger("spacemissionstudio.run")


def build_sweep_results(window) -> SweepResultsWidget:
    """Results › Sweep for ``window``: added as a tab while it has a sweep
    to show or the scenario has a sweep section (:func:`update_sweep_tab`)."""
    widget = SweepResultsWidget(window)
    widget.hide()
    widget.point_requested.connect(window.on_run_sweep_point)
    widget.open_requested.connect(window.on_open_sweep)
    widget.export_requested.connect(window.on_export_sweep_csv)
    return widget


def update_sweep_tab(window, scenario=None) -> None:
    """Results › Sweep is shown while it has a sweep or the scenario has one."""
    widget = window.sweep_results_widget
    wanted = widget.sweep is not None or (scenario is not None and getattr(scenario, "sweep", None) is not None)
    index = window.results_views.indexOf(widget)
    if wanted and index < 0:
        window.results_views.addTab(widget, "Sweep")
    elif not wanted and index >= 0:
        window.results_views.removeTab(index)  # the widget stays, hidden, as the tab stack's child


def show_sweep_tab(window, show=None) -> None:
    """Results › Sweep in view, through ``show`` when given (MainWindow._show_run_view)."""
    update_sweep_tab(window)
    if window.results_views.indexOf(window.sweep_results_widget) < 0:
        window.results_views.addTab(window.sweep_results_widget, "Sweep")
    (show or window.show_view)(window.sweep_results_widget)


def run_sweep(window) -> None:
    """Run, in Sweep mode: fly every point of the scenario's sweep into the
    folder on Run › Run (asked for when it is empty), then show it."""
    from ..engine import sweep

    try:
        scenario = window.scenario_editor.to_scenario()
    except ScenarioValidationError as exc:
        window._cannot_run(exc)
        return
    if scenario.sweep is None:
        window._report_run_problem("This scenario has no sweep: turn it on and add a variable on Scenario › "
                                   "Sweep, then Run.", level=logging.WARNING)
        window.show_view(window.scenario_editor.sweep_page)
        return
    if not window._confirm_not_flyable():
        return
    blocks = script_blocks(scenario.mission_sequence)
    if blocks and not window._confirm_script_blocks(blocks):
        return
    folder_text = window.run_page.sweep_dir() or QFileDialog.getExistingDirectory(window, "Sweep folder")
    if not folder_text:
        return
    if folder_text != window.run_page.sweep_dir():
        window.run_page.set_sweep_dir(folder_text)
    folder = Path(folder_text)
    overwrite = False
    try:
        sweep.check_folder(folder, overwrite=False)
    except sweep.SweepError as exc:
        if not (folder / sweep.SWEEP_FILE).exists():
            window._report_run_problem(f"{exc}.", level=logging.WARNING)
            return
        if QMessageBox.question(window, "Replace the earlier sweep?",
                                f"Replace the earlier sweep in {folder}?",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        overwrite = True
    total = scenario.sweep.point_count()
    window._start_busy(f"Sweep: 0 of {total} points done", determinate=True)
    window._show_run_going("Sweep")
    from .main_window_support import _retire_worker

    _retire_worker(window, window._sweep_worker)
    window._last_run_scenario = scenario
    model_base_dir = str(window._current_path.parent) if window._current_path is not None else None
    worker = SweepWorker(scenario, folder, allow_scripts=bool(blocks), overwrite=overwrite,
                         scenario_file=window._unchanged_file_record(), model_base_dir=model_base_dir)
    worker.point_done.connect(window._on_sweep_point_done)
    worker.finished_ok.connect(window._on_sweep_finished)
    worker.failed.connect(window._on_sweep_failed)
    window._sweep_worker = worker
    _logger.info("Sweep started: %s, %d points, saved in %s", scenario.name, total, folder)
    worker.start()


def on_point_done(window, done: int, total: int, text: str) -> None:
    window.run_progress.set_phase(f"Sweep: {done} of {total} points done ({text})")
    window.run_progress.set_fraction(done / total if total else 1.0)


def on_finished(window, run) -> None:
    """The sweep ended (or was cancelled): its points open in Results › Sweep."""
    from ..engine import sweep

    failed = sum(1 for p in run.points if p.status in (sweep.INVALID, sweep.FAILED))
    if run.cancelled:
        window._stop_busy("Sweep cancelled.", "cancelled", "Cancelled")
        message = f"Sweep cancelled; the finished points are in {run.folder}"
        window._report_run_problem(message, level=logging.INFO)
    else:
        window._stop_busy(f"Sweep complete: {len(run.points)} points" + (f", {failed} did not fly." if failed else "."),
                          "failed" if failed else "done", f"{failed} points did not fly" if failed else "Done")
        message = f"{len(run.points)} points, {failed} did not fly; saved in {run.folder}"
        show_toast(window, f"Sweep complete: {message}")
    window._add_history_extra("cancelled" if run.cancelled else "partial" if failed else "done", "Sweep", message)
    try:
        problem = window.sweep_results_widget.load_folder(run.folder)
        if problem:
            report(window, f"The sweep ran, but its file cannot be read: {problem}", kind="warning")
        else:
            show_sweep_tab(window, window._show_run_view)
    except Exception:  # noqa: BLE001 -- the sweep itself DID finish; never hide that behind a GUI bug
        logging.getLogger(__name__).exception("Sweep finished, but showing it failed")


def on_failed(window, message: str) -> None:
    window._stop_busy("Sweep failed.", "failed", "Failed")
    window._report_run_problem(f"Sweep not run: {message}")
    window._add_history_extra("failed", "Sweep", message)


def open_sweep(window) -> None:
    """Open sweep...: read a sweep folder into Results › Sweep."""
    folder = QFileDialog.getExistingDirectory(window, "Open sweep")
    if not folder:
        return
    problem = window.sweep_results_widget.load_folder(folder)
    if problem:
        report(window, f"No sweep in {folder}: {problem}", kind="warning")
        return
    show_sweep_tab(window)


def export_sweep_csv(window) -> None:
    """Export CSV...: the points table, with its provenance beside it."""
    from ..engine import sweep

    kept = window.sweep_results_widget.sweep
    if kept is None:
        return
    path, _filter = QFileDialog.getSaveFileName(window, "Export sweep CSV", str(kept.folder / "sweep.csv"),
                                                "CSV (*.csv)")
    if not path:
        return
    try:
        written = sweep.write_csv(path, kept.variables, kept.requirements, kept.outcome_units, kept.points,
                                  kept.provenance)
    except OSError as exc:
        report(window, f"Not exported: {exc}", kind="error")
        return
    show_toast(window, f"Exported the sweep's {len(kept.points)} points to {written}")


def point_scenario(folder: str, index: int):
    """(the scenario, the service settings) of point ``index`` of the sweep
    in ``folder``, as it flew (``engine.sweep.point_from_file``)."""
    from ..engine import sweep

    return sweep.point_from_file(sweep.load(folder), int(index))
