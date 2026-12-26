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
"""Results › Relative Motion (I42-13): the pair picked, the headline
figures, the four views, the keep-out sphere, the time cursor, Save CSV
and the tab shown only for runs with two spacecraft or more."""

import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui

MU = 3.986004418e14  # [m^3/s^2]
SMA = 6878137.0  # [m]
_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture(autouse=True)
def _isolated_autosave(tmp_path, monkeypatch):
    """Keep the window's autosave away from the real home directory."""
    from spacemissionstudio.gui import autosave

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")


def _circular(t, phase_rad: float, radius_m: float = SMA):
    """Inertial states on a circular equatorial orbit, ``phase_rad`` ahead."""
    n = math.sqrt(MU / SMA ** 3)  # [rad/s]
    angle = n * t + phase_rad
    speed = n * radius_m  # [m/s]
    r = np.stack([radius_m * np.cos(angle), radius_m * np.sin(angle), np.zeros_like(t)], axis=1)
    v = np.stack([-speed * np.sin(angle), speed * np.cos(angle), np.zeros_like(t)], axis=1)
    return r, v


def _result(names=("alpha", "beta", "gamma"), lead_m=(0.0, 150.0, 2000.0)):
    """A made-up run: spacecraft on one circular orbit, each ``lead_m`` ahead."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    t = np.arange(0.0, 600.0, 10.0)  # [s]
    result = ResultSet("relative motion test")
    for name, lead in zip(names, lead_m, strict=True):
        r, v = _circular(t, lead / SMA)
        result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"), r, units="m"))
        result.add(TimeSeries(f"{name}.velocity_N", t, ("x", "y", "z"), v, units="m/s"))
    return result


def _scenario(names=("alpha", "beta", "gamma"), follower=None):
    """Enough of a scenario: names in order; ``follower`` = (chief, follower)."""
    spacecraft = []
    for name in names:
        roe = SimpleNamespace(chief_spacecraft=follower[0]) if follower and name == follower[1] else None
        spacecraft.append(SimpleNamespace(name=name, roe_formation=roe, phasing_keeping=None))
    return SimpleNamespace(spacecraft=spacecraft)


def _widget(qtbot):
    from spacemissionstudio.gui.relative_motion_widget import RelativeMotionWidget

    widget = RelativeMotionWidget()
    qtbot.addWidget(widget)
    widget.resize(1280, 720)
    widget.show()
    return widget


def test_the_page_starts_with_a_formation_follower_and_its_chief(qtbot):
    """A scenario whose gamma follows beta (ROE formation) opens on that pair;
    without a formation, the first two spacecraft. The sheet gives the pair's
    closest approach in metres."""
    widget = _widget(qtbot)
    widget.set_run(_scenario(follower=("beta", "gamma")), _result(), "2030-01-01T00:00:00")
    assert (widget.chief_combo.currentText(), widget.deputy_combo.currentText()) == ("beta", "gamma")
    widget.set_run(_scenario(), _result(), "2030-01-01T00:00:00")
    assert (widget.chief_combo.currentText(), widget.deputy_combo.currentText()) == ("alpha", "beta")
    rows = {name: (value, unit) for name, value, unit in widget.sheet.rows}
    assert rows["Closest approach"][1] == "m"
    assert float(rows["Closest approach"][0]) == pytest.approx(150.0, abs=0.1)
    assert rows["Closest approach at"][0].endswith("Z") and rows["Closest approach at"][1] == "UTC"
    assert widget.motion.position_H[0, 1] == pytest.approx(150.0, abs=1e-3)  # beta flies 150 m ahead
    widget.wait()


def test_swap_and_never_a_spacecraft_seen_from_itself(qtbot):
    """Swap exchanges chief and deputy; choosing the deputy as chief moves the
    deputy to another spacecraft."""
    widget = _widget(qtbot)
    widget.set_run(_scenario(), _result(), None)
    widget.swap()
    assert (widget.chief_combo.currentText(), widget.deputy_combo.currentText()) == ("beta", "alpha")
    assert widget.motion.position_H[0, 1] == pytest.approx(-150.0, abs=1e-3)
    widget.chief_combo.setCurrentText("alpha")
    assert widget.deputy_combo.currentText() != "alpha"
    assert widget.motion is not None and widget.motion.chief == "alpha"
    widget.wait()


def test_the_four_views_draw_the_keep_out_sphere_and_the_cursor(qtbot):
    """3D has the keep-out sphere and the chief at the origin; the plane
    views draw the sphere as a circle on equal axes; Range marks the radius
    and the cursor. Lengths switch to km from a greatest range of 10 km."""
    from spacemissionstudio.gui.relative_motion_widget import VIEWS, view_figure
    from spacemissionstudio.gui.time_cursor import TimeCursor

    widget = _widget(qtbot)
    cursor = TimeCursor()
    widget.set_time_cursor(cursor)
    widget.keep_out_field.setValue(120.0)  # before the run: a radius typed later redraws after 250 ms
    widget.set_run(_scenario(), _result(), None)
    assert [key for key, _label in VIEWS] == ["3d", "vbar_rbar", "vbar_hbar", "range"]
    figure = widget.plot.figure
    assert widget.current_view() == "3d"
    sphere = next(trace for trace in figure["data"] if trace["type"] == "surface")
    assert max(max(row) for row in sphere["z"]) == pytest.approx(120.0, rel=1e-6)
    assert any(trace.get("name") == "alpha" and trace["x"] == [0.0] for trace in figure["data"])
    widget.set_view("vbar_rbar")
    figure = widget.plot.figure
    circle = figure["layout"]["shapes"][0]
    assert circle["type"] == "circle" and circle["x1"] == pytest.approx(120.0)
    assert figure["layout"]["yaxis"]["scaleanchor"] == "x"
    cursor.set_time(300.0)
    qtbot.waitUntil(lambda: any(trace.get("name") == "Deputy at the cursor"
                                for trace in widget.plot.figure["data"]), timeout=5000)
    widget.set_view("range")
    shapes = widget.plot.figure["layout"]["shapes"]
    assert shapes[0]["y0"] == pytest.approx(120.0) and shapes[1]["x0"] == pytest.approx(300.0 / 3600.0)
    widget.chief_combo.setCurrentText("alpha")
    widget.deputy_combo.setCurrentText("gamma")
    far = widget.motion
    far.position_H = far.position_H * 10.0  # 20 km: km from here on
    km = view_figure(far, "vbar_hbar", 120.0)
    assert km["layout"]["xaxis"]["title"]["text"].endswith("[km]")
    widget.wait()


def test_the_keep_out_radius_is_a_view_setting_kept_between_sessions(qtbot):
    """The radius goes to the app's settings, never into the scenario; a new
    page starts with it; the sheet counts the entries into the sphere."""
    widget = _widget(qtbot)
    widget.set_run(_scenario(), _result(), None)
    widget.keep_out_field.setValue(500.0)
    rows = {name: value for name, value, _unit in widget.sheet.rows}
    assert rows["Keep-out entries"] == "1" and rows["Time inside keep-out"] == "590"
    widget.keep_out_field.setValue(100.0)
    rows = {name: value for name, value, _unit in widget.sheet.rows}
    assert rows["Keep-out entries"] == "0"
    widget.wait()
    again = _widget(qtbot)
    assert again.keep_out_m() == 100.0


def test_save_csv_writes_the_pair_and_records_the_export(qtbot, tmp_path):
    """Save CSV... writes the relative states (frame and t0 in its first
    lines) in a worker, and Exports › All exports lists it."""
    from spacemissionstudio.gui import export_log

    widget = _widget(qtbot)
    widget.set_run(_scenario(), _result(), None)
    path = tmp_path / "pair"
    widget.choose_csv_path = lambda: path
    widget.save_button.click()
    qtbot.waitUntil(lambda: export_log.last("relative_motion_csv") is not None, timeout=10000)
    written = path.with_suffix(".csv")
    lines = written.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "# SpaceMissionStudio relative motion of beta seen from alpha"
    assert lines[1].startswith("# frame: Hill frame H of alpha")
    header = next(line for line in lines if not line.startswith("#"))
    assert header.split(",")[:4] == ["time_s", "radial_m", "along_track_m", "cross_track_m"]
    data = np.loadtxt(written, delimiter=",", comments="#", skiprows=4)
    assert data.shape == (60, 9)
    assert data[0, 2] == pytest.approx(150.0, abs=1e-3)
    assert export_log.last("relative_motion_csv")[1] == str(written)
    widget.wait()


def test_one_spacecraft_shows_the_empty_state(qtbot):
    """A run of one spacecraft: nothing to compare, the empty state says why."""
    widget = _widget(qtbot)
    widget.set_run(_scenario(("alpha",)), _result(("alpha",), (0.0,)), None)
    assert widget.motion is None
    assert widget.empty_state.isVisible() and not widget._body.isVisible()
    assert "two spacecraft" in widget.empty_state.text()
    assert not widget.save_button.isEnabled()


def test_the_tab_follows_the_run_shown(qtbot, monkeypatch):
    """Results › Relative Motion comes after the 3D View for a run of two
    spacecraft or more and goes for a run of one; clearing the views keeps
    the tab only while it is the one shown."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(_TEMPLATES / "05_formation_flying_phasing.json")
    tabs = window.results_views
    widget = window.relative_motion_widget
    assert tabs.indexOf(widget) < 0
    window._set_relative_motion_tab(_scenario(), _result())
    assert tabs.indexOf(widget) == tabs.indexOf(window.mission_view_widget) + 1
    assert tabs.tabText(tabs.indexOf(widget)) == "Relative Motion"
    window._clear_run_views()
    assert tabs.indexOf(widget) < 0
    window._set_relative_motion_tab(_scenario(), _result())
    tabs.setCurrentWidget(widget)
    window._clear_run_views()
    assert tabs.indexOf(widget) >= 0 and widget.motion is None
    window._set_relative_motion_tab(_scenario(("alpha",)), _result(("alpha",), (0.0,)))
    assert tabs.indexOf(widget) < 0
    widget.wait()


