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
"""What the 3D view of the model editor and the thermal pages shows, and a
click or a turn in it, the same way whether the web page draws it or the
C++ widget (decision CPP-10): a test that uses this covers both."""

import json

import numpy as np
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

_PAGE = "document.getElementById('model-view')"


def ask_page(qtbot, view, script: str):
    """The value of ``script`` in the web page of ``view``."""
    out = []
    view.web_view.page().runJavaScript(script, 0, out.append)
    qtbot.waitUntil(lambda: bool(out), timeout=20000)
    return out[0]


def shown_traces(qtbot, view) -> list[str]:
    """The names of the traces drawn."""
    if view.native is not None:
        return view.native.state().get("traces", [])
    return json.loads(ask_page(qtbot, view, f"JSON.stringify(({_PAGE}.data || []).map(function(t) "
                                            "{ return t.name; }))"))


def wait_until_shown(qtbot, view, name: str | None = None) -> None:
    """Wait until the view has drawn a figure (one with the trace ``name``)."""
    qtbot.waitUntil(lambda: view._ready, timeout=30000)
    qtbot.waitUntil(lambda: (name in shown_traces(qtbot, view)) if name else bool(shown_traces(qtbot, view)),
                    timeout=30000)
    if view.native is not None:
        qtbot.waitUntil(lambda: not view.native.state()["waiting"], timeout=10000)


def shown_camera(qtbot, view) -> dict:
    """The camera the view draws with: ``eye``, ``up``, ``center`` and ``projection``."""
    if view.native is not None:
        said = view.native.state()
        return said["camera"] | {"projection": {"type": "orthographic" if said["parallel"] else "perspective"}}
    return json.loads(ask_page(qtbot, view, f"JSON.stringify({_PAGE}._fullLayout.scene.camera)"))


def mouse(widget, kind, at: QPointF, button=Qt.MouseButton.NoButton, held=Qt.MouseButton.NoButton) -> None:
    """A mouse event at ``at`` in ``widget``."""
    QApplication.sendEvent(widget, QMouseEvent(kind, at, widget.mapToGlobal(at), button, held,
                                               Qt.KeyboardModifier.NoModifier))


def turn(qtbot, view) -> dict:
    """Turn the view as a user does, and give the camera it reports."""
    before = view.camera()
    if view.native is not None:
        middle, left = QPointF(view.view.rect().center()), Qt.MouseButton.LeftButton
        mouse(view.view, QEvent.Type.MouseButtonPress, middle, left, left)
        mouse(view.view, QEvent.Type.MouseMove, middle + QPointF(60.0, -25.0), held=left)
        mouse(view.view, QEvent.Type.MouseButtonRelease, middle + QPointF(60.0, -25.0), left)
    else:
        camera = {"eye": {"x": 0.0, "y": -0.5, "z": 0.2}, "up": {"x": 0.0, "y": 0.0, "z": 1.0},
                  "center": {"x": 0.1, "y": 0.0, "z": 0.0}}
        ask_page(qtbot, view, f"Plotly.relayout({_PAGE}, {{'scene.camera': {json.dumps(camera)}}}); 1")
    qtbot.waitUntil(lambda: view.camera() is not None and view.camera() != before, timeout=20000)
    return view.camera()


def places(view, points) -> np.ndarray:
    """Where the C++ view draws ``points`` (n, 3) [m], in its pixels."""
    said = view.native.state()
    camera = {name: np.array([where[axis] for axis in "xyz"]) for name, where in said["camera"].items()}
    back = camera["eye"] - camera["center"]
    distance = np.linalg.norm(back)
    back = back / distance
    right = np.cross(camera["up"], back)
    right /= np.linalg.norm(right)
    seen = (np.asarray(points, dtype=float) - said["centre"]) / said["scale"] - camera["eye"]
    away = distance if said["parallel"] else -(seen @ back)
    width, height = said["room"]
    reach = away * np.tan(np.radians(22.5)) * 2.0 / height
    return np.column_stack([0.5 * width + seen @ right / reach, 0.5 * height - seen @ np.cross(back, right) / reach])


def _targets(trace, point: int | None) -> np.ndarray:
    """Points of a trace to click at: its triangles' middles, or its own
    points (only ``point``)."""
    points = np.column_stack([trace.x, trace.y, trace.z]).astype(float)
    if trace.type == "mesh3d":
        points = points[np.column_stack([trace.i, trace.j, trace.k])].mean(axis=1)
    elif point is not None:
        points = points[[point]]
    return points[np.isfinite(points).all(axis=1)]


def point_at(qtbot, view, name: str, point: int | None = None) -> QPointF:
    """Move the mouse onto the trace ``name`` where nothing hides it."""
    wait_until_shown(qtbot, view, name)
    trace = next(t for t in view.figure.data if t.name == name)
    for x, y in places(view, _targets(trace, point)):
        mouse(view.view, QEvent.Type.MouseMove, QPointF(x, y))
        if view.native.state()["pointed"] == name:
            return QPointF(x, y)
    raise AssertionError(f"{name} is nowhere to be seen")


def click_beside(qtbot, view) -> None:
    """Click where a click picks nothing: a body axis on the page, the
    corner of the C++ view."""
    if view.native is None:
        click(qtbot, view, "x axis")
        return
    for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
        mouse(view.view, kind, QPointF(3.0, 3.0), Qt.MouseButton.LeftButton)


def click(qtbot, view, name: str, point: int = 0) -> None:
    """Click the trace ``name`` at its ``point``, or anywhere on its triangles."""
    if view.native is not None:
        at, left = point_at(qtbot, view, name, point), Qt.MouseButton.LeftButton
        mouse(view.view, QEvent.Type.MouseButtonPress, at, left, left)
        mouse(view.view, QEvent.Type.MouseButtonRelease, at, left)
        return
    wait_until_shown(qtbot, view, name)
    number = shown_traces(qtbot, view).index(name)
    ask_page(qtbot, view, f"var gd = {_PAGE}, t = gd.data[{number}]; gd.emit('plotly_click', {{points: [{{data: t, "
                          f"pointNumber: {point}, customdata: (t.customdata || [])[{point}]}}]}}); 1")
