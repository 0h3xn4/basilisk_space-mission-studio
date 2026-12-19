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
"""The thermal readouts beside a 3D temperature view (slice S4: review
TC-05): what a thermal analyst reads off a model at one time, in numbers,
in the style of STK's data displays.

- **At this time** (a value sheet): the time, sunlit or in eclipse, the
  heaters' power, and the hottest and coldest element with where they are.
- **Nodes** (a table): every named node's temperature now, its coldest
  and hottest over the run, its margin to the nearer limit now, its
  status in words with its icon and its heaters on or off; a pin marks a
  node whose label is pinned in the 3D view. A double click pins or
  unpins a node.

The numbers come from ``thermal_map.snapshot`` (no Qt); the panel only
shows them. Updating it at a new time changes only the cells' texts, so
a selection and a sort stay while the view plays.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .data_table import DataTable, Row
from .theme import SPACE, set_role
from .thermal_map import DEFAULT_BANDS, STATUS_LOOK, CaseScale, Snapshot, case_scale
from .value_sheet import ValueSheet

#: The node table's columns (units in the headers, CLAUDE.md design rule 4).
HEADERS = ("Node", "Now [degC]", "Range [degC]", "Margin [K]", "Status", "Heater")
NUMERIC = (1, 2, 3)
_SHEET_NAMES = ("Time", "Sun", "Heater power", "Hottest", "Hottest at", "Coldest", "Coldest at")


def clock_text(time_s: float) -> str:
    """``T+hh:mm:ss`` (days first when there are any) of an elapsed time [s]."""
    whole = int(round(max(time_s, 0.0)))
    days, rest = divmod(whole, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, seconds = divmod(rest, 60)
    return "T+" + (f"{days}d " if days else "") + f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def sheet_rows(shot: Snapshot) -> list[tuple[str, str, str]]:
    """The "At this time" sheet's ``(name, value, unit)`` rows of ``shot``."""
    sun = "unknown" if shot.sunlit is None else ("sunlit" if shot.sunlit else "eclipse")
    rows = [("Time", clock_text(shot.time_s), ""), ("Sun", sun, ""), ("Heater power", f"{shot.heater_w:.1f}", "W")]
    for title, which in (("Hottest", shot.hottest), ("Coldest", shot.coldest)):
        rows.append((title, "-" if which is None else f"{which[1]:.1f}", "°C"))
        rows.append((f"{title} at", "-" if which is None else which[0], ""))
    return rows


def node_rows(shot: Snapshot, pinned: Sequence[str] = ()) -> list[Row]:
    """The node table's rows of ``shot``: numbers with their sort keys, the
    range over the run as "low to high", the status as a word behind its
    icon, the margin marked when negative, a pinned node behind a pin."""
    rows = []
    for node in shot.nodes:
        icon_name, ink = STATUS_LOOK.get(node.status, STATUS_LOOK["none"])
        text_ink = "text.primary" if node.status == "within" else (f"{ink}.text" if ink.startswith("status.") else ink)
        marks = {4: (icon_name, ink, text_ink)}
        margin = "" if node.margin_k is None else f"{node.margin_k:+.1f}"
        if node.margin_k is not None and node.margin_k < 0.0:
            marks[3] = (icon_name, ink, text_ink)  # outside its limit now: the icon and the status's ink
        tooltips = {}
        if node.name in pinned:
            marks[0] = ("pin", "text.secondary", "text.primary")
            tooltips[0] = f"{node.name}: its label is pinned in the 3D view"
        status = "no limits" if node.status == "none" else node.status
        limits = []
        if node.operating_c is not None:
            limits.append(f"operating {node.operating_c[0]:.1f} to {node.operating_c[1]:.1f} °C")
        if node.survival_c is not None:
            limits.append(f"survival {node.survival_c[0]:.1f} to {node.survival_c[1]:.1f} °C")
        tip = "; ".join(limits) or "No limits set for this node"
        tooltips.update({2: "The coldest and the hottest over the run", 3: tip, 4: tip})
        heater = node.heater + (f" ({node.heater_w:.1f} W)" if node.heater == "on" else "")
        rows.append(Row([node.name, f"{node.now_c:.1f}", f"{node.min_c:.1f} to {node.max_c:.1f}", margin, status,
                         heater],
                        tooltips=tooltips,
                        keys=[node.name, node.now_c, node.min_c,
                              float("inf") if node.margin_k is None else node.margin_k, status, heater],
                        marks=marks))
    return rows


