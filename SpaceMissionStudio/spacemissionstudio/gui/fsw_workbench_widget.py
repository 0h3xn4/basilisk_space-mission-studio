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

"""The Flight Software page: export each spacecraft's flight software as a
standalone C project, and see whether an earlier export still matches the
scenario (User Manual, "Exporting the flight software").

One card per spacecraft: a status badge (not exported, up to date, stale
with what changed, folder missing, changed on disk, or why it cannot be
exported), the folder, and **Export...** / **Open folder**.
An export runs in a worker thread (it records a short simulation run); the
new record goes back to the scenario through
:attr:`FlightSoftwareWidget.exports_changed`. A SIL run starts from **Run**
in SIL mode (docs/ux-audit.md U-18: one way to run): the main window asks
for the program through :meth:`FlightSoftwareWidget.ask_sil_options`
(:class:`.sil_dialog.SilRunDialog`), and the comparison comes back to
:meth:`FlightSoftwareWidget.show_sil_report` (User Manual, "Running the
flight software in the loop"), with a line that says where its program
came from (review FSW-UX-17). After an export the card says "Not saved"
until the scenario is saved (:meth:`FlightSoftwareWidget.mark_saved`,
review FSW-UX-05): the record lives in the scenario file.

**Build** (review FSW-UX-02, slice SW-06; Ctrl+B builds the card that
has the focus, or the only exported one): the app builds the export's
``fsw_host`` and ``fsw_adapter_host`` with the compiler of
Settings › Firmware and the firmware-in-the-loop pipeline
(:mod:`..fil.export_build`), in a worker with Cancel. The compiler's
warnings and errors show on the card as findings; the build record
(``build.json``) names the programs, and the SIL form takes them from it.
"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QThread, QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence
from PySide6.QtWidgets import (QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from . import export_log
from .badges import ACCENT, DANGER, MUTED, SUCCESS, WARNING, set_badge
from .field_text import mode_label
from .run_worker import failure_text
from .sil_comparison_widget import SilComparisonWidget
from .theme import SPACE, set_role
from .value_sheet import NoteList
from .widgets import set_off_reason
from .background_threads import start_detached

_UNSAVED_TEXT = "Not saved: Save the scenario to keep this export's record."

_STATE_BADGES = {
    "current": ("Up to date", SUCCESS),
    "stale": ("Stale", WARNING),
    "missing": ("Folder missing", DANGER),
    "modified": ("Changed on disk", DANGER),
    "unknown spacecraft": ("Unknown spacecraft", DANGER),
}


def exportable_reason(scenario, spacecraft) -> str | None:
    """Why ``spacecraft``'s flight software cannot be exported, or ``None``."""
    if spacecraft.comms_pointing is not None:
        return "comms pointing switches modes in Python, which is not exported"
    if scenario.simulation_mode == "orbit_only":
        return "orbit only: no attitude flight software"
    if spacecraft.fsw_mode is None:
        return "no attitude flight software (pointing mode not set)"
    return None


