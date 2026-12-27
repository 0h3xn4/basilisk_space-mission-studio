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
"""The C++ widgets in this app's windows (decision CPP-4): their libraries
come with the installers, in the package's folder ``_native``, or are named
by an environment variable (a developer's build). They use the Qt that
PySide6 brings, so they must be built for the same version."""

from __future__ import annotations

import ctypes
import logging
import os
import sys
import weakref
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QObject, qVersion
from shiboken6 import Shiboken

_log = logging.getLogger(__name__)
_FOLDER = Path(__file__).parents[1] / "_native"


def library(name: str, variable: str, abi: int, signatures: dict) -> ctypes.CDLL | None:
    """The library ``name``, from ``_native`` or the file that the
    environment ``variable`` names, with the interface ``abi`` and its
    functions' ``signatures`` (result, arguments); None where this
    installation has none that fits."""
    file = f"lib{name}.dll" if sys.platform == "win32" else f"lib{name}.so"
    loaded = _load(name, os.environ.get(variable) or str(_FOLDER / file), abi)
    if loaded is not None:
        for function, (result, arguments) in signatures.items():
            getattr(loaded, function).restype = result
            getattr(loaded, function).argtypes = arguments
    return loaded


@lru_cache(maxsize=8)
def _load(name: str, path: str, abi: int) -> ctypes.CDLL | None:
    if not Path(path).is_file():
        return None
    try:
        import PySide6.QtSvg  # noqa: F401 -- a library takes PySide6's Qt, which must be loaded before it
        import PySide6.QtWidgets  # noqa: F401 -- the same

        loaded = ctypes.CDLL(str(Path(path).resolve()))
        qt = getattr(loaded, f"{name}_qt")
        qt.restype = ctypes.c_char_p
        built, made = qt().decode(), getattr(loaded, f"{name}_abi")()
        if made != abi or built.split(".")[:2] != qVersion().split(".")[:2]:
            raise OSError(f"interface {made} for Qt {built}, not {abi} for Qt {qVersion()}")
    except (OSError, AttributeError, ImportError) as error:
        _log.warning("The C++ widgets in %s cannot be used (%s); a web page takes their place", path, error)
        return None
    return loaded


def adopt(address: int, kind: type) -> QObject:
    """PySide6's object, of the class ``kind``, for what a library made at
    ``address``. It ends with the C++ object. ``wrapInstance`` alone does
    not see to that: its object stays "valid" for memory that Qt has freed,
    and once Qt puts another object there PySide6 takes the one for the
    other, which ends the process."""
    known = Shiboken.wrapInstance(address, kind)
    if not Shiboken.createdByPython(known) and not hasattr(known, _ADOPTED):
        setattr(known, _ADOPTED, True)
        mine = weakref.ref(known)
        known.destroyed.connect(lambda *_: _end(mine()))
    return known


_ADOPTED = "_sms_adopted"


def _end(known: QObject | None) -> None:
    if known is not None:
        Shiboken.invalidate(known)
