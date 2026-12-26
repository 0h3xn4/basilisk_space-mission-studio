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
"""Write the app's files of the wheel firmware's program into ``build/``: the
header, the glue and the SIL harness, as a build in the app gets them."""

from __future__ import annotations

from pathlib import Path

from spacemissionstudio.fil import codegen
from spacemissionstudio.fil.interfaces import get

BUILD = Path(__file__).resolve().parent / "build"

if __name__ == "__main__":
    for name, text in codegen.device_files(get("reaction_wheel", 1), None, 10_000_000, "rw-1", "generated"):
        (BUILD / name).parent.mkdir(parents=True, exist_ok=True)
        (BUILD / name).write_text(text, encoding="utf-8")
