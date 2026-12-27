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

"""Gives a Python of the Windows version Mesa's OpenGL, which draws in the
processor, for a test runner without a graphics card (decision WIN-9). It is
not a part of the app.

``python mesa_for_tests.py C:/msys64/ucrt64/bin C:/sms/bin`` copies MSYS2's
``opengl32.dll`` as ``opengl32sw.dll``, the name Qt looks for with
``QT_OPENGL=software``, and every DLL it loads that is not there yet.
"""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packaging"))
from windows_stack import imports  # noqa: E402


def main(source: Path, target: Path) -> int:
    shutil.copy2(source / "opengl32.dll", target / "opengl32sw.dll")
    waiting = [target / "opengl32sw.dll"]
    while waiting:
        for name in imports(waiting.pop()):
            if (source / name).is_file() and not (target / name).is_file():
                print("Added", shutil.copy2(source / name, target / name))
                waiting.append(target / name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))
