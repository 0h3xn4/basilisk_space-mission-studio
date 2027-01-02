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
"""The New Firmware Test wizard (slice FIL-10, decisions FW-1 to FW-7):
the four steps of design section 5.2, in one modal dialog (a multi-step
wizard is the one place for a modal dialog).

1. **What to test**: the attitude flight software of a spacecraft (an
   empty one, or a complete one in C), its control law, the
   reaction wheel interface for its wheels, the magnetorquer interface for
   its torque rods, or the thruster valve interface for its thrusters
   (:func:`..fil.starter.choices`).
2. **Your code**: the folder, the ``.c`` and ``.h`` files in it, and
   **Create Starter Files** (never over a file that is there).
3. **Entry functions and flags**: the names the glue calls, include
   folders, defines and the C standard.
4. **Review**: what the project will be, the compiler, and the trust
   text (design section 12.3); **Create** adds the project.

The model is :mod:`..fil.starter`; this dialog only shows and asks. The
spacecraft's ports (the attitude starter) and the compiler are looked up
in workers.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from . import file_places
from .background_threads import start_detached
from .data_table import DataTable, Row
from .run_worker import failure_text
from .theme import set_role
from .value_sheet import ValueSheet
from .widgets import ComboBox

STEPS = ("What to test", "Your code", "Entry functions and flags", "Review")
TRUST_TEXT = ("The code runs on this computer with your rights. The app isolates the process and limits its memory, "
              "but it does not stop the code from reading or writing your files. Build only code that you trust.")


class PortsJob(QThread):
    """The spacecraft's flight-software ports, for the attitude starter (a short Basilisk run)."""

    done = Signal(object)  # the capture, or the reason as text

    def __init__(self, scenario, spacecraft: str) -> None:
        super().__init__()
        self.scenario, self.spacecraft = scenario, spacecraft

    def run(self) -> None:
        from ..fil.attitude import ports
        from ..fil.project import ProjectError

        try:
            self.done.emit(ports(self.scenario, self.spacecraft))
        except (ProjectError, ImportError) as exc:
            self.done.emit(str(exc))
        except Exception as exc:  # noqa: BLE001 -- such as reference data that is not installed: said, never a crashed thread
            self.done.emit(failure_text(exc))


def starter_note(scenario, choice, folder: Path, capture) -> str:
    """Writes the starter files of ``choice`` into ``folder`` and says what was done. ``capture``: the
    spacecraft's ports, the reason why there are none, or None for a device."""
    from ..fil.starter import starter_files, write_starter

    if isinstance(capture, str):
        return f"No starter files: {capture}"
    try:
        written, kept = write_starter(folder, starter_files(choice, capture, scenario))
    except (OSError, ValueError) as exc:
        return f"No starter files: {exc}"
    parts = [f"Wrote {', '.join(written)}." if written else "Wrote nothing."]
    if kept:
        parts.append(f"Kept {', '.join(kept)} as it was." if len(kept) == 1 else f"Kept {', '.join(kept)} as they were.")
    return " ".join(parts)


class _CompilerJob(QThread):
    """The compiler a build would use (Settings › Firmware's choice, else the first that works)."""

    done = Signal(str)

    def run(self) -> None:
        from ..fil.compilers import find_compilers

        finding = find_compilers()
        self.done.emit(f"{finding.selected.name} {finding.selected.version}".strip() if finding.selected is not None
                       else f"none: {finding.summary}")


def parse_defines(text: str) -> dict:
    """``NAME=value, NAME`` as the project's defines ("" defines NAME alone)."""
    found = {}
    for part in (p.strip() for p in text.split(",")):
        if part:
            name, _, value = part.partition("=")
            found[name.strip()] = value.strip()
    return found


