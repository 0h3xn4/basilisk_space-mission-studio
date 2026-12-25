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
"""The project material library window (thermal review R10, decisions
ML-01 to ML-07): edit a material library file (``config.material_library``)
and link it to the spacecraft's 3D model, whose materials then hold a copy
of the file's.

The table edits the file, not the model: **Save** writes it, and
**Use in this spacecraft** saves it and copies its materials into the
model (``model_changed`` then tells the form). The line under the table
says whether the model's copies are the file's.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
                               QWidget)

from ..config import material_library as ml
from ..schema.scenario import MaterialConfig
from .theme import set_role
from .theme.dialogs import prepare
from .thermal_editor import RecordTable

#: The table's columns: every field of a library material, so a file reads and saves whole.
COLUMNS = (("name", "Name", "s"), ("solar_absorptance", "α BOL [-]", "f?"),
           ("solar_absorptance_eol", "α EOL [-]", "f?"), ("emissivity", "ε BOL [-]", "f?"),
           ("emissivity_eol", "ε EOL [-]", "f?"), ("eol_years", "EOL reached at [years]", "f?"),
           ("conductivity_w_m_k", "Conductivity [W/(m·K)]", "f?"),
           ("specific_heat_j_kg_k", "Specific heat [J/(kg·K)]", "f?"), ("density_kg_m3", "Density [kg/m³]", "f?"),
           ("melting_temperature_k", "Melting point [K]", "f?"), ("heat_of_fusion_j_kg", "Heat of fusion [J/kg]", "f?"),
           ("ao_erosion_yield_cm3_atom", "AO erosion yield [cm³/atom]", "f?"), ("source", "Source", "s"))
_FILTER = f"Material library (*{ml.SUFFIX});;JSON (*.json);;All files (*)"


class MaterialLibraryDialog(QDialog):
    """Edit a material library file and link it to the model (module
    docstring). ``spacecraft_provider`` gives the spacecraft whose
    ``model`` the link changes (None or no model: the file only)."""

    model_changed = Signal()

    def __init__(self, spacecraft_provider: Callable[[], object] | None = None,
                 base_dir_provider: Callable[[], object] | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Material library")
        self._spacecraft_provider = spacecraft_provider
        self._base_dir_provider = base_dir_provider
        self.path: Path | None = None  # the file the table shows; None: a new library not saved yet
        layout = QVBoxLayout(self)
        intro = QLabel("Your project's own optics and materials, kept in one file that several scenarios share. "
                       "A material with end-of-life optics moves toward them with the mission age of a thermal "
                       "case (Thermal model › Solver › Mission age, or a case's override).")
        intro.setWordWrap(True)
        set_role(intro, tone="secondary")
        layout.addWidget(intro)
        files = QHBoxLayout()
        self.new_button = QPushButton("New")
        self.new_button.setToolTip("Start an empty library (the file is written on Save)")
        self.new_button.clicked.connect(self.new_library)
        self.open_button = QPushButton("Open...")
        self.open_button.setToolTip("Open a material library file")
        self.open_button.clicked.connect(self._on_open)
        self.save_button = QPushButton("Save")
        self.save_button.setToolTip("Write the table to the library file")
        self.save_button.clicked.connect(self._on_save)
        self.save_as_button = QPushButton("Save as...")
        self.save_as_button.setToolTip("Write the table to another library file")
        self.save_as_button.clicked.connect(self._on_save_as)
        for button in (self.new_button, self.open_button, self.save_button, self.save_as_button):
            files.addWidget(button)
        files.addStretch(1)
        self.file_label = set_role(QLabel(""), tone="secondary")
        files.addWidget(self.file_label)
        layout.addLayout(files)
        self.table = RecordTable(MaterialConfig, COLUMNS, [])
        self.table.model_.dataChanged.connect(self._refresh)
        layout.addWidget(self.table, 1)
        rows = QHBoxLayout()
        self.add_button = QPushButton("Add material")
        self.add_button.setToolTip("Add a row with a free name; type its values and where they come from")
        self.add_button.clicked.connect(self.add_material)
        self.remove_button = QPushButton("Remove material")
        self.remove_button.setToolTip("Remove the selected row")
        self.remove_button.clicked.connect(self._on_remove)
        rows.addWidget(self.add_button)
        rows.addWidget(self.remove_button)
        rows.addStretch(1)
        self.link_button = QPushButton("Use in this spacecraft")
        self.link_button.clicked.connect(self._on_link)
        self.unlink_button = QPushButton("Unlink")
        self.unlink_button.clicked.connect(self._on_unlink)
        rows.addWidget(self.link_button)
        rows.addWidget(self.unlink_button)
        layout.addLayout(rows)
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        prepare(self)
        self.resize(1100, 520)
        self._open_linked()

    # -- what the window works on -------------------------------------------------------------------
    def _model(self):
        spacecraft = self._spacecraft_provider() if self._spacecraft_provider else None
        return getattr(spacecraft, "model", None)

    def _base_dir(self):
        return self._base_dir_provider() if self._base_dir_provider else None

    def _open_linked(self) -> None:
        """Show the model's linked file, or its copies when the file is gone."""
        model = self._model()
        link = getattr(model, "material_library", None)
        if link is None:
            self._refresh()
            return
        path = ml.resolve(link.path, self._base_dir())
        try:
            self.open_file(path)
        except ml.LibraryError:
            self.path = path
            self.table.set_records([m for m in model.materials if m.library])
            self._refresh()

    def materials(self) -> list[MaterialConfig]:
        """The table's materials (raises ValueError for a cell that does not read)."""
        return self.table.records("materials")

    # -- the file ------------------------------------------------------------------------------------
    def new_library(self) -> None:
        self.path = None
        self.table.set_records([])
        self._refresh()

    def open_file(self, path) -> None:
        """Show library file ``path`` (raises ``LibraryError``)."""
        materials = ml.read(path)
        self.path = Path(path)
        self.table.set_records(materials)
        self._refresh()

    def save_file(self, path) -> bool:
        """Write the table to ``path``; the status line says why not."""
        try:
            ml.write(path, self.materials())
        except (ValueError, OSError) as exc:
            self.status_label.setText(f"Not saved: {exc}")
            return False
        self.path = Path(path)
        self._refresh()
        self.status_label.setText(f"Saved {self.path.name}. " + self.status_label.text())
        return True

    def _on_open(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open a material library", str(self._base_dir() or ""), _FILTER)
        if path:
            try:
                self.open_file(path)
            except ml.LibraryError as exc:
                self.status_label.setText(str(exc))

    def _on_save(self) -> None:
        if self.path is None:
            self._on_save_as()
        else:
            self.save_file(self.path)

    def _on_save_as(self) -> None:
        start = str(Path(self._base_dir() or ".") / f"project{ml.SUFFIX}")
        path, _ = QFileDialog.getSaveFileName(self, "Save the material library", start, _FILTER)
        if path:
            self.save_file(path)

    # -- the rows ------------------------------------------------------------------------------------
    def add_material(self) -> None:
        from ..config import materials as built_in

        taken = set(self.table.column_texts("name")) | set(built_in.MATERIALS)
        n = 1
        while f"material-{n}" in taken:
            n += 1
        self.table.add_record(MaterialConfig(f"material-{n}"))
        self._refresh()

    def _on_remove(self) -> None:
        self.table.remove_current()
        self._refresh()

    # -- the link ------------------------------------------------------------------------------------
    def link(self) -> bool:
        """Save the table and copy its materials into the model."""
        model = self._model()
        if model is None or self.path is None or not self.save_file(self.path):
            return False
        try:
            names = ml.link(model, self.path, self._base_dir())
        except ml.LibraryError as exc:
            self.status_label.setText(f"Not linked: {exc}")
            return False
        self.model_changed.emit()
        self._refresh()
        self.status_label.setText(f"The spacecraft now uses the library's {len(names)} materials. "
                                  + self.status_label.text())
        return True

    def _on_link(self) -> None:
        self.link()

    def _on_unlink(self) -> None:
        model = self._model()
        if model is not None and model.material_library is not None:
            ml.unlink(model)
            self.model_changed.emit()
            self._refresh()

    def _refresh(self, *_args) -> None:
        """The file line, the buttons and the status line as they stand."""
        model = self._model()
        self.file_label.setText(str(self.path) if self.path is not None else "New library, not saved")
        self.remove_button.setEnabled(self.table.row_count() > 0)
        self.remove_button.setToolTip("Remove the selected row" if self.table.row_count() else
                                      "Off: the library has no material")
        if model is None:
            self.link_button.setEnabled(False)
            self.link_button.setToolTip("Off: the spacecraft has no 3D model, whose materials the library feeds")
        elif self.path is None:
            self.link_button.setEnabled(False)
            self.link_button.setToolTip("Off: save the library to a file first (Save as...)")
        else:
            self.link_button.setEnabled(True)
            self.link_button.setToolTip("Save the library and copy its materials into the spacecraft's 3D model, "
                                        "which keeps the copies, so a run never reads the file")
        linked = model is not None and model.material_library is not None
        self.unlink_button.setEnabled(linked)
        self.unlink_button.setToolTip("End the link: the copies stay, as the model's own materials" if linked else
                                      "Off: the spacecraft uses no library file")
        self.status_label.setText(ml.status(model, self._base_dir()).text if model is not None else
                                  "No 3D model: the library is edited as a file only.")
