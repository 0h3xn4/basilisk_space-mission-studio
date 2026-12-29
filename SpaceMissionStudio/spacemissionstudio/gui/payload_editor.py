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
"""Scenario › Payloads: the instruments that the mission is flown for and
who carries them (:class:`schema.payloads.PayloadConfig`, schema 45,
decisions PAY-1 to PAY-10). A list with Add (a menu with the kinds) and
Remove, the selected payload's form under it (:class:`InlineForm`, as
Scenario › Contact; its rows are in :mod:`gui.payload_specs`), and under
that what it gives (:class:`payload_result.PayloadResultSection`).

A payload changes nothing in a run: the page says so."""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu,
                               QPushButton, QVBoxLayout, QWidget)

from ..schema import payloads as schema
from .data_handling_editor import _TableEditor
from .feedback import show_toast
from .field_paths import tag
from .inline_form import InlineForm
from .operations_inputs import RecordForm, help_of
from .payload_specs import CARRIER, FORMS, KIND_LABELS, LISTS, NEW, ListSpec, add_entries
from .theme import set_role
from .widgets import EmptyStack, EmptyState

#: What the page says about every payload.
LIMITS = "A payload changes nothing in a run. Its numbers are those of an ideal instrument, so a real one is worse."

class ListTable(_TableEditor):
    """The entries of a list in a kind's record (a camera's bands), one per
    row, with the columns of its :class:`payload_specs.ListSpec`."""

    def __init__(self, spec: ListSpec, parent: QWidget | None = None):
        super().__init__([column.header for column in spec.columns], parent)
        self.spec = spec
        for index, column in enumerate(spec.columns):
            self.table.horizontalHeaderItem(index).setToolTip(column.tip)
        self.table.setAccessibleName(spec.title)

    def from_list(self, items: list) -> None:
        self.table.setRowCount(0)
        for item in items:
            values = [getattr(item, column.field) for column in self.spec.columns]
            self._append_row(["" if value is None else value if isinstance(value, str) else f"{value:.12g}"
                              for value in values])

    def to_list(self) -> list:
        """Raises ValueError naming the cell when a number doesn't parse, or a list that needs a row is empty."""
        noun = self.spec.noun
        items = []
        for row in range(self.table.rowCount()):
            values = {}
            for index, column in enumerate(self.spec.columns):
                if column.kind == "text":
                    values[column.field] = self._cell(row, index)
                    continue
                empty = column.kind == "optional" and not self._cell(row, index)
                value = None if empty else self._number(row, index, noun.capitalize())
                if column.kind == "int":
                    if value != int(value):
                        raise ValueError(f"{noun.capitalize()} row {row + 1}: {column.header} must be a whole number")
                    value = int(value)
                values[column.field] = value
            items.append(self.spec.record(**values))
        if not items and self.spec.needed:
            raise ValueError(f"the payload needs a {noun}")
        return items

    def _on_add(self) -> None:
        names = {self._cell(row, 0) for row in range(self.table.rowCount())}
        number = self.table.rowCount() + 1
        while f"{self.spec.noun}-{number}" in names:
            number += 1
        self._append_row([f"{self.spec.noun}-{number}", *self.spec.new])


