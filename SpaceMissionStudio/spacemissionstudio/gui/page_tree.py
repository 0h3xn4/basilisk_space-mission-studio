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

"""A tree of pages (docs/ux-audit.md U-01): a tree on the left, the
selected node's page on the right. The Scenario Editor is built on it.

:class:`PageTree` holds the tree and a stack of pages. A node is a page, or
a group without a page of its own that shows its first child, or a section:
a part of its parent's page (a spacecraft's Orbit or Attitude section),
which :attr:`PageTree.section_shown` asks the page to show. A node
can carry a problem count, shown after its title in the error colour, or in
the warning colour when all of them are warnings. A page's widget can be any
widget; :meth:`PageTree.show_page` selects the node of any widget inside a
page, a section's when the section's widget holds it, so
``MainWindow.show_view`` finds pages through it.

:func:`watch_edits` calls back on any edit in a form: a forms' fields'
change signals, and the ``changed`` signal of custom widgets.
:func:`embed_dialog` shows an editor dialog as a form inside a page.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable, Iterator

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QGroupBox, QHBoxLayout, QLineEdit, QListWidget, QPlainTextEdit, QSplitter, QStackedWidget,
                               QTableView, QTableWidget, QTreeWidget, QTreeWidgetItem, QWidget)

from .theme import PAGE_TREE_WIDTH, SPACE, on_change
from .theme.items import retint, tint

_WIDGET_ROLE = Qt.ItemDataRole.UserRole
_TITLE_ROLE = Qt.ItemDataRole.UserRole + 1
_COUNT_ROLE = Qt.ItemDataRole.UserRole + 2
_SECTION_ROLE = Qt.ItemDataRole.UserRole + 3  # a section's key
_SECTION_WIDGET_ROLE = Qt.ItemDataRole.UserRole + 4  # the part of the page it shows, once there is one
_WARNINGS_ROLE = Qt.ItemDataRole.UserRole + 5  # how many of the count are warnings


class _UpKeys(QObject):
    """Whether the key being handled moves up the tree: a node without a
    page of its own then passes the selection on upwards, not back to its
    first child (else Up could never leave it)."""

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self.up = False

    def eventFilter(self, _watched, event):  # noqa: N802 -- Qt API name
        if event.type() == QEvent.Type.KeyPress:
            self.up = event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Left, Qt.Key.Key_PageUp)
            QTimer.singleShot(0, self._clear)
        return False

    def _clear(self) -> None:
        self.up = False


class _Refit(QObject):
    """The tree's width again once its font or style is known or changes.

    It keeps no Python attribute: no Python reference keeps it, so Qt can
    call it through a new wrapper that has none (the toast follower's
    lesson, B11; SRelD K-44). Its page tree is its parent."""

    def __init__(self, tree: PageTree) -> None:
        super().__init__(tree)

    def eventFilter(self, _watched, event):  # noqa: N802 -- Qt API name
        if event.type() in (QEvent.Type.Show, QEvent.Type.FontChange, QEvent.Type.StyleChange,
                            QEvent.Type.Polish):
            tree = self.parent()
            if isinstance(tree, PageTree):
                tree.fit_width_later()
        return False


class PageTree(QWidget):
    """A tree of nodes beside the page of the selected one. The tree is as
    wide as its longest node needs (UI audit UI-18), between
    ``theme.PAGE_TREE_WIDTH["min"]`` and ``["max"]``; a node longer than
    that is elided, whole on hover."""

    page_shown = Signal(object)  # the page's widget
    section_shown = Signal(object, str)  # the page's widget and the section's key, after page_shown
    title_changed = Signal()  # a node has another name (a renamed spacecraft)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.tree = QTreeWidget()
        on_change(self._retint)
        self.tree.setObjectName("pageTree")
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumWidth(PAGE_TREE_WIDTH["min"])
        self.stack = QStackedWidget()
        self.stack.page_tree = self  # MainWindow.show_view finds pages through it
        self.splitter.addWidget(self.tree)
        self.splitter.addWidget(self.stack)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([PAGE_TREE_WIDTH["start"], 900])  # [px]
        layout.addWidget(self.splitter)
        self.tree.currentItemChanged.connect(self._on_current_item)
        self._keys = _UpKeys(self)
        self.tree.installEventFilter(self._keys)
        self._fit_timer = QTimer(self)
        self._fit_timer.setSingleShot(True)
        self._fit_timer.setInterval(0)
        self._fit_timer.timeout.connect(self.fit_width)
        self.tree.installEventFilter(_Refit(self))

    # -- its width (UI audit UI-18) ------------------------------------------------------------------------------

    def needed_width(self) -> int:
        """[px] the width the tree needs to show every node whole, the nodes
        of closed branches too: its indentation, the text, the item's
        padding, the frame and room for the scroll bar."""
        tree = self.tree
        metrics = tree.fontMetrics()
        indentation = tree.indentation()
        widest = 0
        pending = [(tree.invisibleRootItem().child(i), 0) for i in range(tree.topLevelItemCount())]
        while pending:
            item, depth = pending.pop()
            level = depth + (1 if tree.rootIsDecorated() else 0)
            widest = max(widest, level * indentation + metrics.horizontalAdvance(item.text(0)))
            pending += [(item.child(i), depth + 1) for i in range(item.childCount())]
        padding = 2 * (SPACE["xs"] + 2) + SPACE["sm"]  # the item's padding (theme/qss.py) and a little air
        return widest + padding + 2 * tree.frameWidth() + tree.verticalScrollBar().sizeHint().width()

    def fit_width(self) -> None:
        """The tree at least as wide as its longest node needs, within
        ``PAGE_TREE_WIDTH``; a splitter position the user chose that is
        wider is kept."""
        width = max(PAGE_TREE_WIDTH["min"], min(self.needed_width(), PAGE_TREE_WIDTH["max"]))
        if self.tree.minimumWidth() != width:
            self.tree.setMinimumWidth(width)

    def fit_width_later(self) -> None:
        self._fit_timer.start()

    # -- building --------------------------------------------------------------------------------------------

    def add_page(self, title: str, widget: QWidget, parent: QTreeWidgetItem | None = None,
                 index: int | None = None) -> QTreeWidgetItem:
        """A node showing ``widget``, under ``parent`` (the top level when
        None), at ``index`` among its siblings (last when None)."""
        item = self._new_item(title, parent, index)
        item.setData(0, _WIDGET_ROLE, widget)
        self.stack.addWidget(widget)
        if self.tree.currentItem() is None:
            self.tree.setCurrentItem(item)
        return item

    def add_section(self, title: str, key: str, parent: QTreeWidgetItem) -> QTreeWidgetItem:
        """A node under the page node ``parent`` showing a part of its page:
        selecting it shows the page and emits :attr:`section_shown` with
        ``key``. Selecting ``parent`` shows its first section."""
        item = self._new_item(title, parent, None)
        item.setData(0, _WIDGET_ROLE, parent.data(0, _WIDGET_ROLE))
        item.setData(0, _SECTION_ROLE, key)
        item.setToolTip(0, title)  # a long title is cut at the tree's width
        return item

    def set_section_widget(self, item: QTreeWidgetItem, widget: QWidget | None) -> None:
        """The widget that holds section ``item``'s part of the page, for
        :meth:`item_of`; None while the page has no such widget yet."""
        item.setData(0, _SECTION_WIDGET_ROLE, widget)

    @staticmethod
    def section_key(item: QTreeWidgetItem) -> str | None:
        return item.data(0, _SECTION_ROLE)

    def sections(self, item: QTreeWidgetItem) -> list[QTreeWidgetItem]:
        """``item``'s section nodes, in order."""
        return [item.child(i) for i in range(item.childCount()) if self.section_key(item.child(i)) is not None]

    def show_section(self, page_item: QTreeWidgetItem, key: str) -> bool:
        """Select the section of ``page_item`` with ``key``."""
        section = next((s for s in self.sections(page_item) if self.section_key(s) == key), None)
        if section is not None:
            self.tree.setCurrentItem(section)
        return section is not None

    def add_group(self, title: str, parent: QTreeWidgetItem | None = None) -> QTreeWidgetItem:
        """A node without a page: selecting it shows its first child."""
        return self._new_item(title, parent, None)

    def _new_item(self, title: str, parent, index) -> QTreeWidgetItem:
        item = QTreeWidgetItem([title])
        item.setData(0, _TITLE_ROLE, title)
        owner = parent if parent is not None else self.tree.invisibleRootItem()
        owner.insertChild(owner.childCount() if index is None else index, item)
        if parent is not None:
            parent.setExpanded(True)
        self.fit_width_later()
        return item

    def remove(self, item: QTreeWidgetItem) -> None:
        """Remove ``item`` and its children, and their pages from the stack
        (the pages are deleted)."""
        for child in [item.child(i) for i in range(item.childCount())]:
            self.remove(child)
        widget = item.data(0, _WIDGET_ROLE)
        if widget is not None and self.section_key(item) is None:  # a section's page is its parent's
            self.stack.removeWidget(widget)
            widget.deleteLater()
        owner = item.parent() or self.tree.invisibleRootItem()
        owner.removeChild(item)
        self.fit_width_later()

    def set_title(self, item: QTreeWidgetItem, title: str) -> None:
        item.setData(0, _TITLE_ROLE, title)
        self._show_title(item)
        self.title_changed.emit()

    def set_problem_count(self, item: QTreeWidgetItem, count: int, warnings: int = 0) -> None:
        """Show ``count`` problems after the node's title: in the error
        colour when one is an error, in the warning colour when all
        ``count`` are warnings (``warnings`` of them are)."""
        item.setData(0, _COUNT_ROLE, count)
        item.setData(0, _WARNINGS_ROLE, min(warnings, count))
        self._show_title(item)

    def problem_count(self, item: QTreeWidgetItem) -> int:
        return item.data(0, _COUNT_ROLE) or 0

    def warning_count(self, item: QTreeWidgetItem) -> int:
        return item.data(0, _WARNINGS_ROLE) or 0

    def _retint(self, _mode: str) -> None:
        retint(self.tree)

    def _show_title(self, item: QTreeWidgetItem) -> None:
        title, count = item.data(0, _TITLE_ROLE), self.problem_count(item)
        warnings = self.warning_count(item)
        errors = count - warnings
        item.setText(0, f"{title} ({count})" if count else title)
        self.fit_width_later()
        tint(item, ("status.critical.text" if errors else "status.caution.text") if count else None)
        parts = [f"{n} {word}{'s' if n != 1 else ''}" for n, word in ((errors, "error"), (warnings, "warning")) if n]
        tip = f"{' and '.join(parts)} here: see Problems" if count else ""
        if self.section_key(item) is not None:
            tip = f"{title}\n{tip}" if tip else title
        item.setToolTip(0, tip)

    # -- showing -----------------------------------------------------------------------------------------------

    def _on_current_item(self, item: QTreeWidgetItem | None, previous: QTreeWidgetItem | None) -> None:
        if item is None:
            return
        widget = item.data(0, _WIDGET_ROLE)
        # A group, or a page shown through its sections, passes the
        # selection on: down to its first child, up (a key moving up) to its
        # last, or above it when leaving it from inside.
        children = self.sections(item) or (
            [item.child(i) for i in range(item.childCount())] if widget is None else [])
        if children:
            if self._keys.up and _within(previous, item):
                above = self.tree.itemAbove(item)
                if above is not None:
                    self.tree.setCurrentItem(above)
                    return
            self.tree.setCurrentItem(children[-1] if self._keys.up else children[0])
            return
        if widget is not None:
            if item.parent() is not None:
                item.parent().setExpanded(True)  # a section of a closed node
            self.stack.setCurrentWidget(widget)
            self.page_shown.emit(widget)
            key = self.section_key(item)
            if key is not None:
                self.section_shown.emit(widget, key)

    def item_of(self, widget: QWidget) -> QTreeWidgetItem | None:
        """The node whose page is ``widget`` or holds it: the section whose
        widget holds it, when there is one."""
        for item, page in self.items():
            if self.section_key(item) is None and (page is widget or page.isAncestorOf(widget)):
                for section in self.sections(item):
                    part = section.data(0, _SECTION_WIDGET_ROLE)
                    if part is not None and (part is widget or part.isAncestorOf(widget)):
                        return section
                return item
        return None

    def show_page(self, widget: QWidget) -> bool:
        """Select the node of the page that is or holds ``widget``."""
        item = self.item_of(widget)
        if item is not None:
            self.tree.setCurrentItem(item)
        return item is not None

    @staticmethod
    def page_of(item: QTreeWidgetItem) -> QWidget | None:
        """The page node ``item`` shows (its parent's, for a section)."""
        return item.data(0, _WIDGET_ROLE)

    def current_page(self) -> QWidget | None:
        return self.stack.currentWidget()

    def items(self) -> Iterator[tuple[QTreeWidgetItem, QWidget]]:
        """Every node with a page, and its page, in tree order."""
        def walk(item):
            for index in range(item.childCount()):
                child = item.child(index)
                widget = child.data(0, _WIDGET_ROLE)
                if widget is not None:
                    yield child, widget
                yield from walk(child)
        yield from walk(self.tree.invisibleRootItem())

    def paths(self) -> list[tuple[str, QTreeWidgetItem]]:
        """``("Spacecraft > my-sat > Orbit", node)`` for every node
        with a page, in tree order (select one with ``tree.setCurrentItem``)."""
        result = []
        for item, _widget in self.items():
            names, node = [], item
            while node is not None:
                names.insert(0, node.data(0, _TITLE_ROLE))
                node = node.parent()
            result.append((" > ".join(names), item))
        return result