class _ExportWorker(QThread):
    finished_ok = Signal(object, object)  # ExportResult, FswExportRecord
    failed = Signal(str)

    def __init__(self, scenario, spacecraft_name: str, folder: Path, overwrite: bool, parent=None):
        super().__init__(parent)
        self._scenario = scenario
        self._spacecraft_name = spacecraft_name
        self._folder = folder
        self._overwrite = overwrite

    def run(self) -> None:
        try:
            from ..fsw_export.records import export_flight_software

            result, record = export_flight_software(self._scenario, self._spacecraft_name, self._folder,
                                                    overwrite=self._overwrite)
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- every failure (Basilisk's exit() too) is shown, named
            self.failed.emit(failure_text(exc))
        else:
            self.finished_ok.emit(result, record)


class _BuildWorker(QThread):
    """Finds the compiler (Settings › Firmware's choice, else the first
    that passes the probe) and builds the export (SW-06)."""

    progress = Signal(str)
    finished_ok = Signal(object)  # fil.build.BuildResult (also of a build that failed: its error and findings)
    failed = Signal(str)  # the build could not start: no compiler, not an export, a path that leaves the folder
    cancelled = Signal()

    def __init__(self, folder: Path, parent=None):
        super().__init__(parent)
        self.folder = folder
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        from ..fil.build import BuildError
        from ..fil.compilers import Cancelled, find_compilers
        from ..fil.export_build import build_export

        try:
            finding = find_compilers(progress=self.progress.emit, cancelled=lambda: self._cancel)
            if finding.selected is None:
                self.failed.emit(f"{finding.summary} See Settings › Firmware.")
                return
            result = build_export(self.folder, finding.selected, progress=lambda text, _f: self.progress.emit(text),
                                  cancelled=lambda: self._cancel)
        except Cancelled:
            self.cancelled.emit()
        except BuildError as exc:
            self.failed.emit(str(exc))
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- every failure is shown, named
            self.failed.emit(failure_text(exc))
        else:
            self.finished_ok.emit(result)


def build_summary(result) -> str:
    """One line on a build: what, with which compiler, how long, how many
    findings; or why it failed."""
    from ..fil.diagnostics import counts

    found = counts(result.findings)
    issues = ", ".join(f"{n} {kind}{'s' if n != 1 else ''}" for kind, n in found.items() if n and kind != "note")
    if not result.succeeded:
        return f"Build failed: {result.error}"
    name = result.record.get("compiler", {}).get("name") or "the compiler"
    programs = " and ".join(sorted(result.programs))
    if result.reused:
        return f"Up to date: {programs} were built from these same files and flags with {name}."
    return f"Built {programs} with {name} in {result.seconds:.1f} s: {issues or 'no warnings'}."


class _SpacecraftCard(QFrame):
    def __init__(self, name: str, parent=None):
        super().__init__(parent)
        self.setObjectName("fswCard")
        set_role(self, role="card")
        layout = QGridLayout(self)
        layout.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["md"], SPACE["sm"])
        self.title = QLabel(name)
        set_role(self.title, role="strong")
        self.badge = QLabel()
        self.badge.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        set_role(self.detail, tone="secondary")
        self.folder = QLabel()  # the folder's name; the full path is its tooltip
        # After an export, until the next save (review FSW-UX-05): the 300 ms refresh rewrote the detail line.
        self.unsaved = set_role(QLabel(_UNSAVED_TEXT), tone="caution")
        self.unsaved.setWordWrap(True)
        self.unsaved.setVisible(False)
        self.export_button = QPushButton("Export...")
        self.open_button = QPushButton("Open folder")
        # Build in the app (review FSW-UX-02, slice SW-06): the export's programs, with the FIL pipeline.
        self.build_button = QPushButton("Build")
        self.build_button.setToolTip("Build fsw_host and fsw_adapter_host of this export with the compiler of "
                                     "Settings › Firmware (Ctrl+B). The SIL form then finds them.")
        self.build_line = set_role(QLabel(), tone="secondary")
        self.build_line.setWordWrap(True)
        self.build_line.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.build_line.setVisible(False)
        self.build_findings = NoteList("finding")
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.open_button)
        buttons.addWidget(self.build_button)
        buttons.addWidget(self.export_button)
        layout.addWidget(self.title, 0, 0)
        layout.addWidget(self.badge, 0, 1)
        layout.addWidget(self.folder, 1, 0, 1, 2)
        layout.addWidget(self.detail, 2, 0, 1, 2)
        layout.addWidget(self.unsaved, 3, 0, 1, 2)
        layout.addWidget(self.build_line, 4, 0, 1, 2)
        layout.addWidget(self.build_findings, 5, 0, 1, 2)
        layout.addLayout(buttons, 6, 0, 1, 2)
        layout.setColumnStretch(0, 1)

    def set_folder(self, path: str | None) -> None:
        self.folder.setVisible(bool(path))
        self.folder.setText(f"Folder: {Path(path).name}" if path else "")
        self.folder.setToolTip(path or "")

    def set_badge(self, text: str, colors: str) -> None:
        self.badge.setText(text)
        set_badge(self.badge, colors)


