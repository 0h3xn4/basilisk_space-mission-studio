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
"""Scenario › Payloads: the instruments that the mission is flown for and
who carries them (:class:`schema.payloads.PayloadConfig`, schema 45,
decisions PAY-1 to PAY-6). A list with Add and Remove, the selected
payload's form under it (:class:`InlineForm`, as Scenario › Contact), and
under that what it gives (:class:`payload_result.PayloadResultSection`).

A payload changes nothing in a run: the page says so."""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                               QVBoxLayout, QWidget)

from ..schema import payloads as schema
from .data_handling_editor import _TableEditor
from .feedback import show_toast
from .field_paths import tag
from .inline_form import InlineForm
from .operations_inputs import RecordForm, Spec, help_of
from .theme import set_role
from .widgets import EmptyStack, EmptyState

#: What the page says about every payload.
LIMITS = ("A payload changes nothing in a run. Its numbers are for a clear sky and perfect optics, so a real camera is "
          "less sharp.")

KIND_LABELS = (("optical", "Camera (sunlight)"),)
SCAN_LABELS = (("line", "Line scan (the flight makes the image)"), ("frame", "Frames (one picture at a time)"))


def _frame(value_of) -> bool:
    return value_of("optical.scan") == "frame"


CARRIER = (
    Spec("name", "Name", "text", "The name of the payload, for the command line and its files."),
    Spec("kind", "Kind", "choice", "What the payload is.", choices=KIND_LABELS),
    Spec("spacecraft", "Carried by", "checks", "The spacecraft that carry it. None ticked: every spacecraft.",
         names="spacecraft"),
    Spec("equipment", "Mounted equipment", "names", "A camera or an antenna of the 3D model, for its look direction.",
         names="equipment", blank="(none: the look direction below)"),
    Spec("boresight_b", "Look direction [-] (body frame)", "vector", "Used when no equipment is given.", decimals=4,
         step=0.1, when=lambda value_of: not value_of("equipment")),
    Spec("along_b", "Flight direction [-] (body frame)", "vector", "The body direction that lies along the flight "
         "direction on the ground. A line of pixels is across it.", decimals=4, step=0.1),
    Spec("", "Design case", "title"),
    Spec("altitude_km", "Altitude [km]", "number", "Not ticked: the mean altitude of the first carrier's orbit.",
         optional=True, low=0.001, high=1.0e6, decimals=3, step=10.0),
    Spec("off_nadir_deg", "Angle off nadir [deg]", "number", "To the right of the flight direction; negative: to the "
         "left.", low=-89.0, high=89.0, decimals=2),
    Spec("power_w", "Power at work [W]", "number", "What it draws while it works.", low=0.0, high=1.0e5, decimals=1,
         step=10.0),
    Spec("standby_power_w", "Power in standby [W]", "number", "What it draws the rest of the time.", low=0.0, high=1.0e5,
         decimals=1, step=10.0),
    Spec("duty_cycle", "Duty cycle [-]", "number", "The part of an orbit in which it works: 0.1 is 10 %.", low=0.0,
         high=1.0, decimals=4, step=0.05),
)

