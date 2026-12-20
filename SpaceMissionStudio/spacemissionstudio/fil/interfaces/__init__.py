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
"""The device interfaces of firmware in the loop (slice FIL-12, decisions
FIL-3 to FIL-5; design ``docs/developer/firmware-in-the-loop-design.md``
section 7).

Each interface is data: an :class:`Interface` with its kind, version,
rates and four groups of :class:`Signal`: the configuration (written once,
at ``RESET``), the inputs (simulation to firmware, each step), the outputs
(firmware to simulation, each step) and the telemetry (optional, each
step). :mod:`..codegen` turns one definition into the C header, the stub,
the glue, the host program and the interface ICD.

Each group is one C struct and one port of SIL contract version 1, with
the message type ``fil.<kind>.v<N>.<Group>``. The structs hold only
fixed-width types in their natural alignment, and :meth:`Interface.layout`
refuses a struct with padding (decision FIL-5), so the layout is the same
on 32-bit and 64-bit targets. The layout hash is
:func:`..fsw_export.model.layout_hash` of the layout, as for the exported
flight software.

A change of a struct's layout, of a unit or of a meaning makes a new
version (decision FIL-4); the old version stays in :data:`REGISTRY`.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field

from ...fsw_export.model import layout_hash

#: The C types a signal may have: (numpy kind of the layout, size [B], struct code, FswLeafKind).
CTYPES = {
    "float": ("<f4", 4, "f", "FSW_LEAF_F32"),
    "double": ("<f8", 8, "d", "FSW_LEAF_F64"),
    "int32_t": ("<i4", 4, "i", "FSW_LEAF_I32"),
    "uint32_t": ("<u4", 4, "I", "FSW_LEAF_U32"),
    "uint8_t": ("|u1", 1, "B", "FSW_LEAF_U8"),
    "uint64_t": ("<u8", 8, "Q", "FSW_LEAF_U64"),
}
GROUPS = ("config", "inputs", "outputs", "telemetry")
_GROUP_NAMES = {"config": "Config", "inputs": "Inputs", "outputs": "Outputs", "telemetry": "Telemetry"}
_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
_SIGNAL_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")  # units in names: kt_Nm_per_A


class InterfaceError(ValueError):
    """A definition that breaks the rules of design section 7."""


@dataclass(frozen=True)
class Signal:
    """One field of a group: its C name (the unit as a suffix, decision
    FIL-5), C type, unit (``"[N*m]"``), the range in words, the
    description, and the element count of an array (1: a scalar)."""

    name: str
    ctype: str
    unit: str
    description: str
    range_text: str = ""
    count: int = 1

    @property
    def size(self) -> int:
        return CTYPES[self.ctype][1] * self.count

    @property
    def declaration(self) -> str:
        return f"{self.ctype} {self.name}" + (f"[{self.count}]" if self.count > 1 else "")


@dataclass(frozen=True)
class Interface:
    """One device interface, one version. ``prefix`` names the C symbols:
    ``fil_<prefix>_step`` and ``Fil<Prefix>Inputs``."""

    kind: str
    version: int
    title: str
    prefix: str
    description: str
    default_rate_hz: float  # [Hz]
    min_rate_hz: float  # [Hz]
    max_rate_hz: float  # [Hz]
    config: tuple[Signal, ...] = ()
    inputs: tuple[Signal, ...] = ()
    outputs: tuple[Signal, ...] = ()
    telemetry: tuple[Signal, ...] = ()
    notes: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self):
        check(self)

    # ------------------------------------------------------------ names
    @property
    def key(self) -> str:
        """``reaction_wheel.v1``."""
        return f"{self.kind}.v{self.version}"

    @property
    def header_name(self) -> str:
        return f"fil_{self.kind}_v{self.version}.h"

    @property
    def icd_name(self) -> str:
        return f"FIL_{self.kind.upper()}_V{self.version}.md"

    @property
    def macro_prefix(self) -> str:
        return f"FIL_{self.prefix.upper()}"

    def struct_name(self, group: str) -> str:
        camel = "".join(part.capitalize() for part in self.prefix.split("_"))
        return f"Fil{camel}{_GROUP_NAMES[group]}"

    def message_type(self, group: str) -> str:
        return f"fil.{self.kind}.v{self.version}.{_GROUP_NAMES[group]}"

    def entry(self, which: str) -> str:
        """The default name of an entry point: ``init``, ``reset`` or ``step``."""
        return f"fil_{self.prefix}_{which}"

    def signals(self, group: str) -> tuple[Signal, ...]:
        return getattr(self, group)

    # ------------------------------------------------------------ layout
    def layout(self, group: str) -> dict:
        """The layout of the group's struct, in the form of
        :func:`..fsw_export.model.layout_of`: natural alignment, no padding."""
        fields, offset, align = [], 0, 1
        for signal in self.signals(group):
            kind, size, _, _ = CTYPES[signal.ctype]
            if offset % size:
                raise InterfaceError(f"{self.key} {group}: {signal.name} would need {size - offset % size} bytes "
                                     "of padding before it; reorder the fields")
            fields.append({"name": signal.name, "offset": offset, "shape": [signal.count] if signal.count > 1 else [],
                           "kind": kind})
            offset += signal.size
            align = max(align, size)
        if offset % align:
            raise InterfaceError(f"{self.key} {group}: {align - offset % align} bytes of padding at the end; add a "
                                 "field or reorder")
        return {"itemsize": offset, "fields": fields}

    def size(self, group: str) -> int:
        return self.layout(group)["itemsize"] if self.signals(group) else 0

    def layout_hash(self, group: str) -> str:
        return layout_hash(self.message_type(group), self.layout(group))

    def port_groups(self) -> dict[str, list[str]]:
        """The groups behind each kind of port: the configuration and the
        inputs are input ports, the outputs output ports, the telemetry
        telemetry ports. An empty group has no port."""
        present = [g for g in GROUPS if self.signals(g)]
        return {"inputs": [g for g in ("config", "inputs") if g in present],
                "outputs": [g for g in ("outputs",) if g in present],
                "telemetry": [g for g in ("telemetry",) if g in present]}

    def port_specs(self) -> dict[str, list]:
        """The SIL ports (:class:`..sil.contract.PortSpec`) by kind, named
        after their group."""
        from ...sil.contract import PortSpec

        return {kind: [PortSpec(group, self.message_type(group), self.size(group), self.layout_hash(group))
                       for group in groups] for kind, groups in self.port_groups().items()}

    # ------------------------------------------------------------ payloads
    def _format(self, group: str) -> str:
        return "<" + "".join((str(s.count) if s.count > 1 else "") + CTYPES[s.ctype][2] for s in self.signals(group))

    def pack(self, group: str, values: dict) -> bytes:
        """The group's payload; a signal not in ``values`` is 0."""
        flat = []
        for signal in self.signals(group):
            value = values.get(signal.name, 0)
            if signal.count > 1:
                items = list(value) if not isinstance(value, (int, float)) else [value] * signal.count
                if len(items) != signal.count:
                    raise InterfaceError(f"{signal.name} needs {signal.count} values, not {len(items)}")
                flat += items
            else:
                flat.append(value)
        return struct.pack(self._format(group), *flat)

    def unpack(self, group: str, data: bytes) -> dict:
        """The group's payload as ``{signal: value}`` (a list for an array)."""
        flat = list(struct.unpack(self._format(group), data))
        values = {}
        for signal in self.signals(group):
            if signal.count > 1:
                values[signal.name], flat = flat[:signal.count], flat[signal.count:]
            else:
                values[signal.name] = flat.pop(0)
        return values


