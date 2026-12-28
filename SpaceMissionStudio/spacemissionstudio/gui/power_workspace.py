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
"""The Power area (workspaces review 2026-12, slice P-1): a spacecraft's
power work in one place, its list in the order of the work. It is made of
the workspace kit's pieces (:mod:`gui.workspace_kit`).

* **Overview**: each spacecraft's power at a glance, a row each: what
  describes its power ("Simulated", "Budget only", "No power model"), the
  body-fixed panel, the flexible arrays and their drive, the battery, the
  simulated bus load, the power budget's duty-cycle average, and from the
  last run the lowest battery charge and the time in eclipse. **Open power
  budget** opens the picked spacecraft's budget here; **Edit power system**
  opens its Power system page here (it opened the Scenario area until
  slice P-2).
* **Power modes**: the power side of the picked spacecraft's equipment
  list, read only: each powered item's power modes and the system modes
  that use each one. The list is edited on Spacecraft model › Equipment
  list (**Edit equipment list**), so there is one editor (decision PWR-2).
  Under it, whether the run draws the constant bus load or the system
  modes' loads, and the hold powers (:mod:`.run_load_panel`, B-33).
* **Power budget**: the power budget per system mode
  (:class:`.budgets_area.PowerPage`). It was the Budgets area's Power page,
  shared with that area until slice X-1 folded the Budgets area in
  (decisions PWR-1, X1-1).

* **Power system** (slice P-2): the spacecraft form's Power section,
  borrowed (:class:`.workspace_kit.SectionBorrower`), so an edit there is
  an edit of the scenario.
* **Energy balance** (slice P-3, WK-03): the last run's power orbit by
  orbit against the power budget per system mode, the differences said
  (:mod:`analyses.energy_balance`).
* **Results** (slice P-4): the run's power plots (the Results Plots view,
  moved in), its eclipses, and the array shading table.

The workspace's spacecraft picker, in its header, is the one every page
but the Overview shows; the Overview's table follows it and moves it.

Nothing here computes anything new: the figures are the scenario's own
fields, ``analyses.power_budget`` (the budget page's) and the recorded
series of the last run. The pages fill only while the area shows (the
Budgets area's rule, decision B-23).
"""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..engine import power_modes
from ..schema.arms import all_segments
from ..schema.budgets import powered
from .budgets_area import PLACEHOLDER_TEXT, UNKNOWN_TEXT, PowerPage
from .data_table import DataTable, Row
from .feedback import show_toast
from .run_load_panel import RunLoadPanel
from .theme import PAGE_TREE_WIDTH, SPACE, icon, set_role
from .value_sheet import NoteList
from .widgets import EmptyState, set_off_reason
from .workspace_area import Workspace
from .workspace_kit import (
    NEEDS_FULL_ATTITUDE,
    BorrowedSectionPage,
    OverviewPage,
    SectionBorrower,
    SpacecraftPicker,
    SubjectResultsPage,
    orbit_only,
)

AREA_ID = "power"
OVERVIEW_PAGE = "Overview"
SYSTEM_PAGE = "Power system"
SYSTEM_SECTION = "Power"  # the spacecraft form's section (W0-1) that Power system borrows
MODES_PAGE = "Power modes"
BUDGET_PAGE = "Power budget"
BALANCE_PAGE = "Energy balance"
RESULTS_PAGE = "Results"
#: The page titles in the list's order: the order of the work.
PAGES = (OVERVIEW_PAGE, SYSTEM_PAGE, MODES_PAGE, BUDGET_PAGE, BALANCE_PAGE, RESULTS_PAGE)
RESULT_GROUPS = ("Power",)
RESULT_KINDS = ("eclipse",)
SHADING_TAB = "Array shading"
ORBIT_HEADERS = ("Orbit", "Start", "Generation [W]", "Load [W]", "Net [W]", "Energy [W*h]", "Lowest charge [%]")
MODE_HEADERS = ("System mode", "Duty cycle", "Budget need [W]", "Generation [W]", "Balance [W]")
RUN_MODE_HEADERS = ("Time in run [%]", "Bus energy [W·h]")  # after them, when the run follows the budget

