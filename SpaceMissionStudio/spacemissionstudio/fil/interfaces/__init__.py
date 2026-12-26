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

from .core import (CTYPES, GROUPS, Interface, InterfaceError, REGISTRY, Signal, check,  # noqa: F401 -- the package's names
                   register)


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
    from . import imu, magnetometer, magnetorquer, power, reaction_wheel  # noqa: F401 -- register themselves
    from . import data_handling, heater, star_tracker, sun_sensor, thruster_valve  # noqa: F401 -- register themselves
