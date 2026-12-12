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

"""Scenario › Operations: the form of the scenario's ``operations``
section (``schema/operations.py``), the input of Run › Plan.

The Scenario tree has an **Operations** node while the scenario has the
section (decision FA-18): its page holds the horizon and the geometry,
and its nodes the rest:

- **Activity types**, **Targets**, **Requests**, **Station planning**,
  **Spacecraft planning** and **What-if events**: a table of the list
  (Add, Duplicate, Remove) and, under it, the form of the row picked;
- **Scheduler** (objective, improvement steps, seed, score weights,
  priority weights) and **Verification** (Fly and verify's tolerances).

An edit applies 300 ms after the last keystroke, as a spacecraft's page
does (``SETTLE_MS``): the section is written into the scenario, so the
JSON page, Undo, the change history, Problems and Run › Plan see it. A
field the scenario's validation finds wrong is marked where it is, and
the node counts its problems. A value is written only when the user
changes it (``operations_inputs``), so an untouched section saves byte
for byte as it was loaded. A new name of an activity type, a target or a
request follows into what names it (decision FA-20). Run › Plan keeps
editing the locks (``operations.locked``): the Operations page says how
many there are.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable
from datetime import timedelta

import shiboken6
from PySide6.QtCore import QObject, QThread, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ..schema import fields as schema_fields
from ..schema import operations as schema
from .data_table import DataTable, Row
from .feedback import bring_into_view, clear_field_error, show_field_error, show_toast
from .field_paths import scope, tag
from .field_text import labelled
from .operations_inputs import FieldError, RecordForm
from .operations_specs import LISTS, OVERVIEW, SCHEDULER, VERIFICATION, ListKind
from .problem_location import OPERATIONS, locate
from .theme import CONTENT_MAX_WIDTH_PX, ROW_HEIGHT, SPACE, set_role
from .widgets import EmptyState, set_off_reason
from .background_threads import start_detached

SETTLE_MS = 300  # [ms] after the last edit, as a spacecraft's page
_TABLE_ROWS = 8  # rows a table shows before it scrolls
_PATH = re.compile(r"^operations(?:\.(\w+))?(?:\[([^\]]*)\])?(?:\.(.+))?$")
_MAKERS = {"detector": schema.DetectorConfig, "agility": schema.AgilityConfig,
           "contingency": schema.ContingencyConfig}
_REQUEST_KINDS = ("calibration", "momentum_management", "maneuver", "user")


def _help_for(record: type) -> Callable[[str], str]:
    """The schema's description of a field of ``record`` by its key
    (``"agility.max_rate_deg_s"``): what the JSON page's hover shows."""
    def describe(key: str) -> str:
        cls, info = record, None
        for part in key.split("."):
            info = schema_fields.field(cls, part) if cls is not None else None
            if info is None:
                break
            cls = schema_fields.field_record(cls, part)
        return info.describe() if info is not None else ""
    return describe


def _scroll_page() -> tuple[QScrollArea, QVBoxLayout]:
    """A page of the tree: a frameless scroll area (the area insets its
    content, ``shell.inset_page``) holding a column no wider than
    ``CONTENT_MAX_WIDTH_PX``; returns the area and the column's layout."""
    holder = QWidget()
    outer = QVBoxLayout(holder)
    outer.setContentsMargins(0, 0, 0, 0)
    column = QWidget()
    column.setMaximumWidth(CONTENT_MAX_WIDTH_PX)
    layout = QVBoxLayout(column)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(SPACE["md"])
    outer.addWidget(column)
    outer.addStretch(1)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    scroll.setWidget(holder)
    return scroll, layout


def _unique(name: str, taken) -> str:
    taken = set(taken)
    if name not in taken:
        return name
    base = re.sub(r"-\d+$", "", name)
    number = 2
    while f"{base}-{number}" in taken:
        number += 1
    return f"{base}-{number}"


def rename_references(section, group: str, old: str, new: str) -> int:
    """What names the activity type, target or request ``old`` names
    ``new`` instead (in ``section``, changed in place); returns how many
    places changed."""
    changed = 0

    def follow(items, attribute: str) -> None:
        nonlocal changed
        for item in items:
            if getattr(item, attribute) == old:
                setattr(item, attribute, new)
                changed += 1

    if group == "activity_types":
        follow(section.targets, "activity")
        follow(section.requests, "activity")
        follow(section.locked, "activity")
        follow(section.spacecraft, "contact_activity")
    elif group in ("targets", "requests"):
        follow(section.what_if, "name")
        follow(section.locked, "target" if group == "targets" else "request")
    return changed


