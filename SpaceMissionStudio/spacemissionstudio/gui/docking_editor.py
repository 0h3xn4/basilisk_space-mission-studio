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

"""Scenario › Docking: the pairs of spacecraft that are joined at their
ports for a part of the run (:class:`schema.docking.DockingConfig`, schema
41, decisions MB-13 to MB-18), or that one of them flies to (schema 43) or
catches with an arm (schema 44), a list with Add and Remove and the selected
docking's form under it (:class:`InlineForm`, as Scenario › Links)."""

from __future__ import annotations

import copy

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..schema.docking import ApproachConfig, DockingConfig
from . import native_pages
from .feedback import report, show_toast
from .field_paths import tag, tag_fields
from .inline_form import InlineForm
from .widgets import ComboBox, EmptyStack, EmptyState, finish_form, precise_spin, set_off_reason

_VECTORS = {"port_1": "port_1_b_m", "axis_1": "axis_1_b", "up_1": "up_1_b",
            "port_2": "port_2_b_m", "axis_2": "axis_2_b", "up_2": "up_2_b"}
#: The numbers of the approach: field, label, least, most, decimals, step, tip.
_APPROACH = (
    ("start_s", "Approach start [s]", 0.0, 1.0e7, 3, 60.0,
     "From the start of the run. Let spacecraft 1 come to rest in its attitude first: the path is seen from its port."),
    ("standoff_m", "Standoff [m]", 0.01, 1000.0, 3, 1.0,
     "From port to port: spacecraft 2 flies to this point in front of the port and waits there."),
    ("transfer_speed_m_s", "Transfer speed [m/s]", 0.0001, 100.0, 4, 0.1,
     "The peak of the speed on the way to the standoff point, less where the force does not suffice."),
    ("hold_s", "Wait [s]", 0.0, 1.0e7, 3, 60.0, "The time at the standoff point, before spacecraft 2 closes in."),
    ("closing_speed_m_s", "Closing speed [m/s]", 0.0001, 10.0, 4, 0.01,
     "The speed along the axis of the port, up to the moment when the ports join."),
    ("frequency_hz", "Control frequency [Hz]", 0.00001, 10.0, 5, 0.01,
     "The natural frequency of the position control, which is critically damped. A higher one holds the path closer and "
     "needs a smaller step of the flight software."),
    ("max_force_n", "Largest force [N]", 0.000001, 100000.0, 6, 1.0,
     "The limit of the control force, the same in every direction."),
    ("isp_s", "Specific impulse [s]", 1.0, 100000.0, 2, 10.0,
     "Gives the propellant of the approach. The mass of the spacecraft does not change."),
)
#: Each form widget and the docking field it edits (gui.field_paths).
FIELD_WIDGETS = {"name_edit": "name", "spacecraft_1_combo": "spacecraft_1", "spacecraft_2_combo": "spacecraft_2",
                 "starts_docked_check": "starts_docked", "capture_distance_m": "capture_distance_m",
                 "capture_angle_deg": "capture_angle_deg", "frequency_hz": "frequency_hz",
                 "damping_ratio": "damping_ratio", "port_1_segment_combo": "port_1_segment",
                 **{f"{widget}_{axis}": f"{path}[{index}]" for widget, path in _VECTORS.items()
                    for index, axis in enumerate("xyz")},
                 "release_check": "release_at_s", "release_at_s": "release_at_s",
                 "separation_speed_m_s": "separation_speed_m_s", "approach_group": "approach",
                 **{f"approach_{name}": f"approach.{name}" for name, *_ in _APPROACH}}
_BODY = "The body"
_JOINED = "Off: the two are joined from the start of the run."


