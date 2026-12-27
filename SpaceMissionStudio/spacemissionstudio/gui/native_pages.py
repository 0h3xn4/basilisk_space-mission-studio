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
"""The C++ pages of fields in this app's forms (``cpp/pages``, decision
CPP-12).

A page shows a record (a part of the scenario) and tells each change of
it. :class:`NativePage` is one of them as a widget of a form here. Its
fields are Qt's own classes (``QCheckBox``, ``QComboBox``, ``QGroupBox``
...), so the form's code uses them as it uses those that it makes itself;
a number field gets the methods of :class:`widgets.PreciseDoubleSpinBox`
(``gui.native_numbers``).

Without the library ``sms_pages`` (``gui.native_widgets``) :func:`library`
is None, and the form builds its own fields, as before.
"""

from __future__ import annotations

import json
import weakref
from dataclasses import asdict, fields, is_dataclass

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QAbstractSpinBox, QFormLayout, QLayout, QTableWidget, QVBoxLayout, QWidget
from shiboken6 import Shiboken

from . import native_widgets
from .native_numbers import CALLED, is_number, library, number
from .theme import numeric_font
from .widgets import finish_form, style_row_numbers

_pages: weakref.WeakValueDictionary = weakref.WeakValueDictionary()  # address of the C++ page: its NativePage


@CALLED
def _edited(page: int, path: bytes, value: bytes) -> None:
    shown = _pages.get(page)
    if shown is not None:
        shown.edited.emit(path.decode(), json.loads(value)[0])
        shown.changed.emit()


@CALLED
def _asked(page: int, what: bytes, of: bytes) -> None:
    shown = _pages.get(page)
    if shown is not None:
        shown.asked.emit(what.decode(), json.loads(of)[0])


class List:
    """What the app's own widgets for a list (``data_handling_editor``'s
    tables, ``number_list.NumberListEditor``) offer, for the C++ one at
    ``path`` of ``page``. ``kind``: the class of an entry. ``whole``: what
    reads a number without a fraction (C++ writes 1.0 as 1)."""

    TABLE = ("from_list", "to_list")
    NUMBERS = ("set_values", "set_rows", "values", "labels", "boxes")

    def __init__(self, page: NativePage, path: str, kind: type | None, whole: type = float) -> None:
        self._page = weakref.ref(page)
        self._path = path
        self._kind, self._whole = kind, whole
        self._boxes: dict[str, QAbstractSpinBox] = {}

    def _read(self) -> dict:
        page = self._page()
        return json.loads(library().sms_pages_entries(page._addresses[self._path]), parse_int=self._whole)

    def from_list(self, entries: list) -> None:
        self._fill([asdict(entry) if is_dataclass(entry) else entry for entry in entries])

    def _fill(self, entries: list) -> None:
        library().sms_pages_fill(self._page()._address, self._path.encode(),
                                 json.dumps([entries], allow_nan=False).encode())

    def to_list(self) -> list:
        """Raises ValueError naming the cell when one does not read."""
        read = self._read()
        if "problem" in read:
            raise ValueError(read["problem"])
        return [self._kind(**entry) if self._kind is not None else entry for entry in read["entries"]]

    def values(self) -> list[float]:
        return self._read()["entries"]

    def labels(self) -> list[str]:
        return self._read()["names"]

    def boxes(self) -> list[QAbstractSpinBox]:
        for address in self._read()["fields"]:  # a row that is not shown any more keeps its field
            if address not in self._boxes:
                self._boxes[address] = number(native_widgets.adopt(int(address), QAbstractSpinBox))
        return [self._boxes[address] for address in self._read()["fields"]]

    def set_values(self, values) -> None:
        self._fill([float(value) for value in values])

    def set_rows(self, labels, values) -> None:
        library().sms_pages_names(self._page()._addresses[self._path], json.dumps(list(labels)).encode())
        self.set_values(values)


class Readout:
    """What :class:`value_sheet.ValueSheet` (``rows``, ``value``) and
    :class:`value_sheet.NoteList` (``text``) say, for what the app told
    ``page`` under ``name``."""

    def __init__(self, page: NativePage, name: str) -> None:
        self._page, self._name = page, name

    @property
    def rows(self) -> list:
        return self._page.told.get(self._name) or []

    @property
    def notes(self) -> list[str]:
        return self.rows

    def value(self, name: str) -> str:
        return next((row[1] for row in self.rows if row[0] == name), "")

    def text(self) -> str:
        return "\n".join(row if isinstance(row, str) else " ".join(row) for row in self.rows)


