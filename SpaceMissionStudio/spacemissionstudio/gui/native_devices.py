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
"""The C++ lists of a spacecraft's sensors and actuators
(``cpp/pages/device_list.cpp``, decision CPP-12) in this app's form.

:func:`kinds` says what the kinds of device are, their parameters, notes
and catalogue; :func:`attach` gives a list the methods of
:class:`sensor_actuator_editor.SensorActuatorListWidget`."""

from __future__ import annotations

import copy
import dataclasses
import functools
import json
from types import SimpleNamespace

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QWidget

from ..engine.device_catalog import catalog_entries_for_kind
from ..schema.scenario import RW_TYPES, THRUSTER_TYPES
from . import native_pages, native_params, sensor_actuator_editor as python_editor
from .feedback import show_toast
from .field_text import kind_label
from .native_params import as_file

_OPTIONS = {"rw_type": (list(RW_TYPES), False), "thruster_type": (list(THRUSTER_TYPES), False)}


def _rows(kind: str) -> list:
    return python_editor._KIND_PARAM_SPECS.get(kind, [])


@functools.cache
def kinds(names: tuple[str, ...]) -> list[dict]:
    """What the C++ list offers for each kind of device in ``names``."""
    return [{"kind": kind, "label": kind_label(kind), "hint": python_editor._hint_text(kind),
             "params": native_params.rows(_rows(kind), _OPTIONS),
             "template": python_editor._ItemEditorDialog._default_params(kind),
             "catalog": [_product(entry) for entry in catalog_entries_for_kind(kind)]} for kind in names]


def _product(entry) -> dict:
    return {"name": entry.display_name, "title": f"{entry.manufacturer} {entry.product_name}", "country": entry.country,
            "description": entry.description, "heritage": entry.heritage, "procurement": entry.procurement_status,
            "procurementTone": python_editor._status_tone(entry), "exportControl": entry.itar_free_note,
            "source": entry.source_url, "params": entry.params,
            "notes": python_editor._readable_param_names(entry.kind, entry.notes)}


class _Relay(QObject):
    changed = Signal()


class _Devices:
    """The list at ``path`` of ``page``, of devices of the class ``kind``."""

    def __init__(self, page: native_pages.NativePage, path: str, kind: type, widget: QWidget) -> None:
        self._list = native_pages.List(page, path, None, whole=int)
        self._path, self._kind = path, kind
        self._items: list = []
        self._relay = _Relay(widget)
        self.changed = self._relay.changed
        page.edited.connect(self._told)
        parts = {name: widget.findChild(QWidget, name) for name in (
            "device_form", "kind_combo", "name_edit", "hint_label", "catalog_combo", "apply_catalog_button",
            "reset_template_button", "params_edit", "advanced_toggle", "problem_label")}
        self._form = SimpleNamespace(
            **parts, param_form=SimpleNamespace(extra_params=lambda: json.loads(parts["params_edit"].toPlainText())),
            isVisible=parts["device_form"].isVisible)
        self._names = widget.findChild(QWidget, "list_widget")

    @property
    def form(self) -> SimpleNamespace | None:
        """The parts of the form of the selected device, as :class:`inline_form.InlineForm` has them."""
        return self._form if self._names.currentRow() >= 0 else None

    def flush(self) -> None:
        """Nothing waits: an edit is applied at once."""

    def to_list(self) -> list:
        entries = self._list.to_list()
        if entries != [self._entry(item) for item in self._items]:
            self._items = self._read(entries)
        return list(self._items)

    def _read(self, entries: list[dict]) -> list:
        """The devices of ``entries``; one that was there before keeps what
        the list does not show."""
        named = {item.name: item for item in self._items}
        selected, typed = self._names.currentRow(), {}  # what the user typed there: 1.0 is not 1 in the file
        try:
            typed = self._form.param_form.extra_params()
        except ValueError:
            pass
        items = []
        for row, entry in enumerate(entries):
            before = named.get(entry["name"])
            if before is None and len(entries) == len(self._items):
                before = self._items[row]  # renamed
            known = typed if row == selected else {}
            if before is None:
                items.append(self._kind(kind=entry["kind"], name=entry["name"],
                                        params=as_file(_rows(entry["kind"]), entry["params"], known)))
            elif self._entry(before) == entry:
                items.append(before)
            else:
                items.append(dataclasses.replace(before, kind=entry["kind"], name=entry["name"],
                                                 params=as_file(_rows(entry["kind"]), entry["params"], before.params | known)))
        return items

    @staticmethod
    def _entry(item) -> dict:
        return {"kind": item.kind, "name": item.name, "params": item.params,
                "mount": dataclasses.asdict(item.mount) if item.mount is not None else None}

    def from_list(self, items: list) -> None:
        self._items = list(items)
        self._list.from_list([self._entry(item) for item in self._items])

    def add_items(self, items: list) -> None:
        """Appends ``items`` (devices made elsewhere, e.g. found in an IDM-CIC model)."""
        if items:
            self.from_list(self.to_list() + list(items))
            self.changed.emit()

    def set_mounts(self, mounts: dict) -> None:
        """Gives each device named in ``mounts`` that mount."""
        before = self.to_list()
        items = [dataclasses.replace(item, mount=copy.deepcopy(mounts[item.name]))
                 if item.name in mounts and item.mount != mounts[item.name] else item for item in before]
        if any(new is not old for new, old in zip(items, before)):
            self.from_list(items)
            self.changed.emit()

    def _told(self, path: str, _entries: list) -> None:
        if path != self._path:
            return
        before, now = self._items, self.to_list()
        if len(now) != len(before):
            longer, shorter = (now, before) if len(now) > len(before) else (before, now)
            names = {item.name for item in shorter}
            for item in longer:
                if item.name not in names:
                    text = f"{kind_label(item.kind)}: {item.name!r}"
                    if longer is now:
                        show_toast(self._names.window(), f"Added {text}")
                    else:
                        show_toast(self._names.window(), f"Removed {text}", kind="info")
        self.changed.emit()


def attach(page: native_pages.NativePage, path: str, kind: type) -> QWidget:
    """The list at ``path`` of ``page`` with the methods of this app's own."""
    widget = page.field(path)
    devices = _Devices(page, path, kind, widget)
    for name in ("to_list", "from_list", "add_items", "set_mounts", "changed"):
        setattr(widget, name, getattr(devices, name))
    for name in ("list_widget", "add_button", "remove_button"):
        setattr(widget, name, widget.findChild(QWidget, name))
    widget.inline = devices
    return widget