def default_section(scenario) -> schema.OperationsConfig:
    """A new section for ``scenario``: a day from its epoch, every spacecraft
    planned, the tool's conventions for the rest. No mission value is
    invented (decision O-07): there are no targets or activity types yet."""
    from ..schema.epochs import parse_epoch_utc

    try:
        start = parse_epoch_utc(scenario.epoch_utc).replace(tzinfo=None)
    except (TypeError, ValueError):
        start = None

    def text(moment) -> str:
        return moment.isoformat(timespec="seconds") + "Z"

    horizon = (schema.HorizonConfig(text(start), text(start + timedelta(days=1))) if start is not None
               else schema.HorizonConfig(scenario.epoch_utc, scenario.epoch_utc))
    planned = [schema.SpacecraftPlanningConfig(
        spacecraft=sc.name, agility=schema.AgilityConfig() if sc.fsw_mode is not None else
        schema.AgilityConfig(source="limits")) for sc in scenario.spacecraft]
    return schema.OperationsConfig(horizon=horizon, spacecraft=planned)


class _Reader(QThread):
    """Reads a target file (CSV or GeoJSON) off the GUI thread."""

    read = Signal(object)
    failed = Signal(str)

    def __init__(self, path: str, parent=None) -> None:
        super().__init__(parent)
        self._path = path

    def run(self) -> None:
        from ..operations import targets

        try:
            self.read.emit(targets.read(self._path))
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            self.failed.emit(str(exc) or type(exc).__name__)


# -- the pages -------------------------------------------------------------------------------------------------------

