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

"""Reads struct declarations out of Basilisk's C headers.

Basilisk's C module and message headers declare one field per statement,
with a Doxygen trailing comment that starts with the unit in brackets::

    double K;                   //!< [rad/sec] Proportional gain applied to MRP errors
    AttGuidMsg_C guidInMsg;     //!< attitude guidance input message

A long declaration can take two lines. That regularity is all this
relies on. :func:`parse_struct` returns each field's C type, name, array
dimensions (as written), unit and description; nothing here evaluates C. Field values and binary layouts
come from the running Basilisk objects and the payloads' numpy dtypes
(:mod:`.capture`), and the generated C checks the layouts at compile time.

:func:`vendored_struct` finds the vendored header of a payload or of a
module's configuration struct by the struct name, and parses it once per
process. The module and payload reader (``engine.pipeline``) uses it for
the names, C types and units of the fields (slice TR-R2-11).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from . import catalog, sources

PAYLOAD_HEADER_DIR = "architecture/msgPayloadDefC"  # XMsgPayload.h, relative to Basilisk's src/

_FIELD = re.compile(
    r"^\s*(?P<type>(?:unsigned\s+|signed\s+|const\s+|struct\s+)*[A-Za-z_]\w*)\s*(?P<pointer>\*?)\s*"
    r"(?P<name>[A-Za-z_]\w*)\s*(?P<dims>(?:\[[^\]]+\])*)\s*;\s*(?P<comment>.*)$")
_COMMENT = re.compile(r"^(?://!<|//|/\*!<|/\*\*<|/\*)\s*(?P<text>.*?)\s*(?:\*/)?\s*$")
_UNIT = re.compile(r"^\[(?P<unit>[^\]]*)\]\s*(?P<rest>.*)$")


@dataclass(frozen=True)
class Field:
    c_type: str
    name: str
    dims: str  # e.g. "[3]" or "[MAX_EFF_CNT]" or ""
    pointer: bool
    unit: str  # without the brackets; "" when the comment gives none
    description: str

    @property
    def declared_type(self) -> str:
        """The C type as the header declares it, with the pointer and the
        array dimensions: ``double[3]``, ``double[3*MAX_EFF_CNT]``,
        ``BSKLogger*``."""
        return f"{self.c_type}{'*' if self.pointer else ''}{self.dims}"

    @property
    def is_message(self) -> bool:
        return self.c_type.endswith("Msg_C")

    @property
    def message_type(self) -> str | None:
        """``AttGuid`` for ``AttGuidMsg_C``."""
        return self.c_type[: -len("Msg_C")] if self.is_message else None

    @property
    def is_input(self) -> bool:
        return self.is_message and ("InMsg" in self.name)

    @property
    def is_output(self) -> bool:
        return self.is_message and ("OutMsg" in self.name)


class StructNotFound(LookupError):
    pass


def integer_macros(header_text: str) -> dict:
    """``#define NAME <integer>`` lines, e.g. ``MAX_EFF_CNT`` -> 36."""
    return {name: int(value) for name, value in re.findall(r"^\s*#\s*define\s+(\w+)\s+(\d+)\s*$", header_text, re.M)}


def array_shape(dims: str, macros: dict) -> list[int]:
    """``"[MAX_EFF_CNT]"`` -> ``[36]``; ``"[3*3]"`` -> ``[9]``; ``"[3][3]"`` -> ``[3, 3]``. Only integers,
    known macros and ``*``/``+``/``-`` are accepted."""
    shape = []
    for expression in re.findall(r"\[([^\]]+)\]", dims):
        parts = re.findall(r"\w+|[*+-]", expression)
        value, operator = None, "+"
        for part in parts:
            if part in ("*", "+", "-"):
                operator = part
                continue
            number = int(part) if part.isdigit() else macros.get(part)
            if number is None:
                raise ValueError(f"unknown size {part!r} in {dims}")
            value = number if value is None else (value * number if operator == "*" else
                                                  value + number if operator == "+" else value - number)
        shape.append(int(value))
    return shape


def _strip_block_comments(text: str) -> str:
    """Removes ``/* ... */`` comments that are not trailing field comments,
    keeping line structure."""
    def keep_lines(match):
        return "\n" * match.group(0).count("\n")
    return re.sub(r"/\*(?![!*]<).*?\*/", keep_lines, text, flags=re.S)


def _declarations(body: str) -> list[str]:
    """The lines of a struct's body, with a declaration that the header
    breaks after its type or its name joined into one line."""
    lines, open_part, in_comment = [], "", False
    for line in body.splitlines():
        if in_comment:  # the rest of a trailing /*!< comment of several lines
            in_comment = "*/" not in line
            continue
        in_comment = "/*" in line and "*/" not in line.split("/*", 1)[1]
        code = re.split(r"//|/\*", line, maxsplit=1)[0].strip()
        if code and ";" not in code and not code.startswith("#"):
            open_part += f"{code} "
            continue
        lines.append(open_part + line.strip() if open_part and code else line)
        if code:
            open_part = ""
    return lines


def parse_struct(header_text: str, struct_name: str) -> list[Field]:
    """The fields of ``typedef struct {...} <struct_name>;`` in order."""
    text = _strip_block_comments(header_text)
    pattern = re.compile(r"typedef\s+struct\s*\w*\s*\{(?P<body>.*?)\}\s*" + re.escape(struct_name) + r"\s*;", re.S)
    match = pattern.search(text)
    if match is None:
        raise StructNotFound(f"no 'typedef struct {{...}} {struct_name};' in the header")
    fields = []
    for line in _declarations(match.group("body")):
        found = _FIELD.match(line)
        if found is None:
            continue
        comment = _COMMENT.match(found.group("comment")) if found.group("comment") else None
        text_part = comment.group("text") if comment else ""
        unit_match = _UNIT.match(text_part)
        unit, description = (unit_match.group("unit").strip(), unit_match.group("rest")) if unit_match \
            else ("", text_part)
        fields.append(Field(c_type=" ".join(found.group("type").split()), name=found.group("name"),
                            dims=found.group("dims").replace(" ", ""), pointer=bool(found.group("pointer")),
                            unit=unit, description=description.strip()))
    return fields


def vendored_header(struct_name: str) -> str | None:
    """The path of the vendored header that declares ``struct_name``, or
    None when no vendored header does.

    A payload ``XMsgPayload`` is in ``architecture/msgPayloadDefC/XMsgPayload.h``.
    A module's configuration struct (``mrpFeedbackConfig``) is in the
    header of its module in :data:`.catalog.MODULES`."""
    if struct_name.endswith("MsgPayload"):
        path = f"{PAYLOAD_HEADER_DIR}/{struct_name}.h"
    else:
        path = next((m.header for m in catalog.MODULES.values() if m.config_struct == struct_name), None)
    return path if path in sources.manifest()["files"] or path in sources.app_paths() else None


@lru_cache(maxsize=None)
def vendored_struct(struct_name: str) -> tuple[Field, ...]:
    """The fields of ``struct_name`` in the order of its vendored header
    (:func:`vendored_header`). The header is read, checked and parsed once
    per process. Gives ``()`` when no vendored header declares the struct,
    or when the header fails its check (the export still refuses it)."""
    path = vendored_header(struct_name)
    if path is None:
        return ()
    try:
        return tuple(parse_struct(sources.read_text(path), struct_name))
    except (sources.VendoredSourceError, StructNotFound):
        return ()
