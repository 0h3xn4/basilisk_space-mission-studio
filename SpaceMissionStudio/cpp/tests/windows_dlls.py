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

"""Follows the DLLs that Windows programs load and stops at a Microsoft file
that does not come with Windows itself (decision CPP-5).

``python windows_dlls.py program.exe [library.dll ...]`` in an MSYS2 UCRT64
shell: ``objdump`` (GCC's binutils) lists what each file imports, and a DLL is
looked for beside the program and on ``PATH``, as Windows does. The parts of
Windows itself (kernel32, ucrtbase, ...) are not followed.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

#: Runtime files of Visual C++ and of the Windows SDK: shipped by programs, not a part of Windows.
_MICROSOFT = re.compile(r"(vcruntime|msvcp|msvcr|concrt|vccorlib|vcomp|vcamp|atl|mfc)\d+|d3dcompiler_|dxil|dxcompiler",
                        re.IGNORECASE)


def _imports(path):
    listed = subprocess.run(["objdump", "-p", str(path)], capture_output=True, text=True, check=True).stdout
    return re.findall(r"^\s*DLL Name: (\S+)", listed, re.MULTILINE)


def main(programs):
    windows = Path(os.environ.get("SYSTEMROOT", "C:/Windows")).resolve()
    folders = [Path(p).resolve() for p in os.environ["PATH"].split(os.pathsep) if p]
    folders = [f for f in folders if f != windows and windows not in f.parents]
    waiting, loaded, refused = [Path(p).resolve() for p in programs], {}, []
    # Qt loads its platform plugins by name, so no import table names them.
    waiting += [p for f in folders for p in f.parent.glob("share/qt6/plugins/platforms/*.dll")]
    while waiting:
        path = waiting.pop()
        if path.name.lower() in loaded:
            continue
        loaded[path.name.lower()] = path
        for name in _imports(path):
            if _MICROSOFT.match(name):
                refused.append(f"{path} loads {name}")
            found = next((f / name for f in [path.parent, *folders] if (f / name).is_file()), None)
            if found:
                waiting.append(found)
    print(f"{len(loaded)} files besides Windows' own:", *sorted(str(p) for p in loaded.values()), sep="\n  ")
    print("\n".join(refused) or "None is a Microsoft runtime file.")
    return 1 if refused or len(loaded) < 5 else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
