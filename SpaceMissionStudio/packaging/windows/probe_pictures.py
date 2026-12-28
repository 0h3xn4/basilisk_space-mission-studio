"""Probe, not to merge: does the installed app read each of its JPEG pictures, each time, and how does it exit?

Runs with the runner's Python; the installed Python is the child, stopped on its marker (decision F12-21)."""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
import marker_child  # noqa: E402

PICTURES = """
import sys
import threading
from pathlib import Path

from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import QApplication

app = QApplication(sys.argv[:1])
import spacemissionstudio
from spacemissionstudio.gui import icons

pictures = sorted((Path(spacemissionstudio.__file__).parent / "gui" / "assets").rglob("*.jpg"))
print("pictures:", len(pictures), "formats:", [bytes(f).decode() for f in QImageReader.supportedImageFormats()])
failures, reads = [], [0]
lock = threading.Lock()


def read(rounds: int, where: str) -> None:
    for number in range(rounds):
        for path in pictures:
            reader = QImageReader(str(path))
            image = reader.read()
            with lock:
                reads[0] += 1
                if image.isNull():
                    failures.append(f"{where} round {number} {path.name}: {reader.errorString()} {reader.error()}")


read(10, "start")
threads = [threading.Thread(target=read, args=(10, f"thread {n}")) for n in range(4)]
[t.start() for t in threads]
[t.join() for t in threads]
from spacemissionstudio.gui.main_window import MainWindow
from spacemissionstudio.gui.theme import apply_theme

apply_theme(app)
window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
window.show()
app.processEvents()
read(10, "with the window")
layer = icons._earth_layer()
print("reads:", reads[0], "failures:", len(failures), failures[:5], "icon layer:", layer is not None, icons._read_failures)
assert not failures and layer is not None and len(pictures) >= 14, failures[:5]
print("PICTURES READ", flush=True)
"""

CLOSE = """
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from spacemissionstudio.gui import app as gui_app
from spacemissionstudio.gui.main_window import MainWindow


def close() -> None:
    dialog = QApplication.activeModalWidget()
    print("closing; dialog:", type(dialog).__name__, flush=True)
    if dialog is not None:
        dialog.close()
    for widget in QApplication.topLevelWidgets():
        if isinstance(widget, MainWindow):
            print("window closed:", widget.close(), flush=True)
    QTimer.singleShot(2000, QApplication.quit)


built = gui_app.freeze_start_up_objects


def when_up() -> None:
    built()
    print("whole window up", flush=True)
    QTimer.singleShot(5000, close)


gui_app.freeze_start_up_objects = when_up
code = gui_app.main(sys.argv[:1])
print("event loop ended:", code, flush=True)
sys.exit(code)
"""


def main() -> int:
    python = sys.argv[1]
    result = marker_child.run_until_marker(
        [python, "-I", "-X", "faulthandler", "-c", PICTURES + marker_child.WAIT_TO_BE_STOPPED], "PICTURES READ", timeout=300.0
    )
    print(os.environ.get("QT_QPA_PLATFORM"), "pictures:", result.stdout, result.stderr[-1500:], result.marker_seen, flush=True)
    for number in range(3):  # for information: the real app, opened and closed as a user does
        start = time.monotonic()
        try:
            run = subprocess.run([python, "-I", "-X", "faulthandler", "-c", CLOSE], capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
            print("close", number, "exit code", run.returncode, f"{time.monotonic() - start:.1f} s", run.stdout, run.stderr[-2500:], flush=True)
        except subprocess.TimeoutExpired as late:
            print("close", number, "did not end:", late.stdout, late.stderr, flush=True)
    return 0 if result.marker_seen else 1


if __name__ == "__main__":
    sys.exit(main())
