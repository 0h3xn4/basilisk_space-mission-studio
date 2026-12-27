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
"""The Comms area (workspaces review 2026-12, slice C-1, finding WK-04):
the communications work in one place, with the side list of
:mod:`gui.workspace_area` and the pages of :mod:`gui.workspace_kit`.

* **Overview**: the network (ground stations, links by kind) over a table
  with a row per spacecraft: what radio it has (downlink, data handling,
  links only, none), the downlink's frequency, rate and power, the data its
  instruments make, its storage, and the links it is an end of. **Edit
  radio and data** opens the picked spacecraft's RF link in its form.
* **Ground stations** and **Links**: the Scenario tree's own pages, shown
  here (:class:`BorrowedScenarioPage`). The same widgets move in while the
  Comms area shows and go back when another area shows, so there is one
  editor and its edits go through the scenario as before (Undo, the
  Problems panel). Scenario › Ground stations and Scenario › Links still
  open them there.
* **Link budget**: the downlink's budget at one geometry
  (:class:`.link_budget_window.LinkBudgetPage`), which was the window of
  Tools › Link budget at a geometry...; that command, and Results ›
  Dashboard's What if..., open this page now.

* **Spacecraft radio and data** (slice C-2): the spacecraft form's
  Communications section (RF link, data handling, comms pointing),
  borrowed (:class:`.workspace_kit.SectionBorrower`), so an edit there is
  an edit of the scenario. **Edit radio and data** opens it.
* **Eb/N0 and attenuation**: the tables of the downlink and the entries
  its link budgets use (:mod:`gui.link_tables_page`, decision B-37).
* **Sun outages**: when the Sun stands behind a spacecraft, as a ground
  station sees it (:mod:`gui.sun_outage_page`, GMAT review GM-07).
* **Results** (slice C-3): the run's Link and Data plots (the Results
  Plots view, moved in), its passes, downlinks and antenna obstructions on
  a Timeline, **Link margins** (every RF link's margin over the run,
  :mod:`analyses.link_margins`, finding WK-05) and the model analyses'
  antenna obstruction table.
"""

from __future__ import annotations

import shiboken6
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QScrollArea, QVBoxLayout, QWidget

from .data_table import DataTable, Row
from .link_tables_page import LinkTablesPage
from .sun_outage_page import SunOutagePage
from .theme import SPACE, set_role
from .value_sheet import ValueSheet
from .widgets import connect_while_alive
from .workspace_area import Workspace
from .workspace_kit import (
    NO_SPACECRAFT,
    BorrowedSectionPage,
    OverviewPage,
    SectionBorrower,
    SubjectResultsPage,
    state_row,
)

AREA_ID = "comms"
OVERVIEW_PAGE = "Overview"
GROUND_STATIONS_PAGE = "Ground stations"
LINKS_PAGE = "Links"
RADIO_PAGE = "Spacecraft radio and data"
RADIO_SECTION = "Communications"  # the spacecraft form's section (W0-1) that the radio page borrows
LINK_TABLES_PAGE = "Eb/N0 and attenuation"
LINK_BUDGET_PAGE = "Link budget"
SUN_OUTAGE_PAGE = "Sun outages"
RESULTS_PAGE = "Results"
#: The page titles in the list's order: the order of the work.
PAGES = (OVERVIEW_PAGE, GROUND_STATIONS_PAGE, LINKS_PAGE, RADIO_PAGE, LINK_TABLES_PAGE, LINK_BUDGET_PAGE,
         SUN_OUTAGE_PAGE, RESULTS_PAGE)
RESULT_GROUPS = ("Link", "Data")
RESULT_KINDS = ("pass", "downlink", "obstruction", "Sun outage")
MARGINS_TAB = "Link margins"
OBSTRUCTION_TAB = "Antenna obstruction"
MARGIN_HEADERS = ("Link", "Kind", "From", "To", "Passes", "In view [min]", "Lowest margin [dB]", "Mean margin [dB]",
                  "Closed [%]", "Largest Doppler [kHz]", "Data [Gbit]")
