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
"""A workspace: one area of the rail for one subject, with a side list of
its pages (FSW review SW-10, thermal review R2: one design for the
Software and the Thermal areas).

:class:`Workspace` is a :class:`.page_tree.PageTree`, the side list the
Scenario area has: a node per page, and a page's sections as nodes under
it. So the areas share one look and one way to move (the arrow keys in the
list, Ctrl+K's "Go to", ``MainWindow.show_view``), and a later page (Build,
Tests, Cases) is one more :meth:`Workspace.add_page` call.

A page can be a tabbed view that also shows elsewhere (the thermal page
is a tab of Run and of Results too, :mod:`gui.shared_tab`):
:meth:`Workspace.add_tabs_page` makes its tabs sections of the list. While
the view is on the workspace's page its own tab bar is hidden, because the
list shows the same tabs; it comes back when the view is elsewhere.
"""

from __future__ import annotations

from PySide6.QtWidgets import QTabWidget, QTreeWidgetItem, QWidget

from .page_tree import PageTree
from .widgets import connect_while_alive


class _TabsPage:
    """A page whose sections are the tabs of a tab widget ``tabs`` while
    ``page`` holds it."""

    def __init__(self, item: QTreeWidgetItem, page: QWidget, tabs: QTabWidget) -> None:
        self.item = item
        self.page = page
        self.tabs = tabs

    def holds(self) -> bool:
        return self.page is self.tabs or self.page.isAncestorOf(self.tabs)


class Workspace(PageTree):
    """The side list of an area's pages, beside the page picked."""

    def __init__(self, object_name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName(object_name)
        self.tree.setAccessibleName(f"{object_name} pages")
        self._tabs_pages: list[_TabsPage] = []
        self._following = False  # a tab picked in the view moves the list: not a pick of the list
        self.page_shown.connect(self._on_page_shown)
        self.section_shown.connect(self._on_section_shown)

    def add_tabs_page(self, title: str, page: QWidget, tabs: QTabWidget) -> QTreeWidgetItem:
        """A node showing ``page``, with a section per tab of ``tabs`` (a
        tab widget that ``page`` holds, or holds at times)."""
        item = self.add_page(title, page)
        entry = _TabsPage(item, page, tabs)
        self._tabs_pages.append(entry)
        for index in range(tabs.count()):
            title_of_tab = tabs.tabText(index).replace("&", "")
            section = self.add_section(title_of_tab, title_of_tab, item)
            self.set_section_widget(section, tabs.widget(index))
        connect_while_alive(tabs.currentChanged, self._follow_tab, sender=tabs)  # weakly (K-44)
        self.refresh_tab_bars()
        return item

    def tabs_page_of(self, page: QWidget) -> QTabWidget | None:
        """The tab widget whose tabs are the sections of ``page``, or None."""
        return next((entry.tabs for entry in self._tabs_pages if entry.page is page), None)

    def refresh_tab_bars(self) -> None:
        """Each tabbed view's own tab bar hidden while this workspace holds
        it (the list shows its tabs), shown while it is elsewhere."""
        for entry in self._tabs_pages:
            entry.tabs.tabBar().setVisible(not entry.holds())

    def current_path(self) -> list[str]:
        """The titles from the top of the list to the node picked: "Analysis",
        "Temperatures"."""
        names = []
        item = self.tree.currentItem()
        while item is not None:
            names.insert(0, item.text(0))
            item = item.parent()
        return names

    # -- showing -------------------------------------------------------------------------------------------------

    def show_page(self, widget: QWidget) -> bool:
        """The node of the page that is or holds ``widget``. A tabbed page
        opens on the section of the tab its view shows, not on its first."""
        item = self.item_of(widget)
        if item is None:
            return False
        entry = next((e for e in self._tabs_pages if e.item is item), None)
        if entry is not None and entry.holds():
            key = entry.tabs.tabText(entry.tabs.currentIndex()).replace("&", "")
            if self.show_section(item, key):
                return True
        self.tree.setCurrentItem(item)
        return True

    def _on_page_shown(self, page: QWidget) -> None:
        self.refresh_tab_bars()

    def _on_section_shown(self, page: QWidget, key: str) -> None:
        entry = next((e for e in self._tabs_pages if e.page is page), None)
        if entry is None or self._following or not entry.holds():
            return
        tabs = entry.tabs
        index = next((i for i in range(tabs.count()) if tabs.tabText(i).replace("&", "") == key), -1)
        if index >= 0:
            tabs.setCurrentIndex(index)

    def _follow_tab(self, tabs: QTabWidget, index: int) -> None:
        """The view picked another tab itself (a link, a command): the list
        follows, while it shows that view."""
        entry = next((e for e in self._tabs_pages if e.tabs is tabs), None)
        if entry is None or index < 0 or not entry.holds() or self.current_page() is not entry.page:
            return
        self._following = True
        try:
            self.show_section(entry.item, entry.tabs.tabText(index).replace("&", ""))
        finally:
            self._following = False
