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
"""The 3D plots of Results › Relative Motion and Libration Orbit in the C++
view (decision CPP-10): surfaces, the title and the legend whose entries hide
and show, and the numbers of a point under the pointer."""

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt

from spacemissionstudio.engine import relative_motion as rm
from spacemissionstudio.gui import native_model_view, native_plots, native_view3d
from spacemissionstudio.gui.monte_carlo_insight import InsightPlot
from spacemissionstudio.gui.relative_motion_widget import view_figure

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "gui"))
from model_view import mouse, places  # noqa: E402


@pytest.fixture(autouse=True)
def _libraries():
    assert native_view3d.library() is not None, "SMS_VIEW3D_LIBRARY names no library that fits"


def _motion():
    """A deputy that goes round alpha at 300 m to 600 m, for 6000 s."""
    t = np.linspace(0.0, 6000.0, 601)  # [s]
    angle = 0.0011 * t  # [rad]
    position = np.column_stack([300.0 * np.cos(angle), -600.0 * np.sin(angle), 200.0 * np.sin(angle)])
    return SimpleNamespace(position_H=position, time_s=t, range_m=np.linalg.norm(position, axis=1), chief="alpha",
                           deputy="beta")


def _plot(qtbot):
    plot = InsightPlot("Nothing yet")
    qtbot.addWidget(plot)
    plot.resize(900, 640)
    plot.show()
    return plot


def test_the_3d_view_of_a_formation_needs_no_web_page(qtbot):
    """The keep-out sphere, the zones and the path are drawn with a title;
    a click on a name in the legend hides what it names and stays so in the
    next figure; the plane views go to the native plots."""
    plot, motion = _plot(qtbot), _motion()
    zones = rm.ApproachEllipsoid(200.0, 400.0, 200.0), rm.ApproachCorridor("-vbar", 12.0)
    plot.show_figure(lambda: view_figure(motion, "3d", 150.0, 3000.0, *zones))
    view = plot.native_scene
    assert plot.web_view is None and plot.stack.currentWidget() is view.widget
    assert view.picture()[:4] == b"\x89PNG"
    said = view.state()
    assert said["fault"] == "" and "Chief-centred view" in said["title"] and said["room"] == [900, 540]
    names = ["Keep-out sphere", "Deputy's path", "alpha", "Deputy at the start", "Deputy at the cursor",
             "Approach ellipsoid", "Approach corridor"]
    assert said["traces"] == said["legend"] == names and said["hidden"] == []

    left = Qt.MouseButton.LeftButton
    for y in range(40, 100, 6):  # [px] down to the legend's first row: the font decides how many rows it has
        mouse(view.widget, QEvent.Type.MouseButtonPress, QPointF(60.0, y), left, left)
        mouse(view.widget, QEvent.Type.MouseButtonRelease, QPointF(60.0, y), left)
        if view.state()["hidden"]:
            break
    assert view.state()["hidden"] == names[:1]
    plot.show_figure(lambda: view_figure(motion, "3d", 150.0, 4000.0, *zones))
    assert view.state()["hidden"] == names[:1]

    if native_plots.library() is not None:
        plot.show_figure(lambda: view_figure(motion, "vbar_rbar", 150.0))
        assert plot.web_view is None and plot.stack.currentWidget() is plot.native_plot.widget


def test_the_pointer_reads_the_numbers_of_a_point(qtbot):
    """The words under the pointer hold the point's own numbers in the
    figure's units and formats, and the number that comes with the point."""
    plot, motion = _plot(qtbot), _motion()
    figure = view_figure(motion, "3d", 10.0)
    path = next(trace for trace in figure["data"] if trace["name"] == "Deputy's path")
    path["customdata"] = motion.time_s / 60.0
    path["hovertemplate"] = "V %{x:.6g} m, R %{z:.2f} m<br>T+%{customdata:.1f} min<extra></extra>"
    plot.show_figure(lambda: figure)
    view = plot.native_scene
    k = 150  # 1500 s: away from every marker
    radial, along, cross = motion.position_H[k]
    x, y = places(SimpleNamespace(native=view), [[along, cross, radial]])[0]
    mouse(view.widget, QEvent.Type.MouseMove, QPointF(x, y + 100.0))  # 100 px for the title and the legend
    assert view.state()["pointed"] == "Deputy's path"
    assert view.state()["hover"] == f"V {along:.6g} m, R {radial:.2f} m<br>T+25.0 min"


def test_a_surface_becomes_the_triangles_between_its_points():
    """Two triangles for each four points, with the surface's one colour."""
    x, y = np.meshgrid([0.0, 1.0, 2.0], [0.0, 1.0])
    mesh = native_model_view._triangles({"type": "surface", "x": x.tolist(), "y": y.tolist(), "z": (0.0 * x).tolist(),
                                         "colorscale": [[0, "#112233"], [1, "#112233"]]})
    corners = np.column_stack([mesh["x"], mesh["y"], mesh["z"]])[np.column_stack([mesh["i"], mesh["j"], mesh["k"]])]
    area = 0.5 * np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1)
    assert mesh["color"] == "#112233" and list(area) == [0.5] * 4
