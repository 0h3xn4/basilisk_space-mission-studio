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

"""Ground station list + per-station editor dialog.

Unlike sensors/actuators/FSW modes (see ``spacecraft_editor.py``'s scope
note), ground stations are pure scenario DATA with no implication of an
immediate simulated effect -- access-window computation is Phase 3, but
defining where the stations are is core mission setup (this project's own
spec draws exactly this distinction), so this editor exists now even
though nothing reads ``scenario.ground_stations`` yet.
"""

from __future__ import annotations

import dataclasses

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..schema.scenario import GroundStationConfig, ScenarioValidationError
from .display_units import M_TO_KM, file_value, set_file_value
from .field_paths import tag
from .field_text import field_title, labelled
from .feedback import (ProblemBanner, bring_into_view, clear_field_error, clear_invalid, clear_on_edit,
                       mark_invalid, report, show_field_error, show_toast)
from .problem_location import GROUND_STATION, locate
from .theme import PAGE_INSET
from .widgets import EmptyStack, EmptyState, precise_spin, finish_form, set_off_reason

# A new station starts from the schema's defaults, so a station made here and
# one written in a file without these fields are the same station.
# Transparency audit 3.9: the receive gain started at 45 dBi here, 0 dBi in
# the schema, so the two closed a link 45 dB apart.
_DEFAULTS = {f.name: f.default for f in dataclasses.fields(GroundStationConfig)
             if f.default is not dataclasses.MISSING}


def _spin(minimum: float, maximum: float, decimals: int = 4, step: float = 1.0, value: float = 0.0) -> QDoubleSpinBox:
    return precise_spin(minimum, maximum, value, decimals=decimals, step=step)


