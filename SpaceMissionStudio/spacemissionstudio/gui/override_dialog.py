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
and makes the scenario's value override (``OverrideConfig``, schema 19).

Run › Pipeline's module inspector offers it on a build journal entry that
an engine default or Basilisk gives, or that an override already set
(:func:`offer`). The value is typed as Basilisk holds it: one number, or
the numbers of a list or matrix in order (:func:`parse_value`). A value
the scenario gives in a field or a parameter is changed in its form, not
here."""

from __future__ import annotations

import math
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
                               QWidget)

from ..engine import build_journal
from ..schema.overrides import MAX_VALUE_ITEMS, OverrideConfig
from . import theme
from .theme import SPACE, set_role

#: The journal sources whose value Override... replaces: the scenario gives none of them (decision OV-17).
OVERRIDABLE = (build_journal.ENGINE_DEFAULT, build_journal.BASILISK_DEFAULT, build_journal.OVERRIDE)
FROM_SCENARIO = "The scenario gives this value: change it in the Scenario editor."
NOT_NUMBERS = "Only a number, or a list of at most 36 numbers, can be overridden."
NOT_AN_ATTRIBUTE = "This entry is not an attribute of the module."
PICK_FIRST = "Pick a parameter that an engine default or Basilisk gives to override it."
NO_REASON = "Give the reason for the override."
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
