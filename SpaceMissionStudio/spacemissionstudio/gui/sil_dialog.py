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

"""Run SIL...: which program to run in the loop, how strictly to time it,
and the user's consent to start it (security analysis S-15).

The program is never taken from the scenario file: the user picks it here,
sees its full path and SHA-256, and confirms. Run hashes it again
(:meth:`SilRunDialog.refusal`): a program rebuilt since the tick is named
in place, with its new SHA-256, and needs a new tick (review FSW-UX-01).
The runner checks the hash once more just before it starts the program.

The form looks for the export's built program when its build folder
changes (a ``QFileSystemWatcher``) and when its page is shown
(:meth:`SilRunDialog.refresh_program`, review FSW-UX-03).

**Debug mode** (review FSW-UX-16, slice SW-07) lifts the time limits, and
can start the program through a debugger or checker ("Start through").

**Stop above** (review FSW-UX-15, slice SW-15) ends the run at the first
step whose |residual| is over the limit.

**Remembered** (review FSW-UX-14, slice SW-09): the program, the link,
the step deadline, the step timeout, "Stop above" and "Start through" of
the last SIL run, per scenario and spacecraft, in the app's settings (never in the
scenario file). The tick is never remembered: each program is trusted
again in each form. The **Kind** row says which program it is: the
export's own ``fsw_host``, the user's adapter build or another program.

**Built in the app** (slice FIL-08, decision FA8-5): a program of the
app's own build, with the SHA-256 its build record holds, needs no tick;
the form says so in place of the tick. A program picked or built
elsewhere still needs it.
"""

from __future__ import annotations

import hashlib
import shlex
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QSettings, QTimer
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QVBoxLayout, QWidget)

from ..sil.program import is_python
from ..sil.telemetry_link import DEFAULT_INTERVAL_S
from . import file_places
from .sil_others import OtherPrograms
from .theme import SPACE, set_role
from .widgets import ComboBox, PreciseDoubleSpinBox, SpinBox

_WATCH_DEBOUNCE_MS = 250  # a build writes many files: look once it pauses
_MANUAL_SECTION = 'User Manual, "Running the flight software in the loop"'
_TICK_REASON = "Tick \"I trust this program\" under the program to run it."
_APP_BUILT = ("Built in the app from your sources, with the SHA-256 its build record holds: it runs without the "
              "\"I trust this program\" tick.")

_TRANSPORTS = (("Automatic (Unix socket, TCP on Windows)", "auto"), ("Unix-domain socket", "unix"),
               ("TCP on 127.0.0.1", "tcp"), ("Pipe, no socket (new exports and app builds)", "pipe"))


def default_program(export_folder: Path | None) -> Path | None:
    """The export's built ``fsw_host``: the newest of the app's own build
    (Build on the export card, SW-06; taken from its build record, its
    SHA-256 checked) and a CMake build in ``<export>/build``."""
    if export_folder is None:
        return None
    from ..fil.export_build import latest_programs

    found = []
    for relative in ("build/fsw_host", "build/Release/fsw_host.exe", "build/Debug/fsw_host.exe", "build/fsw_host.exe"):
        candidate = export_folder / relative
        if candidate.is_file():
            found.append(candidate)
            break
    built = latest_programs(export_folder).get("fsw_host")
    if built is not None:
        found.append(built)
    if not found:
        return None
    return max(found, key=lambda p: p.stat().st_mtime)


def app_built(path: Path | None, export_folder: Path | None) -> bool:
    """``path`` is a program of the app's own build of the export (SW-06)."""
    if path is None or export_folder is None:
        return False
    from ..fil.export_build import builds_folder

    try:
        return path.resolve().is_relative_to(builds_folder(export_folder).resolve())
    except OSError:
        return False


def _settings() -> QSettings:
    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def remembered_group(scenario_key: str, spacecraft_name: str) -> str:
    """The settings group of a scenario's spacecraft's SIL choices: a hash,
    so a path or name never has to fit the settings file's key rules."""
    digest = hashlib.sha256(f"{scenario_key}\0{spacecraft_name}".encode()).hexdigest()
    return f"sil_run/{digest[:32]}"


def _of_a_project(path: Path) -> bool:
    """``path`` is a program that the app built from a firmware project."""
    from ..fil.compilers import data_dir

    try:
        return path.resolve().is_relative_to((data_dir() / "projects").resolve())
    except OSError:
        return False