_MARGIN_NUMERIC = range(4, 11)

HEADERS = ("Spacecraft", "Radio", "Downlink [GHz]", "Downlink rate [Mbit/s]", "Transmit power [W]",
           "Data made [kbit/s]", "Storage [Gbit]", "Links")
NUMERIC = (2, 3, 4, 5, 6, 7)
# What radio a spacecraft has, as the table says it.
DOWNLINK_AND_DATA = "Downlink and data"
DOWNLINK = "Downlink"
DATA_ONLY = "Data, no downlink"
LINKS_ONLY = "Links only"
NO_RADIO = "No radio"
_CAUTION = ("triangle-alert", "status.caution", "status.caution.text")
_NOT_VALID = "The scenario does not validate: fix the problems in the Problems panel (Ctrl+J), then the table fills."
_INTRO = ("The radio of each spacecraft and the network it talks to. Edit radio and data opens the spacecraft's "
          "radio and data page; Ground stations and Links edit the scenario's network here; Link budget gives the "
          "downlink's budget at one geometry.")


def _links_of(scenario, name: str) -> list:
    return [link for link in getattr(scenario, "links", None) or [] if name in (link.transmitter, link.receiver)]


def radio_rows(scenario) -> list[Row]:
    """A row per spacecraft of ``scenario``: what radio it has and its
    figures. An empty cell is a figure the spacecraft does not have."""
    rows = []
    for spacecraft in scenario.spacecraft if scenario is not None else []:
        rf, data = spacecraft.rf_link, spacecraft.data_handling
        links = _links_of(scenario, spacecraft.name)
        if rf is None and data is None:
            if links:
                rows.append(Row([spacecraft.name, LINKS_ONLY] + [""] * 5 + [str(len(links))],
                                tooltips={1: "No downlink of its own: only the scenario's links (Comms › Links) use "
                                             "a radio of this spacecraft.",
                                          7: ", ".join(link.name for link in links)}))
            else:
                rows.append(state_row(spacecraft.name, NO_RADIO, len(HEADERS),
                                      "No RF link, no data handling and no link. Edit radio and data adds them."))
            continue
        state = DOWNLINK_AND_DATA if rf is not None and data is not None else DOWNLINK if rf is not None else DATA_ONLY
        made = sum(instrument.data_rate_bps for instrument in data.instruments) if data is not None else None
        cells = [spacecraft.name, state,
                 f"{rf.frequency_hz * 1.0e-9:.3f}" if rf is not None else "",  # [Hz] -> [GHz]
                 f"{rf.data_rate_bps * 1.0e-6:.3f}" if rf is not None else "",  # [bit/s] -> [Mbit/s]
                 f"{rf.tx_power_w:.1f}" if rf is not None else "",
                 f"{made * 1.0e-3:.1f}" if made is not None else "",  # [bit/s] -> [kbit/s]
                 f"{data.storage_capacity_gbit:.2f}" if data is not None else "",
                 str(len(links))]
        tips = {7: ", ".join(link.name for link in links)} if links else {}
        marks = {}
        if state == DATA_ONLY:
            tips[1] = "Nothing is downlinked: the onboard memory only fills. Edit radio and data gives it an RF link."
            marks[1] = _CAUTION
        elif data is None:
            tips[1] = "The run gives the link margin over the passes; no data handling, so no data is stored or sent."
        rows.append(Row(cells, tooltips=tips, marks=marks))
    return rows


def network_rows(scenario) -> list[tuple[str, str, str]]:
    """The Overview's network sheet: the ground stations and the links of
    ``scenario``, by kind (``schema.links.LINK_KINDS``)."""
    if scenario is None:
        return []
    names = [spacecraft.name for spacecraft in scenario.spacecraft]
    links = list(getattr(scenario, "links", None) or [])
    kinds = [link.kind(names) for link in links]
    return [("Ground stations", str(len(scenario.ground_stations)), ""),
            ("Links", str(len(links)), ""),
            ("Crosslinks", str(kinds.count("crosslink")), ""),
            ("Downlinks", str(kinds.count("downlink")), ""),
            ("Uplinks", str(kinds.count("uplink")), "")]