# The states of a spacecraft's power, as the Overview says them.
SIMULATED = "Simulated"
BUDGET_ONLY = "Budget only"
NO_POWER = "No power model"
NEEDS_ATTITUDE = NEEDS_FULL_ATTITUDE

OVERVIEW_HEADERS = ("Spacecraft", "State", "Panel area [m²]", "Flexible arrays", "Battery [W*h]", "Bus load [W]",
                    "Budget average [W]", "Lowest charge [%]", "Eclipse [%]")
_OVERVIEW_NUMERIC = (2, 4, 5, 6, 7, 8)
_RUN_COLUMNS = (7, 8)  # the columns read from the last run
MODES_HEADERS = ("Item", "Subsystem", "Bus", "Power mode", "Average [W]", "Peak [W]", "Duty cycle [-]",
                 "In system modes")
_MODES_NUMERIC = (4, 5, 6)


# -- the figures ----------------------------------------------------------------------------------------------------

def _number(value: float | None, decimals: int) -> str:
    return "" if value is None or not math.isfinite(value) else f"{value:.{decimals}f}"


def _sourced(value) -> str:
    """A budgets value (``schema.budgets.SourcedValue``): its number, or
    "TBD" for a placeholder."""
    if value is None:
        return ""
    known = value.known
    return PLACEHOLDER_TEXT if known is None else f"{known:.2f}"


def power_state(scenario, spacecraft) -> tuple[str, str]:
    """What describes ``spacecraft``'s power, and why, for its tooltip."""
    budgeted = spacecraft.budgets is not None and any(powered(item) for item in spacecraft.budgets.equipment)
    if spacecraft.power is not None:
        return SIMULATED, "The run simulates its solar panels, bus load and battery (Scenario › Spacecraft)."
    if budgeted:
        return BUDGET_ONLY, ("Its equipment list has power modes, so it has a power budget, but the run simulates "
                             "no power for it. Edit power system gives it a power system.")
    if orbit_only(scenario):
        return NEEDS_ATTITUDE, ("Orbit only simulates no attitude, which the solar panels' power follows. Switch the "
                                "scenario to Full attitude to simulate power.")
    return NO_POWER, "No power system and no equipment list with power modes. Edit power system adds one."


def arrays_text(spacecraft) -> tuple[str, str]:
    """The flexible solar arrays that make power ("2, Sun-tracking") and
    the arm and boom segments with solar cells, and their names for the
    tooltip; "" for none."""
    arrays = [array for array in spacecraft.solar_arrays if array.generates_power]
    folding = [segment for segment in all_segments(spacecraft) if segment.cell_area_m2 > 0.0]
    if not arrays and not folding:
        return "", ""
    drives = {"sun_tracking": "Sun-tracking", "sun_tracking_two_axis": "two-axis Sun-tracking", "fixed": "fixed"}
    kinds = sorted({drives.get(array.drive, array.drive) for array in arrays})
    names = ", ".join([f"{array.name} ({drives.get(array.drive, array.drive)}, "
                       f"{array.span_m * array.width_m:.2f} m²)" for array in arrays]
                      + [f"{segment.name} (moving segment, {segment.cell_area_m2:.2f} m²)" for segment in folding])
    found = [f"{len(arrays)}, {' and '.join(kinds)}"] if arrays else []
    if folding:
        found.append(f"{len(folding)} on moving segments")
    return "; ".join(found), names


def budget_average_w(spacecraft) -> tuple[str, str]:
    """The power budget's duty-cycle average source power with margins
    [W] (Power budget's bold row), and a tooltip; "" without a budget,
    "unknown" when a value it needs is missing."""
    section = spacecraft.budgets
    if section is None or not any(powered(item) for item in section.equipment):
        return "", ""
    from ..analyses.power_budget import power_budget

    try:
        average = power_budget(spacecraft).duty_cycle_average()
    except (ValueError, ArithmeticError, KeyError):  # a section the editor holds mid-edit: no figure, no crash
        return UNKNOWN_TEXT, "The budget cannot be computed from the section as it is."
    if average is None:
        return "", ("No duty-cycle average: the system modes' duty cycles do not add up to 1. Power budget shows "
                    "each mode.")
    value = average.source_margined_w
    if value is None:
        return UNKNOWN_TEXT, "A value the budget needs is missing or TBD: Power budget says which."
    return f"{value:.2f}", "The duty-cycle average source power with margins (Power budget)"


