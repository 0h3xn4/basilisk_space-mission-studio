"""Probe, not to merge: does the installed app read each of its JPEG pictures, each time?"""
import sys
import threading
from pathlib import Path

from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import QApplication

app = QApplication(sys.argv[:1])
import spacemissionstudio  # noqa: E402
from spacemissionstudio.gui import icons  # noqa: E402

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
from spacemissionstudio.gui.main_window import MainWindow  # noqa: E402
from spacemissionstudio.gui.theme import apply_theme  # noqa: E402

apply_theme(app)
window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
window.show()
app.processEvents()
read(10, "with the window")
layer = icons._earth_layer()
print("reads:", reads[0], "failures:", len(failures), failures[:5], "icon layer:", layer is not None, icons._read_failures)
sys.stdout.flush()
import os  # noqa: E402

os._exit(1 if failures or layer is None or len(pictures) < 14 else 0)
