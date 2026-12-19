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
"""The Thermal area (thermal review R2, TH-02; thermal coherence review
S2, TC-07/08/09/11): the whole thermal job in one place, its list in the
order of the work.

* **Overview**: each spacecraft's thermal model at a glance (nodes,
  conductors, heaters, cases); **Edit thermal model** opens it under Model.
* **Model** (Nodes, Faces, Couplings, Heat loads) and **Cases** (Cases and
  Monte Carlo, Margins and solver): the spacecraft's thermal model editor.
  It is the Scenario Editor's own Thermal model section, shown here: the
  same widgets move (:mod:`gui.shared_tab`), so there is one editor, its
  edits go through the scenario as before (Undo, the Problems panel), and
  Scenario › Spacecraft › <name> › Thermal model still opens it there.
* **Solve**, **Results** (Temperatures, Heat flows, Summary, Heaters and
  radiators, 3D model, Notes) and **Studies**: the thermal page, which is
  also Run › Thermal and Results › Thermal: it moves here when one of
  these is picked.

Above the pages, the **workflow strip** (:class:`WorkflowStrip`) says
where the work stands, the model, the run, the solve and the results, each
with its status icon and words, and one button does the next thing needed:
"Run and solve", "Solve", "Solve again (model changed)". Its **Kept
solves** menu shows a solve of an earlier run again (:mod:`gui.thermal_solves`).
"""

from __future__ import annotations

import weakref
from collections.abc import Callable
from dataclasses import dataclass

import shiboken6
from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout,
                               QWidget)

from .badges import STATUS_ICONS
from .data_table import DataTable, Row
from .shared_tab import SharedTab
from .theme import ICON_SIZE, SPACE, icon, set_role
from .widgets import ComboBox, EmptyState, TabWidget, set_off_reason
from .workspace_area import Workspace

OVERVIEW_PAGE = "Overview"
MODEL_PAGE = "Model"
CASES_PAGE = "Cases"
SOLVE_PAGE = "Solve"
RESULTS_PAGE = "Results"
STUDIES_PAGE = "Studies"
#: The page titles in the list's order: the order of the work (TC-07).
PAGES = (OVERVIEW_PAGE, MODEL_PAGE, CASES_PAGE, SOLVE_PAGE, RESULTS_PAGE, STUDIES_PAGE)
#: The thermal editor's tabs (thermal_editor.TAB_TITLES) that make the Cases step; the others are Model's.
CASE_TABS = ("Cases", "Solver")
CASE_TAB_TITLES = {"Cases": "Cases and Monte Carlo", "Solver": "Margins and solver"}
STUDIES_TAB = "Studies"  # thermal_widget.TABS: its own step (TC-11)
SOLVE_KEY = "Solve"  # the Solve node: the page's Solve monitor, not a tab
THERMAL_TAB = "Thermal model"  # spacecraft_editor.THERMAL_TAB, the form's section the Model page shows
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
        intro = QLabel("The thermal model of each spacecraft. Edit thermal model opens it under Model, then go "
                       "down the list: Cases, Solve, Results, Studies.")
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
            self.edit_button.setToolTip(f"Open the thermal model of {self.picked()} under Thermal › Model.")

    def _on_edit(self, *_args) -> None:
        name = self.picked()
        if name is not None:
            self.edit_requested.emit(name)


def _alive(widget) -> bool:
    """A Qt object whose C++ side still exists."""
    return widget is not None and shiboken6.isValid(widget)


