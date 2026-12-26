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
"""**Override...** of a value the build gives (slice TR-R6-15, decisions
OV-17 to OV-20): the dialog that asks for the new value and the reason,
and makes the scenario's value override (``OverrideConfig``, schema 31).
The dialogs of a message from a file and of a plugin's function in place
of a module (slice TR-R6-17, decisions OV-22 to OV-24) make the other two
kinds.

Run › Pipeline's module inspector offers it on a build journal entry that
an engine default or Basilisk gives, or that an override already set
(:func:`offer`). The value is typed as Basilisk holds it: one number, or
the numbers of a list or matrix in order (:func:`parse_value`). A value
the scenario gives in a field or a parameter is changed in its form, not
here."""

from __future__ import annotations

import math
import re

import os
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout, QWidget)

from ..engine import build_journal
from ..schema.overrides import MAX_VALUE_ITEMS, OverrideConfig
from . import theme
from .theme import SPACE, set_role
from .widgets import ComboBox

#: The journal sources whose value Override... replaces: the scenario gives none of them (decision OV-17).
OVERRIDABLE = (build_journal.ENGINE_DEFAULT, build_journal.BASILISK_DEFAULT, build_journal.OVERRIDE)
FROM_SCENARIO = "The scenario gives this value: change it in the Scenario editor."
NOT_NUMBERS = "Only a number, or a list of at most 36 numbers, can be overridden."
NOT_AN_ATTRIBUTE = "This entry is not an attribute of the module."
PICK_FIRST = "Pick a parameter that an engine default or Basilisk gives to override it."
NO_REASON = "Give the reason for the override."
NOT_AN_OUTPUT = "An input is replaced where it is made: choose the module that writes it."
NOT_READ = "No module reads this message, so nothing would use the file."
NO_PAYLOAD = "The payload type of this message is not known."
PICK_MESSAGE = "Pick an output message that another module reads to drive it from a file."
NOT_CSV = "Choose a CSV file (.csv)."
NO_PLUGIN_OVERRIDES = ("No installed plugin declares a module override. The page Add your own models and rules "
                       "explains how a plugin adds one.")
_TARGET = re.compile(r"^[^.\s\[\]]+(\.[A-Za-z_][A-Za-z0-9_]*(\[\d+\])*)+$")  # schema.overrides' value target


def flat_numbers(value) -> list | None:
    """The numbers of ``value`` in order (a number, or a list or matrix of
    numbers), or None when it holds anything else (text, a flag, none)."""
    if isinstance(value, (list, tuple)):
        numbers: list = []
        for item in value:
            inner = flat_numbers(item)
            if inner is None:
                return None
            numbers += inner
        return numbers
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return [value]
    return None


def offer(entry: dict) -> str:
    """"" when Override... can replace the value of the journal entry
    ``entry`` (``module``, ``attribute``, ``value``, ``source``), else why
    it cannot."""
    if entry.get("source") not in OVERRIDABLE:
        return FROM_SCENARIO
    numbers = flat_numbers(entry.get("value"))
    if not numbers or len(numbers) > MAX_VALUE_ITEMS:
        return NOT_NUMBERS
    if not _TARGET.match(f"{entry.get('module', '')}.{entry.get('attribute', '')}"):
        return NOT_AN_ATTRIBUTE
    return ""


def value_text(value) -> str:
    """A value as the dialog's field shows it: one number, or the numbers
    of a list or matrix in order, in brackets; every digit kept."""
    numbers = flat_numbers(value) or []
    texts = [repr(number) if isinstance(number, float) else str(number) for number in numbers]
    return texts[0] if not isinstance(value, (list, tuple)) and texts else "[" + ", ".join(texts) + "]"


