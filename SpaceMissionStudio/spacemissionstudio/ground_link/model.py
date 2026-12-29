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

"""What a description of the ground link is made of (:mod:`.description`
reads it from a run)."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass

from ..fsw_export.packets import SCALARS

#: The layout of the packets. 1 is that of the flight software export and of ``sil --telemetry-port``.
VERSION = 2


@dataclass(frozen=True)
class Limits:
    """The values outside which a ground tool warns: ``(lowest, highest)``,
    None where there is no limit on that side. A value on the limit is
    outside it, unless ``inclusive``."""

    source: str  # where the scenario sets it, for a person
    critical: tuple[float | None, float | None]
    warning: tuple[float | None, float | None] = (None, None)
    inclusive: bool = False  # a value on the limit is still a good one


@dataclass(frozen=True)
class Value:
    """One number of a packet."""

    name: str  # an identifier, e.g. "speed_0"
    kind: str  # a key of fsw_export.packets.SCALARS, e.g. "<f8"; or "S120": a text of at most 120 bytes
    unit: str | None
    text: str
    limits: Limits | None = None
    meanings: tuple[str, ...] = ()  # of the numbers 0, 1, ...: the ground tool shows them instead

    @property
    def is_text(self) -> bool:
        return self.kind.startswith("S")

    @property
    def octets(self) -> int:
        return int(self.kind[1:]) if self.is_text else SCALARS[self.kind][1] // 8


@dataclass(frozen=True)
class Packet:
    apid: int
    name: str
    text: str
    values: tuple[Value, ...]

    def parameter(self, value: Value) -> str:
        """The value's name in the ground tool."""
        return f"{self.name}__{value.name}"


@dataclass(frozen=True)
class Description:
    spacecraft: str
    scenario: str
    packets: tuple[Packet, ...]
    left_out: str = ""  # why there is no packet of a flight software port; "" when there is

    @property
    def identifier(self) -> int:
        """32 bits of a hash of all that the bytes depend on."""
        layout = {"version": VERSION, "packets": [[p.apid, p.name, [[v.name, v.kind, v.unit] for v in p.values]]
                                                  for p in self.packets]}
        return int(hashlib.sha256(json.dumps(layout).encode()).hexdigest()[:8], 16)


@dataclass(frozen=True)
class Place:
    """Where a value is in the memory of a built simulation."""

    address: int
    header: int  # address of the message's MsgHeader, which says whether it is written


@dataclass(frozen=True)
class Watch:
    """A value whose way into and out of a range is an event in the run."""

    place: Place
    kind: str  # of the value, "<f8" or "<u8"
    event: int  # its place in events.KINDS
    severity: int  # its place in events.SEVERITIES
    part: int  # which wheel, station or thruster, from 0 as in the packets
    begins: str
    ends: str
    lowest: float = -math.inf  # the range, with its ends
    highest: float = math.inf


@dataclass(frozen=True)
class Described:
    description: Description
    places: dict[int, tuple[Place, ...]]  # APID -> the place of each value of a packet of the simulation
    watches: tuple[Watch, ...] = ()
