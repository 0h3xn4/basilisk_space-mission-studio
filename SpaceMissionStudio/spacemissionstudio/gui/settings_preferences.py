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
"""Settings › Start and files, Runs, Plots, and Back up and reset: the
sections of the Settings page (:mod:`gui.settings_page`) whose rows are the
app's preferences (:mod:`gui.preferences`).

Each row keeps its choice at once and says so to the window
(``SettingsPage.preference_changed``), which applies what an open view can
show now. None of them changes a scenario file or a number of a run.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from PySide6.QtWidgets import QCheckBox, QFileDialog, QLabel, QLineEdit, QMessageBox, QPushButton

from . import export_settings, file_places, home_settings, preferences, units, webengine_setup
from .theme import set_role
from .widgets import ComboBox

_FILE_NAME = "spacemissionstudio-preferences.json"
_FILE_FILTER = "Preferences (*.json)"


class PreferenceSections:
    """The part of ``SettingsPage`` that builds and refreshes these sections."""

    # -- rows that hold one preference ------------------------------------------------------------
    def _choice(self, key: str, choices: Iterable[tuple], name: str, tip: str) -> ComboBox:
        """A drop-down list that keeps the preference ``key``."""
        combo = ComboBox()  # the wheel does not change it
        for value, text in choices:
            combo.addItem(text, value)
        combo.setAccessibleName(name)
        combo.setToolTip(tip)
        self.preference_controls[key] = combo
        self._show_preference(key)
        combo.currentIndexChanged.connect(lambda _index: self._keep(key, combo.currentData()))
        return combo

    def _box(self, key: str, text: str, tip: str) -> QCheckBox:
        """A check box that keeps the preference ``key``."""
        box = QCheckBox(text)
        box.setToolTip(tip)
        self.preference_controls[key] = box
        self._show_preference(key)
        box.toggled.connect(lambda on: self._keep(key, on))
        return box

    def _keep(self, key: str, value) -> None:
        preferences.set_value(key, value)
        if key in (preferences.KEEP_RUNS, preferences.KEEP_GB):
            self.refresh_saved_runs()
        self.preference_changed.emit(key)

    def _show_preference(self, key: str) -> None:
        """The control of ``key`` at the value kept, without a signal."""
        control, value = self.preference_controls[key], preferences.value(key)
        control.blockSignals(True)
        if isinstance(control, ComboBox):
            control.setCurrentIndex(control.findData(value))
        else:
            control.setChecked(value)
        control.blockSignals(False)

    # -- Start and files --------------------------------------------------------------------------
    def _build_files(self) -> None:
        form = self._form()
        # Home (home screen review 2026-12, rule 3): skip it at start, and show or hide its Learn section.
        self.at_start = ComboBox()
        for value, text in home_settings.START_CHOICES:
            self.at_start.addItem(text, value)
        self.at_start.setAccessibleName("At start")
        self.at_start.setToolTip("What SpaceMissionStudio shows when it starts: Home, or the scenario you opened or "
                                 "saved last, opened again. A file given on the command line always opens.")
        self.at_start.currentIndexChanged.connect(self._on_at_start)
        form.addRow("At start", self._holder(self.at_start))
        self.learn_check = QCheckBox("Learn (the manual, shortcuts and palette)")
        self.learn_check.setToolTip("Home's folded Learn section at the foot of its Start column")
        self.learn_check.toggled.connect(self.learn_shown_changed)
        form.addRow("Home", self._holder(self.learn_check, row=False))
        self.folder_edit = QLineEdit()
        self.folder_edit.setPlaceholderText("Automatic: the folder used last")
        self.folder_edit.setToolTip("Where the first Open, Save as or export after a start looks for its file. Then "
                                    "each dialog starts in the folder used last. Empty: your documents.")
        self.folder_edit.setAccessibleName("Folder for your files")
        self.folder_edit.editingFinished.connect(self._on_folder)
        self.folder_browse = QPushButton("Browse...")
        self.folder_browse.setToolTip("Choose the folder for your scenarios and exports")
        self.folder_browse.clicked.connect(self._browse_folder)
        form.addRow("Your files", self._holder(self.folder_edit, self.folder_browse))
        self.folder_note = self._note(form)
        self.refresh_home_choices()
        self._show_folder()

    def refresh_home_choices(self) -> None:
        """The two Home rows from the settings (Learn's Hide on Home changes one)."""
        self.at_start.blockSignals(True)
        self.at_start.setCurrentIndex(max(0, self.at_start.findData(home_settings.at_start())))
        self.at_start.blockSignals(False)
        self.learn_check.blockSignals(True)
        self.learn_check.setChecked(not home_settings.learn_hidden())
        self.learn_check.blockSignals(False)

    def _on_at_start(self, _index: int) -> None:
        home_settings.set_at_start(self.at_start.currentData())

    def _show_folder(self) -> None:
        self.folder_edit.setText(str(preferences.value(preferences.FILES_FOLDER)))
        missing = bool(self.folder_edit.text()) and preferences.files_folder() is None
        set_role(self.folder_note, tone="warning" if missing else "secondary")
        self.folder_note.setText("This folder is not there now, so the dialogs start as with Automatic."
                                 if missing else "")

    def _on_folder(self) -> None:
        text = self.folder_edit.text().strip()
        chosen = str(Path(text).expanduser()) if text else ""
        if chosen and not (Path(chosen).is_absolute() and Path(chosen).is_dir()):
            set_role(self.folder_note, tone="critical")
            self.folder_note.setText(f"Not changed: there is no folder {chosen}. Give its whole path, or use Browse.")
            return
        preferences.set_value(preferences.FILES_FOLDER, chosen)
        self._show_folder()
        if chosen:
            file_places.remember(Path(chosen))  # the next dialog starts there, not only after a start
        self.preference_changed.emit(preferences.FILES_FOLDER)

    def _browse_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "The folder for your files", self.folder_edit.text())
        if chosen:
            self.folder_edit.setText(chosen)
            self._on_folder()

    # -- Runs ------------------------------------------------------------------------------------
    def _build_runs(self) -> None:
        form = self._form()
        form.addRow("Before a run", self._box(
            preferences.SAVE_FIRST, "Save the scenario's file first",
            "Run saves your changes to the scenario's own file, as Ctrl+S does, so the file always holds what ran. "
            "It does nothing for a scenario that has no file yet and for an example."))
        form.addRow("When it ends, open", self._holder(self._choice(
            preferences.WHEN_DONE, preferences.WHEN_DONE_CHOICES, "When a run ends, open",
            "What the app opens when a run ends by itself or you cancel it. Its results: Results, or the view made "
            "for the run, such as Monte Carlo. Nothing: you stay on the page you work on, from Run to the end; "
            "the results are in Results as always. A run that fails still opens the Log.")))
        form.addRow("Notify at the end", self._holder(self._choice(
            preferences.TELL_ME, preferences.TELL_ME_CHOICES, "Notify at the end of a run",
            "For a long run while you work in another program: how the app says that the run ended, failed or was "
            "cancelled. It stays silent while its own window is in front.")))
        form.addRow("Cores to keep free", self._holder(self._choice(
            preferences.CORES_FREE, preferences.CORES_FREE_CHOICES, "Processor cores to keep free",
            "The processor cores that Monte Carlo batches, sweeps and solves leave to your other programs. A batch "
            "then takes longer; its numbers stay the same. At least one core always works.")))
        runs = self._choice(preferences.KEEP_RUNS, preferences.KEEP_RUNS_CHOICES, "Saved runs to keep",
                            "How many runs the app keeps on this computer for Run › History and Compare runs.")
        size = self._choice(preferences.KEEP_GB, preferences.KEEP_GB_CHOICES, "Most space for the saved runs",
                            "The most space that the saved runs can use together, in GB of 1024³ bytes.")
        self.runs_folder_button = QPushButton("Open the folder")
        self.runs_folder_button.clicked.connect(self._open_runs_folder)
        form.addRow("Saved runs", self._holder(runs, size, self.runs_folder_button))
        self.saved_runs_note = self._note(form)
        self.trace_tip = self._trace_tip_box()
        form.addRow("Tips", self.trace_tip)
        self.refresh_saved_runs()

    def refresh_saved_runs(self) -> None:
        """What the saved runs use now, and what the limit does."""
        runs = getattr(self.window(), "run_history", None)
        saved = [record.saved for record in runs.runs if record.saved is not None] if runs is not None else []
        root = getattr(runs, "store_root", None)
        self.runs_folder_button.setEnabled(root is not None)
        self.runs_folder_button.setToolTip(f"Where the saved runs are: {root}" if root is not None else
                                           "The saved runs are in the app's own folder")
        size = sum(run.size_bytes for run in saved)
        used = (f"{len(saved)} saved run{'s use' if len(saved) != 1 else ' uses'} {_size_text(size)} now. "
                if saved else "")
        self.saved_runs_note.setText(f"{used}Over either limit, the app deletes the oldest runs when it saves the "
                                     "next one. It never deletes a run that you pinned in Run › History.")

    def _open_runs_folder(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        root = Path(self.window().run_history.store_root)
        if not root.is_dir():
            self.saved_runs_note.setText("No run is saved yet, so the folder is not there.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(root)))

    # -- Plots -----------------------------------------------------------------------------------
    def _build_plots(self) -> None:
        form = self._form()
        self.plot_units = ComboBox()
        for value, text in units.PLOT_UNITS:
            self.plot_units.addItem(text, value)
        self.plot_units.setCurrentIndex(self.plot_units.findData(units.plot_units()))
        self.plot_units.setToolTip("The units the plots and the run comparison show. Display units: altitudes, "
                                   "semi-major axes and distances in km, position in m, velocity and delta-V in "
                                   "m/s, angles in degrees, elapsed time in hours. As recorded: the values as "
                                   "recorded and exported (SI: m, rad, s). The exports are always SI.")
        self.plot_units.setAccessibleName("Plot units")
        self.plot_units.currentIndexChanged.connect(self._on_plot_units)
        self.plot_units_note = set_role(QLabel(""), tone="secondary")
        form.addRow("Plot units", self._holder(self.plot_units, self.plot_units_note))
        form.addRow("Time axis", self._holder(self._choice(
            preferences.TIME_AXIS, preferences.TIME_AXIS_CHOICES, "Time axis of the plots",
            "The time axis that Results › Plots starts with, and takes now. X axis beside the plots changes it for "
            "the run on show.")))
        form.addRow("Exported colours", self._holder(self._choice(
            preferences.PLOT_COLOURS, preferences.PLOT_COLOURS_CHOICES, "Colours of exported plots",
            "The colours of Save PNG, Save SVG and Export all on Results › Plots. Always light: dark lines on a "
            "white page for a report, whatever theme you work in.")))
        form.addRow("Exported size", self._holder(self._choice(
            preferences.PLOT_SIZE, ((key, text) for key, (text, _size) in preferences.PLOT_SIZES.items()),
            "Size of exported plots",
            "The size of a plot that Save PNG, Save SVG and Export all write on Results › Plots, without its "
            "footer. An SVG has the same proportions and scales to any size.")))
        # The visible provenance footer of exported plot images (audit 2026-12 HF-11, on by default).
        self.plot_footer = QCheckBox("A footer that names the run under each exported plot image")
        self.plot_footer.setToolTip("Save PNG, Save SVG and Export all add a band with the scenario and its file, "
                                    "the run and when it ran (UTC), the tool and Basilisk versions and the start "
                                    "of the scenario's SHA-256, so a pasted copy can still be traced. The full "
                                    "record is always inside the file as well.")
        self.plot_footer.setAccessibleName("Exported plot footer")
        self.plot_footer.setChecked(export_settings.plot_footer())
        self.plot_footer.toggled.connect(export_settings.set_plot_footer)
        form.addRow("Exported plots", self.plot_footer)
        # Plots that stay blank on a machine without a usable GPU compositor (audit 2026-12 UX-06).
        self.software_plots = QCheckBox("Draw plots without GPU compositing")
        self.software_plots.setToolTip("For a virtual machine, a remote desktop or a graphics driver on which the "
                                       "plots stay blank. Applies at the next start.")
        self.software_plots.setAccessibleName("Draw plots without GPU compositing")
        self.software_plots.setChecked(webengine_setup.software_plots())
        self.software_plots.toggled.connect(self._on_software_plots)
        self.software_plots_note = set_role(QLabel(""), tone="secondary")
        form.addRow("Plot drawing", self._holder(self.software_plots, self.software_plots_note))

    def _on_plot_units(self, index: int) -> None:
        units.set_plot_units(self.plot_units.itemData(index))
        self.plot_units_note.setText("Applies to the plots drawn next.")

    def _on_software_plots(self, on: bool) -> None:
        webengine_setup.set_software_plots(on)
        self.software_plots_note.setText("Applies at the next start.")

    # -- Back up and reset --------------------------------------------------------------------------
    def _build_backup(self) -> None:
        self.save_preferences_button = QPushButton("Save to a file...")
        self.save_preferences_button.setToolTip("Write your preferences and your own shortcuts to a file")
        self.save_preferences_button.clicked.connect(self._save_preferences)
        self.load_preferences_button = QPushButton("Load from a file...")
        self.load_preferences_button.setToolTip("Take the preferences and shortcuts of a file in place of yours")
        self.load_preferences_button.clicked.connect(self._load_preferences)
        self.reset_preferences_button = QPushButton("Reset to defaults...")
        self.reset_preferences_button.setToolTip("Put your preferences back as a new installation has them (it "
                                                 "asks first)")
        self.reset_preferences_button.clicked.connect(self._reset_preferences)
        self._layout.addWidget(self._holder(self.save_preferences_button, self.load_preferences_button,
                                            self.reset_preferences_button))
        self.backup_note = set_role(QLabel(""), tone="secondary")
        self.backup_note.setWordWrap(True)
        self.backup_note.hide()
        self._layout.addWidget(self.backup_note)

    def _say_backup(self, text: str, problem: bool = False) -> None:
        set_role(self.backup_note, tone="critical" if problem else "secondary")
        self.backup_note.setText(text)
        self.backup_note.show()

    def _save_preferences(self) -> None:
        chosen, _ = QFileDialog.getSaveFileName(self, "Save preferences", _FILE_NAME, _FILE_FILTER)
        if not chosen:
            return
        path = Path(chosen) if Path(chosen).suffix else Path(chosen).with_suffix(".json")
        try:
            preferences.save_file(path)
        except OSError as exc:
            self._say_backup(f"Not saved: {exc}", problem=True)
            return
        self._say_backup(f"Saved to {path}. Load it on another computer with Load from a file.")

    def _load_preferences(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(self, "Load preferences", "", _FILE_FILTER)
        if not chosen:
            return
        try:
            left_out = preferences.load_file(Path(chosen))
        except preferences.PreferencesError as exc:
            self._say_backup(f"Nothing changed: {exc}.", problem=True)
            return
        left_out += self._preferences_replaced()
        text = f"Loaded from {Path(chosen).name}."
        if left_out:
            text += f" Left out, because they do not fit this version or computer: {', '.join(left_out)}."
        self._say_backup(text)

    def _reset_preferences(self) -> None:
        answer = QMessageBox.question(
            self, "Reset your preferences?",
            "Appearance, Start and files, Runs, Plots and your own shortcuts go back to their defaults. Your "
            "scenarios and saved runs stay. So do Layout, Network, Change history and Firmware.",
            QMessageBox.StandardButton.Reset | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
        if answer != QMessageBox.StandardButton.Reset:
            return
        preferences.reset()
        self._preferences_replaced()
        self._say_backup("Every preference is at its default again.")

    def _preferences_replaced(self) -> list[str]:
        """Show and apply the preferences after all of them changed. Returns
        the commands whose own shortcut the app uses itself."""
        refused = self._use_own_shortcuts()
        self.refresh_preferences()
        self.preference_changed.emit("")
        return refused

    def refresh_preferences(self) -> None:
        """Every control of these sections and of Appearance from what is kept."""
        for key in self.preference_controls:
            self._show_preference(key)
        for control, shown in ((self.plot_footer, export_settings.plot_footer()),
                               (self.software_plots, webengine_setup.software_plots())):
            control.blockSignals(True)
            control.setChecked(shown)
            control.blockSignals(False)
        index = self.plot_units.findData(units.plot_units())
        if index != self.plot_units.currentIndex():
            self.plot_units.setCurrentIndex(index)  # with its note: it applies to the plots drawn next
        self.refresh_appearance()
        self.refresh_home_choices()
        self._show_folder()
        self.refresh_saved_runs()
        self.refresh_shortcuts()


def _size_text(size_bytes: int) -> str:
    """ "35 MB" or "1.2 GB", in the units of the limit (1024³ bytes)."""
    megabytes = size_bytes / 1024 ** 2
    return f"{megabytes / 1024:.1f} GB" if megabytes >= 1000 else f"{max(1, round(megabytes))} MB"
