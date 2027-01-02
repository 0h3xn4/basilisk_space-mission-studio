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

"""The controllers' extension of Basilisk (``cpp/controller``): the flight
software modules of the app in C. ``designedController`` runs a user's own
table each step (decision CTL-7), ``rodMomentumManagement`` the magnetic
torque rods (decision ROD-2).

It comes with the installers, in the package's folder
``_native/controller``; ``SMS_CONTROLLER_LIBRARY`` names another folder (a
developer's build). An install from source has none, and refuses a run with
a user's table: there is no version of it in Python (decision NP-1). For the
rods it takes the same module in Python (``engine.rod_momentum``).
"""

from __future__ import annotations

import importlib
import logging
import os
import sys
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Any

_log = logging.getLogger(__name__)

PACKAGE = "_sms_native_controller"
MISSING = ("Your own controller needs the app's module for it, and this installation has none. The installers bring "
           "it; for an install from source, build cpp/controller and set SMS_CONTROLLER_LIBRARY to its folder.")


def _folder() -> Path:
    return Path(os.environ.get("SMS_CONTROLLER_LIBRARY") or Path(__file__).parents[1] / "_native" / "controller")


def installed() -> bool:
    """Whether this installation has the extension; it is not loaded for the answer."""
    return (_folder() / "designedController.py").is_file()


@lru_cache(maxsize=1)
def extension() -> ModuleType:
    """The extension's module. ``RuntimeError`` where this installation has
    none, or its Basilisk is another one than the extension was built for."""
    if not installed():
        raise RuntimeError(MISSING)
    try:
        return _load("designedController")
    except ImportError as error:
        raise RuntimeError(f"The app's module for your own controller, in {_folder()}, cannot be used: {error}") from error


def _load(name: str) -> ModuleType:
    """The module ``name`` of the extension. ``ImportError`` where its
    Basilisk is another one than the extension was built for."""
    path = [str(_folder().resolve())]
    if getattr(sys.modules.get(PACKAGE), "__path__", None) != path:
        # The folder is no part of the package in a developer's build, so it gets a name of its own.
        package = ModuleType(PACKAGE)
        package.__path__ = path
        sys.modules[PACKAGE] = package
    importlib.import_module(f"{PACKAGE}._bsk_compatibility").check_basilisk_compatibility()
    return importlib.import_module(f"{PACKAGE}.{name}")


@lru_cache(maxsize=1)
def _rod_momentum() -> ModuleType | None:
    if not (_folder() / "rodMomentumManagement.py").is_file():
        return None
    try:
        return _load("rodMomentumManagement")
    except ImportError as error:
        _log.warning("The module of the torque rods in %s cannot be used, runs take longer: %s", _folder(), error)
        return None


def rod_momentum() -> Any:
    """A new ``rodMomentumManagement`` in C, or None where this installation
    has none (``engine.rod_momentum`` then makes the one in Python)."""
    found = _rod_momentum()
    if found is None:
        return None
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import sysModel

    made = found.rodMomentumManagement()
    # An extension counts its modules by itself, so its numbers would be those of Basilisk's first modules.
    made.moduleID = sysModel.SysModel().moduleID
    return made
