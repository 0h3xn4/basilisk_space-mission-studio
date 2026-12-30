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

"""The modules of a run that work in each step, in C++ (``cpp/step_modules``,
decision STEP-1): an extension of Basilisk, made in Basilisk's own way.

It comes with the installers, in the package's folder
``_native/step_modules``; ``SMS_STEP_MODULES_LIBRARY`` names another folder (a
developer's build). An install from source has none and takes the modules in
Python, which give the same numbers and need more time.
``SMS_STEP_MODULES_LIBRARY=none`` takes them too, to compare.
"""

from __future__ import annotations

import importlib
import logging
import os
import sys
from functools import lru_cache
from pathlib import Path
from types import ModuleType

import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import sysModel

_log = logging.getLogger(__name__)

_PACKAGE = "_sms_native_step_modules"


@lru_cache(maxsize=1)
def extension() -> ModuleType | None:
    """The extension's module, or None where this installation has none or
    its Basilisk is another one than the extension was built for."""
    folder = Path(os.environ.get("SMS_STEP_MODULES_LIBRARY")
                  or Path(__file__).parents[1] / "_native" / "step_modules")
    if not (folder / "sms_step_modules.py").is_file():
        return None
    # The folder is no part of the package in a developer's build, so it gets a name of its own.
    package = ModuleType(_PACKAGE)
    package.__path__ = [str(folder.resolve())]
    sys.modules[_PACKAGE] = package
    try:
        importlib.import_module(f"{_PACKAGE}._bsk_compatibility").check_basilisk_compatibility()
        return importlib.import_module(f"{_PACKAGE}.sms_step_modules")
    except ImportError as error:
        _log.warning("The step modules in %s cannot be used, runs take longer: %s", folder, error)
        return None


def base(name: str, in_python: type) -> type:
    """What a module's class derives from: the extension's class ``name``,
    or ``in_python`` where there is no extension. Both have the same
    messages and settings. The class itself only sets them, so no step runs
    Python when its base is in C++."""
    found = extension()
    if found is None:
        return in_python
    native = getattr(found, name)

    def start(self):
        native.__init__(self)
        # An extension counts its modules by itself, so its numbers would be those of Basilisk's first modules.
        self.moduleID = sysModel.SysModel().moduleID

    return type(name, (native,), {"__init__": start, "__doc__": native.__doc__})


class LogInterval:
    """``logThinner`` of a module that keeps its own log: the interval [s]
    between its records, under the name of ``orbit_maintenance.LogThinner``."""

    def __init__(self, module):
        self._module = module

    @property
    def intervalS(self) -> float:  # noqa: N802
        return self._module.logInterval

    @intervalS.setter
    def intervalS(self, value) -> None:  # noqa: N802
        self._module.logInterval = float(value or 0.0)
