"""Probe, not to merge: the app started by its own entry points; what can it read?"""
import sys

from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage, QImageReader
from PySide6.QtWidgets import QApplication

from spacemissionstudio import cli
from spacemissionstudio.gui import app as gui_app
from spacemissionstudio.gui import icons

built = gui_app.freeze_start_up_objects


def report():
    formats = " ".join(bytes(f).decode() for f in QImageReader.supportedImageFormats())
    print("  start:", sys.argv[1:], "earth layer:", icons._earth_layer() is not None, "failures:", icons._read_failures,
          "jpeg:", not QImage(str(icons._EARTH_TEXTURE)).isNull(), "formats:", formats, flush=True)
    QTimer.singleShot(1000, QApplication.quit)


def up():
    built()
    QTimer.singleShot(1000, report)


gui_app.freeze_start_up_objects = up
sys.exit(cli.main(sys.argv[1:]))