class _Page(QObject):
    """A page of the Operations node; its content is made when it is first
    shown (``build``)."""

    def __init__(self, owner: OperationsEditor) -> None:
        super().__init__(owner)
        self.owner = owner
        self.widget, self.layout = _scroll_page()
        self.built = False
        self.form: RecordForm | None = None
        self._marked: list = []
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SETTLE_MS)
        self._timer.timeout.connect(self.apply)

    def ensure_built(self) -> None:
        if not self.built:
            self.built = True
            self.build()

    def build(self) -> None:
        raise NotImplementedError

    def _intro(self, text: str) -> QLabel:
        label = set_role(QLabel(text), tone="secondary")
        label.setWordWrap(True)
        self.layout.addWidget(label)
        return label

    def _poke(self) -> None:
        self._timer.start()

    @property
    def pending(self) -> bool:
        return self._timer.isActive()

    def flush(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self.apply()

    def apply(self) -> None:
        raise NotImplementedError

    def sync(self, reset: bool = False) -> None:
        """The section changed elsewhere (a rename; ``reset``: a new section
        from a load, Undo or the JSON page, which drops a waiting edit and a
        text that could not be read): show it."""
        raise NotImplementedError

    def _reset(self) -> None:
        self._timer.stop()
        self.owner.set_form_error(self, "")

    def clear_marks(self) -> None:
        for widget in self._marked:
            if shiboken6.isValid(widget):
                clear_field_error(widget)
        self._marked = []

    def mark(self, key: str, text: str) -> QWidget | None:
        widget = self.form.field_widget(key) if self.form is not None else None
        if widget is None and self.form is not None and "." not in key:  # a nested field's last part
            widget = next((self.form.field_widget(k) for k in self.form.inputs if k.endswith("." + key)), None)
        if widget is not None:
            show_field_error(widget, text)
            self._marked.append(widget)
        return widget


class _SettingsPage(_Page):
    """A form on the section itself: the Operations page (horizon,
    geometry), Scheduler and Verification."""

    def __init__(self, owner, specs: tuple, intro: str, extra: Callable | None = None) -> None:
        super().__init__(owner)
        self.specs, self.intro_text, self._extra = specs, intro, extra
        self._shown = None  # the section the form was filled from

    def build(self) -> None:
        self._intro(self.intro_text)
        self._make_form()
        if self._extra is not None:
            self._extra(self)

    def _make_form(self) -> None:
        section = self.owner.section
        if self.form is not None:
            self.form.setParent(None)
            self.form.deleteLater()
        self.form = RecordForm(self.specs, section, self.owner.names, _help_for(schema.OperationsConfig),
                               _MAKERS)
        scope(self.form, "operations")  # gui.field_paths
        self.form.edited.connect(self._poke)
        self.layout.insertWidget(1, self.form)
        self._shown = copy.deepcopy(section)
        self._marked = []

    def apply(self) -> None:
        if self.form is None or self.owner.section is None:
            return
        try:
            section = self.form.read(self.owner.section)
        except FieldError as exc:
            self.owner.set_form_error(self, f"operations: {exc.key} {exc}")
            return
        self.owner.set_form_error(self, "")
        if section != self.owner.section:
            self._shown = copy.deepcopy(section)
            self.owner.commit(section)

    def sync(self, reset: bool = False) -> None:
        if not self.built:
            return
        if reset:
            self._reset()
        elif self.pending:
            return
        section = self.owner.section
        if section is not None and (reset or not _same_keys(self.specs, section, self._shown)):
            self._make_form()
        self.refresh_extra()

    def refresh_extra(self) -> None:
        refresh = getattr(self, "_refresh_extra", None)
        if refresh is not None:
            refresh()


def _same_keys(specs: tuple, a, b) -> bool:
    from .operations_inputs import get_value

    return all(get_value(a, s.key, s.default) == get_value(b, s.key, s.default) for s in specs if s.kind != "title")


class _ListPage(_Page):
    """A table of one of the section's lists with Add, Duplicate and Remove,
    and the form of the row picked under it."""

    def __init__(self, owner, kind: ListKind) -> None:
        super().__init__(owner)
        self.kind = kind
        self.items: list = []
        self.row = -1
        self._reader = None

    # -- building ---------------------------------------------------------------------------------
    def build(self) -> None:
        kind = self.kind
        self._intro(kind.intro)
        self.empty_state = EmptyState(f"No {kind.title.lower()}", kind.empty_text, f"Add {kind.noun}", compact=True)
        self.empty_state.button.clicked.connect(self.add)
        self.layout.addWidget(self.empty_state)
        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.setSpacing(SPACE["sm"])
        self.add_button = QPushButton("Add")
        self.add_button.setToolTip(f"Add a {kind.noun} and open its form.")
        self.duplicate_button = QPushButton("Duplicate")
        self.duplicate_button.setToolTip(f"Add a copy of the {kind.noun} picked, after it.")
        self.remove_button = QPushButton("Remove")
        self.remove_button.setToolTip(f"Remove the {kind.noun} picked (Undo brings it back).")
        self.add_button.clicked.connect(self.add)
        self.duplicate_button.clicked.connect(self.duplicate)
        self.remove_button.clicked.connect(self.remove)
        for button in (self.add_button, self.duplicate_button, self.remove_button):
            buttons.addWidget(button)
        self.import_button = None
        if kind.group == "targets":
            self.import_button = QPushButton("Import...")
            self.import_button.setToolTip("Add the targets of a CSV or GeoJSON file (points and polygons).")
            self.import_button.clicked.connect(self.import_targets)
            buttons.addWidget(self.import_button)
            self.empty_state.add_action("Import...").clicked.connect(self.import_targets)
        buttons.addStretch(1)
        self.buttons = QWidget()
        self.buttons.setLayout(buttons)
        self.layout.addWidget(self.buttons)
        self.table = DataTable()
        self.table.set_fit_width(True)
        self.table.set_single_pick()
        self.table.row_chosen.connect(self._on_row_chosen)
        self.table.view.setAccessibleName(kind.title)
        for widget in (self.empty_state.button, self.add_button, self.duplicate_button, self.remove_button,
                       self.table):
            tag(widget, f"operations.{kind.group}")  # the list itself (gui.field_paths)
        self.layout.addWidget(self.table)
        self.details_title = set_role(QLabel(""), role="section-title")
        self.layout.addWidget(self.details_title)
        self.form_holder = QWidget()
        QVBoxLayout(self.form_holder).setContentsMargins(0, 0, 0, 0)
        self.layout.addWidget(self.form_holder)
        self.items = copy.deepcopy(self.owner.list_of(kind.group))
        self._show_table()
        self.pick(0 if self.items else -1)

    def _show_table(self) -> None:
        kind = self.kind
        headers = ["#"] + [column.heading for column in kind.columns]
        numeric = [0] + [i + 1 for i, column in enumerate(kind.columns) if column.numeric]

        def key(text: str):
            try:
                return float(text)
            except ValueError:
                return float("-inf")

        rows = []
        for index, item in enumerate(self.items):
            cells = [str(index + 1)] + [column.text(item) for column in kind.columns]
            keys = [index + 1] + [key(cell) if column.numeric else cell.lower()
                                  for cell, column in zip(cells[1:], kind.columns)]
            rows.append(Row(cells, keys=keys))
        picked = self.row
        self._refreshing = True
        try:
            self.table.set_table(headers, rows, numeric=numeric, stretch=1)
            if not getattr(self, "_sortable", False):
                self.table.set_sortable(0)
                self._sortable = True
            if 0 <= picked < len(self.items):
                self._select(picked)
        finally:
            self._refreshing = False
        header = self.table.view.horizontalHeader().sizeHint().height()
        shown = min(max(len(self.items), 1), _TABLE_ROWS)
        self.table.setFixedHeight(header + shown * ROW_HEIGHT + 2 * self.table.view.frameWidth() + 2)
        empty = not self.items
        self.empty_state.setVisible(empty)
        for widget in (self.buttons, self.table, self.details_title, self.form_holder):
            widget.setVisible(not empty)
        self._update_buttons()

    def _select(self, row: int) -> None:
        index = self.table.proxy.mapFromSource(self.table.model.index(row, 0))
        self.table.view.selectRow(index.row())

    def _update_buttons(self) -> None:
        picked = 0 <= self.row < len(self.items)
        reason = self._add_off_reason()
        set_off_reason(self.add_button, not reason, reason)
        set_off_reason(self.empty_state.button, not reason, reason)
        duplicate_reason = "" if picked else f"Off: pick a {self.kind.noun} in the table first."
        if picked and self.kind.key in ("station", "spacecraft"):
            duplicate_reason = reason
        set_off_reason(self.duplicate_button, not duplicate_reason, duplicate_reason)
        set_off_reason(self.remove_button, picked, f"Off: pick a {self.kind.noun} in the table first.")

    def _add_off_reason(self) -> str:
        if self.kind.key not in ("station", "spacecraft"):
            return ""
        what = "ground station" if self.kind.key == "station" else "spacecraft"
        if not self._free_keys():
            if not self.owner.names("stations" if self.kind.key == "station" else "spacecraft"):
                return f"Off: the scenario has no {what}. Add one first."
            return f"Off: every {what} of the scenario has its settings here."
        return ""

    def _free_keys(self) -> list:
        taken = {getattr(item, self.kind.key) for item in self.items}
        return [name for name in self.owner.names("stations" if self.kind.key == "station" else "spacecraft")
                if name not in taken]

    # -- the form of the row picked -------------------------------------------------------------------
    def _on_row_chosen(self, row: int) -> None:
        if getattr(self, "_refreshing", False) or row == self.row and self.form is not None:
            return
        self.flush()
        self.pick(row)

    def pick(self, row: int) -> None:
        """Show the form of ``row`` (-1: none)."""
        self._timer.stop()
        self.owner.set_form_error(self, "")
        if self.form is not None:
            self.form.setParent(None)
            self.form.deleteLater()
            self.form = None
        self._marked = []
        self.row = row if 0 <= row < len(self.items) else -1
        if self.row >= 0:
            self._refreshing = True
            try:
                self._select(self.row)
            finally:
                self._refreshing = False
            item = self.items[self.row]
            self.form = RecordForm(self.kind.specs, item, self.owner.names, _help_for(self.kind.record), _MAKERS)
            scope(self.form, f"operations.{self.kind.group}[{self.row}]")  # gui.field_paths
            self.form.edited.connect(self._poke)
            self.form_holder.layout().addWidget(self.form)
        self._show_details_title()
        self._update_buttons()
        self.owner.page_marks_wanted(self)

    def _show_details_title(self) -> None:
        if self.row < 0:
            self.details_title.setText("")
            return
        item = self.items[self.row]
        name = getattr(item, self.kind.key) if self.kind.key else f"{self.row + 1}"
        self.details_title.setText(f"{self.kind.noun[:1].upper()}{self.kind.noun[1:]} {name}".strip())

    def item_name(self, row: int) -> str:
        """What a message calls the item of ``row``: its name, or its index (a what-if event)."""
        return getattr(self.items[row], self.kind.key) if self.kind.key else str(row)

    def row_of(self, name: str) -> int:
        for row in range(len(self.items)):
            if self.item_name(row) == name:
                return row
        return -1

    def apply(self) -> None:
        if self.form is None or not 0 <= self.row < len(self.items):
            return
        old = self.items[self.row]
        try:
            item = self.form.read(old)
        except FieldError as exc:
            what = f"what_if[{self.row}]" if not self.kind.key else \
                f"{self._message_noun()} {self.item_name(self.row)!r}"
            self.owner.set_form_error(self, f"operations: {what}: {exc.key} {exc}")
            return
        self.owner.set_form_error(self, "")
        if item == old:
            return
        rename = None
        if self.kind.key in ("name",) and item.name != old.name and old.name:
            rename = (old.name, item.name)
        self.items[self.row] = item
        self._show_table()
        self._show_details_title()
        self.owner.put_list(self.kind.group, self.items, rename)

    def _message_noun(self) -> str:
        """The record's word in the validation's messages ("activity type", "station")."""
        return {"activity_types": "activity type", "targets": "target", "requests": "request",
                "stations": "station", "spacecraft": "spacecraft"}[self.kind.group]

    def sync(self, reset: bool = False) -> None:
        if not self.built:
            return
        if reset:
            self._reset()
        items = self.owner.list_of(self.kind.group)
        if items == self.items and not reset:
            self._update_buttons()
            return
        if self.pending:
            return  # the user's edit goes in first; the next sync shows the rest
        before = self.items[self.row] if 0 <= self.row < len(self.items) else None
        self.items = copy.deepcopy(items)
        self._show_table()
        row = self.row if 0 <= self.row < len(self.items) else (0 if self.items else -1)
        if reset or before is None or row < 0 or self.items[row] != before or self.form is None:
            self.pick(row)
        else:
            self._update_buttons()

    def refresh_form(self) -> None:
        """The names the form offers are made again (the page is shown)."""
        if self.form is not None and not self.pending:
            self.pick(self.row)

    # -- Add, Duplicate, Remove, Import ----------------------------------------------------------------
    def _new_item(self):
        names = self.owner.names
        taken = [self.item_name(row) for row in range(len(self.items))]
        group = self.kind.group
        if group == "activity_types":
            return schema.ActivityTypeConfig(name=_unique("activity", taken), kind="user", pointing="sun")
        if group == "targets":
            acquisitions = names("activity:acquisition")
            return schema.TargetConfig(name=_unique("target", taken), priority=1,
                                       activity=acquisitions[0] if acquisitions else "", max_off_nadir_deg=None)
        if group == "requests":
            activities, planned = names("activity:request"), names("planned")
            return schema.RequestConfig(name=_unique("request", taken), activity=activities[0] if activities else "",
                                        spacecraft=planned[0] if planned else "", priority=1)
        if group == "stations":
            return schema.StationPlanningConfig(station=self._free_keys()[0])
        if group == "spacecraft":
            return schema.SpacecraftPlanningConfig(spacecraft=self._free_keys()[0])
        return schema.WhatIfConfig(kind="lost_pass")

    def _insert(self, row: int, item, verb: str) -> None:
        self.flush()
        self.items.insert(row, item)
        self.row = row
        self._show_table()
        self.pick(row)
        self.owner.put_list(self.kind.group, self.items)
        if self.form is not None:
            bring_into_view(self.form.field_widget(self.kind.specs[0].key))
        show_toast(self.widget.window(), f"{verb} {self.kind.noun} {self._shown_name(item)}".strip())

    def _shown_name(self, item) -> str:
        return repr(getattr(item, self.kind.key)) if self.kind.key else ""

    def add(self) -> None:
        if self._add_off_reason():
            return
        self._insert(len(self.items), self._new_item(), "Added")

    def duplicate(self) -> None:
        if not 0 <= self.row < len(self.items):
            return
        item = copy.deepcopy(self.items[self.row])
        if self.kind.key == "name":
            item.name = _unique(item.name, [self.item_name(row) for row in range(len(self.items))])
        elif self.kind.key in ("station", "spacecraft"):
            free = self._free_keys()
            if not free:
                return
            setattr(item, self.kind.key, free[0])
        self._insert(self.row + 1, item, "Added a copy:")

    def remove(self) -> None:
        if not 0 <= self.row < len(self.items):
            return
        self._timer.stop()
        item = self.items.pop(self.row)
        row = min(self.row, len(self.items) - 1)
        self.row = -1
        self._show_table()
        self.pick(row)
        self.owner.put_list(self.kind.group, self.items)
        show_toast(self.widget.window(), f"Removed {self.kind.noun} {self._shown_name(item)}".strip(), kind="info")

    def import_targets(self) -> None:
        """Import...: the targets of a CSV or GeoJSON file, read off the GUI thread."""
        if self._reader is not None:
            return
        path, _filter = QFileDialog.getOpenFileName(self.widget, "Import targets", "",
                                                    "Target files (*.csv *.geojson *.json);;All files (*)")
        if not path:
            return
        self._reader = _Reader(path)  # no parent (K-44, background_threads.start_detached)
        self._reader.read.connect(self._on_targets_read)
        self._reader.failed.connect(self._on_targets_failed)
        self._reader.finished.connect(self._on_reader_done)
        start_detached(self._reader)

    def _on_targets_failed(self, message: str) -> None:
        show_toast(self.widget.window(), f"Not imported: {message}", kind="error")

    def _on_reader_done(self) -> None:
        self._reader = None

    def _on_targets_read(self, targets: list) -> None:
        if not targets:
            show_toast(self.widget.window(), "The file holds no target.", kind="info")
            return
        self.flush()
        self.items.extend(targets)
        self._show_table()
        self.pick(len(self.items) - len(targets))
        self.owner.put_list(self.kind.group, self.items)
        show_toast(self.widget.window(), f"Imported {len(targets)} targets")

    def wait(self) -> None:
        if self._reader is not None:
            self._reader.wait()


# -- the editor ------------------------------------------------------------------------------------------------------

class OperationsEditor(QObject):
    """The Operations node and its pages in the Scenario tree (module
    docstring). ``context()`` gives the scenario's spacecraft (configs)
    and ground station names. ``edited`` carries the new section after an
    edit; ``form_error_changed`` a field's text that cannot be read ("" when
    there is none); ``presence_changed`` whether the node is there."""

    edited = Signal(object)
    form_error_changed = Signal(str)
    presence_changed = Signal(bool)
    remove_requested = Signal()  # the Operations page's Remove Operations Section

    def __init__(self, page_tree, context: Callable[[], tuple], anchor: Callable, parent: QObject | None = None):
        super().__init__(parent)
        self.page_tree = page_tree
        self._context = context
        self._anchor = anchor  # the top-level node the Operations node goes before
        self.section = None
        self.root_item = None
        self.pages: list[_Page] = []
        self.items: dict = {}  # page -> its tree node
        self._errors: dict = {}
        self._problems: list = []
        self._applying = False
        page_tree.page_shown.connect(self._on_page_shown)

    # -- the nodes --------------------------------------------------------------------------------
    @property
    def present(self) -> bool:
        return self.root_item is not None

    def set_section(self, section) -> None:
        """Show ``section`` (None: the scenario has none, and no node)."""
        if self._applying:
            return
        replaced = section is not self.section  # a load, Undo, the JSON page: not an edit of the pages
        self.section = section
        if section is None:
            self._remove_nodes()
            return
        if self.root_item is None:
            self._make_nodes()
        for page in self.pages:
            page.sync(reset=replaced)

    def _make_nodes(self) -> None:
        tree = self.page_tree
        anchor = self._anchor()
        index = tree.tree.indexOfTopLevelItem(anchor) if anchor is not None else None
        self.overview = _SettingsPage(self, OVERVIEW, "The input of Run › Plan: the horizon and the geometry here, "
                                      "the rest on the pages under this one.", extra=self._overview_extra)
        self.root_item = tree.add_page("Operations", self.overview.widget, None, index if index is not None
                                       and index >= 0 else None)
        self.pages = [self.overview]
        self.items = {self.overview: self.root_item}
        self.list_pages = {}
        for kind in LISTS:
            page = _ListPage(self, kind)
            self.list_pages[kind.group] = page
        self.scheduler_page = _SettingsPage(self, SCHEDULER, "How the scheduler places the requests: the "
                                            "objective, the improvement steps and the score weights.")
        self.verification_page = _SettingsPage(self, VERIFICATION, "The tolerances of Fly and verify: a flown "
                                               "value further from the plan than this is flagged.")
        order = [self.list_pages[group] for group in ("activity_types", "targets", "requests", "stations",
                                                      "spacecraft")]
        order += [self.scheduler_page, self.list_pages["what_if"], self.verification_page]
        titles = {self.scheduler_page: "Scheduler", self.verification_page: "Verification"}
        for page in order:
            title = page.kind.title if isinstance(page, _ListPage) else titles[page]
            self.items[page] = tree.add_page(title, page.widget, self.root_item)
            self.pages.append(page)
        self.root_item.setExpanded(True)
        self.presence_changed.emit(True)

    def _remove_nodes(self) -> None:
        if self.root_item is None:
            return
        tree = self.page_tree
        current = tree.tree.currentItem()
        inside = current is not None and (current is self.root_item or current.parent() is self.root_item)
        for page in self.pages:
            if isinstance(page, _ListPage):
                page.wait()
            page._timer.stop()
        if inside:
            anchor = self._anchor()
            above = tree.tree.itemAbove(self.root_item)
            tree.tree.setCurrentItem(above if above is not None else anchor)
        tree.remove(self.root_item)
        self.root_item = None
        self.pages, self.items, self._errors = [], {}, {}
        if getattr(self, "_error_said", ""):
            self._error_said = ""
            self.form_error_changed.emit("")
        self.presence_changed.emit(False)

    def _on_page_shown(self, widget) -> None:
        page = next((p for p in self.pages if p.widget is widget), None)
        if page is None:
            return
        if page.built and isinstance(page, _ListPage):
            page.refresh_form()
        page.ensure_built()
        self.page_marks_wanted(page)

    def owns(self, widget) -> bool:
        return any(page.widget is widget for page in self.pages)

    def owns_widget(self, widget) -> bool:
        return any(page.widget.isAncestorOf(widget) for page in self.pages)

    def show(self, page=None) -> None:
        """Select the node of ``page`` (the Operations page when None)."""
        page = page or self.overview
        self.page_tree.tree.setCurrentItem(self.items[page])
        page.ensure_built()

    # -- the overview's extra lines ---------------------------------------------------------------
    def _overview_extra(self, page: _SettingsPage) -> None:
        page.locks_label = set_role(QLabel(""), tone="secondary")
        page.locks_label.setWordWrap(True)
        page.layout.addWidget(page.locks_label)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        self.remove_section_button = QPushButton("Remove Operations Section")
        self.remove_section_button.setToolTip("Remove the scenario's operations section and its pages (Undo "
                                              "brings it back).")
        self.remove_section_button.clicked.connect(self.remove_section)
        tag(self.remove_section_button, "operations")
        row.addWidget(self.remove_section_button)
        row.addStretch(1)
        holder = QWidget()
        holder.setLayout(row)
        page.layout.addWidget(holder)
        page._refresh_extra = lambda: self._show_locks(page)
        self._show_locks(page)

    def _show_locks(self, page) -> None:
        count = len(self.section.locked) if self.section is not None else 0
        page.locks_label.setText(("No locked activities. " if not count else
                                  f"{count} locked {'activity' if count == 1 else 'activities'}. ")
                                 + "Run › Plan locks, unlocks and moves activities.")

    def remove_section(self) -> None:
        self.remove_requested.emit()

    # -- the section's values ---------------------------------------------------------------------
    def list_of(self, group: str) -> list:
        return list(getattr(self.section, group)) if self.section is not None else []

    def names(self, what: str) -> list:
        """The names a field offers: "spacecraft" and "stations" (the
        scenario's), "planned" (the planned spacecraft), "instruments",
        "equipment", "activity:<kind>" (the activity types of a kind;
        "request": the kinds a request asks for), "targets_requests" and
        "priorities" (those the targets and requests use)."""
        spacecraft, stations = self._context()
        section = self.section
        if what == "spacecraft":
            return [sc.name for sc in spacecraft]
        if what == "stations":
            return list(stations)
        if section is None:
            return []
        planned = [p.spacecraft for p in section.spacecraft]
        if what == "planned":
            return planned
        crafts = [sc for sc in spacecraft if sc.name in planned]
        if what == "instruments":
            found = [i.name for sc in crafts if sc.data_handling is not None for i in sc.data_handling.instruments]
            return list(dict.fromkeys(found))
        if what == "equipment":
            from ..model3d.equipment import mounted_items

            found = []
            for sc in crafts:
                try:
                    found += [item.name for item in mounted_items(sc) if item.boresight_b is not None]
                except Exception:  # noqa: BLE001,S112 -- a half-edited model: no names, the Problems say why
                    continue
            return list(dict.fromkeys(found))
        if what.startswith("activity:"):
            kind = what.split(":", 1)[1]
            kinds = _REQUEST_KINDS if kind == "request" else (kind,)
            return [a.name for a in section.activity_types if a.kind in kinds]
        if what == "targets_requests":
            return [t.name for t in section.targets] + [r.name for r in section.requests]
        if what == "priorities":
            return sorted({t.priority for t in section.targets} | {r.priority for r in section.requests}
                          | {p.contact_priority for p in section.spacecraft}, key=lambda p: (str(type(p)), p))
        return []

    def put_list(self, group: str, items: list, rename: tuple | None = None) -> None:
        """A list page's edit: the section with its new ``items``."""
        section = copy.deepcopy(self.section)
        setattr(section, group, copy.deepcopy(items))
        if rename is not None:
            rename_references(section, group, *rename)
        self.commit(section)

    def commit(self, section) -> None:
        self.section = section
        self._applying = True
        try:
            self.edited.emit(section)
        finally:
            self._applying = False
        for page in self.pages:  # a name that followed, a table of another page
            page.sync()

    def flush(self) -> None:
        for page in self.pages:
            page.flush()

    # -- problems ----------------------------------------------------------------------------------
    def set_form_error(self, page, message: str) -> None:
        if message:
            self._errors[page] = message
        else:
            self._errors.pop(page, None)
        first = next(iter(self._errors.values()), "")
        if first != getattr(self, "_error_said", ""):
            self._error_said = first
            self.form_error_changed.emit(first)
        if message:
            page.clear_marks()
            location = locate(message)
            if location is not None:
                self._mark(page, location.path, self.problem_text(message))

    def _target(self, path: str):
        """(page, item name or None, field key) of an operations path."""
        match = _PATH.match(path or "operations")
        if match is None or not self.pages:
            return self.overview if self.pages else None, None, ""
        group, item, field = match.group(1) or "", match.group(2), match.group(3) or ""
        if group in self.list_pages:
            return self.list_pages[group], item, field
        if group == "scheduler":
            return self.scheduler_page, None, f"scheduler.{field}" if field else "scheduler.objective"
        if group == "verification":
            return self.verification_page, None, f"verification.{field}" if field else ""
        if group in ("horizon", "geometry"):
            return self.overview, None, f"{group}.{field}" if field else (
                "horizon.start_utc" if group == "horizon" else "geometry.source")
        return self.overview, None, ""

    def item_for(self, path: str):
        """The tree node an operations path's problem counts on."""
        page, _item, _field = self._target(path)
        return self.items.get(page) if page is not None else None

    def show_problems(self, problems: list) -> None:
        """Mark the fields of the forms shown that the scenario's problems are about."""
        self._problems = [text for severity, text in problems if severity == "error"]
        for page in self.pages:
            if page.built:
                self.page_marks_wanted(page)

    def page_marks_wanted(self, page) -> None:
        if not page.built or page.form is None:
            return
        page.clear_marks()
        texts = list(self._problems) + ([self._errors[page]] if page in self._errors else [])
        for text in texts:
            location = locate(text)
            if location is not None and location.area == OPERATIONS:
                self._mark(page, location.path, self.problem_text(text), focus=False)

    def _mark(self, page, path: str, text: str, focus: bool = False) -> QWidget | None:
        target, item, field = self._target(path)
        if target is not page or not field:
            return None
        if isinstance(page, _ListPage):
            if item is None or page.row < 0 or page.item_name(page.row) != item:
                return None
            return page.mark(field, text)
        return page.mark(field, text)

    def show_problem(self, path: str, text: str) -> None:
        """Problems: the page, the row and the field ``path`` is about."""
        page, item, field = self._target(path)
        if page is None:
            return
        self.show(page)
        if isinstance(page, _ListPage) and item is not None:
            row = page.row_of(item)
            if row >= 0 and row != page.row:
                page.flush()
                page.pick(row)
        widget = self._mark(page, path, self.problem_text(text))
        if widget is not None:
            bring_into_view(widget)

    def problem_text(self, text: str) -> str:
        """``text`` with the field codes as the form's labels name them
        ("Duration [s] must be in (0, 86400]")."""
        location = locate(text)
        if location is None or location.area != OPERATIONS:
            return text
        page, _item, _field = self._target(location.path) if self.pages else (None, None, "")
        specs = page.kind.specs if isinstance(page, _ListPage) else (page.specs if page is not None else ())
        labels = {}
        for spec in specs:
            if spec.kind != "title":
                labels.setdefault(spec.key.rsplit(".", 1)[-1], spec.label.split(" (")[0])
                labels.setdefault(spec.key, spec.label.split(" (")[0])
        labels.setdefault("what_if", "what-if event")
        return labelled(text, lambda code: labels.get(code, labels.get(code.rsplit(".", 1)[-1], "")))
