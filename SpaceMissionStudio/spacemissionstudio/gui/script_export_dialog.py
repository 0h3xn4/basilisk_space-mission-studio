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
"""File › **Export Script...** and File › **Import Script Values...** in
the app (release R3, slice TR-R3-05; decisions TR-112 to TR-114): the
command line's ``export-script`` and ``import-script``
(``engine.script_export``).

- :class:`ScriptJob` writes a script, or reads one and compares its
  values with the scenario, in a worker thread. A script is read, never
  run.
- :class:`ScriptImportDialog` shows the differences, one row each, and
  applies them only on **Apply**.
- :class:`ScriptExportMixin` holds the window's two commands. Apply sets
  the scenario in the editor as one edit, which Undo takes back; the next
  Save records "values from the script ..." in the change history. A
  changed parameter goes into the project configuration file at once, as
  the Assumptions page sets one.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFileDialog, QLabel, QVBoxLayout, QWidget

from . import file_places
from .data_table import DataTable, Row
from .theme import set_role
from .value_sheet import NoteList
from .widgets import make_window

FILE_FILTER = "Python script (*.py)"
EXPORT_TIP = ("Write the scenario as a Python script: its values in a marked block, the script blocks in theirs. "
              "Run it with Python, change its values, and bring them back with Import Script Values.")
IMPORT_TIP = ("Bring the values of an exported script back into the scenario: the script is read, never run. "
              "The differences are shown first; Apply makes them one edit that Undo takes back.")


class ScriptJob(QThread):
    """One script export or one read of a script's values, off the GUI
    thread. ``kind`` is ``"export"`` (``scenario``, ``base_dir``,
    ``source``, ``out``) or ``"import"`` (``path``, ``scenario``,
    ``base_dir``). ``finished_ok`` gives the file written or the
    ``script_export.ImportResult``; ``failed`` the reason."""

    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, kind: str, parent: QObject | None = None, **kwargs) -> None:
        super().__init__(parent)
        self.kind = kind
        self.kwargs = kwargs
        self.warnings: list[str] = []  # an export whose build failed: no Basilisk calls (TR-118)

    def run(self) -> None:
        try:
            self.finished_ok.emit(self._export() if self.kind == "export" else self._import())
        except Exception as exc:  # noqa: BLE001 -- said in the window, which stays usable
            from ..engine.script_export import ScriptError

            self.failed.emit(str(exc) if isinstance(exc, (ScriptError, OSError, ValueError))
                             else f"{type(exc).__name__}: {exc}")

    def _export(self) -> Path:
        from ..engine import script_export

        text = script_export.export(self.kwargs["scenario"], self.kwargs.get("base_dir"),
                                    self.kwargs.get("source", ""), warnings=self.warnings)
        out = Path(self.kwargs["out"])
        try:
            out.write_text(text, encoding="utf-8", newline="\n")
        except OSError as exc:
            raise OSError(f"could not write {out}: {exc.strerror or exc}") from None
        return out

    def _import(self):
        from ..engine import script_export

        path = Path(self.kwargs["path"])
        try:
            with path.open("rb") as stream:
                data = stream.read(script_export.MAX_SCRIPT_BYTES + 1)
            text = data.decode("utf-8")
        except OSError as exc:
            raise OSError(f"could not read {path.name}: {exc.strerror or exc}") from None
        except UnicodeDecodeError as exc:
            raise script_export.ScriptError(f"not a SpaceMissionStudio script (not UTF-8 text: {exc.reason})") \
                from None
        return script_export.import_values(text, self.kwargs["scenario"], self.kwargs.get("base_dir"))


def difference_rows(differences: list) -> list[Row]:
    """One table row per difference: the field, the value now and the
    script's value."""
    from ..engine.scenario_diff import short

    return [Row((path, short(old, 80), short(new, 80)), tooltips={1: str(old), 2: str(new)})
            for path, old, new in differences]


