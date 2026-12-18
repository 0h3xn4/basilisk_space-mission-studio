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
"""The attitude timeline's editor (``SpacecraftConfig.attitude_timeline``,
decisions AT-1 to AT-8): a table of the entries and, under it, the form of
the selected one.

Each entry points a primary body axis at a target and turns about it so
that a secondary axis comes as close as it can to a second target. It
starts at a time or at an event (eclipse entry or exit, a pass over a
station, periapsis, apoapsis). The form writes into the entry as it is
edited; :meth:`AttitudeTimelineEditor.entries` returns copies.
"""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..schema.scenario import ATTITUDE_ENTRY_STARTS, ATTITUDE_TARGET_KINDS, AttitudeEntryConfig, AttitudeTargetConfig
from .theme import set_role
from .widgets import (
    CHOICE_FIELD_MAX_WIDTH_PX,
    VECTOR_FIELD_MAX_WIDTH_PX,
    ComboBox,
    NumberField,
    flow_row,
    set_off_reason,
    set_table_look,
    style_number,
)

#: What the form shows for each start (``AttitudeEntryConfig.start``).
START_LABELS = {
    "time": "At a time",
    "eclipse_entry": "Eclipse entry",
    "eclipse_exit": "Eclipse exit",
    "pass_start": "Pass start",
    "pass_end": "Pass end",
    "periapsis": "Periapsis",
    "apoapsis": "Apoapsis",
}

#: What the form shows for each target kind (``AttitudeTargetConfig.kind``).
TARGET_LABELS = {
    "sun": "Sun",
    "nadir": "Nadir (central body)",
    "velocity": "Velocity",
    "orbit_normal": "Orbit normal",
    "ground_station": "Ground station",
    "body": "Celestial body",
    "spacecraft": "Other spacecraft",
    "inertial": "Fixed direction (J2000)",
}

_BODY_CHOICES = ["moon", "sun", "earth", "mars barycenter", "venus", "jupiter barycenter"]
_AXIS_NAMES = {(1, 0, 0): "+X", (-1, 0, 0): "-X", (0, 1, 0): "+Y", (0, -1, 0): "-Y", (0, 0, 1): "+Z", (0, 0, -1): "-Z"}


def axis_text(axis) -> str:
    """``+X`` for a body axis along a frame axis, else its components."""
    key = tuple(round(float(c), 12) for c in axis)
    for named, text in _AXIS_NAMES.items():
        if key == tuple(float(c) for c in named):
            return text
    return "[" + ", ".join(f"{float(c):g}" for c in axis) + "]"


def target_text(target: AttitudeTargetConfig) -> str:
    """The target as the table shows it."""
    label = TARGET_LABELS.get(target.kind, target.kind)
    if target.kind in ("ground_station", "body", "spacecraft") and target.name:
        return f"{label} {target.name}"
    if target.kind == "inertial" and target.vector_n:
        return f"{label} {axis_text(target.vector_n)}"
    return label


def start_text(entry: AttitudeEntryConfig) -> str:
    """The entry's start as the table shows it."""
    label = START_LABELS.get(entry.start, entry.start)
    if entry.start == "time":
        return f"{label}: {float(entry.time_s or 0.0):g} s"
    if entry.start in ("pass_start", "pass_end") and entry.ground_station:
        return f"{label}: {entry.ground_station}"
    return label


def default_entry(name: str, first: bool) -> AttitudeEntryConfig:
    """A working entry: nadir pointing with the orbit normal as the
    secondary target (the Hill frame of ``hillPoint``: -X at nadir, +Z
    along the orbit normal). The first entry starts at time 0; a later one
    at eclipse entry."""
    return AttitudeEntryConfig(
        name=name, start="time" if first else "eclipse_entry", time_s=0.0 if first else None,
        primary_axis_b=[-1.0, 0.0, 0.0], primary_target=AttitudeTargetConfig(kind="nadir"),
        secondary_axis_b=[0.0, 0.0, 1.0], secondary_target=AttitudeTargetConfig(kind="orbit_normal"))