class FirmwareWizard(QDialog):
    """New Firmware Test (module docstring). After **Create**,
    :attr:`section` is the scenario's firmware section with the new
    project, :attr:`project` the project."""

    def __init__(self, scenario, scenario_path, parent: QWidget | None = None, pick: tuple | None = None) -> None:
        """``pick``: the (spacecraft, interface kind) to start with; its step is then done."""
        from ..fil.starter import choices

        super().__init__(parent)
        self.setWindowTitle("New Firmware Test")
        self.scenario, self.scenario_path = scenario, Path(scenario_path) if scenario_path else None
        self.choices = choices(scenario) if scenario is not None else []
        self.section = self.project = None
        self._jobs: list[QThread] = []
        self._compiler = ""
        layout = QVBoxLayout(self)
        self.step_label = set_role(QLabel(""), role="heading")
        layout.addWidget(self.step_label)
        self.stack = QStackedWidget()
        for page in (self._step_choice(), self._step_code(), self._step_entry(), self._step_review()):
            self.stack.addWidget(page)
        layout.addWidget(self.stack, 1)
        self.problem = set_role(QLabel(""), tone="critical")
        self.problem.setWordWrap(True)
        layout.addWidget(self.problem)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.back_button = QPushButton("Back")
        self.back_button.clicked.connect(lambda: self.go(self.stack.currentIndex() - 1))
        self.next_button = QPushButton("Next")
        self.next_button.clicked.connect(lambda: self.go(self.stack.currentIndex() + 1))
        self.create_button = QPushButton("Create")
        self.create_button.clicked.connect(self.create)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        for button in (self.back_button, self.next_button, self.create_button, cancel):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.resize(720, 520)
        first = next((k for k, c in enumerate(self.choices) if (c.spacecraft, c.kind) == pick), None)
        if first is not None:
            self.choice_list.setCurrentRow(first)
            if self.scenario_path is not None:
                self.folder_edit.setText(self.choices[first].kind)
        self.go(0 if first is None else 1)

    # ------------------------------------------------------------------ steps

    def _step_choice(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        self.choice_list = QListWidget()
        self.choice_list.addItems([c.label for c in self.choices])
        if self.choices:
            self.choice_list.setCurrentRow(0)
        self.choice_list.currentRowChanged.connect(lambda _row: self._update())
        column.addWidget(self.choice_list, 1)
        self.choice_empty = set_role(QLabel("This scenario has nothing to test yet. Give a spacecraft a reaction "
                                            "wheel, torque rods, thrusters, or flight software that the export "
                                            "can write."),
                                     tone="secondary")
        self.choice_empty.setWordWrap(True)
        self.choice_empty.setVisible(not self.choices)
        column.addWidget(self.choice_empty)
        self.choice_note = set_role(QLabel(""), tone="secondary")
        self.choice_note.setWordWrap(True)
        column.addWidget(self.choice_note)
        return page

    def _step_code(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        row = QHBoxLayout()
        self.folder_edit = QLineEdit()
        self.folder_edit.setPlaceholderText("The folder of your C files")
        self.folder_edit.textChanged.connect(lambda _text: self._show_files())
        browse = QPushButton("Browse...")
        browse.clicked.connect(self._on_browse)
        row.addWidget(self.folder_edit, 1)
        row.addWidget(browse)
        column.addLayout(row)
        self.files_label = set_role(QLabel(""), tone="secondary")
        column.addWidget(self.files_label)
        self.files = DataTable("No C files in the folder yet. Create Starter Files writes files that build.",
                               action="Create Starter Files")
        self.files.action_requested.connect(self.create_starter)
        column.addWidget(self.files, 1)
        self.starter_button = QPushButton("Create Starter Files")
        self.starter_button.setToolTip("Write the interface header, a stub that builds and a read-me file. A file "
                                       "that is there already is kept as it is.")
        self.starter_button.clicked.connect(self.create_starter)
        column.addWidget(self.starter_button)
        self.starter_note = set_role(QLabel(""), tone="secondary")
        self.starter_note.setWordWrap(True)
        column.addWidget(self.starter_note)
        return page

    def _step_entry(self) -> QWidget:
        from ..schema.firmware import C_STANDARDS

        page = QWidget()
        form = QFormLayout(page)
        self.name_edit = QLineEdit()
        form.addRow("Name", self.name_edit)
        self.entry_edits = [QLineEdit() for _ in range(3)]
        for label, edit in zip(("Init function", "Reset function", "Step function"), self.entry_edits, strict=True):
            form.addRow(label, edit)
        self.entry_note = set_role(QLabel(""), tone="secondary")
        self.entry_note.setWordWrap(True)
        form.addRow(self.entry_note)
        self.include_edit = QLineEdit()
        self.include_edit.setPlaceholderText("Folders in yours, such as: include, lib/inc")
        form.addRow("Include folders", self.include_edit)
        self.defines_edit = QLineEdit()
        self.defines_edit.setPlaceholderText("Such as: BOARD=2, USE_FLOAT")
        form.addRow("Defines", self.defines_edit)
        self.standard_combo = ComboBox()
        self.standard_combo.addItems(list(C_STANDARDS))
        self.standard_combo.setCurrentText("c11")
        form.addRow("C standard", self.standard_combo)
        return page

    def _step_review(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        self.review = ValueSheet("The new project")
        column.addWidget(self.review)
        trust = set_role(QLabel(TRUST_TEXT), tone="caution")
        trust.setWordWrap(True)
        column.addWidget(trust)
        column.addStretch(1)
        return page

    # ------------------------------------------------------------------ moving

    def choice(self):
        row = self.choice_list.currentRow()
        return self.choices[row] if 0 <= row < len(self.choices) else None

    def folder(self) -> Path | None:
        text = self.folder_edit.text().strip()
        if not text:
            return None
        path = Path(text).expanduser()
        if not path.is_absolute() and self.scenario_path is not None:
            path = self.scenario_path.parent / path
        return path

    def go(self, index: int) -> None:
        """Show step ``index`` (0 to 3), once the steps before it are done."""
        index = max(0, min(index, len(STEPS) - 1))
        if index > self.stack.currentIndex() and self._refusal(self.stack.currentIndex()):
            self.problem.setText(self._refusal(self.stack.currentIndex()))
            return
        self.problem.setText("")
        self.stack.setCurrentIndex(index)
        self.step_label.setText(f"Step {index + 1} of {len(STEPS)}: {STEPS[index]}")
        if index == 2:
            self._show_entry_defaults()
        if index == 3:
            self._show_review()
        self._update()

    def _refusal(self, step: int) -> str:
        if step == 0 and self.choice() is None:
            return "Choose what to test."
        if step == 1 and self.folder() is None:
            return "Choose the folder of your C files."
        return ""

    def _update(self) -> None:
        index = self.stack.currentIndex()
        self.back_button.setEnabled(index > 0)
        self.next_button.setVisible(index < len(STEPS) - 1)
        self.create_button.setVisible(index == len(STEPS) - 1)
        self.next_button.setEnabled(bool(self.choices))
        self.choice_note.setText(self._about_choice())
        self.choice_note.setVisible(bool(self.choice_note.text()))

    def _about_choice(self) -> str:
        """What the starter files of the attitude flight software do, and what a complete one needs."""
        from ..fil.starter import missing_for_complete
        from ..schema.firmware import ATTITUDE_FSW

        choice = self.choice()
        if choice is None or choice.kind != ATTITUDE_FSW:
            return ""
        if choice.starter:
            return ("Its starter files are a flight software that flies the spacecraft: an attitude filter, a detumble, "
                    "a safe mode and Earth pointing, for you to read and change.")
        missing = missing_for_complete(self.scenario, choice.spacecraft)
        return (f"Its starter files do nothing yet. For a complete flight software in C, {choice.spacecraft} also needs "
                f"{' and '.join(missing)}." if missing else "Its starter files do nothing yet: you write the flight software.")

    def _on_browse(self) -> None:
        start = str(self.scenario_path.parent) if self.scenario_path is not None else str(file_places.home())
        chosen = QFileDialog.getExistingDirectory(self, "The folder of your C files", start)
        if chosen:
            self.folder_edit.setText(chosen)

    def _show_files(self) -> None:
        from ..fil.starter import code_files

        folder = self.folder()
        found = code_files(folder) if folder is not None else []
        self.files.set_table(("File", "Size [B]"), [Row((name, str(size)), keys=(name, size)) for name, size in found],
                             numeric=(1,))
        total = sum(size for _name, size in found)
        self.files_label.setText(f"{len(found)} C files, {total} bytes." if found else "")
        self.starter_button.setEnabled(folder is not None)

    def create_starter(self) -> None:
        """Create Starter Files: for a device at once; the attitude flight
        software first reads the spacecraft's ports in a worker."""
        choice, folder = self.choice(), self.folder()
        if choice is None or folder is None:
            self.problem.setText("Choose what to test and the folder first.")
            return
        if not choice.is_attitude:
            self._write_starter(None)
            return
        self.starter_button.setEnabled(False)
        self.starter_note.setText("Reading the spacecraft's ports...")
        job = PortsJob(self.scenario, choice.spacecraft)
        job.done.connect(self._write_starter)
        self._jobs.append(job)
        start_detached(job)

    def _write_starter(self, capture) -> None:
        self.starter_button.setEnabled(True)
        self.starter_note.setText(starter_note(self.scenario, self.choice(), self.folder(), capture))
        self._show_files()

    def _show_entry_defaults(self) -> None:
        choice = self.choice()
        if not self.name_edit.text().strip() and choice is not None:
            self.name_edit.setText(choice.label)
        attitude = choice is not None and choice.is_attitude
        for edit, which in zip(self.entry_edits, ("init", "reset", "step"), strict=True):
            edit.setEnabled(not attitude)
            if attitude:
                law = {"init": "control_law_init", "reset": "", "step": "control_law_step"}
                edit.setPlaceholderText(law[which] if choice.is_control_law else f"fsw_{which}")
            else:
                from ..fil.interfaces import get

                edit.setPlaceholderText(get(choice.kind, choice.version).entry(which))
        self.entry_note.setText("The control law defines control_law_init and control_law_step itself, as control_law.h "
                                "says." if choice is not None and choice.is_control_law else
                                "The attitude flight software defines fsw_init, fsw_reset and fsw_step itself, as "
                                "the export's fsw_adapter.c does." if attitude else
                                "Empty: the interface's own names. Name your own functions to have the glue call "
                                "them.")

    def _entry(self) -> tuple[str, str, str]:
        return tuple(edit.text().strip() if edit.isEnabled() else "" for edit in self.entry_edits)

    def _show_review(self) -> None:
        from ..fil.starter import code_files

        choice, folder = self.choice(), self.folder()
        rate = "-"
        if choice is not None and not choice.is_attitude:
            from ..schema.firmware import INTERFACE_FACTS

            rate = f"{INTERFACE_FACTS[f"{choice.kind}.v{choice.version}"].default_rate_hz:g}"
        self.review.set_rows([
            ("Interface", choice.label if choice is not None else "-", ""),
            ("Rate", rate, "" if rate == "-" else "Hz"),
            ("Folder", str(folder) if folder is not None else "-", ""),
            ("C files", str(len(code_files(folder))) if folder is not None else "0", ""),
            ("Entry functions", ", ".join(n for n in self._entry() if n) or "the defaults", ""),
            ("C standard", self.standard_combo.currentText(), ""), ("Warnings", "embedded", ""),
            ("Compiler", self._compiler or "looking...", "")])
        if not self._compiler:
            job = _CompilerJob()
            job.done.connect(self._on_compiler)
            self._jobs.append(job)
            start_detached(job)

    def _on_compiler(self, text: str) -> None:
        self._compiler = text
        if self.stack.currentIndex() == 3:
            self._show_review()

    def create(self) -> bool:
        """Create: the project goes into :attr:`section`, or the reason shows."""
        from ..fil.starter import new_project
        from ..schema.scenario import ScenarioValidationError

        choice, folder = self.choice(), self.folder()
        if choice is None or folder is None:
            self.problem.setText("Choose what to test and the folder first.")
            return False
        includes = tuple(p.strip() for p in self.include_edit.text().split(",") if p.strip())
        try:
            self.section, self.project = new_project(
                self.scenario, self.scenario_path, choice, folder, name=self.name_edit.text().strip(),
                entry=self._entry(), include_dirs=includes, defines=parse_defines(self.defines_edit.text()),
                c_standard=self.standard_combo.currentText())
        except ScenarioValidationError as exc:
            self.problem.setText(str(exc))
            return False
        self.accept()
        return True

    def wait(self) -> None:
        """Until the workers end (tests)."""
        for job in self._jobs:
            job.wait()
