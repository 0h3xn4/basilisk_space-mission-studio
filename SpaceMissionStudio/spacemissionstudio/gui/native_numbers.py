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
"""The C++ number fields as this app's own ones, and the library of the
C++ forms that has them (decision CPP-12). Under both ``gui.widgets``,
which looks after every number field, and ``gui.native_pages``.
"""

from __future__ import annotations

import ctypes
import weakref
from ctypes import c_char_p, c_double, c_int, c_void_p

from PySide6.QtCore import SIGNAL, QObject, SignalInstance
from PySide6.QtWidgets import QAbstractSpinBox, QWidget
from shiboken6 import Shiboken

from . import native_widgets

CALLED = ctypes.CFUNCTYPE(None, c_void_p, c_char_p, c_char_p)
_SIGNATURES = {
    "sms_pages_new": (c_void_p, [c_char_p, c_char_p, CALLED, CALLED]),
    "sms_pages_load": (c_int, [c_void_p, c_char_p]),
    "sms_pages_set": (None, [c_void_p, c_char_p, c_char_p]),
    "sms_pages_fill": (None, [c_void_p, c_char_p, c_char_p]),
    "sms_pages_record": (c_char_p, [c_void_p]),
    "sms_pages_fields": (c_char_p, [c_void_p]),
    "sms_pages_put": (None, [c_void_p, c_char_p, c_void_p]),
    "sms_pages_tell": (None, [c_void_p, c_char_p]),
    "sms_pages_entries": (c_char_p, [c_void_p]),
    "sms_pages_names": (None, [c_void_p, c_char_p]),
    "sms_pages_number_font": (None, [c_void_p]),
    "sms_pages_range": (None, [c_void_p, c_double, c_double]),
    "sms_pages_convert": (c_char_p, [c_char_p, c_char_p, c_char_p]),
}
_NUMBER = "sms::NumberField"
_VALUE_CHANGED = SIGNAL("valueChanged(double)")


def library() -> ctypes.CDLL | None:
    """The library, or None where this installation has none that fits."""
    return native_widgets.library("sms_pages", "SMS_PAGES_LIBRARY", 1, _SIGNATURES)


class _ValueChanged:
    """``valueChanged`` of a number field, as PySide6 gives a signal that it knows."""

    def __init__(self, field: QAbstractSpinBox) -> None:
        self._field = weakref.ref(field)

    def connect(self, slot) -> None:
        """``slot``: a function, or a signal without a value."""
        if isinstance(slot, SignalInstance):
            signal, slot = slot, lambda _value: signal.emit()
        QObject.connect(self._field(), _VALUE_CHANGED, slot)

    def disconnect(self, slot) -> None:
        if not QObject.disconnect(self._field(), _VALUE_CHANGED, slot):
            raise RuntimeError(f"{slot!r} is not connected to the field's valueChanged")


class _Number:
    """What a :class:`widgets.PreciseDoubleSpinBox` offers and Qt's own class
    does not, for one C++ number field. It holds the field weakly, because
    the field holds it."""

    METHODS = ("value", "setValue", "minimum", "maximum", "setMinimum", "setMaximum", "setRange", "singleStep",
               "setSingleStep", "decimals", "setDecimals", "prefix", "setPrefix", "suffix", "setSuffix", "text", "cleanText",
               "specialValueText", "setSpecialValueText", "typed_problem", "out_of_range_value")

    def __init__(self, field: QAbstractSpinBox) -> None:
        self._field = weakref.ref(field)

    def _get(self, name: str):
        return self._field().property(name)

    def value(self) -> float | int:
        value = self._get("value")
        return int(value) if self._get("whole") else value

    def setValue(self, value: float) -> None:  # noqa: N802 -- Qt API name
        self._field().setProperty("value", float(value))

    def minimum(self) -> float:
        return self._get("minimum")

    def maximum(self) -> float:
        return self._get("maximum")

    def setRange(self, minimum: float, maximum: float) -> None:  # noqa: N802 -- Qt API name
        library().sms_pages_range(Shiboken.getCppPointer(self._field())[0], minimum, maximum)

    def setMinimum(self, minimum: float) -> None:  # noqa: N802 -- Qt API name
        self.setRange(minimum, max(minimum, self.maximum()))

    def setMaximum(self, maximum: float) -> None:  # noqa: N802 -- Qt API name
        self.setRange(min(maximum, self.minimum()), maximum)

    def singleStep(self) -> float:  # noqa: N802 -- Qt API name
        return self._get("singleStep")

    def setSingleStep(self, step: float) -> None:  # noqa: N802 -- Qt API name
        self._field().setProperty("singleStep", float(step))

    def decimals(self) -> int:
        return self._get("decimals")

    def setDecimals(self, decimals: int) -> None:  # noqa: N802 -- Qt API name
        self._field().setProperty("decimals", decimals)

    def prefix(self) -> str:
        return self._get("prefix")

    def setPrefix(self, prefix: str) -> None:  # noqa: N802 -- Qt API name
        self._field().setProperty("prefix", prefix)

    def suffix(self) -> str:
        return self._get("suffix")

    def setSuffix(self, suffix: str) -> None:  # noqa: N802 -- Qt API name
        self._field().setProperty("suffix", suffix)

    def text(self) -> str:
        return self._get("shownText")

    def cleanText(self) -> str:  # noqa: N802 -- Qt API name
        return self._get("text").strip()

    def specialValueText(self) -> str:  # noqa: N802 -- Qt API name
        return self._get("specialValueText")

    def setSpecialValueText(self, text: str) -> None:  # noqa: N802 -- Qt API name
        self._field().setProperty("specialValueText", text)

    def typed_problem(self) -> str | None:
        return self._get("typedProblem") or None

    def out_of_range_value(self) -> float | int | None:
        return self.value() if self._get("outOfRange") else None


def is_number(widget: QWidget) -> bool:
    """Whether ``widget`` is a C++ number field."""
    return isinstance(widget, QAbstractSpinBox) and widget.metaObject().className() == _NUMBER


def number(field: QAbstractSpinBox) -> QAbstractSpinBox:
    """``field``, a C++ number field, with the methods and the signal of this
    app's own number fields."""
    if "typed_problem" not in vars(field):
        offers = _Number(field)
        for name in _Number.METHODS:
            setattr(field, name, getattr(offers, name))
        field.valueChanged = _ValueChanged(field)
    return field
