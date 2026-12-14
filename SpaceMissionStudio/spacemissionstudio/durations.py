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
"""How every page shows a length of time.

One format, where five modules had their own ("1.5 h", "90.0 min" and
"1 h 30 min" for the same length; audit 2026-12 CQ-12, format chosen by
Burki 2026-12-14): the largest unit and the next one down, "45 s",
"2 min 5 s", "1 h 30 min", "3 d 4 h". A zero second part is left out
("2 h"). Under 10 s the seconds keep tenths ("4.2 s")."""

from __future__ import annotations

import math

# (length in seconds, unit), largest first.
_UNITS = ((86400, "d"), (3600, "h"), (60, "min"), (1, "s"))


def duration_text(seconds: float) -> str:
    """``seconds`` as the largest unit and the next one down, rounded to
    the smaller of the two: 5400 -> "1 h 30 min", 274000 -> "3 d 4 h".
    A negative length gets a leading "-"."""
    if seconds < 0:
        return "-" + duration_text(-seconds)
    if round(seconds, 1) < 10.0:
        return f"{round(seconds, 1):g} s"
    for (size, unit), (small, small_unit) in zip(_UNITS, _UNITS[1:]):
        # In the smaller unit, halves up, so 59.6 s is 1 min, not 0 min 60 s.
        count = math.floor(seconds / small + 0.5)
        if count * small >= size:
            whole, rest = divmod(count, size // small)
            return f"{whole} {unit}" + (f" {rest} {small_unit}" if rest else "")
    return f"{math.floor(seconds + 0.5)} s"