class ScriptImportDialog(QDialog):
    """The differences between the scenario and a script's values. Apply
    is the only way they change the scenario; without a project
    configuration file a changed parameter cannot go anywhere, and Apply
    is off with the reason."""

    def __init__(self, script: Path, result, has_config_file: bool, parent: QWidget | None = None):
        super().__init__(parent)
        make_window(self)
        self.result = result
        count = len(result.differences)
        self.setWindowTitle(f"Import script values: {Path(script).name}")
        self.resize(820, 420)
        layout = QVBoxLayout(self)
        self.summary_label = QLabel(f"{count} value{'s' if count != 1 else ''} of the scenario "
                                    f"{'differ' if count != 1 else 'differs'} from "
                                    f"{Path(script).name}. Apply sets them as one edit; Undo takes it back.")
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)
        self.table = DataTable("No difference.")
        self.table.set_table(("Field", "Now", "In the script"), difference_rows(result.differences), stretch=0)
        layout.addWidget(self.table, 1)
        blocked = bool(result.parameter_differences) and not has_config_file
        note = ""
        if result.parameter_differences:
            note = ("PARAMETERS changes a value, but the scenario names no project configuration file: add one on "
                    "the Assumptions page first." if blocked else
                    "The changed parameters go into the project configuration file at once, as the Assumptions "
                    "page sets them; Undo does not take them back.")
        self.notes = NoteList("warning" if blocked else "note", [note] if note else [])
        self.notes.setVisible(bool(note))
        layout.addWidget(self.notes)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.apply_button = buttons.addButton("Apply", QDialogButtonBox.ButtonRole.AcceptRole)
        self.apply_button.setDefault(True)
        self.apply_button.setEnabled(not blocked)
        if blocked:
            self.apply_button.setToolTip("Add a project configuration file first (Assumptions page).")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        set_role(self.summary_label, tone="secondary")