def lowest_charge_percent(result, spacecraft: str, capacity_wh: float | None) -> float | None:
    """The lowest battery charge of ``spacecraft`` in ``result``, as a
    percentage of ``capacity_wh``; None when the run recorded none."""
    series = result.series.get(f"{spacecraft}.battery_charge") if result is not None else None
    if series is None or not series.data.shape[0] or not capacity_wh:
        return None
    values = series.data[:, 0]
    values = values[np.isfinite(values)]
    return float(values.min()) / capacity_wh * 100.0 if values.size else None  # [%]


def eclipse_percent(result, spacecraft: str) -> float | None:
    """The share of ``spacecraft``'s run time in eclipse [%]: the samples
    whose illumination factor is below 1, each counting from midway after
    the sample before to midway before the next (the eclipses' own rule,
    ``engine.events``); None when the run recorded no illumination."""
    series = result.series.get(f"{spacecraft}.eclipse.illumination_factor") if result is not None else None
    if series is None or series.time_s.size < 2:
        return None
    time_s = np.asarray(series.time_s, dtype=float)  # [s]
    values = series.data[:, 0]
    middles = (time_s[1:] + time_s[:-1]) / 2.0  # [s]
    weights = np.diff(np.concatenate(([time_s[0]], middles, [time_s[-1]])))  # [s] each sample's share
    finite = np.isfinite(values)
    total = float(weights[finite].sum())
    if total <= 0.0:
        return None
    return float(weights[finite & (values < 1.0)].sum()) / total * 100.0  # [%]


def overview_rows(scenario, run=None) -> list[Row]:
    """A row per spacecraft of ``scenario``; ``run``: (the scenario as run,
    its result, its label "Run 3") or None, for the last two columns."""
    rows = []
    run_scenario, result, label = run if run is not None else (None, None, "")
    for spacecraft in scenario.spacecraft if scenario is not None else []:
        state, why = power_state(scenario, spacecraft)
        power = spacecraft.power
        arrays, array_names = arrays_text(spacecraft)
        budget, budget_tip = budget_average_w(spacecraft)
        ran = next((sc for sc in run_scenario.spacecraft if sc.name == spacecraft.name), None) \
            if run_scenario is not None else None
        capacity = ran.power.battery_capacity_wh if ran is not None and ran.power is not None else None
        lowest = lowest_charge_percent(result, spacecraft.name, capacity) if ran is not None else None
        eclipse = eclipse_percent(result, spacecraft.name) if ran is not None else None
        tooltips = {1: why}
        if array_names:
            tooltips[3] = array_names
        if budget_tip:
            tooltips[6] = budget_tip
        if power is not None:
            tooltips[2] = f"Body-fixed panel, efficiency {power.panel_efficiency:g}"
            tooltips[4] = f"Capacity; charged to {power.battery_initial_soc * 100:.0f} % at the start"
            tooltips[5] = ("The constant housekeeping load the run simulates" if not power_modes.follows_budget(spacecraft)
                           else f"The load of system mode {spacecraft.budgets.run.initial_mode} the run starts with")
        if label:
            tooltips[7] = f"{label}: the battery's lowest stored energy, of its capacity"
            tooltips[8] = f"{label}: the share of the run's time in the Earth's (or a body's) shadow"
        rows.append(Row([spacecraft.name, state,
                         _number(power.panel_area_m2, 2) if power is not None else "",
                         arrays,
                         _number(power.battery_capacity_wh, 1) if power is not None else "",
                         bus_load_text(spacecraft),
                         budget, _number(lowest, 1), _number(eclipse, 1)],
                        tooltips=tooltips, muted=frozenset({1} if state != SIMULATED else ())))
    return rows


def bus_load_text(spacecraft) -> str:
    """The bus load the run starts with [W]; the unknown mark for a system
    mode whose load is unknown, "" without a power system."""
    if spacecraft.power is None:
        return ""
    try:
        return _number(power_modes.constant_load_w(spacecraft), 2)
    except (power_modes.PowerModeError, KeyError):  # an unknown load; a half-edited section
        return UNKNOWN_TEXT


