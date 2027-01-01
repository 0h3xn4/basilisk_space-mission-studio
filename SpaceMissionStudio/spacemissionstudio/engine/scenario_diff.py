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
"""The input differences between two runs (UX/UI guidelines, "run
comparison": "a diff of their inputs").

:func:`diff` walks two scenario dicts (``Scenario.to_dict()``) and lists
every value that differs, by its path in the scenario file
(``spacecraft[sat-1].orbit.semi_major_axis_km``). List items that carry a
``name`` (spacecraft, ground stations, devices) are matched by name, not
position, so adding one spacecraft does not show every later one as
changed. Basilisk-free.
"""

from __future__ import annotations

from typing import Any

_MISSING = "(none)"
_NOT_INPUTS = ("scenario_id",)


def _key(item: Any, index: int) -> str:
    if isinstance(item, dict) and isinstance(item.get("name"), str) and item["name"]:
        return item["name"]
    return str(index)


def _walk(path: str, a: Any, b: Any, out: list[tuple[str, Any, Any]]) -> None:
    if a == b:  # the same as a whole: no need to look at each value in it
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for name in list(a) + [k for k in b if k not in a]:
            _walk(f"{path}.{name}" if path else name, a.get(name, _MISSING), b.get(name, _MISSING), out)
        return
    if isinstance(a, list) and isinstance(b, list):
        keyed_a = {_key(item, i): item for i, item in enumerate(a)}
        keyed_b = {_key(item, i): item for i, item in enumerate(b)}
        if len(keyed_a) == len(a) and len(keyed_b) == len(b) and (
                any(isinstance(x, dict) for x in a + b)):
            for name in list(keyed_a) + [k for k in keyed_b if k not in keyed_a]:
                _walk(f"{path}[{name}]", keyed_a.get(name, _MISSING), keyed_b.get(name, _MISSING), out)
            return
    out.append((path, a, b))


def diff(a: dict, b: dict) -> list[tuple[str, Any, Any]]:
    """``(path, value in a, value in b)`` for every input that differs;
    ``"(none)"`` where one side does not have it."""
    out: list[tuple[str, Any, Any]] = []
    _walk("", a, b, out)
    # Which file it is, not an input (audit HF-06): Compare names each run's file on its own.
    return [entry for entry in out if entry[0] not in _NOT_INPUTS]


def short(value: Any, limit: int = 60) -> str:
    """A value as one short line of text."""
    text = str(value)
    return text if len(text) <= limit else text[:limit - 3] + "..."
