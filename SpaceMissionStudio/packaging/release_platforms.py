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

"""Which platforms a release has an installer for
(``docs/developer/releasing.md``, section 5).

Every release has the Linux ``.deb`` and the Windows setup program. A
version that ``packaging/releases_without_windows.txt`` lists, with the
reason, is released without the setup program. The release workflow asks
this script, and ``packaging/release_notes.py`` reads the same list::

    python3 packaging/release_platforms.py 2.34.0    # windows=false

Standard library only: the workflow runs it with the runner's Python.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WITHOUT_WINDOWS = "packaging/releases_without_windows.txt"


def without_windows(root: Path = ROOT) -> dict[str, str]:
    """``{version: reason}`` of the releases without a Windows setup program.

    Raises:
        ValueError: a line names no version ``X.Y.Z`` or gives no reason.
    """
    found = {}
    for number, line in enumerate((root / WITHOUT_WINDOWS).read_text(encoding="utf-8").splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        version, _, reason = line.partition(" ")
        if not re.fullmatch(r"\d+\.\d+\.\d+", version) or not reason.strip():
            raise ValueError(f"{WITHOUT_WINDOWS}, line {number}: not 'X.Y.Z  reason'")
        found[version] = reason.strip()
    return found


def main(argv: list[str] | None = None) -> int:
    """Print ``windows=true`` or ``windows=false``, a job output of the release workflow."""
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: release_platforms.py VERSION", file=sys.stderr)
        return 2
    try:
        listed = without_windows()
    except (OSError, ValueError) as exc:
        print(f"release_platforms.py: {exc}", file=sys.stderr)
        return 1
    print(f"windows={'false' if args[0] in listed else 'true'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
