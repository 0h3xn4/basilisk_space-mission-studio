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

The run's own margins, passes and data plots come to this area in a later
slice (C-3); the spacecraft's radio section is borrowed once the form has
a Communications section (W0-1, then C-2).
"""

from __future__ import annotations

import shiboken6
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QScrollArea, QWidget

from .data_table import Row
from .value_sheet import ValueSheet
from .workspace_area import Workspace
from .workspace_kit import NO_SPACECRAFT, OverviewPage, state_row

OVERVIEW_PAGE = "Overview"
GROUND_STATIONS_PAGE = "Ground stations"
LINKS_PAGE = "Links"
LINK_BUDGET_PAGE = "Link budget"
#: The page titles in the list's order: the order of the work.
PAGES = (OVERVIEW_PAGE, GROUND_STATIONS_PAGE, LINKS_PAGE, LINK_BUDGET_PAGE)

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
_INTRO = ("The radio of each spacecraft and the network it talks to. Edit radio and data opens the spacecraft's RF "
          "link in its form; Ground stations and Links edit the scenario's network here; Link budget gives the "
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
                         open_tip=lambda name: f"Open the RF link and data handling of {name} in Scenario › "
                                               f"Spacecraft › {name}.", parent=parent)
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
    ``link_budget`` the link budget page."""

    def __init__(self, stations: QScrollArea, links: QScrollArea, link_budget: QWidget,
                 parent: QWidget | None = None) -> None:
        super().__init__("Comms", parent)
        self.overview_page = CommsOverviewPage()
        self.stations_page = BorrowedScenarioPage(GROUND_STATIONS_PAGE, stations)
        self.links_page = BorrowedScenarioPage(LINKS_PAGE, links)
        self.link_budget_page = link_budget
        self.overview_item = self.add_page(OVERVIEW_PAGE, self.overview_page)
        self.stations_item = self.add_page(GROUND_STATIONS_PAGE, self.stations_page)
        self.links_item = self.add_page(LINKS_PAGE, self.links_page)
        self.link_budget_item = self.add_page(LINK_BUDGET_PAGE, link_budget)
        self.tree.setCurrentItem(self.overview_item)
        self._scenario = None
        self._problems = False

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

    def set_scenario(self, scenario, problems: bool = False) -> None:
        """The scenario in the editor (None: none open, or with ``problems``
        one that does not validate)."""
        self._scenario, self._problems = scenario, problems
        self.overview_page.set_scenario(scenario, problems)
        self.link_budget_page.set_scenario(scenario)

    def scenario(self):
        return self._scenario