class ThermalModelPage(QWidget):
    """Thermal › Model and Cases: the picked spacecraft's thermal model
    editor. ``holder`` is the place, without a tab bar, where the Scenario
    Editor's Thermal model section shows here (:class:`ThermalWorkspace`
    moves it in and out)."""

    spacecraft_picked = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._names: list[str] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        header = QHBoxLayout()
        header.setSpacing(SPACE["sm"])
        self.spacecraft_label = QLabel("Spacecraft")
        header.addWidget(self.spacecraft_label)
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setSizeAdjustPolicy(ComboBox.SizeAdjustPolicy.AdjustToContents)
        self.spacecraft_combo.setToolTip("The spacecraft whose thermal model Model and Cases edit")
        self.spacecraft_label.setBuddy(self.spacecraft_combo)
        self.spacecraft_combo.currentTextChanged.connect(self._on_picked)
        header.addWidget(self.spacecraft_combo)
        header.addStretch(1)
        layout.addLayout(header)
        self.stack = QStackedWidget()
        self.empty_state = EmptyState("No spacecraft", "Add a spacecraft in Scenario › Spacecraft, then give it a "
                                      "thermal model here.", "Add a spacecraft")
        self.empty_state.button.setToolTip("Scenario › Spacecraft: add one there")
        self.stack.addWidget(self.empty_state)
        self.holder = TabWidget()
        self.holder.setObjectName("thermalEditorHolder")
        self.holder.tabBar().hide()  # one page: the list names its tabs
        self.holder.setDocumentMode(True)
        self.stack.addWidget(self.holder)
        layout.addWidget(self.stack, 1)
        self.set_names([])

    def set_names(self, names: list[str]) -> None:
        """The scenario's spacecraft; the one picked stays when it is there
        (renamed: the one at its place)."""
        picked, old = self.picked(), self._names
        if names == old:
            return
        if picked not in names and picked in old and len(names) == len(old):
            picked = names[old.index(picked)]
        self._names = list(names)
        combo = self.spacecraft_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(names)
        if names:
            combo.setCurrentIndex(names.index(picked) if picked in names else 0)
        combo.blockSignals(False)
        set_off_reason(combo, len(names) > 1, "The scenario has one spacecraft." if names else
                       "Off: the scenario has no spacecraft.")
        self.show_editor(bool(names) and self.stack.currentWidget() is self.holder)
        if self.picked() != picked or not old:
            self.spacecraft_picked.emit(self.picked())

    def names(self) -> list[str]:
        return list(self._names)

    def picked(self) -> str:
        return self.spacecraft_combo.currentText()

    def pick(self, name: str) -> None:
        if name in self._names:
            self.spacecraft_combo.setCurrentIndex(self._names.index(name))

    def show_editor(self, shown: bool) -> None:
        """The editor, or the empty state that says there is no spacecraft."""
        self.stack.setCurrentWidget(self.holder if shown and self._names else self.empty_state)

    def _on_picked(self, name: str) -> None:
        self.spacecraft_picked.emit(name)


# -- the workflow strip (TC-08) ---------------------------------------------------------------------------------

@dataclass(frozen=True)
class Step:
    """One step of the work as the strip shows it: ``kind`` is a status
    (badges.KINDS) shown by its icon, ``text`` says it in words."""

    key: str  # "model", "run", "solve", "results"
    title: str
    text: str
    kind: str


@dataclass(frozen=True)
class NextStep:
    """What the strip's button does next: ``key`` is the command."""

    key: str  # "problems", "add_spacecraft", "full_attitude", "edit", "run_and_solve", "solve", "show_solve", ...
    text: str
    tip: str
    enabled: bool = True
    reason: str = ""  # why it is off


def model_step(scenario, name: str, problems: bool = False) -> tuple[Step, NextStep | None]:
    """The Model step for spacecraft ``name`` of ``scenario`` (None: no
    scenario, or with ``problems`` one that does not validate), and the
    next step it needs (None: the model is ready)."""
    if scenario is None:
        if problems:
            return (Step("model", "Model", "The scenario has errors", "critical"),
                    NextStep("problems", "Show problems", "The Problems panel (Ctrl+J): fix them, then solve"))
        return Step("model", "Model", "No scenario open", "off"), NextStep(
            "none", "Open a scenario", "Home: open a template or a file", False, "Off: open a scenario first.")
    spacecraft = next((sc for sc in scenario.spacecraft if sc.name == name), None)
    if spacecraft is None:
        return (Step("model", "Model", "No spacecraft", "off"),
                NextStep("add_spacecraft", "Add a spacecraft", "Scenario › Spacecraft: add one there"))
    if getattr(scenario, "simulation_mode", "") == "orbit_only":
        return (Step("model", "Model", "Needs Full attitude", "caution"),
                NextStep("full_attitude", "Switch to Full attitude", "Orbit only simulates no attitude, which the "
                         "thermal cases are solved on. Undo brings Orbit only back."))
    thermal = getattr(spacecraft, "thermal", None)
    if thermal is None:
        return (Step("model", "Model", "No thermal model", "off"),
                NextStep("edit", "Add a thermal model", f"Thermal › Model: give {name} a thermal model (tick it, or "
                         "Generate from the 3D model)"))
    from ..thermal.cases import cases_of

    nodes, cases = len(thermal.nodes), len(cases_of(thermal))
    meshed = any(getattr(node, "mesh", None) is not None for node in thermal.nodes)
    text = f"{nodes} node{'' if nodes == 1 else 's'}{', meshed' if meshed else ''}, {cases} case{'' if cases == 1 else 's'}"
    return Step("model", "Model", text, "normal"), None


