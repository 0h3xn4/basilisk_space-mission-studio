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


def still_name(prefix: str, t_s: float) -> str:
    """The file name of the still at ``t_s`` [s from the run's start]:
    ``<prefix>_t000600.png``."""
    return f"{prefix}_t{int(round(t_s)):06d}.png"


def _wait(condition, timeout_s: float) -> bool:
    """Run Qt's events until ``condition()`` or ``timeout_s`` has passed."""
    import time

    from PySide6.QtWidgets import QApplication

    deadline = time.monotonic() + timeout_s
    while not condition():
        if time.monotonic() > deadline:
            return False
        QApplication.processEvents()
        time.sleep(0.01)
    return True


def _wait_for_canvas(view, size: tuple[int, int], timeout_s: float = 10.0) -> None:
    """Wait until the page's canvas has the web view's new size (the page
    resizes on its window's resize event, a moment later)."""
    answer: list = []

    def ask() -> bool:
        if answer and answer[-1] == list(size):
            return True
        view._call("[MV.canvas().width, MV.canvas().height]", answer.append)
        _wait(lambda: False, 0.1)
        return False

    _wait(ask, timeout_s)


def write_stills(scenario, result, times_s: list[float], folder: Path, *, base_dir=None, camera: str = "",
                 size: tuple[int, int] = (1280, 720), timeout_s: float = 120.0) -> list[Path]:
    """``spacemissionstudio snapshot``: the 3D view of ``result`` at each
    of ``times_s`` [s from the run's start] written to ``folder`` as PNG
    files, with the camera named ``camera`` (an entry of the view's camera
    list; empty: the first, Whole orbit). Makes the Qt application when
    there is none. Raises RuntimeError when the view cannot draw."""
    from PySide6.QtWidgets import QApplication

    from . import webengine_setup  # noqa: F401 -- the Chromium flags, before QtWebEngine and the application
    from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: F401 -- before the application is made

    app = QApplication.instance() or QApplication([])
    from .mission_view_widget import MissionViewWidget

    view = MissionViewWidget()
    try:
        view.resize(*size)
        view.show()
        view.set_run(scenario, result, base_dir)
        ready = _wait(lambda: view.scene is not None and view._page_ready and view._scene_sent, timeout_s)
        if not ready:
            raise RuntimeError("the 3D view did not show the run in time")
        # The page fills the web view: grow the window by the controls around it, so the picture is `size`.
        page = view.web_view
        for _attempt in range(4):  # the controls can wrap to another row at a new width: measure again
            if (page.width(), page.height()) == tuple(size):
                break
            view.resize(view.width() + size[0] - page.width(), view.height() + size[1] - page.height())
            _wait(lambda: False, 0.3)
        _wait_for_canvas(view, size)
        if camera:
            index = view.view_combo.findText(camera)
            if index < 0:
                choices = ", ".join(view.view_combo.itemText(k) for k in range(view.view_combo.count()))
                raise RuntimeError(f"no camera {camera!r}; the run's cameras are: {choices}")
            view.view_combo.setCurrentIndex(index)
        times = view.scene.times_s
        frames = [nearest_frame(times, times[0] + t) for t in times_s]
        prefix = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in (result.scenario_name or "still"))
        exporter = FrameExporter(view, frames, Path(folder), prefix, names=[still_name(prefix, t) for t in times_s])
        outcome: list = []
        exporter.finished.connect(outcome.append)
        exporter.failed.connect(outcome.append)
        exporter.start()
        if not _wait(lambda: bool(outcome), timeout_s):
            raise RuntimeError("the 3D view did not draw the stills in time")
        if isinstance(outcome[0], str):
            raise RuntimeError(outcome[0])
        return outcome[0]
    finally:
        view.close()
        view.deleteLater()
        app.processEvents()
