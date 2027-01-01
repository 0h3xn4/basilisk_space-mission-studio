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
"""Forms for the firmware section's values that only the scenario file
held before (the owner's rule of 2026-11-29: every feature works from the
app; ``docs/reference/feature-access.md``; decisions FE-1..6).

* :class:`ProjectEditor` is the Setup tab of Software › Firmware: the
  selected project's build settings, its bus, its plant values and its own
  test cases with their criteria, faults, profile and dispersions.
* :class:`SilEditor` is Software › SIL criteria: what each spacecraft's
  SIL runs are judged on, the faults they run with and the commands
  their programs get.

Both are pages, not dialogs (FE-1). An edit stays in the form until
Apply, which checks the whole section as Validate does and hands it on
(``section_changed``: the window gives it to the Scenario editor, one Undo
step). A value that is refused is shown under the form with its place, and
the scenario does not change. The forms write the fields the file already
has, so neither the file format nor a result changes (FE-2). They are
plain tables on purpose: the interface is rebuilt in C++ after 2.33.0.
"""

from __future__ import annotations

import copy
import dataclasses

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from ..schema import firmware as fw
from .firmware_wizard import parse_defines
from .record_table import RecordTable
from .theme import SPACE, set_role
from .units import typed_number
from .widgets import ComboBox, SpinBox, connect_while_alive, finish_form

SECTION = "firmware"  # a refused cell's place starts with it

CASE_COLUMNS = [("id", "Case", "s"), ("title", "Title", "s"), ("requirement", "Requirement", "s"),
                ("kind", "Kind", "s"), ("duration_s", "Duration [s]", "f"), ("initial_speed", "Start speed", "f"),
                ("initial_speed_scale", "Start speed scale", "s"), ("runs", "Runs", "i"), ("seed", "Seed", "i?"),
                ("between_runs", "Between runs", "s")]
CRITERION_COLUMNS = [("metric", "Metric", "s"), ("signal", "Signal", "s"), ("comparator", "Test", "s"),
                     ("limit", "Limit", "f"), ("unit", "Unit", "s"), ("scale", "Scale", "s"),
                     ("window", "Window [s]", "R?"), ("options", "Options", "D")]
FAULT_COLUMNS = [("kind", "Fault", "s"), ("start_s", "Start [s]", "f"), ("end_s", "End [s]", "f?"),
                 ("value", "Value", "f"), ("signal", "Bit flip input", "s"), ("bit", "Bit", "i"),
                 ("unit", "Unit number", "i?")]
SEGMENT_COLUMNS = [("signal", "Input", "s"), ("kind", "Shape", "s"), ("start_s", "Start [s]", "f"),
                   ("end_s", "End [s]", "f?"), ("value", "Value", "f"), ("start_value", "Start value", "f"),
                   ("amplitude", "Amplitude", "f"), ("frequency_hz", "Frequency [Hz]", "f"),
                   ("phase_deg", "Phase [deg]", "f"), ("scale", "Scale", "s")]
DISPERSION_COLUMNS = [("parameter", "Parameter", "s"), ("kind", "Spread", "s"),
                      ("std_deviation", "Standard deviation", "f?"), ("bounds", "Bounds", "R?")]
PLANT_COLUMNS = [("name", "Parameter", "c"), ("default", "Default", "c"), ("value", "Value", "f?")]
SIL_CRITERION_COLUMNS = [c for c in CRITERION_COLUMNS if c[0] != "scale"]  # a SIL criterion has no scale
SIL_FAULT_COLUMNS = [("kind", "Fault", "s"), ("signal", "Signal", "s"), ("start_s", "Start [s]", "f"),
                     ("end_s", "End [s]", "f?"), ("value", "Value", "f"), ("steps", "Delay steps", "i"),
                     ("seed", "Seed", "i")]