def _within(item: QTreeWidgetItem | None, ancestor: QTreeWidgetItem) -> bool:
    """Whether ``item`` is below ``ancestor`` in the tree."""
    node = item.parent() if item is not None else None
    while node is not None:
        if node is ancestor:
            return True
        node = node.parent()
    return False


_EDIT_SIGNALS = (
    (QLineEdit, "textChanged"), (QPlainTextEdit, "textChanged"), (QAbstractSpinBox, "valueChanged"),
    (QComboBox, "currentIndexChanged"), (QAbstractButton, "toggled"), (QListWidget, "itemChanged"),
    (QTableWidget, "itemChanged"),
    # An optional group's tick adds or removes its record (a spacecraft's Power budget): an edit too.
    (QGroupBox, "toggled"),
)


def watch_edits(root: QWidget, callback: Callable[[], None], mark: str = "") -> int:
    """Connect ``callback`` to every edit in ``root``'s form: its fields'
    change signals and its custom widgets' ``changed`` signals. Returns how
    many signals it connected. A spin box's own line edit is left out (its
    value signal covers it). ``mark``: a property set on each widget
    connected, whose widgets are skipped: called again, only the fields a
    form added since are connected (a device's kind rebuilds its fields)."""
    connected = 0
    seen: dict[int, bool] = {}
    for widget in [root, *root.findChildren(QWidget)]:
        if id(widget) in seen or widget.property("smsTold"):  # a C++ page tells its fields' edits itself
            continue
        seen[id(widget)] = True
        if mark and widget.property(mark):
            continue
        if isinstance(widget, QLineEdit) and isinstance(widget.parentWidget(), (QAbstractSpinBox, QComboBox)):
            continue
        custom = getattr(type(widget), "changed", None)
        if isinstance(custom, Signal) and widget is not root:
            widget.changed.connect(callback)
            connected += 1
            if mark:
                widget.setProperty(mark, True)
            continue
        for cls, name in _EDIT_SIGNALS:
            if isinstance(widget, cls):
                signal = getattr(widget, name, None)
                if signal is not None:
                    try:
                        signal.connect(callback)
                    except TypeError:  # an overloaded signal (valueChanged[int]/[str] on some boxes)
                        continue
                    connected += 1
                    if mark:
                        widget.setProperty(mark, True)
                    if isinstance(widget, QTableWidget):  # a row removed is an edit too (a facet, an array)
                        _follow_rows(callback, widget.model(), removed=True)
                break
        else:
            if isinstance(widget, QTableView) and widget.model() is not None:
                # A table of its own model (the thermal model's): a cell set, a row added or removed.
                _follow_rows(callback, widget.model(), removed=True, inserted=True, data=True)
                connected += 1
                if mark:
                    widget.setProperty(mark, True)
    return connected


