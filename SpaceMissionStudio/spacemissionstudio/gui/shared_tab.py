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
"""One view shown as a tab in two areas (thermal review TH-02: the thermal
page is in Run, where it is solved, and in Results, where every other
result is).

A widget has one parent, so the view is a tab in one place at a time. The
other place holds a stand-in, an empty page of the same title. When a
stand-in's tab is picked (a click, the command palette's "Go to"), the
view and that stand-in change places at once; when its area opens on it
(it was the current tab there), right after the area shows. Either way the same widget
object moves, nothing is built twice, and the view keeps its state, its
data and its workers. A move takes about 5 ms (measured with the thermal
page's 268 widgets), well under the 50 ms of "Never freeze".

While the view is in its own window (:mod:`gui.breakout`), its
placeholder moves in its place, so **Bring back** returns the view to the
area shown last.

Kept apart from the main window so that the view can move to another
place by changing one registration: the Thermal area's Analysis page
(review slice R2, :mod:`gui.thermal_workspace`) is a third place.

A view that is already a tab of its first place is taken as it is
(thermal coherence review S2, TC-07: a spacecraft form's Thermal model
section, which the Thermal area's Model page borrows). :meth:`SharedTab.forget`
ends the sharing: the stand-ins go, the view stays where it is.
"""

from __future__ import annotations

import shiboken6
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QTabWidget, QWidget

from .breakout import Breakouts, _swap, _tabs_of
from .widgets import connect_while_alive


class _StandIn(QWidget):
    """The view's place in a tab widget that does not hold it now."""

    def __init__(self, owner: SharedTab, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("sharedTabStandIn")
        self._owner = owner

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        # After the show: the stand-in leaves its tab, which Qt must not do while it shows it.
        QTimer.singleShot(0, self, self._claim)

    def _claim(self) -> None:
        if self.isVisible() and self._owner is not None:
            self._owner.move_to(_tabs_of(self))

    def on_current_changed(self, _index: int) -> None:
        """Its tab widget's current tab changed: when to this stand-in, and
        not by a move, take the view at once (its tab was picked): whoever
        picked it reads the view as the tab's page right after."""
        tabs = _tabs_of(self)
        if self._owner is not None and not self._owner.moving and tabs is not None and tabs.currentWidget() is self:
            self._owner.move_to(tabs)


class SharedTab(QObject):
    """``widget`` as a tab titled ``title`` in each of ``places`` (a tab
    widget and the index of the tab there). It starts in the first place;
    the others get a stand-in. A ``widget`` already a tab of the first
    place stays as it is. ``breakouts`` and ``view_id``: the view can also
    be in a window of its own. :attr:`moved` is sent after each move."""

    moved = Signal()

    def __init__(self, widget: QWidget, title: str, places: list[tuple[QTabWidget, int]],
                 breakouts: Breakouts | None = None, view_id: str = "", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.widget = widget
        self.title = title
        self._breakouts = breakouts
        self._view_id = view_id
        self._stand_ins: dict[int, _StandIn] = {}  # id(tab widget) -> its stand-in
        self.moving = False  # a move picks a stand-in in the tab widget the view leaves: not a user's pick
        self._places: list[QTabWidget] = [tabs for tabs, _index in places]
        for number, (tabs, index) in enumerate(places):
            stand_in = _StandIn(self)
            self._stand_ins[id(tabs)] = stand_in
            if number == 0:
                if tabs.indexOf(widget) < 0:
                    tabs.insertTab(index, widget, title)
                stand_in.setParent(tabs)  # unused until the view leaves: kept, hidden, with the tab widget
                stand_in.hide()
            else:
                tabs.insertTab(index, stand_in, title)
            # Weakly: a tab widget deleted before its stand-in sends it (K-44).
            connect_while_alive(tabs.currentChanged, stand_in.on_current_changed, sender=tabs)

    def add_place(self, tabs: QTabWidget, index: int) -> None:
        """One more place for the view: a stand-in in ``tabs`` at
        ``index`` (a workspace built after the sharing began)."""
        if id(tabs) in self._stand_ins:
            return
        stand_in = _StandIn(self)
        self._stand_ins[id(tabs)] = stand_in
        self._places.append(tabs)
        tabs.insertTab(index, stand_in, self.title)
        connect_while_alive(tabs.currentChanged, stand_in.on_current_changed, sender=tabs)

    def stand_in(self, tabs: QTabWidget) -> QWidget:
        """The stand-in that ``tabs`` shows while the view is elsewhere."""
        return self._stand_ins[id(tabs)]

    def _occupant(self) -> QWidget:
        """What takes the view's tab: the view, or its placeholder while
        the view is in its own window."""
        if self._breakouts is not None and self._view_id and self._breakouts.is_detached(self._view_id):
            return self._breakouts.placeholder(self._view_id)
        return self.widget

    def holder(self) -> QTabWidget | None:
        """The tab widget whose tab holds the view (or its placeholder)."""
        return _tabs_of(self._occupant())

    def move_to(self, tabs: QTabWidget | None) -> None:
        """The view (or its placeholder) into its tab of ``tabs``; the tab
        widget it leaves gets its stand-in. Nothing to do when it is
        there already."""
        if tabs is None or id(tabs) not in self._stand_ins:
            return
        occupant = self._occupant()
        if not shiboken6.isValid(occupant):
            return
        source = _tabs_of(occupant)
        if source is tabs or source is None:
            return
        self.moving = True
        try:
            _swap(occupant, self._stand_ins[id(source)])
            _swap(self._stand_ins[id(tabs)], occupant)
        finally:
            self.moving = False
        self.moved.emit()

    def forget(self, only: QTabWidget | None = None) -> None:
        """End the sharing: each stand-in leaves its tab widget and is
        deleted; the view stays where it is (a tab widget already deleted
        took its stand-in with it). ``only``: touch that tab widget alone
        (another one is being deleted)."""
        for tabs in self._places:
            if only is not None and tabs is not only:
                continue
            stand_in = self._stand_ins.get(id(tabs))
            if stand_in is None or not shiboken6.isValid(stand_in):
                continue
            if shiboken6.isValid(tabs) and tabs.indexOf(stand_in) >= 0:
                self.moving = True
                try:
                    tabs.removeTab(tabs.indexOf(stand_in))
                finally:
                    self.moving = False
            stand_in._owner = None
            stand_in.deleteLater()
        self._stand_ins.clear()
        self._places = []
