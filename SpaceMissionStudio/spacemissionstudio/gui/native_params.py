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

"""The rows of parameters of a C++ page (``cpp/pages/param_editor.h``) for
this app's Python code: :class:`NativeParams` offers what
:class:`param_form.ParamForm` does."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QCheckBox, QWidget

from . import field_paths, native_pages
from .param_form import _native_row, is_vector


def rows(specs: list, options: dict | None = None) -> list[dict]:
    """``specs`` as the C++ rows take them, the required ones first."""
    return [_native_row(spec, (options or {}).get(spec.key)) for spec in sorted(specs, key=lambda spec: not spec.required)]


def as_file(specs: list, params: dict, before: dict) -> dict:
    """``params``, which JSON brought from C++, as the scenario file writes
    them: whole numbers only where the parameter is one, a value that is
    still the one of ``before`` as it was, those without a row first and in
    the order that they have there."""
    known = {spec.key: spec for spec in sorted(specs, key=lambda spec: not spec.required)}
    values = {}
    others = [key for key in before if key in params] + [key for key in params if key not in before]
    for key in [key for key in others if key not in known] + [key for key in known if key in params]:
        value = params[key]
        if key in before and before[key] == value and isinstance(before[key], bool) == isinstance(value, bool):
            value = before[key]
        elif key in known and is_vector(known[key]):
            value = [float(part) for part in value]
        elif key in known and isinstance(value, int) and isinstance(known[key].example, float):
            value = float(value)
        values[key] = value
    return values


class NativeParams:
    """The parameters at ``path`` of ``page``. ``specs()`` gives those that
    have a row now, ``before`` the ones of the file."""

    def __init__(self, page: native_pages.NativePage, path: str, specs: Callable[[], list], before: dict) -> None:
        self._page, self._path, self._specs, self._before = page, path, specs, before
        self.editor = page.field(path)
        self.elsewhere_label = self.editor.findChild(QWidget, "elsewhere_label")
        self._held: list[QWidget] = []  # what C++ made is gone from Python once nothing here holds it

    @property
    def fields(self) -> dict:
        """key: (spec, include checkbox or None, field)."""
        shown = next(form for form in self.editor.findChildren(QWidget, "smsNativeForm") if not form.isHidden())
        found: dict = {}
        self._held = shown.findChildren(QWidget)
        for widget in self._held:
            key = field_paths.own_tag(widget)
            if key:
                found.setdefault(key, []).append(widget)
        fields = {}
        for spec in self._specs():
            ticks = [] if spec.required else [each for each in found[spec.key] if isinstance(each, QCheckBox)][:1]
            field = next(each for each in found[spec.key] if each not in ticks)
            if native_pages.is_number(field):
                native_pages.number(field)
            fields[spec.key] = (spec, ticks[0] if ticks else None, field)
        return fields

    def include_box(self, key: str) -> QCheckBox | None:
        return self.fields[key][1] if key in self.fields else None

    def widget(self, key: str) -> QWidget | None:
        return self.fields[key][2] if key in self.fields else None

    def set_value(self, key: str, value) -> None:
        """Ticks the parameter and gives it ``value``."""
        self._page.set(self._path, self._page.record()[self._path] | {key: value})
        self._page.changed.emit()

    def extra_params(self) -> dict:
        """Those without a row, which stay as the file has them."""
        known = {spec.key for spec in self._specs()}
        return {key: value for key, value in self.params().items() if key not in known}

    def params(self) -> dict:
        return as_file(self._specs(), self._page.record()[self._path], self._before)

    def form_params(self) -> dict:
        """Those with a row."""
        keys = {spec.key for spec in self._specs()}
        return {key: value for key, value in self.params().items() if key in keys}