def workflow(scenario, name: str, page: dict | None, findings: int = 0, can_run: bool = True,
             run_reason: str = "", problems: bool = False) -> tuple[list[Step], NextStep]:
    """The strip's steps for spacecraft ``name`` and its next step, from
    the editor's ``scenario`` and the thermal page's state ``page``
    (ThermalWidget.page_state; None: no page). ``findings``: the solve's
    findings; ``can_run``: Run can start now (else ``run_reason`` says
    why)."""
    model, wanted = model_step(scenario, name, problems)
    ours = page is not None and page.get("spacecraft") == name and model.kind == "normal"
    state = page if ours else {"has_run": bool(page and page.get("has_run")), "run": (page or {}).get("run", ""),
                               "solving": False, "can_solve": False, "off_reason": "", "cases": 0, "stale": False,
                               "stale_model_only": False}
    run_name = state.get("run") or "the last run"
    if not state["has_run"]:
        run = Step("run", "Run", "No run yet", "off")
    elif state["off_reason"] or (model.kind == "normal" and not ours):
        run = Step("run", "Run", f"{run_name[:1].upper()}{run_name[1:]} is older than the scenario", "caution")
    else:
        run = Step("run", "Run", run_name[:1].upper() + run_name[1:], "normal")
    cases = state["cases"]
    plural = "" if cases == 1 else "s"
    if state["solving"]:
        solve = Step("solve", "Solve", "Solving...", "standby")
    elif not cases:
        solve = Step("solve", "Solve", "Not solved", "off")
    elif state["stale"]:
        solve = Step("solve", "Solve", f"{cases} case{plural}, the model changed since", "caution")
    else:
        solve = Step("solve", "Solve", f"{cases} case{plural} solved", "normal")
    if not cases:
        results = Step("results", "Results", "None yet", "off")
    elif findings:
        results = Step("results", "Results", f"{findings} finding{'' if findings == 1 else 's'}", "caution")
    else:
        results = Step("results", "Results", "No findings", "normal")
    steps = [model, run, solve, results]
    if wanted is not None:
        return steps, wanted
    if state["solving"]:
        return steps, NextStep("show_solve", "Show the solve", "Thermal › Solve: the solve going")
    if not state["has_run"] or run.kind == "caution" or (state["stale"] and not state["stale_model_only"]):
        text = "Run and solve" if not state["has_run"] else "Run again and solve"
        tip = ("Run the scenario (the top bar's Run), then solve its thermal cases on that run: the cases are "
               "solved on the run's orbit and attitude")
        return steps, NextStep("run_and_solve", text, tip, can_run, run_reason)
    if not cases:
        return steps, NextStep("solve", "Solve", f"Solve the thermal cases of {name} on {run_name}",
                               state["can_solve"], "Off: Solve is off on the thermal page; its tooltip says why.")
    if state["stale"]:
        return steps, NextStep("solve", "Solve again (model changed)", "The thermal model was edited after this "
                               "solve: solve it again on the same run", state["can_solve"],
                               "Off: Solve is off on the thermal page; its tooltip says why.")
    return steps, NextStep("results", "Show results", "Thermal › Results: the temperatures, the summary, the 3D model")


