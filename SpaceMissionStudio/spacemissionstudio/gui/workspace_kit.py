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
"""The parts every subject workspace is made of (workspaces review 2026-12,
slice W0-2): the Thermal area's design, taken out of it so that the
Spacecraft model, Orbit, Attitude, Power and Comms areas are built from
the same pieces.

* :class:`OverviewPage`: a table across spacecraft, a row each with a
  state word ("Modelled", "No model", "Needs Full attitude") and its
  numbers, over one button that opens the picked spacecraft's work.
* :class:`SpacecraftPicker`: the spacecraft a page (or a whole workspace,
  in its header: :meth:`.workspace_area.Workspace.add_header`) is about.
* :class:`BorrowedSectionPage`: a section of a spacecraft's scenario form
  ("Thermal model", "Power", ...) shown here, not copied. The section's
  widgets move in while the page shows (:mod:`gui.shared_tab`) and go back
  to the form when another area shows, so there is one editor and its edits
  go through the scenario as before (Undo, the Problems panel).
* :class:`GroupPlotsPage`: the Results Plots view, moved in, with its plot
  catalog showing the workspace's groups of ``plot_categories.PLOT_GROUPS``
  only (:func:`share_plots`). No new plotting code.
* :class:`EventsPage`: the run's events of some kinds only: a Timeline of
  their own, made the first time the page shows; :meth:`EventsPage.follow`
  keeps it on the Timeline area's run.

Wave 3 adds what the subject pages share:

* :class:`SectionBorrower`: a workspace's borrowed sections on one
  spacecraft, bound while shown and given back when another area shows.
* :class:`SubjectResultsPage`: a workspace's Results, its plots and its
  events as tabs under links to the run's other views;
  :func:`add_plots_page` gives it a place for the shared Plots view.
"""

from __future__ import annotations

import weakref
from collections.abc import Callable, Iterable, Sequence

import shiboken6
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QStackedWidget, QTabWidget, QVBoxLayout, QWidget

from .data_table import DataTable, Row
from .shared_tab import SharedTab
from .theme import SPACE, set_role
from .widgets import ComboBox, EmptyState, TabWidget, set_off_reason

# The state words of an Overview row, as the Thermal area has them.
NEEDS_FULL_ATTITUDE = "Needs Full attitude"
NO_SPACECRAFT = "The scenario has no spacecraft. Add one in Scenario › Spacecraft."


def _alive(widget) -> bool:
    """A Qt object whose C++ side still exists."""
    return widget is not None and shiboken6.isValid(widget)


def state_row(name: str, state: str, columns: int, tip: str = "") -> Row:
    """An Overview row that has only a state to show (no model, needs Full
    attitude): the spacecraft's name, ``state`` muted, with ``tip`` as its
    tooltip, and ``columns`` columns in all."""
    return Row([name, state] + [""] * (columns - 2), tooltips={1: tip} if tip else {}, muted=frozenset({1}))


def orbit_only(scenario) -> bool:
    """The scenario simulates no attitude (an Overview's "Needs Full attitude")."""
    return getattr(scenario, "simulation_mode", "") == "orbit_only"