def modes_rows(spacecraft) -> list[Row]:
    """A row per power mode of each powered item of ``spacecraft``'s
    equipment list, with the system modes that put the item in it."""
    section = spacecraft.budgets if spacecraft is not None else None
    rows = []
    for item in section.equipment if section is not None else []:
        for mode in item.power_modes:
            used = [system.name for system in section.modes if system.units.get(item.name) == mode.name]
            peak = mode.peak_w
            rows.append(Row([item.name, item.subsystem, item.bus, mode.name, _sourced(mode.average_w),
                             _sourced(peak) if peak is not None else _sourced(mode.average_w),
                             f"{mode.duty_cycle:g}", ", ".join(used)],
                            tooltips={5: "No peak given: the average"} if peak is None else {},
                            muted=frozenset({5}) if peak is None else frozenset()))
    return rows


# -- the pages ------------------------------------------------------------------------------------------------------

class PowerOverviewPage(OverviewPage):
    """Each spacecraft's power at a glance (the kit's Overview page)."""

    edit_requested = Signal(str)  # Edit power system: the spacecraft's Power system page

    def __init__(self, parent: QWidget | None = None) -> None:
        self._run = None
        super().__init__("Each spacecraft's power: what the run simulates and what its power budget says. The last "
                         "two columns are from the last run. Open power budget shows the picked spacecraft's budget "
                         "here; then Power modes lists its equipment's power modes.", "Open power budget",
                         OVERVIEW_HEADERS, lambda scenario: overview_rows(scenario, self._run), _OVERVIEW_NUMERIC,
                         open_tip=lambda name: f"Show the power budget of {name} under Power › Power budget.",
                         parent=parent)
        self.edit_button = QPushButton("Edit power system")
        self.edit_button.clicked.connect(self._on_edit)
        self.commands.insertWidget(1, self.edit_button)
        self.table.row_chosen.connect(self._refresh_edit)
        self._refresh_edit()

    def set_run(self, run) -> None:
        """``run``: (the scenario as run, its result, its label) or None."""
        self._run = run

    def set_scenario(self, scenario) -> None:
        super().set_scenario(scenario)
        self._refresh_edit()

    def _refresh_edit(self, *_args) -> None:
        if not hasattr(self, "edit_button"):
            return  # the base class fills the table before the button exists
        name = self.picked()
        set_off_reason(self.edit_button, name is not None,
                       "Off: pick a spacecraft in the table." if self.names() else "Off: the scenario has no spacecraft.")
        if name is not None:
            self.edit_button.setToolTip(f"Open the power fields of {name} in Scenario › Spacecraft › {name}.")

    def _on_edit(self) -> None:
        name = self.picked()
        if name is not None:
            self.edit_requested.emit(name)