class DockingEditorDialog(QDialog):
    """One docking's form (shown under the list, :class:`InlineForm`)."""

    def __init__(self, item: DockingConfig, spacecraft: list, parent: QWidget | None = None, segments: dict | None = None):
        """``segments``: the names of the segments of the arms and booms of
        each spacecraft that has some."""
        super().__init__(parent)
        self.setWindowTitle("Edit docking")
        self._segments = dict(segments or {})
        layout = QVBoxLayout(self)
        self.page = native_pages.fill(self, "scenario.docking", item, FIELD_WIDGETS | {"release_check": "release_at_s?"},
                                      {"otherSpacecraft": list(spacecraft), "segments": self._segments})
        if self.page is not None:
            layout.addWidget(self.page)
        else:
            columns = QHBoxLayout()
            columns.addLayout(self._pair(item, spacecraft), 1)  # as wide as the columns of the approach below
            columns.addLayout(self._ports(item), 1)
            layout.addLayout(columns)
            layout.addWidget(self._approach(item.approach))
        finish_form(self)
        self.resize(self.sizeHint())

    # -- the fields in Python, where this installation has no C++ page (cpp/pages/docking_page.cpp) ---------------
    def _pair(self, item: DockingConfig, spacecraft: list) -> QFormLayout:
        """The two spacecraft, how they join and how stiff the port is."""
        form = QFormLayout()
        self.name_edit = QLineEdit(item.name)
        self.name_edit.setToolTip("The docking's name: its plots and series are docking.<name>.joined, .gap, .force, ...")
        form.addRow("Name", self.name_edit)
        self.spacecraft_1_combo = _spacecraft_combo(item.spacecraft_1, spacecraft)
        self.spacecraft_1_combo.setToolTip("The spacecraft that keeps its own orbit and attitude.")
        form.addRow("Spacecraft 1", self.spacecraft_1_combo)
        self.spacecraft_2_combo = _spacecraft_combo(item.spacecraft_2, spacecraft)
        self.spacecraft_2_combo.setToolTip("The spacecraft on the port of spacecraft 1. Joined from the start, it gets "
                                           "its orbit, attitude and rate from spacecraft 1.")
        form.addRow("Spacecraft 2", self.spacecraft_2_combo)
        self.starts_docked_check = QCheckBox("Joined at the start of the run")
        self.starts_docked_check.setChecked(item.starts_docked)
        self.starts_docked_check.setToolTip("On: the run starts with spacecraft 2 on the port of spacecraft 1. Off: the "
                                            "ports join during the run, once, when they are near enough to each other.")
        form.addRow(self.starts_docked_check)
        self.capture_distance_m = _number(form, "Capture distance [m]", item.capture_distance_m, 0.0001, 10.0, 4, 0.01,
                                          "The ports join when they are not farther apart than this. A larger distance "
                                          "gives a larger jerk at the capture.")
        self.capture_angle_deg = _number(form, "Capture angle [deg]", item.capture_angle_deg, 0.001, 90.0, 3, 1.0,
                                         "The ports join when the attitude is not farther than this from the joined one.")
        self.frequency_hz = _number(form, "Port frequency [Hz]", item.frequency_hz, 0.0001, 100.0, 4, 0.1,
                                    "The lowest natural frequency of the joined pair on the stiffness of the port. A "
                                    "higher one holds the ports closer together and needs a smaller dynamics step.")
        self.damping_ratio = _number(form, "Damping ratio [-]", item.damping_ratio, 0.0, 10.0, 4, 0.1,
                                     "The damping of the port's stiffness: 0 rings on, 1 is critical.")

        def joins(starts: bool) -> None:
            for field in (self.capture_distance_m, self.capture_angle_deg):
                set_off_reason(field, not starts, _JOINED)

        self.starts_docked_check.toggled.connect(joins)
        joins(item.starts_docked)
        return form

    def _ports(self, item: DockingConfig) -> QFormLayout:
        """The port of each spacecraft, and the separation."""
        form = QFormLayout()
        self.port_1_segment_combo = ComboBox()
        self.port_1_segment_combo.setToolTip(
            "What carries port 1: the body of spacecraft 1, or a segment of its arms and booms, which then catches, holds "
            "and moves spacecraft 2. On a segment, port 1 is given in the body frame with every joint at zero, and a "
            "separation has no push.")
        self._offer_segments(item.port_1_segment)
        for combo in (self.spacecraft_1_combo, self.port_1_segment_combo):  # its own change drops a name that was not found
            combo.currentIndexChanged.connect(lambda _index: self._offer_segments(self.port_1_segment_combo.currentData()))
        form.addRow("Port 1 is on", self.port_1_segment_combo)
        for side in ("1", "2"):
            self._vector(form, f"Port {side} position [m]", f"port_{side}", getattr(item, f"port_{side}_b_m"), 1000.0, 4, 0.1,
                         f"Where the port is, in the body frame of spacecraft {side} [m].")
            self._vector(form, f"Port {side} axis", f"axis_{side}", getattr(item, f"axis_{side}_b"), 1.0, 4, 0.1,
                         f"The direction out of the port, in the body frame of spacecraft {side}. Joined, the two axes "
                         "point at each other.")
            self._vector(form, f"Port {side} up", f"up_{side}", getattr(item, f"up_{side}_b"), 1.0, 4, 0.1,
                         f"A direction across the axis, in the body frame of spacecraft {side}. Joined, the two up "
                         "directions agree.")
        self.release_check = QCheckBox("Separate during the run")
        self.release_check.setChecked(item.release_at_s is not None)
        form.addRow(self.release_check)
        self.release_at_s = _number(form, "Separation time [s]", item.release_at_s or 0.0, 0.0, 1.0e9, 3, 60.0,
                                    "From the start of the run.")
        self.separation_speed_m_s = _number(form, "Separation speed [m/s]", item.separation_speed_m_s, 0.0, 100.0, 4, 0.1,
                                            "The speed that the push gives the two centers of mass relative to each "
                                            "other. 0: the port only lets go.")
        for field in (self.release_at_s, self.separation_speed_m_s):
            self.release_check.toggled.connect(field.setEnabled)
            field.setEnabled(self.release_check.isChecked())
        return form

    def _offer_segments(self, current: str) -> None:
        """The segments of spacecraft 1, and ``current`` even when it is not one of them."""
        names = self._segments.get(self.spacecraft_1_combo.currentData(), [])
        blocked = self.port_1_segment_combo.blockSignals(True)
        self.port_1_segment_combo.clear()
        for value, label in (("", _BODY), *((name, name) for name in names)):
            self.port_1_segment_combo.addItem(label, userData=value)
        if self.port_1_segment_combo.findData(current) < 0:
            self.port_1_segment_combo.addItem(f"{current} (not found in this scenario)", userData=current)
        self.port_1_segment_combo.setCurrentIndex(self.port_1_segment_combo.findData(current))
        self.port_1_segment_combo.blockSignals(blocked)

    def _approach(self, approach: ApproachConfig | None) -> QGroupBox:
        """How spacecraft 2 flies to the port by itself, or off."""
        self.approach_group = QGroupBox("Guided approach")
        self.approach_group.setToolTip("On: spacecraft 2 flies to the port of spacecraft 1 by itself, with an ideal force "
                                       "in every direction and exact knowledge of both. It needs a flight software mode, "
                                       "and the two are not joined at the start. Off: only the orbits bring the ports "
                                       "together.")
        self.approach_group.setCheckable(True)
        self.approach_group.setChecked(approach is not None)
        columns = QHBoxLayout(self.approach_group)
        values = approach or ApproachConfig()
        for part in (_APPROACH[:4], _APPROACH[4:]):
            form = QFormLayout()
            for name, label, least, most, decimals, step, tip in part:
                setattr(self, f"approach_{name}", _number(form, label, getattr(values, name), least, most, decimals, step, tip))
            columns.addLayout(form, 1)
        return self.approach_group

    def _vector(self, form: QFormLayout, label: str, name: str, values: list, most: float, decimals: int, step: float,
                tip: str) -> None:
        row = QHBoxLayout()
        for axis, value in zip("xyz", values, strict=True):
            box = precise_spin(-most, most, float(value), decimals=decimals, step=step)
            box.setToolTip(tip)
            setattr(self, f"{name}_{axis}", box)
            row.addWidget(box)
        form.addRow(label, row)

    def to_dataclass(self) -> DockingConfig:
        """The docking in the form; the scenario's check refuses what does not fit, naming the field."""
        name = self.name_edit.text().strip()
        if not name:
            raise ValueError("a docking needs a name")
        if self.page is not None:
            record = self.page.record()
            if record.get("approach") is not None:
                record["approach"] = native_pages.read(ApproachConfig, record["approach"])
            return native_pages.read(DockingConfig, record)
        separates = self.release_check.isChecked()
        vectors = {path: [getattr(self, f"{widget}_{axis}").value() for axis in "xyz"] for widget, path in _VECTORS.items()}
        return DockingConfig(
            name=name, spacecraft_1=self.spacecraft_1_combo.currentData(),
            spacecraft_2=self.spacecraft_2_combo.currentData(), **vectors,
            starts_docked=self.starts_docked_check.isChecked(), capture_distance_m=self.capture_distance_m.value(),
            capture_angle_deg=self.capture_angle_deg.value(),
            release_at_s=self.release_at_s.value() if separates else None,
            separation_speed_m_s=self.separation_speed_m_s.value() if separates else 0.0,
            frequency_hz=self.frequency_hz.value(), damping_ratio=self.damping_ratio.value(),
            port_1_segment=self.port_1_segment_combo.currentData(),
            approach=ApproachConfig(**{name: getattr(self, f"approach_{name}").value() for name, *_ in _APPROACH})
            if self.approach_group.isChecked() else None)


