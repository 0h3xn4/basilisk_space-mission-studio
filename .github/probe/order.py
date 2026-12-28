"""Probe, not to merge: an image read before the app object exists."""
import struct
import sys
import zlib

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QImage, QImageReader
from PySide6.QtWidgets import QApplication


def png():
    def chunk(k, d):
        return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"\0\1\2\3")) + chunk(b"IEND", b"")


first = sys.argv[1]
print("case:", first)
if first == "image-first":
    print("  library paths without an app:", QCoreApplication.libraryPaths())
    print("  png read:", not QImage.fromData(png()).isNull())
elif first == "paths-first":
    print("  library paths without an app:", QCoreApplication.libraryPaths())
app = QApplication([])
print("  library paths with it:", QCoreApplication.libraryPaths())
reader = QImageReader(sys.argv[2])
image = reader.read()
print("  jpeg:", "read" if not image.isNull() else "NOT READ, " + reader.errorString(), "formats:", " ".join(bytes(f).decode() for f in QImageReader.supportedImageFormats()))
