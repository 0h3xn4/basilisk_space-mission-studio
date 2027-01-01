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

"""The window's navigation (UI overhaul plan §5.1): a rail of areas on the
left and the area shown beside it.

* :class:`NavRail`: one button per area, icon and label, collapsible to
  icons only. Settings and Help sit at its bottom.
* :class:`AreaPage`: an area's page, a header (its title and the
  commands of the area, one height in every area) over the screen it
  hosts, whose pages start their content at one inset
  (:func:`inset_page`, ``theme.PAGE_INSET``).
* :class:`AreaStack`: the pages, one shown at a time.
* :class:`Shell`: the rail and the stack. :meth:`Shell.register` adds an
  area, so a later area (Operations) is one more call, with no change to
  the shell.
* :data:`RAIL_AREAS`: the rail's areas in the order of the work, each with
  its icon, name and shortcut (workspaces review 2026-12, slice W0-2): one
  table, which the window, the Go menu and the tests read.

The shell only shows and switches; the window decides what each area
holds (``MainWindow``).
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .theme import AREA_HEADER_HEIGHT, ICON_SIZE, PAGE_INSET, PAGE_SCROLL_MIN, SPACE, icon, set_role
from .widgets import connect_while_alive, layout_item_widgets


def page_body(page: QWidget) -> QWidget:
    """The widget whose layout holds ``page``'s content: a scroll area's
    widget (its scroll bar stays at the page's edge), else the page."""
    if isinstance(page, QScrollArea) and page.widget() is not None:
        return page.widget()
    return page


# A page whose form scrolls itself (an embedded editor): it puts the inset
# inside its own scroll areas, so their scroll bars stay at the page's edge.
INSET_INSIDE = "insetInside"


def inset_page(page: QWidget) -> QWidget:
    """``page``'s content at ``theme.PAGE_INSET`` from the page's edges (UI
    audit UI-16): the one inset of every page of every area, as the area
    header's title is inset. A page draws no margin of its own around its
    content; the area gives it this one. A page marked :data:`INSET_INSIDE`
    applies it itself. Returns ``page``."""
    if page.property(INSET_INSIDE):
        return page
    layout = page_body(page).layout()
    if layout is not None:
        layout.setContentsMargins(PAGE_INSET, PAGE_INSET, PAGE_INSET, PAGE_INSET)
    return page


def inset_stack(stack: QStackedWidget) -> None:
    """Every page of ``stack`` at the page inset, the pages added later too."""
    for index in range(stack.count()):
        inset_page(stack.widget(index))
    stack.widgetAdded.connect(lambda index, stack=stack: inset_page(stack.widget(index)))


@dataclass(frozen=True)
class RailSlot:
    """One area of :data:`RAIL_AREAS`: what the rail, the Go menu and the
    command palette show for it."""

    id: str
    icon: str  # a bundled Lucide icon
    label: str  # the rail's name, short (the rail is as wide as its longest name)
    keys: str  # the shortcut of its Go command
    title: str = ""  # the area's header and Go command, when longer than ``label``
    keywords: tuple[str, ...] = ()  # the palette's other words for it (Go to > ...)
    # Registered by its workspace once that is built (MainWindow.add_workspace_area), not with the
    # other areas: the five subject workspaces of the workspaces review come one slice at a time.
    later: bool = False

    @property
    def name(self) -> str:
        """The area's full name: its header, "Go to <name>"."""
        return self.title or self.label


# The top of the rail in the order of the work (workspaces review 2026-12, §6, decision D-2): the run
# itself, then the subject workspaces, then the cross-cutting views. Settings and Help sit at the
# bottom (MainWindow). Ctrl+1 to Ctrl+9 keep the areas they had (decision WSK-2); the subject
# workspaces take Ctrl+Shift+2 to Ctrl+Shift+5, in rail order, and Spacecraft model takes Ctrl+5, the
# Budgets area's key: slice X-1 folded that area in, its pages now in the workspaces (decision X1-2).
# "Exports", not "Reports": the area lists where each export is made (audit 2026-12 UX-12); its id stays.
RAIL_AREAS: tuple[RailSlot, ...] = (
    RailSlot("home", "house", "Home", "Ctrl+1"),
    RailSlot("scenario", "file-text", "Scenario", "Ctrl+2"),
    RailSlot("run", "play", "Run", "Ctrl+3"),
    RailSlot("results", "chart-line", "Results", "Ctrl+4"),
    RailSlot("model", "box", "Model", "Ctrl+5", title="Spacecraft model",
             keywords=("3D model", "mass properties", "parts", "equipment list", "mass budget", "budgets"),
             later=True),
    RailSlot("orbit", "orbit", "Orbit", "Ctrl+Shift+2", title="Orbit and lifetime",
             keywords=("lifetime", "deorbit", "constellation", "formation", "delta-v", "propellant"), later=True),
    RailSlot("attitude", "rotate-3d", "Attitude", "Ctrl+Shift+3", title="Attitude and pointing",
             keywords=("pointing", "ADCS", "control gains", "actuators", "sensors"), later=True),
    RailSlot("power", "zap", "Power", "Ctrl+Shift+4",
             keywords=("solar arrays", "battery", "energy balance", "power modes", "power budget"), later=True),
    RailSlot("comms", "satellite-dish", "Comms", "Ctrl+Shift+5", title="Communications",
             keywords=("link budget", "ground stations", "links", "data volume", "RF"), later=True),
    RailSlot("thermal", "thermometer", "Thermal", "Ctrl+8",
             keywords=("temperatures", "heaters", "radiators", "thermal model")),
    RailSlot("software", "cpu", "Software", "Ctrl+9",
             keywords=("flight software", "FSW", "SIL", "firmware", "software in the loop")),
    RailSlot("timeline", "chart-gantt", "Timeline", "Ctrl+6", keywords=("events",)),
    RailSlot("reports", "file-output", "Exports", "Ctrl+7"),
)


def rail_slot(area_id: str) -> RailSlot:
    """The :data:`RAIL_AREAS` entry of ``area_id``."""
    return next(slot for slot in RAIL_AREAS if slot.id == area_id)


def rail_order(area_id: str) -> int:
    """``area_id``'s place on the rail (its index in :data:`RAIL_AREAS`)."""
    return next(index for index, slot in enumerate(RAIL_AREAS) if slot.id == area_id)


@dataclass
class Area:
    """One area of the rail."""

    id: str
    label: str
    icon: str  # a bundled Lucide icon
    order: int
    page: AreaPage | None  # None: a button that runs ``action`` instead of showing a page (Help)
    bottom: bool = False  # pinned at the rail's bottom (Settings, Help)
    action: QAction | None = None
    title: str = ""  # the full name, when longer than ``label`` ("Spacecraft model" for "Model")

    @property
    def name(self) -> str:
        """The area's full name: its header, its breadcrumb, "Go to <name>"."""
        return self.title or self.label


class AreaPage(QWidget):
    """An area's page: a header with the title and the area's commands,
    over ``content``, the screen it hosts unchanged. With an empty state
    (:meth:`set_empty_state`) the page can show that instead of its
    commands and content (:meth:`show_empty`): the area while no scenario
    is open.

    The header (``title_bar``) is always shown, with the area's title, and
    has one height in every area (``theme.AREA_HEADER_HEIGHT``), so the
    tab rows under it start at one height (UI audit UI-17). The commands
    (``header``) are one row beside the title. When the row has no room
    for their names, the buttons show their icons only (``squeezed``),
    each with its name as tooltip and accessible name; the names come back
    when there is room.

    Its pages start their content at one inset (``theme.PAGE_INSET``; UI
    audit UI-16): each tab of a tabbed area, the area itself when it has no
    tabs, or the pages a screen names with ``inset_pages()`` (the Scenario
    tree's pages and the JSON page). The tab rows and the Scenario tree
    stay flush with the page's edges.

    ``content`` None: the screen comes later (:meth:`set_content`). The
    window then shows Home before it builds the other areas' screens
    (start-up review 2026-12, START-1)."""

    def __init__(self, area_id: str, title: str, content: QWidget | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.area_id = area_id
        self.title = title
        self.content: QWidget | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.title_bar = QFrame()
        self.title_bar.setObjectName("areaHeader")
        self.title_bar.setFixedHeight(AREA_HEADER_HEIGHT)
        bar_layout = QHBoxLayout(self.title_bar)
        bar_layout.setContentsMargins(SPACE["lg"], 0, SPACE["lg"], 0)
        bar_layout.setSpacing(SPACE["md"])
        self.title_label = set_role(QLabel(title), role="page-title")
        bar_layout.addWidget(self.title_label, 0, Qt.AlignmentFlag.AlignVCenter)
        # The commands: one row, never taller than the header, never holding the window wider.
        self.header = QWidget()
        self.header.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self._buttons_layout = QHBoxLayout(self.header)
        self._buttons_layout.setContentsMargins(0, 0, 0, 0)
        self._buttons_layout.setSpacing(SPACE["xs"])
        self._buttons_layout.addStretch(1)
        bar_layout.addWidget(self.header, 1, Qt.AlignmentFlag.AlignVCenter)
        self.buttons: dict[QAction, QToolButton] = {}
        self._has_commands = False  # the commands show once there is one
        self.header.setVisible(False)
        self.squeezed = False
        layout.addWidget(self.title_bar)
        # The content scrolls when the window is smaller than it needs (audit 2026-12 VC-01): at UI scale
        # 150 % a 1280 x 720 screen is 853 x 480 logical pixels, and the area stack, as large as its largest
        # page, made the main window larger than the screen. A holder keeps the content in a layout, so a
        # view can still move to its own window (gui.breakout).
        self.scroll = PageScroll()
        layout.addWidget(self.scroll, 1)
        holder = QWidget()
        self._holder_layout = QVBoxLayout(holder)
        self._holder_layout.setContentsMargins(0, 0, 0, 0)
        self.scroll.setWidget(holder)
        self.empty_state: QWidget | None = None
        self.showing_empty = False
        if content is not None:
            self.set_content(content)

    def set_content(self, content: QWidget) -> None:
        """Put the screen the page hosts in it, once.

        The content last, into a parent already in place: a reparent walks the whole content (its fonts,
        palettes and style), so content that moved holder > scroll > page > stack was walked four times
        at start-up, about 1 s of the window's 2.5 s (home screen review 2026-12, HOME-9)."""
        if self.content is not None:
            raise ValueError(f"the {self.area_id!r} page has its content already")
        if self.showing_empty:
            content.setVisible(False)  # as show_empty() would have hidden it
        self.content = content
        self._holder_layout.addWidget(content)
        self._inset_content()

    def hasHeightForWidth(self) -> bool:  # noqa: N802 -- Qt API name
        """False: the page fills the area stack, so its height never
        follows its width, and the main window ignores a height for width
        anyway. Its own layout still gives its labels their wrapped height.

        When a page said True (a word-wrapped label anywhere in it, such
        as the Equipment page's note), Qt's stacked layout asked every
        area's page, shown or hidden, for its height at each show (SRelD
        K-40): the Budgets area took 8 to 11 ms to show on Linux (50 to
        81 ms on the Windows CI runner) instead of under 1 ms."""
        return False

    def event(self, event) -> bool:
        """A hidden page tells the area stack that its layout changed.

        The stack is as wide as its widest page, the hidden pages too
        (``QStackedLayout.minimumSize``), but Qt ignores
        ``updateGeometry()`` from a hidden widget. A hidden page that
        became wider (the Timeline page's row of filters, once a scenario
        is open) left the window laid out for the old width, with the
        stack narrower than its own minimum, until another change laid the
        window out again: the Inspector then became narrower at a random
        moment. Qt still sends the hidden page its layout request; the page
        now passes it to the stack, so the window lays out again at once.
        Nothing asks the page its height for a width (K-40)."""
        if event.type() == QEvent.Type.LayoutRequest and self.isHidden():
            stack = self.parentWidget()
            if stack is not None:
                stack.updateGeometry()
        return super().event(event)

    def _inset_content(self) -> None:
        content = self.content
        if isinstance(content, QTabWidget):
            stack = content.findChild(QStackedWidget, "qt_tabwidget_stackedwidget")
            if stack is not None:
                inset_stack(stack)
        elif hasattr(content, "inset_pages"):
            content.inset_pages()
        else:
            inset_page(content)

    def add_command(self, action: QAction) -> QToolButton:
        """A button for ``action`` in the header: its text, icon and
        enabled state follow the action. It is secondary: the one accent
        is the top bar's Run (UI audit UI-03); its edge and surface show it
        is a button, not a line of text (``variant="secondary"``, UI-11)."""
        button = set_role(QToolButton(), variant="secondary")
        button.setDefaultAction(action)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly if self.squeezed
                                  else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        button.setAccessibleName(action.text().replace("&", ""))
        self._add(button)
        self.buttons[action] = button
        return button

    def add_widget(self, widget: QWidget) -> None:
        """A control of the area's own in the header (the run mode button)."""
        self._add(widget)

    def _add(self, widget: QWidget) -> None:
        self._buttons_layout.insertWidget(self._buttons_layout.count() - 1, widget, 0,
                                          Qt.AlignmentFlag.AlignVCenter)
        self._has_commands = True
        self.header.setVisible(not self.showing_empty)
        self._fit_commands()

    def set_empty_state(self, widget: QWidget) -> None:
        """``widget``: what the page shows instead of its commands and
        content while :meth:`show_empty` says so."""
        self.empty_state = widget
        self.layout().addWidget(widget, 1)
        widget.setVisible(self.showing_empty)

    def show_empty(self, empty: bool) -> None:
        """The empty state (``empty``, when the page has one) or the
        commands and content; the title stays."""
        self.showing_empty = empty and self.empty_state is not None
        self.header.setVisible(self._has_commands and not self.showing_empty)
        if self.content is not None:  # None: the screen comes later (set_content)
            self.content.setVisible(not self.showing_empty)
        self.scroll.setVisible(not self.showing_empty)
        if self.empty_state is not None:
            self.empty_state.setVisible(self.showing_empty)
        self._fit_commands()

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        self._fit_commands()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self._fit_commands()

    def _named_width(self) -> int:
        """The width the commands take with their names [px]."""
        layout = self._buttons_layout
        widgets = layout_item_widgets(layout)
        shown = [w for w in widgets if w is not None and not w.isHidden()]
        width = 0
        for widget in shown:
            if isinstance(widget, QToolButton) and widget in self.buttons.values():
                style = widget.toolButtonStyle()
                widget.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                width += widget.sizeHint().width()
                widget.setToolButtonStyle(style)
            else:
                width += widget.sizeHint().width()
        return width + layout.spacing() * max(len(shown) - 1, 0)

    def _fit_commands(self) -> None:
        """Icons only while the names do not fit the header's width; the
        names again once they fit."""
        if not self._has_commands or not self.isVisible():
            return
        margins = self.title_bar.layout().contentsMargins()
        room = (self.title_bar.width() - margins.left() - margins.right() - self.title_label.sizeHint().width()
                - self.title_bar.layout().spacing())
        squeezed = self._named_width() > room
        if squeezed == self.squeezed:
            return
        self.squeezed = squeezed
        for button in self.buttons.values():
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly if squeezed
                                      else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)


class PageScroll(QScrollArea):
    """An area page's content, scrolled when the window is smaller than the
    content needs (audit 2026-12 VC-01). It asks for the content's size,
    so a window with room shows the content as before; its minimum is at
    most :data:`theme.PAGE_SCROLL_MIN`, so the main window fits the screen
    at every UI scale whatever page it holds."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        widget = self.widget()
        return super().sizeHint() if widget is None else widget.sizeHint()

    def minimumSizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        widget = self.widget()
        if widget is None:
            return super().minimumSizeHint()
        return widget.minimumSizeHint().boundedTo(QSize(*PAGE_SCROLL_MIN))


class AreaStack(QStackedWidget):
    """The areas' pages; :meth:`MainWindow.show_view` walks up to it."""


class NavRail(QFrame):
    """The areas as buttons, top to bottom; the collapse button last."""

    area_chosen = Signal(str)
    collapsed_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("navRail")
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(SPACE["xs"], SPACE["sm"], SPACE["xs"], SPACE["sm"])
        self._layout.setSpacing(SPACE["xs"])
        self._top = QVBoxLayout()
        self._top.setSpacing(SPACE["xs"])
        self._bottom = QVBoxLayout()
        self._bottom.setSpacing(SPACE["xs"])
        self._layout.addLayout(self._top)
        self._layout.addStretch(1)
        self._layout.addLayout(self._bottom)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QToolButton] = {}
        self._labels: dict[str, str] = {}
        self._titles: dict[str, str] = {}  # the full name, for the tooltip ("Spacecraft model" for "Model")
        self._keys: dict[str, str] = {}
        self.collapse_button = QToolButton()
        self.collapse_button.setObjectName("railCollapseButton")
        self.collapse_button.setAutoRaise(True)
        self.collapse_button.clicked.connect(lambda: self.set_collapsed(not self.collapsed))
        self._layout.addWidget(self.collapse_button, 0, Qt.AlignmentFlag.AlignHCenter)
        self.collapsed = False
        # Icons only while the rail is too short for the names (a 720 px window with the Problems
        # panel open: eight areas and their names need about 580 px). Not the user's choice:
        # ``collapsed`` stays as it is, and the names come back when there is room.
        self.squeezed = False
        self._named_height = 0  # [px] the rail's height with the names, when it was squeezed
        # Lower buttons too while even the icons do not fit at their own height (LK-11: sixteen of
        # them need 667 px, a 1280 x 720 window has 610 px).
        self.compact = False
        self._icon_height = 0  # [px] the rail's height with its icons at their own height
        self._show_collapse_state()

    def add_area(self, area: Area, keys: str = "", index: int = -1, title: str = "") -> QToolButton:
        """A button for ``area`` at ``index`` of its group (top or bottom;
        last when -1); ``title``: its full name for the tooltip, when longer
        than its label."""
        button = QToolButton()
        button.setObjectName("railButton")
        button.setIcon(icon(area.icon, "text.secondary"))
        button.setIconSize(QSize(ICON_SIZE["rail"], ICON_SIZE["rail"]))
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._labels[area.id] = area.label
        self._titles[area.id] = title or area.label
        self._keys[area.id] = keys
        if area.page is not None:
            button.setCheckable(True)
            self.group.addButton(button)
            button.clicked.connect(lambda _checked=False, area_id=area.id: self.area_chosen.emit(area_id))
        elif area.action is not None:
            button.clicked.connect(area.action.trigger)
        (self._bottom if area.bottom else self._top).insertWidget(index, button)
        self.buttons[area.id] = button
        self._show_label(area.id)
        return button

    def set_current(self, area_id: str) -> None:
        button = self.buttons.get(area_id)
        if button is not None and button.isCheckable():
            button.setChecked(True)

    def current(self) -> str | None:
        return next((area_id for area_id, button in self.buttons.items() if button.isChecked()), None)

    def set_collapsed(self, collapsed: bool) -> None:
        """Icons only (``collapsed``) or icon and label."""
        if collapsed == self.collapsed:
            return
        self.collapsed = collapsed
        for area_id in self.buttons:
            self._show_label(area_id)
        self._show_collapse_state()
        self.collapsed_changed.emit(collapsed)
        self._fit_names()

    def minimumSizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        """As tall as its buttons at their own height: a button's least
        height (32 px, the style's control height) is under its icon's
        (37 px), and the layout cut the buttons to it rather than let
        :class:`RailScroll` scroll (eleven buttons at 1280 x 720 with the
        Problems panel open, decision WS-7)."""
        hint = super().minimumSizeHint()
        return QSize(hint.width(), max(hint.height(), self.sizeHint().height()))

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        self._fit_names()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self._fit_names()

    def _fit_names(self) -> None:
        """Icons only while the names do not fit the rail's height (see
        ``squeezed``); the names again once they fit."""
        if self.collapsed or not self.isVisible() or not self.buttons:
            self._fit_icons()
            return
        needed = self._named_height if self.squeezed else self.sizeHint().height()
        short = self._room() < needed
        if short == self.squeezed:
            self._fit_icons()
            return
        if short:
            self._named_height = needed
        self.squeezed = short
        for area_id in self.buttons:
            self._show_label(area_id)
        self._lay_out()
        self._fit_icons()

    def _fit_icons(self) -> None:
        """Lower buttons while the icons do not fit the rail's height."""
        if not self.isVisible() or not self.buttons:
            return
        small = self.collapsed or self.squeezed
        needed = self._icon_height if self.compact else self.sizeHint().height()
        compact = small and self._room() < needed
        if compact == self.compact:
            return
        if compact:
            self._icon_height = needed
        self.compact = compact
        for button in self.buttons.values():
            set_role(button, compact=compact)
        self._lay_out()

    def _lay_out(self) -> None:
        """Lay the rail and everything around it out now."""
        # Left to the event loop, the window first
        # showed the rail with its names, 29 px wider and with a scroll bar, and the area jumped back
        # by 39 px a moment later (a 1440 x 900 window, 15 areas; PR #572).
        widget = self
        while widget is not None:
            if widget.layout() is not None:
                widget.layout().activate()
            widget = widget.parentWidget()

    def _room(self) -> int:
        """[px] the height the rail has: its scroll area's (:class:`RailScroll`),
        where it scrolls when even its icons do not fit (audit 2026-12 VC-01)."""
        viewport = self.parentWidget()
        area = viewport.parentWidget() if viewport is not None else None
        return area.viewport().height() if isinstance(area, RailScroll) else self.height()

    def _show_label(self, area_id: str) -> None:
        button, label, keys = self.buttons[area_id], self._labels[area_id], self._keys[area_id]
        title = self._titles[area_id]
        button.setText(label)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly if self.collapsed or self.squeezed
                                  else Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        button.setToolTip(f"{title} ({keys})" if keys else title)
        button.setAccessibleName(title)

    def _show_collapse_state(self) -> None:
        name = "panel-left-open" if self.collapsed else "panel-left-close"
        self.collapse_button.setIcon(icon(name, "text.secondary"))
        text = "Show the area names" if self.collapsed else "Icons only"
        self.collapse_button.setToolTip(text)
        self.collapse_button.setAccessibleName(text)