SIL_COMMAND_COLUMNS = [("time_s", "Time [s]", "f"), ("name", "Command", "s"), ("arguments", "Numbers", "A")]
_NO_BUS = "None (one struct)"
#: A case's lists, each a table under the cases: (field, heading, record, columns, a new row).
CASE_LISTS = (
    ("criteria", "Criteria", fw.CriterionConfig, CRITERION_COLUMNS,
     lambda: fw.CriterionConfig(metric="max_abs", signal="", comparator="<=", limit=0.0)),
    ("faults", "Faults", fw.BenchFault, FAULT_COLUMNS, lambda: fw.BenchFault(kind="bit_flip")),
    ("profile", "Profile", fw.SegmentConfig, SEGMENT_COLUMNS, lambda: fw.SegmentConfig(signal="", kind="hold")),
    ("dispersions", "Dispersions", fw.DispersionSpec, DISPERSION_COLUMNS,
     lambda: fw.DispersionSpec(parameter="", kind="normal", std_deviation=0.0)),
)


def _heading(text: str) -> QLabel:
    return set_role(QLabel(text), role="heading")


def _note(text: str) -> QLabel:
    label = set_role(QLabel(text), tone="secondary")
    label.setWordWrap(True)
    return label


class WaitingBody(QWidget):
    """What a page shows for a scenario, below the line that says what the
    page waits for while there is none to show. The line stays readable:
    only the body is off."""

    def __init__(self, page: QWidget) -> None:
        super().__init__(page)
        self.waits = _note("")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["md"])
        layout.addWidget(self.waits)
        layout.addWidget(self, 1)

    def set_on(self, on: bool, waits_for: str = "This page waits for a scenario without errors. A new scenario needs a "
               "spacecraft first: Scenario › Spacecraft, Add. The Problems panel lists what is missing.") -> None:
        self.setEnabled(on)
        self.waits.setText(waits_for)
        self.waits.setVisible(not on)


class RecordList(QWidget):
    """A heading, a :class:`.record_table.RecordTable` and its Add and
    Remove buttons. ``new_record()`` gives the row Add adds."""

    def __init__(self, title: str, cls, columns, new_record, noun: str, parent: QWidget | None = None,
                 section: str = SECTION) -> None:
        """``new_record`` None: the owner connects Add and Remove itself. ``section``: what the place of a
        refused cell starts with."""
        super().__init__(parent)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        column.addWidget(_heading(title))
        self.table = RecordTable(cls, columns, [], section=section)
        self.table.setAccessibleName(title)
        column.addWidget(self.table)
        self.add_button = QPushButton(f"Add {noun}")
        self.remove_button = QPushButton(f"Remove {noun}")
        self.remove_button.setToolTip("Remove the selected row.")
        if new_record is not None:
            self.add_button.clicked.connect(lambda _checked=False: self.table.add_record(new_record()))
            self.remove_button.clicked.connect(lambda _checked=False: self.table.remove_current())
        self.buttons = QHBoxLayout()
        self.buttons.addWidget(self.add_button)
        self.buttons.addWidget(self.remove_button)
        self.buttons.addStretch(1)
        column.addLayout(self.buttons)

    def choices(self, name: str, values) -> None:
        """Column ``name`` offers ``values()`` (a function: the values can follow the project)."""
        self.table.set_choices(name, lambda _row: list(values()))