def test_the_tab_comes_after_the_sky_view_when_both_show(qtbot, monkeypatch):
    """With the Sky View shown after the 3D View, Relative Motion goes after
    the Sky View, whichever was added last."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(_TEMPLATES / "05_formation_flying_phasing.json")
    tabs = window.results_views
    tabs.insertTab(tabs.indexOf(window.mission_view_widget) + 1, window.sky_view_widget, "Sky View")
    window._set_relative_motion_tab(_scenario(), _result())
    order = [tabs.tabText(i) for i in range(tabs.count())]
    assert order.index("Relative Motion") == order.index("Sky View") + 1 == order.index("3D View") + 2
    window.relative_motion_widget.wait()


def test_the_approach_zones_are_view_settings_counted_and_drawn(qtbot):
    """The approach ellipsoid and corridor (PX-9) start off; switched on they
    add their rows to the sheet and their shapes to the views, and a new
    page starts with them as they were left (the app's settings, never the
    scenario)."""
    widget = _widget(qtbot)
    widget.set_run(_scenario(), _result(), None)
    assert widget.ellipsoid() is None and widget.corridor() is None
    assert "Approach ellipsoid entries" not in {name for name, _v, _u in widget.sheet.rows}
    widget.ellipsoid_group.setChecked(True)
    widget.ellipsoid_fields["along"].setValue(400.0)
    widget.corridor_group.setChecked(True)
    widget.corridor_axis_combo.setCurrentIndex(widget.corridor_axis_combo.findData("+vbar"))
    widget.corridor_angle_field.setValue(20.0)
    rows = {name: value for name, value, _unit in widget.sheet.rows}
    assert rows["Approach ellipsoid entries"] == "1"  # beta stays 150 m ahead: inside 1000 x 400 x 1000 m
    assert rows["Corridor violations"] == "0"  # ahead on V-bar, inside a 200 m sphere: in the +V-bar cone
    widget.corridor_axis_combo.setCurrentIndex(widget.corridor_axis_combo.findData("-vbar"))
    rows = {name: value for name, value, _unit in widget.sheet.rows}
    assert rows["Corridor violations"] == "1" and rows["Time outside the corridor"] == "590"
    widget.set_view("vbar_rbar")
    qtbot.waitUntil(lambda: any(shape.get("name") == "Approach corridor"
                                for shape in widget.plot.figure["layout"]["shapes"]), timeout=5000)
    shapes = widget.plot.figure["layout"]["shapes"]
    ellipse = next(shape for shape in shapes if shape.get("name") == "Approach ellipsoid")
    assert ellipse["x1"] == pytest.approx(400.0) and ellipse["y1"] == pytest.approx(1000.0)
    edges = [shape for shape in shapes if shape.get("name") == "Approach corridor"]
    assert len(edges) == 2 and all(shape["x1"] < 0 for shape in edges)  # behind the chief
    widget.set_view("3d")
    names = {trace.get("name") for trace in widget.plot.figure["data"]}
    assert {"Approach ellipsoid", "Approach corridor", "Keep-out sphere"} <= names
    widget.wait()
    again = _widget(qtbot)
    assert again.ellipsoid() == again.ellipsoid().__class__(1000.0, 400.0, 1000.0)
    assert again.corridor().axis == "-vbar" and again.corridor().half_angle_deg == 20.0


def test_the_rendezvous_plan_starts_at_the_cursor_and_lists_its_burns(qtbot):
    """The rendezvous plan (PX-10) is off until switched on; then the sheet
    gives its two burns and their sum, the views draw its arc dashed, it
    starts at the time cursor, and a plan that can't be made says why in
    the notes."""
    from spacemissionstudio.gui.time_cursor import TimeCursor

    widget = _widget(qtbot)
    cursor = TimeCursor()
    widget.set_time_cursor(cursor)
    widget.set_run(_scenario(), _result(), "2030-01-01T00:00:00")
    assert widget.plan() == (None, "")
    widget.plan_group.setChecked(True)
    widget.plan_transfer_field.setValue(30.0)
    widget.plan_target_fields["along"].setValue(50.0)
    rows = {name: (value, unit) for name, value, unit in widget.sheet.rows}
    plan, _why = widget.plan()
    assert plan.start_s == 0.0 and plan.transfer_s == 1800.0
    assert plan.target_H.tolist() == [0.0, 50.0, 0.0]
    assert rows["Plan delta-V"] == (f"{plan.total_delta_v:.4f}", "m/s") and plan.total_delta_v > 0.0
    assert rows["Plan starts at"][0].startswith("2030-01-01T00:00:00")
    cursor.set_time(300.0)
    assert widget.plan()[0].start_s == 300.0
    qtbot.waitUntil(lambda: any(trace.get("name") == "Planned transfer" for trace in widget.plot.figure["data"]),
                    timeout=5000)
    widget.motion.frame_rate = None  # a pair with no frame rate: nothing to plan with
    widget.plan_target_fields["along"].setValue(60.0)
    assert widget.plan()[0] is None
    assert any(note.startswith("Rendezvous plan:") for note in widget.notes.notes)
    widget.wait()
