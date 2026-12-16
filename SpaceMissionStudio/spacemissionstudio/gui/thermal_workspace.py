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
"""The Thermal area (thermal review R2, TH-02): the thermal work of the
scenario in one place, with the side list of :mod:`gui.workspace_area`.

* **Thermal model**: each spacecraft's model at a glance (nodes,
  conductors, heaters, cases) and **Edit thermal model**, which opens it
  in Scenario › Spacecraft › <name> › Thermal model. The model is an input
  of the scenario, so its one editor stays there (decision WS-4).
* **Analysis**: the thermal page (Solve, the cases' temperatures, heat
  flows, summary, heaters and radiators, 3D model, studies and notes),
  its tabs as the list's sections. It is the same page as Run › Thermal
  and Results › Thermal (:mod:`gui.shared_tab`): it moves here when this
  page is picked.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .data_table import DataTable, Row
from .theme import set_role
from .widgets import TabWidget, set_off_reason
from .workspace_area import Workspace

MODEL_PAGE = "Thermal model"
ANALYSIS_PAGE = "Analysis"
_HEADERS = ("Spacecraft", "State", "Nodes", "Conductors", "Radiative links", "Heaters", "Cases")
_NUMERIC = (2, 3, 4, 5, 6)
# The states of a spacecraft's thermal model, as the table says them.
MODELLED, NO_MODEL, NEEDS_ATTITUDE = "Modelled", "No model", "Needs Full attitude"


def model_rows(scenario) -> list[Row]:
    """A row per spacecraft of ``scenario``: its thermal model's state and
    size. Orbit-only scenarios solve no thermal model (TH-03)."""
    from ..thermal.cases import cases_of

    rows = []
    orbit_only = getattr(scenario, "simulation_mode", "") == "orbit_only"
    for spacecraft in scenario.spacecraft if scenario is not None else []:
        thermal = getattr(spacecraft, "thermal", None)
        if orbit_only:
            rows.append(Row([spacecraft.name, NEEDS_ATTITUDE, "", "", "", "", ""],
                            tooltips={1: "Orbit only simulates no attitude, which the thermal cases are solved on. "
                                         "Edit thermal model says how to switch."}, muted=frozenset({1})))
            continue
        if thermal is None:
            rows.append(Row([spacecraft.name, NO_MODEL, "", "", "", "", ""],
                            tooltips={1: "Edit thermal model adds one."}, muted=frozenset({1})))
            continue
        cases = cases_of(thermal)
        rows.append(Row([spacecraft.name, MODELLED, str(len(thermal.nodes)),
                         str(len(thermal.conductors) + len(thermal.heat_pipes)), str(len(thermal.radiative_links)),
                         str(len(thermal.heaters)), str(len(cases))],
                        tooltips={3: "Conductors and heat pipes",
                                  6: ", ".join(case.name for case in cases) + (
                                      " (the presets: the model names no case)" if not thermal.cases else "")}))
    return rows


class ThermalModelsPage(QWidget):
    """Each spacecraft's thermal model, and the way to edit it."""

    edit_requested = Signal(str)  # a spacecraft's name

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._names: list[str] = []
        layout = QVBoxLayout(self)
        intro = QLabel("The thermal model of each spacecraft. The model is part of the scenario: Edit thermal model "
                       "opens it in the Scenario area. Solve it and read its results under Analysis.")
        intro.setWordWrap(True)
        set_role(intro, tone="secondary")
        layout.addWidget(intro)
        commands = QHBoxLayout()
        self.edit_button = QPushButton("Edit thermal model")
        self.edit_button.clicked.connect(self._on_edit)
        commands.addWidget(self.edit_button)
        commands.addStretch(1)
        layout.addLayout(commands)
        self.table = DataTable("The scenario has no spacecraft. Add one in Scenario › Spacecraft.")
        self.table.set_single_pick()
        self.table.row_chosen.connect(self._refresh_edit)
        self.table.view.doubleClicked.connect(self._on_edit)
        layout.addWidget(self.table, 1)
        self.set_scenario(None)

    def set_scenario(self, scenario) -> None:
        """The scenario shown (None: none, or one that does not validate)."""
        picked = self.picked()
        self._names = [sc.name for sc in scenario.spacecraft] if scenario is not None else []
        self.table.set_table(_HEADERS, model_rows(scenario), numeric=_NUMERIC)
        if self._names:
            self.pick(picked if picked in self._names else self._names[0])
        self._refresh_edit()

    def picked(self) -> str | None:
        row = self.table.chosen_row()
        return self._names[row] if row is not None and row < len(self._names) else None

    def pick(self, name: str) -> None:
        if name in self._names:
            self.table.view.selectRow(self._names.index(name))

    def _refresh_edit(self, *_args) -> None:
        set_off_reason(self.edit_button, self.picked() is not None,
                       "Off: pick a spacecraft in the table." if self._names else "Off: the scenario has no spacecraft.")
        if self.edit_button.isEnabled():
            self.edit_button.setToolTip(f"Open the thermal model of {self.picked()} in the Scenario area.")

    def _on_edit(self, *_args) -> None:
        name = self.picked()
        if name is not None:
            self.edit_requested.emit(name)


class ThermalWorkspace(Workspace):
    """The Thermal area's pages. ``analysis_holder`` is the place of the
    shared thermal page here (a tab widget without a tab bar, for
    :class:`.shared_tab.SharedTab`); :meth:`attach_analysis` adds its
    page, its tabs as sections, once the shared page is set up."""

    analysis_requested = Signal()  # the Analysis page was picked: the thermal page comes here

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Thermal", parent)
        self.analysis_holder = TabWidget()
        self.analysis_holder.setObjectName("thermalAnalysisHolder")
        self.analysis_holder.tabBar().hide()  # one page: the list names it
        self.analysis_holder.setDocumentMode(True)
        self.analysis_item = None
        self.models_page = ThermalModelsPage()
        self.models_item = self.add_page(MODEL_PAGE, self.models_page)

    def attach_analysis(self, tabs) -> None:
        """The Analysis page, its sections the thermal page's tabs ``tabs``."""
        self.analysis_item = self.add_tabs_page(ANALYSIS_PAGE, self.analysis_holder, tabs)

    def set_scenario(self, scenario) -> None:
        self.models_page.set_scenario(scenario)

    def _on_page_shown(self, page: QWidget) -> None:
        if page is self.analysis_holder:
            self.analysis_requested.emit()  # the page moves here first, so its sections show its tabs
        super()._on_page_shown(page)