class CommsOverviewPage(OverviewPage):
    """Comms › Overview: the network sheet over each spacecraft's radio
    (the kit's Overview page: :class:`.workspace_kit.OverviewPage`).
    :attr:`edit_requested` asks for the picked spacecraft's RF link."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(_INTRO, "Edit radio and data", HEADERS, radio_rows, NUMERIC,
                         open_tip=lambda name: f"Open the RF link and data handling of {name} on Comms › "
                                               f"{RADIO_PAGE}.", parent=parent)
        self.edit_button = self.open_button
        self.network = ValueSheet("Network", empty="No scenario is open.")
        self.layout().insertWidget(1, self.network)

    @property
    def edit_requested(self):
        """A spacecraft's name: open its RF link (``open_requested``)."""
        return self.open_requested

    def set_scenario(self, scenario, problems: bool = False) -> None:
        """The scenario in the editor (None: none open, or with ``problems``
        one that does not validate: the table says so)."""
        self.table.empty_label.setText(_NOT_VALID if scenario is None and problems else NO_SPACECRAFT)
        super().set_scenario(scenario)
        if hasattr(self, "network"):  # OverviewPage.__init__ shows no scenario before the sheet is made
            self.network.set_rows(network_rows(scenario))


def _cell(value: float | None, decimals: int) -> str:
    return "" if value is None else f"{value:.{decimals}f}"


def margin_rows(margins, required_db: float = 0.0) -> list[Row]:
    """A row per ``analyses.link_margins.LinkMargin``: a lowest margin
    below ``required_db`` is marked; a link the run did not record says so."""
    rows = []
    for link in margins:
        ends = [link.name, link.kind, link.transmitter, link.receiver]
        if not link.recorded:
            rows.append(Row(ends + [""] * 7, tooltips={0: "The run shown did not record this link: run the scenario "
                                                          "(Ctrl+R) to see its margin."}))
            continue
        marks = {}
        tips = {6: f"The margin over the samples in view; the link closes at {required_db:g} dB or more "
                   "(link.required_margin_db)."}
        if link.lowest_db is not None and link.lowest_db < required_db:
            marks[6] = ("octagon-alert", "status.critical", "status.critical.text")
        if link.passes == 0:
            tips[4] = "Never in view in the run: no margin to read."
        rows.append(Row(ends + [str(link.passes), _cell(link.in_view_min, 1), _cell(link.lowest_db, 2),
                                _cell(link.mean_db, 2), _cell(link.closed_percent, 1), _cell(link.doppler_khz, 3),
                                _cell(link.data_gbit, 3)], tooltips=tips, marks=marks))
    return rows


