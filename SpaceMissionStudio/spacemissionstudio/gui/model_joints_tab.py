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

"""The model editor's Joints tab (review slice S13, articulation).

A list of the model's joints (``schema.model.ModelJointConfig``) and a
form for the selected one: its name, what it carries (parts, or groups
with their parts), its hinge line (a point and a direction in the body
frame, or a solar array's root hinge or drive axis), its limits, the
angle the deployed model takes and the angle it takes for launch. The
**Deploy** slider below shows every joint between its stowed angle (0 %)
and its deployed angle (100 %) in the 3D view only: it changes nothing
in the model.

The tab edits the model in place and says so with ``changed`` (an undo
label); the slider says ``preview_changed`` with ``{joint: deg}``, or
None at 100 %. The editor fills the tab again after every undo
(:meth:`JointsTab.refresh`).
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMenu,
                               QPushButton, QSlider, QToolButton, QVBoxLayout, QWidget)

from ..model3d.model import joint_angles
from ..schema.scenario import JOINT_ANGLE_LIMIT_DEG, ModelJointConfig, name_error
from .field_paths import tag
from .model_equipment_tabs import _Vector
from .theme import set_role
from .widgets import NumberField, own_tooltip, set_off_reason

_SLIDER_STEPS = 100  # [-] the Deploy slider's positions, 0 % stowed to 100 % deployed


def unique_joint_name(base: str, taken) -> str:
    """``base``, or ``base 2``, ``base 3``... the first not in ``taken``."""
    taken = set(taken)
    if base not in taken:
        return base
    k = 2
    while f"{base} {k}" in taken:
        k += 1
    return f"{base} {k}"


def array_hinge_line(array, which: str) -> tuple[list, list]:
    """``(origin_b_m, axis_b)`` of a solar array's ``which`` line: "hinge",
    the root hinge it folds about (along its width: normal x deploy
    direction), or "drive", the axis a Sun-tracking drive turns it about
    (its deploy direction). Both through its hinge point."""
    deploy = np.asarray(array.deploy_direction_b, dtype=float)
    normal = np.asarray(array.normal_b, dtype=float)
    axis = deploy if which == "drive" else np.cross(normal, deploy)
    axis = axis / np.linalg.norm(axis)
    return [float(v) for v in array.hinge_position_b], [float(round(v, 12)) + 0.0 for v in axis]


def deployment_angles(model, fraction: float) -> dict:
    """``{joint: deg}`` a fraction of the way from each joint's stowed angle
    (0) to its deployed angle (1)."""
    stowed, deployed = joint_angles(model, "stowed"), joint_angles(model, "deployed")
    fraction = min(max(float(fraction), 0.0), 1.0)
    return {name: stowed[name] + fraction * (deployed[name] - stowed[name]) for name in deployed}


class JointsTab(QWidget):
    """Hinges that turn parts (module docstring). ``selected_parts`` gives
    the names of the parts selected in the editor's parts list;
    ``solar_arrays`` the spacecraft's solar arrays (``SolarArrayConfig``)."""

    changed = Signal(str)
    preview_changed = Signal(object)

    def __init__(self, model, selected_parts: Callable[[], list], solar_arrays: Callable[[], list],
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._model = model
        self._selected_parts = selected_parts
        self._solar_arrays = solar_arrays
        self._loading = False
        layout = QHBoxLayout(self)
        left = QVBoxLayout()
        self.list = QListWidget()
        self.list.setMinimumWidth(160)  # [px] a joint's name beside the form
        self.list.currentRowChanged.connect(lambda _row: self._show_joint())
        left.addWidget(self.list, 1)
        buttons = QHBoxLayout()
        self.new_button = QPushButton("New joint")
        own_tooltip(self.new_button, "A hinge that turns the parts selected in the parts list. Set its line and "
                                     "angles below.")
        self.new_button.clicked.connect(lambda: self.new_joint())  # not clicked's bool as the name
        self.remove_button = QPushButton("Remove joint")
        own_tooltip(self.remove_button, "Removes the selected joint. Its parts go back to where they are placed.")
        self.remove_button.clicked.connect(lambda: self.remove_current())
        buttons.addWidget(self.new_button)
        buttons.addWidget(self.remove_button)
        left.addLayout(buttons)
        layout.addLayout(left, 1)
        side = QVBoxLayout()
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.name_edit.editingFinished.connect(self._on_name_edited)
        form.addRow("Name", self.name_edit)
        carries = QHBoxLayout()
        self.carries_label = QLabel()
        self.carries_label.setWordWrap(True)
        self.carry_button = QPushButton("Use the selected parts")
        own_tooltip(self.carry_button, "The joint carries the parts selected in the parts list (and the groups "
                                       "ticked in Groups).")
        self.carry_button.clicked.connect(lambda: self.carry_selected())
        self.groups_button = QToolButton()
        self.groups_button.setText("Groups")
        self.groups_button.setToolTip("Groups the joint carries, with all their parts")
        self.groups_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.groups_menu = QMenu(self.groups_button)
        self.groups_menu.setToolTipsVisible(True)
        self.groups_button.setMenu(self.groups_menu)
        carries.addWidget(self.carries_label, 1)
        carries.addWidget(self.carry_button)
        carries.addWidget(self.groups_button)
        form.addRow("Carries", carries)
        self.origin = _Vector("m", -100.0, 100.0, optional=False)
        self.origin.changed.connect(self._on_edited)
        form.addRow("Hinge point", self.origin)
        axis_row = QHBoxLayout()
        self.axis = _Vector("", -1.0, 1.0, decimals=4, optional=False)
        self.axis.changed.connect(self._on_edited)
        for vector in (self.origin, self.axis):  # always given: their hidden tick box takes no clicks
            vector.check.setEnabled(False)
        self.array_button = QToolButton()
        self.array_button.setText("Solar array")
        self.array_button.setToolTip("Take the hinge line from one of the spacecraft's solar arrays, which the joint "
                                     "then is (the glTF export names it a solar panel)")
        self.array_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.array_menu = QMenu(self.array_button)
        self.array_menu.setToolTipsVisible(True)
        self.array_menu.aboutToShow.connect(self._fill_array_menu)
        self.array_button.setMenu(self.array_menu)
        axis_row.addWidget(self.axis, 1)
        axis_row.addWidget(self.array_button)
        form.addRow("Hinge direction", axis_row)
        limits = QHBoxLayout()
        self.min_box = NumberField("deg", -JOINT_ANGLE_LIMIT_DEG, JOINT_ANGLE_LIMIT_DEG, decimals=2, step=5.0)
        self.max_box = NumberField("deg", -JOINT_ANGLE_LIMIT_DEG, JOINT_ANGLE_LIMIT_DEG, decimals=2, step=5.0)
        for box, name in ((self.min_box, "Lowest angle"), (self.max_box, "Highest angle")):
            box.setAccessibleName(name)
            box.valueChanged.connect(lambda _v: self._on_edited())
            limits.addWidget(box, 1)
        form.addRow("Limits (lowest, highest)", limits)
        self.angle_box = NumberField("deg", -JOINT_ANGLE_LIMIT_DEG, JOINT_ANGLE_LIMIT_DEG, decimals=2, step=5.0)
        self.angle_box.setToolTip("The angle the deployed model takes: its facets, mass properties and the run "
                                  "follow it. At 0 the parts are where they are placed.")
        self.angle_box.valueChanged.connect(lambda _v: self._on_edited())
        form.addRow("Deployed angle", self.angle_box)
        stowed = QHBoxLayout()
        self.stowed_check = QCheckBox("Moves for launch")
        self.stowed_check.toggled.connect(lambda _on: self._on_edited())
        self.stowed_box = NumberField("deg", -JOINT_ANGLE_LIMIT_DEG, JOINT_ANGLE_LIMIT_DEG, decimals=2, step=5.0)
        self.stowed_box.setAccessibleName("Stowed angle")
        self.stowed_box.setToolTip("The angle for launch: the stowed configuration and the launcher check use it")
        self.stowed_box.valueChanged.connect(lambda _v: self._on_edited())
        stowed.addWidget(self.stowed_check)
        stowed.addWidget(self.stowed_box, 1)
        form.addRow("Stowed angle", stowed)
        side.addLayout(form)
        deploy = QHBoxLayout()
        deploy.addWidget(QLabel("Deploy"))
        self.deploy_slider = QSlider(Qt.Orientation.Horizontal)
        self.deploy_slider.setRange(0, _SLIDER_STEPS)
        self.deploy_slider.setValue(_SLIDER_STEPS)
        self.deploy_slider.setAccessibleName("Deploy preview")
        self.deploy_slider.setToolTip("Shows every joint between its stowed angle (left) and its deployed angle "
                                      "(right) in the 3D view only")
        self.deploy_slider.valueChanged.connect(self._on_slider)
        self.deploy_value = QLabel()
        deploy.addWidget(self.deploy_slider, 1)
        deploy.addWidget(self.deploy_value)
        side.addLayout(deploy)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        set_role(self.summary, tone="secondary")
        side.addWidget(self.summary)
        side.addStretch(1)
        layout.addLayout(side, 3)
        tag(self.new_button, "model.joints")
        tag(self.remove_button, "model.joints")
        self.refresh()

    # -- reading ---------------------------------------------------------------------------------------------

    def current_joint(self):
        """The joint selected in the list, or None."""
        row = self.list.currentRow()
        return self._model.joints[row] if 0 <= row < len(self._model.joints) else None

    def refresh(self, select: str | None = None) -> None:
        """Fill the list from the model, keeping (or moving to) joint ``select``."""
        keep = select if select is not None else getattr(self.current_joint(), "name", None)
        self._loading = True
        self.list.clear()
        for joint in self._model.joints:
            self.list.addItem(joint.name + (f"  (solar array {joint.solar_array})" if joint.solar_array else ""))
        names = [joint.name for joint in self._model.joints]
        if names:
            self.list.setCurrentRow(names.index(keep) if keep in names else 0)
        self._loading = False
        self._show_joint()
        self._on_slider(self.deploy_slider.value())

    def _show_joint(self) -> None:
        joint = self.current_joint()
        self._loading, was = True, self._loading
        has = joint is not None
        for widget in (self.name_edit, self.carry_button, self.groups_button, self.origin, self.axis,
                       self.array_button, self.min_box, self.max_box, self.angle_box, self.stowed_check):
            widget.setEnabled(has)
        set_off_reason(self.remove_button, has, "Select a joint first.")
        self.deploy_slider.setEnabled(bool(self._model.joints))
        self.name_edit.setText(joint.name if has else "")
        self.carries_label.setText(self._carried_text(joint) if has else "")
        self.groups_menu.clear()
        for group in self._model.groups:
            action = self.groups_menu.addAction(group.name)
            action.setCheckable(True)
            action.setChecked(has and group.name in joint.groups)
            action.toggled.connect(lambda on, g=group.name: self._on_group_toggled(g, on))
        self.groups_button.setEnabled(has and bool(self._model.groups))
        self.origin.set_value(joint.origin_b_m if has else None)
        self.axis.set_value(joint.axis_b if has else None)
        for box, value in ((self.min_box, joint.min_deg if has else -180.0),
                           (self.max_box, joint.max_deg if has else 180.0),
                           (self.angle_box, joint.angle_deg if has else 0.0),
                           (self.stowed_box, joint.stowed_angle_deg if has and joint.stowed_angle_deg is not None
                            else 0.0)):
            box.setValue(float(value))
        self.stowed_check.setChecked(has and joint.stowed_angle_deg is not None)
        self.stowed_box.setEnabled(has and joint.stowed_angle_deg is not None)
        index = self._model.joints.index(joint) if has else None
        where = f"model.joints[{index}]" if has else "model.joints"
        for widget, name in ((self.name_edit, "name"), (self.carry_button, "parts"), (self.groups_button, "groups"),
                             (self.origin, "origin_b_m"), (self.axis, "axis_b"), (self.min_box, "min_deg"),
                             (self.max_box, "max_deg"), (self.angle_box, "angle_deg"),
                             (self.stowed_check, "stowed_angle_deg"), (self.stowed_box, "stowed_angle_deg"),
                             (self.array_button, "solar_array")):
            tag(widget, f"{where}.{name}" if has else where)
        self._show_summary(joint)
        self._loading = was

    def _carried_text(self, joint) -> str:
        parts = sorted(self._model.joint_parts(joint))
        groups = ", ".join(joint.groups)
        return (", ".join(parts) or "nothing") + (f" (groups {groups})" if groups else "")

    def _show_summary(self, joint) -> None:
        if joint is None:
            self.summary.setText("No joints yet. Select the parts a hinge turns (a solar panel, an antenna) in the "
                                 "parts list, then click New joint." if not self._model.joints
                                 else "Select a joint to edit it.")
            return
        problem = self._problem(joint)
        text = (f"{joint.name} turns {len(self._model.joint_parts(joint))} part(s) about its hinge line. At 0° they are "
                "where they are placed; the deployed model takes the deployed angle")
        text += (f", and the stowed one {joint.stowed_angle_deg:g}°." if joint.stowed_angle_deg is not None
                 else "; it does not move for launch.")
        if joint.solar_array:
            text += f" It is the solar array {joint.solar_array}."
        self.summary.setText(text + (f" {problem}" if problem else ""))

    def _problem(self, joint) -> str:
        """What is wrong with ``joint`` as typed, or ""."""
        if not joint.min_deg <= joint.max_deg:
            return "The lowest angle is above the highest."
        if not joint.min_deg <= joint.angle_deg <= joint.max_deg:
            return "The deployed angle is outside the limits."
        if joint.stowed_angle_deg is not None and not joint.min_deg <= joint.stowed_angle_deg <= joint.max_deg:
            return "The stowed angle is outside the limits."
        if not np.any(np.asarray(joint.axis_b, dtype=float)):
            return "The hinge direction must not be zero."
        return ""

    # -- editing ---------------------------------------------------------------------------------------------

    def new_joint(self, name: str = "hinge"):
        """A new joint carrying the parts selected in the parts list, its hinge
        point at the first one's position; returns it, or None with none
        selected."""
        parts = list(self._selected_parts())
        if not parts:
            self.summary.setText("Select one or more parts in the parts list first.")
            return None
        first = next(p for p in self._model.parts if p.name == parts[0])
        joint = ModelJointConfig(name=unique_joint_name(name, [j.name for j in self._model.joints]), parts=parts,
                                 origin_b_m=[float(v) for v in first.position_b_m])
        self._model.joints.append(joint)
        self.refresh(select=joint.name)
        self.changed.emit(f"New joint {joint.name}")
        return joint

    def remove_current(self) -> bool:
        joint = self.current_joint()
        if joint is None:
            return False
        self._model.joints.remove(joint)
        self.refresh()
        self.changed.emit(f"Remove joint {joint.name}")
        return True

    def carry_selected(self) -> bool:
        joint = self.current_joint()
        parts = list(self._selected_parts())
        if joint is None or not parts:
            return False
        joint.parts = parts
        self._show_joint()
        self.changed.emit(f"Edit joint {joint.name}")
        return True

    def link_array(self, array_name: str, which: str) -> bool:
        """The selected joint is solar array ``array_name``, on its ``which``
        line ("hinge" or "drive": :func:`array_hinge_line`); ``array_name``
        "" unlinks it (its line stays). Returns whether it could."""
        joint = self.current_joint()
        if joint is None:
            return False
        if array_name:
            array = next((a for a in self._solar_arrays() if a.name == array_name), None)
            if array is None:
                return False
            joint.origin_b_m, joint.axis_b = array_hinge_line(array, which)
        joint.solar_array = array_name
        self.refresh(select=joint.name)
        self.changed.emit(f"Edit joint {joint.name}")
        return True

    def _fill_array_menu(self) -> None:
        self.array_menu.clear()
        arrays = list(self._solar_arrays())
        if not arrays:
            action = self.array_menu.addAction("The spacecraft has no solar arrays")
            action.setEnabled(False)
        for array in arrays:
            self.array_menu.addAction(f"{array.name}: root hinge (folds the panel)",
                                      lambda n=array.name: self.link_array(n, "hinge"))
            self.array_menu.addAction(f"{array.name}: drive axis (turns it to the Sun)",
                                      lambda n=array.name: self.link_array(n, "drive"))
        joint = self.current_joint()
        if joint is not None and joint.solar_array:
            self.array_menu.addSeparator()
            self.array_menu.addAction("Not a solar array", lambda: self.link_array("", ""))

    def _on_group_toggled(self, group: str, on: bool) -> None:
        joint = self.current_joint()
        if joint is None or self._loading:
            return
        if on and group not in joint.groups:
            joint.groups.append(group)
        elif not on and group in joint.groups:
            joint.groups.remove(group)
        self.carries_label.setText(self._carried_text(joint))
        self.changed.emit(f"Edit joint {joint.name}")

    def _on_name_edited(self) -> None:
        joint = self.current_joint()
        if joint is None or self._loading:
            return
        name = self.name_edit.text().strip()
        if name == joint.name:
            return
        problem = name_error("joint", name) or (f"another joint is called {name!r}"
                                                if name in {j.name for j in self._model.joints} else None)
        if problem:
            self.name_edit.setText(joint.name)
            self.summary.setText(str(problem)[:1].upper() + str(problem)[1:] + ".")
            return
        old, joint.name = joint.name, name
        self.refresh(select=name)
        self.changed.emit(f"Rename joint {old} to {name}")

    def _on_edited(self) -> None:
        joint = self.current_joint()
        if joint is None or self._loading:
            return
        axis = self.axis.value()
        joint.origin_b_m = self.origin.value()
        joint.axis_b = axis if any(axis) else joint.axis_b  # a zero direction is not taken: the old one stays
        joint.min_deg, joint.max_deg = float(self.min_box.value()), float(self.max_box.value())
        joint.angle_deg = float(self.angle_box.value())
        joint.stowed_angle_deg = float(self.stowed_box.value()) if self.stowed_check.isChecked() else None
        self.stowed_box.setEnabled(self.stowed_check.isChecked())
        self._show_summary(joint)
        self.changed.emit(f"Edit joint {joint.name}")

    def deploy_fraction(self) -> float:
        """Where the Deploy slider is: 0 stowed, 1 deployed."""
        return self.deploy_slider.value() / _SLIDER_STEPS

    def set_deploy_fraction(self, fraction: float) -> None:
        """Move the Deploy slider to ``fraction`` (0 stowed, 1 deployed)."""
        self.deploy_slider.setValue(int(round(min(max(fraction, 0.0), 1.0) * _SLIDER_STEPS)))

    def _on_slider(self, value: int) -> None:
        self.deploy_value.setText(f"{value} %")
        if self._loading:
            return
        self.preview_changed.emit(None if value >= _SLIDER_STEPS or not self._model.joints
                                  else deployment_angles(self._model, value / _SLIDER_STEPS))