class GroundStationEditorDialog(QDialog):
    def __init__(self, config: GroundStationConfig | None = None, parent: QWidget | None = None,
                 other_names: list[str] | None = None, embedded: bool = False):
        super().__init__(parent)
        if embedded:  # a page's form (page_tree.embed_dialog): a widget before it has children, not after
            self.setWindowFlags(Qt.WindowType.Widget)
        self._other_names = other_names or []
        self.setWindowTitle("Ground station" if config is None else f"Ground station: {config.name}")

        layout = QVBoxLayout(self)
        if embedded:  # a page of the Scenario tree: its content at the page inset (UI audit UI-16)
            layout.setContentsMargins(PAGE_INSET, PAGE_INSET, PAGE_INSET, PAGE_INSET)
        # What is wrong, when the dialog is opened at a problem or OK finds one (U-12).
        self.problem_banner = ProblemBanner()
        layout.addWidget(self.problem_banner)
        self._problem_field = None
        form = QFormLayout()
        self.name_edit = QLineEdit(config.name if config else "gs-1")
        self.name_edit.textChanged.connect(self._on_name_changed)
        form.addRow("Name", self.name_edit)
        self.lat_deg = _spin(-90.0, 90.0, decimals=6, step=1.0, value=config.latitude_deg if config else 0.0)
        self.lat_deg.setToolTip("Geodetic latitude on the WGS-84 ellipsoid, north positive.\n"
                                "Other central bodies: planetocentric, on a sphere.")
        form.addRow("Geodetic latitude [deg] (WGS-84)", self.lat_deg)
        self.lon_deg = _spin(-180.0, 180.0, decimals=6, step=1.0, value=config.longitude_deg if config else 0.0)
        self.lon_deg.setToolTip("Longitude, east positive from the prime meridian of the body-fixed frame.")
        form.addRow("Longitude [deg] (WGS-84, east positive)", self.lon_deg)
        # In km, as every altitude of the app; the file keeps altitude_m in m (audit 2026-12 HF-14).
        self.alt_km = _spin(-0.5, 9.0, decimals=3, step=0.01)
        set_file_value(self.alt_km, config.altitude_m if config else _DEFAULTS["altitude_m"], M_TO_KM)
        self.alt_km.setToolTip("Height above the WGS-84 ellipsoid (not above sea level: they differ by up to "
                               "~100 m). Shown in km, saved in the scenario in m (altitude_m).")
        form.addRow("Height [km] (above the WGS-84 ellipsoid)", self.alt_km)
        self.min_elev_deg = _spin(0.0, 89.9, decimals=2, step=1.0,
                                   value=config.min_elevation_deg if config else _DEFAULTS["min_elevation_deg"])
        self.min_elev_deg.setToolTip(
            "The lowest elevation angle above the local horizon counted as real, usable "
            "access – real terrain/buildings/RF-noise near the horizon mean a satellite just "
            "above the geometric horizon usually isn't actually usable. Lower = longer, more "
            "frequent access windows but at progressively worse link quality near the edges; "
            "higher = shorter, higher-quality windows only. 5-10° is a common real-world "
            "default."
        )
        form.addRow("Minimum elevation mask [deg]", self.min_elev_deg)
        # Only meaningful for a spacecraft that also has an RF link budget
        # configured (see spacecraft_editor.py's "Power / link budget" tab
        # and schema.scenario.RFLinkConfig) -- harmless, unused otherwise.
        self.rx_antenna_gain_dbi = _spin(-50.0, 100.0, decimals=2, step=1.0,
                                          value=config.rx_antenna_gain_dbi if config else _DEFAULTS["rx_antenna_gain_dbi"])
        self.rx_antenna_gain_dbi.setToolTip(
            "This ground station's receive antenna gain – only used if a spacecraft also has "
            "an RF link budget configured (Scenario › Spacecraft › (name) › Power / propulsion / link budget). Higher gain "
            "improves the reported link margin for any spacecraft downlinking to this station."
        )
        form.addRow("RX antenna gain [dBi] (for a link budget)", self.rx_antenna_gain_dbi)
        self.system_noise_temp_k = _spin(0.1, 1.0e5, decimals=2, step=10.0,
                                          value=config.system_noise_temp_k if config else _DEFAULTS["system_noise_temp_k"])
        self.system_noise_temp_k.setToolTip(
            "This ground station's receiver system noise temperature – same link-budget-only "
            "scope as the antenna gain above. Lower (a quieter, better receiver) improves the "
            "reported link margin."
        )
        form.addRow("System noise temperature [K] (for a link budget)", self.system_noise_temp_k)
        layout.addLayout(form)
        if embedded:  # a page's form: the banner under it, so showing it never moves the field typed in (VC-06)
            layout.removeWidget(self.problem_banner)
            layout.addWidget(self.problem_banner)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        # See constellation_dialog.py's identical fix for why this is
        # needed: Qt can size a freshly-constructed QDialog smaller than
        # its own sizeHint() on first show() on a real desktop, a gap
        # this project's own offscreen test rendering doesn't reproduce.
        for path, name in self._FIELD_WIDGETS.items():  # each widget's field (gui.field_paths, TR-R1a-19)
            tag(getattr(self, name), path)
        finish_form(self)  # units in the fields, optional groups collapse (M4a)
        self.resize(self.sizeHint())

    def _on_name_changed(self, text: str) -> None:
        name = text.strip()
        if not name:
            mark_invalid(self.name_edit, "Name must not be empty")
        elif name in self._other_names:
            mark_invalid(self.name_edit, f"A ground station named {name!r} already exists")
        else:
            clear_invalid(self.name_edit)

    def _on_accept(self) -> None:
        # Same data-loss bug/fix as SpacecraftEditorDialog._on_accept --
        # see that method's own docstring. Checked here, before
        # to_dataclass()/accept(), so a duplicate/empty name keeps this
        # dialog open instead of discarding the user's edits.
        name = self.name_edit.text().strip()
        if not name:
            mark_invalid(self.name_edit, "Name must not be empty")
            self.name_edit.setFocus()
            return
        if name in self._other_names:
            mark_invalid(self.name_edit, f"A ground station named {name!r} already exists")
            self.name_edit.setFocus()
            return
        try:
            self.to_dataclass()
        except ScenarioValidationError as exc:
            location = locate(str(exc), station_names=[self.name_edit.text().strip()])
            self.show_problem(location.path if location is not None and location.area == GROUND_STATION else "",
                              str(exc))
            return
        self.accept()

    def to_dataclass(self) -> GroundStationConfig:
        config = GroundStationConfig(
            name=self.name_edit.text().strip(),
            latitude_deg=self.lat_deg.value(),
            longitude_deg=self.lon_deg.value(),
            altitude_m=file_value(self.alt_km),
            min_elevation_deg=self.min_elev_deg.value(),
            rx_antenna_gain_dbi=self.rx_antenna_gain_dbi.value(),
            system_noise_temp_k=self.system_noise_temp_k.value(),
        )
        config.validate()
        return config


    # Where a ground station field's widget is (docs/ux-audit.md U-12).
    _FIELD_WIDGETS = {"name": "name_edit", "latitude_deg": "lat_deg", "longitude_deg": "lon_deg",
                      "altitude_m": "alt_km", "min_elevation_deg": "min_elev_deg",
                      "rx_antenna_gain_dbi": "rx_antenna_gain_dbi", "system_noise_temp_k": "system_noise_temp_k"}

    def field_widget(self, path: str):
        """The widget for the station field ``path``, or None."""
        name = self._FIELD_WIDGETS.get(path)
        return getattr(self, name, None) if name else None


    def field_title(self, code: str) -> str:
        """The form's title for the field ``code`` names, or ""."""
        return field_title(self.field_widget(code)) if code in self._FIELD_WIDGETS else ""

    def problem_text(self, message: str) -> str:
        """``message`` with its field codes as this form's titles."""
        return labelled(message, self.field_title)
    def clear_problem(self) -> None:
        """Hide the banner and unmark the field :meth:`show_problem` marked."""
        if self._problem_field is not None:
            clear_field_error(self._problem_field)
            self._problem_field = None
        self.problem_banner.hide()

    def show_problem(self, path: str, message: str, focus: bool = True, banner: bool = True) -> None:
        """Opens at a problem: the banner says what is wrong, and the field
        at ``path`` (when there is one) is marked, and shown and focused
        when ``focus`` (not while the user types in the form: a live form
        in the Scenario Editor marks a problem where it is, U-01).
        ``banner`` False: the field only, while the user is still typing in
        it (audit 2026-12 VC-06); the banner keeps what it showed."""
        if self._problem_field is not None:
            clear_field_error(self._problem_field)
            self._problem_field = None
        message = self.problem_text(message)
        if banner:
            self.problem_banner.show_problem(message)
        widget = self.field_widget(path)
        if widget is not None:
            show_field_error(widget, message)
            if focus:
                clear_on_edit(widget)
            self._problem_field = widget
            if focus:
                bring_into_view(widget)


