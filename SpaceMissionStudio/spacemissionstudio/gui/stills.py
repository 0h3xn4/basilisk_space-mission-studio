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

"""Stills of the 3D view at given times, for ``spacemissionstudio
snapshot`` (42 review I42-20, decisions VW-3 to VW-5). A module of its
own: it builds the 3D view, which itself imports
:mod:`spacemissionstudio.gui.frame_export` for its Export frames dialog.
"""

from __future__ import annotations

from pathlib import Path

from .frame_export import FrameExporter, nearest_frame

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
        page = view.web_view.page()
        page.runJavaScript("[MV.canvas().width, MV.canvas().height]", 0, answer.append)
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
        page = view.globe
        for _attempt in range(4):  # the controls can wrap to another row at a new width: measure again
            if (page.width(), page.height()) == tuple(size):
                break
            view.resize(view.width() + size[0] - page.width(), view.height() + size[1] - page.height())
            _wait(lambda: False, 0.3)
        if view.web_view is not None:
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