class PowerModesPage(QWidget):
    """The power side of the picked spacecraft's equipment list, read only
    (decision PWR-2): a row per power mode of each powered item.
    **Edit equipment list** asks for Spacecraft model › Equipment list.
    Below it, what the run draws for the bus (:class:`.RunLoadPanel`);
    :attr:`budgets_edited` carries (spacecraft, section) after an edit
    there."""

    equipment_requested = Signal(str)  # the spacecraft whose equipment list to edit
    budgets_edited = Signal(str, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._name = ""
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        top = QHBoxLayout()
        top.setSpacing(SPACE["sm"])
        self.title_label = set_role(QLabel("Power modes"), role="section-title")
        top.addWidget(self.title_label)
        top.addStretch(1)
        self.edit_button = QPushButton("Edit equipment list")
        self.edit_button.clicked.connect(lambda: self.equipment_requested.emit(self._name))
        top.addWidget(self.edit_button)
        layout.addLayout(top)
        self.intro_label = set_role(QLabel("Each powered item's power modes, and the system modes that put it in "
                                           "each. The power budget adds them up per system mode."), tone="secondary")
        self.intro_label.setWordWrap(True)
        layout.addWidget(self.intro_label)
        self.stack = QStackedWidget()
        self.empty_state = EmptyState("No spacecraft")
        self.empty_state.button.clicked.connect(lambda: self.equipment_requested.emit(self._name))
        self.stack.addWidget(self.empty_state)
        self.table = DataTable("No item of the equipment list has a power mode.")
        self.table.view.setAccessibleName("Power modes of the equipment")
        self.stack.addWidget(self.table)
        layout.addWidget(self.stack, 1)
        self.note_label = set_role(QLabel(), role="caption")
        self.note_label.setWordWrap(True)
        layout.addWidget(self.note_label)
        self.run_panel = RunLoadPanel()
        self.run_panel.edited.connect(lambda section: self.budgets_edited.emit(self._name, section))
        layout.addWidget(self.run_panel)
        self.set_spacecraft(None)

    def set_spacecraft(self, spacecraft, scenario=None) -> None:
        """Show ``spacecraft``'s power modes (None: no spacecraft);
        ``scenario``: which attitude modes its run holds."""
        self.run_panel.set_spacecraft(spacecraft, scenario)
        self._name = spacecraft.name if spacecraft is not None else ""
        section = spacecraft.budgets if spacecraft is not None else None
        self.title_label.setText(f"Power modes of {self._name}" if self._name else "Power modes")
        set_off_reason(self.edit_button, bool(self._name), "Off: the scenario has no spacecraft.")
        if spacecraft is None:
            self.empty_state.set_text("No spacecraft", "The scenario has no spacecraft. Add one in Scenario › "
                                                       "Spacecraft.")
            self.stack.setCurrentWidget(self.empty_state)
            self.note_label.setText("")
            return
        if section is None:
            self.empty_state.set_text("No equipment list", f"{self._name} has no budgets section, so no item has a "
                                      "power mode. Add one on Spacecraft model › Equipment list.",
                                      "Edit equipment list")
            self.stack.setCurrentWidget(self.empty_state)
            self.note_label.setText("")
            return
        self.table.set_table(MODES_HEADERS, modes_rows(spacecraft), numeric=_MODES_NUMERIC, stretch=len(MODES_HEADERS) - 1)
        self.stack.setCurrentWidget(self.table)
        unpowered = [item.name for item in section.equipment if not powered(item)]
        self.note_label.setText(
            f"{len(unpowered)} item{'' if len(unpowered) == 1 else 's'} with no power mode, in the mass budget only: "
            f"{', '.join(unpowered)}." if unpowered else "")

    def spacecraft_name(self) -> str:
        return self._name


def _start_text(seconds: float) -> str:
    hours = seconds / 3600.0
    return f"{hours:.2f} h" if hours < 48.0 else f"{hours / 24.0:.2f} days"


def orbit_rows(balance) -> list[Row]:
    """A row per orbit of an ``analyses.energy_balance.EnergyBalance``, then
    the mean over them; a negative net or energy is marked."""
    rows = []
    whole = balance.whole_run()
    entries = list(balance.orbits) + ([whole] if whole is not None and len(balance.orbits) > 1 else [])
    for number, orbit in enumerate(entries):
        label = (f"{orbit.number}" if orbit.number else "The run") if number < len(balance.orbits) else "Mean"
        cells = [label, _start_text(orbit.start_s), f"{orbit.generation_w:.2f}", f"{orbit.load_w:.2f}",
                 f"{orbit.net_w:.2f}", f"{orbit.energy_wh:.2f}", _number(orbit.lowest_charge_percent, 1)]
        marks = {}
        if orbit.net_w < 0.0:
            marks = {4: ("triangle-alert", "status.caution", "status.caution.text"),
                     5: ("triangle-alert", "status.caution", "status.caution.text")}
        rows.append(Row(cells, marks=marks))
    return rows


def mode_rows(balance) -> list[Row]:
    """A row per system mode of the budget: its need against the generation;
    when the run follows the budget, also its share of the run and the
    energy the bus took in it (:data:`RUN_MODE_HEADERS`)."""
    rows = []
    flown = {mode.mode: mode for mode in balance.run_modes}
    for mode in balance.modes:
        marks = {4: ("octagon-alert", "status.critical", "status.critical.text")} \
            if mode.balance_w is not None and mode.balance_w < 0.0 else {}
        rows.append(Row([mode.mode, "" if mode.duty_cycle is None else f"{mode.duty_cycle:g}",
                         PLACEHOLDER_TEXT if mode.budget_w is None else f"{mode.budget_w:.2f}",
                         "" if mode.generation_w is None else f"{mode.generation_w:.2f}",
                         "" if mode.balance_w is None else f"{mode.balance_w:+.2f}",
                         *(() if not flown else (f"{flown[mode.mode].share * 100.0:.1f}",
                                                 f"{flown[mode.mode].energy_wh:.2f}"))],
                        tooltips={2: "A value the budget needs is TBD: Power budget says which."}
                        if mode.budget_w is None else {}, marks=marks))
    return rows


class EnergyBalancePage(QWidget):
    """Power › Energy balance (P-3, WK-03): the last run's power of the
    picked spacecraft, orbit by orbit, against its power budget per system
    mode, and what does not agree. Filled by :meth:`show_balance`."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        intro = QLabel("The simulated power of the last run against the power budget of the equipment list. "
                       "Nothing is computed again: the run's recorded net power, the power system's load and the "
                       "budget.")
        intro.setWordWrap(True)
        set_role(intro, tone="secondary")
        layout.addWidget(intro)
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)
        self.findings = NoteList("finding", empty="The run and the budget agree.")
        layout.addWidget(self.findings)
        self.orbit_table = DataTable("Run the scenario with a power system to see its orbits here.")
        layout.addWidget(self.orbit_table, 2)
        self.mode_table = DataTable("The equipment list has no system modes: add them on Spacecraft model › "
                                    "Equipment list to compare.")
        layout.addWidget(self.mode_table, 1)
        self.notes = NoteList("note")
        layout.addWidget(self.notes)
        self.balance = None
        self.show_balance(None, "")

    def show_balance(self, balance, label: str) -> None:
        """``balance`` (``EnergyBalance``) of the run named ``label``; None: no spacecraft."""
        self.balance = balance
        if balance is None:
            self.summary_label.setText("No spacecraft.")
            self.findings.set_notes([])
            self.orbit_table.set_table(ORBIT_HEADERS, [])
            self.mode_table.set_table(MODE_HEADERS, [])
            self.notes.set_notes([])
            return
        whole = balance.whole_run()
        if whole is not None:
            self.summary_label.setText(f"{label or 'The last run'}: {whole.generation_w:.2f} W generated and "
                                       f"{whole.load_w:.2f} W loaded on average, {whole.net_w:+.2f} W into the "
                                       "battery.")
        elif label:
            self.summary_label.setText(f"{label} has no simulated power for {balance.spacecraft}.")
        else:
            self.summary_label.setText("No run yet: run the scenario to compare it with the budget.")
        self.findings.set_notes(balance.findings)
        self.orbit_table.set_table(ORBIT_HEADERS, orbit_rows(balance), numeric=range(2, 7))
        headers = MODE_HEADERS + (RUN_MODE_HEADERS if balance.run_modes else ())
        self.mode_table.set_table(headers, mode_rows(balance), numeric=range(1, len(headers)))
        self.notes.set_notes(balance.notes)


class PowerWorkspace(Workspace):
    """The Power area's pages (:data:`PAGES`), with the spacecraft picker of
    the header. Power budget is the area's own Power page (it was the
    Budgets area's, slice X-1); the window gives :attr:`borrower` its forms and the
    Results page its plots and events (``main_window_power``)."""

    equipment_requested = Signal(str)  # Edit equipment list for a spacecraft
    add_spacecraft_requested = Signal()  # Power system's empty state
    calculation_requested = Signal(object)  # Power budget's "How was this computed?"
    budgets_edited = Signal(str, object)  # (spacecraft, section): Power modes' bus load in the run

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Power", parent)
        self._scenario = None  # validated, or None
        self._draft = None  # as edited, valid or not
        self._run = None
        self._stale = True  # a scenario came while the area was not shown: shown, it fills
        self.picker = SpacecraftPicker("The spacecraft whose power the pages show")
        self.add_header(self.picker)
        # Every page before the first add_page: it shows its page, and the borrower hears of it.
        self.overview_page = PowerOverviewPage()
        self.system_page = BorrowedSectionPage(SYSTEM_SECTION, picker=self.picker)
        self.modes_page = PowerModesPage()
        self.budget_page = PowerPage()  # the Budgets area's Power page until slice X-1
        self.budget_holder = self.budget_page
        self.balance_page = EnergyBalancePage()
        from .model_analyses_widget import ModelAnalysesWidget

        self.results_page = SubjectResultsPage(RESULT_GROUPS, RESULT_KINDS, "The power plots (battery charge, "
                                               "array power, drive angles) and the eclipses of the run shown.")
        self.shading_view = ModelAnalysesWidget(tables=("array_shading",), sizing=False, lazy=True)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.shading_view)
        self.results_page.add_tab(scroll, SHADING_TAB)
        self.borrower = SectionBorrower(self, AREA_ID)
        self.overview_item = self.add_page(OVERVIEW_PAGE, self.overview_page)
        self.system_item = self.add_page(SYSTEM_PAGE, self.borrower.add(self.system_page))
        self.modes_item = self.add_page(MODES_PAGE, self.modes_page)
        self.budget_item = self.add_page(BUDGET_PAGE, self.budget_holder)
        self.balance_item = self.add_page(BALANCE_PAGE, self.balance_page)
        self.results_item = self.add_tabs_page(RESULTS_PAGE, self.results_page, self.results_page.tabs,
                                               keys=self.results_page.keys())
        # Copy as CSV of the power budget; the window's budgets.copy_csv (Ctrl+Shift+C) is this action (X-1).
        self.copy_action = QAction(icon("file-output", "text.secondary"), "Copy as CSV", self)
        self.copy_action.setToolTip("Copy the power budget of the spacecraft shown as CSV")
        self.copy_action.setShortcut(QKeySequence("Ctrl+Shift+C"))  # the window's budgets.copy_csv (X-1)
        self.copy_action.triggered.connect(self.copy_csv)
        self.budget_page.set_copy_action(self.copy_action)
        self.budget_page.calculation_requested.connect(self.calculation_requested)
        self.picker.picked_changed.connect(self._on_picked)
        self.overview_page.table.row_chosen.connect(self._on_overview_row)
        self.overview_page.open_requested.connect(self.show_budget)
        self.overview_page.edit_requested.connect(self.show_system)  # in the area since P-2
        self.modes_page.equipment_requested.connect(self._on_equipment_requested)
        self.modes_page.budgets_edited.connect(self.budgets_edited)
        self.system_page.empty_state.button.clicked.connect(self.add_spacecraft_requested)
        self.page_shown.connect(self._on_power_page_shown)
        # The list as narrow as its titles allow: Power budget's twelve-column items table fits beside the
        # Inspector at 1280 x 720 (it had the Budgets area's whole width until slice X-1).
        self.splitter.setSizes([PAGE_TREE_WIDTH["min"], 900])  # [px]

    # -- the scenario and the run ------------------------------------------------------------------------------------

    def set_scenario(self, scenario, draft=None) -> None:
        """``scenario``: the edited scenario when it validates, else None;
        ``draft``: the scenario as edited, valid or not (its spacecraft
        names; the power modes)."""
        self._scenario = scenario
        self._draft = draft if draft is not None else scenario
        names = [sc.name for sc in self._draft.spacecraft] if self._draft is not None else []
        self.system_page.set_names(names)  # the header's picker, and Power system's empty state
        self.refresh()

    def set_run(self, scenario, result, label: str = "") -> None:
        """The last run (None, None: no run) for the Overview's last two columns."""
        self._run = (scenario, result, label) if result is not None and scenario is not None else None
        self.overview_page.set_run(self._run)
        self.refresh()

    def scenario(self):
        return self._scenario

    def picked_spacecraft(self) -> str:
        return self.picker.picked()

    def refresh(self) -> None:
        """The pages from the scenario, now while the area shows, else when it
        is shown next (the Budgets area's rule, decision B-23). Shown: the
        area is the one in the window's stack, the window shown or not, as
        the Model and Attitude areas (slice X-1)."""
        if not self.isVisibleTo(self.window()):
            self._stale = True
            return
        self._stale = False
        self.overview_page.set_scenario(self._scenario if self._scenario is not None else self._draft)
        self.overview_page.pick(self.picker.picked())
        self.modes_page.set_spacecraft(self._named(self._draft, self.picker.picked()), self._draft)
        self._fill_budget()
        self._fill_balance()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        if self._stale:
            QTimer.singleShot(0, self, self.refresh_if_stale)

    def refresh_if_stale(self, *_args) -> None:
        """Refresh if a scenario came while the area was not shown (the
        window calls it when the area changes)."""
        if self._stale:
            self.refresh()

    @staticmethod
    def _named(scenario, name: str):
        if scenario is None:
            return None
        return next((sc for sc in scenario.spacecraft if sc.name == name), None)

    # -- the spacecraft picked -------------------------------------------------------------------------------------

    def _on_picked(self, name: str) -> None:
        if self.overview_page.picked() != name:
            self.overview_page.pick(name)
        if self.isVisibleTo(self.window()):
            self.modes_page.set_spacecraft(self._named(self._draft, name), self._draft)
            self._fill_budget()
            self._fill_balance()
        else:
            self._stale = True

    def _on_overview_row(self, *_args) -> None:
        name = self.overview_page.picked()
        if name and name != self.picker.picked():
            self.picker.pick(name)

    def show_budget(self, name: str = "") -> None:
        """Power budget, for spacecraft ``name`` (the one picked when empty)."""
        if name:
            self.picker.pick(name)
        self.tree.setCurrentItem(self.budget_item)

    def show_modes(self, name: str = "") -> None:
        if name:
            self.picker.pick(name)
        self.tree.setCurrentItem(self.modes_item)

    def _on_equipment_requested(self, name: str) -> None:
        self.equipment_requested.emit(name or self.picker.picked())

    def show_system(self, name: str = "") -> None:
        """Power system for spacecraft ``name`` (the one picked when empty)."""
        self.borrower.show(self.system_page, name)

    def _on_power_page_shown(self, page) -> None:
        if page is self.balance_page:
            self._fill_balance()

    def _fill_balance(self) -> None:
        """Energy balance for the picked spacecraft, while it is the page shown."""
        if self.current_page() is not self.balance_page:
            return
        from ..analyses.energy_balance import energy_balance
        from .orbit_workspace import orbit_period_s

        name = self.picker.picked()
        run_scenario, result, label = self._run if self._run is not None else (None, None, "")
        ran = self._named(run_scenario, name)
        if ran is not None:
            body = getattr(run_scenario.gravity, "central_body", "earth")
            balance = energy_balance(result, ran, orbit_period_s(ran, body, run_scenario.epoch_utc))
        else:
            spacecraft = self._named(self._scenario if self._scenario is not None else self._draft, name)
            balance = energy_balance(None, spacecraft) if spacecraft is not None else None
            label = "" if balance is not None else label
        self.balance_page.show_balance(balance, label)

    # -- the Power budget page ----------------------------------------------------------------------------------------

    def holds_budget(self) -> bool:
        """Power budget is the page shown."""
        return self.current_page() is self.budget_page

    def _fill_budget(self) -> None:
        """The Power page for the picked spacecraft (it computes only for a
        spacecraft it does not show yet)."""
        name = self.picker.picked()
        valid = self._named(self._scenario, name)
        invalid = self._scenario is None and self._named(self._draft, name) is not None
        self.budget_page.set_spacecraft(valid, self._scenario, invalid)

    def copy_csv(self) -> str:
        """The power budget shown here, as CSV, to the clipboard. Returns the text copied."""
        if not (self.isVisibleTo(self.window()) and self.holds_budget()):
            return ""  # the window's Copy as CSV copies the page shown elsewhere (MainWindow._on_budgets_command)
        text = self.budget_page.csv_text()
        if not text:
            show_toast(self.window(), "Nothing to copy on this page yet.", kind="info")
            return ""
        QGuiApplication.clipboard().setText(text)
        show_toast(self.window(), "Copied the power budget as CSV.")
        return text
