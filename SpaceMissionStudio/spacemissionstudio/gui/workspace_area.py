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

One tabbed view can give several nodes of the list (thermal coherence
review S2, TC-07: the thermal page's tabs are the steps Results and
Studies): :meth:`Workspace.add_tabs_page` called again with the same page
adds another node over some of its tabs, and :meth:`Workspace.add_tab_node`
a node of its own for one tab (or for a part of the page that is not a tab:
:attr:`PageTree.section_shown` says its key). A view whose tab widget is
replaced (the thermal editor of another spacecraft) gives the new one with
:meth:`Workspace.set_tabs`.

Every workspace's list looks and moves as the Scenario tree does
(workspaces review 2026-12, WK-14): flush with the area's edges, its pages
at the page inset (:meth:`Workspace.inset_pages`), and its rows at the
height the style gives them. :meth:`Workspace.add_header` puts a row above
the pages (a spacecraft picker, a workflow strip). The pages that the
subject workspaces share are in :mod:`gui.workspace_kit`.
"""

from __future__ import annotations

import shiboken6
from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtWidgets import QTabWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from .page_tree import _SECTION_ROLE, _SECTION_WIDGET_ROLE, _WIDGET_ROLE, PageTree
from .theme import PAGE_INSET, SPACE
from .widgets import connect_while_alive


def _key(tabs: QTabWidget, index: int) -> str:
    return tabs.tabText(index).replace("&", "")


def _alive(widget) -> bool:
    return widget is not None and shiboken6.isValid(widget)


class _TabsPage:
    """A page whose list nodes show the tabs of a tab widget ``tabs`` while
    ``page`` holds it: ``nodes`` maps a tab's title to its node."""

    def __init__(self, item: QTreeWidgetItem, page: QWidget, tabs: QTabWidget | None) -> None:
        self.item = item
        self.page = page
        self.tabs = tabs
        self.nodes: dict[str, QTreeWidgetItem] = {}

    def holds(self) -> bool:
        tabs = self.tabs
        return _alive(tabs) and (self.page is tabs or self.page.isAncestorOf(tabs))