class _ApplyBar(QWidget):
    """Apply, Revert and the line that tells what Apply found."""

    def __init__(self, apply_tip: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.message = _note("")
        row.addWidget(self.message, 1)
        self.revert_button = QPushButton("Revert")
        self.revert_button.setToolTip("Show the values the scenario has again: the edits not applied are lost.")
        self.apply_button = QPushButton("Apply")
        self.apply_button.setToolTip(apply_tip)
        row.addWidget(self.revert_button)
        row.addWidget(self.apply_button)

    def say(self, text: str, refused: bool = False) -> None:
        self.message.setText(text)
        set_role(self.message, tone="critical" if refused else "secondary")


def _scrolled(body: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QScrollArea.Shape.NoFrame)
    area.setWidget(body)
    return area


def _with_section(scenario, section):
    """A shallow copy of ``scenario`` holding ``section`` (to check it)."""
    trial = copy.copy(scenario)
    trial.firmware = section
    return trial


# ---- the project's values ----------------------------------------------------------------------------------------

def _words(text: str) -> list[str]:
    """The items of a comma list."""
    return [part.strip() for part in text.split(",") if part.strip()]


def defines_text(defines: dict) -> str:
    """``{"A": "1", "B": ""}`` as "A=1, B"."""
    return ", ".join(name if value == "" else f"{name}={value}" for name, value in defines.items())


def read_plant(names: list[str], texts: list[str], kind: type, where: str) -> dict:
    """The plant values typed (a blank cell keeps the default), each a
    whole number where the default is one."""
    defaults = {f.name: f.default for f in dataclasses.fields(kind)}
    plant = {}
    for name, text in zip(names, texts):
        if not text.strip():
            continue
        try:
            plant[name] = int(text) if isinstance(defaults.get(name), int) else float(text)
        except ValueError:
            raise ValueError(f"{SECTION}.{where}.plant.{name}: {text.strip()!r} is not a number") from None
    return plant


class ProjectEditor(QWidget):
    """Software › Firmware › Setup (module docstring). ``section_changed``
    gives the whole firmware section with the project as edited."""

    section_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._project = None  # the project as the scenario has it (the form shows it until Apply)
        self._details: list[dict] = []  # per case row: each list's rows of cell texts
        self._shown_case = -1
        self._plant_names: list[str] = []
        body = QWidget()
        column = QVBoxLayout(body)
        column.setSpacing(SPACE["md"])
        column.addWidget(_note("The project's build settings, bus, plant values and own test cases. Apply checks "
                               "them and puts them into the scenario; Undo takes them back."))
        column.addWidget(_heading("Source and build"))
        column.addWidget(self._build_form())
        column.addWidget(_heading("Bus"))
        column.addWidget(self._bus_form())
        column.addWidget(_heading("Plant values"))
        self.plant_note = _note("A blank value is the default.")
        column.addWidget(self.plant_note)
        self.plant = RecordTable(dict, PLANT_COLUMNS, [], fixed_rows=True, section=SECTION)
        self.plant.setAccessibleName("Plant values")
        column.addWidget(self.plant)
        column.addWidget(self._cases_part())
        column.addStretch(1)
        finish_form(body)  # the app's field widths and one label column (UI audit UI-26)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_scrolled(body), 1)
        self.bar = _ApplyBar("Check the values and put them into the scenario (Undo takes them back).")
        self.bar.apply_button.clicked.connect(self.apply)
        self.bar.revert_button.clicked.connect(self.revert)
        layout.addWidget(self.bar)
        self.set_project(None, None)

    # ------------------------------------------------------------------ layout

    def _build_form(self) -> QWidget:
        box = QWidget()
        form = QFormLayout(box)
        self.name = QLineEdit()
        self.rate = QLineEdit()
        self.rate.setPlaceholderText("the interface's own rate")
        self.folder = QLineEdit()
        self.folder.setToolTip("Relative to the scenario file's folder, or a whole path.")
        self.include = QLineEdit()
        self.exclude = QLineEdit()
        self.exclude.setPlaceholderText("tests/**")
        self.entry = {which: QLineEdit() for which in ("init", "reset", "step", "parse")}
        for which, edit in self.entry.items():
            edit.setPlaceholderText("the generated decoder" if which == "parse" else "the interface's own name")
        self.c_standard = ComboBox()
        self.c_standard.addItems(list(fw.C_STANDARDS))
        self.warnings = ComboBox()
        self.warnings.addItems(list(fw.WARNING_PROFILES))
        self.warnings_as_errors = QCheckBox("Warnings stop the build")
        self.defines = QLineEdit()
        self.defines.setPlaceholderText("NAME=value, NAME")
        self.include_dirs = QLineEdit()
        self.include_dirs.setPlaceholderText("include, lib/include")
        self.extra_flags = QLineEdit()
        self.extra_flags.setPlaceholderText("-DEXTRA=2 -fno-common")
        self.build_commands = QPlainTextEdit()
        self.build_commands.setPlaceholderText("Empty: the app compiles and links the files.\ncmake -S . -B out\n"
                                               "cmake --build out")
        self.build_commands.setToolTip("Your own build system, one command per line, run in a copy of the folder. "
                                       "Build shows the commands and asks before it runs them.")
        self.build_commands.setTabChangesFocus(True)
        self.build_commands.setFixedHeight(4 * self.build_commands.fontMetrics().lineSpacing())
        self.build_program = QLineEdit()
        self.build_program.setPlaceholderText("out/firmware")
        self.build_program.setToolTip("The program that your build commands make, relative to the folder.")
        form.addRow("Name", self.name)
        form.addRow("Rate [Hz]", self.rate)
        form.addRow("Folder", self.folder)
        form.addRow("Files", self.include)
        form.addRow("Files left out", self.exclude)
        for which, label in (("init", "Start function"), ("reset", "Reset function"), ("step", "Step function"),
                             ("parse", "Frame parser")):
            form.addRow(label, self.entry[which])
        form.addRow("C standard", self.c_standard)
        form.addRow("Warnings", self.warnings)
        form.addRow("", self.warnings_as_errors)
        form.addRow("Defines", self.defines)
        form.addRow("Include folders", self.include_dirs)
        form.addRow("Extra flags", self.extra_flags)
        form.addRow("Own build commands", self.build_commands)
        form.addRow("Program they make", self.build_program)
        return box

    def _bus_form(self) -> QWidget:
        box = QWidget()
        form = QFormLayout(box)
        self.bus_kind = ComboBox()
        self.bus_kind.addItems([_NO_BUS, *fw.BUS_KINDS])
        self.bus_kind.setToolTip("The bus whose frames carry the inputs to the firmware, or none: one struct.")
        self.can_id = SpinBox()
        self.can_id.setRange(0, 0x1FFF_FFFF)
        self.extended = QCheckBox("29-bit identifier")
        self.apid = SpinBox()
        self.apid.setRange(0, 0x7FE)
        form.addRow("Bus", self.bus_kind)
        form.addRow("CAN identifier", self.can_id)
        form.addRow("", self.extended)
        form.addRow("Packet APID", self.apid)
        self.bus_kind.currentIndexChanged.connect(self._bus_shown)
        return box

    def _cases_part(self) -> QWidget:
        part = QWidget()
        column = QVBoxLayout(part)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        self.cases = RecordList("Test cases", fw.CaseConfig, CASE_COLUMNS, None, "case")
        self.cases.add_button.clicked.connect(self.add_case)
        self.cases.remove_button.clicked.connect(self.remove_case)
        self.cases.choices("kind", lambda: fw.CASE_KINDS)
        self.cases.choices("initial_speed_scale", lambda: ("", "speed_max"))
        self.cases.choices("between_runs", lambda: fw.BETWEEN_RUNS)
        self.cases_note = _note("")
        column.addWidget(self.cases_note)
        column.addWidget(self.cases)
        self.copy_button = QPushButton("Copy the standard cases")
        self.copy_button.setToolTip("Make the standard cases the project's own, to change them.")
        self.copy_button.clicked.connect(self.copy_standard_cases)
        self.cases.buttons.insertWidget(2, self.copy_button)
        connect_while_alive(self.cases.table.selectionModel().currentRowChanged, self._on_case_row)
        self.lists: dict[str, RecordList] = {}
        for key, title, cls, columns, new_record in CASE_LISTS:
            noun = {"criteria": "criterion", "faults": "fault", "profile": "segment"}.get(key, "dispersion")
            self.lists[key] = RecordList(f"{title} of the selected case", cls, columns, new_record, noun)
            column.addWidget(self.lists[key])
        criteria, faults, profile, spread = (self.lists[k] for k in ("criteria", "faults", "profile", "dispersions"))
        criteria.choices("metric", lambda: fw.METRICS)
        criteria.choices("comparator", lambda: fw.COMPARATORS)
        criteria.choices("scale", lambda: fw.SCALES)
        faults.choices("kind", self._fault_kinds)
        faults.choices("signal", lambda: ("", *fw.BIT_FLIP_INPUTS))
        profile.choices("signal", self._inputs)
        profile.choices("kind", lambda: fw.SEGMENT_KINDS)
        profile.choices("scale", lambda: fw.SCALES)
        spread.choices("parameter", self._parameters)
        spread.choices("kind", lambda: fw.DISPERSION_KINDS)
        return part

    # ------------------------------------------------------------------ choices that follow the project

    def _fault_kinds(self) -> tuple:
        group = self._project.group() if self._project is not None else None
        return group.fault_kinds if group is not None else fw.WHEEL_FAULT_KINDS

    def _inputs(self) -> tuple:
        if self._project is None:
            return ()
        facts, group = self._project.interface_facts(), self._project.group()
        return (*(facts.inputs if facts is not None else ()), *(group.truth_signals if group is not None else ()))

    def _parameters(self) -> list:
        if self._project is None or self._project.is_attitude():
            return []
        names = [f.name for f in dataclasses.fields(self._project.plant_type())]
        return names + (list(fw.EXTRA_DISPERSED) if self._project.group() is None else [])

    # ------------------------------------------------------------------ showing a project

    def project(self):
        """The project the form shows (as the scenario has it), or None."""
        return self._project

    def set_project(self, project, scenario) -> None:
        """Show ``project`` of ``scenario``. The same project again (the page
        refreshes after every edit elsewhere) keeps the edits not applied."""
        self._scenario = scenario
        if project is not None and project == self._project:
            return
        self._project = copy.deepcopy(project)
        self.revert()

    def revert(self) -> None:
        """Show the project as the scenario has it."""
        project = self._project
        self.setEnabled(project is not None)
        self.bar.say("")
        source = project.source if project is not None else fw.SourceConfig(folder="")
        self.name.setText(project.name if project is not None else "")
        self.rate.setText("" if project is None or project.rate_hz is None else repr(project.rate_hz))
        self.folder.setText(source.folder)
        self.include.setText(", ".join(source.include))
        self.exclude.setText(", ".join(source.exclude))
        for which, edit in self.entry.items():
            edit.setText(getattr(source.entry, which))
            edit.setEnabled(project is not None and not project.is_attitude())
        self.c_standard.setCurrentText(source.c_standard)
        self.warnings.setCurrentText(source.warnings)
        self.warnings_as_errors.setChecked(bool(source.warnings_as_errors))
        self.defines.setText(defines_text(source.defines))
        self.include_dirs.setText(", ".join(source.include_dirs))
        self.extra_flags.setText(" ".join(source.extra_flags))
        self.build_commands.setPlainText("\n".join(source.build.commands) if source.build is not None else "")
        self.build_program.setText(source.build.program if source.build is not None else "")
        self._show_bus(project.bus if project is not None else None)
        self._show_plant(project)
        self._show_cases(project)

    def _show_bus(self, bus) -> None:
        shown = bus or fw.BusConfig(kind="can")
        self.bus_kind.setCurrentText(bus.kind if bus is not None else _NO_BUS)
        self.can_id.setValue(shown.can_id)
        self.extended.setChecked(shown.extended)
        self.apid.setValue(shown.apid)
        self._bus_shown()

    def _bus_shown(self) -> None:
        kind = self.bus_kind.currentText()
        self.can_id.setEnabled(kind == "can")
        self.extended.setEnabled(kind == "can")
        self.apid.setEnabled(kind == "space_packet")

    def _show_plant(self, project) -> None:
        attitude = project is None or project.is_attitude()
        fields = [] if attitude else dataclasses.fields(project.plant_type())
        self._plant_names = [f.name for f in fields]
        values = project.plant if project is not None else {}
        self.plant.set_rows_texts([["", "", "" if f.name not in values else repr(values[f.name])] for f in fields])
        self.plant.model_.set_computed("name", [(f.name, "the plant parameter") for f in fields])
        self.plant.model_.set_computed("default", [(repr(f.default), "its default") for f in fields])
        self.plant.setVisible(not attitude)
        self.plant_note.setText("The attitude flight software has no plant." if attitude
                                else "A blank value is the default.")

    def _show_cases(self, project) -> None:
        cases = list(project.cases) if project is not None else []
        self._shown_case = -1
        self._details = [{key: self._texts(key, getattr(case, key)) for key, *_ in CASE_LISTS} for case in cases]
        self.cases.table.set_records(cases)
        self.copy_button.setEnabled(project is not None and not project.is_attitude() and not cases)
        self.cases_note.setText("The project has no cases of its own: the standard cases run. Copy them to "
                                "change them, or add a case." if not cases else "")
        self._on_case_row(self.cases.table.current_row() if cases else -1)
        if cases and self.cases.table.current_row() < 0:
            self.cases.table.set_current_row(0)

    def _texts(self, key: str, records: list) -> list:
        table = self.lists[key].table
        table.set_records(records)
        return table.rows_texts()

    def _keep_details(self) -> None:
        if 0 <= self._shown_case < len(self._details):
            self._details[self._shown_case] = {key: self.lists[key].table.rows_texts() for key, *_ in CASE_LISTS}

    def _on_case_row(self, current, _previous=None) -> None:
        row = current.row() if hasattr(current, "row") else current
        self._keep_details()
        self._shown_case = row if 0 <= row < len(self._details) else -1
        for key, *_ in CASE_LISTS:
            rows = self._details[self._shown_case][key] if self._shown_case >= 0 else []
            self.lists[key].table.set_rows_texts(rows)
            self.lists[key].setEnabled(self._shown_case >= 0)

    # ------------------------------------------------------------------ cases

    def _new_case(self):
        ids = set(self.cases.table.column_texts("id"))
        number = next(n for n in range(1, len(ids) + 2) if f"CASE-{n:02d}" not in ids)
        kind = "closed_loop" if self._project is not None and self._project.is_attitude() else "bench"
        return fw.CaseConfig(id=f"CASE-{number:02d}", kind=kind, duration_s=1.0)

    def add_case(self) -> None:
        """Add a case and show its (empty) lists."""
        self._keep_details()
        self._details.append({key: [] for key, *_ in CASE_LISTS})
        self.cases.table.add_record(self._new_case())
        self.cases.table.set_current_row(self.cases.table.row_count() - 1)
        self._on_case_row(self.cases.table.row_count() - 1)

    def remove_case(self) -> None:
        """Remove the selected case with its lists."""
        row = self.cases.table.current_row()
        if row < 0:
            return
        self._shown_case = -1
        del self._details[row]
        self.cases.table.remove_current()
        left = min(row, self.cases.table.row_count() - 1)
        if left >= 0:
            self.cases.table.set_current_row(left)
        self._on_case_row(left)

    def copy_standard_cases(self) -> None:
        """Show the standard cases as the project's own (FE-4): what runs
        does not change until a value does."""
        cases = self._standard_cases()
        if not cases:
            self.bar.say("No standard cases for this project.", refused=True)
            return
        project = copy.deepcopy(self._project)
        project.cases = cases
        self._show_cases(project)
        self.bar.say(f"{len(cases)} standard cases copied: Apply keeps them.")

    def _standard_cases(self) -> list:
        from ..fil.cases import wheel_limits
        from ..fil.interfaces import get
        from ..fil.library import standard_cases
        from ..fil.project import ProjectError, target

        try:
            where = target(self._scenario, self._project)
        except (ProjectError, AttributeError):
            return []
        limits = wheel_limits(where.wheel) if where.wheel is not None else None
        return copy.deepcopy(standard_cases(get(self._project.interface.kind, self._project.interface.version),
                                            limits))

    # ------------------------------------------------------------------ apply

    def edited_project(self):
        """The project as the form has it; a value that does not read is
        refused (``ValueError``) with its place."""
        project = copy.deepcopy(self._project)
        project.name = self.name.text().strip()
        try:
            project.rate_hz = typed_number(self.rate.text()) if self.rate.text().strip() else None
        except ValueError as exc:
            raise ValueError(f"{SECTION}.{project.id}.rate_hz: {exc}") from None
        source = project.source
        source.folder = self.folder.text().strip()
        source.include = _words(self.include.text())
        source.exclude = _words(self.exclude.text())
        for which, edit in self.entry.items():
            setattr(source.entry, which, edit.text().strip())
        source.c_standard = self.c_standard.currentText()
        source.warnings = self.warnings.currentText()
        source.warnings_as_errors = self.warnings_as_errors.isChecked()
        source.defines = parse_defines(self.defines.text())
        source.include_dirs = _words(self.include_dirs.text())
        source.extra_flags = self.extra_flags.text().split()  # one flag per word: a Windows path keeps its backslashes
        commands = [line.strip() for line in self.build_commands.toPlainText().splitlines() if line.strip()]
        program = self.build_program.text().strip()
        source.build = fw.BuildCommands(commands, program) if commands or program else None
        kind = self.bus_kind.currentText()
        project.bus = None if kind == _NO_BUS else fw.BusConfig(
            kind=kind, can_id=self.can_id.value(), extended=self.extended.isChecked(), apid=self.apid.value())
        if not project.is_attitude():
            project.plant = read_plant(self._plant_names, self.plant.column_texts("value"), project.plant_type(),
                                       project.id)
        project.cases = self.edited_cases(project.id)
        return project

    def edited_cases(self, project_id: str) -> list:
        """The cases as the form has them, each with its lists."""
        self._keep_details()
        cases = []
        for row in range(self.cases.table.row_count()):
            case = self.cases.table.record(row, f"{project_id}.cases")
            for key, *_ in CASE_LISTS:
                table = self.lists[key].table
                setattr(case, key, [table.record_of(texts, f"{project_id}.cases[{row}].{key}[{n}]")
                                    for n, texts in enumerate(self._details[row][key])])
            cases.append(case)
        return cases

    def apply(self) -> bool:
        """Check the section with the project as edited and hand it on
        (``section_changed``); a refusal is shown and nothing changes."""
        if self._project is None or self._scenario is None:
            return False
        try:
            project = self.edited_project()
            section = copy.deepcopy(self._scenario.firmware)
            section.projects = [project if p.id == project.id else p for p in section.projects]
            fw.validate_section(section, _with_section(self._scenario, section))
        except ValueError as exc:
            self.bar.say(f"Not applied: {exc}", refused=True)
            return False
        if project == self._project:
            self.bar.say("No change to apply.")
            return False
        self._project = copy.deepcopy(project)
        self.bar.say("Applied.")
        self.section_changed.emit(section)
        return True


# ---- the SIL criteria ----------------------------------------------------------------------------------------------

class SilEditor(QWidget):
    """Software › SIL criteria (module docstring): one spacecraft's
    requirement, criteria, faults and commands at a time. Each list is its own table
    under the spacecraft, so a further list can go below (FE-5)."""

    section_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._loaded = None  # the section's SIL entries as the scenario has them
        self._kept: dict[str, tuple] = {}  # spacecraft -> (requirement, rows of each table) as edited
        self._shown = ""
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)  # the Software area gives its pages theme.PAGE_INSET
        column.setSpacing(SPACE["md"])
        column.addWidget(_note("What a spacecraft's SIL runs are judged on, the faults they run with and the commands "
                               "the program gets. A SIL run reads them from the scenario: Apply puts them there."))
        form = QFormLayout()
        self.spacecraft = ComboBox()
        self.requirement = QLineEdit()
        self.requirement.setPlaceholderText("Your requirement ID or text")
        form.addRow("Spacecraft", self.spacecraft)
        form.addRow("Requirement", self.requirement)
        column.addLayout(form)
        self.criteria = RecordList("Criteria", fw.CriterionConfig, SIL_CRITERION_COLUMNS,
                                   lambda: fw.CriterionConfig(metric="max_abs", signal="pointing_error_deg",
                                                              comparator="<=", limit=1.0, unit="deg"), "criterion")
        self.criteria.choices("metric", lambda: fw.SIL_METRICS)
        self.criteria.choices("signal", lambda: fw.SIL_SIGNALS)
        self.criteria.choices("comparator", lambda: fw.COMPARATORS)
        self.faults = RecordList("Faults", fw.SilFault, SIL_FAULT_COLUMNS, lambda: fw.SilFault(kind="dropped_step"),
                                 "fault")
        self.faults.choices("kind", lambda: fw.SIL_FAULT_KINDS)
        self.commands = RecordList("Commands to the program", fw.SilCommand, SIL_COMMAND_COLUMNS,
                                   lambda: fw.SilCommand(time_s=0.0, name="command"), "command")
        self.commands.setToolTip("Each command goes to the program at its time. The program declares the commands "
                                 "that it takes, and how many numbers each has.")
        column.addWidget(self.criteria)
        column.addWidget(self.faults)
        column.addWidget(self.commands)
        column.addStretch(1)
        finish_form(body)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_scrolled(body), 1)
        self.bar = _ApplyBar("Check the values and put them into the scenario (Undo takes them back).")
        self.bar.apply_button.clicked.connect(self.apply)
        self.bar.revert_button.clicked.connect(self.revert)
        layout.addWidget(self.bar)
        self.spacecraft.currentTextChanged.connect(self._show_spacecraft)
        self.set_scenario(None)

    def set_scenario(self, scenario) -> None:
        """The scenario as edited (None while it does not validate). The
        same SIL entries again keep the edits not applied."""
        self._scenario = scenario
        names = [sc.name for sc in scenario.spacecraft] if scenario is not None else []
        entries = copy.deepcopy(scenario.firmware.sil) if getattr(scenario, "firmware", None) is not None else []
        same = (entries == self._loaded and names == [self.spacecraft.itemText(k)
                                                      for k in range(self.spacecraft.count())])
        self.setEnabled(scenario is not None)
        if same:
            return
        self._loaded = entries
        shown = self._shown
        self.spacecraft.blockSignals(True)
        self.spacecraft.clear()
        self.spacecraft.addItems(names)
        self.spacecraft.blockSignals(False)
        self._kept = {}
        self._shown = ""
        if shown in names:
            self.spacecraft.setCurrentText(shown)
        self._show_spacecraft(self.spacecraft.currentText())

    def revert(self) -> None:
        """Show the entries as the scenario has them."""
        self._kept = {}
        self._shown = ""
        self.bar.say("")
        self._show_spacecraft(self.spacecraft.currentText())

    def _keep(self) -> None:
        if self._shown:
            self._kept[self._shown] = (self.requirement.text(), self.criteria.table.rows_texts(),
                                       self.faults.table.rows_texts(), self.commands.table.rows_texts())

    def _show_spacecraft(self, name: str) -> None:
        self._keep()
        self._shown = name
        if name in self._kept:
            requirement, criteria, faults, commands = self._kept[name]
            self.requirement.setText(requirement)
            self.criteria.table.set_rows_texts(criteria)
            self.faults.table.set_rows_texts(faults)
            self.commands.table.set_rows_texts(commands)
            return
        entry = next((e for e in self._loaded or [] if e.spacecraft == name), None)
        self.requirement.setText(entry.requirement if entry is not None else "")
        self.criteria.table.set_records(entry.criteria if entry is not None else [])
        self.faults.table.set_records(entry.faults if entry is not None else [])
        self.commands.table.set_records(entry.commands if entry is not None else [])

    def edited_entries(self) -> list:
        """Each spacecraft's entry as edited, in the scenario's order and
        then the spacecraft's; one with no criterion, fault or command is left
        out (it would do nothing)."""
        self._keep()
        entries = []
        order = [e.spacecraft for e in self._loaded or []]
        order += [name for name in self._kept if name not in order]
        for name in order:
            if name not in self._kept:
                entries.append(next(e for e in self._loaded if e.spacecraft == name))
                continue
            requirement, criteria, faults, commands = self._kept[name]
            where = f"sil[{len(entries)}]"
            entry = fw.SilSetup(spacecraft=name, requirement=requirement.strip(),
                                criteria=[self.criteria.table.record_of(t, f"{where}.criteria[{n}]")
                                          for n, t in enumerate(criteria)],
                                faults=[self.faults.table.record_of(t, f"{where}.faults[{n}]")
                                        for n, t in enumerate(faults)],
                                commands=[self.commands.table.record_of(t, f"{where}.commands[{n}]")
                                          for n, t in enumerate(commands)])
            if entry.criteria or entry.faults or entry.commands:
                entries.append(entry)
        return entries

    def apply(self) -> bool:
        """Check the section with these entries and hand it on
        (``section_changed``); a refusal is shown and nothing changes."""
        if self._scenario is None:
            return False
        try:
            entries = self.edited_entries()
            old = self._scenario.firmware
            section = copy.deepcopy(old) if old is not None else fw.FirmwareConfig()
            section.sil = entries
            if old is None and not entries:
                section = None
            fw.validate_section(section, _with_section(self._scenario, section))
        except ValueError as exc:
            self.bar.say(f"Not applied: {exc}", refused=True)
            return False
        if entries == (self._loaded or []):
            self.bar.say("No change to apply.")
            return False
        self._loaded = copy.deepcopy(entries)
        self._kept = {}
        self.bar.say("Applied.")
        self.section_changed.emit(section)
        return True
