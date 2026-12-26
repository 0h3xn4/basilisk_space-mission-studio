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
"""The Thermal area's workflow (thermal coherence review S2, TC-07/08/09):
its strip, its next step, the solves kept for the session and those stored
with saved runs (S6, KS-01 to KS-07), and the editor shown there.

Part of :class:`gui.main_window.MainWindow` (a mixin of it, as
:mod:`gui.main_window_run_views`): it uses the window's attributes. The
widgets are in :mod:`gui.thermal_workspace`, the kept solves in
:mod:`gui.thermal_solves`."""

from __future__ import annotations

import logging
import weakref

from PySide6.QtCore import QEvent, QObject, QTimer

from .background_threads import start_detached
from .feedback import show_toast
from .thermal_solves import ReplayWorker, SolveStore, StoredSolve, StoreWorker
from .thermal_workspace import workflow

#: Run and solve: the run that solves once it is on the thermal page ("Run 5").
_RUN_PREFIX = "Run "

_logger = logging.getLogger("spacemissionstudio.gui.thermal")


def _run_number(name: str) -> int | None:
    """5 for "Run 5", None for anything else."""
    text = name.removeprefix(_RUN_PREFIX)
    return int(text) if name.startswith(_RUN_PREFIX) and text.isdigit() else None


class _StateWatch(QObject):
    """Calls ``callback`` (a bound method, held weakly: the window must be
    freed once closed) when ``widget`` is turned on or off or its tooltip
    changes (the thermal page's Solve, which says why it is off)."""

    def __init__(self, widget, callback) -> None:
        super().__init__(widget)
        self._callback = weakref.WeakMethod(callback)
        widget.installEventFilter(self)

    def eventFilter(self, _watched, event) -> bool:  # noqa: N802 -- Qt API name
        if event.type() in (QEvent.Type.EnabledChange, QEvent.Type.ToolTipChange):
            callback = self._callback()
            if callback is not None:
                callback()
        return False


