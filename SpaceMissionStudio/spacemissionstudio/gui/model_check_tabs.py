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

"""Two tabs of the 3D model editor that read the model without changing
its geometry (model editor review, wave 2):

- :class:`MassReportTab` (slice S7, findings ME-09 and ME-13): one row per
  part and equipment item (mass, share, centre of mass, volume, area,
  material), the inertia about the centre of mass, body point B or a
  point of the user's, the counted parts with no mass, a mass spread over
  parts by volume, and exports that the mass import reads back
  (:mod:`~spacemissionstudio.model3d.mass_report`).
- :class:`CheckTab` (slice S6): the shortest distance between two parts,
  drawn in the 3D view; the bounding box of the model or of the selected
  part; and the checks of :func:`~spacemissionstudio.model3d.measure.check`
  (overlapping parts, an inner part whose faces count as facets, a mesh
  wound inside out).

Both are refreshed by the editor after each recompute while they are
shown (:meth:`refresh`), and when they are shown again: the checks cost a
few tens of milliseconds on a detailed model.
"""

from __future__ import annotations

import copy
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

from ..model3d import mass_report, measure
from . import file_places
from .data_table import DataTable, Row
from .feedback import report as say
from .model_worker import BACKGROUND_PARTS, BACKGROUND_TRIANGLES, SerialWorker, triangle_count
from .theme import SPACE, set_role
from .value_sheet import NoteList, ValueSheet, ValueTable
from .widgets import ComboBox, finish_form, precise_spin, set_off_reason

_REFERENCE_LABELS = {"center_of_mass": "Its centre of mass", "origin": "Body point B (the origin)",
                     "custom": "A point of my own"}
_PART_HEADERS = ["Name", "Kind", "Mass\n[kg]", "Share\n[%]", "CoM x\n[m]", "CoM y\n[m]", "CoM z\n[m]",
                 "Volume\n[m³]", "Area\n[m²]", "Material"]
_NUMERIC = (2, 3, 4, 5, 6, 7, 8)
_NONE_PART = "(none)"


# Below this a length is summation noise (an octagon's corners add up to 1e-17 m), shown as 0.
_NOISE_M = 1.0e-9  # [m]


def _number(value, digits: int = 6, noise: float = _NOISE_M) -> str:
    """``value`` to ``digits`` significant figures; below ``noise`` it is 0."""
    if value is None:
        return ""
    return f"{0.0 if abs(value) < noise else value:.{digits}g}"


def spread_dialog(names: list[str], preselected: list[str], parent: QWidget | None = None):
    """``(dialog, total box, parts list)``: share a total mass over chosen
    parts by volume (ME-09: an imported CAD model comes in at 0 kg per
    group). The list's ticked items are the parts chosen."""
    dialog = QDialog(parent)
    dialog.setWindowTitle("Spread a mass by volume")
    layout = QVBoxLayout(dialog)
    note = QLabel("The mass is shared over the ticked parts in proportion to their volumes; their own masses are "
                  "replaced. Undo takes it back.")
    note.setWordWrap(True)
    layout.addWidget(note)
    form = QFormLayout()
    total = precise_spin(0.0, 1.0e6, 10.0, decimals=3, step=1.0, suffix=" kg")
    form.addRow("Total mass", total)
    layout.addLayout(form)
    parts = QListWidget()
    for name in names:
        item = QListWidgetItem(name)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Checked if name in preselected else Qt.CheckState.Unchecked)
        parts.addItem(item)
    layout.addWidget(parts)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    finish_form(dialog)
    return dialog, total, parts


def ticked(parts: QListWidget) -> list[str]:
    """The texts of the ticked items of ``parts``."""
    return [parts.item(k).text() for k in range(parts.count())
            if parts.item(k).checkState() == Qt.CheckState.Checked]