class _VectorRow(QWidget):
    """Three numbers side by side: a direction."""

    changed = Signal()

    def __init__(self, tip: str, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.boxes = []
        for letter in "xyz":
            box = NumberField("", -1.0e6, 1.0e6, decimals=4, step=0.1)
            style_number(box, max_width=VECTOR_FIELD_MAX_WIDTH_PX)
            box.setToolTip(f"{tip} ({letter})")
            box.valueChanged.connect(self.changed)
            layout.addWidget(box)
            self.boxes.append(box)
        layout.addStretch(1)

    def value(self) -> list[float]:
        return [box.value() for box in self.boxes]

    def set_value(self, vector) -> None:
        for box, component in zip(self.boxes, vector):
            box.blockSignals(True)
            box.setValue(float(component))
            box.blockSignals(False)


class _TargetRow(QWidget):
    """A target: its kind, and its name or direction where the kind needs one."""

    changed = Signal()

    def __init__(self, role: str, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.kind_combo = ComboBox()
        self.kind_combo.setMaximumWidth(CHOICE_FIELD_MAX_WIDTH_PX)
        for kind in ATTITUDE_TARGET_KINDS:  # "spacecraft" once there is another (AttitudeTimelineEditor)
            if kind != "spacecraft":
                self.kind_combo.addItem(TARGET_LABELS.get(kind, kind), userData=kind)
        self.kind_combo.setToolTip(f"What the {role} axis points at.")
        self.name_combo = ComboBox()
        self.name_combo.setMaximumWidth(CHOICE_FIELD_MAX_WIDTH_PX)
        self.name_combo.setToolTip("The station, body or spacecraft. A body must be tracked (Gravity).")
        self.vector_row = _VectorRow("The direction in the inertial frame (J2000)")
        layout.addWidget(flow_row(self.kind_combo, self.name_combo))
        layout.addWidget(self.vector_row)
        self._names: dict[str, list[str]] = {"ground_station": [], "body": list(_BODY_CHOICES), "spacecraft": []}
        self.kind_combo.currentIndexChanged.connect(self._on_kind_changed)
        self.name_combo.currentTextChanged.connect(lambda _text: self.changed.emit())
        self.vector_row.changed.connect(self.changed)
        self._show_parts()

    def set_names(self, kind: str, names: list[str]) -> None:
        self._names[kind] = list(names)

    def offer_kind(self, kind: str, offered: bool) -> None:
        """Adds or takes away the target kind ``kind`` (a spacecraft target needs another spacecraft)."""
        index = self.kind_combo.findData(kind)
        if offered and index < 0:
            at = list(ATTITUDE_TARGET_KINDS).index(kind)
            self.kind_combo.insertItem(min(at, self.kind_combo.count()), TARGET_LABELS.get(kind, kind), userData=kind)
        elif not offered and index >= 0 and self.kind_combo.currentIndex() != index:
            self.kind_combo.removeItem(index)

    def _fill_names(self, kind: str, name: str | None) -> None:
        self.name_combo.blockSignals(True)
        self.name_combo.clear()
        names = list(self._names.get(kind, []))
        if name and name not in names:
            names.insert(0, name)
        self.name_combo.addItems(names)
        self.name_combo.setEditable(kind == "body")
        if name:
            self.name_combo.setCurrentText(name)
        self.name_combo.blockSignals(False)

    def _show_parts(self) -> None:
        kind = self.kind_combo.currentData()
        self.name_combo.setVisible(kind in ("ground_station", "body", "spacecraft"))
        self.vector_row.setVisible(kind == "inertial")

    def _on_kind_changed(self, _index: int) -> None:
        kind = self.kind_combo.currentData()
        self._fill_names(kind, None)
        if kind == "inertial" and not any(self.vector_row.value()):
            self.vector_row.set_value([1.0, 0.0, 0.0])
        self._show_parts()
        self.changed.emit()

    def value(self) -> AttitudeTargetConfig:
        kind = self.kind_combo.currentData()
        if kind in ("ground_station", "body", "spacecraft"):
            return AttitudeTargetConfig(kind=kind, name=self.name_combo.currentText().strip() or None)
        if kind == "inertial":
            return AttitudeTargetConfig(kind=kind, vector_n=self.vector_row.value())
        return AttitudeTargetConfig(kind=kind)

    def set_value(self, target: AttitudeTargetConfig) -> None:
        self.kind_combo.blockSignals(True)
        if self.kind_combo.findData(target.kind) < 0:  # a file's spacecraft target: shown though not offered
            self.kind_combo.addItem(TARGET_LABELS.get(target.kind, target.kind), userData=target.kind)
        index = self.kind_combo.findData(target.kind)
        self.kind_combo.setCurrentIndex(max(index, 0))
        self.kind_combo.blockSignals(False)
        self._fill_names(target.kind, target.name)
        self.vector_row.set_value(target.vector_n or [0.0, 0.0, 0.0])
        self._show_parts()


class AttitudeTimelineEditor(QGroupBox):
    """The entries of ``attitude_timeline``: a table, and the selected
    entry's form under it."""

    changed = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__("Attitude timeline", parent)
        self._entries: list[AttitudeEntryConfig] = []
        self._loading = False
        layout = QVBoxLayout(self)
        legend = QLabel("The entry that started last is in force. One entry must start at 0 s. Each points its "
                        "primary axis exactly at its target and turns the secondary axis as close as it can to its "
                        "own.")
        legend.setWordWrap(True)
        set_role(legend, tone="secondary")
        layout.addWidget(legend)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Entry", "Starts", "Points"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(120)
        set_table_look(self.table)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self.table)

        self.add_button = QPushButton("Add entry")
        self.add_button.setToolTip("Add an entry after the selected one.")
        self.remove_button = QPushButton("Remove")
        self.remove_button.setToolTip("Remove the selected entry.")
        self.up_button = QPushButton("Move up")
        self.up_button.setToolTip("Move the selected entry up. When two start in one step, the lower one wins.")
        self.down_button = QPushButton("Move down")
        self.down_button.setToolTip("Move the selected entry down.")
        self.add_button.clicked.connect(self._on_add)
        self.remove_button.clicked.connect(self._on_remove)
        self.up_button.clicked.connect(lambda: self._move(-1))
        self.down_button.clicked.connect(lambda: self._move(1))
        layout.addWidget(flow_row(self.add_button, self.remove_button, self.up_button, self.down_button))

        self.form_holder = QWidget()
        form = QFormLayout(self.form_holder)
        form.setContentsMargins(0, 0, 0, 0)
        self.name_edit = QLineEdit()
        self.name_edit.setToolTip("The entry's name, unique in the timeline (the events and plots show it).")
        self.start_combo = ComboBox()
        self.start_combo.setMaximumWidth(CHOICE_FIELD_MAX_WIDTH_PX)
        for start in ATTITUDE_ENTRY_STARTS:
            self.start_combo.addItem(START_LABELS.get(start, start), userData=start)
        self.start_combo.setToolTip("When the entry starts: once at a time, or each time the event happens.")
        self.time_box = NumberField("s", 0.0, 1.0e10, decimals=3, step=60.0)
        self.time_box.setToolTip("Seconds after the start of the run.")
        self.station_combo = ComboBox()
        self.station_combo.setMaximumWidth(CHOICE_FIELD_MAX_WIDTH_PX)
        self.station_combo.setToolTip("The ground station whose passes start the entry.")
        self.primary_axis = _VectorRow("The body axis pointed exactly at the primary target")
        self.primary_target = _TargetRow("primary")
        self.secondary_axis = _VectorRow("The body axis turned as close as it can to the secondary target")
        self.secondary_target = _TargetRow("secondary")
        form.addRow("Name", self.name_edit)
        form.addRow("Starts", self.start_combo)
        form.addRow("Time", self.time_box)
        form.addRow("Station", self.station_combo)
        form.addRow("Primary axis (body frame B)", self.primary_axis)
        form.addRow("Primary target", self.primary_target)
        form.addRow("Secondary axis (body frame B)", self.secondary_axis)
        form.addRow("Secondary target", self.secondary_target)
        layout.addWidget(self.form_holder)

        self.name_edit.textEdited.connect(self._on_form_changed)
        self.start_combo.currentIndexChanged.connect(self._on_form_changed)
        self.time_box.valueChanged.connect(self._on_form_changed)
        self.station_combo.currentTextChanged.connect(self._on_form_changed)
        for part in (self.primary_axis, self.primary_target, self.secondary_axis, self.secondary_target):
            part.changed.connect(self._on_form_changed)
        self._refresh_buttons()

    # -- names the targets can take ------------------------------------------------------------------------
    def set_ground_station_names(self, names: list[str]) -> None:
        self._stations = list(names)
        for row in (self.primary_target, self.secondary_target):
            row.set_names("ground_station", names)
        self.station_combo.blockSignals(True)
        current = self.station_combo.currentText()
        self.station_combo.clear()
        self.station_combo.addItems(list(names))
        if current:
            self.station_combo.setCurrentText(current)
        self.station_combo.blockSignals(False)

    def set_spacecraft_names(self, names: list[str]) -> None:
        """The other spacecraft a target can name; without any, the kind is not offered."""
        for row in (self.primary_target, self.secondary_target):
            row.set_names("spacecraft", names)
            row.offer_kind("spacecraft", bool(names))

    # -- entries ---------------------------------------------------------------------------------------------
    def entries(self) -> list[AttitudeEntryConfig]:
        return copy.deepcopy(self._entries)

    def set_entries(self, entries: list[AttitudeEntryConfig]) -> None:
        self._entries = copy.deepcopy(list(entries))
        self._fill_table()
        if self._entries:
            self.table.selectRow(0)
        self._load_form()

    def ensure_entry(self) -> None:
        """Gives an empty timeline its first, working entry (on picking the mode)."""
        if not self._entries:
            self.set_entries([default_entry("nadir", first=True)])

    def _fill_table(self) -> None:
        self.table.setRowCount(len(self._entries))
        for row, entry in enumerate(self._entries):
            self._fill_row(row, entry)

    def _fill_row(self, row: int, entry: AttitudeEntryConfig) -> None:
        points = (f"{axis_text(entry.primary_axis_b)} at {target_text(entry.primary_target)}; "
                  f"{axis_text(entry.secondary_axis_b)} toward {target_text(entry.secondary_target)}")
        for column, text in enumerate((entry.name, start_text(entry), points)):
            item = QTableWidgetItem(text)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, column, item)

    def _selected(self) -> int:
        rows = self.table.selectionModel().selectedRows()
        return rows[0].row() if rows else -1

    def _refresh_buttons(self) -> None:
        index = self._selected()
        has = index >= 0
        set_off_reason(self.remove_button, has and len(self._entries) > 1,
                       "Off: select an entry. A timeline keeps at least one.")
        set_off_reason(self.up_button, has and index > 0, "Off: select an entry below the first.")
        set_off_reason(self.down_button, has and index < len(self._entries) - 1, "Off: select an entry above the last.")
        self.form_holder.setVisible(has)

    def _on_selection_changed(self) -> None:
        self._load_form()

    def _load_form(self) -> None:
        index = self._selected()
        self._refresh_buttons()
        if index < 0:
            return
        entry = self._entries[index]
        self._loading = True
        try:
            self.name_edit.setText(entry.name)
            self.start_combo.setCurrentIndex(max(self.start_combo.findData(entry.start), 0))
            self.time_box.setValue(float(entry.time_s or 0.0))
            if entry.ground_station:
                if self.station_combo.findText(entry.ground_station) < 0:
                    self.station_combo.addItem(entry.ground_station)
                self.station_combo.setCurrentText(entry.ground_station)
            self.primary_axis.set_value(entry.primary_axis_b)
            self.primary_target.set_value(entry.primary_target)
            self.secondary_axis.set_value(entry.secondary_axis_b)
            self.secondary_target.set_value(entry.secondary_target)
        finally:
            self._loading = False
        self._show_start_parts()

    def _show_start_parts(self) -> None:
        start = self.start_combo.currentData()
        set_off_reason(self.time_box, start == "time", "Off: the entry starts at an event, not at a time.")
        set_off_reason(self.station_combo, start in ("pass_start", "pass_end"),
                       "Off: only a pass start or end needs a station.")

    def _on_form_changed(self, *_args) -> None:
        if self._loading:
            return
        self._show_start_parts()
        index = self._selected()
        if index < 0:
            return
        start = self.start_combo.currentData()
        entry = AttitudeEntryConfig(
            name=self.name_edit.text().strip(), start=start,
            time_s=self.time_box.value() if start == "time" else None,
            ground_station=(self.station_combo.currentText().strip() or None)
            if start in ("pass_start", "pass_end") else None,
            primary_axis_b=self.primary_axis.value(), primary_target=self.primary_target.value(),
            secondary_axis_b=self.secondary_axis.value(), secondary_target=self.secondary_target.value())
        self._entries[index] = entry
        self._fill_row(index, entry)
        self.changed.emit()

    def _on_add(self) -> None:
        index = self._selected()
        at = index + 1 if index >= 0 else len(self._entries)
        names = {entry.name for entry in self._entries}
        number = len(self._entries) + 1
        while f"entry {number}" in names:
            number += 1
        self._entries.insert(at, default_entry(f"entry {number}", first=not self._entries))
        self._fill_table()
        self.table.selectRow(at)
        self._load_form()
        self.changed.emit()

    def _on_remove(self) -> None:
        index = self._selected()
        if index < 0:
            return
        del self._entries[index]
        self._fill_table()
        if self._entries:
            self.table.selectRow(min(index, len(self._entries) - 1))
        self._load_form()
        self.changed.emit()

    def _move(self, step: int) -> None:
        index = self._selected()
        other = index + step
        if index < 0 or not 0 <= other < len(self._entries):
            return
        self._entries[index], self._entries[other] = self._entries[other], self._entries[index]
        self._fill_table()
        self.table.selectRow(other)
        self._load_form()
        self.changed.emit()