class ThermalMixin:
    """The Thermal area's workflow, for :class:`gui.main_window.MainWindow`."""

    def _wire_thermal_workspace(self) -> None:
        """Connect the Thermal area to the scenario editor, the thermal page
        and the run (called once both are built)."""
        workspace, page = self.thermal_workspace, self.thermal_widget
        self.thermal_solves = SolveStore()
        self._thermal_stored: dict[str, list[str]] = {}  # S6: saved run id -> the spacecraft with a stored solve
        self._thermal_to_store: list = []  # solves of runs still being saved: stored once the run is (KS-01)
        self._thermal_replaying = False
        self._thermal_solve_after = ""  # Run and solve: the run ("Run 5") that solves when the page has it
        self._thermal_findings = (None, 0)  # (the analysis counted, its findings)
        self._thermal_strip_timer = QTimer(self)
        self._thermal_strip_timer.setSingleShot(True)
        self._thermal_strip_timer.setInterval(0)  # [ms] once per turn of the event loop, however many changes
        self._thermal_strip_timer.timeout.connect(self._refresh_thermal_strip)
        # A page cleared shows its kept solve a turn later. A timer of the window's own, not
        # QTimer.singleShot with a bound method: a shot not yet fired held the window alive.
        self._thermal_kept_timer = QTimer(self)
        self._thermal_kept_timer.setSingleShot(True)
        self._thermal_kept_timer.setInterval(0)  # [ms]
        self._thermal_kept_timer.timeout.connect(self._show_kept_thermal_solve)
        workspace.set_form_provider(self.scenario_editor.thermal_form)
        workspace.solve_shown.connect(self._show_thermal_solve_part)
        workspace.results_shown.connect(self._show_thermal_results_part)
        workspace.spacecraft_picked.connect(self._on_thermal_spacecraft_picked)
        workspace.add_spacecraft_requested.connect(self._add_spacecraft_from_thermal)
        workspace.strip.action_requested.connect(self.do_thermal_step)
        workspace.strip.restore_requested.connect(self.restore_thermal_solve)
        page.analysis_changed.connect(self._on_thermal_analysis_changed)
        page.problems_changed.connect(self._thermal_strip_later)
        page.spacecraft_combo.currentTextChanged.connect(self._on_thermal_page_spacecraft)
        self._thermal_solve_watch = _StateWatch(page.solve_button, self._thermal_strip_later)
        if hasattr(page, "solve_state_changed"):  # the Solve monitor's (review slice S1)
            page.solve_state_changed.connect(self._thermal_strip_later)
        self._thermal_strip_later()

    def _thermal_strip_later(self, *_args) -> None:
        if hasattr(self, "_thermal_strip_timer"):
            self._thermal_strip_timer.start()

    def _on_thermal_area_left(self, area_id: str) -> None:
        """Another area shown: the thermal editor goes back to its
        spacecraft form, where the Scenario Editor and Problems find it."""
        if area_id != "thermal":
            self.thermal_workspace.release_editor()

    # -- the strip -------------------------------------------------------------------------------------------------

    def _refresh_thermal_strip(self) -> None:
        """The strip says where the thermal work stands now (TC-08); Run
        and solve solves once its run is on the thermal page."""
        workspace, page = self.thermal_workspace, self.thermal_widget
        state = page.page_state()
        analysis = page.analysis
        if self._thermal_findings[0] is not analysis:
            self._thermal_findings = (analysis, len(analysis.findings()) if analysis is not None else 0)
        self._solve_after_run(state)
        run_action = getattr(self, "run_action", None)
        can_run = run_action is not None and run_action.isEnabled()
        steps, next_step = workflow(workspace.scenario(), workspace.picked_spacecraft(), state,
                                    self._thermal_findings[1], can_run,
                                    "Off: Run cannot start now. The top bar's Run says why.",
                                    problems=workspace.problems())
        kept = self.thermal_solves.kept(self._open_serial)
        shown = next((k for k in kept if analysis is not None and k.analysis is analysis), None)
        workspace.set_workflow(steps, next_step, kept + self._stored_thermal_solves(kept), shown)

    def _solve_after_run(self, state: dict) -> None:
        """Run and solve: its run is on the thermal page, so solve it there
        (a later run ends the wait: that run failed or was another mode)."""
        wanted = self._thermal_solve_after
        if not wanted or state["solving"]:
            return
        shown, waited = _run_number(state["run"] or ""), _run_number(wanted)
        if state["run"] == wanted and state["has_run"] and not state["cases"]:
            self._thermal_solve_after = ""
            if state["can_solve"]:
                self.shell.show_area("thermal")
                self.thermal_workspace.tree.setCurrentItem(self.thermal_workspace.solve_item)
                self.thermal_widget.solve()
            else:
                show_toast(self, f"{wanted} is done, but Solve is off: {state['off_reason'] or 'see the thermal page'}",
                           kind="warning")
        elif shown is not None and waited is not None and shown > waited:
            self._thermal_solve_after = ""

    def do_thermal_step(self, key: str) -> None:
        """The strip's next step ``key`` (thermal_workspace.NextStep.key)."""
        workspace, page = self.thermal_workspace, self.thermal_widget
        if key == "problems":
            self.show_problems()
        elif key == "add_spacecraft":
            self._add_spacecraft_from_thermal()
        elif key == "full_attitude":
            self.scenario_editor._on_attitude_mode_requested()  # the Thermal model section's own button does this
        elif key == "edit":
            workspace.show_model()
        elif key in ("show_solve", "solve"):
            workspace.tree.setCurrentItem(workspace.solve_item)
            if key == "solve" and page.solve_button.isEnabled():
                page.solve()
        elif key == "results":
            workspace.tree.setCurrentItem(workspace.analysis_item)
        elif key == "run_and_solve":
            if self.run_action.isEnabled():
                self._thermal_solve_after = f"{_RUN_PREFIX}{self.run_history.next_number}"
                self.run_action.trigger()
        self._thermal_strip_later()

    def _add_spacecraft_from_thermal(self) -> None:
        """Scenario › Spacecraft, where a spacecraft is added."""
        self.shell.show_area("scenario")
        self.scenario_editor.page_tree.show_page(self.scenario_editor.spacecraft_page)

    # -- the thermal page's parts ---------------------------------------------------------------------------------

    def _show_thermal_solve_part(self) -> None:
        """Thermal › Solve: the page shows its solve (the Solve monitor, when
        the page has one). Before any solve the monitor is empty, so the page
        keeps what it shows: its Solve button or the results."""
        page = self.thermal_widget
        show, monitor = getattr(page, "show_monitor", None), getattr(page, "monitor", None)
        if show is not None and monitor is not None and (monitor.running or monitor.started_utc is not None):
            show()

    def _show_thermal_results_part(self) -> None:
        """Thermal › Results or Studies: the page shows its results."""
        show = getattr(self.thermal_widget, "show_results", None)
        if show is not None:
            show()

    def _on_thermal_spacecraft_picked(self, name: str) -> None:
        """Model's spacecraft is the thermal page's too, when the run has it."""
        combo = self.thermal_widget.spacecraft_combo
        if name and combo.currentText() != name and combo.findText(name) >= 0 and \
                not self.thermal_widget.page_state()["solving"]:
            combo.setCurrentIndex(combo.findText(name))
        self._thermal_strip_later()

    def _on_thermal_page_spacecraft(self, name: str) -> None:
        if name and name != self.thermal_workspace.picked_spacecraft():
            self.thermal_workspace.model_page.pick(name)

    # -- the kept solves (TC-09) -----------------------------------------------------------------------------------

    def _on_thermal_analysis_changed(self, analysis, _result) -> None:
        """A solve shown is kept, and stored with its run when the run is
        saved (S6); a page cleared shows the solve kept for its run and
        spacecraft, if there is one."""
        if analysis is not None:
            snapshot = self.thermal_widget.solve_snapshot()
            if snapshot is not None:
                self.thermal_solves.keep(snapshot, self._open_serial)
                if not snapshot.stored_note:  # a solve shown from its run's store is not stored again
                    self._store_thermal_solve(snapshot)
        else:
            self._thermal_kept_timer.start()
        self._thermal_strip_later()

    def _show_kept_thermal_solve(self) -> None:
        page = self.thermal_widget
        state = page.page_state()
        if state["solving"] or state["cases"] or state["result"] is None:
            return
        snapshot = self.thermal_solves.find(state["result"], state["spacecraft"], self._open_serial)
        if snapshot is not None:
            page.restore_solve(snapshot)

    def restore_thermal_solve(self, snapshot) -> bool:
        """Kept solves: ``snapshot`` on the thermal page again, with its run,
        then Thermal › Results. A solve stored with a saved run is read back
        first, in a worker (S6)."""
        if isinstance(snapshot, StoredSolve):
            return self._show_stored_thermal_solve(snapshot)
        if not self.thermal_widget.restore_solve(snapshot):
            show_toast(self, f"Could not show the solve of {snapshot.run_name}: a solve is running, or its "
                             "spacecraft is not in that run", kind="warning")
            return False
        self.shell.show_area("thermal")
        self.thermal_workspace.tree.setCurrentItem(self.thermal_workspace.analysis_item)
        show_toast(self, f"Showing the kept solve of {snapshot.spacecraft} on {snapshot.run_name}. Solve again "
                         "solves on that run.", kind="info")
        return True

    # -- stored with the run (S6) ----------------------------------------------------------------------------------

    def _run_record_of(self, result):
        """The kept run (gui.run_history.RunRecord) whose series ``result`` is."""
        return next((r for r in self.run_history.runs if r._result is not None and r._result is result), None)

    def _store_thermal_solve(self, snapshot) -> None:
        """Store ``snapshot`` with its run, in a worker (KS-01); a run still
        being saved stores it once saved, a run kept for this session only
        never."""
        root = self.run_history.store_root
        record = self._run_record_of(snapshot.result)
        if root is None or record is None:
            return
        if record.saved is None:
            if self.run_history.is_saving(record):
                self._thermal_to_store = [s for s in self._thermal_to_store if not (
                    s.result is snapshot.result and s.spacecraft == snapshot.spacecraft)] + [snapshot]
            return
        worker = StoreWorker(root, record.saved.run_id, snapshot)  # no parent (K-44)
        worker.done.connect(self._on_thermal_solve_stored)
        start_detached(worker)

    def _store_waiting_thermal_solves(self, record) -> None:
        """A run's save ended: store the solves that waited for it."""
        waiting = [s for s in self._thermal_to_store if s.result is record._result]
        self._thermal_to_store = [s for s in self._thermal_to_store if s not in waiting]
        if record.saved is not None:
            for snapshot in waiting:
                self._store_thermal_solve(snapshot)

    def _on_thermal_solve_stored(self, snapshot, error: str) -> None:
        record = self._run_record_of(snapshot.result)
        if error:
            _logger.warning("The thermal solve of %s on %s is not stored with the run: %s", snapshot.spacecraft,
                            snapshot.run_name, error)
            return
        if record is not None and record.saved is not None:
            names = self._thermal_stored.setdefault(record.saved.run_id, [])
            if snapshot.spacecraft not in names:
                names.append(snapshot.spacecraft)
            _logger.info("Thermal solve of %s stored with %s", snapshot.spacecraft, record.name)
        self._thermal_strip_later()

    def _stored_thermal_solves(self, kept: list) -> list:
        """The solves stored with the open scenario's saved runs that are
        not kept in this session (KS-05), newest run first."""
        from ..engine import run_store

        root = self.run_history.store_root
        if root is None:
            return []
        entries = []
        for record in reversed(self._listed_runs()):
            if record.saved is None:
                continue
            run_id = record.saved.run_id
            if run_id not in self._thermal_stored:  # read once per run: a folder listing
                try:
                    self._thermal_stored[run_id] = run_store.thermal_spacecraft(root, run_id)
                except OSError:
                    self._thermal_stored[run_id] = []
            for name in self._thermal_stored[run_id]:
                if not any(k.result is record._result and k.spacecraft == name for k in kept
                           if record._result is not None):
                    entries.append(StoredSolve(record, name))
        return entries

    def _show_stored_thermal_solve(self, entry) -> bool:
        """Read ``entry`` (a StoredSolve) back and replay it in a worker
        (KS-02); the page shows it once it is ready."""
        if self._thermal_replaying or self.thermal_widget.page_state()["solving"]:
            show_toast(self, "Could not show the stored solve now: a solve is running or another one is being read",
                       kind="warning")
            return False
        self._thermal_replaying = True
        worker = ReplayWorker(self.run_history.store_root, entry, self._scenario_dir())  # no parent (K-44)
        worker.done.connect(self._on_thermal_solve_replayed)
        show_toast(self, f"Reading the solve of {entry.spacecraft} stored with {entry.record.name}...", kind="info")
        start_detached(worker)
        return True

    def _on_thermal_solve_replayed(self, entry, snapshot, error: str) -> None:
        self._thermal_replaying = False
        if snapshot is None:
            _logger.warning("The stored thermal solve of %s on %s does not show: %s", entry.spacecraft,
                            entry.record.name, error)
            show_toast(self, f"Could not show the solve stored with {entry.record.name}: {error}", kind="warning")
            return
        if not self.restore_thermal_solve(snapshot):
            return
        if "Out of date" in snapshot.stored_note:
            show_toast(self, f"The solve stored with {entry.record.name} is out of date: see the thermal page's "
                             "status line. Solve again for current temperatures.", kind="warning")
