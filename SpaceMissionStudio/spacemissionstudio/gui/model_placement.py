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

"""The 3D model editor's placement row and its two small dialogs (model
editor review slice S5, ME-06): turn the selected part by 90 degrees
about a body axis, place it against another part's face, point one of
its axes along a body direction, and make a mirrored copy. The geometry
is :mod:`spacemissionstudio.model3d.placement`; the editor writes the
result into the part's position and rotation (one undo step each).

The dialogs are plain :class:`QDialog` objects made by functions, with
their fields returned beside them, so a test can fill them in and the
editor reads them back.
"""

from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QMenu, QPushButton, \
    QToolButton, QVBoxLayout, QWidget

from ..model3d.placement import ALIGNMENTS, AXES, PLANES
from .theme import set_role
from .widgets import ComboBox, finish_form, own_tooltip, precise_spin

_AXIS_LABELS = {"+x": "+x", "-x": "\u2212x", "+y": "+y", "-y": "\u2212y", "+z": "+z", "-z": "\u2212z"}
_ALIGNMENT_LABELS = {"centre": "Centred on the face", "keep": "Where it is now (slide only along the normal)"}


def _axis_combo(current: str) -> ComboBox:
    combo = ComboBox()
    for axis in AXES:
        combo.addItem(_AXIS_LABELS[axis], axis)
    combo.setCurrentIndex(combo.findData(current))
    return combo


def _buttons(dialog: QDialog, layout) -> None:
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)


def place_against_dialog(part_name: str, targets: list[str], parent: QWidget | None = None):
    """``(dialog, fields)``: place ``part_name`` against a face of one of
    ``targets``. ``fields`` has ``target``, ``target_face``, ``own_face``,
    ``offset`` and ``alignment``."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(f"Place {part_name} against a face")
    layout = QVBoxLayout(dialog)
    note = QLabel(f"{part_name} turns the least it must to face the other part, then moves so its face lies on "
                  "the other part's face, with the gap below. Faces are those of each part's box, in its own axes.")
    note.setWordWrap(True)
    layout.addWidget(note)
    form = QFormLayout()
    fields = SimpleNamespace(target=ComboBox(), target_face=_axis_combo("+z"), own_face=_axis_combo("-z"),
                             offset=precise_spin(-100.0, 100.0, 0.0, decimals=4, step=0.01, suffix=" m"),
                             alignment=ComboBox())
    for name in targets:
        fields.target.addItem(name, name)
    for key in ALIGNMENTS:
        fields.alignment.addItem(_ALIGNMENT_LABELS[key], key)
    form.addRow("Against part", fields.target)
    form.addRow("Its face", fields.target_face)
    form.addRow(f"Face of {part_name}", fields.own_face)
    form.addRow("Gap", fields.offset)
    form.addRow("In the face's plane", fields.alignment)
    layout.addLayout(form)
    _buttons(dialog, layout)
    finish_form(dialog)
    return dialog, fields


def point_axis_dialog(part_name: str, parent: QWidget | None = None):
    """``(dialog, fields)``: point one of the part's own axes along a body
    direction. ``fields`` has ``local_axis`` and ``direction``."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(f"Point an axis of {part_name}")
    layout = QVBoxLayout(dialog)
    note = QLabel("The part turns the least it must so that its axis points that way.")
    note.setWordWrap(True)
    layout.addWidget(note)
    form = QFormLayout()
    fields = SimpleNamespace(local_axis=_axis_combo("+z"), direction=_axis_combo("+x"))
    form.addRow(f"Axis of {part_name}", fields.local_axis)
    form.addRow("Points along body", fields.direction)
    layout.addLayout(form)
    _buttons(dialog, layout)
    finish_form(dialog)
    return dialog, fields


class PlacementRow(QWidget):
    """The buttons of the part form's **Place** row. Its owner connects
    ``turn_axis`` with the two turn buttons, and the other buttons."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        turn = QHBoxLayout()
        self.turn_axis = ComboBox()
        for plane in PLANES:
            self.turn_axis.addItem(f"About body {plane}", plane)
        self.turn_axis.setAccessibleName("Turn about")
        self.turn_minus = QPushButton("\u221290°")
        self.turn_plus = QPushButton("+90°")
        own_tooltip(self.turn_minus, "Turns the part a quarter turn clockwise about the chosen body axis, seen "
                                     "from its tip (Ctrl+[).")
        own_tooltip(self.turn_plus, "Turns the part a quarter turn anticlockwise about the chosen body axis, seen "
                                    "from its tip (Ctrl+]).")
        turn.addWidget(self.turn_axis, 1)
        turn.addWidget(self.turn_minus)
        turn.addWidget(self.turn_plus)
        column.addLayout(turn)
        actions = QHBoxLayout()
        self.place_button = QPushButton("Place against...")
        own_tooltip(self.place_button, "Puts a face of this part on a face of another part, facing it, with a gap.")
        self.point_button = QPushButton("Point an axis...")
        own_tooltip(self.point_button, "Turns the part so one of its own axes points along a body axis.")
        self.mirror_button = QToolButton()
        set_role(self.mirror_button, tertiary=True)  # framed, as the buttons beside it
        self.mirror_button.setText("Mirror copy")
        self.mirror_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        own_tooltip(self.mirror_button, "Adds a mirrored copy of this part across a body plane, with +y and -y "
                                        "swapped in its name (for a y mirror).")
        self.mirror_menu = QMenu(self.mirror_button)
        self.mirror_button.setMenu(self.mirror_menu)
        for widget in (self.place_button, self.point_button, self.mirror_button):
            actions.addWidget(widget)
        column.addLayout(actions)