class WorkflowStrip(QWidget):
    """Where the thermal work stands (TC-08): Model › Run › Solve ›
    Results, each a button with its status icon and words that opens its
    step, then the next step's button and the kept solves."""

    step_clicked = Signal(str)  # a Step's key
    action_requested = Signal(str)  # a NextStep's key
    restore_requested = Signal(object)  # a kept solve (thermal_solves.SolveSnapshot)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("thermalWorkflowStrip")
        self.setAccessibleName("Thermal workflow")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACE["xs"])
        self.step_buttons: dict[str, QPushButton] = {}
        self._kinds: dict[str, str] = {}
        for number, key in enumerate(("model", "run", "solve", "results")):
            if number:
                arrow = QLabel()
                size = ICON_SIZE["ui"]
                arrow.setPixmap(icon("chevron-right", "text.secondary").pixmap(size, size))
                arrow.setAccessibleName("then")
                row.addWidget(arrow)
            button = set_role(QPushButton(), variant="ghost")
            button.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
            button.clicked.connect(lambda _checked=False, k=key: self.step_clicked.emit(k))
            row.addWidget(button)
            self.step_buttons[key] = button
        row.addStretch(1)
        self.kept_button = QPushButton("Kept solves")
        self.kept_button.setToolTip("The solves of this session, one per run and spacecraft: show one again "
                                    "without solving (they are not saved)")
        self.kept_menu = QMenu(self.kept_button)
        self.kept_menu.setToolTipsVisible(True)
        self.kept_button.setMenu(self.kept_menu)
        self.kept_button.hide()
        row.addWidget(self.kept_button)
        self.next_button = QPushButton()  # secondary: the top bar's Run is the one accent (UI-03)
        self.next_button.clicked.connect(self._on_next)
        row.addWidget(self.next_button)
        self.next_step: NextStep | None = None
        self.steps: list[Step] = []

    def set_state(self, steps: list[Step], next_step: NextStep, kept: list | None = None, shown=None) -> None:
        """Show ``steps`` and ``next_step``; ``kept``: the kept solves
        (newest first), ``shown`` the one the thermal page shows."""
        self.steps, self.next_step = list(steps), next_step
        for step in steps:
            button = self.step_buttons[step.key]
            button.setText(f"{step.title}: {step.text}")
            button.setIcon(icon(STATUS_ICONS[step.kind], f"status.{step.kind}"))
            button.setToolTip(f"{step.title}: {step.text}. Click to open Thermal › {_STEP_PAGES[step.key]}.")
            button.setAccessibleName(f"{step.title}: {step.text}")
            self._kinds[step.key] = step.kind
        self.next_button.setText(next_step.text)
        self.next_button.setProperty("sms_own_tip", next_step.tip)
        set_off_reason(self.next_button, next_step.enabled, next_step.reason)
        self.next_button.setVisible(next_step.key != "none")
        self.kept_menu.clear()
        for snapshot in kept or []:
            action = self.kept_menu.addAction(snapshot.label())
            if snapshot is shown:
                action.setEnabled(False)
                action.setToolTip("Shown now")
            else:
                action.setToolTip("Show this solve again on the thermal page, with its run")
                action.triggered.connect(lambda _checked=False, s=snapshot: self.restore_requested.emit(s))
        self.kept_button.setText(f"Kept solves ({len(kept or [])})")
        self.kept_button.setVisible(bool(kept))

    def kind(self, key: str) -> str:
        """The status shown for step ``key``."""
        return self._kinds.get(key, "")

    def _on_next(self) -> None:
        if self.next_step is not None and self.next_step.enabled:
            self.action_requested.emit(self.next_step.key)


_STEP_PAGES = {"model": MODEL_PAGE, "run": SOLVE_PAGE, "solve": SOLVE_PAGE, "results": RESULTS_PAGE}