class LinkMarginsPage(QWidget):
    """Comms › Results › Link margins (C-3, WK-05): every RF link's margin
    over the run shown, a row each. Filled by :meth:`show_margins`."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        intro = QLabel("Each RF link of the run: the downlink of each spacecraft to each ground station and the "
                       "scenario's links. The margin over time is in Plots, group Link.")
        intro.setWordWrap(True)
        set_role(intro, tone="secondary")
        layout.addWidget(intro)
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)
        self.table = DataTable("No RF link: give a spacecraft an RF link (Spacecraft radio and data) or add a link "
                               "(Links).")
        layout.addWidget(self.table, 1)
        self.margins: list = []
        self.show_margins([], "", 0.0)

    def show_margins(self, margins, label: str, required_db: float) -> None:
        """``margins`` (``LinkMargin``) of the run named ``label`` (empty: no run)."""
        self.margins = list(margins)
        self.table.set_table(MARGIN_HEADERS, margin_rows(self.margins, required_db), numeric=_MARGIN_NUMERIC)
        recorded = [link for link in self.margins if link.recorded and link.lowest_db is not None]
        if not label:
            self.summary_label.setText("No run yet: run the scenario (Ctrl+R) to see the margin of each link.")
        elif not recorded:
            self.summary_label.setText(f"{label} recorded no link margin.")
        else:
            worst = min(recorded, key=lambda link: link.lowest_db)
            self.summary_label.setText(f"{label}: the lowest margin is {worst.lowest_db:.2f} dB, on {worst.name}.")


class BorrowedScenarioPage(QScrollArea):
    """A page of the Scenario tree, ``source`` (a scroll area of the
    Scenario Editor's stack: Ground stations, Links), shown here: its
    content moves in with :meth:`borrow` and back with :meth:`release`.
    There is one editor, so its edits, Undo and the Problems panel work as
    in the Scenario area. While the content is here the Scenario page is an
    empty scroll area, which no one sees: the content goes back before the
    Scenario area shows (MainWindow releases it when the area changes)."""

    moved = Signal()  # the content came in or went back

    def __init__(self, title: str, source: QScrollArea, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.title = title
        self.source = source
        self.setObjectName("borrowedScenarioPage")
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setAccessibleName(title)

    def holds(self) -> bool:
        """Whether the Scenario page's content is here now."""
        content = self.widget()
        return content is not None and shiboken6.isValid(content)

    def borrow(self) -> bool:
        """The Scenario page's content here; False when it is gone (the
        window is closing)."""
        if self.holds():
            return True
        if not shiboken6.isValid(self.source) or self.source.widget() is None:
            return False
        self.setWidget(self.source.takeWidget())
        self.moved.emit()
        return True

    def release(self) -> None:
        """The content back in its Scenario page."""
        if not self.holds() or not shiboken6.isValid(self.source):
            return
        self.source.setWidget(self.takeWidget())
        self.moved.emit()


class CommsWorkspace(Workspace):
    """The Comms area's pages (module docstring). ``stations`` and
    ``links`` are the Scenario Editor's Ground stations and Links pages,
    ``link_budget`` the link budget page. The window gives
    :attr:`borrower` its forms and the Results page its plots and events
    (``main_window_comms``)."""

    add_spacecraft_requested = Signal()  # Spacecraft radio and data's empty state
    budgets_edited = Signal(str, object)  # (spacecraft, section): the Eb/N0 and attenuation page's edit

    def __init__(self, stations: QScrollArea, links: QScrollArea, link_budget: QWidget,
                 parent: QWidget | None = None) -> None:
        super().__init__("Comms", parent)
        from .model_analyses_widget import ModelAnalysesWidget

        self._scenario = None
        self._problems = False
        self._run = None  # (scenario, result, label) of the run shown
        self._margins_stale = True
        # Every page before the first add_page: it shows its page, and the borrower hears of it.
        self.overview_page = CommsOverviewPage()
        self.stations_page = BorrowedScenarioPage(GROUND_STATIONS_PAGE, stations)
        self.links_page = BorrowedScenarioPage(LINKS_PAGE, links)
        self.radio_page = BorrowedSectionPage(RADIO_SECTION, tip="The spacecraft whose radio and data the page "
                                                                 "shows")
        self.link_tables_page = LinkTablesPage()
        self.link_budget_page = link_budget
        self.sun_outage_page = SunOutagePage()
        self.results_page = SubjectResultsPage(RESULT_GROUPS, RESULT_KINDS, "The link and data plots and the "
                                               "passes, downlinks, antenna obstructions and Sun outages of the run "
                                               "shown.")
        self.margins_page = LinkMarginsPage()
        self.results_page.add_tab(self.margins_page, MARGINS_TAB)
        self.obstruction_view = ModelAnalysesWidget(tables=("antenna_obstruction",), sizing=False, lazy=True)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.obstruction_view)
        self.results_page.add_tab(scroll, OBSTRUCTION_TAB)
        self.borrower = SectionBorrower(self, AREA_ID)
        self.overview_item = self.add_page(OVERVIEW_PAGE, self.overview_page)
        self.stations_item = self.add_page(GROUND_STATIONS_PAGE, self.stations_page)
        self.links_item = self.add_page(LINKS_PAGE, self.links_page)
        self.radio_item = self.add_page(RADIO_PAGE, self.borrower.add(self.radio_page))
        self.link_tables_item = self.add_page(LINK_TABLES_PAGE, self.link_tables_page)
        self.link_budget_item = self.add_page(LINK_BUDGET_PAGE, link_budget)
        self.sun_outage_item = self.add_page(SUN_OUTAGE_PAGE, self.sun_outage_page)
        self.results_item = self.add_tabs_page(RESULTS_PAGE, self.results_page, self.results_page.tabs,
                                               keys=self.results_page.keys())
        self.tree.setCurrentItem(self.overview_item)
        self.radio_page.empty_state.button.clicked.connect(self.add_spacecraft_requested)
        self.link_tables_page.budgets_edited.connect(self.budgets_edited)
        self.link_tables_page.radio_requested.connect(self.show_radio)
        self.overview_page.edit_requested.connect(self.show_radio)  # in the area since C-2
        connect_while_alive(self.results_page.tabs.currentChanged, self._fill_margins_if_shown)
        self.page_shown.connect(self._fill_margins_if_shown)

    def borrowed_pages(self) -> tuple[BorrowedScenarioPage, BorrowedScenarioPage]:
        return self.stations_page, self.links_page

    def borrow(self) -> None:
        """The Scenario pages' content here (the Comms area shows)."""
        for page in self.borrowed_pages():
            page.borrow()

    def release(self) -> None:
        """The Scenario pages' content back where it belongs (another area shows)."""
        for page in self.borrowed_pages():
            page.release()

    def set_scenario(self, scenario, problems: bool = False, names: list[str] | None = None, draft=None) -> None:
        """The scenario in the editor (None: none open, or with ``problems``
        one that does not validate); ``names``: its spacecraft as edited,
        valid or not (the radio page's picker; None: the scenario's);
        ``draft``: the scenario as edited, valid or not (Eb/N0 and
        attenuation edits it either way; None: ``scenario``)."""
        self._scenario, self._problems = scenario, problems
        self.overview_page.set_scenario(scenario, problems)
        self.link_budget_page.set_scenario(scenario)
        self.sun_outage_page.set_scenario(scenario)
        self.link_tables_page.set_scenario(draft if draft is not None else scenario)
        if names is None:
            names = [spacecraft.name for spacecraft in scenario.spacecraft] if scenario is not None else []
        self.radio_page.set_names(names)
        if self._run is None:  # Link margins lists the scenario's links until a run
            self._margins_stale = True
            self._fill_margins_if_shown()

    def scenario(self):
        return self._scenario

    def show_radio(self, name: str = "") -> None:
        """Spacecraft radio and data for spacecraft ``name`` (the one picked when empty)."""
        self.borrower.show(self.radio_page, name)

    # -- the run ---------------------------------------------------------------------------------------------------

    def set_run(self, scenario, result, label: str = "") -> None:
        """The run shown (None, None: none) for Sun outages and for Results
        › Link margins, read when each shows."""
        self.sun_outage_page.set_run(scenario, result, label)
        self._run = (scenario, result, label) if result is not None and scenario is not None else None
        self._margins_stale = True
        self._fill_margins_if_shown()

    def _fill_margins_if_shown(self, *_args) -> None:
        if not self._margins_stale or not self.isVisible() or self.current_page() is not self.results_page \
                or self.results_page.tabs.currentWidget() is not self.margins_page:
            return
        self.fill_margins()

    def fill_margins(self) -> None:
        """Results › Link margins from the run shown (the scenario's links unrecorded without one)."""
        from ..analyses.link_margins import link_margins
        from ..engine import link_budget

        self._margins_stale = False
        scenario, result, label = self._run if self._run is not None else (self._scenario, None, "")
        required = float(link_budget.rule("required_margin_db", scenario)) if scenario is not None else 0.0  # [dB]
        self.margins_page.show_margins(link_margins(result, scenario), label, required)