def _spacecraft_combo(current: str, spacecraft: list) -> ComboBox:
    combo = ComboBox()
    for name in spacecraft:
        combo.addItem(name, userData=name)
    if combo.findData(current) < 0:  # renamed or removed since: kept, and shown so
        combo.addItem(f"{current} (not found in this scenario)", userData=current)
    combo.setCurrentIndex(combo.findData(current))
    return combo


def _number(form: QFormLayout, label: str, value: float, least: float, most: float, decimals: int, step: float, tip: str):
    box = precise_spin(least, most, float(value), decimals=decimals, step=step)
    box.setToolTip(tip)
    form.addRow(label, box)
    return box


def docking_text(item: DockingConfig) -> str:
    """A docking's line in the list: its name, its spacecraft and what happens."""
    joins = ("joined from the start" if item.starts_docked else
             "joins during the run" if item.approach is None else f"{item.spacecraft_2} flies to the port")
    leaves = "" if item.release_at_s is None else f", separates at {item.release_at_s:g} s"
    holds = f" ({item.port_1_segment})" if item.port_1_segment else ""
    return f"{item.name}: {item.spacecraft_1}{holds} and {item.spacecraft_2}, {joins}{leaves}"


class DockingListWidget(QWidget):
    """The scenario's dockings, with Add and Remove and the selected one's
    form under it, or the empty state with Add while there is none."""

    changed = Signal()
    renamed = Signal(str, str)  # a docking's old and new name

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._items: list = []
        self._spacecraft: list = []
        self._segments: dict = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list_widget = QListWidget()
        self.empty_state = EmptyState("No docking", "Two spacecraft can start the run joined at their ports, or join "
                                      "during it, and separate again with a push. The run then moves both together, "
                                      "and gives the gap, the force and the torque at the port.",
                                      "Add docking", compact=True)
        self.empty_state.button.clicked.connect(self._on_add)
        tag(self.empty_state.button, "")  # adds to the list (gui.field_paths)
        self.list_stack = EmptyStack(self.list_widget, self.empty_state, fit_rows=True)
        layout.addWidget(self.list_stack)
        button_row = QHBoxLayout()
        self.add_button = QPushButton("Add")
        self.add_button.setToolTip("Add a docking of the first two spacecraft: its form opens below.")
        self.remove_button = QPushButton("Remove")
        button_row.addWidget(self.add_button)
        button_row.addWidget(self.remove_button)
        button_row.addStretch(1)
        layout.addLayout(button_row)
        self.inline = InlineForm(self.list_widget, self._form_for, lambda form, _row: form.to_dataclass())
        self.inline.applied.connect(self._on_applied)
        layout.addWidget(self.inline)
        layout.addStretch(1)
        for widget in (self.list_widget, self.add_button, self.remove_button):  # the list itself (gui.field_paths)
            tag(widget, "")
        self.add_button.clicked.connect(self._on_add)
        self.remove_button.clicked.connect(self._on_remove)
        self.list_stack.hide_while_empty(self.add_button, self.remove_button)

    def set_spacecraft(self, spacecraft: list, segments: dict | None = None) -> None:
        """The spacecraft that a docking can join, and the names of the
        segments of their arms and booms."""
        if (list(spacecraft), segments or {}) == (self._spacecraft, self._segments):
            return
        self.inline.flush()
        self._spacecraft, self._segments = list(spacecraft), dict(segments or {})
        if self.inline.form is not None:
            self.inline.show_row(self.inline.row)

    def _refresh_list(self) -> None:
        blocked = self.list_widget.blockSignals(True)
        try:
            row = self.list_widget.currentRow()
            self.list_widget.clear()
            for item in self._items:
                self.list_widget.addItem(QListWidgetItem(docking_text(item)))
            if 0 <= row < len(self._items):
                self.list_widget.setCurrentRow(row)
        finally:
            self.list_widget.blockSignals(blocked)

    def _on_add(self) -> None:
        """A docking of the first two spacecraft, joined from the start; its form opens."""
        self.inline.flush()
        if len(self._spacecraft) < 2:
            report(self, "Not added: a docking joins two spacecraft – add a second one first", kind="warning")
            return
        names = {item.name for item in self._items}
        number = len(self._items) + 1
        while f"docking-{number}" in names:
            number += 1
        item = DockingConfig(name=f"docking-{number}", spacecraft_1=self._spacecraft[0], spacecraft_2=self._spacecraft[1])
        self._items.append(item)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._items) - 1)
        show_toast(self.window(), f"Added {item.name}: set the port of each spacecraft")
        self.changed.emit()

    def _form_for(self, row: int) -> DockingEditorDialog:
        form = DockingEditorDialog(self._items[row], self._spacecraft, parent=self, segments=self._segments)
        tag_fields(form, FIELD_WIDGETS)
        return form

    def _on_applied(self, row: int, item) -> None:
        if not 0 <= row < len(self._items) or item == self._items[row]:
            return
        old, self._items[row] = self._items[row], item
        self.list_widget.item(row).setText(docking_text(item))
        if item.name != old.name:
            self.renamed.emit(old.name, item.name)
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