class ThermalWorkspace(Workspace):
    """The Thermal area's pages (see the module's docstring).
    ``analysis_holder`` is the place of the shared thermal page here (a tab
    widget without a tab bar, for :class:`.shared_tab.SharedTab`);
    :meth:`attach_analysis` adds its nodes once the shared page is set up.
    :meth:`set_form_provider` gives the Scenario Editor's spacecraft forms,
    whose Thermal model section Model and Cases show."""

    analysis_requested = Signal()  # a node of the thermal page was picked: the page comes here
    solve_shown = Signal()  # Solve was picked: the page shows its solve
    results_shown = Signal()  # a Results or Studies node was picked: the page shows its results
    spacecraft_picked = Signal(str)  # Model's spacecraft
    add_spacecraft_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Thermal", parent)
        self.analysis_holder = TabWidget()
        self.analysis_holder.setObjectName("thermalAnalysisHolder")
        self.analysis_holder.tabBar().hide()  # one page: the list names it
        self.analysis_holder.setDocumentMode(True)
        self.analysis_item = self.solve_item = self.studies_item = None  # attach_analysis
        self.models_page = ThermalModelsPage()
        self.models_item = self.add_page(OVERVIEW_PAGE, self.models_page)
        self.model_page = ThermalModelPage()
        self.model_item = self.add_tabs_page(MODEL_PAGE, self.model_page, None,
                                             keys=["Nodes", "Faces", "Couplings", "Heat loads"])
        self.cases_item = self.add_tabs_page(CASES_PAGE, self.model_page, None, keys=list(CASE_TABS),
                                             titles=CASE_TAB_TITLES)
        # The strip sits above the pages, beside the list.
        self.strip = WorkflowStrip()
        right = QWidget()
        column = QVBoxLayout(right)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        column.addWidget(self.strip)
        column.addWidget(self.stack, 1)  # out of the splitter, into the column: the splitter drops it
        self.splitter.insertWidget(1, right)
        self.splitter.setStretchFactor(1, 1)
        self.strip.step_clicked.connect(self.show_step)
        self._form_provider: Callable[[str], object] | None = None
        self._editor_share: SharedTab | None = None
        self._bound_form = None
        self._bind_token = 0  # counts the bindings: a form deleted after its binding ended is not ours
        self._scenario = None
        self._problems = False
        self.models_page.edit_requested.connect(self.show_model)
        self.model_page.spacecraft_picked.connect(self._on_spacecraft_picked)
        self.model_page.empty_state.button.clicked.connect(self.add_spacecraft_requested)

    # -- building ------------------------------------------------------------------------------------------------

    def attach_analysis(self, tabs) -> None:
        """The thermal page's nodes: Solve, Results (its tabs but Studies)
        and Studies, its tabs ``tabs``."""
        keys = [tabs.tabText(i).replace("&", "") for i in range(tabs.count())]
        self.analysis_item = self.add_tabs_page(RESULTS_PAGE, self.analysis_holder, tabs,
                                                keys=[key for key in keys if key != STUDIES_TAB])
        index = self.tree.indexOfTopLevelItem(self.analysis_item)
        self.solve_item = self.add_tab_node(SOLVE_PAGE, self.analysis_holder, SOLVE_KEY, index)
        if STUDIES_TAB in keys:
            self.studies_item = self.add_tab_node(STUDIES_PAGE, self.analysis_holder, STUDIES_TAB)

    def set_form_provider(self, provider: Callable[[str], object] | None) -> None:
        """``provider(name)``: spacecraft ``name``'s live form, built through
        its Thermal model section (ScenarioEditorWidget.thermal_form)."""
        self._form_provider = provider

    def set_scenario(self, scenario, problems: bool = False) -> None:
        """The scenario in the editor (None: none open, or with ``problems``
        one that does not validate: the editor stays as it is)."""
        self._scenario, self._problems = scenario, problems
        self.models_page.set_scenario(scenario)
        if scenario is not None or not problems:
            self.model_page.set_names([sc.name for sc in scenario.spacecraft] if scenario is not None else [])

    def scenario(self):
        return self._scenario

    def problems(self) -> bool:
        return self._problems

    def picked_spacecraft(self) -> str:
        """The spacecraft Model and the strip are about."""
        return self.model_page.picked()

    # -- showing -------------------------------------------------------------------------------------------------

    def show_model(self, name: str = "", tab: str = "") -> None:
        """Model for spacecraft ``name`` (the one picked when empty), at the
        editor's tab ``tab`` (its first when empty)."""
        if name:
            self.model_page.pick(name)
        node = self.node_of(self.model_page, tab) if tab else None
        self.tree.setCurrentItem(node or self.model_item)
        self._bind_editor()

    def show_step(self, key: str) -> None:
        """The page of a step of the strip."""
        item = {"model": self.model_item, "run": self.solve_item, "solve": self.solve_item,
                "results": self.analysis_item}.get(key)
        if item is not None:
            self.tree.setCurrentItem(item)

    def set_workflow(self, steps: list[Step], next_step: NextStep, kept=None, shown=None) -> None:
        self.strip.set_state(steps, next_step, kept, shown)

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        if self.current_page() is self.model_page:  # back in the area: the editor comes back (a new form, maybe)
            QTimer.singleShot(0, self, self._bind_editor)

    def _on_page_shown(self, page: QWidget) -> None:
        if page is self.analysis_holder:
            self.analysis_requested.emit()  # the page moves here first, so its nodes show its tabs
        elif page is getattr(self, "model_page", None):  # None while the list is built
            self._bind_editor()
        super()._on_page_shown(page)

    def _on_section_shown(self, page: QWidget, key: str) -> None:
        if page is self.analysis_holder and not self._following:
            if key == SOLVE_KEY:
                self.solve_shown.emit()
                return
            self.results_shown.emit()
        super()._on_section_shown(page, key)

    def _on_spacecraft_picked(self, name: str) -> None:
        if self.current_page() is self.model_page and self.isVisible():
            self._bind_editor()
        elif self._bound_form is not None:
            self.release_editor(forget=True)
        self.spacecraft_picked.emit(name)

    # -- the editor, borrowed from the Scenario Editor (TC-07) ---------------------------------------------------

    def editor_form(self):
        """The spacecraft form whose Thermal model section Model shows, or None."""
        return self._bound_form if self._editor_share is not None else None

    def _bind_editor(self) -> None:
        """Show the picked spacecraft's Thermal model section here."""
        name = self.model_page.picked()
        form = self._form_provider(name) if self._form_provider is not None and name else None
        holder = self.model_page.holder
        if form is not None and form is self._bound_form and self._editor_share is not None:
            self._editor_share.move_to(holder)
            self.model_page.show_editor(True)
            self.refresh_tab_bars()
            return
        self.release_editor(forget=True)
        tabs = getattr(form, "tabs", None)
        index = next((i for i in range(tabs.count()) if tabs.tabText(i) == THERMAL_TAB), -1) if tabs else -1
        if index < 0:
            self.model_page.show_editor(False)
            return
        share = SharedTab(tabs.widget(index), THERMAL_TAB, [(tabs, index), (holder, 0)], parent=self)
        share.moved.connect(self.refresh_tab_bars)
        self._bind_token += 1
        token, me = self._bind_token, weakref.ref(self)
        form.destroyed.connect(lambda *_args: _alive(me()) and me()._form_gone(token))
        self._bound_form, self._editor_share = form, share
        share.move_to(holder)
        self.model_page.show_editor(True)
        group_tabs = getattr(getattr(form, "thermal_group", None), "tabs", None)
        if group_tabs is not None:
            for i in range(group_tabs.count()):  # a tab the editor gained (the mesh workbench): a node of Model
                key = group_tabs.tabText(i).replace("&", "")
                if self.node_of(self.model_page, key) is None:
                    self.add_tab_section(self.model_item, self.model_page, key)
        self.set_tabs(self.model_page, group_tabs)
        item = self.tree.currentItem()
        key = self.section_key(item) if item is not None else None
        if key and self.page_of(item) is self.model_page:
            super()._on_section_shown(self.model_page, key)  # the node picked shows its tab of this editor

    def release_editor(self, forget: bool = False) -> None:
        """The Thermal model section back in its spacecraft form (another
        area is shown: the Scenario Editor and the Problems panel find it
        there). ``forget``: and end the binding."""
        share, form = self._editor_share, self._bound_form
        if share is None:
            return
        if form is not None and shiboken6.isValid(form):
            share.move_to(form.tabs)
        if forget:
            share.forget()
            share.deleteLater()
            self._editor_share = self._bound_form = None
            self._bind_token += 1
            self.set_tabs(self.model_page, None)
        self.refresh_tab_bars()

    def _form_gone(self, token: int) -> None:
        """The bound form is being deleted (built again after an edit made
        outside it, Undo): the section here was its own and goes too; the
        new form's comes when Model shows."""
        if token != self._bind_token or not _alive(self.model_page):
            return  # not ours, or the window is being deleted
        share, holder = self._editor_share, self.model_page.holder
        self._editor_share = self._bound_form = None
        self._bind_token += 1
        if _alive(share):
            page = share.widget
            share.forget(only=holder)
            if shiboken6.isValid(page) and holder.indexOf(page) >= 0:
                holder.removeTab(holder.indexOf(page))
                page.deleteLater()
            share.deleteLater()
        self.set_tabs(self.model_page, None)
        if self.current_page() is self.model_page and self.isVisible():
            QTimer.singleShot(0, self, self._bind_editor)