def _follow_rows(callback: Callable, model, removed: bool = False, inserted: bool = False,
                 data: bool = False) -> None:
    """``callback`` on ``model``'s row and cell signals, held weakly
    (``widgets.connect_while_alive``: the model sends them while it is
    deleted). Only a bound method of a QObject can be held so: the forms'
    own callbacks are."""
    from .widgets import connect_while_alive

    if not inspect.ismethod(callback) or not isinstance(callback.__self__, QObject):
        return
    for wanted, signal in ((removed, model.rowsRemoved), (inserted, model.rowsInserted), (data, model.dataChanged)):
        if wanted:
            connect_while_alive(signal, callback)


class _EscapeFilter(QObject):
    """An embedded dialog would close on Escape (QDialog.reject)."""

    def eventFilter(self, _watched, event):  # noqa: N802 -- Qt API name
        return event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape


def embed_dialog(dialog: QDialog) -> None:
    """Show ``dialog`` as a form inside a page: no window, no OK/Cancel."""
    if dialog.windowType() != Qt.WindowType.Widget:
        dialog.setWindowFlags(Qt.WindowType.Widget)
    for box in dialog.findChildren(QDialogButtonBox):
        if box.parentWidget() is dialog:
            box.hide()
    # A page is narrower than the dialog's window was (the tree and the side
    # panel beside it, at 1280 px): a row too wide for it puts its field
    # under its label instead of scrolling sideways.
    for form in dialog.findChildren(QFormLayout):
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.invalidate()
    dialog._escape_filter = _EscapeFilter(dialog)
    dialog.installEventFilter(dialog._escape_filter)
