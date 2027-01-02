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
"""The two dialogs of the user's own satellites in the gallery
(``engine.own_satellites``): :class:`SaveSatelliteDialog` saves a
spacecraft into it, and :class:`DescribeSatelliteDialog` changes the name,
the kind and the description of a saved one.

The picture is taken of the 3D view in the dialog, which the user turns as
they want it. An installation without the C++ 3D view saves the satellite
without a picture, and the gallery shows a sign in its place."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QVBoxLayout, QWidget)

from ..engine import own_satellites
from ..engine import satellite_gallery as gallery
from . import native_view3d
from .feedback import clear_dialog_error, show_dialog_error
from .theme import SPACE, TOKENS, on_change, set_role
from .value_sheet import ValueSheet
from .widgets import ComboBox, ScrollBody, finish_form

PREVIEW = QSize(420, 280)  # [px] the 3D view that the picture is taken of: the shape of a picture
_DRAWN_PX = 960  # [px] the square the picture is drawn on: twice as wide as the picture

SAVED_NOTE = ("It is saved with its 3D model, its mass, everything on board and its pointing mode, and is then in the "
              "gallery of every scenario. The orbit, the maneuvers, the station keeping, the payloads and a target that "
              "it points at belong to this scenario and are not saved.")
TURN_NOTE = "Turn it with the mouse. The picture in the gallery shows it from this side."
NO_VIEW_NOTE = "This installation has no C++ 3D view, so the satellite is saved without a picture."
NO_MODEL_NOTE = "This spacecraft has no 3D model, so the satellite is saved without a picture."
REPLACE_NOTE = ("You have a satellite with this name. This one takes its place. Scenarios that were made with the old one "
                "stay as they are.")


class _Dialog(QDialog):
    """A name, a kind and a description, and a button that stays off while
    the name cannot be one."""

    def __init__(self, title: str, parent: QWidget | None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self._own = own_satellites.listed()[0]
        self.satellite: own_satellites.OwnSatellite | None = None  # what was saved
        self.name_edit = QLineEdit()
        self.name_edit.setMaxLength(own_satellites.MAX_NAME_CHARS)
        self.kind_combo = ComboBox()
        self.kind_combo.addItems(gallery.KINDS)
        self.description_edit = QPlainTextEdit()
        self.description_edit.setTabChangesFocus(True)
        self.description_edit.setPlaceholderText("What it is for and what it carries")
        self.description_edit.setFixedHeight(4 * self.description_edit.fontMetrics().lineSpacing() + SPACE["md"])
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.save_button = self.buttons.button(QDialogButtonBox.StandardButton.Save)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.name_edit.textChanged.connect(self._on_name)

    def _form(self) -> QFormLayout:
        form = QFormLayout()
        form.addRow("Name", self.name_edit)
        form.addRow("Kind", self.kind_combo)
        form.addRow("Description", self.description_edit)
        return form

    def _show(self, satellite) -> None:
        """The words of ``satellite`` in the fields."""
        self.name_edit.setText(satellite.name)
        self.kind_combo.setCurrentIndex(max(0, self.kind_combo.findText(satellite.kind)))
        self.description_edit.setPlainText(satellite.description)

    def _description(self) -> str:
        return " ".join(self.description_edit.toPlainText().split())[:own_satellites.MAX_DESCRIPTION_CHARS]

    def _on_name(self, *_changed) -> None:
        clear_dialog_error(self)
        self.save_button.setEnabled(not own_satellites.name_problem(self.name_edit.text()))

    def _save(self) -> own_satellites.OwnSatellite:
        raise NotImplementedError

    def accept(self) -> None:
        try:
            self.satellite = self._save()
        except own_satellites.OwnSatelliteError as exc:
            show_dialog_error(self, str(exc))
            return
        super().accept()


class SaveSatelliteDialog(_Dialog):
    """Save ``spacecraft`` into the gallery. ``setup`` has the settings of
    its scenario and ``base_dir`` is where its mesh paths start. ``made_of``
    is the title of the satellite it was made of, "" when of none: a
    satellite of the user's offers to be replaced."""

    def __init__(self, spacecraft, setup: gallery.Setup, base_dir: Path | None = None, made_of: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__("Save to the gallery", parent)
        self._spacecraft, self._setup, self._base_dir = spacecraft, setup, base_dir
        self._derived, self._problem = None, ""
        self._native = None  # the C++ view of the satellite
        origin = next((satellite for satellite in self._own if satellite.title == made_of), None)
        self._view, self._up = self._first_view(origin)

        layout = QVBoxLayout(self)
        body = QHBoxLayout()
        body.setSpacing(SPACE["md"])
        layout.addLayout(body, 1)
        body.addLayout(self._build_preview())
        body.addWidget(ScrollBody(self._build_fields()), 1)
        layout.addWidget(self.buttons)
        if origin is None:
            self.name_edit.setText(spacecraft.name)
            built_in = next((satellite for satellite in gallery.SATELLITES if satellite.title == made_of), None)
            self.kind_combo.setCurrentIndex(0 if built_in is None else gallery.KINDS.index(built_in.kind))
        else:
            self._show(origin)
        self._on_name()
        if self._problem:
            show_dialog_error(self, self._problem)
        self.name_edit.setFocus()
        self.name_edit.selectAll()

    # -- building it ----------------------------------------------------------------------------------------------

    def _first_view(self, origin) -> tuple[tuple, tuple]:
        """Where the picture is seen from at first: as the satellite it was
        made of, or one of the app's with the same 3D model."""
        if origin is None and self._spacecraft.model is not None:
            same = gallery.model_sha256(self._spacecraft)
            origin = next((satellite for satellite in gallery.SATELLITES if satellite.facts["model_sha256"] == same), None)
        return (gallery.Satellite.view, gallery.Satellite.up) if origin is None else (origin.view, origin.up)

    def _build_preview(self) -> QVBoxLayout:
        from ..model3d import model as model3d

        column = QVBoxLayout()
        note = NO_MODEL_NOTE
        if self._spacecraft.model is not None:
            self._derived = model3d.derive(self._spacecraft.model, self._base_dir)
            if self._derived.errors:
                self._problem = f"Its 3D model has a problem: {self._derived.errors[0]}"
            note = TURN_NOTE
            if native_view3d.library() is None:
                note = NO_VIEW_NOTE
            else:
                from .native_model_view import NativeModelView

                self._native = NativeModelView(self)
                self._native.widget.setFixedSize(PREVIEW)  # the shape of the picture: a taller view cuts long arrays
                self._native.widget.setAccessibleName("3D view of the satellite")
                self._native.camera_moved.connect(self._on_turned)
                column.addWidget(self._native.widget)
                self._draw()
                on_change(self._on_theme)
        self.picture_note = set_role(QLabel(note), role="caption")
        self.picture_note.setWordWrap(True)
        self.picture_note.setMinimumWidth(PREVIEW.width() if self._native is not None else PREVIEW.width() // 2)
        column.addWidget(self.picture_note)
        column.addStretch(1)
        return column

    def _build_fields(self) -> QWidget:
        panel = QWidget()
        column = QVBoxLayout(panel)
        column.addStrut(PREVIEW.width() * 3 // 4)  # not a minimum width, which would cut a wider form
        column.setContentsMargins(0, 0, SPACE["sm"], 0)
        column.addLayout(self._form())
        self.replace_note = set_role(QLabel(REPLACE_NOTE), status="warning")
        self.saved_note = set_role(QLabel(SAVED_NOTE), tone="secondary")
        self.board_sheet = ValueSheet("On board", empty="Nothing", wrap=True)
        self.board_sheet.set_rows([("Mass", f"{self._spacecraft.dry_mass_kg:.4g}", "kg"),
                                   *((name, text, "") for name, text in gallery.on_board(self._spacecraft))])
        for widget in (self.replace_note, self.saved_note, self.board_sheet):
            column.addWidget(widget)
        for label in (self.replace_note, self.saved_note):
            label.setWordWrap(True)
        self.replace_note.hide()
        column.addStretch(1)
        finish_form(panel)
        return panel

    # -- the picture ------------------------------------------------------------------------------------------------

    def _draw(self) -> None:
        from .native_model_view import described
        from .satellite_picture import satellite_spec

        spec = satellite_spec(self._derived, self._view, self._up, "preview")
        spec["layout"]["paper_bgcolor"] = spec["layout"]["scene"]["bgcolor"] = TOKENS["bg.picture"]
        self._native.show(described(spec))

    def _on_theme(self, _mode: str) -> None:
        self._draw()

    def _on_turned(self, camera: dict) -> None:
        """The user turned the view: the picture is taken from there."""
        self._view, self._up = (tuple(camera[name][axis] for axis in "xyz") for name in ("eye", "up"))

    def _picture(self) -> bytes:
        """The picture as a PNG file, empty where none can be drawn."""
        if self._native is None:
            return b""
        from .satellite_picture import SatellitePainter, png

        painter = SatellitePainter(_DRAWN_PX)
        try:
            picture = painter.picture(self._derived, self._view, self._up)
        finally:
            painter.close()
        return b"" if picture is None else png(picture)

    # -- saving -----------------------------------------------------------------------------------------------------

    def _replaced(self):
        return own_satellites.named(self.name_edit.text(), self._own)

    def _on_name(self, *_changed) -> None:
        super()._on_name()
        replaces = self._replaced() is not None
        self.replace_note.setVisible(replaces)
        self.save_button.setText("Replace" if replaces else "Save")
        if self._problem:
            self.save_button.setEnabled(False)
            show_dialog_error(self, self._problem)

    def _save(self) -> own_satellites.OwnSatellite:
        return own_satellites.save(self._spacecraft, self._setup, self.name_edit.text(), self.kind_combo.currentText(),
                                   self._description(), picture=self._picture(), view=self._view, up=self._up,
                                   base_dir=self._base_dir, replaces=self._replaced())


class DescribeSatelliteDialog(_Dialog):
    """Change the name, the kind and the description of ``satellite``."""

    def __init__(self, satellite: own_satellites.OwnSatellite, parent: QWidget | None = None) -> None:
        super().__init__("Name and description", parent)
        self._before = satellite
        layout = QVBoxLayout(self)
        layout.addLayout(self._form())
        layout.addStretch(1)
        layout.addWidget(self.buttons)
        finish_form(self)
        self._show(satellite)
        self.resize(PREVIEW.width() + 2 * SPACE["lg"], self.sizeHint().height())
        self.name_edit.selectAll()

    def _save(self) -> own_satellites.OwnSatellite:
        other = own_satellites.named(self.name_edit.text(), self._own)
        if other is not None and other.key != self._before.key:
            raise own_satellites.OwnSatelliteError(f"You have another satellite called {other.name}.")
        return own_satellites.describe(self._before, self.name_edit.text(), self.kind_combo.currentText(),
                                       self._description())