def program_kind(path: Path | None, export_folder: Path | None) -> str:
    """Which program ``path`` is (review FSW-UX-14: an engineer ran the
    export's ``fsw_host`` and took its zero residuals for their own
    program's)."""
    if path is None:
        return ""
    stem = path.name.removesuffix(".exe")
    if app_built(path, export_folder):
        return ("The export's own flight software (fsw_host), built in the app: it matches the simulation by design."
                if stem == "fsw_host" else "Your adapter build (fsw_adapter_host) of this export, built in the app.")
    if _of_a_project(path):
        return ("Your control law in C, with the flight software around it, built in the app."
                if stem == "fsw_control_law_host" else "Your own flight software project, built in the app.")
    inside = False
    if export_folder is not None:
        try:
            inside = path.resolve().is_relative_to(export_folder.resolve())
        except OSError:
            inside = False
    if stem == "fsw_host":
        return ("The export's own flight software (fsw_host): it matches the simulation by design." if inside else
                "An fsw_host from another export folder than this spacecraft's.")
    if stem == "fsw_adapter_host":
        return ("Your adapter build (fsw_adapter_host) of this export." if inside else
                "An adapter build (fsw_adapter_host) from another export folder than this spacecraft's.")
    if path.name == "fsw_starter.py":
        return ("Your flight software in Python (python/fsw_starter.py) of this export." if inside else
                "A Python starter (fsw_starter.py) from another export folder than this spacecraft's.")
    if stem == "fsw_cpp_host":
        return ("Your C++ build (fsw_cpp_host) of this export." if inside else
                "A C++ build (fsw_cpp_host) from another export folder than this spacecraft's.")
    if is_python(path):
        return "Your own Python program: SpaceMissionStudio runs it with its own Python."
    return "Your own program: not built from this export."


def _sentence_end(text: str) -> str:
    return text if text.endswith(".") else text + "."