def update_rows(table: DataTable, headers: Sequence[str], rows: list[Row], numeric: Sequence[int] = (),
                stretch: int = 0) -> None:
    """Show ``rows`` in ``table``: when the same nodes are listed under the
    same headers, with the same marks on their first cell (a pin), only the
    cells change (the selection, the sort and the scroll position stay);
    otherwise the table is set again, its columns sized for the new rows."""
    model = table.model
    same = (list(model.headers) == list(headers) and len(model.rows) == len(rows)
            and all(old.cells[0] == new.cells[0] and (0 in old.marks) == (0 in new.marks)
                    for old, new in zip(model.rows, rows)))
    if not same:
        table.set_table(headers, rows, numeric=numeric, stretch=stretch)
        return
    model.rows = list(rows)
    if rows:
        model.dataChanged.emit(model.index(0, 0), model.index(len(rows) - 1, len(headers) - 1))


class ThermalReadouts(QWidget):
    """The readouts panel (module docstring). :attr:`pin_toggled` carries a
    node whose label the user pins or unpins (a double click, or **Pin**)."""

    pin_toggled = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("thermalReadouts")
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        self.sheet = ValueSheet("At this time", [(name, "-", "") for name in _SHEET_NAMES], wrap=True)
        column.addWidget(self.sheet)
        bar = QHBoxLayout()
        bar.setSpacing(SPACE["sm"])
        self.nodes_title = set_role(QLabel("Nodes"), role="heading")
        bar.addWidget(self.nodes_title)
        bar.addStretch(1)
        self.pin_button = QPushButton("Pin label")
        set_role(self.pin_button, variant="secondary")
        self.pin_button.setToolTip("Pin or unpin the selected node's label in the 3D view: its name, its "
                                   "temperature now and its status (or double-click the node)")
        self.pin_button.clicked.connect(self._pin_selected)
        bar.addWidget(self.pin_button)
        column.addLayout(bar)
        self.table = DataTable("No thermal result to read.")
        self.table.set_fit_width(True)  # every column in the panel's width, no sideways scroll
        self.table.view.doubleClicked.connect(self._on_double_click)
        column.addWidget(self.table, 1)
        self.shot: Snapshot | None = None
        self.pinned: list[str] = []

    def set_pinning(self, on: bool) -> None:
        """Offer pinning (the Pin label button) or not (Results › 3D View,
        which has no labels to pin)."""
        self.pin_button.setVisible(on)

    def show_snapshot(self, shot: Snapshot | None, pinned: Sequence[str] = ()) -> None:
        """Show ``shot`` (None: nothing), with ``pinned`` nodes' labels marked."""
        self.shot, self.pinned = shot, list(pinned)
        if shot is None:
            self.sheet.update_values([(name, "-", "") for name in _SHEET_NAMES])
            self.table.set_table(HEADERS, [], numeric=NUMERIC, stretch=len(HEADERS) - 1)
            return
        self.sheet.update_values(sheet_rows(shot))
        # The heaters' column takes the width left: the nodes' names are measured whole, a pin included.
        update_rows(self.table, HEADERS, node_rows(shot, self.pinned), NUMERIC, stretch=len(HEADERS) - 1)

    def node_at(self, row: int) -> str | None:
        rows = self.table.model.rows
        return rows[row].cells[0] if 0 <= row < len(rows) else None

    def _selected_node(self) -> str | None:
        rows = self.table.view.selectionModel().selectedRows() if self.table.view.selectionModel() else []
        return self.node_at(self.table.proxy.mapToSource(rows[0]).row()) if rows else None

    def _pin_selected(self) -> None:
        node = self._selected_node()
        if node is not None:
            self.pin_toggled.emit(node)

    def _on_double_click(self, index) -> None:
        node = self.node_at(self.table.proxy.mapToSource(index).row())
        if node is not None:
            self.pin_toggled.emit(node)

    def text(self) -> str:
        """The sheet and the table as text (for copying and the tests)."""
        return self.sheet.text() + "\n" + self.table.copy_text()




class ScaleSettings(QObject):
    """The colour scale's choices both 3D views use (decision TV-01): the
    bands, the palette and a fixed range (None: each case's own whole
    range). The thermal viewer sets them; Results › 3D View follows
    :attr:`changed`. One per application (:func:`scale_settings`)."""

    changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.bands = DEFAULT_BANDS
        self.palette = "Plasma"
        self.fixed_range: tuple | None = None

    def set(self, bands: int, palette: str, fixed_range: tuple | None) -> None:
        """New choices; :attr:`changed` only when one differs."""
        new = (int(bands), str(palette), None if fixed_range is None else (float(fixed_range[0]),
                                                                          float(fixed_range[1])))
        if new != (self.bands, self.palette, self.fixed_range):
            self.bands, self.palette, self.fixed_range = new
            self.changed.emit()

    def scale(self, low_c: float, high_c: float) -> CaseScale:
        """The scale of a case whose whole range is ``low_c`` to ``high_c``."""
        return case_scale(low_c, high_c, self.bands, self.fixed_range, self.palette)


_SETTINGS: list = []


def scale_settings() -> ScaleSettings:
    """The application's :class:`ScaleSettings`, made on first use."""
    if not _SETTINGS:
        _SETTINGS.append(ScaleSettings())
    return _SETTINGS[0]
