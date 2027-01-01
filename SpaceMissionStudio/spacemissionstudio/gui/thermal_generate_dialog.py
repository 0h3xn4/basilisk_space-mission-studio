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
"""The Generate dialog of the thermal model editor (decision TG-01): how
the thermal model is made from the 3D model, with a live preview of the
mesh. The model element size (or Auto), the contact coefficient and
whether touching and enclosed parts get contact conductors; per part,
whether it is included, its node (parts given one name share it), its
element size, shell thickness and conductivity, its node's material and a
coating for its faces. The preview is generated in a worker (CLAUDE.md:
nothing over 50 ms on the GUI thread) a moment after each change; the
dialog's :attr:`generated` is the model of the choices shown, and
Generate is enabled only when it is current. The choices land in the
section's records (TG-01); with **Keep these choices** (on by default)
they are also kept with the model as its ``generation`` (thermal section
version 6, decision MW-01), and the next Generate starts from them. The
element type (quadrilaterals or triangles, MW-02) is chosen for the
model and, where wanted, per part."""

from __future__ import annotations

import math

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
                               QHeaderView, QLabel, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..thermal import generate, geometry, library
from ..thermal import mesh as mesh_module
from .model_worker import SerialWorker
from .theme import set_role
from .theme.dialogs import prepare
from .thermal_map import prepare_drawing, preview_spec
from .units import typed_number
from .widgets import ComboBox, NumberField

#: The table's columns: (heading, tooltip).
COLUMNS = (
    ("Include", "Untick to leave the part out of the thermal model."),
    ("Part", "The 3D model's part."),
    ("Node", "The node the part goes to. Parts given the same name share one node (one capacity, their "
             "elements joined through their shells)."),
    ("Element [m]", "The part's element size [m]; blank: the model's. A node of several parts takes the "
                    "smallest."),
    ("Type", "The part's element shape: quad or triangle; blank: the model's. A node of several parts takes its "
             "first part's."),
    ("Shell t [m]", "The shell's thickness [m]; blank: from the part's mass, area and density."),
    ("Shell k [W/(m·K)]", "The shell's conductivity [W/(m·K)]; blank: the material's (aluminium 6061-T6 "
                          "when it names none)."),
    ("Material", "The node's material, for its specific heat; blank: the part's."),
    ("Coating", "A coating for every face of the part; blank: its material's optics."),
)
INCLUDE, PART, NODE, ELEMENT, TYPE, THICKNESS, CONDUCTIVITY, MATERIAL, COATING = range(len(COLUMNS))
#: The element types offered (MW-02): (label, schema value).
ELEMENT_TYPE_CHOICES = (("Quadrilaterals", "quad"), ("Triangles", "triangle"))
#: A part's element type cell: blank (the model's), quad or triangle.
PART_TYPES = ("", "quad", "triangle")
#: The contact coefficient's presets [W/(m^2*K)] (thermal.library, decision T-26).
CONTACT_PRESETS = (("Bare bolted joint", library.BARE_JOINT_W_M2_K),
                   ("Joint with a filler", library.FILLED_JOINT_W_M2_K),
                   ("Typed", None))
PREVIEW_DELAY_MS = 300  # a change waits this long for the next before the preview is made again
PREVIEW_SIZE = QSize(800, 600)  # [px] the room the 3D preview asks for; it can still get smaller
CAPTION = "Each node in its own colour; grey: left out"


class _PreviewBox(QWidget):
    """The preview's half of the dialog. The C++ 3D view asks for no room
    of its own, as a web page does, so its box asks for it: without this
    the dialog opened with a preview too small to see."""

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        return super().sizeHint().expandedTo(PREVIEW_SIZE)


