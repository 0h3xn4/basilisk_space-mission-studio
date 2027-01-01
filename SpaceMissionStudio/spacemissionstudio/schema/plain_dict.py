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
"""A record as plain dicts and lists, quickly (decision FAST-4).

:func:`plain_dict` gives what ``dataclasses.asdict`` gives, in about a third of
the time: the field names of each class are looked up once, and a list of
numbers or texts is copied as a whole. A scenario with a detailed 3D model
has more than 10 000 values, and each edit, save, undo step and hash makes
this copy."""

from __future__ import annotations

import dataclasses
from typing import Any

#: Values that are the same object in the copy, as in ``dataclasses.asdict``.
_SHARED = frozenset({type(None), bool, int, float, str})
#: The field names of each class met, None for a class that is not a dataclass.
_NAMES: dict[type, tuple[str, ...] | None] = {}


@dataclasses.dataclass
class _Holder:
    value: Any


def _names(kind: type) -> tuple[str, ...] | None:
    try:
        return _NAMES[kind]
    except KeyError:
        names = tuple(f.name for f in dataclasses.fields(kind)) if dataclasses.is_dataclass(kind) else None
        _NAMES[kind] = names
        return names


def plain_copy(value):
    """A copy of plain dicts, lists and values, as ``copy.deepcopy`` makes it (a record in it becomes a dict)."""
    kind = type(value)
    if kind in _SHARED:
        return value
    if kind is list:
        if _SHARED.issuperset(map(type, value)):
            return value.copy()
        return [plain_copy(item) for item in value]
    names = _names(kind)
    if names is not None:
        return {name: item if type(item := getattr(value, name)) in _SHARED else plain_copy(item) for name in names}
    if kind is dict:
        return {plain_copy(key): plain_copy(item) for key, item in value.items()}
    if kind is tuple:
        return tuple([plain_copy(item) for item in value])
    return dataclasses.asdict(_Holder(value))["value"]  # anything else: as dataclasses copies it


def plain_dict(record) -> dict:
    """``dataclasses.asdict(record)``."""
    if not dataclasses.is_dataclass(record) or isinstance(record, type):
        raise TypeError("plain_dict() needs an instance of a dataclass")
    return plain_copy(record)
