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
"""The open scenario as a document: new, open, save, autosave, change history, undo and redo.

Part of :class:`gui.main_window.MainWindow` (a mixin of it, audit 2026-12 CQ-08):
the methods moved here unchanged and use the window's attributes as before."""

from __future__ import annotations

import re
from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QMessageBox
from pathlib import Path

from . import autosave, file_places
from . import recent_files
from .. import history
from .. import scenario_files
from ..schema.scenario import Scenario
from ..schema.scenario import ScenarioValidationError
from ..schema.scenario import load_scenario
from ..schema.scenario import new_scenario_id
from .feedback import report
from .feedback import show_status
from .feedback import show_toast
from .load_scenario_widget import TEMPLATES_DIR
from .run_history import same_file
from .widgets import show_window
from .main_window_support import (_FILE_FILTER, _NO_SCENARIO_OPEN, _is_template, _logger)



def _utc_text(stamp: str) -> str:
    """An autosave time as the GUI writes times: ISO 8601 UTC with ``Z``, to the second."""
    from datetime import UTC, datetime

    try:
        when = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return stamp
    if when.tzinfo is not None:
        when = when.astimezone(UTC)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")

class DocumentMixin:
    """The open scenario as a document: new, open, save, autosave, change history, undo and redo."""

    def _mark_clean(self) -> None:
        self._dirty = False
        # What Undo and Redo compare with: back at it, nothing is unsaved (audit 2026-12 UX-10).
        self._clean_state = self._editor_state()
        self._update_window_title()
        if hasattr(self, "flight_software_widget"):  # the export records are in the file now (review FSW-UX-05)
            self.flight_software_widget.mark_saved()
        # Every path that reaches a clean state -- a real Save, New,
        # Open, or an explicit discard via _confirm_discard_unsaved --
        # funnels through here, so this is the one place that needs to
        # clear a pending autosave recovery file: see gui.autosave's own
        # module docstring for why a stale one left behind would be
        # worse than not having this feature at all.
        autosave.clear_recovery_file()

    def _on_autosave_tick(self) -> None:
        """Runs every ``_AUTOSAVE_INTERVAL_MS`` -- see that constant's
        own comment. No-ops unless the editor is actually dirty (the
        common case between edits), and SILENTLY skips a tick where the
        in-memory scenario doesn't currently validate (e.g. mid-edit
        with a required field momentarily blank) rather than surfacing
        an error dialog on a timer the user didn't directly trigger --
        the next tick simply tries again once the edit settles, same
        tolerance a real Save already has via
        ``ScenarioEditorWidget.to_scenario()`` itself.
        """
        if not self._dirty:
            return
        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError:
            return
        autosave.write_recovery_file(scenario, self._current_path)

    def _check_autosave_recovery(self) -> None:
        """Startup offer to restore a previous session's crash-recovery
        file -- see ``gui.autosave``'s own module docstring. Since the home
        screen review (2026-12, rule 5) the offer is the Recovered work card
        on Home, not a modal box: the window is usable at once, and the card
        waits for Restore or Discard (:meth:`_restore_recovery`,
        :meth:`_discard_recovery`). Its file waits for that choice too, also
        over a restart: this session's own autosave writes another file
        (decision E2E-D5).
        """
        info = autosave.read_recovery_file()
        if info is None:
            return
        self._recovery_info = info
        from . import recent_files

        original = info.original_path
        label = (f"{Path(original).name} in {recent_files.folder_text(Path(original))}" if original is not None
                 else "a new, never-yet-saved scenario")
        self.load_scenario_widget.show_recovery(label, _utc_text(info.saved_at_utc))
        self.shell.show_area("home")

    def _discard_recovery(self) -> None:
        """Recovered work › Discard: the copy goes, and its file."""
        if self._recovery_info is not None:
            autosave.clear_recovery_file(self._recovery_info.file)
        self._recovery_info = None
        self.load_scenario_widget.hide_recovery()

    def _restore_recovery(self) -> None:
        """Recovered work › Restore: loads it into the editor and marks the
        window DIRTY, not clean -- the recovered content is exactly the
        UNSAVED state from before the crash, so it still needs an explicit
        Save (to ``original_path``, or Save As if there wasn't one yet)
        before it's actually safe on disk again."""
        info = getattr(self, "_recovery_info", None)
        if info is None:
            return
        if self._scenario_open and not self._confirm_discard_unsaved():
            return
        self._recovery_info = None
        self.load_scenario_widget.hide_recovery()
        self.scenario_editor.from_scenario(info.scenario)
        self._reset_history()
        self._refresh_scenario_explainer()
        self._current_path = info.original_path
        self._customized_from = None
        if hasattr(self, "run_page"):
            self._recall_archive_dir()  # this scenario's Monte Carlo archive folder (M5b)
        # Restoring opens it, with its runs; whether its file holds the ID is not known, so its file counts too.
        self._begin_scenario(info.scenario, info.original_path, file_has_id=False)
        self._clear_run_views()
        self.plan_widget.clear()  # another scenario: its plan goes too
        self._set_scenario_open(True)
        self._refresh_history()
        self._mark_dirty()
        autosave.write_recovery_file(info.scenario, info.original_path)  # this session's now: still not saved
        autosave.clear_recovery_file(info.file)
        self.statusBar().showMessage("Restored autosaved changes.")
        show_toast(self, "Restored autosaved changes")
        self.show_view(self.scenario_editor)

    def on_change_history(self) -> None:
        """File > Change History: the history beside the scenario's file."""
        from .change_history_dialog import ChangeHistoryDialog

        if self._current_path is None:
            report(self, "This scenario has not been saved yet: its change history starts with its first save.",
                   kind="info")
            return
        window = self._history_window
        if window is not None and window.scenario_path != Path(self._current_path):
            window.close()
            window.deleteLater()
            window = None
        if window is None:
            window = self._history_window = ChangeHistoryDialog(self._current_path, self)
        else:
            window.reload()  # a save since may have added to it
        show_window(window)

    def _editor_state(self):
        """The edited scenario as a dict, valid or not (a scenario being built
        from scratch is invalid until it has a spacecraft); None if the form
        cannot be read at all."""
        try:
            state = self.scenario_editor.draft_scenario().to_dict()
            state.pop("scenario_id", None)  # which file it is, not an edit (audit HF-06): Undo never changes it
            return state
        except Exception:  # noqa: BLE001 -- a half-edited form must never break undo
            _logger.debug("Undo: the edited scenario could not be read", exc_info=True)
            return None

    def _reset_history(self) -> None:
        self._history_timer.stop()
        self._pending_save_reasons = []  # another scenario: the reasons were of the one before
        self._history.reset(self._editor_state())
        self._update_undo_actions()

    def _schedule_history(self) -> None:
        if not self._restoring_history:
            self._history_timer.start()

    def _record_history(self) -> None:
        state = self._editor_state()
        if state is not None and self._history.record(state):
            self._update_undo_actions()

    def _update_undo_actions(self) -> None:
        """Enable Undo and Redo, labelled with the edit each changes back."""
        if not hasattr(self, "undo_action"):
            return
        typing = " A field being typed in undoes its own text first."
        for command_id, action, label, verb, does, plain, extra in (
                ("edit.undo", self.undo_action, self._history.undo_label(), "Undo", "Changes back",
                 "Undo the last scenario edit.", typing),
                ("edit.redo", self.redo_action, self._history.redo_label(), "Redo", "Makes again",
                 "Redo the scenario edit just undone.", "")):
            self.commands.set_available(command_id, "" if label is not None and self._scenario_open else
                                        _NO_SCENARIO_OPEN if not self._scenario_open else
                                        f"Nothing to {verb.lower()}.")
            action.setText(f"&{verb} {label[0]}" if label else f"&{verb}")
            self.commands.refresh_tooltip(command_id, (f"{does} {label[1]}." if label else plain) + extra)

    def on_undo(self) -> None:
        if self._history_timer.isActive():  # the edit just made counts first
            self._history_timer.stop()
            self._record_history()
        label = self._history.undo_label()
        self._restore_history(self._history.undo(), f"Undone: {label[1]}." if label else "Undone.")

    def on_redo(self) -> None:
        label = self._history.redo_label()
        self._restore_history(self._history.redo(), f"Redone: {label[1]}." if label else "Redone.")

    def _restore_history(self, state, message: str) -> None:
        if state is None:
            return
        self._restoring_history = True
        kept_id = self.scenario_editor.scenario_id  # the states leave it out (_editor_state)
        try:
            self.scenario_editor.from_scenario(Scenario.from_dict(state), keep_forms=True)
            self.scenario_editor.set_scenario_id(kept_id)
        finally:
            self._restoring_history = False
        self._history_timer.stop()
        current = self._editor_state()
        if current is not None:
            self._history.replace_current(current)
        self._refresh_scenario_explainer()
        if current is not None and current == getattr(self, "_clean_state", None):
            self._mark_clean()  # undone back to the state saved or opened (audit 2026-12 UX-10)
        else:
            self._mark_dirty()
        self._update_undo_actions()
        self.statusBar().showMessage(message)

    def _confirm_discard_unsaved(self) -> bool:
        """Returns True if it's OK to proceed (no unsaved changes, the user
        saved them, or the user explicitly said to discard them) -- never
        silently discards. Save, Discard or Cancel (audit G6): Save is
        File > Save (Save As for a scenario with no file), and goes ahead
        only once the file is written. An open 3D model editor (a window of
        its own) asks first: its edits are not in the scenario until its OK.
        """
        if not self._confirm_close_model_editors():
            return False
        if not self._dirty:
            return True
        response = QMessageBox.question(
            self, "Unsaved changes",
            f"Save the changes to {self.scenario_editor.name_edit.text() or 'this scenario'} first? "
            "Changes not saved cannot be recovered.",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if response == QMessageBox.StandardButton.Save:
            self.on_save()
            return not self._dirty  # a cancelled Save As, or a save that failed, leaves it unsaved
        return response == QMessageBox.StandardButton.Discard

    def _confirm_close_model_editors(self) -> bool:
        """Whether the open 3D model editors may close without applying
        their edits (none open, or the user said so); brings them to the
        front otherwise."""
        editors = self.scenario_editor.spacecraft_list.model_editors()
        changed = [editor for editor in editors if editor.has_changes()]
        if not changed:
            return True
        names = ", ".join(editor.spacecraft_name for editor in changed)
        response = QMessageBox.question(
            self, "3D model editor open",
            f"The 3D model editor of {names} has changes not applied to the scenario. Close it without "
            "applying them? (Cancel, then OK in the editor, applies them.)",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        if response == QMessageBox.StandardButton.Discard:
            return True
        changed[0].show_window()
        return False

    # -- File actions ---------------------------------------------------------
    def on_new(self) -> None:
        if not self._confirm_discard_unsaved():
            return
        self.scenario_editor.spacecraft_list.close_model_editors()
        self._save_project_layout()
        self.scenario_editor.reset_to_default()
        self._reset_history()
        self._refresh_scenario_explainer()
        self._current_path = None
        self._customized_from = None
        if hasattr(self, "run_page"):
            self._recall_archive_dir()  # this scenario's Monte Carlo archive folder (M5b)
        self._begin_scenario(None)  # a new scenario has no earlier runs; it gets its ID
        self._clear_run_views()
        self._forget_shown_run()
        self.plan_widget.clear()  # another scenario: its plan goes too
        self._mark_clean()
        self._set_scenario_open(True)
        self._refresh_history()
        self.statusBar().showMessage("New blank scenario: the Scenario page guides the next steps.")
        self.scenario_editor.show_scenario_page()
        self.show_view(self.scenario_editor)
        show_toast(self, "New blank scenario")  # once the page it must not cover is shown (UI-54)

    def on_open(self) -> None:
        if not self._confirm_discard_unsaved():
            return
        path_str, _selected_filter = QFileDialog.getOpenFileName(self, "Open scenario", "", _FILE_FILTER)
        if not path_str:
            return
        self.open_path(Path(path_str))

    def _on_load_scenario_path_chosen(self, path) -> None:
        """Handles LoadScenarioWidget.path_chosen -- a template picked
        from its built-in list, or a file picked via its own "Browse for
        a file..." button. Gated by the same unsaved-changes confirmation
        as File > New/Open, since it replaces the scenario currently
        being edited exactly like those do.
        """
        if not self._confirm_discard_unsaved():
            return
        self.open_path(Path(path))

    def _open_template_named(self, name: str) -> None:
        """Open the bundled template ``name`` (a file name), as Home does:
        Run › Plan's empty state opens template 35 so."""
        self._on_load_scenario_path_chosen(TEMPLATES_DIR / name)

    def _on_load_scenario_customized(self, scenario: Scenario) -> None:
        """Handles LoadScenarioWidget.scenario_customized -- a template
        run through gui.template_wizard.TemplateCustomizeWizard, with its
        curated fields already applied to an in-memory Scenario copy (see
        that module's own docstring). Same unsaved-changes gate as
        _on_load_scenario_path_chosen; unlike that path there is no file
        yet, so this validates the wizard's result here (the one thing
        load_scenario() would otherwise have done for a file-backed open)
        before handing off to _open_scenario with no path -- the user
        must File > Save As before this can overwrite anything, so the
        original template file on disk is never at risk.
        """
        if not self._confirm_discard_unsaved():
            return
        try:
            scenario.validate()
        except ScenarioValidationError as exc:
            report(self, f"Could not open the customized scenario: {exc}")
            return
        self._open_scenario(scenario, current_path=None, verb="Customized", files_from=TEMPLATES_DIR)

    def open_path(self, path: Path) -> bool:
        try:
            scenario = load_scenario(path)
        except ScenarioValidationError as exc:
            report(self, f"Could not open {path}: {exc}")
            return False
        self._open_scenario(scenario, current_path=path, verb="Opened")
        self._remember_recent(path)
        return True

    def _remember_recent(self, path: Path) -> None:
        """Home's recent scenarios: a file opened or saved, except the
        built-in templates (Home shows them as cards)."""
        try:
            if Path(path).resolve().parent == TEMPLATES_DIR:
                return
            file_places.remember(Path(path).parent)  # the next file dialog starts there
            recent_files.remember(path)
        except OSError:  # the settings file could not be written: the list is a convenience
            _logger.exception("Could not remember %s as a recent scenario", path)
            return
        self.load_scenario_widget.refresh_recent()

    def _open_scenario(self, scenario: Scenario, current_path: Path | None, verb: str,
                       files_from: Path | None = None) -> None:
        """Shared tail end of open_path()/_on_load_scenario_customized():
        loads ``scenario`` into the editor and resets every piece of
        per-scenario state (results, mission output, dirty flag, current
        -path) the same way regardless of where the Scenario came from.
        ``current_path=None`` (the wizard path) leaves on_save() routing
        through on_save_as() -- see that method -- rather than silently
        picking a path to write to. ``files_from`` is the folder its own
        files are in when it has no file (a customized template's).
        """
        self.scenario_editor.spacecraft_list.close_model_editors()  # they edit the scenario being replaced
        self._save_project_layout()
        self.scenario_editor.from_scenario(scenario)
        # The guide opens for a scenario still without spacecraft; an
        # opened mission keeps its description in view, the guide folded.
        self.scenario_editor.mission_guide.set_expanded(not scenario.spacecraft)
        self._reset_history()
        self._refresh_scenario_explainer()
        self._current_path = current_path
        self._customized_from = files_from
        if hasattr(self, "run_page"):
            self._recall_archive_dir()  # this scenario's Monte Carlo archive folder (M5b)
        self._restore_project_layout()
        self._begin_scenario(scenario, current_path)  # its earlier runs are listed, and only its
        self._clear_run_views()
        self._forget_shown_run()
        self.plan_widget.clear()  # another scenario: its plan goes too
        self._mark_clean()
        self._set_scenario_open(True)
        self._refresh_history()
        if current_path is not None:
            self._show_file_message(verb, current_path)
        else:
            self.statusBar().showMessage(f"{verb} {scenario.name}")
        show_toast(self, f"{verb} {current_path.name if current_path is not None else scenario.name}")
        self.show_view(self.scenario_editor)

    def on_save(self) -> None:
        # A built-in template is where the scenario came from, not a file
        # to save over: Save goes to Save As (audit of 2026-10-27, G1).
        if self._current_path is None or _is_template(self._current_path):
            self.on_save_as()
            return
        self._save_to(self._current_path)

    def on_save_as(self) -> None:
        # The dialog proposes a name: the file's own, in its folder; from a template or for a new scenario, the
        # template's file name or the scenario's name, in the folder for the user's files (Settings).
        if self._current_path is None:
            name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", self.scenario_editor.name_edit.text()).strip(" .")
            start = str(file_places.home() / f"{name or 'scenario'}.json")
        else:
            start = str(file_places.home() / self._current_path.name if _is_template(self._current_path) else self._current_path)
        path_str, _selected_filter = QFileDialog.getSaveFileName(self, "Save scenario as", start, _FILE_FILTER)
        if not path_str:
            return
        path = Path(path_str)
        if path.suffix != ".json":
            path = path.with_suffix(".json")
        if _is_template(path):
            report(self, f"{path.name} is in the built-in templates folder, which the app keeps as shipped. "
                         "Save the scenario in another folder.", kind="warning")
            return
        self._save_to(path)

    def _save_to(self, path: Path) -> None:
        first_save = self._current_path is None or _is_template(self._current_path)
        named_after_file = ""
        if first_save and self.scenario_editor.name_edit.text().strip() == self._opened_name.strip():
            # From a template or New, the name is still the template's: the file's name tells studies
            # apart in Compare and Run › History (audit HF-06). An edit, so Undo takes it back.
            named_after_file = path.stem
            self.scenario_editor.name_edit.setText(named_after_file)
        try:
            scenario: Scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._open_problem(f"Cannot save: {self.scenario_editor.problem_display(str(exc))}", str(exc))
            return
        # Which study the file is (audit HF-06): a copy of a file that holds an ID (Save As to another file)
        # is a study of its own, with a new ID; otherwise the file keeps, or now gets, the scenario's ID.
        copy_of_study = (not first_save and self._runs_file_has_id and self._current_path is not None
                         and not same_file(self._current_path, path))
        scenario_id = new_scenario_id() if copy_of_study or not scenario.scenario_id else scenario.scenario_id
        scenario.scenario_id = scenario_id
        # Into another folder, the scenario's own files go with it (decision SAF-1).
        files_from = self._current_path.parent if self._current_path is not None else self._customized_from
        plan = scenario_files.plan_copy(scenario, files_from or path.parent, path.parent)
        overwrite = False
        if plan.conflicts:
            answer = self.ask_file_conflicts(plan)
            if answer == "cancel":
                show_status(self, f"Not saved: {path.name}")
                return
            overwrite = answer == "overwrite"
        try:
            copied = scenario_files.copy_files(plan, overwrite=overwrite)
        except OSError as exc:
            report(self, f"Could not copy the scenario's files to {path.parent}: {exc}\n"
                         "The scenario was not saved.")
            return
        if plan.moved:  # a template's files are under their new place: the saved file names them there
            scenario = Scenario.from_dict(scenario.to_dict())
            scenario_files.retarget(scenario, plan)
        try:  # and record what changed in its change history (Phase 7, spacemissionstudio.history)
            _entries, history_problem = history.save(scenario, path, author=history.current_author(),
                                                     reason="; ".join(getattr(self, "_pending_save_reasons", [])),
                                                     source="app")
        except OSError as exc:  # unwritable folder, a file in the path, a full disk (audit M9)
            report(self, f"Could not save the scenario to {path}: {exc}\n"
                         "The previous file, if there was one, is unchanged.")
            return
        if history_problem:
            report(self, f"Saved {path.name}, but {history_problem}.", kind="warning")
        self._pending_save_reasons = []  # recorded with this save
        self.scenario_editor.set_scenario_id(scenario_id)
        if copy_of_study:  # a study of its own: the runs made from now on are its, those before stay listed
            self._runs_ids = {scenario_id}
        else:
            self._runs_ids.add(scenario_id)
        # The file holds the ID now; its runs from before (no ID, this file) stay its by the file.
        self._runs_file_has_id = True
        self._runs_path = path
        self._current_path = path
        self._customized_from = None
        if plan.moved:
            self.scenario_editor.spacecraft_list.close_model_editors()  # they hold the paths before the save
            self.scenario_editor.from_scenario(scenario)
            self._reset_history()
            self._refresh_scenario_explainer()
        if hasattr(self, "run_page"):
            self._recall_archive_dir()  # this scenario's Monte Carlo archive folder (M5b)
        self._save_project_layout()
        self._mark_clean()
        self._remember_recent(path)
        self._show_file_message("Saved", path)
        if named_after_file:  # a toast: the status bar keeps "Saved <file>" with its path
            show_toast(self, f"The scenario is named {named_after_file!r} after its file, so two studies made from "
                             "one template do not look the same in Compare and Run › History. Undo takes it back.",
                       kind="info")
        if copied:
            names = "\n".join(str(item.target) for item in copied)
            show_status(self, f"Saved {path.name}; copied {len(copied)} of its files with it",
                        tooltip=f"Copied into {path.parent}:\n{names}")
        if plan.refused:
            report(self, f"Saved {path.name}, but {len(plan.refused)} of its files could not go with it.\n"
                   + "\n".join(plan.problems()), kind="warning")
        self.firmware_page.refresh_if_shown()  # a firmware project's folder is next to the scenario file
        show_toast(self, f"Saved {path.name}")

    def ask_file_conflicts(self, plan: scenario_files.CopyPlan) -> str:
        """Save As into a folder that holds other files under the names of
        the scenario's own files: "overwrite", "keep" (the files there) or
        "cancel" (tests replace this)."""
        names = "\n".join(str(item.target) for item in plan.conflicts)
        box = QMessageBox(QMessageBox.Icon.Warning, "Replace the files in the folder?",
                          f"The scenario names files that {plan.new_dir} already holds, with other contents:\n"
                          f"{names}\nReplace them with the scenario's files, or keep the files there?", parent=self)
        replace = box.addButton("Replace", QMessageBox.ButtonRole.DestructiveRole)
        keep = box.addButton("Keep the files there", QMessageBox.ButtonRole.AcceptRole)
        cancel = box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel)
        box.exec()
        clicked = box.clickedButton()
        return "overwrite" if clicked is replace else "keep" if clicked is keep else "cancel"

    def _show_file_message(self, verb: str, path: Path) -> None:
        """"Opened <file name>" in the status bar, elided in the middle to
        the room left of the permanent entries, with the whole path as the
        bar's tooltip until another message replaces it (UI audit UI-09:
        the absolute path was clipped at the first entry)."""
        show_status(self, f"{verb} {Path(path).name}", tooltip=str(path))