class GroundStationListWidget(QWidget):
    changed = Signal()
    reloaded = Signal()  # from_list() replaced every entry (a load, an undo): not an edit

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._configs: list[GroundStationConfig] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list_widget = QListWidget()
        # The list as tall as its rows, or the empty state with Add while there is none (UI audit UI-05).
        self.empty_state = EmptyState("No ground stations", "A ground station gives the run its passes and the "
                                      "link budget its other end.", "Add ground station", compact=True)
        self.empty_state.button.clicked.connect(self._on_add)
        self.list_stack = EmptyStack(self.list_widget, self.empty_state, fit_rows=True)
        layout.addWidget(self.list_stack)

        button_row = QHBoxLayout()
        self.add_button = QPushButton("Add")
        self.edit_button = QPushButton("Edit")  # opens its page (U-01), not a dialog
        self.remove_button = QPushButton("Remove")
        button_row.addWidget(self.add_button)
        button_row.addWidget(self.edit_button)
        button_row.addWidget(self.remove_button)
        button_row.addStretch(1)  # buttons at their own width, not a third of a wide page each
        layout.addLayout(button_row)
        layout.addStretch(1)  # a short list leaves the room below it, not between its rows

        self.add_button.clicked.connect(self._on_add)
        self.edit_button.clicked.connect(self._on_edit)
        self.remove_button.clicked.connect(self._on_remove)
        self.list_widget.itemDoubleClicked.connect(lambda _item: self._on_edit())
        self.list_widget.currentRowChanged.connect(lambda _row: self._update_buttons())
        self.list_stack.hide_while_empty(self.add_button, self.edit_button, self.remove_button)
        self._update_buttons()
        for widget in (self.list_widget, self.add_button, self.remove_button, self.empty_state.button):
            tag(widget, "ground_stations")  # the scenario's list (gui.field_paths)

    def _update_buttons(self) -> None:
        """Edit and Remove only with a station selected (UI audit UI-05)."""
        selected = self.list_widget.currentRow() >= 0
        for button in (self.edit_button, self.remove_button):
            set_off_reason(button, selected, "Off: select a ground station in the list first.")

    def _refresh_list(self) -> None:
        self.list_widget.clear()
        for config in self._configs:
            self.list_widget.addItem(QListWidgetItem(f"{config.name} ({config.latitude_deg:.2f}, {config.longitude_deg:.2f})"))
        self._update_buttons()

    def _on_add(self) -> None:
        existing_names = {c.name for c in self._configs}
        dialog = GroundStationEditorDialog(parent=self, other_names=sorted(existing_names))
        base_name = dialog.name_edit.text()
        candidate, n = base_name, 1
        while candidate in existing_names:
            n += 1
            candidate = f"{base_name}-{n}"
        dialog.name_edit.setText(candidate)
        if getattr(self, "_edit_handler", None) is not None:
            # The Scenario editor (M4b): the station is added with the form's
            # defaults and its page opens; no dialog first.
            config = dialog.to_dataclass()
            dialog.deleteLater()
            self._configs.append(config)
            self._refresh_list()
            self.list_widget.setCurrentRow(len(self._configs) - 1)
            show_toast(self.window(), f"Added ground station {config.name!r}")
            self.changed.emit()
            self._edit_handler(len(self._configs) - 1)
            return
        if dialog.exec() == QDialog.DialogCode.Accepted:
            config = dialog.to_dataclass()
            if config.name in existing_names:
                report(self, f"Not added: a ground station named {config.name!r} already exists", kind="warning")
                return
            self._configs.append(config)
            self._refresh_list()
            self.list_widget.setCurrentRow(len(self._configs) - 1)
            show_toast(self.window(), f"Added ground station {config.name!r}")
            self.changed.emit()

    def set_edit_handler(self, handler) -> None:
        """``handler(row)`` replaces the editor dialog that Edit and a
        double-click open: the Scenario Editor shows the ground station's page
        in its tree instead (docs/ux-audit.md U-01, U-11)."""
        self._edit_handler = handler

    def replace_config(self, row: int, config) -> None:
        """Put ``config`` in ``row``, as an edit in the ground station's page
        does: the list's text follows, and :attr:`changed` is emitted."""
        self._configs[row] = config
        self.list_widget.item(row).setText(config.name)
        self.changed.emit()

    def _on_edit(self) -> None:
        row = self.list_widget.currentRow()
        if row >= 0 and getattr(self, "_edit_handler", None) is not None:
            self._edit_handler(row)
        elif row >= 0:
            self.edit_station(row)

    def edit_station_named(self, name: str, path: str = "", message: str = "") -> None:
        """Open the editor for the ground station ``name``, at the problem
        ``message`` about its field ``path`` when given (Problems, U-12)."""
        names = [config.name for config in self._configs]
        if name in names:
            self.list_widget.setCurrentRow(names.index(name))
            self.edit_station(names.index(name), path, message)

    def edit_station(self, row: int, path: str = "", message: str = "") -> None:
        other_names = sorted(c.name for i, c in enumerate(self._configs) if i != row)
        dialog = GroundStationEditorDialog(config=self._configs[row], parent=self, other_names=other_names)
        if message:
            dialog.show_problem(path, message)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_config = dialog.to_dataclass()
            if new_config.name in set(other_names):
                report(self, f"Not saved: a ground station named {new_config.name!r} already exists",
                       kind="warning")
                return
            self._configs[row] = new_config
            self._refresh_list()
            self.list_widget.setCurrentRow(row)
            show_toast(self.window(), f"Updated ground station {new_config.name!r}")
            self.changed.emit()

    def _on_remove(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0:
            return
        name = self._configs[row].name
        del self._configs[row]
        self._refresh_list()
        show_toast(self.window(), f"Removed ground station {name!r}", kind="info")
        self.changed.emit()

    def to_list(self) -> list[GroundStationConfig]:
        return list(self._configs)

    def from_list(self, configs: list[GroundStationConfig]) -> None:
        self._configs = list(configs)
        self._refresh_list()
        self.reloaded.emit()