OPTICAL = (
    Spec("", "Camera", "title"),
    Spec("optical.scan", "How it takes images", "choice", "A line scanner has lines of pixels across the flight "
         "direction. A frame camera has a rectangle of pixels.", choices=SCAN_LABELS),
    Spec("optical.aperture_mm", "Aperture", "number", "The diameter of the entrance pupil.", low=0.01, high=2.0e4,
         decimals=2, step=10.0, suffix="mm"),
    Spec("optical.focal_length_mm", "Focal length", "number", "A longer one gives smaller pixels on the ground and a "
         "narrower strip.", low=0.01, high=1.0e6, decimals=2, step=10.0, suffix="mm"),
    Spec("optical.obscuration", "Central obstruction [-]", "number", "The diameter of the secondary mirror over the "
         "aperture's: 0 for a lens.", low=0.0, high=0.95, decimals=3, step=0.05),
    Spec("optical.transmission", "Transmission [-]", "number", "Of the optics with the filter.", low=0.001, high=1.0,
         decimals=3, step=0.05),
    Spec("optical.pixel_pitch_um", "Pixel pitch", "number", "The distance from pixel to pixel. A band can have its own.",
         low=0.01, high=1000.0, decimals=3, suffix="µm"),
    Spec("optical.pixels_across", "Pixels across [-]", "int", "In a line, across the flight direction.", low=1,
         high=1000000, step=100),
    Spec("optical.pixels_along", "Pixels along [-]", "int", "Of a frame, along the flight direction.", low=1,
         high=1000000, step=100, when=_frame),
    Spec("optical.integration_ms", "Integration time [ms]", "number", "In which one stage takes light. Not ticked: the "
         "time in which the image moves by one pixel. A frame camera needs it.", optional=True, low=0.0001, high=1.0e6,
         decimals=4, step=0.1),
    Spec("optical.rate_error_deg_s", "Rate error [deg/s]", "number", "What the pointing turns too much while the pixels "
         "take light.", low=0.0, high=10.0, decimals=6, step=0.001),
    Spec("optical.read_noise_e", "Read noise", "number", "Root mean square, once for each value.", low=0.0, high=1.0e5,
         decimals=2, suffix="e⁻"),
    Spec("optical.dark_current_e_s", "Dark current", "number", "Of a pixel, at the detector's temperature.", low=0.0,
         high=1.0e9, decimals=3, step=10.0, suffix="e⁻/s"),
    Spec("optical.full_well_e", "Full well", "number", "The most electrons that a pixel holds.", low=1.0, high=1.0e10,
         decimals=0, step=1000.0, suffix="e⁻"),
    Spec("optical.bits", "Bits of a pixel [-]", "int", "Of the converter.", low=1, high=32),
    Spec("optical.compression", "Compression [-]", "number", "The data before over the data after: 1 is none.", low=1.0,
         high=1000.0, decimals=2, step=0.5),
    Spec("optical.min_sun_elevation_deg", "Lowest Sun [deg]", "number", "The elevation of the Sun at the place, for a "
         "picture. A lower Sun gives none.", low=-90.0, high=90.0, decimals=1, step=5.0),
)

# (header, field, its tooltip); the name is text, an empty pixel is the camera's
_BAND_COLUMNS = (
    ("Name", "name", "The band's name."),
    ("Middle [nm]", "center_nm", "The wavelength in the middle of the band."),
    ("Width [nm]", "width_nm", "The width of the band."),
    ("Radiance [W/(m² sr µm)]", "radiance_w_m2_sr_um", "The light at the camera for which the signal-to-noise ratio "
                                                        "counts."),
    ("Quantum efficiency", "quantum_efficiency", "The electrons for each photon that reaches the pixel."),
    ("Pixel [µm]", "pixel_pitch_um", "The pixel pitch of this band. Empty: the camera's."),
    ("Stages", "tdi_stages", "The lines that add up the light of one place (TDI): 1 is none."),
)


