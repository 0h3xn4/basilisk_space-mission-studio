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

"""How a flight-software program is started (FSW review slice SW-17): a
program on its own, a Python file with SpaceMissionStudio's own Python,
so that the export's ``python/fsw_starter.py`` needs neither a compiler
nor a Python installation.
"""

from __future__ import annotations

import sys
from pathlib import Path


def is_python(program) -> bool:
    """Whether ``program`` is a Python file."""
    return Path(program).suffix.lower() == ".py"


def program_command(program) -> list[str]:
    """What starts ``program``, before its arguments. A Python file's
    output is unbuffered, and it leaves no ``__pycache__`` in the export."""
    if is_python(program):
        return [sys.executable, "-u", "-B", str(program)]
    return [str(program)]