class _RowHeights(QObject):
    """The list's rows laid out again once the style is known or changes.

    A list filled before the window's style sheet reached it kept the rows
    of the bare font, 16 px instead of the style's 24 px, until something
    laid it out again (WK-14: the Software and Thermal lists, filled once at
    start-up; the Scenario tree is filled again for each scenario). It keeps
    no Python attribute (the lesson of page_tree._Refit, SRelD K-44); its
    workspace is its parent."""

    def __init__(self, workspace: Workspace) -> None:
        super().__init__(workspace)

    def eventFilter(self, watched, event):  # noqa: N802 -- Qt API name
        if event.type() in (QEvent.Type.Show, QEvent.Type.Polish, QEvent.Type.StyleChange,
                            QEvent.Type.FontChange):
            workspace = self.parent()
            if isinstance(workspace, Workspace):
                workspace.relayout_rows_later()
        return False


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
        self._rows_timer = QTimer(self)
        self._rows_timer.setSingleShot(True)
        self._rows_timer.setInterval(0)
        self._rows_timer.timeout.connect(self.tree.doItemsLayout)
        self.tree.installEventFilter(_RowHeights(self))
        self._column: QWidget | None = None  # the header row and the pages (add_header)

    def relayout_rows_later(self) -> None:
        """The list's rows at the height the style gives them, after this event."""
        self._rows_timer.start()

    def inset_pages(self) -> None:
        """The pages at the page inset, the list flush with the area's edges,
        as the Scenario tree (UI audit UI-16; WK-14). The area page calls it
        (shell.AreaPage)."""
        from .shell import inset_stack

        inset_stack(self.stack)

    def add_header(self, widget: QWidget) -> None:
        """``widget`` in a row above the pages, beside the list (the thermal
        workflow strip, a workspace's spacecraft picker); several stack in
        the order added. The pages' own inset keeps them apart from it."""
        if self._column is None:
            self._column = QWidget()
            column = QVBoxLayout(self._column)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(0)
            self.header_box = QWidget()  # at the page inset, as the pages' content below it
            box = QVBoxLayout(self.header_box)
            box.setContentsMargins(PAGE_INSET, PAGE_INSET, PAGE_INSET, 0)
            box.setSpacing(SPACE["sm"])
            column.addWidget(self.header_box)
            column.addWidget(self.stack, 1)  # out of the splitter, into the column: the splitter drops it
            self.splitter.insertWidget(1, self._column)
            self.splitter.setStretchFactor(1, 1)
        self.header_box.layout().addWidget(widget)

    # -- building ------------------------------------------------------------------------------------------------

    def _entry(self, page: QWidget) -> _TabsPage | None:
        return next((entry for entry in self._tabs_pages if entry.page is page), None)

    def _another_node(self, title: str, page: QWidget, parent: QTreeWidgetItem | None = None,
                      index: int | None = None) -> QTreeWidgetItem:
        """A node showing ``page``, which an earlier node already shows (the
        stack holds a page once)."""
        item = self._new_item(title, parent, index)
        item.setData(0, _WIDGET_ROLE, page)
        return item

    def add_tabs_page(self, title: str, page: QWidget, tabs: QTabWidget | None, keys: list[str] | None = None,
                      titles: dict[str, str] | None = None) -> QTreeWidgetItem:
        """A node showing ``page``, with a section per tab of ``tabs`` (a
        tab widget that ``page`` holds, or holds at times): every tab, or
        those titled ``keys``, each named ``titles[key]`` when given. Called
        again with the same page, another node of that page (``tabs`` is
        then the page's own)."""
        entry = self._entry(page)
        if entry is None:
            item = self.add_page(title, page)
            entry = _TabsPage(item, page, None)
            self._tabs_pages.append(entry)
            self.set_tabs(page, tabs)
        else:
            item = self._another_node(title, page)
        if keys is None:
            keys = [_key(tabs, index) for index in range(tabs.count())] if tabs is not None else []
        for key in keys:
            section = self.add_section((titles or {}).get(key, key), key, item)
            entry.nodes[key] = section
        self._point_sections(entry)
        self.refresh_tab_bars()
        return item

    def add_tab_node(self, title: str, page: QWidget, key: str, index: int | None = None) -> QTreeWidgetItem:
        """A node of its own, at the top of the list (at ``index``, else
        last), showing tab ``key`` of a page added with
        :meth:`add_tabs_page` (or a part of the page that is not a tab:
        :attr:`section_shown` sends ``key``)."""
        entry = self._entry(page)
        item = self._another_node(title, page, None, index)
        item.setData(0, _SECTION_ROLE, key)
        item.setToolTip(0, title)
        entry.nodes[key] = item
        self._point_sections(entry)
        return item

    def add_tab_section(self, item: QTreeWidgetItem, page: QWidget, key: str, title: str = "") -> QTreeWidgetItem:
        """One more section under ``item`` (a node of ``page``), for tab
        ``key`` (a tab the view gained: a new tab of the thermal editor)."""
        entry = self._entry(page)
        section = self.add_section(title or key, key, item)
        entry.nodes[key] = section
        self._point_sections(entry)
        return section

    def set_tabs(self, page: QWidget, tabs: QTabWidget | None) -> None:
        """``page``'s tab widget is now ``tabs`` (the thermal editor of
        another spacecraft): the nodes show its tabs."""
        entry = self._entry(page)
        if entry is None or entry.tabs is tabs:
            return
        entry.tabs = tabs
        if tabs is not None:
            connect_while_alive(tabs.currentChanged, self._follow_tab, sender=tabs)  # weakly (K-44)
        self._point_sections(entry)
        self.refresh_tab_bars()

    def _point_sections(self, entry: _TabsPage) -> None:
        """Each node of ``entry`` knows the tab page it shows (item_of)."""
        tabs = entry.tabs if _alive(entry.tabs) else None
        pages = {_key(tabs, index): tabs.widget(index) for index in range(tabs.count())} if tabs is not None else {}
        for key, node in entry.nodes.items():
            self.set_section_widget(node, pages.get(key))

    def tabs_page_of(self, page: QWidget) -> QTabWidget | None:
        """The tab widget whose tabs are the sections of ``page``, or None."""
        entry = self._entry(page)
        return entry.tabs if entry is not None else None

    def node_of(self, page: QWidget, key: str) -> QTreeWidgetItem | None:
        """The node showing ``page`` at its tab (or part) ``key``, or None."""
        entry = self._entry(page)
        return entry.nodes.get(key) if entry is not None else None

    def refresh_tab_bars(self) -> None:
        """Each tabbed view's own tab bar hidden while this workspace holds
        it (the list shows its tabs), shown while it is elsewhere."""
        for entry in self._tabs_pages:
            if _alive(entry.tabs):
                entry.tabs.tabBar().setVisible(not entry.holds())

    def current_path(self) -> list[str]:
        """The titles from the top of the list to the node picked: "Results",
        "Temperatures"."""
        names = []
        item = self.tree.currentItem()
        while item is not None:
            names.insert(0, item.text(0))
            item = item.parent()
        return names

    # -- showing -------------------------------------------------------------------------------------------------

    def item_of(self, widget: QWidget) -> QTreeWidgetItem | None:
        """As :meth:`PageTree.item_of`, and the node of the tab that holds
        ``widget`` when its page gives several nodes."""
        for entry in self._tabs_pages:
            if not (entry.page is widget or entry.page.isAncestorOf(widget)) or not entry.holds():
                continue
            for node in entry.nodes.values():
                part = node.data(0, _SECTION_WIDGET_ROLE)
                if part is not None and _alive(part) and (part is widget or part.isAncestorOf(widget)):
                    return node
        return super().item_of(widget)

    def show_page(self, widget: QWidget) -> bool:
        """The node of the page that is or holds ``widget``. A tabbed page
        opens on the node of the tab its view shows, not on its first."""
        item = self.item_of(widget)
        if item is None:
            return False
        entry = next((e for e in self._tabs_pages if e.item is item), None)
        if entry is not None and entry.holds():
            node = entry.nodes.get(_key(entry.tabs, entry.tabs.currentIndex()))
            if node is not None:
                self.tree.setCurrentItem(node)
                return True
        self.tree.setCurrentItem(item)
        return True

    def _on_page_shown(self, page: QWidget) -> None:
        self.refresh_tab_bars()

    def _on_section_shown(self, page: QWidget, key: str) -> None:
        entry = self._entry(page)
        if entry is None or self._following or not entry.holds():
            return
        tabs = entry.tabs
        index = next((i for i in range(tabs.count()) if _key(tabs, i) == key), -1)
        if index >= 0:
            tabs.setCurrentIndex(index)

    def _follow_tab(self, tabs: QTabWidget, index: int) -> None:
        """The view picked another tab itself (a link, a command): the list
        follows, while it shows that view."""
        entry = next((e for e in self._tabs_pages if e.tabs is tabs), None)
        if entry is None or index < 0 or not entry.holds() or self.current_page() is not entry.page:
            return
        node = entry.nodes.get(_key(tabs, index))
        if node is None or node is self.tree.currentItem():
            return
        self._following = True
        try:
            self.tree.setCurrentItem(node)
        finally:
            self._following = False
