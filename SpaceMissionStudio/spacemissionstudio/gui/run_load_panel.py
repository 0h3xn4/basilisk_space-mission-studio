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
"""The run's bus load on Power › Power modes (System Budget Studio merge,
phases 2 and 4, decision B-33): the constant load of the power system, or
the power budget's system modes from a starting mode on, with or without
the margins, and the hold power of each attitude mode the run holds.

The panel edits a copy of the spacecraft's ``budgets.run`` and hands the
section over (:attr:`RunLoadPanel.edited`); the calculations are in
``engine.power_modes``."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..engine import power_modes
from ..schema.budgets import PointingLoadConfig, RunPowerConfig
from .budgets_area import Column, EditableTable, clone, number_text, with_source, with_value
from .field_paths import scope, tag_fields
from .theme import SPACE, set_role
from .widgets import ComboBox

_NOT_GIVEN = "not given"


@dataclass
class _Hold:
    """A row of the hold power table: an attitude mode and its entry of
    ``pointing_loads``, or None."""

    mode: str
    load: PointingLoadConfig | None


class RunLoadPanel(QWidget):
    """What the run draws for the spacecraft's bus (module docstring)."""

    edited = Signal(object)  # the budgets section with its new ``run``

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._section = None  # the panel's own copy of the section
        self._spacecraft = None
        self._showing = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        label = QLabel("Bus load in the run")
        self.mode_combo = ComboBox()
        self.mode_combo.setAccessibleName("Bus load in the run")
        self.mode_combo.setToolTip("The load the run draws for the bus: one constant number, or the load of the "
                                   "system mode the spacecraft is in. A Mission Sequence step can change the mode.")
        label.setBuddy(self.mode_combo)
        self.margins_check = QCheckBox("With margins")
        self.margins_check.setToolTip("Draw the mode's power with the unit and system margins of the power budget")
        row.addWidget(label)
        row.addWidget(self.mode_combo)
        row.addWidget(self.margins_check)
        row.addStretch(1)
        layout.addLayout(row)
        self.load_label = set_role(QLabel(), tone="secondary")
        self.load_label.setWordWrap(True)
        layout.addWidget(self.load_label)
        self.holds_table = EditableTable("Hold power per attitude mode", "No attitude mode",
                                         "The spacecraft has no attitude control, so it holds no attitude mode.")
        self.holds_table.setMaximumHeight(140)  # [px] its heading and three rows; the power modes keep the room
        self.holds_table.model.edited.connect(self._commit)
        layout.addWidget(self.holds_table)
        # Each field's place in the spacecraft's budgets (gui.field_paths); this panel is the scope
        # spacecraft[i].budgets of the spacecraft it shows (set_spacecraft).
        tag_fields(self, {"mode_combo": "run.initial_mode", "margins_check": "run.margins",
                          "holds_table": "run.pointing_loads"})
        self.mode_combo.currentIndexChanged.connect(self._on_mode)
        self.margins_check.toggled.connect(self._on_margins)

    # -- what is shown ----------------------------------------------------------------------------------------------

    def set_spacecraft(self, spacecraft, scenario=None) -> None:
        """Show ``spacecraft``'s choice; hidden without a power system or
        system modes. ``scenario``: which attitude modes the run holds."""
        section = spacecraft.budgets if spacecraft is not None else None
        usable = section is not None and bool(section.modes) and spacecraft.power is not None
        self.setVisible(usable)
        self._spacecraft = spacecraft if usable else None
        self._section = clone(section) if usable else None
        if not usable:
            return
        crafts = [sc.name for sc in scenario.spacecraft] if scenario is not None else []
        scope(self, f"spacecraft[{crafts.index(spacecraft.name)}].budgets" if spacecraft.name in crafts else "")
        run = section.run
        self._showing = True
        try:
            self.mode_combo.clear()
            self.mode_combo.addItem(f"Constant: {number_text(spacecraft.power.bus_idle_power_w)} W (Power system)", None)
            for mode in section.modes:
                self.mode_combo.addItem(f"System modes, starting in {mode.name}", mode.name)
            self.mode_combo.setCurrentIndex(self.mode_combo.findData(run.initial_mode) if run is not None else 0)
            self.margins_check.setVisible(run is not None)
            self.margins_check.setChecked(run is not None and run.margins)
        finally:
            self._showing = False
        self.load_label.setText(self._load_text())
        self.holds_table.setVisible(run is not None)
        if run is not None:
            names = power_modes.attitude_modes_used(scenario, spacecraft)
            names += [load.attitude_mode for load in run.pointing_loads if load.attitude_mode not in names]
            self.holds_table.set_rows([_Hold(name, self._section.run.pointing_load(name)) for name in names],
                                      self._columns())

    def _load_text(self) -> str:
        """The load of each system mode, as the run draws it."""
        if self._section.run is None:
            return "The run does not use the system modes: the battery sees one constant load."
        try:
            loads = power_modes.run_loads(self._spacecraft)
        except (ValueError, KeyError):  # a section being edited, not valid yet: Problems says why
            return "The loads show when the problems of the power budget are solved."
        texts = [f"{mode} {'unknown (TBD)' if load is None else f'{load:.2f} W'}" for mode, load in loads.modes.items()]
        return (f"The battery sees each mode's average source power{' with margins' if loads.margins else ''}: "
                f"{', '.join(texts)}. An assignment step of the Mission Sequence (controller power) changes the "
                "mode.")

    def _columns(self) -> list[Column]:
        buses = [bus.name for bus in self._section.buses]
        return [
            Column("Attitude mode", lambda h: h.mode),
            Column("Hold power [W]", lambda h: h.load.power_w.value if h.load is not None else None, self._put_power,
                   "number", placeholder=lambda h: h.load is not None and h.load.power_w.placeholder,
                   empty=_NOT_GIVEN,
                   tip="What attitude control draws while it holds this mode, on top of the system mode; empty: not "
                       "given, nothing is added"),
            Column("Source", lambda h: h.load.power_w.source if h.load is not None else "", self._put_source,
                   editable=lambda h: h.load is not None, tip='Where the number comes from; "TBD" marks a placeholder'),
            Column("Bus", lambda h: h.load.bus if h.load is not None else "",
                   lambda h, v: setattr(h.load, "bus", v), "choice", lambda _h: buses,
                   editable=lambda h: h.load is not None, tip="The bus whose converter the hold power goes through"),
        ]

    # -- edits ------------------------------------------------------------------------------------------------------

    def _put_power(self, hold: _Hold, number) -> None:
        loads = self._section.run.pointing_loads
        if number is None:
            if hold.load is not None:
                loads.remove(hold.load)
                hold.load = None
            return
        if hold.load is None:
            buses = self._section.buses
            hold.load = PointingLoadConfig(hold.mode, with_value(None, number), buses[0].name if buses else "")
            loads.append(hold.load)
        else:
            hold.load.power_w = with_value(hold.load.power_w, number)

    @staticmethod
    def _put_source(hold: _Hold, source: str) -> None:
        hold.load.power_w = with_source(hold.load.power_w, source) or hold.load.power_w

    def _on_mode(self, _index: int) -> None:
        if self._showing or self._section is None:
            return
        mode = self.mode_combo.currentData()
        if mode is None:
            self._section.run = None
        elif self._section.run is None:
            self._section.run = RunPowerConfig(mode)
        else:
            self._section.run.initial_mode = mode
        self._commit()

    def _on_margins(self, on: bool) -> None:
        if self._showing or self._section is None or self._section.run is None:
            return
        self._section.run.margins = on
        self._commit()

    def _commit(self) -> None:
        self.edited.emit(clone(self._section))
