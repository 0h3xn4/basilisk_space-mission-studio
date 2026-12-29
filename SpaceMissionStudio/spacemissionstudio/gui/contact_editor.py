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
"""Scenario › Contact: studies of two spacecraft that touch at the ports of
a docking, or of one that touches flat ground
(:class:`schema.contact.ContactStudyConfig`, schema 42, decisions MB-19 to
MB-24). A list with Add and Remove, the selected study's form under it
(:class:`InlineForm`, as Scenario › Docking), and under that its run and
its numbers (:class:`contact_result.ContactResultSection`).

A study is beside the run and leaves most devices out: the page says so."""

from __future__ import annotations

import copy

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..analyses.contact_study import LIMITS
from ..schema.contact import ContactStudyConfig
from . import native_pages
from .feedback import report, show_toast
from .field_paths import tag, tag_fields
from .inline_form import InlineForm
from .theme import set_role
from .widgets import ComboBox, EmptyStack, EmptyState, finish_form, precise_spin, set_off_reason

_NUMBERS = ("gravity_m_s2", "slope_deg", "duration_s", "distance_m", "closing_speed_m_s", "stiffness_n_m", "restitution",
            "friction")
_LISTS = {"down_b": 3, "offset_m": 2, "lateral_speed_m_s": 2, "tilt_deg": 3, "rate_deg_s": 3}
#: Each form widget and the field of the study it edits (gui.field_paths).
FIELD_WIDGETS = {"name_edit": "name", "docking_combo": "docking", "spacecraft_combo": "spacecraft",
                 "latch_check": "latch", "parts_1_edit": "parts_1", "parts_2_edit": "parts_2",
                 **{name: name for name in _NUMBERS},
                 **{f"{name}_{index}": f"{name}[{index}]" for name, size in _LISTS.items() for index in range(size)}}
_GROUND = "Flat ground"
_CHOOSE = "Choose a spacecraft"
_ON_GROUND = "Off: only for a spacecraft over ground."
_AT_PORTS = "Off: only for two spacecraft at the ports of a docking."


