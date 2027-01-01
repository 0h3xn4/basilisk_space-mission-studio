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
"""The model editor's Groups tab (review slice S12, finding ME-11).

A tree of the model's groups, each with its subgroups and parts, and a
form for the selected group: its name, the group it is in, and its
position and rotation in that group's frame (the body frame for a group
in none). Moving a group moves everything in it. The buttons make a group
of the parts selected in the parts list, take a group apart (its parts
stay where they are), and add a mirrored copy of a group with all its
parts.

The tab edits the model in place and says so with ``changed`` (an undo
label); clicking a part in the tree asks the editor to select it
(``part_clicked``). The editor fills the tab again after every edit and
undo (:meth:`GroupsTab.refresh`).
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QToolButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..model3d import groups
from ..model3d.placement import PLANES
from ..schema.scenario import name_error
from .field_paths import tag
from .model_equipment_tabs import _Vector
from .theme import set_role
from .widgets import ComboBox, own_tooltip, set_off_reason

_GROUP_ROLE = Qt.ItemDataRole.UserRole


class GroupsTab(QWidget):
    """Groups of parts placed as one (module docstring). ``selected_parts``
    gives the names of the parts selected in the editor's parts list."""

    changed = Signal(str)
    part_clicked = Signal(str)

    def __init__(self, model, selected_parts: Callable[[], list], parent: QWidget | None = None):
        super().__init__(parent)
        self._model = model
        self._selected_parts = selected_parts
        self._loading = False
        layout = QHBoxLayout(self)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumWidth(180)  # [px] a group's name and a part's beside the form
        self.tree.currentItemChanged.connect(lambda _now, _before: self._show_group())
        self.tree.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.tree, 1)
        side = QVBoxLayout()
        buttons = QHBoxLayout()
        self.new_button = QPushButton("New group")
        own_tooltip(self.new_button, "Puts the parts selected in the parts list in a new group. They stay where "
                                     "they are.")
        self.new_button.clicked.connect(lambda: self.group_selected())  # not clicked's bool as the name
        self.ungroup_button = QPushButton("Remove group")
        own_tooltip(self.ungroup_button, "Takes the selected group apart. Its parts and groups stay where they are.")
        self.ungroup_button.clicked.connect(lambda: self.ungroup_current())
        self.mirror_button = QToolButton()
        set_role(self.mirror_button, tertiary=True)  # framed, as the buttons beside it
        self.mirror_button.setText("Mirror copy")
        self.mirror_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.mirror_button.setToolTip("Adds a mirrored copy of the selected group, with all its parts.")
        menu = QMenu(self.mirror_button)
        for plane in PLANES:
            menu.addAction(f"Across the {plane} = 0 plane", lambda p=plane: self.mirror_current(p))
        self.mirror_button.setMenu(menu)
        for button in (self.new_button, self.ungroup_button, self.mirror_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        side.addLayout(buttons)
        for button in (self.new_button, self.ungroup_button, self.mirror_button):  # each adds or removes groups
            tag(button, "model.groups")
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.name_edit.editingFinished.connect(self._on_name_edited)
        form.addRow("Name", self.name_edit)
        self.parent_combo = ComboBox()
        self.parent_combo.setToolTip("The group this group is in. Its position is in that group's frame.")
        self.parent_combo.currentIndexChanged.connect(self._on_parent_changed)
        form.addRow("In group", self.parent_combo)
        self.position = _Vector("m", -100.0, 100.0, optional=False)
        self.rotation = _Vector("deg", -360.0, 360.0, decimals=3, optional=False)
        self.position.changed.connect(self._on_pose_edited)
        self.rotation.changed.connect(self._on_pose_edited)
        form.addRow("Position", self.position)
        form.addRow("Rotation (roll, pitch, yaw)", self.rotation)
        side.addLayout(form)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        set_role(self.summary, tone="secondary")
        side.addWidget(self.summary)
        side.addStretch(1)
        layout.addLayout(side, 2)
        self.refresh()

    # -- reading ---------------------------------------------------------------------------------------------

    def current_group(self):
        """The group selected in the tree (a part's row counts as its group), or None."""
        item = self.tree.currentItem()
        name = item.data(0, _GROUP_ROLE) if item is not None else None
        return next((g for g in self._model.groups if g.name == name), None)

    def refresh(self, select: str | None = None) -> None:
        """Fill the tree from the model, keeping (or moving to) group ``select``."""
        keep = select if select is not None else getattr(self.current_group(), "name", None)
        self._loading = True
        self.tree.clear()
        items = {}
        pending = list(self._model.groups)
        while pending:  # parents first, whatever the list's order (the schema checks there is no cycle)
            group = next((g for g in pending if not g.parent or g.parent in items), pending[0])
            pending.remove(group)
            item = QTreeWidgetItem([group.name])
            item.setData(0, _GROUP_ROLE, group.name)
            holder = items.get(group.parent)
            (holder.addChild(item) if holder is not None else self.tree.addTopLevelItem(item))
            items[group.name] = item
        for part in self._model.parts:
            if part.group in items:
                child = QTreeWidgetItem([f"{part.name}  ({part.shape})"])
                child.setData(0, _GROUP_ROLE, part.group)
                child.setData(0, _GROUP_ROLE + 1, part.name)
                items[part.group].addChild(child)
        self.tree.expandAll()
        if keep not in items and self._model.groups:  # a model with groups opens with its first one shown
            keep = self._model.groups[0].name
        if keep in items:
            self.tree.setCurrentItem(items[keep])
        self._loading = False
        self._show_group()

    def _show_group(self) -> None:
        group = self.current_group()
        self._loading, was = True, self._loading
        has_group = group is not None
        for widget in (self.name_edit, self.parent_combo, self.position, self.rotation):
            widget.setEnabled(has_group)
        set_off_reason(self.ungroup_button, has_group, "Select a group first.")
        set_off_reason(self.mirror_button, has_group, "Select a group first.")
        self.name_edit.setText(group.name if has_group else "")
        self.parent_combo.clear()
        self.parent_combo.addItem("(none: the body frame)", "")
        if has_group:
            inside = {g.name for g in groups.subgroups(self._model, group.name)} | {group.name}
            for other in self._model.groups:
                if other.name not in inside:
                    self.parent_combo.addItem(other.name, other.name)
            self.parent_combo.setCurrentIndex(max(self.parent_combo.findData(group.parent), 0))
        self.position.set_value(group.position_b_m if has_group else None)
        self.rotation.set_value(group.rotation_deg if has_group else None)
        index = self._model.groups.index(group) if has_group else None
        where = f"model.groups[{index}]" if has_group else "model.groups"
        tag(self.name_edit, f"{where}.name" if has_group else where)
        tag(self.parent_combo, f"{where}.parent" if has_group else where)
        tag(self.position, f"{where}.position_b_m" if has_group else where)
        tag(self.rotation, f"{where}.rotation_deg" if has_group else where)
        if has_group:
            parts = groups.members(self._model, group.name)
            self.summary.setText(f"{len(parts)} part(s) in {group.name}. Its parts are placed in its frame: moving "
                                 "or turning the group moves them all.")
        elif self._model.groups:
            self.summary.setText("Select a group to place it.")
        else:
            self.summary.setText("No groups yet. Select parts in the parts list (Ctrl or Shift click), then "
                                 "click New group.")
        self._loading = was

    def _on_item_clicked(self, item, _column) -> None:
        name = item.data(0, _GROUP_ROLE + 1)
        if name:
            self.part_clicked.emit(name)

    # -- editing ---------------------------------------------------------------------------------------------

    def group_selected(self, name: str = "group"):
        """A new group holding the parts selected in the parts list; returns it, or None with none selected."""
        parts = list(self._selected_parts())
        if not parts:
            self.summary.setText("Select one or more parts in the parts list first.")
            return None
        group = groups.new_group(self._model, parts, name)
        self.refresh(select=group.name)
        self.changed.emit(f"Group {', '.join(parts)}")
        return group

    def ungroup_current(self) -> bool:
        group = self.current_group()
        if group is None:
            return False
        groups.ungroup(self._model, group.name)
        self.refresh()
        self.changed.emit(f"Remove group {group.name}")
        return True

    def mirror_current(self, plane: str):
        group = self.current_group()
        if group is None:
            return None
        twin, _parts = groups.mirror_copy(self._model, group.name, plane)
        self.refresh(select=twin.name)
        self.changed.emit(f"Mirror {group.name} across {plane} = 0")
        return twin

    def _on_name_edited(self) -> None:
        group = self.current_group()
        if group is None or self._loading:
            return
        name = self.name_edit.text().strip()
        if name == group.name:
            return
        problem = name_error("group", name) or (f"another group is called {name!r}"
                                                if name in {g.name for g in self._model.groups} else None)
        if problem:
            self.name_edit.setText(group.name)
            self.summary.setText(problem[:1].upper() + problem[1:] + ".")
            return
        old = group.name
        groups.rename(self._model, old, name)
        self.refresh(select=name)
        self.changed.emit(f"Rename group {old} to {name}")

    def _on_parent_changed(self, _index: int) -> None:
        group = self.current_group()
        if group is None or self._loading:
            return
        parent = self.parent_combo.currentData() or ""
        if parent == group.parent:
            return
        groups.set_parent(self._model, group.name, parent)  # where it is (the combo offers no group inside it)
        self.changed.emit(f"Move group {group.name} into {parent or 'the body frame'}")
        # The tree and this combo are filled again after the combo's own signal.
        QTimer.singleShot(0, self, lambda name=group.name: self.refresh(select=name))

    def _on_pose_edited(self) -> None:
        group = self.current_group()
        if group is None or self._loading:
            return
        group.position_b_m = self.position.value()
        group.rotation_deg = self.rotation.value()
        self.changed.emit(f"Place group {group.name}")