class BandTableWidget(_TableEditor):
    """The bands of a camera, one per row."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__([header for header, _field, _tip in _BAND_COLUMNS], parent)
        for column, (_header, _field, tip) in enumerate(_BAND_COLUMNS):
            self.table.horizontalHeaderItem(column).setToolTip(tip)
        self.table.setAccessibleName("Bands")

    def from_list(self, bands: list) -> None:
        self.table.setRowCount(0)
        for band in bands:
            values = [getattr(band, field) for _header, field, _tip in _BAND_COLUMNS]
            self._append_row(["" if value is None else value if isinstance(value, str) else f"{value:.12g}"
                              for value in values])

    def to_list(self) -> list:
        """Raises ValueError naming the cell when a number doesn't parse."""
        bands = []
        for row in range(self.table.rowCount()):
            values = {"name": self._cell(row, 0)}
            for column, (_header, field, _tip) in enumerate(_BAND_COLUMNS[1:], start=1):
                empty = field == "pixel_pitch_um" and not self._cell(row, column)
                values[field] = None if empty else self._number(row, column, "Band")
            if values["tdi_stages"] != int(values["tdi_stages"]):
                raise ValueError(f"Band row {row + 1}: Stages must be a whole number")
            values["tdi_stages"] = int(values["tdi_stages"])
            bands.append(schema.OpticalBandConfig(**values))
        return bands

    def _on_add(self) -> None:
        names = {self._cell(row, 0) for row in range(self.table.rowCount())}
        number = self.table.rowCount() + 1
        while f"band-{number}" in names:
            number += 1
        self._append_row([f"band-{number}", "665", "30", "100", "0.7", "", "1"])


