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

"""The ground link's extension of Basilisk (``cpp/ground_link``, decision
GL-28): the modules in C++ that make a run's packets. In a step only they
run; Python sets them up before it (decision NP-1).

It comes with the installers, in the package's folder
``_native/ground_link``; ``SMS_GROUND_LINK_LIBRARY`` names another folder (a
developer's build). An install from source has none, and so no ground link:
there is no version of it in Python. The XTCE file needs no extension.
"""

from __future__ import annotations

import importlib
import logging
import os
import sys
from functools import lru_cache
from pathlib import Path
from types import ModuleType

_log = logging.getLogger(__name__)

_PACKAGE = "_sms_native_ground_link"


@lru_cache(maxsize=1)
def extension() -> ModuleType | None:
    """The extension's module, or None where this installation has none or
    its Basilisk is another one than the extension was built for."""
    folder = Path(os.environ.get("SMS_GROUND_LINK_LIBRARY") or Path(__file__).parents[1] / "_native" / "ground_link")
    if not (folder / "sms_ground_link.py").is_file():
        return None
    # The folder is no part of the package in a developer's build, so it gets a name of its own.
    package = ModuleType(_PACKAGE)
    package.__path__ = [str(folder.resolve())]
    sys.modules[_PACKAGE] = package
    try:
        importlib.import_module(f"{_PACKAGE}._bsk_compatibility").check_basilisk_compatibility()
        return importlib.import_module(f"{_PACKAGE}.sms_ground_link")
    except ImportError as error:
        _log.warning("The ground link in %s cannot be used: %s", folder, error)
        return None


def telemetry(described, tai_start_ns: int, interval_ns: dict[int, int] | None = None):
    """The module that makes the packets of ``described``
    (:func:`~.description.describe`) in each step: ``interval_ns`` from one
    packet of an APID to the next, 0 (the default) for one in each step.
    ``tai_start_ns`` is the start of the run as TAI since 1958. Add it to a
    task after every module whose messages it reads."""
    module = extension().GroundTelemetry()
    module.ModelTag = "GroundTelemetry"
    module.setStart(tai_start_ns)
    for packet in described.description.packets:
        module.addPacket(packet.apid, (interval_ns or {}).get(packet.apid, 0))
        for value, place in zip(packet.values, described.places[packet.apid], strict=True):
            module.addValue(place.address, value.octets, place.header)
    return module
