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
"""Debug telemetry from the program (FSW review slice SW-12): each call
``fsw_debug(name, value)`` in the flight software writes the line
``SMSDBG <timeNs> <name> <value>`` to its standard output
(``fsw_sil.c``). After the run, :func:`read_log` turns the lines of the
program's output into one series per name; the Program output tab shows
the output without them (:func:`without_debug`). The SIL contract and
its frames do not change.

A run keeps at most :data:`MAX_NAMES` names and :data:`MAX_POINTS` values
per name; what is left out is counted.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

PREFIX = "SMSDBG "
MAX_NAMES = 64
MAX_POINTS = 200_000
_LINE = re.compile(r"SMSDBG (\d{1,20}) ([A-Za-z0-9_.]{1,63}) (\S+)\s*$")


def parse(lines) -> dict:
    """``{"series": {name: {"time_s": [...], "values": [...]}}, "left_out":
    count, "unreadable": count}`` of the debug lines among ``lines``."""
    series: dict[str, dict[str, list]] = {}
    left_out = unreadable = 0
    for line in lines:
        if not line.startswith(PREFIX):
            continue
        match = _LINE.match(line)
        try:
            value = float(match.group(3)) if match else math.nan
        except ValueError:
            value = math.nan
        if match is None or not math.isfinite(value) and match.group(3).lower() not in ("nan", "inf", "-inf"):
            unreadable += 1
            continue
        name = match.group(2)
        entry = series.get(name)
        if entry is None:
            if len(series) >= MAX_NAMES:
                left_out += 1
                continue
            entry = series[name] = {"time_s": [], "values": []}
        if len(entry["values"]) >= MAX_POINTS:
            left_out += 1
            continue
        entry["time_s"].append(int(match.group(1)) * 1e-9)
        entry["values"].append(value)
    return {"series": series, "left_out": left_out, "unreadable": unreadable} if series or unreadable else {}


def read_log(path: str | Path | None) -> dict:
    """The debug telemetry in the program's output file ``path``; {} when
    it has none or cannot be read."""
    if not path:
        return {}
    try:
        with Path(path).open("r", encoding="utf-8", errors="replace") as handle:
            return parse(handle)
    except OSError:
        return {}


def without_debug(text: str) -> str:
    """``text`` without its debug lines."""
    if PREFIX not in text:
        return text
    return "".join(line for line in text.splitlines(keepends=True) if not line.startswith(PREFIX))
