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

"""The controller's extension of Basilisk (``cpp/controller``, decision
CTL-7): the module in C that runs a user's own table each step.

It comes with the installers, in the package's folder
``_native/controller``; ``SMS_CONTROLLER_LIBRARY`` names another folder (a
developer's build). An install from source has none, and refuses a run with
such a table: there is no version of it in Python (decision NP-1).
"""

from __future__ import annotations

import importlib
import os
import sys
from functools import lru_cache
from pathlib import Path
from types import ModuleType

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
    folder = _folder()
    # The folder is no part of the package in a developer's build, so it gets a name of its own.
    package = ModuleType(PACKAGE)
    package.__path__ = [str(folder.resolve())]
    sys.modules[PACKAGE] = package
    try:
        importlib.import_module(f"{PACKAGE}._bsk_compatibility").check_basilisk_compatibility()
        return importlib.import_module(f"{PACKAGE}.designedController")
    except ImportError as error:
        raise RuntimeError(f"The app's module for your own controller, in {folder}, cannot be used: {error}") from error