class GenerateThermalDialog(QDialog):
    """Choose how the thermal model is generated, and see its mesh (module
    docstring). ``materials`` are the names the Material and Coating cells
    offer (the library's and the model's)."""

    def __init__(self, spacecraft, base_dir=None, materials: list[str] | tuple = (), replaces: bool = False,
                 parent: QWidget | None = None, recipe=None):
        super().__init__(parent)
        self.setWindowTitle("Generate the thermal model from the 3D model")
        self.setModal(True)
        self._spacecraft = spacecraft
        self._base_dir = base_dir
        self._materials = [""] + [m for m in materials if m]
        self._geom = None
        self.generated: generate.Generated | None = None
        self._figure: tuple | None = None  # (edges, (figure, JSON text)) of the preview shown
        self._shown_options = None
        self._suggested = mesh_module.suggested_element_size_m(spacecraft.model)
        self._worker = SerialWorker(self)
        self._worker.finished.connect(self._on_generated)
        self._drawer = SerialWorker(self)  # the preview's figure again, for the edges switch
        self._drawer.finished.connect(self._on_drawn)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(PREVIEW_DELAY_MS)
        self._timer.timeout.connect(self._refresh)

        layout = QVBoxLayout(self)
        intro = QLabel("A node per part, always meshed into elements, every face with its material's optics, and "
                       "contact conductors between parts that touch. Change what you need; the preview follows."
                       + (" Generate replaces the nodes, faces and conductors; heat pipes, heaters, dissipation and "
                          "cases are kept." if replaces else ""))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.splitter = splitter = QSplitter(Qt.Orientation.Horizontal)
        self._halved = False
        splitter.addWidget(self._build_choices())
        splitter.addWidget(self._build_preview())
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.generate_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.generate_button.setText("Generate")
        self.generate_button.setToolTip("Replace the nodes, faces and conductors with the model in the preview.")
        self.generate_button.setEnabled(False)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.keep_check = QCheckBox("Keep these choices for the next Generate")
        self.keep_check.setChecked(True)
        self.keep_check.setToolTip("Save the choices with the thermal model, so Generate opens with them again. "
                                   "The model is then saved as thermal section version 6, which SpaceMissionStudio "
                                   "2.29 and earlier cannot open.")
        bottom = QHBoxLayout()
        bottom.addWidget(self.keep_check)
        bottom.addStretch(1)
        bottom.addWidget(self.buttons)
        layout.addLayout(bottom)
        prepare(self)
        self._fill_parts()
        self.recipe_note = ""  # what of a kept recipe no longer applies (parts no longer in the 3D model)
        if recipe is not None:
            self._apply_recipe(recipe)
        self._changed()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt's name
        """On the first show, the choices and the preview share the width."""
        super().showEvent(event)
        if not self._halved:
            self._halved = True
            total = sum(self.splitter.sizes())
            self.splitter.setSizes([total // 2, total - total // 2])

    # -- the choices ---------------------------------------------------------------------------------------------
    def _build_choices(self) -> QWidget:
        box = QWidget()
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        size_row = QHBoxLayout()
        self.auto_size_check = QCheckBox("Auto")
        self.auto_size_check.setChecked(True)
        self.auto_size_check.setToolTip(f"The size suggested for about 4000 elements: {self._suggested:g} m.")
        self.size_field = NumberField("m", 0.001, 10.0, 3, 0.01, self._suggested)
        self.size_field.setAccessibleName("Element size")
        self.size_field.setToolTip("The model's element size [m]: smaller is more detailed and slower to solve.")
        self.size_field.setEnabled(False)
        size_row.addWidget(self.auto_size_check)
        size_row.addWidget(self.size_field, 1)
        form.addRow("Element size", size_row)
        self.type_combo = ComboBox()
        for label, value in ELEMENT_TYPE_CHOICES:
            self.type_combo.addItem(label, value)
        self.type_combo.setAccessibleName("Element type")
        self.type_combo.setToolTip("Quadrilaterals follow a box's or a panel's edges. Triangles cut each element in "
                                   "two, and cut a sphere's or an imported mesh's triangles to size (thermal section "
                                   "version 6).")
        form.addRow("Element type", self.type_combo)
        contact_row = QHBoxLayout()
        self.contact_combo = ComboBox()
        for label, value in CONTACT_PRESETS:
            self.contact_combo.addItem(label if value is None else f"{label} ({value:.0f} W/(m²·K))", value)
        self.contact_combo.setAccessibleName("Contact coefficient preset")
        self.contact_combo.setToolTip("The joint conductance per area of the contact conductors (NASA GSFC "
                                      "measurements, decision T-26), or Typed for your own value.")
        self.contact_field = NumberField("W/(m²·K)", 0.0, 1.0e6, 1, 10.0, round(library.BARE_JOINT_W_M2_K, 1))
        self.contact_field.setAccessibleName("Contact coefficient")
        self.contact_field.setToolTip("The contact conductors' coefficient [W/(m²·K)]: conductance = it x the "
                                      "touching area.")
        self.contact_field.setEnabled(False)
        contact_row.addWidget(self.contact_combo)
        contact_row.addWidget(self.contact_field, 1)
        form.addRow("Contact coefficient", contact_row)
        self.contacts_check = QCheckBox("Contact conductor where two parts touch")
        self.contacts_check.setChecked(True)
        self.contacts_check.setToolTip("Over the exact touching area of the faces (polygon clipping).")
        self.mounts_check = QCheckBox("Mount each enclosed part on its holder")
        self.mounts_check.setChecked(True)
        self.mounts_check.setToolTip("A part inside another (out of the surface model) is joined to it over its "
                                     "largest face.")
        form.addRow("", self.contacts_check)
        form.addRow("", self.mounts_check)
        column.addLayout(form)
        self.parts_table = QTableWidget(0, len(COLUMNS))
        self.parts_table.setHorizontalHeaderLabels([heading for heading, _tip in COLUMNS])
        for index, (_heading, tip) in enumerate(COLUMNS):
            self.parts_table.horizontalHeaderItem(index).setToolTip(tip)
        self.parts_table.setAccessibleName("Parts")
        self.parts_table.setToolTip("One row per part of the 3D model (and per flexible array).")
        self.parts_table.verticalHeader().setVisible(False)
        self.parts_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.parts_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        column.addWidget(self.parts_table, 1)

        self.auto_size_check.toggled.connect(self._on_auto)
        self.size_field.valueChanged.connect(self._changed)
        self.type_combo.currentIndexChanged.connect(self._changed)
        self.contact_combo.currentIndexChanged.connect(self._on_preset)
        self.contact_field.valueChanged.connect(self._changed)
        self.contacts_check.toggled.connect(self._changed)
        self.mounts_check.toggled.connect(self._changed)
        self.parts_table.itemChanged.connect(self._changed)
        return box

    def _build_preview(self) -> QWidget:
        from .model_view_widget import ModelViewWidget

        box = _PreviewBox()
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        self.preview = ModelViewWidget()
        self.preview.setToolTip("The mesh of the choices, each node in its own colour; hover an element for its "
                                "node and part.")
        column.addWidget(self.preview, 1)
        self.edges_check = QCheckBox("Element edges")
        self.edges_check.setChecked(True)
        self.edges_check.setToolTip("Draw each element's outline in the preview.")
        self.edges_check.toggled.connect(self._show_preview)
        column.addWidget(self.edges_check)
        self.summary_label = set_role(QLabel("Making the preview..."), tone="secondary")
        self.summary_label.setWordWrap(True)
        self.summary_label.setAccessibleName("Preview summary")
        column.addWidget(self.summary_label)
        return box

    def _fill_parts(self) -> None:
        model = self._spacecraft.model
        names = [part.name for part in model.parts]
        names += [geometry.array_part(a.name) for a in (getattr(self._spacecraft, "solar_arrays", None) or [])]
        default = self._default_nodes = generate.default_nodes(model)
        table = self.parts_table
        table.blockSignals(True)
        table.setRowCount(len(names))
        for row, name in enumerate(names):
            include = QTableWidgetItem()
            include.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            include.setCheckState(Qt.CheckState.Checked)
            include.setToolTip(COLUMNS[INCLUDE][1])
            table.setItem(row, INCLUDE, include)
            part = QTableWidgetItem(name)
            part.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            table.setItem(row, PART, part)
            array = name.startswith("solar array ")
            for col in (NODE, ELEMENT, THICKNESS, CONDUCTIVITY):
                item = QTableWidgetItem("" if col != NODE else default.get(name) or generate.node_name(name))
                if array:  # a flexible array keeps its own node and its coatings (T-37)
                    item.setFlags(Qt.ItemFlag.ItemIsEnabled)
                table.setItem(row, col, item)
            kind = ComboBox()
            kind.addItems(PART_TYPES)
            kind.setAccessibleName(f"Element type of {name}")
            kind.setToolTip(COLUMNS[TYPE][1])
            kind.currentIndexChanged.connect(self._changed)
            table.setCellWidget(row, TYPE, kind)
            for col in (MATERIAL, COATING):
                combo = ComboBox()
                combo.addItems(self._materials)
                combo.setAccessibleName(f"{COLUMNS[col][0]} of {name}")
                combo.setToolTip(COLUMNS[col][1])
                combo.setEnabled(not array)
                combo.currentIndexChanged.connect(self._changed)
                table.setCellWidget(row, col, combo)
        table.blockSignals(False)

    # -- reading the choices -------------------------------------------------------------------------------------
    def options(self) -> generate.GenerateOptions:
        """The choices shown, as :class:`thermal.generate.GenerateOptions`.
        Raises ValueError naming the cell when a number cannot be read."""
        size = "auto" if self.auto_size_check.isChecked() else float(self.size_field.value())
        parts = {}
        table = self.parts_table
        for row in range(table.rowCount()):
            name = table.item(row, PART).text()
            node = table.item(row, NODE).text().strip()
            choice = generate.PartChoice(
                include=table.item(row, INCLUDE).checkState() == Qt.CheckState.Checked,
                node="" if name.startswith("solar array ") or node == self._default_nodes.get(name) else node,
                element_size_m=self._number(row, ELEMENT, name),
                element_type=table.cellWidget(row, TYPE).currentText(),
                thickness_m=self._number(row, THICKNESS, name),
                conductivity_w_m_k=self._number(row, CONDUCTIVITY, name),
                material=table.cellWidget(row, MATERIAL).currentText(),
                coating=table.cellWidget(row, COATING).currentText())
            if choice != generate.PartChoice():
                parts[name] = choice
        preset = self.contact_combo.currentData()
        coefficient = float(preset) if preset is not None else float(self.contact_field.value())
        return generate.GenerateOptions(element_size_m=size, element_type=self.type_combo.currentData(),
                                        contact_coefficient_w_m2_k=coefficient,
                                        contacts=self.contacts_check.isChecked(),
                                        mounts=self.mounts_check.isChecked(), parts=parts)

    @property
    def recipe(self):
        """The choices of the model shown as the section's ``generation``
        (MW-01), or None when Keep these choices is off or no model is shown."""
        if not self.keep_check.isChecked() or self._shown_options is None:
            return None
        return generate.recipe_of(self._shown_options)

    def _apply_recipe(self, recipe) -> None:
        """Show a kept ``generation`` (MW-01): the model's choices and each
        part's still in the 3D model; the others are named in
        :attr:`recipe_note`."""
        options = generate.options_of(recipe)
        widgets = (self.auto_size_check, self.size_field, self.type_combo, self.contact_combo, self.contact_field,
                   self.contacts_check, self.mounts_check, self.parts_table)
        for widget in widgets:
            widget.blockSignals(True)
        try:
            auto = options.element_size_m == "auto"
            self.auto_size_check.setChecked(auto)
            self.size_field.setEnabled(not auto)
            if not auto:
                self.size_field.setValue(float(options.element_size_m))
            self.type_combo.setCurrentIndex(max(0, self.type_combo.findData(options.element_type)))
            preset = next((k for k, (_label, value) in enumerate(CONTACT_PRESETS)
                           if value is not None and value == options.contact_coefficient_w_m2_k), None)
            self.contact_combo.setCurrentIndex(len(CONTACT_PRESETS) - 1 if preset is None else preset)
            self.contact_field.setEnabled(preset is None)
            self.contact_field.setValue(round(float(options.contact_coefficient_w_m2_k), 1))
            self.contacts_check.setChecked(options.contacts)
            self.mounts_check.setChecked(options.mounts)
            table = self.parts_table
            rows = {table.item(r, PART).text(): r for r in range(table.rowCount())}
            for name, choice in options.parts.items():
                row = rows.get(name)
                if row is None:
                    continue
                table.item(row, INCLUDE).setCheckState(Qt.CheckState.Checked if choice.include
                                                       else Qt.CheckState.Unchecked)
                if choice.node and table.item(row, NODE).flags() & Qt.ItemFlag.ItemIsEditable:
                    table.item(row, NODE).setText(choice.node)
                for col, value in ((ELEMENT, choice.element_size_m), (THICKNESS, choice.thickness_m),
                                   (CONDUCTIVITY, choice.conductivity_w_m_k)):
                    if value is not None and table.item(row, col).flags() & Qt.ItemFlag.ItemIsEditable:
                        table.item(row, col).setText(f"{value:g}")
                for col, value in ((TYPE, choice.element_type), (MATERIAL, choice.material),
                                   (COATING, choice.coating)):
                    combo = table.cellWidget(row, col)
                    found = combo.findText(value)
                    if value and found < 0 and col != TYPE:  # a material no longer offered: keep it shown
                        combo.addItem(value)
                        found = combo.findText(value)
                    combo.blockSignals(True)
                    combo.setCurrentIndex(max(found, 0))
                    combo.blockSignals(False)
        finally:
            for widget in widgets:
                widget.blockSignals(False)
        gone = sorted(set(options.parts) - set(rows))
        if gone:
            self.recipe_note = ("The kept choices name parts no longer in the 3D model, passed over: "
                                + ", ".join(gone) + ".")

    def _number(self, row: int, col: int, part: str) -> float | None:
        text = self.parts_table.item(row, col).text().strip()
        if not text:
            return None
        try:
            value = typed_number(text)
        except ValueError as exc:
            raise ValueError(f"{part}, {COLUMNS[col][0]}: {exc}") from None
        if not math.isfinite(value) or value <= 0.0:
            raise ValueError(f"{part}, {COLUMNS[col][0]}: give a number above 0, or leave it blank")
        return value

    # -- the preview ---------------------------------------------------------------------------------------------
    def _on_auto(self, auto: bool) -> None:
        self.size_field.setEnabled(not auto)
        self._changed()

    def _on_preset(self, _index: int) -> None:
        value = self.contact_combo.currentData()
        self.contact_field.setEnabled(value is None)
        if value is not None:
            self.contact_field.blockSignals(True)
            self.contact_field.setValue(round(float(value), 1))  # shown; the preset's exact value is used
            self.contact_field.blockSignals(False)
        self._changed()

    def _changed(self, *_args) -> None:
        self.generate_button.setEnabled(False)
        self.summary_label.setText("Making the preview...")
        self._timer.start()

    def busy(self) -> bool:
        """A preview is waiting or being made."""
        return self._timer.isActive() or self._worker.busy or self._drawer.busy

    def done(self, result: int) -> None:
        """Generate, Cancel or close: no preview is started or shown after
        this (decision K44-14). A change just before it left the timer
        running: its preview started in the closed dialog, and the
        dialog's deletion then waited for that job on the GUI thread."""
        self._timer.stop()
        self._worker.cancel()
        self._drawer.cancel()
        super().done(result)

    def _refresh(self) -> None:
        try:
            options = self.options()
        except ValueError as exc:
            self.summary_label.setText(str(exc))
            return
        spacecraft, base_dir, geom = self._spacecraft, self._base_dir, self._geom
        edges, revision = self.edges_check.isChecked(), self.preview.revision

        def job():
            built = geom if geom is not None else geometry.build(
                spacecraft.model, base_dir, arrays=list(getattr(spacecraft, "solar_arrays", None) or []))
            made = generate.generate(spacecraft, base_dir, geom=built, options=options)
            figure = None
            if made.mesh is not None:  # the drawing and its JSON (about 50 ms) here, not on the GUI thread
                figure = _built(made, edges, revision)
            return options, built, made, figure

        self._worker.request(job)

    def _on_generated(self, result, error: str) -> None:
        if result is None:
            self.generated = None
            self.summary_label.setText(f"Could not generate: {error}")
            return
        self._shown_options, self._geom, self.generated, self._figure = result
        made = self.generated
        elements = len(made.mesh.elements) if made.mesh is not None else 0
        self.summary_label.setText(f"{len(made.thermal.nodes)} nodes, {elements} elements, "
                                   f"{len(made.thermal.conductors)} contact conductors."
                                   + (f" {self.recipe_note}" if self.recipe_note else ""))
        self.generate_button.setEnabled(not self._timer.isActive())
        self._show_preview()

    def _show_preview(self, *_args) -> None:
        """Show the worker's figure; with the edges switched since, have it
        drawn again in the worker."""
        made = self.generated
        if made is None or made.mesh is None or self._figure is None:
            return
        edges = self.edges_check.isChecked()
        if self._figure[0] != edges:
            revision = self.preview.revision
            self._drawer.request(lambda: (made, _built(made, edges, revision)))
            return
        self.preview.show_built_preview(made.mesh, made.owner, CAPTION, edges, self._figure[1])

    def _on_drawn(self, result, _error: str) -> None:
        if result is None or result[0] is not self.generated:
            return
        self._figure = result[1]
        self._show_preview()


def _built(made, edges: bool, revision: int) -> tuple:
    """``(edges, (figure, its text for the view))`` of ``made``'s preview (in a worker)."""
    from .model_view_widget import prepared

    prepare_drawing(made.mesh)
    spec = preview_spec(made.mesh, made.owner, CAPTION, edges, revision=revision)
    return edges, prepared(spec)