def parse_value(text: str, like) -> float | int | list:
    """The value typed in ``text`` for an attribute that holds ``like``
    (the value as built): one number for a number, the list's numbers in
    order for a list or matrix (brackets, commas or spaces between them);
    whole numbers where the attribute holds whole numbers. Raises
    ValueError saying what is wrong."""
    wanted = flat_numbers(like)
    if not wanted:
        raise ValueError(NOT_NUMBERS)
    parts = [part for part in re.split(r"[\s,;]+", text.strip().strip("[]()").replace("[", " ").replace("]", " "))
             if part]
    numbers = []
    for part in parts:
        try:
            number = float(part)
        except ValueError:
            raise ValueError(f"{part!r} is not a number.") from None
        if not math.isfinite(number):
            raise ValueError(f"{part!r} is not a finite number.")
        numbers.append(number)
    if len(numbers) != len(wanted):
        held = "one number" if len(wanted) == 1 and not isinstance(like, (list, tuple)) else f"{len(wanted)} numbers"
        raise ValueError(f"The attribute holds {held}; {len(numbers)} given.")
    whole = [isinstance(number, int) for number in wanted]
    for number, is_whole in zip(numbers, whole, strict=True):
        if is_whole and number != int(number):
            raise ValueError(f"The attribute holds whole numbers; {number:g} is not one.")
    values = [int(number) if is_whole else number for number, is_whole in zip(numbers, whole, strict=True)]
    return values if isinstance(like, (list, tuple)) else values[0]


