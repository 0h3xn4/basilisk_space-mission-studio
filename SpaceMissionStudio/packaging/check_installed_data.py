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
"""Check the support data of an installed package, without the network.

Run it with the package's own Python (``-I``) and an empty
``BSK_SUPPORT_DATA_CACHE``. Each support-data file must be in the
package, except the files the build left out because their
redistribution right is not clear (audit 2026-12 Q-02): those are listed
under ``data_files_left_out`` in the package's
``SPACEMISSIONSTUDIO_RUNTIME.json``, and they must be missing, so a file
left in by mistake shows too. The release and installer workflows call
this instead of ``kernels-status``, which would try to download the
left-out files.

Exit status 0 when the package holds exactly the files it should, else 1.
"""

import json
import sys
from pathlib import Path

MANIFEST_NAME = "SPACEMISSIONSTUDIO_RUNTIME.json"


def problems(statuses, left_out_names) -> list[str]:
    """What is wrong, given the kernel statuses and the names left out."""
    found = []
    for status in statuses:
        if status.filename in left_out_names:
            if status.available:
                found.append(f"{status.filename} was left out of the package but is installed at {status.path}")
        elif not status.available:
            found.append(f"{status.filename} is not in the package: {status.error}")
    return found


def main() -> int:
    from spacemissionstudio.engine import kernels

    manifest = Path(sys.prefix) / MANIFEST_NAME
    if not manifest.is_file():
        print(f"no {MANIFEST_NAME} in {sys.prefix}: run this with the package's own Python", file=sys.stderr)
        return 1
    left_out = {Path(p).name for p in json.loads(manifest.read_text(encoding="utf-8")).get("data_files_left_out", [])}
    statuses = kernels.cached_statuses()
    for status in statuses:
        state = "left out (Q-02)" if status.filename in left_out else ("OK" if status.available else "MISSING")
        print(f"  {state:16} {status.filename}")
    found = problems(statuses, left_out)
    for problem in found:
        print(f"ERROR: {problem}", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
