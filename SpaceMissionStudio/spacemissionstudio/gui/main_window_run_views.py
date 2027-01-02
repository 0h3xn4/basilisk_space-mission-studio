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
"""The run shown: stale and problem banners, kept runs, Run > History and the time cursor.

Part of :class:`gui.main_window.MainWindow` (a mixin of it, audit 2026-12 CQ-08):
the methods moved here unchanged and use the window's attributes as before."""

from __future__ import annotations

from datetime import UTC
from datetime import datetime
from pathlib import Path
import logging

from .. import output_provenance
from ..engine import run_store
from ..engine.findings import level as warning_level
from ..engine.findings import results_affected
from ..schema.scenario import Scenario
from . import main_window_cfs, main_window_ground_link
from .feedback import show_toast
from .override_dialog import OverrideMessageDialog
from .override_dialog import OverrideModuleDialog
from .override_dialog import OverrideValueDialog
from .override_dialog import value_text as override_value_text
from .run_history import store_limits
from .run_history_view import HistoryEntry
from .run_history_view import run_entry
from .run_history_view import utc_text
from .shell import AreaPage
from .time_cursor import describe as describe_time
from .main_window_support import (_duration_text, _run_logger)


class RunViewsMixin:
    """The run shown: stale and problem banners, kept runs, Run > History and the time cursor."""

    def _refresh_stale_banner(self, scenario: Scenario | None) -> None:
        """Show the stale-results banner when the run the views show was
        made from a different scenario than the editor's (``scenario`` is
        the editor's, or ``None`` while it does not validate). The hashes
        are the run provenance's (output_provenance.scenario_sha256), so
        undoing back to the run's scenario hides the banner again."""
        if self._shown_run_sha256 is None:
            self._stale_state = None
        elif scenario is None:
            self._stale_state = "invalid"
        elif output_provenance.scenario_sha256(scenario) != self._shown_run_sha256:
            self._stale_state = "valid"
        else:
            self._stale_state = None
        self._mark_shown_run_exports()
        self._apply_stale_banner()

    def _mark_shown_run_exports(self) -> None:
        """What is exported of the shown run says whether the editor holds its
        scenario (audit HF-05 (b)): ``scenario_matches_editor`` in its
        provenance, STALE in an image's footer, a line on Exports › All exports."""
        differs = self._shown_run_sha256 is not None and bool(getattr(self, "_stale_state", None))
        result = getattr(self.results_widget, "_result", None) if hasattr(self, "results_widget") else None
        if result is not None and self._shown_run_sha256 is not None:
            result.scenario_matches_editor = not differs
        if hasattr(self, "exports_page"):
            self.exports_page.set_editor_differs(differs)

    def _apply_stale_banner(self, *_args) -> None:
        """The stale-results banner (U-20) and the run-problems banner
        (audit 2026-12 HF-01) show over every view of a run: the Results,
        Timeline and Exports areas (audit 2026-12 HF-05; until 2.24 not over
        Results › Overview, the 3D View or Exports), not
        above the editor the change is being made in. Neither shows while a
        run goes: its views fill live from the scenario as it is now, and
        Re-run would start a second run under it (UX-01, UX-05)."""
        if not hasattr(self, "run_problems_banner"):
            return  # still being built
        showing = hasattr(self, "shell") and self._showing_run_views()
        running = getattr(self, "_running", False)
        if getattr(self, "_stale_state", None) and showing and not running:
            self.stale_results_banner.show_stale(scenario_valid=self._stale_state == "valid")
        else:
            self.stale_results_banner.hide()
        if hasattr(self, "top_bar"):
            self.top_bar.set_run_stale(bool(getattr(self, "_stale_state", None)) and not running)
        name, affected = self._shown_run_problems() if showing and not running else ("", [])
        if affected:
            self.run_problems_banner.show_problems(name, affected)
        else:
            self.run_problems_banner.hide()
        self._apply_window_banners(running)

    def _apply_window_banners(self, running: bool) -> None:
        """The banners in the own windows of the views of a run (3D View,
        Map, Thermal; audit 2026-12 HF-05): the same state as the main
        window's pair, in every such window that is open, whichever area
        the main window shows. Hidden while the view is docked."""
        banners = getattr(self, "window_banners", None)
        if not banners:
            return
        detached = [view_id for view_id in banners if self.breakouts.is_detached(view_id)]
        name, affected = self._shown_run_problems() if detached and not running else ("", [])
        stale = getattr(self, "_stale_state", None)
        for view_id, (stale_banner, problems_banner) in banners.items():
            if view_id in detached and stale and not running:
                stale_banner.show_stale(scenario_valid=stale == "valid")
            else:
                stale_banner.hide()
            if view_id in detached and affected:
                problems_banner.show_problems(name, affected)
            else:
                problems_banner.hide()

    def _show_problems_from_window(self) -> None:
        """Show problems on a view's own window: the main window in front,
        with its Problems panel."""
        self.raise_()
        self.activateWindow()
        self._show_problems_panel()

    def _showing_run_views(self) -> bool:
        """An area that shows a run is on screen: Results, Timeline or
        Exports (or one of their views), or Run › Thermal."""
        page = self.areas.currentWidget()
        content = page.content if isinstance(page, AreaPage) else page
        if content in (self.results_views, self.event_timeline_widget, self.reports_views):
            return True
        return self.current_view() in (self.results_widget, self.results_overview, self.mission_view_widget,
                                       self.mission_dashboard_widget, self.mission_output_widget,
                                       self.monte_carlo_results_widget,
                                       self.sky_view_widget, self.ground_link_results, self.cfs_results, self.event_timeline_widget, self.compare_widget,
                                       self.exports_page,
                                       self.thermal_widget)  # Run › Thermal is solved on the last run (HF-02)

    def _shown_run_problems(self) -> tuple[str, list]:
        """The run shown ("Run 4") and its findings that make its results
        invalid or partial (engine.findings.results_affected)."""
        rows = self.results_widget.run_warning_rows()  # (severity, text, shown, tip, the run's name)
        affected = results_affected([row[1] for row in rows])
        return (rows[0][4] if rows else ""), affected

    def _show_problems_panel(self) -> None:
        """The run-problems banner's Show problems: the Problems panel."""
        self.problems_dock.show()
        self.problems_dock.raise_()
        self.problems_widget.setFocus()

    def _last_run_sha256(self) -> str | None:
        """The hash of the last run's scenario (output_provenance.scenario_sha256)."""
        if self._last_run_scenario is None:
            return None
        return output_provenance.scenario_sha256(self._last_run_scenario)

    def _set_shown_run(self) -> None:
        """The views now show the last run: remember its scenario's hash."""
        if self._last_run_scenario is not None:
            self._shown_run_sha256 = output_provenance.scenario_sha256(self._last_run_scenario)
        self._refresh_scenario_explainer()

    def _clear_run_views(self) -> None:
        """Clear every view of the previous run, and the time cursor."""
        self.finish_run_end()
        self._shown_run_sha256 = None
        self._stale_state = None  # else the next change of view showed the banner again (audit 2026-12 UX-05)
        if hasattr(self, "exports_page"):
            self.exports_page.set_editor_differs(False)
        self.stale_results_banner.hide()
        self._apply_window_banners(running=False)  # the views' own windows: no run, no banner
        self.results_widget.set_result(None)
        self.results_overview.set_run(None)
        self.exports_page.set_run(None)
        self.mission_dashboard_widget.set_result(None)
        self.mission_output_widget.clear()
        self.event_timeline_widget.set_result(None)
        self.pipeline_view.set_record(None)
        if hasattr(self, "power_workspace"):  # built with the areas (START-1)
            self.power_workspace.set_run(None, None)
            self.orbit_workspace.set_run(None, None)
        if hasattr(self, "comms_workspace"):
            self.comms_workspace.set_run(None, None)
        self.scenario_editor.payloads_group.result.set_run(None, None)
        self.results_widget.set_runs(self._listed_runs(), None)
        if hasattr(self, "relative_motion_widget"):  # the tab stays while it is shown: no jump to another tab
            self.relative_motion_widget.set_run(None, None)
            if self.results_views.currentWidget() is not self.relative_motion_widget:
                self._set_relative_motion_tab(None, None)
        if hasattr(self, "libration_view_widget"):  # as Relative Motion: the tab stays while it is shown
            self.libration_view_widget.set_run(None, None)
            if self.results_views.currentWidget() is not self.libration_view_widget:
                self._set_libration_view_tab(None, None)
        if hasattr(self, "ground_link_results"):
            main_window_ground_link.set_results(self, None)
        if hasattr(self, "cfs_results"):
            main_window_cfs.set_results(self, None)
        self._refresh_compare_tab()
        self.time_cursor.clear()

    def _keep_run(self, result, cancelled: bool) -> None:
        """Keep the run for comparison (gui.run_history) and offer the earlier ones."""
        if self._last_run_scenario is None:
            return
        run_path = self._last_run_path
        record = self.run_history.add(self._last_run_scenario.to_dict(), result, self._last_run_epoch_utc or "",
                                      cancelled=cancelled,  # saved in a worker: _on_run_saved
                                      scenario_path=str(Path(run_path).resolve()) if run_path is not None else "")
        if self._run_open_serial == self._open_serial:  # not when another scenario was opened since it started
            self._runs_since_open.add(record.number)
        listed = self._listed_runs()
        self.results_widget.set_runs(listed, record if record in listed else self.results_widget._current_run)
        self.results_overview.set_run(result, record.name,
                                      result.provenance.to_dict() if result.provenance is not None else None,
                                      record.scenario)
        self.exports_page.set_run(result, record.name)  # its calculation report (TR-R1a-25)
        self._offer_trace_tip()
        self._refresh_compare_tab()
        mode = self._run_mode_label()
        self._run_modes[record.number], self._run_seconds[record.number] = mode, self.last_run_seconds
        took = f" in {_duration_text(self.last_run_seconds)}" if self.last_run_seconds is not None else ""
        _run_logger.info("Run %d %s%s: %s, %d series", record.number, "cancelled" if cancelled else "done", took,
                         record.scenario.get("name", ""), len(result.series))
        for warning in getattr(result, "warnings", []) or []:  # a note is a known approximation (HF-12)
            _run_logger.log(logging.INFO if warning_level(warning) == "note" else logging.WARNING,
                            "Run %d: %s", record.number, warning)
        self._refresh_history()

    def _on_runs_loaded(self) -> None:
        """The earlier sessions' runs are read (in a worker, M5a): the open
        scenario's are listed, once there is a list (RESP-6)."""
        if not self.fully_built:
            self.when_built(self._on_runs_loaded)
            return
        self.results_widget.set_runs(self._listed_runs(), self.results_widget._current_run)
        self._refresh_compare_tab()
        self._refresh_history()

    def _pin_run(self, record, pinned: bool) -> None:
        """Run › History's Pin: the run is kept whatever the limits (audit HF-07)."""
        try:
            self.run_history.set_pinned(record, pinned)
        except (ValueError, run_store.RunStoreError) as exc:
            show_toast(self, f"Could not {'pin' if pinned else 'unpin'} {record.name}: {exc}", kind="warning")
            return
        _run_logger.info("Run %d %s", record.number, "pinned: never deleted to make room" if pinned else "unpinned")
        show_toast(self, f"{record.name} {'is pinned: it is never deleted to make room' if pinned else 'is unpinned'}",
                   kind="info")
        self._refresh_history()
        self._refresh_compare_tab()

    def _on_runs_pruned(self, names: list) -> None:
        """The run store's limits deleted saved runs: say which, in a toast
        and the Log, never silently (audit HF-07)."""
        keep, max_bytes = store_limits()
        limits = f"{keep} runs and {max_bytes / 1024 ** 3:.0f} GB"
        _run_logger.warning("Deleted %d saved run(s) to stay within %s (a pinned run is never deleted): %s",
                            len(names), limits, "; ".join(names))
        first = (names[0].split("): ", 1)[0] + ")" if "): " in names[0] else names[0]) if names else ""
        more = f" and {len(names) - 1} more" if len(names) > 1 else ""
        show_toast(self, f"Deleted the oldest saved run, {first}{more}, to stay within {limits}. "
                   "Pin a run in Run › History to keep it, or keep more in Settings › Runs; the Log names each one.",
                   kind="info")

    def _on_run_saved(self, record) -> None:
        """A run's save ended: a run that could not be saved stays for this
        session only, and says so."""
        if self.run_history.last_save_error:
            show_toast(self, f"{record.name} is not saved for later sessions: see the Log", kind="warning")
            _run_logger.warning("Run %d is not saved: %s", record.number, self.run_history.last_save_error)
        elif record.saved is not None:
            _run_logger.info("Run %d saved to %s", record.number, self.run_history.store_root / record.saved.run_id)
        if hasattr(self, "_store_waiting_thermal_solves"):  # a thermal solve on the run waited for its save (S6)
            self._store_waiting_thermal_solves(record)
        self._refresh_compare_tab()
        self._refresh_history()

    # -- Run > History (M5a) ---------------------------------------------------------
    def _saved_text(self, record) -> str:
        if getattr(record, "pinned", False):
            return "Saved, pinned"
        if record.saved is not None or record.earlier_session:
            return "Saved"
        return "Saving..." if self.run_history.is_saving(record) else "This session only"

    def _refresh_history(self) -> None:
        entries = [run_entry(record, self._saved_text(record), self._run_modes.get(record.number, ""),
                             self._run_seconds.get(record.number)) for record in self._listed_runs()]
        extras = [entry for entry in self._history_extra
                  if id(entry) in self._extras_since_open or entry.extra.get("scenario_id") in self._runs_ids]
        self.history_view.set_entries(entries + extras)

    def _add_history_extra(self, status: str, mode: str, detail: str) -> None:
        """A failed run or a batch: listed for this session (the run store keeps neither)."""
        now = datetime.now(UTC)
        scenario = self._last_run_scenario.name if self._last_run_scenario is not None else ""
        entry = HistoryEntry(
            status=status, scenario=scenario, mode=mode, started_utc=utc_text(self._run_started_at),
            duration_s=self.last_run_seconds, saved="Not kept" if status == "failed" else "",
            detail=detail, order=now.timestamp())
        if self._last_run_scenario is not None:  # listed again with its scenario, by its ID (audit HF-06)
            entry.extra["scenario_id"] = self._last_run_scenario.scenario_id
        self._history_extra.append(entry)
        if self._run_open_serial == self._open_serial:
            self._extras_since_open.add(id(entry))
        self._refresh_history()

    def _show_history_run(self, record) -> None:
        """A double-clicked run of History: drawn dashed beside the shown run
        in Results (or Results, when it is the run shown)."""
        if self.results_widget._current_run is None or record.number != self.results_widget._current_run.number:
            self._on_compare_chosen(record.number)
        self.show_view(self.results_widget)

    def _on_time_cursor_changed(self, time_s) -> None:
        self._refresh_clear_cursor()
        self.time_cursor_label.setVisible(time_s is not None)
        if time_s is not None:
            self.time_cursor_label.setText("Cursor " + describe_time(time_s, self._last_run_epoch_utc))

    def _refresh_clear_cursor(self) -> None:
        """Clear time cursor only while a cursor is set (UI audit UI-41), in
        the menu, the palette and the Results and Timeline headers."""
        if not hasattr(self, "commands"):
            return  # still being built
        reason = ("" if self._scenario_open and self.time_cursor.time_s is not None
                  else "No time cursor is set. Click a plot or the Timeline to set one.")
        self.commands.set_available("run.clear_cursor", reason)

    def _save_override_from(self, dialog, target: str, saved: str) -> None:
        """After an override dialog closed with Save or Remove override: the
        scenario's override of ``target`` changes; a toast says so."""
        if dialog.removed:
            self.scenario_editor.remove_override(target)
            show_toast(self, f"The override of {target} is removed. The next run builds it as before.")
            return
        override = dialog.override()
        if override is not None:
            self.scenario_editor.set_override(override)
            show_toast(self, saved)

    def _override_message(self, picked: dict) -> None:
        """Run › Pipeline's **Drive from a file...** (slice TR-R6-17,
        decision OV-22): the message dialog for the picked output, from the
        scenario's override of it when there is one."""
        if not self._scenario_open:
            show_toast(self, "Open a scenario to override a message in it.", kind="error")
            return
        target = f"{picked['tag']}.{picked['message']}"
        existing = next((o for o in self.scenario_editor.overrides() if o.target == target), None)
        base_dir = self._scenario_dir()
        dialog = OverrideMessageDialog(target, picked["payload"], existing, str(base_dir) if base_dir else None, self)
        if dialog.exec():
            self._save_override_from(dialog, target, f"{target} is driven from {dialog.file_edit.text().strip()} "
                                                     "in the next run.")

    def _override_module(self, module: dict) -> None:
        """Run › Pipeline's **Replace with a plugin...** (slice TR-R6-17,
        decision OV-23): the module dialog with the loaded plugins'
        functions, from the scenario's override of it when there is one."""
        from .. import plugins

        if not self._scenario_open:
            show_toast(self, "Open a scenario to replace a module in it.", kind="error")
            return
        target = module["tag"]
        existing = next((o for o in self.scenario_editor.overrides() if o.target == target), None)
        dialog = OverrideModuleDialog(module, plugins.available_module_overrides(),
                                      set(module.get("read_outputs", ())), existing, self)
        if dialog.exec():
            self._save_override_from(dialog, target, f"{target} is replaced by {dialog.choice_box.currentData()} "
                                                     "in the next run. Run asks before its code runs.")

    def _override_value(self, entry: dict) -> None:
        """Run › Pipeline's **Override...** (slice TR-R6-15, decision
        OV-18): the dialog for the picked journal entry, starting from the
        scenario's override of it when there is one; Save puts the value
        override in the scenario (an edit: Undo takes it back), Remove
        override takes it out."""
        if not self._scenario_open:
            show_toast(self, "Open a scenario to override a value in it.", kind="error")
            return
        target = f"{entry['module']}.{entry['attribute']}"
        existing = next((o for o in self.scenario_editor.overrides() if o.target == target), None)
        dialog = OverrideValueDialog(entry, existing, self)
        if dialog.exec():
            override = dialog.override()
            self._save_override_from(dialog, target, f"{target} is overridden: the next run sets "
                                     f"{override_value_text(override.value) if override is not None else ''}.")
