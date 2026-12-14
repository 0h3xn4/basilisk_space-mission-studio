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

"""One display unit per quantity (audit 2026-12 HF-14): a field shows a
value of the scenario file in the unit the rest of the app shows that
quantity in, and the file keeps its own unit.

* altitudes and heights in km (the file: ``altitude_m`` in m);
* angular rates in deg/s (the file: ``..._rad_s`` in rad/s).

A box holds the shown value; :func:`set_file_value` and :func:`file_value`
convert. A value the user did not change goes back to the file as it came,
bit for bit: ``x * 180 / pi * pi / 180`` is not always ``x``, and opening
and saving a scenario must not change it."""

from __future__ import annotations

import math

from PySide6.QtWidgets import QAbstractSpinBox

M_TO_KM = 1.0e-3  # the box shows km, the file has m
RAD_TO_DEG = 180.0 / math.pi  # the box shows deg (deg/s), the file has rad (rad/s)

_FILE_VALUE = "_sms_file_value"
_SHOWN_VALUE = "_sms_shown_value"
_FACTOR = "_sms_display_factor"


def set_file_value(box: QAbstractSpinBox, value: float, factor: float) -> None:
    """Show the file's ``value`` in ``box`` as ``value * factor``."""
    box.setValue(value * factor)
    setattr(box, _FACTOR, factor)
    setattr(box, _FILE_VALUE, value)
    setattr(box, _SHOWN_VALUE, box.value())  # as the box holds it (its range and storage decimals applied)


def file_value(box: QAbstractSpinBox, factor: float | None = None) -> float:
    """The value for the file: the one that came from it while the box still
    shows it, else the box's value divided by the factor."""
    factor = getattr(box, _FACTOR, factor if factor is not None else 1.0)
    shown = box.value()
    if hasattr(box, _FILE_VALUE) and shown == getattr(box, _SHOWN_VALUE):
        return getattr(box, _FILE_VALUE)
    return shown / factor


def text_from_file(value: float, factor: float) -> str:
    """A table cell's text for the file's ``value`` (the shortest that reads back)."""
    return f"{float(repr(value * factor)):.12g}"


def file_from_text(text: str, factor: float, original: float | None = None) -> float:
    """The file value of a table cell's ``text``; ``original`` when the
    text is still the one :func:`text_from_file` gave for it."""
    if original is not None and text == text_from_file(original, factor):
        return original
    return float(text) / factor
