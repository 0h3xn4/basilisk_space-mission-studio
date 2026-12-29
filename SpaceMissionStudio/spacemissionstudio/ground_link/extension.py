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

from ..fsw_export.packets import SCALARS
from .events import EVENT, KINDS, LINK_STATUS
from .model import Place

_log = logging.getLogger(__name__)

_PACKAGE = "_sms_native_ground_link"


def _folder() -> Path:
    return Path(os.environ.get("SMS_GROUND_LINK_LIBRARY") or Path(__file__).parents[1] / "_native" / "ground_link")


def installed() -> bool:
    """Whether this installation has the extension; it is not loaded for the answer."""
    return (_folder() / "sms_ground_link.py").is_file()


@lru_cache(maxsize=1)
def extension() -> ModuleType | None:
    """The extension's module, or None where this installation has none or
    its Basilisk is another one than the extension was built for."""
    if not installed():
        return None
    folder = _folder()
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


def telemetry(described, link, interval_ns: dict[int, int] | None = None, offset_ns: int = 0):
    """The module that makes and sends the packets of ``described``
    (:func:`~.description.describe`) through ``link``, a ``GroundLink`` of
    the extension that must live longer: ``interval_ns`` from one packet of
    an APID to the next, 0 (the default) for one in each step; ``offset_ns``
    is the time from the start of the run to that of this simulation. Add it
    to a task after every module whose messages it reads."""
    module = extension().GroundTelemetry()
    module.ModelTag = "GroundTelemetry"
    module.setLink(link, offset_ns)
    intervals = interval_ns or {}
    for packet in described.description.packets:
        if packet.apid == EVENT.apid:
            module.setEventApid(packet.apid, KINDS.index("PROGRAM"))
            continue
        places = described.places.get(packet.apid)
        if places is None and packet.apid != LINK_STATUS.apid:
            continue  # the answers to commands: the module of the commands sends them
        module.addPacket(packet.apid, intervals.get(packet.apid, 0))
        places = places or [Place(link.counterAddress(number), link.writtenHeader())
                                                       for number in range(len(LINK_STATUS.values))]
        for value, place in zip(packet.values, places, strict=True):
            module.addValue(place.address, value.octets, place.header)
    for watch in described.watches:
        module.addWatch(watch.place.address, watch.kind != "<f8", watch.place.header, watch.lowest, watch.highest,
                        watch.event, watch.severity, watch.part, watch.begins, watch.ends)
    return module


def port_telemetry(link, ports, interval_ns: int):
    """What makes and sends the packets of version 1 (``fsw_export.packets``)
    through ``link``, and the offset of each port's payload in its buffer.
    ``ports`` has a packet and its payload's size for each port. 8 bytes in
    front of a payload tell whether the port is written."""
    offsets, end = [], 0
    for _, size in ports:
        offsets.append(end + 8)
        end += 8 + (size + 7) // 8 * 8
    module = extension().PortTelemetry(link, interval_ns, end)
    for (packet, _), offset in zip(ports, offsets, strict=True):
        module.addPort(packet.apid, offset - 8)
        for value in packet.fields:
            octets = SCALARS[value.kind][1] // 8
            for index in range(value.count):
                module.addValue(offset + value.offset + index * octets, octets)
    return module, offsets
