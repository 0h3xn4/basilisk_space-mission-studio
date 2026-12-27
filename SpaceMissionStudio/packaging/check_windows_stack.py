#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
"""Check the Windows stack (``packaging/windows_stack.py``) with its own Python, away from MSYS2.

It imports what the app imports, draws a plot, opens a web view, and fails when the process has loaded one of
Microsoft's redistributable runtime files. Standard library only::

    "C:\\A Folder\\python\\bin\\python.exe" -I packaging\\check_windows_stack.py
"""

import ctypes
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from windows_stack import MICROSOFT_RUNTIME  # noqa: E402

IMPORTS = """
import ssl, sqlite3, lzma, bz2, zlib, ctypes, hashlib, multiprocessing, xml.parsers.expat
import numpy, pandas, yaml, erfa, sgp4.api
import google.protobuf.message
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot
import PIL.Image, PIL.ImageFont
import PySide6.QtWebEngineWidgets, PySide6.QtPdf, PySide6.QtSvg, PySide6.QtQuickWidgets, PySide6.QtTest
import Basilisk
from Basilisk.architecture import messaging
from Basilisk.simulation import spacecraft, spiceInterface, magnetometer, vizInterface, camera, mujoco
from Basilisk.fswAlgorithms import mrpFeedback, houghCircles, limbFinding, centerRadiusCNN
"""

WEB_VIEW = """
import ctypes
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView
app = QApplication([])
view = QWebEngineView()
seen = []
view.loadFinished.connect(lambda ok: view.page().runJavaScript("6 * 7", lambda x: (seen.append(x), app.quit())))
view.setHtml("<p>text</p>")
QTimer.singleShot(60000, app.quit)
app.exec()
print("web view", seen, flush=True)
ctypes.windll.kernel32.TerminateProcess(ctypes.c_void_p(-1), 0)  # Qt WebEngine can hang in a normal exit
"""


def loaded_libraries() -> list[str]:
    """The DLLs that this process has loaded."""
    psapi, kernel = ctypes.WinDLL("psapi"), ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    process, needed = ctypes.c_void_p(kernel.GetCurrentProcess()), ctypes.c_ulong()
    modules = (ctypes.c_void_p * 4096)()
    psapi.EnumProcessModules(process, modules, ctypes.sizeof(modules), ctypes.byref(needed))
    names = []
    for module in modules[:needed.value // ctypes.sizeof(ctypes.c_void_p)]:
        name = ctypes.create_unicode_buffer(1024)  # [characters]
        psapi.GetModuleFileNameExW(process, ctypes.c_void_p(module), name, 1024)
        names.append(name.value)
    return names


def main() -> int:
    problems, names = [], {}
    for line in IMPORTS.strip().splitlines():
        try:
            exec(line, names)  # noqa: S102 -- the constant above
        except Exception as exc:  # noqa: BLE001 -- each failure is reported
            problems.append(f"{line}: {type(exc).__name__}: {exc}")
    import numpy
    from matplotlib import pyplot
    from sgp4 import api
    if abs(numpy.linalg.inv(numpy.eye(3) * 2.0)[1, 1] - 0.5) > 1e-15:
        problems.append("numpy.linalg.inv is wrong")
    if not api.accelerated:
        problems.append("sgp4 runs without its compiled part")
    with tempfile.TemporaryDirectory() as folder:
        pyplot.plot([0, 1], [0, 1])
        pyplot.savefig(Path(folder) / "plot.png")
    libraries = loaded_libraries()
    found = [name for name in libraries if MICROSOFT_RUNTIME.match(Path(name).name)]
    outside = [name for name in libraries if not name.lower().startswith(
        (sys.prefix.lower().replace("/", "\\"), os.environ["SYSTEMROOT"].lower()))
        and "\\windows defender\\" not in name.lower()]  # Windows' virus scanner looks into every process
    if found:
        problems.append("Microsoft runtime files are loaded: " + ", ".join(found))
    if outside:
        problems.append("loaded from outside the stack: " + ", ".join(outside))
    print(f"Python {sys.version.split()[0]}, NumPy {numpy.__version__}: {len(libraries)} libraries loaded", flush=True)
    try:
        done = subprocess.run([sys.executable, "-I", "-c", WEB_VIEW], capture_output=True, text=True, timeout=120,  # noqa: S603
                              check=False, env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_FORCE_STDERR_LOGGING="1"))
        print(done.stdout.strip())
        if "web view [42" not in done.stdout:
            problems.append("the web view did not run its script: " + (done.stderr or "")[-2000:])
    except subprocess.TimeoutExpired as exc:
        problems.append(f"the web view hangs: {(exc.stderr or b'')[-2000:]!r}")
    for problem in problems:
        print("ERROR:", problem)
    print(f"{len(problems)} problems")
    return min(len(problems), 1)


if __name__ == "__main__":
    raise SystemExit(main())