class PayloadDialog(QDialog):
    """One payload's form (shown under the list, :class:`InlineForm`)."""

    def __init__(self, item: schema.PayloadConfig, names: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Edit payload")
        self._item = item
        layout = QVBoxLayout(self)
        columns = QHBoxLayout()
        self.forms = [RecordForm(specs, item, lambda what: names.get(what, []), help_of(schema.PayloadConfig))
                      for specs in (CARRIER, FORMS[item.kind])]
        for form in self.forms:
            columns.addWidget(form, 1)
            columns.setAlignment(form, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(columns)
        self.lists = [ListTable(spec) for spec in LISTS.get(item.kind, ())]
        for table in self.lists:
            layout.addWidget(set_role(QLabel(table.spec.title), role="section-title"))
            for widget in (table.table, table.add_button, table.remove_button):
                tag(widget, f"{item.kind}.{table.spec.field}")
            table.from_list(getattr(item.design, table.spec.field))
            layout.addWidget(table)
        self.resize(self.sizeHint())

    def to_dataclass(self) -> schema.PayloadConfig:
        """The payload in the form; the scenario's check refuses what does not fit, naming the field."""
        item = self._item
        for form in self.forms:
            item = form.read(item)
        if not item.name:
            raise ValueError("a payload needs a name")
        for table in self.lists:
            entries = table.to_list()
            if entries != getattr(item.design, table.spec.field):
                setattr(item.design, table.spec.field, entries)
        return item


def payload_text(item: schema.PayloadConfig) -> str:
    """A payload's line in the list: its name, what it is and who carries it."""
    return f"{item.name}: {dict(KIND_LABELS).get(item.kind, item.kind)}, on {', '.join(item.spacecraft) or 'every spacecraft'}"


class PayloadListWidget(QWidget):
    """The scenario's payloads, with Add and Remove and the selected one's
    form, or the empty state while there is none."""

    changed = Signal()
    selected = Signal(str)  # the name of the payload shown; empty: none

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._items: list = []
        self._names: dict = {}
        self._version = schema.PAYLOADS_VERSION
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list_widget = QListWidget()
        self.empty_state = EmptyState("No payload", "Add an instrument to see what it gives, at a design altitude and along "
                                      "a run: its resolution, swath, signal, data and power.", "Add", compact=True)
        self.list_stack = EmptyStack(self.list_widget, self.empty_state, fit_rows=True)
        layout.addWidget(self.list_stack)
        row = QHBoxLayout()
        self.add_button = QPushButton("Add")
        self.add_button.setToolTip("Add a payload of the kind that you choose: its form opens below. Its kind stays.")
        self.remove_button = QPushButton("Remove")
        self.add_menu = QMenu(self)
        for index, (_kind, label, _noun, _values) in enumerate(add_entries()):
            self.add_menu.addAction(label).setData(index)
        self.add_menu.triggered.connect(lambda action: self._add_entry(*add_entries()[action.data()]))
        for button in (self.add_button, self.empty_state.button):
            button.setMenu(self.add_menu)
        self.remove_button.clicked.connect(self._on_remove)
        row.addWidget(self.add_button)
        row.addWidget(self.remove_button)
        row.addStretch(1)
        layout.addLayout(row)
        self.limits_label = set_role(QLabel(LIMITS), role="caption")
        self.limits_label.setWordWrap(True)
        layout.addWidget(self.limits_label)
        self.inline = InlineForm(self.list_widget, lambda index: PayloadDialog(self._items[index], self._names, self),
                                 lambda form, _row: form.to_dataclass())
        self.inline.applied.connect(self._on_applied)
        layout.addWidget(self.inline)
        for widget in (self.list_widget, self.add_button, self.remove_button, self.empty_state.button):
            tag(widget, "")  # the list itself (gui.field_paths)
        self.list_widget.currentRowChanged.connect(self._on_row)
        self.list_stack.hide_while_empty(self.add_button, self.remove_button)

    def set_spacecraft(self, configs: list) -> None:
        """The spacecraft that can carry a payload, and the cameras and antennas of their 3D models."""
        mounted = [item.name for sc in configs if sc.model is not None for item in sc.model.equipment
                   if item.kind in ("camera", "antenna")]
        names = {"spacecraft": [sc.name for sc in configs], "equipment": list(dict.fromkeys(mounted))}
        if names == self._names:
            return
        self.inline.flush()
        self._names = names
        if self.inline.form is not None:
            self.inline.show_row(self.inline.row)

    def _on_row(self, *_args) -> None:
        row = self.list_widget.currentRow()
        self.selected.emit(self._items[row].name if 0 <= row < len(self._items) else "")

    def _refresh_list(self) -> None:
        blocked = self.list_widget.blockSignals(True)
        try:
            row = self.list_widget.currentRow()
            self.list_widget.clear()
            for item in self._items:
                self.list_widget.addItem(QListWidgetItem(payload_text(item)))
            if 0 <= row < len(self._items):
                self.list_widget.setCurrentRow(row)
        finally:
            self.list_widget.blockSignals(blocked)
        self._on_row()

    def add(self, kind: str) -> None:
        """A payload of ``kind`` as the first entry of the menu for it makes one."""
        self._add_entry(*next(entry for entry in add_entries() if entry[0] == kind))

    def _add_entry(self, kind: str, _label: str, noun: str, values: dict) -> None:
        """A payload of ``kind`` on every spacecraft, with ``values`` in its record; its form opens."""
        self.inline.flush()
        names = {item.name for item in self._items}
        number = 1
        while f"{noun}-{number}" in names:
            number += 1
        item = schema.PayloadConfig(name=f"{noun}-{number}", kind=kind, **{kind: schema.KIND_RECORDS[kind](**values)},
                                    **NEW.get(kind, {}))
        self._items.append(item)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._items) - 1)
        show_toast(self.window(), f"Added {item.name}: set its values from the datasheet")
        self.changed.emit()

    def _on_applied(self, row: int, item) -> None:
        if not 0 <= row < len(self._items) or item == self._items[row]:
            return
        self._items[row] = item
        self.list_widget.item(row).setText(payload_text(item))
        self._on_row()
        self.changed.emit()

    def _on_remove(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0:
            return
        self.inline.discard()
        item = self._items.pop(row)
        self._refresh_list()
        show_toast(self.window(), f"Removed {item.name}", kind="info")
        self.changed.emit()

    def flush(self) -> None:
        """Apply an edit the form still holds."""
        self.inline.flush()

    def rename_spacecraft(self, old_name: str, new_name: str) -> None:
        """The payloads follow a renamed spacecraft."""
        section = self.to_section()
        if schema.rename(section, old_name, new_name):
            self.from_section(section)

    def to_section(self) -> schema.PayloadsConfig | None:
        """The scenario's section, None without a payload."""
        return schema.PayloadsConfig(self._version, copy.deepcopy(self._items)) if self._items else None

    def from_section(self, section: schema.PayloadsConfig | None) -> None:
        self.inline.discard()
        self._items = list(section.items) if section is not None else []
        self._refresh_list()
        self.inline.show_row(self.list_widget.currentRow())  # the row that stays selected keeps its form


class PayloadsGroup(QGroupBox):
    """Scenario › Payloads: the list with its form, what the selected payload gives, and passing it on to the run."""

    def __init__(self, parent: QWidget | None = None) -> None:
        from .payload_pass_on import PassOnSection
        from .payload_result import PayloadResultSection

        super().__init__("Payloads", parent)
        layout = QVBoxLayout(self)
        self.list = PayloadListWidget()
        self.result = PayloadResultSection()
        self.result.hide()  # until a payload is selected
        self.list.selected.connect(self.result.show_payload)
        layout.addWidget(self.list)
        layout.addWidget(self.result)
        self.pass_on = PassOnSection()
        self.pass_on.hide()  # until there are numbers
        self.result.shown.connect(self.pass_on.show_case)
        layout.addWidget(self.pass_on)
        layout.addStretch(1)
