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
"""Python literals of a scenario's values, for the exported script
(``engine.script_export``), its Basilisk calls (``engine.script_calls``)
and Copy as script (``engine.analysis_script``): exact numbers, text in
double quotes, one key per line. A module of its own so that those
modules import it, not each other (release R3)."""

from __future__ import annotations

import json
import math

WIDTH = 100  # a list that fits in this many characters stays on one line


def literal(value, indent: int = 0) -> str:
    """``value`` as Python source that :func:`ast.literal_eval` reads back to
    an equal value: a dictionary one key per line, a list on one line when
    it fits in :data:`WIDTH` characters, text in double quotes, numbers as
    :func:`repr` gives them (exact), an infinity as ``1e999``. A tuple is
    written as a list (a scenario file is JSON, which has no tuples). NaN
    and other types are a :class:`ValueError`."""
    if value is None or isinstance(value, bool):
        return repr(value)
    if isinstance(value, int):
        return repr(value)
    if isinstance(value, float):
        if math.isnan(value):
            raise ValueError("NaN has no Python literal; a scenario value cannot be NaN")
        if math.isinf(value):
            return "1e999" if value > 0 else "-1e999"
        return repr(value)
    if isinstance(value, str):
        return text(value)
    if isinstance(value, (list, tuple)):
        if not value:
            return "[]"
        inline = "[" + ", ".join(literal(item) for item in value) + "]"
        if "\n" not in inline and indent + len(inline) <= WIDTH:
            return inline
        inner = " " * (indent + 4)
        return "[\n" + "".join(f"{inner}{literal(item, indent + 4)},\n" for item in value) + " " * indent + "]"
    if isinstance(value, dict):
        if not value:
            return "{}"
        inner = " " * (indent + 4)
        lines = []
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(f"a scenario key must be text, got {key!r}")
            lines.append(f"{inner}{text(key)}: {literal(item, indent + 4)},\n")
        return "{\n" + "".join(lines) + " " * indent + "}"
    raise ValueError(f"{type(value).__name__} {value!r} has no Python literal in a scenario")


def text(value: str) -> str:
    """Text as a double-quoted Python literal. JSON's escapes are Python's;
    the line and paragraph separators are escaped too, so each line of the
    file is a line for every reader."""
    return json.dumps(value, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def parameters_of(scenario) -> dict:
    """The values the project configuration of ``scenario`` changes
    (``{name: value}``), as plain data: a tuple is a list."""
    configuration = getattr(scenario, "configuration", None)
    overrides = configuration.overrides if configuration is not None else {}
    return {name: list(value) if isinstance(value, tuple) else value for name, value in sorted(overrides.items())}