def check(interface: Interface) -> None:
    """:class:`InterfaceError` when the definition breaks a rule: names,
    types, units, rates, an output group, or padding."""
    if not _NAME.match(interface.kind) or not _NAME.match(interface.prefix):
        raise InterfaceError(f"kind {interface.kind!r} and prefix {interface.prefix!r} must be lower-case C names")
    if interface.version < 1:
        raise InterfaceError("an interface version starts at 1")
    if not 0 < interface.min_rate_hz <= interface.default_rate_hz <= interface.max_rate_hz:
        raise InterfaceError("the rates must be 0 < minimum <= default <= maximum")
    if not interface.outputs:
        raise InterfaceError("an interface needs at least one output")
    for group in GROUPS:
        names = set()
        for signal in interface.signals(group):
            if signal.ctype not in CTYPES:
                raise InterfaceError(f"{signal.name}: type {signal.ctype!r} is not one of {', '.join(CTYPES)} "
                                     "(fixed-width types only, decision FIL-5)")
            if not _SIGNAL_NAME.match(signal.name) or signal.name in names:
                raise InterfaceError(f"{group}: {signal.name!r} is not a C name, or it is there twice")
            if not (signal.unit.startswith("[") and signal.unit.endswith("]")):
                raise InterfaceError(f"{signal.name}: the unit {signal.unit!r} must be in brackets, such as [N*m] or [-]")
            if signal.count < 1:
                raise InterfaceError(f"{signal.name}: the count must be 1 or more")
            names.add(signal.name)
        if interface.signals(group):
            interface.layout(group)


#: Every interface the app knows, by ``kind.v<N>`` (filled by the device modules).
REGISTRY: dict[str, Interface] = {}


def register(interface: Interface) -> Interface:
    REGISTRY[interface.key] = interface
    return interface


def get(kind: str, version: int) -> Interface:
    """The interface, or :class:`InterfaceError` naming the known ones."""
    _load()
    try:
        return REGISTRY[f"{kind}.v{version}"]
    except KeyError:
        raise InterfaceError(f"no interface {kind} version {version}; known: {', '.join(sorted(REGISTRY))}") from None


def all_interfaces() -> list[Interface]:
    _load()
    return [REGISTRY[k] for k in sorted(REGISTRY)]


def _load() -> None:
    from . import reaction_wheel  # noqa: F401 -- registers itself
