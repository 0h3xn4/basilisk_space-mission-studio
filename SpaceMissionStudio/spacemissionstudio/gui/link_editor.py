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

"""Scenario › Links: the scenario's radio links between two terminals
(:class:`schema.links.LinkConfig`, schema 12, decision XL-1), a list with
Add and Remove and the selected link's form under it (:class:`InlineForm`,
as the Monte Carlo lists).

A link's ends are picked from the scenario's spacecraft and ground
stations, so the list needs their names (:meth:`LinkListWidget.set_terminals`)
and the third bodies that can block it (:meth:`LinkListWidget.set_third_bodies`).
"""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..schema.links import LinkConfig
from .display_units import file_value, set_file_value
from .feedback import report, show_toast
from .field_paths import tag, tag_fields
from .field_text import body_label
from .inline_form import InlineForm
from .theme import ROW_HEIGHT, set_role
from .widgets import ComboBox, EmptyStack, EmptyState, RowHeightDelegate, finish_form, precise_spin

_GHZ = 1.0e-9  # the box shows GHz, the file has Hz
_MBPS = 1.0e-6  # the box shows Mbit/s, the file has bit/s
_KINDS = {"crosslink": "Crosslink", "downlink": "Downlink", "uplink": "Uplink"}

#: Each form widget and the link field it edits (gui.field_paths).
FIELD_WIDGETS = {"name_edit": "name", "transmitter_combo": "transmitter", "receiver_combo": "receiver",
                 "frequency_ghz": "frequency_hz", "tx_power_w": "tx_power_w",
                 "tx_antenna_gain_dbi": "tx_antenna_gain_dbi", "rx_antenna_gain_dbi": "rx_antenna_gain_dbi",
                 "system_noise_temp_k": "system_noise_temp_k", "data_rate_mbps": "data_rate_bps",
                 "implementation_loss_db": "implementation_loss_db", "required_ebno_db": "required_ebno_db",
                 "light_time_check": "light_time", "grazing_altitude_km": "grazing_altitude_km",
                 "occulting_list": "occulting_bodies"}