class OverviewPage(QWidget):
    """A workspace's Overview: ``intro`` over the command row, whose
    ``open_button`` (``button_text``) asks to open the picked spacecraft's
    work (:attr:`open_requested`), over a table with a row per spacecraft
    from ``rows(scenario)`` under ``headers`` (``numeric``: the right-aligned
    columns). ``open_tip(name)``: the button's tooltip for spacecraft
    ``name``. A double click opens too."""

    open_requested = Signal(str)  # a spacecraft's name

    def __init__(self, intro: str, button_text: str, headers: Sequence[str], rows: Callable[[object], list[Row]],
                 numeric: Iterable[int] = (), open_tip: Callable[[str], str] | None = None,
                 empty_text: str = NO_SPACECRAFT, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._headers = tuple(headers)
        self._rows = rows
        self._numeric = tuple(numeric)
        self._open_tip = open_tip
        self._names: list[str] = []
        layout = QVBoxLayout(self)
        self.intro_label = QLabel(intro)
        self.intro_label.setWordWrap(True)
        set_role(self.intro_label, tone="secondary")
        layout.addWidget(self.intro_label)
        self.commands = QHBoxLayout()
        self.open_button = QPushButton(button_text)
        self.open_button.clicked.connect(self._on_open)
        self.commands.addWidget(self.open_button)
        self.commands.addStretch(1)
        layout.addLayout(self.commands)
        self.table = DataTable(empty_text)
        self.table.set_single_pick()
        self.table.row_chosen.connect(self._refresh_open)
        self.table.view.doubleClicked.connect(self._on_open)
        layout.addWidget(self.table, 1)
        self.set_scenario(None)

    def set_scenario(self, scenario) -> None:
        """The scenario shown (None: none, or one that does not validate).
        The spacecraft picked stays picked when it is still there."""
        picked = self.picked()
        self._names = [sc.name for sc in scenario.spacecraft] if scenario is not None else []
        self.table.set_table(self._headers, self._rows(scenario), numeric=self._numeric)
        if self._names:
            self.pick(picked if picked in self._names else self._names[0])
        self._refresh_open()

    def names(self) -> list[str]:
        return list(self._names)

    def picked(self) -> str | None:
        row = self.table.chosen_row()
        return self._names[row] if row is not None and row < len(self._names) else None

    def pick(self, name: str) -> None:
        if name in self._names:
            self.table.view.selectRow(self._names.index(name))

    def _refresh_open(self, *_args) -> None:
        set_off_reason(self.open_button, self.picked() is not None,
                       "Off: pick a spacecraft in the table." if self._names else "Off: the scenario has no spacecraft.")
        if self.open_button.isEnabled() and self._open_tip is not None:
            self.open_button.setToolTip(self._open_tip(self.picked()))

    def _on_open(self, *_args) -> None:
        name = self.picked()
        if name is not None:
            self.open_requested.emit(name)


class SpacecraftPicker(QWidget):
    """"Spacecraft" and a list of the scenario's spacecraft. Off, with the
    reason, while there is one or none. :attr:`picked_changed` says when
    the spacecraft picked changes, by the user or because the list did."""

    picked_changed = Signal(str)

    def __init__(self, tip: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._names: list[str] = []
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACE["sm"])
        self.label = QLabel("Spacecraft")
        row.addWidget(self.label)
        self.combo = ComboBox()
        self.combo.setSizeAdjustPolicy(ComboBox.SizeAdjustPolicy.AdjustToContents)
        self.combo.setAccessibleName("Spacecraft")  # what a screen reader says (X-1: the Budgets picker had one)
        if tip:
            self.combo.setToolTip(tip)
        self.label.setBuddy(self.combo)
        self.combo.currentTextChanged.connect(self.picked_changed)
        row.addWidget(self.combo)
        row.addStretch(1)
        self.set_names([])

    def set_names(self, names: list[str]) -> None:
        """The scenario's spacecraft; the one picked stays when it is there
        (renamed: the one at its place). :attr:`picked_changed` when the
        spacecraft picked changed."""
        if self.update_names(names):
            self.picked_changed.emit(self.picked())

    def update_names(self, names: list[str]) -> bool:
        """As :meth:`set_names`, without the signal: True when the spacecraft
        picked changed (or the list was filled for the first time)."""
        picked, old = self.picked(), self._names
        if names == old and self.combo.property("sms_own_tip") is not None:
            return False
        if picked not in names and picked in old and len(names) == len(old):
            picked = names[old.index(picked)]
        self._names = list(names)
        combo = self.combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(names)
        if names:
            combo.setCurrentIndex(names.index(picked) if picked in names else 0)
        combo.blockSignals(False)
        set_off_reason(combo, len(names) > 1, "The scenario has one spacecraft." if names else
                       "Off: the scenario has no spacecraft.")
        return self.picked() != picked or not old

    def names(self) -> list[str]:
        return list(self._names)

    def picked(self) -> str:
        return self.combo.currentText()

    def pick(self, name: str) -> None:
        if name in self._names:
            self.combo.setCurrentIndex(self._names.index(name))


class BorrowedSectionPage(QWidget):
    """Section ``section`` (a tab title of a spacecraft's scenario form,
    such as "Thermal model") of the picked spacecraft, shown here.

    ``holder`` is the place, without a tab bar, where the section shows;
    :meth:`bind` moves it in, :meth:`release` back to its form (call it when
    another area shows: the Scenario Editor and the Problems panel find it
    there). :meth:`set_form_provider` gives the forms: ``provider(name)`` is
    spacecraft ``name``'s live form with the section built (it has
    ``tabs``, a tab widget with the section's tab). A form built again (an
    edit made outside it, Undo) is a new one: its section here goes with
    the old one, and :attr:`form_gone` says so.

    ``picker``: a :class:`SpacecraftPicker` the page follows (the
    workspace's own, in its header); None makes one in the page's own
    header row (:attr:`header`). The empty state says there is no
    spacecraft; its button (``empty_state.button``) is for the workspace to
    connect."""

    spacecraft_picked = Signal(str)
    bound = Signal(object)  # a new binding: the form whose section shows here
    released = Signal()  # the binding ended (release with forget)
    form_gone = Signal()  # the bound form was deleted: bind again when the page shows
    moved = Signal()  # the section moved in or out (SharedTab.moved)

    def __init__(self, section: str, picker: SpacecraftPicker | None = None, tip: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.section = section
        self._provider: Callable[[str], object] | None = None
        self._share: SharedTab | None = None
        self._form = None
        self._token = 0  # counts the bindings: a form deleted after its binding ended is not ours
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        self.header = QHBoxLayout()
        self.header.setSpacing(SPACE["sm"])
        self.own_picker = picker is None
        self.picker = picker if picker is not None else SpacecraftPicker(tip)
        if self.own_picker:
            self.header.addWidget(self.picker)
        else:  # the picker is in the area's header: the row says what the page is, so it starts at the inset
            self.note_label = QLabel(f"The {section} section of the spacecraft's form: an edit here is an edit "
                                     "of the scenario.")
            set_role(self.note_label, tone="secondary")
            self.header.addWidget(self.note_label)
        self.header.addStretch(1)
        layout.addLayout(self.header)
        self.stack = QStackedWidget()
        self.empty_state = EmptyState("No spacecraft", f"Add a spacecraft in Scenario › Spacecraft, then edit its "
                                      f"{section[:1].lower()}{section[1:]} here.", "Add a spacecraft")
        self.empty_state.button.setToolTip("Scenario › Spacecraft: add one there")
        self.stack.addWidget(self.empty_state)
        self.holder = TabWidget()
        self.holder.setObjectName("borrowedSectionHolder")
        self.holder.tabBar().hide()  # one page: the list names its tabs
        self.holder.setDocumentMode(True)
        self.stack.addWidget(self.holder)
        layout.addWidget(self.stack, 1)
        self.picker.picked_changed.connect(self.spacecraft_picked)
        self.show_editor(False)

    # -- the spacecraft --------------------------------------------------------------------------------------------

    def set_names(self, names: list[str]) -> None:
        """The scenario's spacecraft (see :meth:`SpacecraftPicker.set_names`)."""
        shown = self.stack.currentWidget() is self.holder
        changed = self.picker.update_names(names)
        self.show_editor(bool(names) and shown)
        if changed:
            self.picker.picked_changed.emit(self.picker.picked())

    def names(self) -> list[str]:
        return self.picker.names()

    def picked(self) -> str:
        return self.picker.picked()

    def pick(self, name: str) -> None:
        self.picker.pick(name)

    def show_editor(self, shown: bool) -> None:
        """The section, or the empty state that says there is no spacecraft."""
        self.stack.setCurrentWidget(self.holder if shown and self.names() else self.empty_state)

    # -- the binding ------------------------------------------------------------------------------------------------

    def set_form_provider(self, provider: Callable[[str], object] | None) -> None:
        self._provider = provider

    def form(self):
        """The spacecraft form whose section shows here, or None."""
        return self._form if self._share is not None else None

    def share(self) -> SharedTab | None:
        return self._share

    def bind(self) -> bool:
        """Show the picked spacecraft's section here; False (and the empty
        state) when there is none. :attr:`bound` says when the binding is a
        new one, a new form's."""
        name = self.picked()
        form = self._provider(name) if self._provider is not None and name else None
        if form is not None and form is self._form and self._share is not None:
            self._share.move_to(self.holder)
            self.show_editor(True)
            return True
        self.release(forget=True)
        tabs = getattr(form, "tabs", None)
        index = next((i for i in range(tabs.count()) if tabs.tabText(i) == self.section), -1) if tabs else -1
        if index < 0:
            self.show_editor(False)
            return False
        share = SharedTab(tabs.widget(index), self.section, [(tabs, index), (self.holder, 0)], parent=self)
        share.moved.connect(self.moved)
        self._token += 1
        token, me = self._token, weakref.ref(self)
        form.destroyed.connect(lambda *_args: _alive(me()) and me()._on_form_destroyed(token))
        self._form, self._share = form, share
        share.move_to(self.holder)
        self.show_editor(True)
        self.bound.emit(form)
        return True

    def release(self, forget: bool = False) -> None:
        """The section back in its spacecraft form; ``forget``: and end the
        binding."""
        share, form = self._share, self._form
        if share is None:
            return
        if form is not None and shiboken6.isValid(form):
            share.move_to(form.tabs)
        if forget:
            share.forget()
            share.deleteLater()
            self._share = self._form = None
            self._token += 1
            self.released.emit()

    def _on_form_destroyed(self, token: int) -> None:
        """The bound form is being deleted: the section here was its own and
        goes too; the new form's comes with the next :meth:`bind`."""
        if token != self._token or not _alive(self.holder):
            return  # not ours, or the window is being deleted
        share, holder = self._share, self.holder
        self._share = self._form = None
        self._token += 1
        if _alive(share):
            page = share.widget
            share.forget(only=holder)
            if shiboken6.isValid(page) and holder.indexOf(page) >= 0:
                holder.removeTab(holder.indexOf(page))
                page.deleteLater()
            share.deleteLater()
        self.form_gone.emit()


class SectionBorrower(QObject):
    """The borrowed sections of one workspace (a :class:`BorrowedSectionPage`
    each, added with :meth:`add`), kept on one spacecraft: picking it on
    one page picks it on the others.

    The page shown binds its section (moves it in) right after it shows;
    :meth:`on_area_changed` gives them all back to their forms when another
    area shows, so the Scenario Editor and the Problems panel find them
    there. A form built again (an edit made outside it, Undo) binds again
    while its page shows. ``area_id``: the workspace's rail area.
    :meth:`set_form_provider` gives the forms: ``provider(name, section)``
    is spacecraft ``name``'s live form with ``section`` built
    (``ScenarioEditorWidget.section_form``)."""

    def __init__(self, workspace, area_id: str, parent: QObject | None = None) -> None:
        super().__init__(parent if parent is not None else workspace)
        self.workspace = workspace
        self.area_id = area_id
        self.pages: list[BorrowedSectionPage] = []
        self._provider: Callable[[str, str], object] | None = None
        self._syncing = False
        self._in_area = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(0)  # [ms] after the show: Qt must not move a page while it shows it
        self._timer.timeout.connect(self.bind_shown)
        workspace.page_shown.connect(self._on_page_shown)

    def add(self, page: BorrowedSectionPage) -> BorrowedSectionPage:
        """``page`` borrows its section through this borrower."""
        self.pages.append(page)
        page.set_form_provider(_SectionForms(self, page.section))
        page.spacecraft_picked.connect(self._on_picked)
        page.form_gone.connect(self._timer.start)
        page.moved.connect(self.workspace.refresh_tab_bars)
        if len(self.pages) > 1:
            page.set_names(self.pages[0].names())
            page.pick(self.pages[0].picked())
        return page

    def set_form_provider(self, provider: Callable[[str, str], object] | None) -> None:
        self._provider = provider

    def form(self, name: str, section: str):
        """Spacecraft ``name``'s form with ``section`` built, or None."""
        return self._provider(name, section) if self._provider is not None and name else None

    def set_names(self, names: list[str]) -> None:
        """The scenario's spacecraft, on every page."""
        for page in self.pages:
            page.set_names(names)

    def picked(self) -> str:
        return self.pages[0].picked() if self.pages else ""

    def pick(self, name: str) -> None:
        for page in self.pages:
            page.pick(name)

    def show(self, page: BorrowedSectionPage, name: str = "") -> None:
        """``page`` for spacecraft ``name`` (the one picked when empty)."""
        if name:
            self.pick(name)
        self.workspace.show_page(page)
        self._timer.start()

    def _on_picked(self, name: str) -> None:
        if self._syncing:
            return
        self._syncing = True
        try:
            for page in self.pages:
                if page.picked() != name:
                    page.pick(name)
        finally:
            self._syncing = False
        for page in self.pages:
            if page.form() is not None:
                page.release(forget=True)  # the other spacecraft's section: back to its own form
        if self._in_area or self.workspace.current_page() in self.pages:
            self._timer.start()  # the page shown binds the new spacecraft's

    def _on_page_shown(self, page) -> None:
        if page in self.pages:
            self._timer.start()

    def bind_shown(self) -> None:
        """The page shown shows its section (when it is a borrowed one)."""
        page = self.workspace.current_page()
        if page in self.pages and _alive(page):
            page.bind()
            self.workspace.refresh_tab_bars()

    def on_area_changed(self, area_id: str) -> None:
        """The rail shows ``area_id``: this workspace's binds the page shown;
        another gives every section back to its form."""
        self._in_area = area_id == self.area_id
        if self._in_area:
            self._timer.start()
        else:
            self._timer.stop()
            self.release_all()

    def release_all(self, forget: bool = False) -> None:
        for page in self.pages:
            if _alive(page):
                page.release(forget)


class _SectionForms:
    """``provider(name)`` of a :class:`BorrowedSectionPage`: its borrower's
    form of ``section`` (an object, not a closure over the page, which would
    keep it alive in a reference cycle)."""

    def __init__(self, borrower: SectionBorrower, section: str) -> None:
        self._borrower = weakref.ref(borrower)
        self.section = section

    def __call__(self, name: str):
        borrower = self._borrower()
        return borrower.form(name, self.section) if borrower is not None else None


# -- plots and events of a workspace's subject ----------------------------------------------------------------------


class GroupPlotsPage(QWidget):
    """A place for the Results Plots view (:func:`share_plots`) that shows
    the plots of ``groups`` (of ``plot_categories.PLOT_GROUPS``) only:
    ``holder`` holds the view while this page shows."""

    def __init__(self, groups: Sequence[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from ..plot_categories import PLOT_GROUPS

        unknown = [group for group in groups if group not in PLOT_GROUPS]
        if unknown:
            raise ValueError(f"not plot groups: {unknown}")
        self.groups = tuple(groups)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.holder = TabWidget()
        self.holder.setObjectName("groupPlotsHolder")
        self.holder.tabBar().hide()  # one page: the list names it
        self.holder.setDocumentMode(True)
        layout.addWidget(self.holder, 1)

    def holds(self, view: QWidget) -> bool:
        return _alive(view) and self.holder.indexOf(view) >= 0


def share_plots(view: QWidget, title: str, home: tuple[QTabWidget, int], pages: Sequence[GroupPlotsPage],
                breakouts=None, view_id: str = "", parent: QObject | None = None) -> SharedTab:
    """The Plots view ``view`` (a tab titled ``title`` of ``home``, the
    Results tabs and its index) also shown by each of ``pages``: it moves to
    the page shown (:class:`.shared_tab.SharedTab`). While it is on a page
    its catalog shows that page's groups only (``view.set_plot_groups``);
    back home, every group."""
    places = [home] + [(page.holder, 0) for page in pages]
    share = SharedTab(view, title, places, breakouts, view_id, parent)
    share.plot_pages = list(pages)  # add_plots_page adds more

    def follow() -> None:
        if not _alive(view):
            return
        page = next((page for page in share.plot_pages if _alive(page) and page.holds(view)), None)
        view.set_plot_groups(page.groups if page is not None else None)

    share.moved.connect(follow)
    return share


def add_plots_page(share: SharedTab, page: GroupPlotsPage) -> None:
    """One more page for the Plots view of :func:`share_plots` (a
    workspace built after the sharing began)."""
    share.add_place(page.holder, 0)
    share.plot_pages.append(page)


class EventsPage(QWidget):
    """The run's events of ``kinds`` (of ``engine.events``' kinds) only: a
    Timeline (:class:`.event_timeline_widget.EventTimelineWidget`) of its
    own, made the first time the page shows, so a workspace that is never
    opened costs nothing. :meth:`set_result`, :meth:`set_extra_events` and
    :meth:`set_time_cursor` take what the Timeline area takes."""

    calculation_requested = Signal(object)  # the Timeline's
    run_requested = Signal()  # the Timeline's empty state's Run

    def __init__(self, kinds: Sequence[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from ..engine import events as event_model

        known = (event_model.KINDS + event_model.MODEL_KINDS + event_model.THERMAL_KINDS + event_model.PLAN_KINDS)
        unknown = [kind for kind in kinds if kind not in known]
        if unknown:
            raise ValueError(f"not event kinds: {unknown}")
        self.kinds = tuple(kinds)
        self.timeline = None  # made when first shown
        self._result, self._epoch_utc = None, None
        self._extra: dict[str, list] = {}
        self._cursor = None
        self._source = None  # follow(): the Timeline whose run this page shows
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)

    def set_result(self, result, epoch_utc: str | None = None) -> None:
        self._result, self._epoch_utc = result, epoch_utc
        self._extra = {}
        if self.timeline is not None:
            self.timeline.set_result(result, epoch_utc)

    def set_extra_events(self, events: list, source: str = "thermal") -> None:
        self._extra[source] = list(events)
        if self.timeline is not None:
            self.timeline.set_extra_events(events, source)

    def set_time_cursor(self, cursor) -> None:
        self._cursor = cursor
        if self.timeline is not None:
            self.timeline.set_time_cursor(cursor)

    def follow(self, timeline) -> None:
        """Show the run of ``timeline`` (the Timeline area's
        :class:`.event_timeline_widget.EventTimelineWidget`) and its added
        events, read each time the page shows: the window feeds the
        Timeline, and this page needs no hook of its own."""
        self._source = timeline
        if self.isVisible():
            self.sync()

    def sync(self) -> None:
        """The followed Timeline's run and added events, when they changed."""
        source = self._source
        if source is None or not _alive(source):
            return
        result, epoch_utc, extra = source.shown_run()
        if result is not self._result or epoch_utc != self._epoch_utc:
            self.set_result(result, epoch_utc)
        for name, events in extra.items():
            if self._extra.get(name) != events:
                self.set_extra_events(events, name)
        for name in [name for name in self._extra if name not in extra]:
            self.set_extra_events([], name)

    def ensure_timeline(self):
        """The page's Timeline, made now when it was not."""
        if self.timeline is None:
            from .event_timeline_widget import EventTimelineWidget

            timeline = EventTimelineWidget(kinds=self.kinds)
            timeline.layout().setContentsMargins(0, 0, 0, 0)
            timeline.calculation_requested.connect(self.calculation_requested)
            timeline.run_requested.connect(self.run_requested)
            self._layout.addWidget(timeline)
            self.timeline = timeline
            timeline.set_result(self._result, self._epoch_utc)
            for source, events in self._extra.items():
                timeline.set_extra_events(events, source)
            if self._cursor is not None:
                timeline.set_time_cursor(self._cursor)
        return self.timeline

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        # After the show, so a page picked in the list shows at once and fills right after.
        QTimer.singleShot(0, self, self._on_shown)

    def _on_shown(self) -> None:
        self.sync()
        self.ensure_timeline()


class SubjectResultsPage(QWidget):
    """A workspace's Results: its subject's plots (:class:`GroupPlotsPage`
    of ``groups``) and events (:class:`EventsPage` of ``kinds``), a tab
    each (``tabs``: the list names them, with :meth:`.workspace_area.Workspace.add_tabs_page`),
    under a row of links to the run's other views (:meth:`add_link`).
    ``kinds`` empty: no Events tab."""

    PLOTS, EVENTS = "Plots", "Events"

    def __init__(self, groups: Sequence[str], kinds: Sequence[str] = (), intro: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        self.links = QHBoxLayout()
        self.links.setSpacing(SPACE["sm"])
        self.intro_label = QLabel(intro)
        self.intro_label.setWordWrap(True)
        set_role(self.intro_label, tone="secondary")
        self.links.addWidget(self.intro_label, 1)
        layout.addLayout(self.links)  # parent it first: shown parentless it would be a window
        self.intro_label.setVisible(bool(intro))
        self.tabs = TabWidget()
        self.tabs.setDocumentMode(True)
        self.plots_page = GroupPlotsPage(groups)
        self.tabs.addTab(self.plots_page, self.PLOTS)
        self.events_page = EventsPage(kinds) if kinds else None
        if self.events_page is not None:
            self.tabs.addTab(self.events_page, self.EVENTS)
        layout.addWidget(self.tabs, 1)

    def keys(self) -> list[str]:
        """The tabs' titles, for the list's nodes."""
        return [self.tabs.tabText(i) for i in range(self.tabs.count())]

    def add_link(self, text: str, tip: str, slot) -> QPushButton:
        """A button in the links row that opens another view (``slot``)."""
        button = QPushButton(text)
        button.setToolTip(tip)
        button.clicked.connect(slot)
        self.links.addWidget(button)
        return button

    def add_tab(self, widget: QWidget, title: str) -> int:
        """One more tab (a moved results table), after the others."""
        return self.tabs.addTab(widget, title)
