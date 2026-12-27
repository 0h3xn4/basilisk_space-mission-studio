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
"""The app's look drawn in C++ (``cpp/style``, decision CPP-11): the style
sheet of ``qss.py`` without Qt's own style-sheet style.

Qt's works a widget's rules out again and again: two thirds of the app's
start, and a second and a half for a change of theme. The C++ style reads
the same sheet once and keeps the rules of each kind of widget.

Without the library ``sms_style`` (``gui.native_widgets``) :func:`library`
is None, and :func:`theme.apply_theme` hands the sheet to Qt, as before.
"""

from __future__ import annotations

import ctypes
import logging
from ctypes import c_char_p, c_int, c_void_p

from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QLabel, QProxyStyle
from shiboken6 import Shiboken

from .. import native_widgets
from . import combo, dialogs, tooltips
from .icons import icon
from .style import MESSAGE_ICONS

_log = logging.getLogger(__name__)
_POLISHED = ctypes.CFUNCTYPE(None, c_int, c_void_p)
_SIGNATURES = {
    "sms_style_new": (c_void_p, [_POLISHED]),
    "sms_style_sheet": (c_char_p, [c_void_p, c_char_p]),
    "sms_style_icon": (None, [c_void_p, c_int, c_void_p]),
}
#: What each kind of widget gets as Qt polishes it, as :meth:`theme.style.AppStyle.polish` gives it.
_PREPARED = {"c": (QComboBox, combo.prepare), "d": (QDialog, dialogs.prepare), "t": (QLabel, tooltips.prepare)}
_style: list = []  # the style in use: (its address, PySide6's object for it, its sheet)


def library() -> ctypes.CDLL | None:
    """The library, or None where this installation has none that fits."""
    return native_widgets.library("sms_style", "SMS_STYLE_LIBRARY", 1, _SIGNATURES)


@_POLISHED
def _polished(kind: int, address: int) -> None:
    wanted, prepare = _PREPARED[chr(kind)]
    prepare(native_widgets.adopt(address, wanted))


def in_place(app: QApplication) -> bool:
    """Whether ``app`` is drawn by the C++ style."""
    return bool(_style) and Shiboken.isValid(_style[0][1]) and app.style() is _style[0][1]


def new() -> QProxyStyle:
    """A new C++ style, for ``app.setStyle``, which takes it."""
    address = library().sms_style_new(_polished)
    _style[:] = [(address, native_widgets.adopt(address, QProxyStyle), "")]
    return _style[0][1]


def sheet() -> str:
    """The style sheet the C++ style draws with ("": none)."""
    return _style[0][2] if _style else ""


def show(sheet: str) -> None:
    """Draw the app with ``sheet`` from now on (an empty one: plain Fusion),
    and its message boxes with the theme's icons."""
    address, style, _sheet = _style[0]
    _style[0] = (address, style, sheet)
    for standard, named in MESSAGE_ICONS.items():
        shown = icon(*named)  # kept until the style has its copy
        library().sms_style_icon(address, standard.value, Shiboken.getCppPointer(shown)[0])
    problems = library().sms_style_sheet(address, sheet.encode()).decode()
    if problems:
        _log.warning("The C++ style cannot read these parts of the app's style sheet: %s", problems)