class ScriptExportMixin:
    """File › Export Script... and File › Import Script Values... of
    :class:`gui.main_window.MainWindow`."""

    _script_job: ScriptJob | None = None

    def _script_folder(self) -> Path:
        path = getattr(self, "_current_path", None)
        return Path(path).parent if path is not None else file_places.home()

    def _script_scenario(self, what: str):
        """The scenario in the editor, valid, or None (the problem shown)."""
        from ..schema.scenario import ScenarioValidationError

        try:
            return self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._open_problem(f"Cannot {what}: {self.scenario_editor.problem_display(str(exc))}", str(exc))
            return None

    def on_export_script(self) -> None:
        """File › Export Script... (``export-script``)."""
        scenario = self._script_scenario("export the script")
        if scenario is None:
            return
        current = getattr(self, "_current_path", None)
        suggested = self._script_folder() / f"{Path(current).stem if current else 'scenario'}.py"
        name, _ = QFileDialog.getSaveFileName(self, "Export the scenario as a script", str(suggested), FILE_FILTER)
        if name:
            self.export_script(Path(name) if Path(name).suffix else Path(name).with_suffix(".py"), scenario)

    def export_script(self, out: Path, scenario=None) -> bool:
        """Write the script of ``scenario`` (the editor's when None) to
        ``out`` in a worker; a toast when it is written. False when it
        cannot start."""
        scenario = scenario if scenario is not None else self._script_scenario("export the script")
        if scenario is None:
            return False
        current = getattr(self, "_current_path", None)
        job = ScriptJob("export", scenario=scenario, base_dir=Path(current).parent if current else None,
                        source=Path(current).name if current else "", out=Path(out))
        return self._start_script_job(job, f"Writing the script {Path(out).name}...")

    def on_import_script(self) -> None:
        """File › Import Script Values... (``import-script``)."""
        name, _ = QFileDialog.getOpenFileName(self, "Import the values of a script", str(self._script_folder()),
                                              FILE_FILTER)
        if name:
            self.import_script(Path(name))

    def import_script(self, path: Path) -> bool:
        """Read the values of the script ``path`` and compare them with the
        editor's scenario in a worker; the differences open when it is
        done. False when it cannot start."""
        scenario = self._script_scenario("import script values")
        if scenario is None:
            return False
        current = getattr(self, "_current_path", None)
        job = ScriptJob("import", path=Path(path), scenario=scenario,
                        base_dir=Path(current).parent if current else None)
        return self._start_script_job(job, f"Reading the values of {Path(path).name}...")

    def _start_script_job(self, job: ScriptJob, message: str) -> bool:
        from .background_threads import start_detached

        if self._script_job is not None and self._script_job.isRunning():
            from .feedback import report

            report(self, "A script is being read or written: wait for it first.", kind="info")
            return False
        self._script_job = job
        job.finished_ok.connect(self._on_script_job_done)
        job.failed.connect(self._on_script_job_failed)
        self.statusBar().showMessage(message)
        start_detached(job)  # no parent: the job outlives a window that goes while it runs (K-44)
        return True

    def _on_script_job_failed(self, text: str) -> None:
        from .feedback import report

        job, self._script_job = self._script_job, None
        verb = "write the script" if job is not None and job.kind == "export" else "import the script's values"
        report(self, f"Could not {verb}: {text}", kind="error")

    def _on_script_job_done(self, value) -> None:
        from .feedback import show_toast

        job, self._script_job = self._script_job, None
        if job is None:
            return
        if job.kind == "export":
            if job.warnings:
                show_toast(self, f"Script written without its Basilisk calls: {Path(value).name}. "
                           + "; ".join(job.warnings), kind="warning")
                return
            self.statusBar().showMessage(f"Script written: {value}")
            show_toast(self, f"Script written: {Path(value).name}")
            return
        script = Path(job.kwargs["path"])
        if not value.changes_anything:
            self.statusBar().showMessage(f"{script.name}: no difference from the scenario.")
            show_toast(self, f"No difference: {script.name} has the scenario's values", kind="info")
            return
        dialog = ScriptImportDialog(script, value, bool(job.kwargs["scenario"].config_file), self)
        self._script_dialog = dialog
        dialog.accepted.connect(lambda: self.apply_script_values(script, value))
        dialog.open()

    def apply_script_values(self, script: Path, result) -> bool:
        """Set ``result`` (a ``script_export.ImportResult``) in the editor as
        one undoable edit; its parameters into the configuration file
        first. False, and nothing changed, when that file cannot take them."""
        from ..config import files as config_files
        from ..config.registry import ConfigError
        from .feedback import report, show_toast

        names = sorted({path[len("parameters."):] for path, _old, _new in result.parameter_differences})
        if names:
            current = getattr(self, "_current_path", None)
            config_file = result.scenario.config_file
            if not config_file:
                report(self, "The script changes parameters, but the scenario names no project configuration file.",
                       kind="warning")
                return False
            path = config_files.resolve_path(config_file, Path(current).parent if current else None)
            try:
                for name in names:
                    if name in result.parameters:
                        config_files.set_value(path, name, result.parameters[name])
                    else:
                        config_files.reset_value(path, name)
            except ConfigError as exc:
                report(self, f"Could not write the parameters: {exc}", kind="error")
                return False
        kept_id = self.scenario_editor.scenario_id
        self.scenario_editor.from_scenario(result.scenario)
        self.scenario_editor.set_scenario_id(kept_id)
        self._history_timer.stop()
        self._record_history()  # one step: Undo takes the whole import back
        self._refresh_scenario_explainer()
        self._mark_dirty()
        self._pending_save_reasons.append(f"values from the script {script.name}")
        count = len(result.differences)
        message = f"{count} value{'s' if count != 1 else ''} from {script.name}"
        self.statusBar().showMessage(f"Imported: {message}. Undo takes them back.")
        show_toast(self, f"Imported {message}")
        return True