class OverrideValueDialog(QDialog):
    """Override a value: the attribute, its value as built and where it
    came from, the new value (typed as :func:`parse_value` reads it) and
    the reason, required. With an override of the attribute already in the
    scenario (``existing``) it starts from it and offers **Remove
    override**. :meth:`override` is the result after Save; :attr:`removed`
    is True after Remove override."""

    def __init__(self, entry: dict, existing: OverrideConfig | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.entry = entry
        self.target = f"{entry['module']}.{entry['attribute']}"
        self.removed = False
        self._value = None
        self.setWindowTitle("Override a value")
        column = QVBoxLayout(self)
        column.setSpacing(SPACE["md"])
        intro = QLabel("The scenario keeps the new value with your reason, and every run sets it after the build. "
                       "Run › Pipeline and the provenance name it as an override.")
        intro.setWordWrap(True)
        column.addWidget(intro)
        form = QFormLayout()
        self.target_label = QLabel(self.target)
        self.target_label.setFont(theme.mono_font("body"))
        self.target_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow("Attribute", self.target_label)
        unit = entry.get("unit") or ""
        built = value_text(entry["value"]) + (f" {unit}" if unit else "")
        source = {build_journal.ENGINE_DEFAULT: "engine default", build_journal.BASILISK_DEFAULT: "Basilisk default",
                  build_journal.OVERRIDE: "override"}.get(entry["source"], entry["source"])
        self.built_label = set_role(QLabel(f"{built} ({source})"), tone="secondary")
        self.built_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow("As built", self.built_label)
        self.value_edit = QLineEdit(value_text(existing.value if existing is not None else entry["value"]))
        self.value_edit.setFont(theme.mono_font("body"))
        self.value_edit.setAccessibleName("New value")
        self.value_edit.setToolTip("One number, or the numbers of the list in order, in Basilisk's units"
                                   + (f" ({unit})" if unit else ""))
        form.addRow("New value" + (f" [{unit}]" if unit else ""), self.value_edit)
        self.reason_edit = QLineEdit(existing.reason if existing is not None else "")
        self.reason_edit.setPlaceholderText("Why the scenario replaces this value")
        self.reason_edit.setAccessibleName("Reason")
        form.addRow("Reason", self.reason_edit)
        column.addLayout(form)
        self.problem_label = set_role(QLabel(""), tone="critical")
        self.problem_label.setWordWrap(True)
        column.addWidget(self.problem_label)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.save_button = self.buttons.button(QDialogButtonBox.StandardButton.Save)
        self.save_button.setText("Save override")
        self.remove_button: QPushButton | None = None
        if existing is not None:
            self.remove_button = self.buttons.addButton("Remove override", QDialogButtonBox.ButtonRole.DestructiveRole)
            self.remove_button.clicked.connect(self._remove)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        column.addWidget(self.buttons)
        self.value_edit.textChanged.connect(self._check)
        self.reason_edit.textChanged.connect(self._check)
        self._check()

    def _check(self) -> None:
        """Save is on once the value reads and a reason is given; the line
        under the form says what is missing."""
        try:
            self._value = parse_value(self.value_edit.text(), self.entry["value"])
            problem = "" if self.reason_edit.text().strip() else NO_REASON
        except ValueError as error:
            self._value, problem = None, str(error)
        self.problem_label.setText(problem)
        self.save_button.setEnabled(not problem)

    def _remove(self) -> None:
        self.removed = True
        self.accept()

    def override(self) -> OverrideConfig | None:
        """The value override as entered; None until it is complete."""
        if self._value is None or not self.reason_edit.text().strip():
            return None
        return OverrideConfig(kind="value", target=self.target, reason=self.reason_edit.text().strip(),
                              value=self._value)


def message_offer(row: dict) -> str:
    """"" when a message override can drive the message ``row`` (a
    :func:`.pipeline_view.message_entries` row: ``direction``,
    ``payload``, ``readers``) from a file, else why it cannot."""
    if row.get("direction") != "Out":
        return NOT_AN_OUTPUT
    if not row.get("payload") or row.get("payload") == "-":
        return NO_PAYLOAD
    if not row.get("readers"):
        return NOT_READ
    return ""


def scenario_path(path: str, base_dir: str | None) -> str:
    """``path`` as the scenario keeps it: relative to ``base_dir`` (the
    scenario's folder) when it is inside it, else as given."""
    if not path or not base_dir:
        return path
    try:
        relative = Path(os.path.abspath(path)).relative_to(Path(os.path.abspath(base_dir)))
    except ValueError:
        return path
    return relative.as_posix()


def _resolved(path: str, base_dir: str | None) -> str:
    return path if not path or os.path.isabs(path) or not base_dir else os.path.join(base_dir, path)


class _TemplateWorker(QThread):
    """A template file of a payload type written off the GUI thread: it
    loads Basilisk's messages (seconds the first time)."""

    written = Signal(str)  # the path written
    failed = Signal(str)

    def __init__(self, payload: str, path: str, parent=None) -> None:
        super().__init__(parent)
        self.payload, self.path = payload, path

    def run(self) -> None:
        try:
            from ..engine.overrides import template_text

            Path(self.path).write_text(template_text(self.payload), encoding="utf-8")
        except Exception as error:  # noqa: BLE001 -- a payload Basilisk lacks, a folder not writable: say it
            self.failed.emit(f"The template could not be written: {error}")
            return
        self.written.emit(self.path)


class _OverrideDialog(QDialog):
    """The parts the message and module dialogs share: an intro, a form,
    the reason, the problem line, Save override, Remove override with an
    existing override, and Cancel."""

    def __init__(self, title: str, intro: str, existing: OverrideConfig | None, parent: QWidget | None) -> None:
        super().__init__(parent)
        self.removed = False
        self.setWindowTitle(title)
        self.column = QVBoxLayout(self)
        self.column.setSpacing(SPACE["md"])
        intro_label = QLabel(intro)
        intro_label.setWordWrap(True)
        self.column.addWidget(intro_label)
        self.form = QFormLayout()
        self.column.addLayout(self.form)
        self.reason_edit = QLineEdit(existing.reason if existing is not None else "")
        self.reason_edit.setPlaceholderText("Why the scenario replaces it")
        self.reason_edit.setAccessibleName("Reason")
        self.problem_label = set_role(QLabel(""), tone="critical")
        self.problem_label.setWordWrap(True)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.save_button = self.buttons.button(QDialogButtonBox.StandardButton.Save)
        self.save_button.setText("Save override")
        self.remove_button: QPushButton | None = None
        if existing is not None:
            self.remove_button = self.buttons.addButton("Remove override", QDialogButtonBox.ButtonRole.DestructiveRole)
            self.remove_button.clicked.connect(self._remove)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.reason_edit.textChanged.connect(self._check)

    def _finish(self) -> None:
        """Adds the reason, the problem line and the buttons after the form's own rows."""
        self.form.addRow("Reason", self.reason_edit)
        self.column.addWidget(self.problem_label)
        self.column.addWidget(self.buttons)
        self._check()

    def problem(self) -> str:
        return "" if self.reason_edit.text().strip() else NO_REASON

    def _check(self) -> None:
        problem = self.problem()
        self.problem_label.setText(problem)
        self.save_button.setEnabled(not problem)

    def _remove(self) -> None:
        self.removed = True
        self.accept()


class OverrideMessageDialog(_OverrideDialog):
    """Drive an output message from a CSV file (decision OV-22): the
    message and its payload, the file (**Choose...**, or **Write a
    template...**, which writes one row of the payload's defaults to start
    from) and the reason. The file is kept relative to the scenario's
    folder (``base_dir``) when it is inside it. :meth:`override` is the
    result after Save."""

    def __init__(self, target: str, payload: str, existing: OverrideConfig | None = None,
                 base_dir: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__("Drive a message from a file",
                         "Each row of the file holds until the next one, from the start of the run to its end. The "
                         "module that made the message still runs, but every reader gets the file's value.",
                         existing, parent)
        self.target, self.payload, self.base_dir = target, payload, base_dir
        self.template_worker: _TemplateWorker | None = None
        self.target_label = QLabel(target)
        self.target_label.setFont(theme.mono_font("body"))
        self.target_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.form.addRow("Message", self.target_label)
        self.payload_label = set_role(QLabel(payload), tone="secondary")
        self.payload_label.setFont(theme.mono_font("body"))
        self.form.addRow("Payload", self.payload_label)
        self.file_edit = QLineEdit(existing.file if existing is not None else "")
        self.file_edit.setAccessibleName("File")
        self.file_edit.setToolTip("The CSV file: its first line names the payload, then time_s and a column per "
                                  "field")
        self.choose_button = QPushButton("Choose...")
        self.choose_button.setToolTip("Choose the CSV file")
        self.choose_button.clicked.connect(self.choose_file)
        self.template_button = QPushButton("Write a template...")
        self.template_button.setToolTip("Write a CSV file with the payload's columns and one row of its defaults")
        self.template_button.clicked.connect(self.choose_template)
        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(SPACE["sm"])
        line.addWidget(self.file_edit, 1)
        line.addWidget(self.choose_button)
        line.addWidget(self.template_button)
        self.form.addRow("File", row)
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        self.column.addWidget(self.status_label)
        self.file_edit.textChanged.connect(self._check)
        self._finish()

    def problem(self) -> str:
        if not self.file_edit.text().strip().lower().endswith(".csv"):
            return NOT_CSV
        return super().problem()

    def _start_dir(self) -> str:
        current = _resolved(self.file_edit.text().strip(), self.base_dir)
        return os.path.dirname(current) if current else (self.base_dir or "")

    def choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose the message file", self._start_dir(), "CSV files (*.csv)")
        if path:
            self.file_edit.setText(scenario_path(path, self.base_dir))

    def choose_template(self) -> None:
        start = os.path.join(self._start_dir(), f"{self.target.replace('.', '_')}.csv")
        path, _ = QFileDialog.getSaveFileName(self, "Write a template file", start, "CSV files (*.csv)")
        if path:
            self.write_template(path)

    def write_template(self, path: str) -> None:
        """Writes the template of the payload to ``path`` in a worker; the
        file field then names it."""
        if self.template_worker is not None:
            return
        self.template_button.setEnabled(False)
        self.status_label.setText("Writing the template...")
        worker = _TemplateWorker(self.payload, path, self)
        worker.written.connect(self._on_template)
        worker.failed.connect(self._on_template_failed)
        worker.finished.connect(self._end_template)
        self.template_worker = worker
        worker.start()

    def _on_template(self, path: str) -> None:
        self.file_edit.setText(scenario_path(path, self.base_dir))
        self.status_label.setText("Template written: give each row its time and values, then run.")

    def _on_template_failed(self, message: str) -> None:
        self.status_label.setText(message)

    def _end_template(self) -> None:
        if self.template_worker is not None:
            self.template_worker.deleteLater()
        self.template_worker = None
        self.template_button.setEnabled(True)

    def wait_for_template(self, timeout_ms: int = 60000) -> None:  # [ms]
        if self.template_worker is not None:
            self.template_worker.wait(timeout_ms)

    def done(self, result: int) -> None:  # Qt API: every way the dialog closes
        self.wait_for_template()  # a closed dialog keeps no thread running
        super().done(result)

    def override(self) -> OverrideConfig | None:
        if self.problem():
            return None
        return OverrideConfig(kind="message", target=self.target, reason=self.reason_edit.text().strip(),
                              file=self.file_edit.text().strip())


def module_fit(choice, module: dict, read_outputs: set[str]) -> str:
    """"" when the plugin's module override ``choice`` fits the pipeline
    module ``module``: its inputs and outputs are the module's messages,
    and it writes every output another module reads (``read_outputs``);
    else why not (decision OV-12)."""
    missing_in = [name for name in choice.inputs if name not in module.get("inputs", ())]
    missing_out = [name for name in choice.outputs if name not in module.get("outputs", ())]
    if missing_in or missing_out:
        names = ", ".join(missing_in + missing_out)
        return f"{choice.key} uses messages that {module['tag']} does not have: {names}."
    unwritten = sorted(read_outputs - set(choice.outputs))
    if unwritten:
        return f"{choice.key} does not write {', '.join(unwritten)}, which another module reads."
    return ""


class OverrideModuleDialog(_OverrideDialog):
    """A plugin's function in place of a module (decision OV-23): the
    module, the loaded plugins' module overrides (``choices``,
    :func:`plugins.available_module_overrides`), what the chosen one
    reads and writes, and the reason. Save is off while the choice does
    not fit the module (:func:`module_fit`). :meth:`override` is the
    result after Save."""

    def __init__(self, module: dict, choices: list, read_outputs: set[str] | None = None,
                 existing: OverrideConfig | None = None, parent: QWidget | None = None) -> None:
        super().__init__("Replace a module with a plugin's function",
                         "The plugin's function reads the module's input messages and writes its outputs at each "
                         "step; the module does not run. Run asks before the plugin's code runs.",
                         existing, parent)
        self.module, self.choices, self.read_outputs = module, list(choices), set(read_outputs or ())
        self.target = module["tag"]
        self.target_label = QLabel(self.target)
        self.target_label.setFont(theme.mono_font("body"))
        self.target_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.form.addRow("Module", self.target_label)
        self.choice_box = ComboBox()
        self.choice_box.setAccessibleName("Plugin function")
        for choice in self.choices:
            self.choice_box.addItem(f"{choice.key}" + (f": {choice.title}" if choice.title else ""), choice.key)
        if existing is not None:
            index = self.choice_box.findData(existing.plugin)
            if index < 0:  # a plugin that is not loaded now: kept, so Save does not drop it
                self.choice_box.addItem(f"{existing.plugin} (not loaded)", existing.plugin)
                index = self.choice_box.count() - 1
            self.choice_box.setCurrentIndex(index)
        self.form.addRow("Plugin function", self.choice_box)
        self.reads_label = set_role(QLabel(""), tone="secondary")
        self.reads_label.setWordWrap(True)
        self.form.addRow("Reads", self.reads_label)
        self.writes_label = set_role(QLabel(""), tone="secondary")
        self.writes_label.setWordWrap(True)
        self.form.addRow("Writes", self.writes_label)
        self.choice_box.currentIndexChanged.connect(self._check)
        self._finish()

    def chosen(self):
        key = self.choice_box.currentData()
        return next((choice for choice in self.choices if choice.key == key), None)

    def problem(self) -> str:
        if self.choice_box.count() == 0:
            return NO_PLUGIN_OVERRIDES
        choice = self.chosen()
        if choice is not None:
            fit = module_fit(choice, self.module, self.read_outputs)
            if fit:
                return fit
        return super().problem()

    def _check(self) -> None:
        choice = self.chosen() if hasattr(self, "choice_box") else None
        if hasattr(self, "reads_label"):
            self.reads_label.setText(", ".join(choice.inputs) if choice is not None and choice.inputs else "-")
            self.writes_label.setText(", ".join(choice.outputs) if choice is not None else "-")
        super()._check()

    def override(self) -> OverrideConfig | None:
        if self.problem() or self.choice_box.currentData() is None:
            return None
        return OverrideConfig(kind="module", target=self.target, reason=self.reason_edit.text().strip(),
                              plugin=self.choice_box.currentData())