class NativePage(QWidget):
    """The C++ page ``name``; :meth:`load` gives it the record that it shows.
    ``context`` has what it offers beside that (the names of the other
    spacecraft and of the ground stations)."""

    changed = Signal()  # by the user
    edited = Signal(str, object)  # the path of the change and its new value
    asked = Signal(str, object)  # what the user wants beside a change ("download"), and what for
    shown = Signal()

    def __init__(self, name: str, context: dict | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.offers = context
        font = numeric_font()
        library().sms_pages_number_font(Shiboken.getCppPointer(font)[0])
        self._address = library().sms_pages_new(name.encode(), json.dumps(context or {}).encode(), _edited, _asked)
        if not self._address:
            raise ValueError(f"There is no C++ page {name!r}")
        self.form = native_widgets.adopt(self._address, QWidget)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.form)
        _pages[self._address] = self
        # PySide6 drops its object for a widget that C++ made once nothing here holds it, and then those of the C++
        # widgets that were found through it are no longer valid. So the page holds its own, and those above it.
        self._held = [*self.form.findChildren(QLayout), *self.form.findChildren(QWidget)]
        self._above: list[QWidget] = []
        self.told: dict = {}
        self._addresses = {path: int(address) for path, address
                           in json.loads(library().sms_pages_fields(self._address)).items()}

    def load(self, record: dict) -> None:
        """Shows ``record``, the part of the scenario that the page is for,
        as the scenario file writes it. ValueError: it has a number that no
        file can hold (infinity)."""
        library().sms_pages_load(self._address, json.dumps(record, allow_nan=False).encode())

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt override
        above = self.parentWidget()
        self._above = []
        while above is not None:
            if not Shiboken.createdByPython(above):  # a scroll area's viewport, the pages of a tab widget
                self._above.append(above)
            above = above.parentWidget()
        super().showEvent(event)
        self.shown.emit()

    def paths(self) -> list[str]:
        """The path of every field; "path?" is the check box that takes or
        leaves out what is at the path, "path[]" the row of the numbers at
        the path."""
        return list(self._addresses)

    def field(self, path: str) -> QWidget:
        """The field at ``path``, or the group of the record there."""
        field = native_widgets.adopt(self._addresses[path], QWidget)
        return number(field) if is_number(field) else field

    def list(self, path: str, kind: type | None = None) -> QWidget:
        """The table or the list of numbers at ``path``, with the methods of
        this app's own; its parts are attributes (``table``,
        ``add_button``). ``kind``: the class of an entry."""
        field = self.field(path)
        offers = List(self, path, kind)
        for name in List.TABLE if field.findChildren(QTableWidget) else List.NUMBERS:
            setattr(field, name, getattr(offers, name))
        for part in field.findChildren(QWidget):
            name = part.objectName()
            if name and not name.startswith("qt_"):
                setattr(field, name, number(part) if is_number(part) else part)
        return field

    def row_of(self, field: QWidget) -> QFormLayout:
        """The form layout that has ``field`` in one of its rows."""
        return next(rows for rows in self.form.findChildren(QFormLayout) if rows.indexOf(field) >= 0)

    def put(self, path: str, widget: QWidget) -> QWidget:
        """Puts ``widget`` in the place that the page keeps for it."""
        finish_form(widget)  # units in its fields; the page's own grid lines up its labels
        if not widget.findChildren(QFormLayout):  # the numbers of a form have their look now
            style_row_numbers(widget.findChildren(QAbstractSpinBox))
        self._addresses[path] = Shiboken.getCppPointer(widget)[0]
        library().sms_pages_put(self._address, path.encode(), self._addresses[path])
        self._held.append(widget)
        return widget

    def tell(self, values: dict) -> None:
        """Shows what the app worked out from the record (``page_values``)."""
        self.told |= values
        library().sms_pages_tell(self._address, json.dumps(values, allow_nan=False).encode())

    def record(self) -> dict:
        """The record as the page shows it."""
        return json.loads(library().sms_pages_record(self._address))

    def set(self, path: str, value) -> None:
        """Changes one value as the app, not the user."""
        library().sms_pages_set(self._address, path.encode(), json.dumps([value], allow_nan=False).encode())


def fill(form: QWidget, name: str, config, named: dict[str, str], offers: dict | None = None) -> NativePage | None:
    """The C++ page ``name`` with ``config``, for ``form``: its fields become
    attributes of ``form`` (``named``: the attribute and the path of each).
    None: this installation has no C++ pages, or ``config`` has a number that
    no page can take."""
    if library() is None:
        return None
    page = NativePage(name, offers)
    try:
        page.load(asdict(config) if is_dataclass(config) else config)
    except ValueError:
        return None
    for attribute, path in named.items():
        setattr(form, attribute, page.field(path))
    return page


def read(kind: type, record: dict):
    """``record`` of a page as the dataclass ``kind``, its texts without the
    spaces around them. C++ writes 1.0 as 1: a field that is no ``int`` gets
    it back as 1.0."""
    def value_of(value, whole: bool):
        if isinstance(value, list):
            return [value_of(each, whole) for each in value]
        if isinstance(value, str):
            return value.strip()
        return float(value) if type(value) is int and not whole else value

    return kind(**{item.name: value_of(record[item.name], "int" in str(item.type)) for item in fields(kind)
                   if item.name in record})