class LinkEditorDialog(QDialog):
    """One link's form (shown under the list, :class:`InlineForm`)."""

    def __init__(self, item: LinkConfig, spacecraft: list, stations: list, third_bodies: list,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Edit link")
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit(item.name)
        self.name_edit.setToolTip("The link's name: its plots and series are link.<name>.range, .doppler, ...")
        form.addRow("Name", self.name_edit)

        self.transmitter_combo = self._terminal_combo(item.transmitter, spacecraft, stations)
        self.transmitter_combo.setToolTip("The spacecraft or ground station that sends.")
        form.addRow("Transmitter", self.transmitter_combo)
        self.receiver_combo = self._terminal_combo(item.receiver, spacecraft, stations)
        self.receiver_combo.setToolTip("The spacecraft or ground station that receives. Two spacecraft make a "
                                       "crosslink; a ground station at one end makes a downlink or an uplink.")
        form.addRow("Receiver", self.receiver_combo)
        self.kind_label = QLabel()
        set_role(self.kind_label, role="caption")
        form.addRow("Kind", self.kind_label)
        self._spacecraft = list(spacecraft)
        self.transmitter_combo.currentIndexChanged.connect(self._show_kind)
        self.receiver_combo.currentIndexChanged.connect(self._show_kind)
        self._show_kind()

        self.frequency_ghz = precise_spin(0.001, 1000.0, 0.0, decimals=6, step=0.1)
        set_file_value(self.frequency_ghz, item.frequency_hz, _GHZ)
        self.frequency_ghz.setToolTip("Carrier frequency as transmitted; the Doppler shift is relative to it. "
                                      "Shown in GHz, saved in Hz (frequency_hz).")
        form.addRow("Frequency [GHz]", self.frequency_ghz)
        self.tx_power_w = precise_spin(0.001, 1.0e4, item.tx_power_w, decimals=3, step=1.0)
        self.tx_power_w.setToolTip("Transmitter RF output power.")
        form.addRow("Transmit power [W]", self.tx_power_w)
        self.tx_antenna_gain_dbi = precise_spin(-50.0, 100.0, item.tx_antenna_gain_dbi, decimals=2, step=1.0)
        self.tx_antenna_gain_dbi.setToolTip("Transmit antenna gain toward the receiver; the antennas are taken as "
                                            "pointed at each other (no pattern, no pointing loss).")
        form.addRow("Transmit antenna gain [dBi]", self.tx_antenna_gain_dbi)
        self.rx_antenna_gain_dbi = precise_spin(-50.0, 100.0, item.rx_antenna_gain_dbi, decimals=2, step=1.0)
        self.rx_antenna_gain_dbi.setToolTip("Receive antenna gain toward the transmitter.")
        form.addRow("Receive antenna gain [dBi]", self.rx_antenna_gain_dbi)
        # Two columns, so the form fits a 1280 x 720 screen (tests/gui/test_dialogs_fit_the_screen.py):
        # the ends and the radio on the left, the receiver, the data and the line of sight on the right.
        right = QFormLayout()
        self.system_noise_temp_k = precise_spin(0.1, 1.0e5, item.system_noise_temp_k, decimals=2, step=10.0)
        self.system_noise_temp_k.setToolTip("Receiver system noise temperature. Lower is a quieter receiver.")
        right.addRow("System noise temperature [K]", self.system_noise_temp_k)
        self.data_rate_mbps = precise_spin(1.0e-6, 1.0e6, 0.0, decimals=6, step=1.0)
        set_file_value(self.data_rate_mbps, item.data_rate_bps, _MBPS)
        self.data_rate_mbps.setToolTip("Data rate while the link closes; the data volume counts it. Shown in "
                                       "Mbit/s, saved in bit/s (data_rate_bps).")
        right.addRow("Data rate [Mbit/s]", self.data_rate_mbps)
        self.implementation_loss_db = precise_spin(0.0, 50.0, item.implementation_loss_db, decimals=2, step=0.5)
        self.implementation_loss_db.setToolTip("A fixed allowance for polarization, cable and implementation "
                                               "losses.")
        right.addRow("Implementation loss [dB]", self.implementation_loss_db)
        self.required_ebno_db = precise_spin(-50.0, 50.0, item.required_ebno_db, decimals=2, step=0.5)
        self.required_ebno_db.setToolTip("The Eb/N0 the receiver's modulation and coding need. The margin is the "
                                         "computed Eb/N0 minus this value.")
        right.addRow("Required Eb/N0 [dB]", self.required_ebno_db)

        self.light_time_check = QCheckBox("Correct for the light time")
        self.light_time_check.setChecked(item.light_time)
        self.light_time_check.setToolTip("The receiver at each sample's time, the transmitter where it was when "
                                         "the signal left it. Off: both at the same time.")
        right.addRow("", self.light_time_check)
        self.grazing_altitude_km = precise_spin(0.0, 1000.0, item.grazing_altitude_km, decimals=1, step=10.0)
        self.grazing_altitude_km.setToolTip("Between two spacecraft, the central body blocks a line of sight that "
                                            "passes lower than this above its equatorial radius (an allowance "
                                            "for the atmosphere). A ground end uses its station's elevation mask.")
        right.addRow("Grazing altitude [km]", self.grazing_altitude_km)

        self.occulting_list = QListWidget()
        set_role(self.occulting_list, role="checklist")
        self.occulting_list.setFrameShape(QFrame.Shape.NoFrame)
        self.occulting_list.setItemDelegate(RowHeightDelegate(self.occulting_list))
        self.occulting_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.occulting_list.setToolTip("Third bodies that also block the line of sight (the central body always "
                                       "does). The list offers the third bodies of Environment.")
        bodies = list(dict.fromkeys(list(third_bodies) + list(item.occulting_bodies)))
        for body in bodies:
            entry = QListWidgetItem(body_label(body) if body in third_bodies else f"{body} (not a third body)")
            entry.setData(Qt.ItemDataRole.UserRole, body)
            entry.setFlags(entry.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            entry.setCheckState(Qt.CheckState.Checked if body in item.occulting_bodies else Qt.CheckState.Unchecked)
            self.occulting_list.addItem(entry)
        self.occulting_list.setFixedHeight(max(1, len(bodies)) * max(ROW_HEIGHT, self.occulting_list.sizeHintForRow(0))
                                           + 2 * self.occulting_list.frameWidth())
        self.occulting_list.setVisible(bool(bodies))
        self.no_bodies_label = QLabel("None: add the Moon or another third body in Environment first.")
        set_role(self.no_bodies_label, role="caption")
        self.no_bodies_label.setVisible(not bodies)
        holder = QWidget()
        holder_layout = QVBoxLayout(holder)
        holder_layout.setContentsMargins(0, 0, 0, 0)
        holder_layout.addWidget(self.occulting_list)
        holder_layout.addWidget(self.no_bodies_label)
        right.addRow("Also blocked by", holder)
        columns = QHBoxLayout()
        columns.addLayout(form)
        columns.addLayout(right)
        layout.addLayout(columns)
        finish_form(self)
        self.resize(self.sizeHint())

    @staticmethod
    def _terminal_combo(current: str, spacecraft: list, stations: list) -> ComboBox:
        combo = ComboBox()
        for name in spacecraft:
            combo.addItem(f"{name} (spacecraft)", userData=name)
        for name in stations:
            combo.addItem(f"{name} (ground station)", userData=name)
        index = combo.findData(current)
        if index < 0:  # renamed or removed since: kept, and shown so
            combo.addItem(f"{current} (not found in this scenario)", userData=current)
            index = combo.count() - 1
        combo.setCurrentIndex(index)
        return combo

    def _show_kind(self, *_args) -> None:
        link = LinkConfig(name="", transmitter=self.transmitter_combo.currentData() or "",
                          receiver=self.receiver_combo.currentData() or "")
        self.kind_label.setText(_KINDS[link.kind(self._spacecraft)])

    def checked_bodies(self) -> list:
        """The bodies ticked in the list, in its order."""
        return [self.occulting_list.item(i).data(Qt.ItemDataRole.UserRole)
                for i in range(self.occulting_list.count())
                if self.occulting_list.item(i).checkState() == Qt.CheckState.Checked]

    def to_dataclass(self) -> LinkConfig:
        """The link in the form; the scenario's check refuses what does not fit, naming the field."""
        name = self.name_edit.text().strip()
        if not name:
            raise ValueError("a link needs a name")
        return LinkConfig(name=name, transmitter=self.transmitter_combo.currentData(),
                          receiver=self.receiver_combo.currentData(),
                          frequency_hz=file_value(self.frequency_ghz), tx_power_w=self.tx_power_w.value(),
                          tx_antenna_gain_dbi=self.tx_antenna_gain_dbi.value(),
                          rx_antenna_gain_dbi=self.rx_antenna_gain_dbi.value(),
                          system_noise_temp_k=self.system_noise_temp_k.value(),
                          data_rate_bps=file_value(self.data_rate_mbps),
                          implementation_loss_db=self.implementation_loss_db.value(),
                          required_ebno_db=self.required_ebno_db.value(),
                          light_time=self.light_time_check.isChecked(),
                          grazing_altitude_km=self.grazing_altitude_km.value(),
                          occulting_bodies=self.checked_bodies())


def link_text(item: LinkConfig, spacecraft: list) -> str:
    """A link's line in the list: its name, kind and ends."""
    return f"{item.name}: {_KINDS[item.kind(spacecraft)].lower()} {item.transmitter} to {item.receiver}"


class LinkListWidget(QWidget):
    """The scenario's links, with Add and Remove and the selected link's
    form under it, or the empty state with Add while there is none."""

    changed = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._items: list = []
        self._spacecraft: list = []
        self._stations: list = []
        self._third_bodies: list = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list_widget = QListWidget()
        self.empty_state = EmptyState("No links", "A link joins two spacecraft (a crosslink), or a spacecraft and "
                                      "a ground station (a downlink or an uplink). The run then gives its range, "
                                      "range rate, light time, Doppler shift, line of sight, margin and data sent.",
                                      "Add link", compact=True)
        self.empty_state.button.clicked.connect(self._on_add)
        tag(self.empty_state.button, "")  # adds to the list (gui.field_paths)
        self.list_stack = EmptyStack(self.list_widget, self.empty_state, fit_rows=True)
        layout.addWidget(self.list_stack)
        button_row = QHBoxLayout()
        self.add_button = QPushButton("Add")
        self.add_button.setToolTip("Add a link between the first two terminals: its form opens below.")
        self.remove_button = QPushButton("Remove")
        button_row.addWidget(self.add_button)
        button_row.addWidget(self.remove_button)
        button_row.addStretch(1)
        layout.addLayout(button_row)
        self.inline = InlineForm(self.list_widget, self._form_for, lambda form, _row: form.to_dataclass())
        self.inline.applied.connect(self._on_applied)
        layout.addWidget(self.inline)
        layout.addStretch(1)
        for widget in (self.list_widget, self.add_button, self.remove_button):  # the list itself (gui.field_paths)
            tag(widget, "")
        self.add_button.clicked.connect(self._on_add)
        self.remove_button.clicked.connect(self._on_remove)
        self.list_stack.hide_while_empty(self.add_button, self.remove_button)

    def set_terminals(self, spacecraft: list, stations: list) -> None:
        """The spacecraft and ground stations a link's ends can be."""
        if list(spacecraft) == self._spacecraft and list(stations) == self._stations:
            return
        self.inline.flush()
        self._spacecraft, self._stations = list(spacecraft), list(stations)
        self._refresh_list()
        if self.inline.form is not None:
            self.inline.show_row(self.inline.row)

    def set_third_bodies(self, bodies: list) -> None:
        """The third bodies a link can be blocked by (Environment's)."""
        if list(bodies) == self._third_bodies:
            return
        self.inline.flush()
        self._third_bodies = list(bodies)
        if self.inline.form is not None:
            self.inline.show_row(self.inline.row)

    def _refresh_list(self) -> None:
        blocked = self.list_widget.blockSignals(True)
        try:
            row = self.list_widget.currentRow()
            self.list_widget.clear()
            for item in self._items:
                self.list_widget.addItem(QListWidgetItem(link_text(item, self._spacecraft)))
            if 0 <= row < len(self._items):
                self.list_widget.setCurrentRow(row)
        finally:
            self.list_widget.blockSignals(blocked)

    def _on_add(self) -> None:
        """A link between the first two terminals (two spacecraft when there
        are two: a crosslink); its form opens."""
        self.inline.flush()
        terminals = self._spacecraft + self._stations
        if not self._spacecraft or len(terminals) < 2:
            report(self, "Not added: a link needs a spacecraft and a second spacecraft or ground station – add "
                         "them first", kind="warning")
            return
        names = {item.name for item in self._items}
        number = len(self._items) + 1
        while f"link-{number}" in names:
            number += 1
        item = LinkConfig(name=f"link-{number}", transmitter=terminals[0], receiver=terminals[1])
        self._items.append(item)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._items) - 1)
        show_toast(self.window(), f"Added link {item.name}: set its frequency, power and gains")
        self.changed.emit()

    def _form_for(self, row: int) -> LinkEditorDialog:
        form = LinkEditorDialog(self._items[row], self._spacecraft, self._stations, self._third_bodies, parent=self)
        tag_fields(form, FIELD_WIDGETS)
        return form

    def _on_applied(self, row: int, item) -> None:
        if not 0 <= row < len(self._items) or item == self._items[row]:
            return
        self._items[row] = item
        self.list_widget.item(row).setText(link_text(item, self._spacecraft))
        self.changed.emit()

    def _on_remove(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0:
            return
        self.inline.discard()
        item = self._items.pop(row)
        self._refresh_list()
        show_toast(self.window(), f"Removed link {item.name}", kind="info")
        self.changed.emit()

    def flush(self) -> None:
        """Apply an edit the form still holds."""
        self.inline.flush()

    def to_list(self) -> list:
        return [copy.deepcopy(item) for item in self._items]

    def from_list(self, items: list) -> None:
        self.inline.discard()
        self._items = list(items)
        self._refresh_list()