def _file_time(path: Path) -> str:
    """The file's modification time, ISO 8601 UTC to the second."""
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return "an unknown time"
    return datetime.fromtimestamp(stamp, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class SilRunDialog(QDialog):
    def __init__(self, spacecraft_name: str, export_folder: Path | None = None, parent: QWidget | None = None,
                 scenario_key: str = "", others: dict[str, Path | None] | None = None):
        """``scenario_key``: the scenario's identity for the remembered
        choices (SW-09); "" remembers nothing. ``others``: the export
        folders of the other spacecraft that can fly in the same run."""
        super().__init__(parent)
        self._scenario_key = scenario_key
        self._remembered_program = ""  # the program path taken from the settings, while it is the one shown
        self._default_shown = ""  # the export's build as the form set it (followed when a newer build appears)
        self.setWindowTitle(f"Run {spacecraft_name}'s flight software in the loop")
        self._spacecraft_name = spacecraft_name
        self._export_folder = export_folder
        self._sha256: str | None = None
        self._hashed_time = ""  # the program's file time when it was hashed
        self._rebuilt = False  # the problem line names a rebuild (cleared by the tick)
        self._watcher = QFileSystemWatcher(self)
        self._watch_timer = QTimer(self)
        self._watch_timer.setSingleShot(True)
        self._watch_timer.setInterval(_WATCH_DEBOUNCE_MS)
        self._watch_timer.timeout.connect(self._on_watched)
        self._watcher.directoryChanged.connect(lambda _path: self._watch_timer.start())
        self._watcher.fileChanged.connect(lambda _path: self._watch_timer.start())
        layout = QVBoxLayout(self)
        intro = QLabel("The program flies the spacecraft step by step. Its commands are compared with the "
                       "simulation's own flight software.")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form = QFormLayout()
        path_row = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("fsw_host, fsw_adapter_host or fsw_starter.py")
        self.path_edit.ensurePolished()  # the style sheet's font
        # The whole placeholder in view (UI audit UI-46), with room for the field's padding.
        self.path_edit.setMinimumWidth(self.path_edit.fontMetrics().horizontalAdvance(
            self.path_edit.placeholderText()) + 2 * SPACE["xl"])
        self.path_edit.textChanged.connect(self._on_path_changed)
        browse = QPushButton("Browse...")
        browse.clicked.connect(self._on_browse)
        path_row.addWidget(self.path_edit, 1)
        path_row.addWidget(browse)
        form.addRow("Program", path_row)
        self.hash_label = QLabel("")
        self.hash_label.setWordWrap(True)
        set_role(self.hash_label, role="mono", tone="secondary")
        form.addRow("SHA-256", self.hash_label)
        self.kind_label = QLabel("")
        self.kind_label.setWordWrap(True)
        set_role(self.kind_label, tone="secondary")
        form.addRow("Kind", self.kind_label)
        self._form = form
        self.transport_combo = ComboBox()
        for text, value in _TRANSPORTS:
            self.transport_combo.addItem(text, value)
        form.addRow("Link", self.transport_combo)
        self.deadline_spin = PreciseDoubleSpinBox()
        self.deadline_spin.setRange(0.0, 10000.0)  # [ms]
        self.deadline_spin.setDecimals(2)
        self.deadline_spin.setSuffix(" ms")
        self.deadline_spin.setSpecialValueText("None (wait for every step)")
        self.deadline_spin.setToolTip("An answer later than this counts as a dropped step; the previous commands "
                                      "stay in place.")
        form.addRow("Step deadline", self.deadline_spin)
        self.timeout_spin = PreciseDoubleSpinBox()
        self.timeout_spin.setRange(0.1, 600.0)  # [s]
        self.timeout_spin.setValue(10.0)  # [s]
        self.timeout_spin.setSuffix(" s")
        self.timeout_spin.setToolTip("With no answer at all for this long, the run stops with an error.")
        form.addRow("Step timeout", self.timeout_spin)
        # Stop early (review FSW-UX-15, slice SW-15): a long run that goes wrong in its first seconds ends there.
        self.stop_spin = PreciseDoubleSpinBox()
        self.stop_spin.setRange(0.0, 1e12)
        self.stop_spin.setDecimals(0)
        self.stop_spin.setSpecialValueText("Never (run to the end)")
        self.stop_spin.setToolTip("Stop at the first step where a |residual| is over this, in that signal's own "
                                  "unit. The run then ends as a failed run, with that step's inputs. 0: never.")
        form.addRow("Stop above", self.stop_spin)
        # Real-time pacing (idea I42-23, sil.pacing): each step held to this computer's clock.
        self.pace_spin = PreciseDoubleSpinBox()
        self.pace_spin.setRange(0.0, 1e6)
        self.pace_spin.setDecimals(3)
        self.pace_spin.setSuffix(" x real time")
        self.pace_spin.setSpecialValueText("As fast as the program answers")
        self.pace_spin.setToolTip("Hold each step to this computer's clock: 1 is real time, 2 twice as fast. A "
                                  "program that cannot keep up falls behind; the summary says how far. 0: no "
                                  "pacing.")
        form.addRow("Pace", self.pace_spin)
        # The run's messages as CCSDS packets for ground software on this computer (slice SW-21, sil.telemetry_link).
        telemetry_row = QHBoxLayout()
        self.telemetry_spin = SpinBox()
        self.telemetry_spin.setRange(0, 65535)
        self.telemetry_spin.setSpecialValueText("Off")
        self.telemetry_spin.setToolTip("A UDP port of this computer (127.0.0.1). The run sends its messages there as "
                                       "CCSDS space packets, for ground software such as Yamcs, COSMOS or Open MCT. "
                                       "icd.xtce.xml of the export describes them. 0: off.")
        self.telemetry_interval_spin = PreciseDoubleSpinBox()
        self.telemetry_interval_spin.setRange(0.0, 1e6)
        self.telemetry_interval_spin.setDecimals(3)
        self.telemetry_interval_spin.setValue(DEFAULT_INTERVAL_S)
        self.telemetry_interval_spin.setPrefix("every ")
        self.telemetry_interval_spin.setSuffix(" s")
        self.telemetry_interval_spin.setSpecialValueText("each step")
        self.telemetry_interval_spin.setToolTip("The simulated time between two sets of packets. 0: each step.")
        telemetry_row.addWidget(self.telemetry_spin, 1)
        telemetry_row.addWidget(self.telemetry_interval_spin, 1)
        form.addRow("Telemetry to UDP port", telemetry_row)
        # Debug mode (review FSW-UX-16, slice SW-07): no time limits, so the program can sit at a breakpoint;
        # the progress strip gives its process ID and the command to attach a debugger.
        self.debug_check = QCheckBox("No time limits, to stop the program at a breakpoint")
        self.debug_check.setToolTip("The run shows the program's process ID and how to attach a debugger. The "
                                    "step deadline and the step timeout do not apply, and the timing is not "
                                    "representative.")
        self.debug_check.toggled.connect(self._on_debug)
        form.addRow("Debug mode", self.debug_check)
        self.wrapper_edit = QLineEdit()
        self.wrapper_edit.setPlaceholderText("Optional, such as: xterm -e gdb --args")
        self.wrapper_edit.setToolTip("A command to start the program through: a debugger in a terminal window, "
                                     "or a checker such as valgrind. Empty: the program starts as it is, and you "
                                     "attach a debugger to its process ID.")
        form.addRow("Start through", self.wrapper_edit)
        # Checks of the user's own (FSW review slice SW-13): a Python test file run on the finished run.
        checks_row = QHBoxLayout()
        self.checks_edit = QLineEdit()
        self.checks_edit.setPlaceholderText("Optional: a Python file with test_<name>(sil) functions")
        self.checks_edit.setToolTip("After the run, each test_<name>(sil) function of this file is called with "
                                    "the run. The comparison shows which passed.")
        self.checks_edit.textChanged.connect(self._on_checks_changed)
        checks_browse = QPushButton("Browse...")
        checks_browse.clicked.connect(self._on_browse_checks)
        checks_row.addWidget(self.checks_edit, 1)
        checks_row.addWidget(checks_browse)
        form.addRow("Checks", checks_row)
        # The other spacecraft's programs in the same run (slice SW-25, gui.sil_others).
        folders = dict(others or {})
        self.other_programs = OtherPrograms(folders, default_program)
        self.other_programs.changed.connect(self._update_ok)
        form.addRow("Also fly", self.other_programs)
        form.setRowVisible(self.other_programs, bool(folders))
        layout.addLayout(form)

        self.consent_check = QCheckBox("I trust this program: it runs on this computer with my user's rights.")
        self.consent_check.toggled.connect(self._on_consent)
        layout.addWidget(self.consent_check)
        self.checks_consent = QCheckBox("I trust this test file: its Python code runs inside the app with my "
                                        "user's rights.")
        self.checks_consent.toggled.connect(lambda _checked: self._update_ok())
        self.checks_consent.setVisible(False)
        layout.addWidget(self.checks_consent)
        self.app_built_label = QLabel(_APP_BUILT)  # in place of the tick (FA8-5)
        self.app_built_label.setWordWrap(True)
        set_role(self.app_built_label, tone="secondary")
        self.app_built_label.setVisible(False)
        layout.addWidget(self.app_built_label)
        self._app_built = False
        self.problem_label = QLabel("")
        self.problem_label.setWordWrap(True)
        set_role(self.problem_label, tone="critical")
        layout.addWidget(self.problem_label)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.run_button = self.buttons.addButton("Run SIL", QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        program = default_program(export_folder)
        self._default_shown = str(program) if program is not None else ""  # the export's build, set by the form
        recalled = self._recall()
        if recalled is not None:
            program = recalled
        if program is not None:
            self.path_edit.setText(str(program))
        self._on_path_changed()
        self._on_debug(False)

    # -- remembered choices (review FSW-UX-14, slice SW-09) ---------------------------------------
    def _recall(self) -> Path | None:
        """Set the remembered link, deadline, timeout and wrapper; the
        remembered program when it is still a file, else None."""
        if not self._scenario_key:
            return None
        settings = _settings()
        settings.beginGroup(remembered_group(self._scenario_key, self._spacecraft_name))
        try:
            transport = settings.value("transport", "")
            index = self.transport_combo.findData(transport)
            if index >= 0:
                self.transport_combo.setCurrentIndex(index)
            for key, spin in (("deadline_ms", self.deadline_spin), ("step_timeout_s", self.timeout_spin),
                              ("stop_above", self.stop_spin), ("pace", self.pace_spin),
                              ("telemetry_interval_s", self.telemetry_interval_spin)):
                try:
                    value = float(settings.value(key, spin.value()))
                except (TypeError, ValueError):
                    continue
                spin.setValue(value)
            port = str(settings.value("telemetry_port", "0"))
            self.telemetry_spin.setValue(int(port) if port.isdigit() else 0)
            self.wrapper_edit.setText(str(settings.value("wrapper", "") or ""))
            self.checks_edit.setText(str(settings.value("checks", "") or ""))
            self.other_programs.set_text(str(settings.value("others", "") or ""))
            program = str(settings.value("program", "") or "")
        finally:
            settings.endGroup()
        if program and Path(program).is_file():
            self._remembered_program = program
            return Path(program)
        return None

    def remember(self) -> None:
        """Keep this form's program and options for the next SIL run of
        this scenario's spacecraft (Run calls it once the form is
        accepted). Debug mode and the ticks are not kept."""
        if not self._scenario_key or self._sha256 is None:
            return
        program = str(Path(self.path_edit.text().strip()).expanduser().resolve())
        settings = _settings()
        settings.beginGroup(remembered_group(self._scenario_key, self._spacecraft_name))
        settings.setValue("program", program)
        settings.setValue("transport", self.transport_combo.currentData())
        settings.setValue("deadline_ms", self.deadline_spin.value())
        settings.setValue("step_timeout_s", self.timeout_spin.value())
        settings.setValue("stop_above", self.stop_spin.value())
        settings.setValue("pace", self.pace_spin.value())
        settings.setValue("telemetry_port", self.telemetry_spin.value())
        settings.setValue("telemetry_interval_s", self.telemetry_interval_spin.value())
        settings.setValue("wrapper", self.wrapper_edit.text().strip())
        settings.setValue("checks", self.checks_edit.text().strip())
        settings.setValue("others", self.other_programs.to_text())
        settings.endGroup()
        settings.sync()
        self._remembered_program = program
        self._show_kind()

    def _show_kind(self) -> None:
        text = self.path_edit.text().strip()
        path = Path(text).expanduser() if text and self._sha256 is not None else None
        kind = program_kind(path, self._export_folder)
        if kind and self._remembered_program and text == self._remembered_program:
            kind += " Remembered from your last SIL run of this spacecraft."
        self.kind_label.setText(kind)
        self._form.setRowVisible(self.kind_label, bool(kind))

    def _on_debug(self, checked: bool) -> None:
        """Debug mode: the time limits do not apply (greyed); the wrapper
        field shows."""
        self.deadline_spin.setEnabled(not checked)
        self.timeout_spin.setEnabled(not checked)
        self._form.setRowVisible(self.wrapper_edit, checked)

    def wrapper(self) -> list[str]:
        """The "Start through" command as arguments; [] without debug mode
        or when empty. ValueError when it cannot be split (an open quote)."""
        text = self.wrapper_edit.text().strip()
        if not self.debug_check.isChecked() or not text:
            return []
        return shlex.split(text, posix=sys.platform != "win32")

    def _on_browse(self) -> None:
        start = self.path_edit.text().strip() or str(self._export_folder or file_places.home())
        chosen, _ = QFileDialog.getOpenFileName(self, "The flight-software program", start)
        if chosen:
            self.path_edit.setText(chosen)

    def _on_browse_checks(self) -> None:
        start = self.checks_edit.text().strip() or str(self._export_folder or file_places.home())
        chosen, _ = QFileDialog.getOpenFileName(self, "The test file", start, "Python files (*.py)")
        if chosen:
            self.checks_edit.setText(chosen)

    def _on_checks_changed(self) -> None:
        """A changed test file needs the tick again: the user agreed to the
        file they saw."""
        self.checks_consent.setChecked(False)
        self.checks_consent.setVisible(bool(self.checks_edit.text().strip()))
        self._update_ok()

    def test_files(self) -> tuple[str, ...]:
        """The test file to run on the finished run, or none."""
        text = self.checks_edit.text().strip()
        return (str(Path(text).expanduser().resolve()),) if text else ()

    def _checks_refusal(self) -> str:
        """Why the test file stops Run, or ""."""
        text = self.checks_edit.text().strip()
        if not text:
            return ""
        if not Path(text).expanduser().is_file():
            self.checks_edit.setFocus()
            return f"\"Checks\": {text} is not a file. Choose the test file again, or clear the field."
        if not self.checks_consent.isChecked():
            self.checks_consent.setFocus()
            return "Tick that you trust the test file: its Python code runs inside the app."
        return ""

    def _on_path_changed(self) -> None:
        from ..sil.contract import SilError
        from ..sil.runner import check_binary, file_sha256

        self._sha256 = None
        self._rebuilt = False
        set_role(self.problem_label, tone="critical")
        self.consent_check.setChecked(False)  # a new program needs a new consent
        text = self.path_edit.text().strip()
        if not text:  # nothing typed or chosen yet: Run SIL stays off, and nothing is wrong (UI audit UI-46)
            self.hash_label.setText("")
            self.problem_label.setText("")
        else:
            try:
                path = check_binary(text)
                self._sha256 = file_sha256(path)
                self._hashed_time = _file_time(path)
            except (SilError, OSError) as exc:
                self.hash_label.setText("")
                self.problem_label.setText(str(exc))
            else:
                self.hash_label.setText(self._sha256)
                self.hash_label.setToolTip(str(path))
                self.problem_label.setText("")
        self._set_app_built()
        self._form.setRowVisible(self.hash_label, bool(self.hash_label.text()))  # no empty SHA-256 row
        self.problem_label.setVisible(bool(self.problem_label.text()))
        self._show_kind()
        self._watch()
        self._update_ok()

    def _set_app_built(self) -> None:
        """Whether the program shown is the app's own build: then the tick
        gives way to a line that says so."""
        from ..fil.build import built_by_app

        text = self.path_edit.text().strip()
        self._app_built = self._sha256 is not None and built_by_app(Path(text).expanduser() if text else None)
        self.consent_check.setVisible(not self._app_built)
        self.app_built_label.setVisible(self._app_built)

    def consented(self) -> bool:
        """The program may run: the app built it, or the user ticked it."""
        return self._app_built or self.consent_check.isChecked()

    def _on_consent(self, checked: bool) -> None:
        if checked and self._rebuilt:  # the rebuild is confirmed: its note has done its job
            self._rebuilt = False
            self.problem_label.setText("")
            self.problem_label.setVisible(False)
        self._update_ok()

    # -- a rebuilt or newly built program (review FSW-UX-01, -03) ---------------------------------
    def _watch(self) -> None:
        """Watch the export folder, its build folder and the program, as
        they are now (a build creates and replaces them)."""
        wanted = []
        if self._export_folder is not None:
            wanted += [self._export_folder, self._export_folder / "build"]
        text = self.path_edit.text().strip()
        if text:
            program = Path(text).expanduser()
            wanted += [program.parent, program]
        paths = sorted({str(p) for p in wanted if p.exists()})
        old = self._watcher.files() + self._watcher.directories()
        if old:
            self._watcher.removePaths(old)
        if paths:
            self._watcher.addPaths(paths)

    def _on_watched(self) -> None:
        self._watch()
        if self.isVisible():  # a hidden page looks again when it is shown
            self.refresh_program()

    def set_export_folder(self, export_folder: Path | None) -> None:
        """The spacecraft's export folder changed (exported elsewhere): its
        build is the program when none is chosen, or the old one was the
        old export's build."""
        if export_folder == self._export_folder:
            return
        old_default = default_program(self._export_folder)
        self._export_folder = export_folder
        text = self.path_edit.text().strip()
        if not text or (old_default is not None and Path(text) == old_default):
            program = default_program(export_folder)
            self._default_shown = str(program) if program is not None else ""
            self.path_edit.setText(str(program) if program is not None else "")
        self._watch()

    def refresh_program(self) -> None:
        """Look again: the export's build when no program is chosen yet; a
        rebuild of the chosen one (:meth:`recheck`)."""
        text = self.path_edit.text().strip()
        program = default_program(self._export_folder)
        if not text or (self._default_shown and text == self._default_shown and program is not None
                        and str(program) != text):
            # Nothing chosen, or the form shows the export's build and a newer one exists (Build on the card).
            if program is not None:
                self._default_shown = str(program)
                self.path_edit.setText(str(program))
            return
        self.recheck()

    def recheck(self) -> str:
        """Hash the program again. "" when it is the one hashed before;
        otherwise the form says what changed, clears the tick, and the
        same text is returned. A rebuild shows its new SHA-256 and needs a
        new tick; it never sends the user to start again."""
        from ..sil.contract import SilError
        from ..sil.runner import check_binary, file_sha256

        text = self.path_edit.text().strip()
        if not text:
            return ""
        try:
            path = check_binary(text)
            sha256 = file_sha256(path)
        except (SilError, OSError):
            had = self._sha256 is not None
            self._on_path_changed()  # names the problem; Run SIL off
            return self.problem_label.text() if had else ""
        if self._sha256 is None:
            self._on_path_changed()  # it can be run now (built, or made executable)
            return ""
        if sha256 == self._sha256:
            return ""
        before, self._hashed_time = self._hashed_time, _file_time(path)
        self._sha256 = sha256
        self.hash_label.setText(sha256)
        self.hash_label.setToolTip(str(path))
        self._form.setRowVisible(self.hash_label, True)
        self.consent_check.setChecked(False)  # a new build needs a new consent
        self._set_app_built()
        if self._app_built:
            note = (f"Rebuilt in the app: the program changed at {self._hashed_time} (the build of {before} was "
                    "shown). The new build is the app's own, so it needs no tick.")
        else:
            note = (f"Rebuilt: the program changed at {self._hashed_time} (you ticked the build of {before}). "
                    "Check its new SHA-256 and tick that you trust this build to run it.")
        self._rebuilt = not self._app_built
        set_role(self.problem_label, tone="caution")
        self.problem_label.setText(note)
        self.problem_label.setVisible(True)
        self._update_ok()
        return note

    def refusal(self) -> str:
        """Why Run cannot start this program now, one reason per case
        with what to do (review FSW-UX-04), or "". Hashes the program
        again first (:meth:`recheck`), and puts the focus where the user
        acts."""
        if not self.path_edit.text().strip():
            self.path_edit.setFocus()
            if self._export_folder is None:
                return (f"No program chosen: export {self._spacecraft_name}'s flight software on Software › "
                        "Projects and build it, or choose a program with Browse... beside Program.")
            return (f"Not built yet: press Build on {self._spacecraft_name}'s card in Software › Projects, or build "
                    f"the export in {self._export_folder / 'build'} ({_MANUAL_SECTION}), or choose a program with "
                    "Browse... beside Program. The page finds the build by itself.")
        changed = self.recheck()
        if changed and self._rebuilt:
            self.consent_check.setFocus()
            return changed
        if self._sha256 is None:
            self.path_edit.setFocus()
            return _sentence_end(f"The program cannot be run: {self.problem_label.text()}")
        if not self.consented():
            self.consent_check.setFocus()
            return _TICK_REASON
        try:
            wrapper = self.wrapper()
        except ValueError as exc:
            self.wrapper_edit.setFocus()
            return f"\"Start through\" cannot be read ({exc}): check its quotes."
        if wrapper and shutil.which(wrapper[0]) is None:
            self.wrapper_edit.setFocus()
            return f"\"Start through\": {wrapper[0]} was not found. Give its full path, or install it."
        return self._checks_refusal() or self.other_programs.refusal()

    def _update_ok(self) -> None:
        checks_agreed = not self.checks_edit.text().strip() or self.checks_consent.isChecked()
        self.run_button.setEnabled(self._sha256 is not None and self.consented() and checks_agreed)

    def to_options(self):
        from ..sil.runner import SilOptions
        from ..sil.session import Timeouts
        from ..sil.telemetry_link import TelemetryLink

        deadline_ms = self.deadline_spin.value()
        timeouts = Timeouts(step_s=self.timeout_spin.value(), deadline_s=deadline_ms * 1e-3 if deadline_ms else None)
        try:
            wrapper = self.wrapper()
        except ValueError:
            wrapper = []  # refusal() has said why; Run does not start
        stop_above = self.stop_spin.value()
        pace = self.pace_spin.value()
        port = self.telemetry_spin.value()
        telemetry = TelemetryLink(port, self.telemetry_interval_spin.value()) if port else None
        return SilOptions(str(Path(self.path_edit.text().strip()).expanduser().resolve()), timeouts,
                          self.transport_combo.currentData(), expected_sha256=self._sha256,
                          debug=self.debug_check.isChecked(), wrapper=wrapper,
                          stop_above=stop_above if stop_above > 0.0 else None, test_files=self.test_files(),
                          pace=pace if pace >= 1e-3 else None, telemetry=telemetry, others=self.other_programs.programs())
