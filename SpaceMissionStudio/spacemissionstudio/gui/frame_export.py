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

"""Results › 3D View › Show › Export frames, and ``spacemissionstudio
snapshot`` (42 review I42-20, decisions VW-3 to VW-5): the view's frames
written as a numbered PNG sequence, or stills at given times for reports.

The page draws each frame and hands back its canvas
(``MV.snapshot(frame)`` in ``assets/mission_view/mission_view.js``), so a
frame is what the view shows without its HTML labels and panel. Nothing
is encoded into a video: no ffmpeg (the review's rule). Everything stays
on this computer.
"""

from __future__ import annotations

import base64
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

_PNG_URL = "data:image/png;base64,"
MAX_FRAMES = 2000  # the most frames one export writes
DEFAULT_FRAMES = 100  # [-] Export frames' starting count
NO_PICTURE = ("the 3D view could not draw a picture: it needs WebGL, and the page reports none (or its "
              "context was lost)")


def frame_indices(times_s, start_s: float, end_s: float, count: int) -> list[int]:
    """``count`` frames of a scene on ``times_s`` evenly spread from
    ``start_s`` to ``end_s`` [s], each the nearest frame, repeats dropped:
    a short run gives fewer frames than asked."""
    times = np.asarray(times_s, dtype=float)
    if not len(times):
        return []
    low, high = sorted((float(start_s), float(end_s)))
    wanted = np.linspace(low, high, max(1, int(count)))
    return list(dict.fromkeys(nearest_frame(times, t) for t in wanted))


def nearest_frame(times_s, t_s: float) -> int:
    """The frame of ``times_s`` nearest to ``t_s`` [s]."""
    times = np.asarray(times_s, dtype=float)
    return int(np.argmin(np.abs(times - float(t_s))))


def frame_name(prefix: str, number: int) -> str:
    """The file name of the ``number``-th frame written: ``<prefix>_0001.png``."""
    return f"{prefix}_{number:04d}.png"


def png_bytes(data_url) -> bytes | None:
    """The PNG in ``data_url`` (``MV.snapshot``'s answer), or None for no
    picture."""
    if not isinstance(data_url, str) or not data_url.startswith(_PNG_URL):
        return None
    return base64.b64decode(data_url[len(_PNG_URL):])


class FrameExporter(QObject):
    """Writes ``frames`` of a shown :class:`MissionViewWidget` as PNG files
    in ``folder``, one at a time (each waits for the page's picture), then
    shows the frame that was shown before. ``progress(done, total)``,
    ``finished(paths)``, ``failed(message)``."""

    progress = Signal(int, int)
    finished = Signal(list)
    failed = Signal(str)

    def __init__(self, view, frames: list[int], folder: Path, prefix: str, names: list[str] | None = None,
                 parent: QObject | None = None):
        super().__init__(parent)
        self._view = view
        self._frames = list(frames)
        self._folder = Path(folder)
        self._names = names or [frame_name(prefix, k + 1) for k in range(len(self._frames))]
        self._paths: list[Path] = []
        self._cancelled = False
        self._shown = view.slider.value()

    def start(self) -> None:
        """Begin writing (the folder is made if needed)."""
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.failed.emit(f"could not make the folder {self._folder}: {exc}")
            return
        self._next()

    def cancel(self) -> None:
        """Stop after the frame being written."""
        self._cancelled = True

    def _next(self) -> None:
        done = len(self._paths)
        if self._cancelled or done == len(self._frames):
            self._view.show_frame(self._shown)
            self.finished.emit(list(self._paths))
            return
        self._view._call(f"MV.snapshot({int(self._frames[done])})", self._got)

    def _got(self, data_url) -> None:
        picture = png_bytes(data_url)
        if picture is None:
            self._view.show_frame(self._shown)
            self.failed.emit(NO_PICTURE)
            return
        path = self._folder / self._names[len(self._paths)]
        try:
            path.write_bytes(picture)
        except OSError as exc:
            self._view.show_frame(self._shown)
            self.failed.emit(f"could not write {path}: {exc}")
            return
        self._paths.append(path)
        self.progress.emit(len(self._paths), len(self._frames))
        QTimer.singleShot(0, self._next)


class ExportFramesDialog(QDialog):
    """Show › Export frames: the span of the run, the number of frames and
    the folder."""

    def __init__(self, duration_s: float, frames_in_scene: int, folder: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Export frames")
        layout = QVBoxLayout(self)
        intro = QLabel("Writes the 3D view's frames as numbered PNG files, as the view shows them, without the "
                       "labels and the panel.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        form = QFormLayout()
        self.start_box = QDoubleSpinBox()
        self.end_box = QDoubleSpinBox()
        for box, value in ((self.start_box, 0.0), (self.end_box, duration_s)):
            box.setRange(0.0, max(duration_s, 0.0))
            box.setDecimals(1)
            box.setSuffix(" s")
            box.setValue(value)
        self.start_box.setToolTip("The first frame: time from the start of the run")
        self.end_box.setToolTip("The last frame: time from the start of the run")
        form.addRow("From", self.start_box)
        form.addRow("To", self.end_box)
        self.count_box = QSpinBox()
        self.count_box.setRange(1, MAX_FRAMES)
        self.count_box.setValue(min(DEFAULT_FRAMES, max(frames_in_scene, 1)))
        self.count_box.setToolTip(f"How many frames to write, evenly spread (the run has {frames_in_scene})")
        form.addRow("Frames", self.count_box)
        row = QHBoxLayout()
        self.folder_edit = QLineEdit(folder)
        self.folder_edit.setToolTip("The folder the frames go to")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        row.addWidget(self.folder_edit, 1)
        row.addWidget(browse)
        form.addRow("Folder", row)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Export")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Folder for the frames", self.folder_edit.text())
        if folder:
            self.folder_edit.setText(folder)

    def choice(self) -> tuple[float, float, int, Path]:
        """(from [s], to [s], frames, folder)."""
        return (self.start_box.value(), self.end_box.value(), self.count_box.value(),
                Path(self.folder_edit.text().strip() or "."))