class RailScroll(QScrollArea):
    """The navigation rail, scrolled up and down when the window is too
    short for even its icons (audit 2026-12 VC-01: with the Problems panel
    open at UI scale 150 % on a 1280 x 720 screen). Its minimum height is
    small, so the rail never makes the window taller than the screen; its
    width is the rail's, and the scroll bar's while one shows."""

    MIN_HEIGHT = 120  # [px]

    def __init__(self, rail: NavRail, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.setWidget(rail)
        rail.installEventFilter(self)
        self.verticalScrollBar().rangeChanged.connect(lambda *_: self.updateGeometry())

    def _bar(self) -> int:
        """[px] the scroll bar's width while the rail is taller than its room: from the rail's own
        least height, which is current at once, not the bar's range, which follows a moment later."""
        bar = self.verticalScrollBar()
        tall = self.widget().minimumSizeHint().height() > self.viewport().height()
        return bar.sizeHint().width() if tall else 0

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        hint = self.widget().sizeHint()
        return QSize(hint.width() + self._bar(), hint.height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        hint = self.widget().minimumSizeHint().expandedTo(self.widget().minimumSize())
        return QSize(hint.width() + self._bar(), min(hint.height(), self.MIN_HEIGHT))

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 -- Qt API name
        if watched is self.widget() and event.type() == QEvent.Type.LayoutRequest:
            self.updateGeometry()  # the rail's width follows its names: collapsed, squeezed or not
        return super().eventFilter(watched, event)

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        self.widget()._fit_names()


class Shell(QWidget):
    """The rail and the areas. ``area_changed`` says which is shown."""

    area_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.rail = NavRail()
        self.stack = AreaStack()
        self.rail_scroll = RailScroll(self.rail)
        layout.addWidget(self.rail_scroll)
        self.work = QWidget()  # the window puts its top bar and banners above the stack
        self.work_layout = QVBoxLayout(self.work)
        self.work_layout.setContentsMargins(0, 0, 0, 0)
        self.work_layout.setSpacing(0)
        self.work_layout.addWidget(self.stack, 1)
        layout.addWidget(self.work, 1)
        self.areas: dict[str, Area] = {}
        self.rail.area_chosen.connect(self.show_area)
        connect_while_alive(self.stack.currentChanged, self._on_current_changed)  # sent when a page is deleted (K-44)

    def register(self, area_id: str, icon_name: str, label: str, content: QWidget | None, order: int,
                 bottom: bool = False, action: QAction | None = None, keys: str = "",
                 content_later: bool = False, title: str = "") -> Area:
        """Add an area: ``content`` is the screen it hosts (None for a
        button that triggers ``action``); ``order`` places it on the rail;
        ``keys`` is the shortcut shown in its tooltip. ``content_later``:
        the area has a page, and its screen comes later
        (:meth:`AreaPage.set_content`). ``title``: the page header's title
        when longer than the rail's ``label`` ("Spacecraft model" for
        "Model"); the rail button's tooltip says it too."""
        if area_id in self.areas:
            raise ValueError(f"area {area_id!r} is registered twice")
        # The page made in the stack, before its content is put in it (HOME-9: one reparent of the content).
        page = (AreaPage(area_id, title or label, content, parent=self.stack) if content is not None or content_later
                else None)
        area = Area(area_id, label, icon_name, order, page, bottom, action, title)
        self.areas[area_id] = area
        if page is not None:
            self.stack.addWidget(page)
        # In its place among the areas of its group: a later area slots in.
        index = sum(1 for other in self.areas.values()
                    if other.bottom == bottom and other.order < order)
        self.rail.add_area(area, keys, index, title)
        return area

    def page(self, area_id: str) -> AreaPage:
        page = self.areas[area_id].page
        if page is None:
            raise KeyError(f"area {area_id!r} has no page")
        return page

    def show_area(self, area_id: str) -> None:
        self.stack.setCurrentWidget(self.page(area_id))

    def current_area(self) -> str | None:
        page = self.stack.currentWidget()
        return page.area_id if isinstance(page, AreaPage) else None

    def area_of(self, widget: QWidget) -> str | None:
        """The area whose page holds ``widget``, or None."""
        return next((area.id for area in self.areas.values()
                     if area.page is not None and (area.page is widget or area.page.isAncestorOf(widget))), None)

    def page_areas(self) -> list[Area]:
        """The areas with a page, in rail order."""
        return [area for area in sorted(self.areas.values(), key=lambda a: a.order) if area.page is not None]

    def _on_current_changed(self, _index: int) -> None:
        area_id = self.current_area()
        if area_id is not None:
            self.rail.set_current(area_id)
            self.area_changed.emit(area_id)
