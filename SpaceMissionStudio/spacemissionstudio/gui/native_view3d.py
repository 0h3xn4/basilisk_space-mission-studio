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
"""Results › 3D View drawn by the C++ widget ``MissionView`` (``cpp/view3d``,
decision CPP-9) in place of the web page: OpenGL in a thread of its own,
nothing web based. It takes the same data and does the same things, by the
same names, as the page (``gui/assets/mission_view/mission_view.js``).

Without the library ``sms_view3d`` (``gui.native_widgets``) :func:`library`
is None and the page shows the view, as before.
"""

from __future__ import annotations

import ctypes
import json
from ctypes import POINTER, c_char_p, c_double, c_int, c_int64, c_void_p
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QWidget

from . import native_widgets

_REDUCED = ctypes.CFUNCTYPE(None, c_int)
_DETAILS = ctypes.CFUNCTYPE(None, c_char_p, c_int)
#: What the user did in a model view, and its value as JSON (``gui.native_model_view``).
DONE = ctypes.CFUNCTYPE(None, c_int, c_char_p)
_TAKE = ctypes.CFUNCTYPE(None, c_void_p, c_int64)
_SIGNATURES = {
    "sms_mission_view_new": (c_void_p, [c_void_p, c_char_p, _REDUCED, _DETAILS]),
    "sms_mission_view_do": (c_int, [c_void_p, c_char_p, c_char_p]),
    "sms_mission_view_state": (None, [c_void_p, _TAKE]),
    "sms_mission_view_picture": (None, [c_void_p, c_int, _TAKE]),
    "sms_model_view_new": (c_void_p, [c_void_p, DONE]),
    "sms_model_view_set": (c_int, [c_void_p, c_char_p, POINTER(c_double), POINTER(c_int64), c_int64]),
    "sms_model_view_state": (None, [c_void_p, _TAKE]),
    "sms_model_view_picture": (None, [c_void_p, _TAKE]),
}


def library() -> ctypes.CDLL | None:
    """The library, or None where this installation has none that fits."""
    return native_widgets.library("sms_view3d", "SMS_VIEW3D_LIBRARY", 5, _SIGNATURES)


def taken(function, *values) -> bytes:
    """The bytes that the library's ``function`` hands over."""
    given: list[bytes] = []
    function(*values, _TAKE(lambda at, size: given.append(ctypes.string_at(at, size) if size else b"")))
    return given[0]


class NativeMissionView(QObject):
    """The C++ 3D view of a run."""

    #: It chose reduced quality by itself: True, because the processor draws; False, because frames took too long.
    reduced = Signal(bool)
    #: A click opened or closed a section of the values: its switch (``setToggle``), and whether it is open.
    details = Signal(str, bool)

    def __init__(self, pictures: Path, parent: QWidget | None = None):
        super().__init__(parent)
        from shiboken6 import Shiboken

        self._library = library()
        self._event = _REDUCED(lambda software: self.reduced.emit(bool(software)))  # kept as long as the widget
        self._details = _DETAILS(lambda name, on: self.details.emit(name.decode(), bool(on)))
        self._view = self._library.sms_mission_view_new(
            None if parent is None else Shiboken.getCppPointer(parent)[0], str(pictures).encode(), self._event,
            self._details)
        self.widget = native_widgets.adopt(self._view, QWidget)

    def do(self, what: str, *values: str) -> None:
        """Do ``what`` with ``values``, each a JSON text."""
        if self._library.sms_mission_view_do(self._view, what.encode(), f"[{','.join(values)}]".encode()):
            raise ValueError(f"the 3D view cannot do {what}")

    def state(self) -> dict:
        """What is drawn, by the page's names (``MV.state``)."""
        return json.loads(taken(self._library.sms_mission_view_state, self._view))

    def picture(self, frame: int) -> bytes:
        """Frame ``frame`` as a PNG file, without the time and the names;
        empty where the computer cannot draw."""
        return taken(self._library.sms_mission_view_picture, self._view, frame)