class PayloadDialog(QDialog):
    """One payload's form (shown under the list, :class:`InlineForm`)."""

    def __init__(self, item: schema.PayloadConfig, names: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Edit payload")
        self._item = item
        layout = QVBoxLayout(self)
        columns = QHBoxLayout()
        self.forms = [RecordForm(specs, item, lambda what: names.get(what, []), help_of(schema.PayloadConfig))
                      for specs in (CARRIER, OPTICAL)]
        for form in self.forms:
            columns.addWidget(form, 1)
            columns.setAlignment(form, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(columns)
        layout.addWidget(set_role(QLabel("Bands"), role="section-title"))
        self.bands = BandTableWidget()
        for widget in (self.bands.table, self.bands.add_button, self.bands.remove_button):
            tag(widget, "optical.bands")
        self.bands.from_list(item.optical.bands)
        layout.addWidget(self.bands)
        self.resize(self.sizeHint())

    def to_dataclass(self) -> schema.PayloadConfig:
        """The payload in the form; the scenario's check refuses what does not fit, naming the field."""
        item = self._item
        for form in self.forms:
            item = form.read(item)
        if not item.name:
            raise ValueError("a payload needs a name")
        bands = self.bands.to_list()
        if not bands:
            raise ValueError("a camera needs a band")
        if bands != item.optical.bands:
            item.optical.bands = bands
        return item


def payload_text(item: schema.PayloadConfig) -> str:
    """A payload's line in the list: its name, what it is and who carries it."""
    return f"{item.name}: {dict(KIND_LABELS).get(item.kind, item.kind)}, on {', '.join(item.spacecraft) or 'every spacecraft'}"


class PayloadListWidget(QWidget):
    """The scenario's payloads, with Add and Remove and the selected one's
    form, or the empty state while there is none."""

    changed = Signal()
    selected = Signal(str)  # the name of the payload shown; empty: none

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._items: list = []
        self._names: dict = {}
        self._version = schema.PAYLOADS_VERSION
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list_widget = QListWidget()
        self.empty_state = EmptyState("No payload", "Add a camera to see its ground resolution, swath, signal-to-noise "
                                      "ratio and data, at a design altitude and along a run.", "Add camera", compact=True)
        self.empty_state.button.clicked.connect(self._on_add)
        self.list_stack = EmptyStack(self.list_widget, self.empty_state, fit_rows=True)
        layout.addWidget(self.list_stack)
        row = QHBoxLayout()
        self.add_button = QPushButton("Add")
        self.add_button.setToolTip("Add a camera: its form opens below.")
        self.remove_button = QPushButton("Remove")
        self.add_button.clicked.connect(self._on_add)
        self.remove_button.clicked.connect(self._on_remove)
        row.addWidget(self.add_button)
        row.addWidget(self.remove_button)
        row.addStretch(1)
        layout.addLayout(row)
        self.limits_label = set_role(QLabel(LIMITS), role="caption")
        self.limits_label.setWordWrap(True)
        layout.addWidget(self.limits_label)
        self.inline = InlineForm(self.list_widget, lambda index: PayloadDialog(self._items[index], self._names, self),
                                 lambda form, _row: form.to_dataclass())
        self.inline.applied.connect(self._on_applied)
        layout.addWidget(self.inline)
        for widget in (self.list_widget, self.add_button, self.remove_button, self.empty_state.button):
            tag(widget, "")  # the list itself (gui.field_paths)
        self.list_widget.currentRowChanged.connect(self._on_row)
        self.list_stack.hide_while_empty(self.add_button, self.remove_button)

    def set_spacecraft(self, configs: list) -> None:
        """The spacecraft that can carry a payload, and the cameras and antennas of their 3D models."""
        mounted = [item.name for sc in configs if sc.model is not None for item in sc.model.equipment
                   if item.kind in ("camera", "antenna")]
        names = {"spacecraft": [sc.name for sc in configs], "equipment": list(dict.fromkeys(mounted))}
        if names == self._names:
            return
        self.inline.flush()
        self._names = names
        if self.inline.form is not None:
            self.inline.show_row(self.inline.row)

    def _on_row(self, *_args) -> None:
        row = self.list_widget.currentRow()
        self.selected.emit(self._items[row].name if 0 <= row < len(self._items) else "")

    def _refresh_list(self) -> None:
        blocked = self.list_widget.blockSignals(True)
        try:
            row = self.list_widget.currentRow()
            self.list_widget.clear()
            for item in self._items:
                self.list_widget.addItem(QListWidgetItem(payload_text(item)))
            if 0 <= row < len(self._items):
                self.list_widget.setCurrentRow(row)
        finally:
            self.list_widget.blockSignals(blocked)
        self._on_row()

    def _on_add(self) -> None:
        """A camera on every spacecraft; its form opens."""
        self.inline.flush()
        names = {item.name for item in self._items}
        number = len(self._items) + 1
        while f"camera-{number}" in names:
            number += 1
        item = schema.PayloadConfig(name=f"camera-{number}", optical=schema.OpticalConfig())
        self._items.append(item)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._items) - 1)
        show_toast(self.window(), f"Added {item.name}: set its values from the datasheet")
        self.changed.emit()

    def _on_applied(self, row: int, item) -> None:
        if not 0 <= row < len(self._items) or item == self._items[row]:
            return
        self._items[row] = item
        self.list_widget.item(row).setText(payload_text(item))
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

    def rename_spacecraft(self, old_name: str, new_name: str) -> None:
        """The payloads follow a renamed spacecraft."""
        section = self.to_section()
        if schema.rename(section, old_name, new_name):
            self.from_section(section)

    def to_section(self) -> schema.PayloadsConfig | None:
        """The scenario's section, None without a payload."""
        return schema.PayloadsConfig(self._version, copy.deepcopy(self._items)) if self._items else None

    def from_section(self, section: schema.PayloadsConfig | None) -> None:
        self.inline.discard()
        self._items = list(section.items) if section is not None else []
        self._refresh_list()
        self.inline.show_row(self.list_widget.currentRow())  # the row that stays selected keeps its form


class PayloadsGroup(QGroupBox):
    """Scenario › Payloads: the list with its form, what the selected payload gives, and passing it on to the run."""

    def __init__(self, parent: QWidget | None = None) -> None:
        from .payload_pass_on import PassOnSection
        from .payload_result import PayloadResultSection

        super().__init__("Payloads", parent)
        layout = QVBoxLayout(self)
        self.list = PayloadListWidget()
        self.result = PayloadResultSection()
        self.result.hide()  # until a payload is selected
        self.list.selected.connect(self.result.show_payload)
        layout.addWidget(self.list)
        layout.addWidget(self.result)
        self.pass_on = PassOnSection()
        self.pass_on.hide()  # until there are numbers
        self.result.shown.connect(self.pass_on.show_case)
        layout.addWidget(self.pass_on)
        layout.addStretch(1)
