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

"""Readable names for the signals of a SIL comparison (review FSW-UX-11,
slice SW-05): "Commanded torque, body x" for
``mrpFeedback_cmdTorqueOutMsg.torqueRequestBody[0]``.

A signal's raw name is ``<port>.<field>`` or ``<port>.<field>[<i>]``, the
port and field names of Basilisk's messages. The readable name comes from
:data:`FIELD_NAMES` (the payload fields the exported flight software
writes most), else from the field's description in Basilisk's payload
header, as the export's ``ICD.md`` lists it, when the message type is
known (``fsw_export.documents.payload_descriptions``). A field that
neither knows keeps its raw name. The raw name stays what the report,
its JSON and its CSV hold: these names are for display only.

Basilisk-free and Qt-free (``plot_categories`` uses it).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

# Each field: its readable name, the kind of its elements and its unit for
# the residual plot's axis (SI, as ``gui.units`` writes it; "" when the
# header gives none). The kind is "vector" (a 3-vector: x, y, z), "mrp" (a
# set of modified Rodrigues parameters: sigma 1, 2, 3) or the noun of one
# element of an actuator array ("wheel" gives "wheel 1", "wheel 2", ...).
FIELD_NAMES: dict[str, tuple[str, str, str]] = {
    "torqueRequestBody": ("Commanded torque, body", "vector", "N*m"),
    "dipoleRequestBody": ("Commanded dipole, body", "vector", "A*m^2"),
    "motorTorque": ("Wheel motor torque", "wheel", "N*m"),
    "mtbDipoleCmds": ("Torque rod dipole command", "rod", "A*m^2"),
    "OnTimeRequest": ("Thruster on-time request", "thruster", ""),
    "thrForce": ("Thruster force", "thruster", "N"),
    "voltage": ("Wheel voltage", "wheel", "V"),
    "wheelSpeeds": ("Wheel speed", "wheel", "rad/s"),
    "sigma_RN": ("Reference attitude (MRP, R to N)", "mrp", "-"),
    "omega_RN_N": ("Reference rate, inertial", "vector", "rad/s"),
    "domega_RN_N": ("Reference acceleration, inertial", "vector", "rad/s^2"),
    "sigma_BR": ("Attitude error (MRP, B to R)", "mrp", "-"),
    "omega_BR_B": ("Rate error, body", "vector", "rad/s"),
    "omega_RN_B": ("Reference rate, body", "vector", "rad/s"),
    "domega_RN_B": ("Reference acceleration, body", "vector", "rad/s^2"),
    "sigma_BN": ("Attitude (MRP, B to N)", "mrp", "-"),
    "omega_BN_B": ("Body rate", "vector", "rad/s"),
    "vehSunPntBdy": ("Sun direction, body", "vector", "-"),
    "timeTag": ("Time tag", "", "s"),
}

_AXES = ("x", "y", "z")
_DESCRIPTION_LENGTH = 48  # characters of a header description kept in a name
_RAW = re.compile(r"^(?P<port>[^.]+)\.(?P<field>[^\[\]]+)(?:\[(?P<index>\d+)\])?$")


def split_signal(name: str) -> tuple[str, str, int | None] | None:
    """``(port, field, index)`` of a raw signal name (``index`` None for a
    scalar field), or None when ``name`` is not one."""
    match = _RAW.match(name)
    if match is None:
        return None
    index = match.group("index")
    return match.group("port"), match.group("field"), int(index) if index is not None else None


def _short(description: str) -> str:
    """A header description as a name: its first sentence, no leading
    dash, capitalised, cut at a word near :data:`_DESCRIPTION_LENGTH`."""
    text = " ".join(description.replace("–", "-").split()).lstrip("- ").split(". ")[0].rstrip(".")
    if len(text) > _DESCRIPTION_LENGTH:
        text = text[:_DESCRIPTION_LENGTH].rsplit(" ", 1)[0] + "…"
    return text[:1].upper() + text[1:]


def field_name(field: str, description: str = "") -> tuple[str, str] | None:
    """``(name, element kind)`` of a payload field (see :data:`FIELD_NAMES`),
    from its description when the table does not know it; None when
    neither gives one."""
    if field in FIELD_NAMES:
        return FIELD_NAMES[field][:2]
    text = _short(description)
    return (text, "") if text else None


def _element(kind: str, index: int, size: int) -> str:
    if kind == "vector" and size == 3:
        return f" {_AXES[index]}"
    if kind == "mrp" and size == 3:
        return f" σ{index + 1}"
    if kind and kind not in ("vector", "mrp"):
        return f", {kind} {index + 1}"
    return f" [{index}]"


def signal_names(names: Iterable[str], message_types: Mapping[str, str] | None = None,
                 descriptions: Mapping[str, Mapping[str, str]] | None = None) -> dict[str, str]:
    """``{raw name: readable name}`` for every name of ``names``.

    ``message_types`` (``{port: message type}``, from the export's
    ``manifest.json``) and ``descriptions`` (``{message type: {field:
    description}}``) give the header's words for a field that
    :data:`FIELD_NAMES` does not know. A name that is not known keeps its
    raw text. Two signals that would read the same (one field on two
    ports) get their port's name in brackets."""
    names = list(names)
    parts = {name: split_signal(name) for name in names}
    sizes: dict[tuple[str, str], int] = {}
    for part in parts.values():
        if part is not None and part[2] is not None:
            key = (part[0], part[1])
            sizes[key] = max(sizes.get(key, 0), part[2] + 1)
    readable: dict[str, str] = {}
    for name in names:
        part = parts[name]
        if part is None:
            readable[name] = name
            continue
        port, field, index = part
        description = ((descriptions or {}).get((message_types or {}).get(port, ""), {}) or {}).get(field, "")
        found = field_name(field, description)
        if found is None:
            readable[name] = name
            continue
        text, kind = found
        readable[name] = text if index is None else text + _element(kind, index, sizes[(port, field)])
    counts: dict[str, int] = {}
    for name, text in readable.items():
        if text != name:
            counts[text] = counts.get(text, 0) + 1
    return {name: (f"{text} ({parts[name][0]})" if text != name and counts[text] > 1 else text)
            for name, text in readable.items()}


def port_name(port: str, fields: Iterable[str]) -> str:
    """A readable name for a port whose plotted columns are ``fields``
    (``torqueRequestBody[0]``, ...): the one field name they share, with
    the raw port name in brackets; the raw port name when they share none
    or the field is not known."""
    known = set()
    for column in fields:
        part = split_signal(f"{port}.{column}")
        found = field_name(part[1]) if part is not None else None
        if found is None:
            return port
        known.add(found[0])
    return f"{known.pop()} ({port})" if len(known) == 1 else port


def port_unit(port: str, fields: Iterable[str]) -> str:
    """The one unit of a port's plotted columns (:data:`FIELD_NAMES`), or
    "" when they differ or one is not known."""
    found = set()
    for column in fields:
        part = split_signal(f"{port}.{column}")
        entry = FIELD_NAMES.get(part[1]) if part is not None else None
        if entry is None or not entry[2]:
            return ""
        found.add(entry[2])
    return found.pop() if len(found) == 1 else ""