class MassReportTab(QWidget):
    """The mass properties report (module docstring). ``masses_set``
    carries ``{part: mass [kg]}`` and the undo step's name; the editor
    applies it."""

    masses_set = Signal(dict, str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._model = None
        self._derived = None
        self._spacecraft = ""
        self._base_dir = None
        self.report: mass_report.Report | None = None
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["lg"])
        top = QHBoxLayout()
        top.setSpacing(SPACE["xl"])
        left = QVBoxLayout()
        self.totals = ValueSheet("Total (the parts and equipment that count)",
                                 empty="No mass yet: give the parts a mass.")
        left.addWidget(self.totals)
        self.zero_notes = NoteList("warning")
        left.addWidget(self.zero_notes)
        buttons = QHBoxLayout()
        self.spread_button = QPushButton("Spread a mass by volume...")
        self.spread_button.setToolTip("Shares a total mass over parts in proportion to their volumes, such as the "
                                      "groups of an imported CAD model.")
        self.spread_button.clicked.connect(self._on_spread)
        self.export_button = QPushButton("Export report...")
        self.export_button.setToolTip("JSON (the total and every row) or CSV (the total): both open again with "
                                      "Mass properties › Import file.")
        self.export_button.clicked.connect(self._on_export)
        self.export_table_button = QPushButton("Export table...")
        self.export_table_button.setToolTip("The rows below as a CSV table, for a spreadsheet.")
        self.export_table_button.clicked.connect(self._on_export_table)
        for button in (self.spread_button, self.export_button, self.export_table_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        left.addLayout(buttons)
        left.addStretch(1)
        top.addLayout(left, 1)

        right = QVBoxLayout()
        reference = QFormLayout()
        self.reference = ComboBox()
        for key, label in _REFERENCE_LABELS.items():
            self.reference.addItem(label, key)
        self.reference.currentIndexChanged.connect(self._on_reference_changed)
        reference.addRow("Inertia about", self.reference)
        self.point = [precise_spin(-100.0, 100.0, 0.0, decimals=4, step=0.01, suffix=" m") for _ in range(3)]
        point_row = QWidget()
        point_layout = QHBoxLayout(point_row)
        point_layout.setContentsMargins(0, 0, 0, 0)
        for axis, box in zip("xyz", self.point):
            box.setAccessibleName(f"Reference point {axis}")
            box.valueChanged.connect(self._show_inertia)
            point_layout.addWidget(box)
        self.point_row = point_row
        reference.addRow("Point (x, y, z) from B", point_row)
        right.addLayout(reference)
        self.inertia_table = ValueTable("Inertia [kg m²]", ["", "x", "y", "z"], numeric=(1, 2, 3),
                                        note="Body axes; products in tensor form: Ixy = -∫ x y dm")
        right.addWidget(self.inertia_table)
        right.addStretch(1)
        top.addLayout(right, 1)
        layout.addLayout(top)

        self.table = DataTable("No parts yet: add a shape or import a model.")
        self.table.setMinimumHeight(160)  # [px] a few rows in view
        layout.addWidget(self.table, 1)
        self._on_reference_changed()

    # -- showing ----------------------------------------------------------------------------------------------

    def show_model(self, model, derived, spacecraft: str = "", base_dir=None) -> None:
        """Show the report of ``model`` as ``derived`` built it."""
        self._model, self._derived, self._spacecraft, self._base_dir = model, derived, spacecraft, base_dir
        self.report = mass_report.report(model, derived)
        rep = self.report
        total = rep.total
        has_mass = total.mass_kg > 0.0
        if has_mass:
            com = total.center_of_mass_m
            volume = rep.volume_m3
            self.totals.set_rows([("Mass", _number(total.mass_kg), "kg"),
                                  ("Centre of mass x", _number(com[0]), "m"),
                                  ("Centre of mass y", _number(com[1]), "m"),
                                  ("Centre of mass z", _number(com[2]), "m"),
                                  ("Volume of the counted parts", _number(volume) if volume is not None else "open mesh",
                                   "m³" if volume is not None else ""),
                                  ("Area of all parts", _number(rep.area_m2), "m²")])
        else:
            self.totals.set_rows([])
        zero = mass_report.zero_mass_parts(model)
        self.zero_notes.set_notes([
            f"{len(zero)} part{'s' if len(zero) != 1 else ''} count toward the mass but have 0 kg: "
            f"{', '.join(zero)}. Give each a mass (typed, from its material's density in the part form, or spread "
            "by volume), or untick \"Counts toward the spacecraft's mass\" where its mass is in another part."]
            if zero else [])
        for button in (self.export_button, self.export_table_button):
            set_off_reason(button, has_mass, "The model has no mass yet: there is nothing to report.")
        set_off_reason(self.spread_button, bool(model.parts), "Add a part first.")
        rows = []
        for cells, row in zip(mass_report.parts_table(rep), rep.rows):
            keys = [cells[0], cells[1], row.mass_kg, row.share(total.mass_kg),
                    *(row.props.center_of_mass_m if row.props is not None else (float("nan"),) * 3),
                    row.volume_m3 if row.volume_m3 is not None else -1.0, row.area_m2 or 0.0, cells[-1]]
            rows.append(Row(cells, keys=[float(k) if isinstance(k, float) else k for k in keys],
                            muted=frozenset() if row.counts else frozenset(range(len(cells))),
                            tooltips={} if row.counts else {0: "Does not count toward the spacecraft's mass."}))
        self.table.set_table(_PART_HEADERS, rows, numeric=_NUMERIC, stretch=0)
        self.table.set_sortable(2, Qt.SortOrder.DescendingOrder)
        self._show_inertia()

    def _on_reference_changed(self) -> None:
        custom = self.reference.currentData() == "custom"
        self.point_row.setEnabled(custom)
        self._show_inertia()

    def _show_inertia(self) -> None:
        rep = self.report
        if rep is None or rep.total.mass_kg <= 0.0:
            self.inertia_table.set_rows([])
            return
        point = [float(box.value()) for box in self.point]
        inertia = rep.inertia_about(self.reference.currentData(), point)
        noise = 1.0e-12 * float(abs(inertia).max())  # [kg m^2] as model3d.tidy
        self.inertia_table.set_rows([[axis, *(_number(float(inertia[row, column]), noise=noise) for column in range(3))]
                                     for row, axis in enumerate("xyz")])

    # -- actions ----------------------------------------------------------------------------------------------

    def _start_dir(self) -> Path:
        return Path(self._base_dir) if self._base_dir else file_places.home()

    def _on_export(self) -> None:
        start = str(self._start_dir() / f"{self._spacecraft or 'model'}-mass.json")
        name, chosen = QFileDialog.getSaveFileName(self, "Export the mass properties report", start,
                                                   "Mass properties report (*.json);;Mass properties, total (*.csv)")
        if name:
            self.export(name)

    def export(self, path) -> None:
        """Write the report to ``path``: CSV (the total) for a ``.csv`` name,
        else JSON."""
        try:
            if Path(path).suffix.lower() == ".csv":
                mass_report.write_csv(path, self.report)
            else:
                mass_report.write_json(path, self.report, self._spacecraft, self.reference.currentData(),
                                       [float(box.value()) for box in self.point])
        except (OSError, ValueError) as exc:
            say(self, f"Could not export the mass properties report to {path}: {exc}")
            return
        say(self, f"Exported the mass properties report to {path}", kind="success")

    def _on_export_table(self) -> None:
        start = str(self._start_dir() / f"{self._spacecraft or 'model'}-mass-parts.csv")
        name, _ = QFileDialog.getSaveFileName(self, "Export the mass table", start, "CSV table (*.csv)")
        if name:
            try:
                mass_report.write_parts_csv(name, self.report)
            except OSError as exc:
                say(self, f"Could not export the mass table to {name}: {exc}")
                return
            say(self, f"Exported the mass table to {name}", kind="success")

    def _on_spread(self) -> None:
        names = [part.name for part in self._model.parts if part.counts_toward_mass]
        dialog, total, parts = spread_dialog(names, mass_report.zero_mass_parts(self._model) or names, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.spread(total.value(), ticked(parts))

    def spread(self, total_kg: float, names: list[str]) -> dict[str, float]:
        """Share ``total_kg`` over the parts ``names`` by volume (emits
        ``masses_set``); returns the masses, empty when it cannot."""
        if not names:
            say(self, "Tick at least one part to spread the mass over.", kind="info")
            return {}
        try:
            masses = mass_report.spread_by_volume(self._model, self._derived, float(total_kg), names)
        except ValueError as exc:
            say(self, f"Could not spread the mass: {exc}")
            return {}
        self.masses_set.emit(masses, f"Spread {total_kg:g} kg by volume")
        return masses


class CheckTab(QWidget):
    """Measure, bounding box and checks (module docstring).
    ``measurement_changed`` carries the measured
    :class:`~spacemissionstudio.model3d.measure.Distance`, or None, for the
    3D view."""

    measurement_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._derived = None
        self._selected: str | None = None
        self.measurement: measure.Distance | None = None
        self.warnings: list[str] = []
        # A detailed model is checked and measured in workers (review ME-10): 0.6 s for 200 000 triangles.
        self._checker = SerialWorker(self)
        self._checker.finished.connect(self._show_checks)
        self._measurer = SerialWorker(self)
        self._measurer.finished.connect(self._show_measurement)
        layout = QHBoxLayout(self)
        layout.setSpacing(SPACE["xl"])

        left = QVBoxLayout()
        form = QFormLayout()
        self.part_a, self.part_b = ComboBox(), ComboBox()
        for combo, name in ((self.part_a, "From part"), (self.part_b, "To part")):
            combo.currentIndexChanged.connect(self._measure)
            form.addRow(name, combo)
        left.addLayout(form)
        self.distance_sheet = ValueSheet("Shortest distance", empty="Choose two parts to measure between them.")
        left.addWidget(self.distance_sheet)
        left.addStretch(1)
        layout.addLayout(left, 1)

        middle = QVBoxLayout()
        self.box_sheet = ValueSheet("Bounding box (body axes)", empty="Nothing built yet.")
        middle.addWidget(self.box_sheet)
        middle.addStretch(1)
        layout.addLayout(middle, 1)

        right = QVBoxLayout()
        title = set_role(QLabel("Checks"), role="heading")
        right.addWidget(title)
        self.checking_label = set_role(QLabel("Checking the parts…"), role="caption")
        self.checking_label.hide()
        right.addWidget(self.checking_label)
        self.notes = NoteList("warning", empty="No overlapping parts, no inner part counted as facets, no mesh "
                                               "wound inside out.")
        right.addWidget(self.notes)
        right.addStretch(1)
        layout.addLayout(right, 1)

    def show_model(self, derived, selected: str | None = None, parts=None) -> None:
        """Check ``derived``; ``selected`` (a part's name) gets its own
        bounding box; ``parts`` are the model's part configs (see
        :func:`measure.check`)."""
        self._derived, self._selected = derived, selected
        names = [p.name for p in derived.parts if p.mesh is not None and len(p.mesh.triangles)]
        for combo, default in ((self.part_a, selected), (self.part_b, None)):
            current = combo.currentData()
            blocked = combo.blockSignals(True)
            combo.clear()
            combo.addItem(_NONE_PART, "")
            for name in names:
                combo.addItem(name, name)
            index = combo.findData(current if current else (default or ""))
            combo.setCurrentIndex(max(index, 0))
            combo.blockSignals(blocked)
        box = measure.bounding_box([p.mesh for p in derived.parts if p.name == selected]) if selected else None
        which = f"part {selected}" if box is not None else "the model"
        box = box or measure.bounding_box([p.mesh for p in derived.parts])
        self.box_sheet.title_label.setText(f"Bounding box of {which} (body axes)")
        if box is None:
            self.box_sheet.set_rows([])
        else:
            size, center = box.size_m, box.center_m
            self.box_sheet.set_rows([*((f"Size {axis}", _number(size[k]), "m") for k, axis in enumerate("xyz")),
                                     *((f"Centre {axis}", _number(center[k]), "m") for k, axis in enumerate("xyz")),
                                     *((f"From {axis}", _number(box.low[k]), "m") for k, axis in enumerate("xyz")),
                                     *((f"To {axis}", _number(box.high[k]), "m") for k, axis in enumerate("xyz"))])
        if len(names) > BACKGROUND_PARTS or triangle_count(derived) > BACKGROUND_TRIANGLES:
            parts = copy.deepcopy(parts)
            self._checker.request(lambda: measure.check(derived, parts))
            self.checking_label.show()
        else:
            self._checker.cancel()
            self._show_checks(measure.check(derived, parts), "")
        self._measure()

    @property
    def busy(self) -> bool:
        """Checks or a measurement are being worked out in a worker."""
        return self._checker.busy or self._measurer.busy

    def _show_checks(self, warnings, error: str) -> None:
        self.checking_label.hide()
        self.warnings = list(warnings) if warnings is not None else [f"the checks could not be run: {error}"]
        self.notes.set_notes(self.warnings)

    def _mesh(self, name: str):
        return next((p.mesh for p in self._derived.parts if p.name == name), None) if self._derived else None

    def _measure(self) -> None:
        first, second = self.part_a.currentData(), self.part_b.currentData()
        self._measurer.cancel()
        if first and second and first != second:
            a, b = self._mesh(first), self._mesh(second)
            if a is not None and b is not None:
                if len(a.triangles) + len(b.triangles) > BACKGROUND_TRIANGLES:
                    self.measurement = None
                    self.distance_sheet.set_rows([])
                    self.distance_sheet.note_label.setText("Measuring…")
                    self.distance_sheet.note_label.setVisible(True)
                    self._measurer.request(lambda: measure.distance(a, b))
                    self.measurement_changed.emit(None)
                    return
                self._show_measurement(measure.distance(a, b), "")
                return
        self._show_measurement(None, "")

    def _show_measurement(self, measurement, error: str) -> None:
        first, second = self.part_a.currentData(), self.part_b.currentData()
        self.measurement = m = measurement
        if m is None:
            note = ("Choose two different parts." if first and first == second else
                    f"Could not measure: {error}" if error else "")
            self.distance_sheet.set_rows([])
            self.distance_sheet.note_label.setText(note)
            self.distance_sheet.note_label.setVisible(bool(note))
        else:
            delta = m.delta_m
            self.distance_sheet.set_rows([("Distance", _number(m.distance_m), "m"),
                                          *((f"Along {axis}", _number(delta[k]), "m") for k, axis in enumerate("xyz")),
                                          *((f"Closest point on {first}, {axis}", _number(m.point_a[k]), "m")
                                            for k, axis in enumerate("xyz")),
                                          *((f"Closest point on {second}, {axis}", _number(m.point_b[k]), "m")
                                            for k, axis in enumerate("xyz"))])
            note = ("The surfaces touch or cross." if m.distance_m == 0.0 else "") if m.exact else \
                "Approximate: the parts are too detailed to measure exactly here, so this is the distance between " \
                "their nearest vertices."
            self.distance_sheet.note_label.setText(note)
            self.distance_sheet.note_label.setVisible(bool(note))
        self.measurement_changed.emit(self.measurement)