class ContactStudyDialog(QDialog):
    """One study's form (shown under the list, :class:`InlineForm`)."""

    def __init__(self, item: ContactStudyConfig, dockings: list, spacecraft: list, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Edit contact study")
        layout = QVBoxLayout(self)
        self.page = native_pages.fill(self, "scenario.contact", item, FIELD_WIDGETS,
                                      {"otherSpacecraft": list(spacecraft), "dockings": list(dockings)})
        if self.page is not None:
            layout.addWidget(self.page)
            self.parts_1_edit = self.parts_1_edit.findChild(QLineEdit)
            self.parts_2_edit = self.parts_2_edit.findChild(QLineEdit)
        else:
            columns = QHBoxLayout()
            for column in (self._bodies(item, dockings, spacecraft), self._start(item)):
                columns.addLayout(column)
            layout.addLayout(columns)
            self.docking_combo.currentIndexChanged.connect(self._show_which)
            self._show_which()
        finish_form(self)
        self.resize(self.sizeHint())

    # -- the fields in Python, where this installation has no C++ page (cpp/pages/contact_page.cpp) ---------------
    def _bodies(self, item: ContactStudyConfig, dockings: list, spacecraft: list) -> QFormLayout:
        """What touches what."""
        form = QFormLayout()
        self.name_edit = QLineEdit(item.name)
        self.name_edit.setToolTip("The name of the study, for the command line and its files.")
        form.addRow("Name", self.name_edit)
        self.docking_combo = _combo(item.docking, [("", _GROUND), *((name, f"Ports of {name}") for name in dockings)])
        self.docking_combo.setToolTip("The docking whose two spacecraft touch at their ports, or flat ground under one "
                                      "spacecraft.")
        form.addRow("Touches", self.docking_combo)
        self.spacecraft_combo = _combo(item.spacecraft, [("", _CHOOSE), *((name, name) for name in spacecraft)])
        self.spacecraft_combo.setToolTip("The spacecraft that comes down on the ground.")
        form.addRow("Spacecraft", self.spacecraft_combo)
        for index in ("1", "2"):
            edit = QLineEdit(_names_text(getattr(item, f"parts_{index}")))
            edit.setPlaceholderText("All parts")
            edit.setToolTip(f"The names of the parts of spacecraft {index}'s 3D model that can touch, with commas between "
                            "them. Empty: all of them.")
            setattr(self, f"parts_{index}_edit", edit)
            form.addRow(f"Parts of {index}", edit)
        self._vector(form, "Side to the ground", "down_b", item.down_b, 1.0, 4, 0.1,
                     "The direction in the body frame that points to the ground.")
        self._number(form, "Gravity [m/s²]", "gravity_m_s2", item.gravity_m_s2, 0.0, 100.0, 6, 0.1,
                     "The gravity at the ground: 1.62 on the Moon, 3.7 on Mars, about 1e-4 on a small asteroid.")
        self._number(form, "Slope [deg]", "slope_deg", item.slope_deg, 0.0, 80.0, 2, 1.0,
                     "The angle of the ground against the level.")
        self.latch_check = QCheckBox("The ports join when they are near enough")
        self.latch_check.setChecked(item.latch)
        self.latch_check.setToolTip("On: within the capture distance and angle of the docking, a latch with its "
                                    "frequency holds the ports. Off: the two only bounce.")
        form.addRow(self.latch_check)
        self._number(form, "Duration [s]", "duration_s", item.duration_s, 0.1, 3600.0, 2, 10.0, "How long the study runs.")
        return form

    def _start(self, item: ContactStudyConfig) -> QFormLayout:
        """The state at the start, seen from the port of spacecraft 1 or from the ground, and how the shapes push."""
        form = QFormLayout()
        self._number(form, "Start distance [m]", "distance_m", item.distance_m, 0.0, 100.0, 4, 0.1,
                     "From port to port along the way out of port 1. Over ground, from the lowest point to the ground.")
        self._vector(form, "Offset [m]", "offset_m", item.offset_m, 100.0, 4, 0.01,
                     "Port 2 beside the axis of port 1: along its up direction, then across both.")
        self._number(form, "Closing speed [m/s]", "closing_speed_m_s", item.closing_speed_m_s, 0.0, 100.0, 4, 0.01,
                     "How fast the ports come together, or the spacecraft comes down.")
        self._vector(form, "Speed to the side [m/s]", "lateral_speed_m_s", item.lateral_speed_m_s, 100.0, 4, 0.01,
                     "In the two directions of the offset.")
        self._vector(form, "Tilt [deg]", "tilt_deg", item.tilt_deg, 360.0, 3, 1.0,
                     "From the joined attitude, about the way out of the port, its up direction and the third one.")
        self._vector(form, "Rate [deg/s]", "rate_deg_s", item.rate_deg_s, 36000.0, 4, 0.1,
                     "The turn of spacecraft 2, about the same three directions.")
        self._number(form, "Stiffness [N/m]", "stiffness_n_m", item.stiffness_n_m, 1.0, 1.0e10, 1, 10000.0,
                     "The stiffness of the two bodies against each other. A higher one gives a shorter touch with more "
                     "force, and takes more steps.")
        self._number(form, "Restitution [-]", "restitution", item.restitution, 0.05, 0.99, 3, 0.1,
                     "The part of the closing speed that a central touch gives back.")
        self._number(form, "Friction [-]", "friction", item.friction, 0.0, 5.0, 3, 0.1, "Coulomb's friction coefficient.")
        return form

    def _number(self, form: QFormLayout, label: str, name: str, value: float, least: float, most: float, decimals: int,
                step: float, tip: str) -> None:
        box = precise_spin(least, most, float(value), decimals=decimals, step=step)
        box.setToolTip(tip)
        setattr(self, name, box)
        form.addRow(label, box)

    def _vector(self, form: QFormLayout, label: str, name: str, values: list, most: float, decimals: int, step: float,
                tip: str) -> None:
        row = QHBoxLayout()
        for index, value in enumerate(values):
            box = precise_spin(-most, most, float(value), decimals=decimals, step=step)
            box.setToolTip(tip)
            setattr(self, f"{name}_{index}", box)
            row.addWidget(box)
        form.addRow(label, row)

    def _show_which(self, *_args) -> None:
        """Only the fields of what the study is about are on."""
        ground = not self.docking_combo.currentData()
        for field in (self.spacecraft_combo, *(getattr(self, f"down_b_{index}") for index in range(3)), self.gravity_m_s2,
                      self.slope_deg):
            set_off_reason(field, ground, _ON_GROUND)
        for field in (self.latch_check, self.parts_2_edit):
            set_off_reason(field, not ground, _AT_PORTS)

    def to_dataclass(self) -> ContactStudyConfig:
        """The study in the form; the scenario's check refuses what does not fit, naming the field."""
        if not self.name_edit.text().strip():
            raise ValueError("a contact study needs a name")
        if self.page is not None:
            study = native_pages.read(ContactStudyConfig, self.page.record())
        else:
            study = ContactStudyConfig(
                name=self.name_edit.text().strip(), docking=self.docking_combo.currentData(),
                spacecraft=self.spacecraft_combo.currentData(), latch=self.latch_check.isChecked(),
                parts_1=_names(self.parts_1_edit.text()), parts_2=_names(self.parts_2_edit.text()),
                **{name: getattr(self, name).value() for name in _NUMBERS},
                **{name: [getattr(self, f"{name}_{index}").value() for index in range(size)]
                   for name, size in _LISTS.items()})
        if study.docking:  # the fields that are off do not count
            study.spacecraft = ""
        else:
            study.parts_2 = []
        return study


def _names(text: str) -> list[str]:
    return [name.strip() for name in text.split(",") if name.strip()]


def _names_text(names: list) -> str:
    return ", ".join(names)


def _combo(current: str, choices: list) -> ComboBox:
    combo = ComboBox()
    for value, text in choices:
        combo.addItem(text, userData=value)
    if combo.findData(current) < 0:  # renamed or removed since: kept, and shown so
        combo.addItem(f"{current} (not found in this scenario)", userData=current)
    combo.setCurrentIndex(combo.findData(current))
    return combo


def study_text(item: ContactStudyConfig) -> str:
    """A study's line in the list: its name and what touches what."""
    what = f"at the ports of {item.docking}" if item.docking else f"{item.spacecraft or 'a spacecraft'} on ground"
    return f"{item.name}: {what}, {item.closing_speed_m_s:g} m/s"


class ContactListWidget(QWidget):
    """The scenario's contact studies, with Add and Remove, the selected
    one's form and its result, or the empty state while there is none."""

    changed = Signal()
    selected = Signal(str)  # the name of the study shown; empty: none

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._items: list = []
        self._dockings: list = []
        self._spacecraft: list = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list_widget = QListWidget()
        self.empty_state = EmptyState("No contact study", "See how two spacecraft touch at the ports of a docking, or how "
                                      "one touches flat ground: the force, the rebound and whether the ports join.",
                                      "Add contact study", compact=True)
        self.empty_state.button.clicked.connect(self._on_add)
        tag(self.empty_state.button, "")  # adds to the list (gui.field_paths)
        self.list_stack = EmptyStack(self.list_widget, self.empty_state, fit_rows=True)
        layout.addWidget(self.list_stack)
        button_row = QHBoxLayout()
        self.add_button = QPushButton("Add")
        self.add_button.setToolTip("Add a study of the first docking, or of the first spacecraft over ground: its form "
                                   "opens below.")
        self.remove_button = QPushButton("Remove")
        button_row.addWidget(self.add_button)
        button_row.addWidget(self.remove_button)
        button_row.addStretch(1)
        layout.addLayout(button_row)
        self.limits_label = set_role(QLabel(LIMITS), role="caption")
        self.limits_label.setWordWrap(True)
        layout.addWidget(self.limits_label)
        self.inline = InlineForm(self.list_widget, self._form_for, lambda form, _row: form.to_dataclass())
        self.inline.applied.connect(self._on_applied)
        layout.addWidget(self.inline)
        for widget in (self.list_widget, self.add_button, self.remove_button):  # the list itself (gui.field_paths)
            tag(widget, "")
        self.add_button.clicked.connect(self._on_add)
        self.remove_button.clicked.connect(self._on_remove)
        self.list_widget.currentRowChanged.connect(self._on_row)
        self.list_stack.hide_while_empty(self.add_button, self.remove_button)

    def set_choices(self, dockings: list, spacecraft: list) -> None:
        """The dockings and the spacecraft that a study can be about."""
        if (list(dockings), list(spacecraft)) == (self._dockings, self._spacecraft):
            return
        self.inline.flush()
        self._dockings, self._spacecraft = list(dockings), list(spacecraft)
        if self.inline.form is not None:
            self.inline.show_row(self.inline.row)

    def current(self) -> ContactStudyConfig | None:
        row = self.list_widget.currentRow()
        return self._items[row] if 0 <= row < len(self._items) else None

    def _on_row(self, *_args) -> None:
        item = self.current()
        self.selected.emit(item.name if item is not None else "")

    def _refresh_list(self) -> None:
        blocked = self.list_widget.blockSignals(True)
        try:
            row = self.list_widget.currentRow()
            self.list_widget.clear()
            for item in self._items:
                self.list_widget.addItem(QListWidgetItem(study_text(item)))
            if 0 <= row < len(self._items):
                self.list_widget.setCurrentRow(row)
        finally:
            self.list_widget.blockSignals(blocked)
        self._on_row()

    def _on_add(self) -> None:
        """A study of the first docking, or of the first spacecraft over ground; its form opens."""
        self.inline.flush()
        if not self._spacecraft:
            report(self, "Not added: a contact study needs a spacecraft – add one first", kind="warning")
            return
        names = {item.name for item in self._items}
        number = len(self._items) + 1
        while f"contact-{number}" in names:
            number += 1
        what = {"docking": self._dockings[0]} if self._dockings else {"spacecraft": self._spacecraft[0],
                                                                       "gravity_m_s2": 1.62}  # [m/s^2] the Moon's
        item = ContactStudyConfig(name=f"contact-{number}", **what)
        self._items.append(item)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._items) - 1)
        show_toast(self.window(), f"Added {item.name}: set the start and select Run study")
        self.changed.emit()

    def _form_for(self, row: int) -> ContactStudyDialog:
        form = ContactStudyDialog(self._items[row], self._dockings, self._spacecraft, parent=self)
        tag_fields(form, FIELD_WIDGETS)
        return form

    def _on_applied(self, row: int, item) -> None:
        if not 0 <= row < len(self._items) or item == self._items[row]:
            return
        self._items[row] = item
        self.list_widget.item(row).setText(study_text(item))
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

    def to_list(self) -> list:
        return [copy.deepcopy(item) for item in self._items]

    def from_list(self, items: list) -> None:
        self.inline.discard()
        self._items = list(items)
        self._refresh_list()