class FlightSoftwareWidget(QWidget):
    """Export status and actions, one card per spacecraft."""

    exports_changed = Signal(list)  # the scenario's new fsw_exports list
    # A SIL run that ended or did not start (a software_workspace.SilRun): Software › SIL runs lists it.
    sil_result = Signal(object)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._scenario = None
        self._base_dir: Path | None = None
        self._cards: dict[str, _SpacecraftCard] = {}
        self._worker: _ExportWorker | None = None
        self._busy: str | None = None
        self._export_scenario = None  # the scenario an export in progress started from
        self._sil_running: str | None = None
        self._unsaved: set[str] = set()  # spacecraft whose new export record is not in the file yet
        self._builder: _BuildWorker | None = None
        self._building: str | None = None  # the spacecraft whose export is being built
        self._build_results: dict[str, object] = {}  # spacecraft -> its last fil.build.BuildResult (this session)
        self.build_action = QAction("Build", self)
        self.build_action.setShortcut(QKeySequence("Ctrl+B"))
        self.build_action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.build_action.triggered.connect(self._on_build_shortcut)
        self.addAction(self.build_action)
        outer = QVBoxLayout(self)
        intro = QLabel("Export each spacecraft's attitude flight software as a standalone C project "
                       "(User Manual, \"Exporting the flight software\").")
        intro.setWordWrap(True)
        outer.addWidget(intro)
        self.sil_hint = QLabel("To fly an exported program in the loop, choose SIL beside Run in the top bar, "
                               "then press Run. Its comparison shows in Software › SIL runs.")
        self.sil_hint.setWordWrap(True)
        set_role(self.sil_hint, tone="secondary")
        outer.addWidget(self.sil_hint)
        self._list = QVBoxLayout()
        outer.addLayout(self._list)
        self._placeholder = QLabel("Fix the validation errors to see the flight software.")
        set_role(self._placeholder, tone="secondary")
        outer.addWidget(self._placeholder)
        outer.addStretch(1)  # the cards at the top
        # The last SIL run's comparison: on its own page, Software › SIL runs (review SW-10), which takes it.
        self.comparison = SilComparisonWidget()
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(300)  # every keystroke re-validates; check the folders once typing pauses
        self._refresh_timer.timeout.connect(self._refresh)

    # ------------------------------------------------------------------ inputs

    def set_scenario(self, scenario) -> None:
        self._scenario = scenario
        self._refresh_timer.start()

    def set_base_dir(self, base_dir) -> None:
        """The scenario file's folder, for exports recorded with a relative path."""
        self._base_dir = Path(base_dir) if base_dir else None
        self._refresh_timer.start()

    def card(self, name: str) -> _SpacecraftCard | None:
        return self._cards.get(name)

    def wait_for_worker(self) -> None:
        if self._worker is not None:
            self._worker.wait()

    # ------------------------------------------------------------------ display

    def _refresh(self) -> None:
        from ..fsw_export.records import export_status

        scenario = self._scenario
        self._placeholder.setVisible(scenario is None)
        names = [sc.name for sc in scenario.spacecraft] if scenario is not None else []
        for name in list(self._cards):
            if name not in names:
                self._cards.pop(name).deleteLater()
        for index, spacecraft in enumerate(scenario.spacecraft if scenario is not None else []):
            card = self._cards.get(spacecraft.name)
            if card is None:
                card = _SpacecraftCard(spacecraft.name)
                card.export_button.clicked.connect(lambda _=False, n=spacecraft.name: self._on_export(n))
                card.open_button.clicked.connect(lambda _=False, n=spacecraft.name: self._on_open(n))
                card.build_button.clicked.connect(lambda _=False, n=spacecraft.name: self._on_build(n))
                self._cards[spacecraft.name] = card
                self._list.insertWidget(index, card)
            reason = exportable_reason(scenario, spacecraft)
            record = next((r for r in scenario.fsw_exports if r.spacecraft == spacecraft.name), None)
            # Off with the reason and what turns it on, in the tooltip (UI audit UI-42).
            set_off_reason(card.export_button, reason is None and self._busy is None,
                           f"Off: {reason}." if reason is not None else "Off: an export is running.")
            set_off_reason(card.open_button, record is not None, "Off: no export yet. Press Export... first.")
            if self._building == spacecraft.name:
                card.build_button.setText("Cancel Build")
                card.build_button.setEnabled(True)
                card.build_button.setToolTip("Stop the build")
            else:
                card.build_button.setText("Build")
                card.build_button.setToolTip("Build fsw_host and fsw_adapter_host of this export with the compiler "
                                             "of Settings › Firmware (Ctrl+B). The SIL form then finds them.")
                set_off_reason(card.build_button, record is not None and self._building is None and self._busy is None,
                               "Off: no export yet. Press Export... first." if record is None else
                               "Off: an export or a build is running.")
            card.set_folder(record.path if record is not None else None)
            card.unsaved.setVisible(record is not None and spacecraft.name in self._unsaved)
            card.detail.setToolTip("")
            if self._building == spacecraft.name:
                card.set_badge("Building...", ACCENT)
            elif self._busy == spacecraft.name:
                card.set_badge("Exporting...", ACCENT)
                card.detail.setText("Recording a short run and writing the C project...")
            elif self._sil_running == spacecraft.name:
                card.set_badge("In the loop...", ACCENT)
                card.detail.setText("Running with the external flight software; see the progress bar.")
            elif reason is not None:
                card.set_badge("Not exportable", MUTED)
                card.detail.setText(reason)
            elif record is None:
                card.set_badge("Not exported", MUTED)
                # The mode's label, as the FSW mode field shows it; its code on hover (UI audit B4, B9).
                card.detail.setText(f"Pointing mode: {mode_label(spacecraft.fsw_mode)}; "
                                    f"{len(spacecraft.actuators)} actuator(s).")
                card.detail.setToolTip(f"fsw_mode: {spacecraft.fsw_mode}")
            else:
                status = export_status(scenario, record, base_dir=self._base_dir)
                text, colors = _STATE_BADGES.get(status.state, ("?", MUTED))
                card.set_badge(text, colors)
                card.detail.setText(status.message)

    # ------------------------------------------------------------------ actions

    def _folder_of(self, name: str) -> Path | None:
        record = next((r for r in self._scenario.fsw_exports if r.spacecraft == name), None) if self._scenario else None
        if record is None:
            return None
        path = Path(record.path)
        return path if path.is_absolute() or self._base_dir is None else self._base_dir / path

    def ask_sil_options(self, name: str):
        """The confirmed SIL options, or None (tests replace this)."""
        from .sil_dialog import SilRunDialog

        dialog = SilRunDialog(name, self._folder_of(name), self)
        if dialog.exec() != SilRunDialog.DialogCode.Accepted:
            return None
        return dialog.to_options()

    def set_sil_running(self, name: str | None) -> None:
        """The spacecraft whose SIL run is in progress, or None."""
        self._sil_running = name
        self._refresh()

    def mark_saved(self) -> None:
        """The scenario was saved (or another one opened): the export
        records are in the file, so no card says "Not saved"."""
        self._unsaved.clear()
        for card in self._cards.values():
            card.unsaved.setVisible(False)

    def _sil_origin(self, report) -> tuple[str, dict[str, str]]:
        """Where the report's program came from, as a line for the panel
        (review FSW-UX-17), and the export's ``{port: message type}`` when
        it came from the export (for the signal names)."""
        from ..fsw_export.records import export_status

        name = report.spacecraft
        folder = self._folder_of(name)
        record = next((r for r in self._scenario.fsw_exports if r.spacecraft == name), None) \
            if self._scenario is not None else None
        from ..fil.export_build import builds_folder

        try:
            binary = Path(report.binary).resolve()
            # In the export, or one of the app's builds of it (SW-06: built with Build on the card).
            inside = folder is not None and (binary.is_relative_to(folder.resolve())
                                             or binary.is_relative_to(builds_folder(folder).resolve()))
        except (OSError, ValueError):
            inside = False
        if record is None or not inside:
            where = f"the export of {name} in {folder.name}" if folder is not None else f"an export of {name}"
            return f"Not built from {where}: the export's state above is not this program's.", {}
        status = export_status(self._scenario, record, base_dir=self._base_dir)
        state = _STATE_BADGES.get(status.state, (status.state, MUTED))[0].lower()
        try:
            manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            types = {port["name"]: port["message_type"] for ports in manifest.get("ports", {}).values()
                     for port in ports}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            types = {}
        return (f"Built from the export in {folder.name} (exported {record.exported_utc or 'at an unknown time'}, "
                f"{state}).", types)

    def show_sil_report(self, report, failure: str = "") -> None:
        self._sil_running = None
        origin, types = self._sil_origin(report) if report is not None else ("", {})
        self.comparison.show_report(report, failure, origin=origin, message_types=types)
        self._refresh()
        if report is not None:
            from .software_workspace import SilRun

            self.sil_result.emit(SilRun(report.spacecraft, report, failure, origin, types))

    def show_sil_refusal(self, name: str, reason: str) -> None:
        """A SIL run that did not start, with its reason (review FSW-UX-09)."""
        self._sil_running = None
        self.comparison.show_refusal(name, reason)
        self._refresh()
        from .software_workspace import SilRun

        self.sil_result.emit(SilRun(name, refusal=reason))

    # ------------------------------------------------------------------ build (SW-06)

    def _on_build_shortcut(self) -> None:
        """Ctrl+B: the card with the focus, else the only exported one."""
        focus = self.focusWidget()
        for name, card in self._cards.items():
            if focus is not None and card.isAncestorOf(focus) and card.build_button.isEnabled():
                self._on_build(name)
                return
        ready = [name for name, card in self._cards.items() if card.build_button.isEnabled()]
        if len(ready) == 1:
            self._on_build(ready[0])

    def _on_build(self, name: str) -> None:
        if self._building == name and self._builder is not None:
            self._builder.cancel()
            return
        folder = self._folder_of(name)
        if folder is None or self._building is not None or self._busy is not None:
            return
        self._building = name
        card = self._cards.get(name)
        if card is not None:
            card.build_line.setVisible(True)
            card.build_line.setText("Looking for the compiler...")
            card.build_findings.set_notes([])
        self._refresh()
        self._builder = _BuildWorker(folder)  # no parent (K-44)
        self._builder.progress.connect(self._on_build_progress)
        self._builder.finished_ok.connect(self._on_build_done)
        self._builder.failed.connect(self._on_build_failed)
        self._builder.cancelled.connect(self._on_build_cancelled)
        start_detached(self._builder)

    def wait_for_build(self) -> None:
        if self._builder is not None:
            self._builder.wait()

    def build_result(self, name: str):
        """The last build of ``name``'s export in this session (a fil.build.BuildResult), or None."""
        return self._build_results.get(name)

    def _on_build_progress(self, text: str) -> None:
        card = self._cards.get(self._building) if self._building else None
        if card is not None:
            card.build_line.setText(text + "...")

    def _end_build(self) -> _SpacecraftCard | None:
        name, self._building = self._building, None
        self._refresh()
        return self._cards.get(name) if name else None

    def _on_build_done(self, result) -> None:
        from ..fil.diagnostics import note_text

        name = self._building
        if name:
            self._build_results[name] = result
        card = self._end_build()
        if card is None:
            return
        card.build_line.setText(build_summary(result))
        set_role(card.build_line, tone="secondary" if result.succeeded else "critical")
        card.build_line.setToolTip(str(result.folder / "build.json"))
        card.build_findings.set_notes([note_text(f) for f in result.findings if f.severity != "note"])

    def _on_build_failed(self, message: str) -> None:
        card = self._end_build()
        if card is not None:
            card.build_line.setText(f"Build not started: {message}")
            set_role(card.build_line, tone="critical")

    def _on_build_cancelled(self) -> None:
        card = self._end_build()
        if card is not None:
            card.build_line.setText("Build cancelled.")
            set_role(card.build_line, tone="secondary")

    def _on_open(self, name: str) -> None:
        folder = self._folder_of(name)
        if folder is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def choose_folder(self, name: str) -> Path | None:
        """Asks for the export folder (tests replace this)."""
        start = self._folder_of(name) or ((self._base_dir or Path.home()) / f"fsw_{name}")
        chosen = QFileDialog.getExistingDirectory(self, f"Export the flight software of {name} into", str(start))
        return Path(chosen) if chosen else None

    def confirm_overwrite(self, folder: Path) -> bool:
        """Asks before replacing an earlier export (tests replace this)."""
        answer = QMessageBox.question(self, "Replace the earlier export?",
                                      f"Replace the earlier flight-software export in {folder}? The files it lists are "
                                      "deleted and written again.",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def _on_export(self, name: str) -> None:
        if self._scenario is None or self._busy is not None:
            return
        folder = self.choose_folder(name)
        if folder is None:
            return
        from ..fsw_export.generate import holds_export

        overwrite = holds_export(folder)  # only an earlier export; another folder's manifest.json is not one
        if overwrite and not self.confirm_overwrite(folder):
            return
        self._busy = name
        self._export_scenario = self._scenario  # the record goes here if the editor is mid-edit when it ends
        self._refresh()
        self._worker = _ExportWorker(self._scenario, name, folder, overwrite)  # no parent (K-44)
        self._worker.finished_ok.connect(self._on_export_done)
        self._worker.failed.connect(self._on_export_failed)
        start_detached(self._worker)

    def _on_export_done(self, result, record) -> None:
        from ..fsw_export.records import with_record

        self._busy = None
        export_log.record("fsw_project", self._worker._folder if self._worker is not None else record.path)
        # The editor's scenario, or the one the export started from while the editor holds an invalid one
        # (set_scenario(None) during a half-typed edit): the record is never dropped.
        scenario = self._scenario if self._scenario is not None else self._export_scenario
        if scenario is None:
            return
        records = with_record(scenario, record)
        scenario.fsw_exports = records
        self._unsaved.add(record.spacecraft)
        self.exports_changed.emit(records)
        self._refresh()
        card = self._cards.get(record.spacecraft)
        if card is not None:
            manifest = result.manifest
            card.detail.setText(f"Exported {len(manifest['modules'])} modules and {manifest['recorded_steps']} "
                                "recorded steps.")

    def _on_export_failed(self, message: str) -> None:
        name, self._busy = self._busy, None
        self._refresh()
        card = self._cards.get(name)
        if card is not None:
            card.set_badge("Export failed", DANGER)
            card.detail.setText(message)
