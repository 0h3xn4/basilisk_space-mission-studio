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
"""The thermal 3D viewer with readouts (slice S4, review TC-05/TC-06,
decision TV-01): numbers beside and in the 3D temperature view (the time,
sunlit or eclipse, the heaters, the hottest and coldest element, every
node now with its margin and status), labels in the scene, a time bar
with Play tied to the shared time cursor, and one colour scale that
Results › 3D View shares, where a meshed case's elements are drawn in
their own bands."""

import base64
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from timing import best_of  # noqa: E402

pytestmark = pytest.mark.requires_gui

_GUI_THREAD_MS = 50.0  # [ms] CLAUDE.md "Never freeze"


# -- the numbers, without Qt or a solve ------------------------------------------------------------------------

def test_status_and_margin_now_follow_the_limits():
    """A temperature's status names the limit it is past (survival before
    operating), and its margin is to the nearer operating limit
    (survival without operating limits), negative outside."""
    from spacemissionstudio.gui.thermal_map import margin_now, status_now

    operating, survival = (10.0, 30.0), (-5.0, 40.0)
    assert status_now(20.0, operating, survival) == "within"
    assert status_now(5.0, operating, survival) == "below operating"
    assert status_now(41.0, operating, survival) == "above survival"
    assert status_now(20.0, None, None) == "none"
    assert margin_now(25.0, operating, survival) == pytest.approx(5.0)
    assert margin_now(8.0, operating, survival) == pytest.approx(-2.0)
    assert margin_now(30.0, None, survival) == pytest.approx(10.0)
    assert margin_now(30.0, None, None) is None


def test_the_scale_bands_values_and_names_its_colours():
    """The scale both views share: each value's entry of the palette (the
    bands, then above, below and no node), the colours as RGB bytes, the
    legend; a fixed range adds the < and > bands."""
    from spacemissionstudio.gui.theme.palettes import CONTOUR_OUT_OF_RANGE, contour_band_colours
    from spacemissionstudio.gui.thermal_map import case_scale

    auto = case_scale(0.0, 10.0, bands=5, palette="Rainbow")
    assert not auto.out_of_range and list(auto.edges()) == [0.0, 2.0, 4.0, 6.0, 8.0, 10.0]
    assert list(auto.band_values(np.array([0.0, 3.0, 10.0, np.nan]))) == [0, 1, 4, 7]
    rgb = auto.palette_rgb()
    assert len(rgb) == 5 + 3 and rgb[0] == [int(contour_band_colours(5, "Rainbow")[0][i:i + 2], 16) for i in (1, 3, 5)]
    fixed = case_scale(0.0, 10.0, bands=5, fixed_range=(2.0, 4.0), palette="Rainbow")
    assert fixed.out_of_range and (fixed.low_c, fixed.high_c) == (2.0, 4.0)
    assert list(fixed.band_values(np.array([1.0, 5.0]))) == [6, 5]  # below, above
    assert fixed.outside() == CONTOUR_OUT_OF_RANGE["Rainbow"] and fixed.legend()[0] == "< 2.00"


def test_index_at_and_the_clock():
    """A time picks the nearest sample, clipped to the run; the clock reads
    T+hh:mm:ss and adds days past 24 h."""
    from spacemissionstudio.gui.thermal_map import index_at
    from spacemissionstudio.gui.thermal_readouts import clock_text

    times = np.array([0.0, 10.0, 20.0, 30.0])
    assert [index_at(times, t) for t in (-5.0, 4.9, 5.1, 26.0, 99.0)] == [0, 0, 1, 3, 3]
    assert clock_text(3725.0) == "T+01:02:05" and clock_text(90061.0) == "T+1d 01:01:01"


def _stand_in():
    """A two-node lumped case: the battery (limits 10..30 degC, one heater)
    warms from 5 to 35 degC, the panel cools from 20 to -20 degC; sunlit in
    the first half."""
    time_s = np.linspace(0.0, 100.0, 11)
    table = np.column_stack([np.linspace(5.0, 35.0, 11), np.linspace(20.0, -20.0, 11)])
    names = ["battery", "panel"]
    heater = NS(name="heater", node=0, power_w=4.0)
    on = (table[:, 0] < 12.0)[:, None]
    case = NS(name="cold", time_s=time_s, network=NS(names=names, heaters=[heater]),
              temperature_c=lambda n: table[:, names.index(n)],
              solution=NS(integration=NS(heater_on=on)),
              loads=NS(time_s=time_s, solar_w=np.column_stack([np.where(time_s < 50.0, 3.0, 0.0), 0 * time_s])))
    thermal = NS(nodes=[NS(name="battery", operating_c=[10.0, 30.0], survival_c=[-5.0, 40.0]),
                        NS(name="panel", operating_c=None, survival_c=None)])
    return case, NS(spacecraft=NS(thermal=thermal))


def test_a_snapshot_reads_every_node_the_sun_and_the_heaters_at_a_time():
    """A snapshot gives each node's value now, its run range, status and
    margin, its heater state, whether the craft is sunlit, the heater
    power, and the hottest and coldest node; a late index is clipped."""
    from spacemissionstudio.gui.thermal_map import snapshot

    case, prepared = _stand_in()
    early = snapshot(case, 1, prepared)
    battery, panel = early.nodes
    assert early.time_s == 10.0 and early.sunlit is True and early.heater_w == pytest.approx(4.0)
    assert (battery.now_c, battery.min_c, battery.max_c) == pytest.approx((8.0, 5.0, 35.0))
    assert battery.status == "below operating" and battery.margin_k == pytest.approx(-2.0)
    assert battery.heater == "on" and battery.heater_w == pytest.approx(4.0)
    assert panel.status == "none" and panel.margin_k is None and panel.heater == ""
    assert early.hottest == ("panel", pytest.approx(16.0), -1) and early.coldest[0] == "battery"
    late = snapshot(case, 99, prepared)  # clipped to the last sample
    assert late.index == 10 and late.sunlit is False and late.heater_w == 0.0
    assert late.nodes[0].heater == "off" and late.nodes[0].status == "above operating"


def test_the_readouts_show_the_snapshot_and_keep_the_selection_while_time_moves(qtbot):
    """The sheet and the table show a snapshot in numbers with units; a
    status is a word behind its icon; moving to another time changes only
    the cells, so the row picked stays picked; a double click asks to pin."""
    from spacemissionstudio.gui.thermal_map import snapshot
    from spacemissionstudio.gui.thermal_readouts import HEADERS, ThermalReadouts

    case, prepared = _stand_in()
    panel = ThermalReadouts()
    qtbot.addWidget(panel)
    panel.resize(460, 400)
    panel.show()
    panel.show_snapshot(snapshot(case, 1, prepared), pinned=["battery"])
    assert panel.sheet.value("Sun") == "sunlit" and panel.sheet.value("Heater power") == "4.0"
    assert panel.sheet.value("Hottest at") == "panel"
    model = panel.table.model
    assert list(model.headers) == list(HEADERS)
    assert model.rows[0].cells == ["battery", "8.0", "5.0 to 35.0", "-2.0", "below operating", "on (4.0 W)"]
    assert model.rows[0].marks[4][0] == "triangle-alert" and model.rows[0].marks[3][1] == "status.caution"
    assert model.rows[0].marks[0][0] == "pin" and model.rows[1].cells[4] == "no limits"
    panel.table.view.selectRow(1)
    panel.show_snapshot(snapshot(case, 6, prepared), pinned=["battery"])
    assert model.rows[0].cells[1] == "23.0" and model.rows[0].marks[0][0] == "pin"
    assert [i.row() for i in panel.table.view.selectionModel().selectedRows()] == [1]
    panel.show_snapshot(snapshot(case, 6, prepared))  # unpinned: the table is set again, sized for the names
    assert 0 not in model.rows[0].marks
    panel.table.view.selectRow(1)
    with qtbot.waitSignal(panel.pin_toggled) as asked:
        panel.pin_button.click()
    assert asked.args == ["panel"]
    panel.set_pinning(False)
    assert panel.pin_button.isHidden()


# -- a meshed solve --------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def meshed():
    """Template 33 with every node meshed into 0.1 m elements, run for
    0.07 days and its hot case solved without heater sizing."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio import api
    from spacemissionstudio.schema.thermal import ThermalMeshConfig

    path = api.template("33_microsat_thermal")
    scenario = api.load(path)
    scenario.sim_settings.duration_days = 0.07
    for node in scenario.spacecraft[0].thermal.nodes:
        node.mesh = ThermalMeshConfig(element_size_m=0.1)
    result = api.run(scenario)
    return scenario, result, path.parent, api.thermal(scenario, result, cases=["hot"], base_dir=path.parent,
                                                      size_heaters=False)


@pytest.mark.requires_basilisk
def test_the_case_field_and_the_snapshot_read_the_elements(meshed):
    """One field per case: every element's column, its node, the case's
    range over every element and time; the snapshot's hottest and coldest
    element are those of the element temperatures at its time."""
    from spacemissionstudio.gui import thermal_map

    _scenario, _result, _base_dir, analysis = meshed
    case = analysis.cases[0]
    made = thermal_map.case_field(case, analysis.prepared)
    assert thermal_map.case_field(case, analysis.prepared) is made  # kept on the case
    elements = case.elements.element_temperature_c()
    assert (made.low_c, made.high_c) == pytest.approx((np.nanmin(elements), np.nanmax(elements)), abs=1e-4)
    assert made.meshed and len(made.labels) == len(case.elements.mesh.elements) == len(made.centroids)
    battery = made.names.index("battery")
    assert all(label.startswith("battery") for label in np.array(made.labels)[made.element_node == battery])
    index = len(case.time_s) // 2
    shot = thermal_map.snapshot(case, index, analysis.prepared, made)
    now = case.elements.element_temperature_c(index)
    assert shot.hottest[1] == pytest.approx(np.nanmax(now), abs=1e-4)
    assert shot.coldest[1] == pytest.approx(np.nanmin(now), abs=1e-4)
    assert shot.hottest[0] == made.labels[int(np.nanargmax(now))]
    node = next(n for n in shot.nodes if n.name == "battery")
    assert node.now_c == pytest.approx(case.temperature_c("battery")[index])
    assert node.operating_c == (10.0, 30.0) and node.heater in ("on", "off")
    solar = case.loads.solar_w.sum(axis=1)
    assert shot.sunlit == bool(np.interp(shot.time_s, case.loads.time_s, solar) > 1e-9)


def _viewer(qtbot, meshed):
    from spacemissionstudio.gui.thermal_viewer import ThermalViewer
    from spacemissionstudio.gui.time_cursor import TimeCursor

    _scenario, _result, _base_dir, analysis = meshed
    viewer = ThermalViewer()
    qtbot.addWidget(viewer)
    cursor = TimeCursor()
    viewer.set_time_cursor(cursor)
    viewer.resize(1280, 720)
    viewer.show()
    qtbot.waitExposed(viewer)
    viewer.set_case(analysis.cases[0], analysis.prepared)
    viewer.activate()
    return viewer, cursor, analysis


@pytest.mark.requires_basilisk
def test_the_viewer_shows_numbers_labels_and_one_scale(qtbot, meshed):
    """Auto range is the case's whole range in every colour mode; hovering
    an element gives its range and margin; the highest and lowest values
    shown are labelled; a click on an element pins its node's label with
    its temperature now and its status; the readouts list every node."""
    from spacemissionstudio.gui import thermal_map
    from spacemissionstudio.gui.thermal_readouts import scale_settings

    viewer, _cursor, analysis = _viewer(qtbot, meshed)
    case = analysis.cases[0]
    made = thermal_map.case_field(case, analysis.prepared)
    figure = viewer.model_view.figure
    legend = list(figure.data[-1].marker.colorbar.ticktext)
    assert float(legend[0]) == pytest.approx(made.low_c, abs=0.05)
    assert float(legend[-1]) == pytest.approx(made.high_c, abs=0.05)
    assert "over the run" in figure.data[0].text[0] and "margin to operating" in " ".join(figure.data[0].text)
    marks = [a.text for a in figure.layout.scene.annotations]
    assert marks[0].startswith("Highest maximum") and marks[1].startswith("Lowest maximum")
    viewer.colour_combo.setCurrentText(thermal_map.MODES[1])
    viewer.redraw(now=True)
    assert list(viewer.model_view.figure.data[-1].marker.colorbar.ticktext) == legend  # the same scale
    battery = int(np.flatnonzero(made.element_node == made.names.index("battery"))[0])
    viewer.model_view.element_picked.emit(battery)
    assert viewer.pinned == ["battery"]
    texts = [a.text for a in viewer.model_view.figure.layout.scene.annotations]
    assert any(t.startswith("<b>battery</b>") and "°C" in t for t in texts)
    rows = viewer.readouts.table.model.rows
    assert [row.cells[0] for row in rows] == list(case.network.names)
    assert next(row for row in rows if row.cells[0] == "battery").marks[0][0] == "pin"
    viewer.toggle_pin("battery")
    assert viewer.pinned == [] and len(viewer.model_view.figure.layout.scene.annotations) == 2
    viewer.markers_check.setChecked(False)
    viewer.redraw(now=True)
    assert not viewer.model_view.figure.layout.scene.annotations
    viewer.auto_range_check.setChecked(False)
    viewer.palette_combo.setCurrentText("Rainbow")
    settings = scale_settings()
    assert settings.fixed_range == (-20.0, 60.0) and settings.palette == "Rainbow"
    viewer.auto_range_check.setChecked(True)
    viewer.palette_combo.setCurrentText("Plasma")
    assert settings.fixed_range is None and settings.palette == "Plasma"


@pytest.mark.requires_basilisk
def test_the_time_bar_plays_and_moves_with_the_time_cursor(qtbot, meshed):
    """Moving the time bar shows that time (At a time) and moves the shared
    time cursor; the cursor moves the bar; Play steps through the case and
    the readouts follow."""
    viewer, cursor, analysis = _viewer(qtbot, meshed)
    case = analysis.cases[0]
    viewer.time_slider.setValue(100)
    assert viewer.colour_combo.currentText() == "At a time"
    assert cursor.time_s == pytest.approx(case.time_s[100])
    cursor.set_time(float(case.time_s[300]) + 0.1)
    assert viewer.time_slider.value() == 300 and viewer.time_label.text().startswith("T+")
    viewer.redraw(now=True)
    assert viewer.time_label.text() == f"{viewer.readouts.sheet.value('Time')} · {case.time_s[300] / 3600.0:.2f} h"
    assert viewer.temperature_map().caption.startswith("Temperature [°C], case hot, t = ")
    viewer.toggle_play()
    assert viewer.is_playing() and viewer.play_button.text() == "Pause"
    qtbot.waitUntil(lambda: viewer.time_slider.value() > 300, timeout=5000)
    viewer.toggle_play()
    assert not viewer.is_playing() and viewer.play_button.text() == "Play"
    assert cursor.time_s == pytest.approx(case.time_s[viewer.time_slider.value()])


@pytest.mark.timing
@pytest.mark.requires_basilisk
def test_a_new_time_is_drawn_within_the_gui_threads_50_ms(qtbot, meshed):
    """A step of the time bar (the map at that time, the labels, the
    readouts, the figure) takes the GUI thread less than 50 ms."""
    viewer, _cursor, _analysis = _viewer(qtbot, meshed)
    viewer.toggle_pin("battery")
    steps = iter(range(1, 400, 7))

    def step():
        viewer.time_slider.blockSignals(True)
        viewer.time_slider.setValue(next(steps))
        viewer.time_slider.blockSignals(False)
        viewer.redraw(now=True)

    assert best_of(step) * 1000.0 < _GUI_THREAD_MS


# -- Results › 3D View on the same scale -------------------------------------------------------------------------

@pytest.mark.requires_basilisk
def test_the_3d_view_takes_the_viewers_bands_and_draws_each_element(meshed):
    """With the viewer's choice, the 3D View's colours are the viewer's
    bands over the case's whole range, and a meshed case sends its
    elements: triangles in the body frame, and per frame a sample whose
    bands are the scale's."""
    from spacemissionstudio.engine import scene3d
    from spacemissionstudio.gui import thermal_map
    from spacemissionstudio.gui.mission_view_widget import temperature_frames

    scenario, result, base_dir, analysis = meshed
    scene = scene3d.build_scene(scenario, result, base_dir=base_dir)
    case = analysis.cases[0]
    made = thermal_map.case_field(case, analysis.prepared)
    table = temperature_frames(scene, analysis, "hot", (8, "Rainbow", None))
    assert (table["low_c"], table["high_c"]) == pytest.approx((made.low_c, made.high_c))
    scale = thermal_map.case_scale(made.low_c, made.high_c, 8, None, "Rainbow")
    palette = scale.palette_rgb()
    assert table["scale"]["colours"] == scale.colours() and table["scale"]["legend"] == scale.legend()
    assert all(table["colours"][0][3 * k:3 * k + 3] in palette for k in range(len(table["nodes"])))
    field_ = table["field"]
    assert len(field_["triangle_element"]) * 9 == len(field_["p"]) == len(field_["n"])
    assert np.allclose(np.array(field_["p"]).reshape(-1, 3), made.drawing["vertices"] / 1000.0, atol=1e-8)
    assert len(field_["samples"]) == len(scene.times_s) and field_["columns"] == made.columns.shape[1]
    bands = np.frombuffer(base64.b64decode(field_["bands"]), dtype=np.uint8).reshape(-1, field_["columns"])
    frame = len(scene.times_s) // 2
    sample = thermal_map.index_at(case.time_s, scene.times_s[frame])
    np.testing.assert_array_equal(bands[field_["samples"][frame]], scale.band_values(made.columns[sample]))
    assert field_["palette"] == palette
    plain = temperature_frames(scene, analysis, "hot")  # without a choice: the gradient of T-42, as before
    assert "field" not in plain and "scale" not in plain


def _js(qtbot, view, script):
    out = []
    view.web_view.page().runJavaScript(script, 0, out.append)
    qtbot.waitUntil(lambda: bool(out), timeout=20000)
    return out[0]


@pytest.mark.requires_basilisk
def test_the_3d_view_draws_the_elements_follows_the_spacecraft_and_reads_out(qtbot, meshed):
    """Choosing a meshed case on the 3D View draws its elements instead of
    the model, from Follow (not Whole orbit, where the spacecraft is a
    dot), with the readouts at the frame shown; a new palette on the
    viewer colours it again; Model colours puts the model back."""
    from spacemissionstudio.gui.mission_view_widget import MODEL_COLOURS, MissionViewWidget
    from spacemissionstudio.gui.thermal_readouts import scale_settings
    from spacemissionstudio.gui.time_cursor import TimeCursor

    scenario, result, base_dir, analysis = meshed
    view = MissionViewWidget()
    qtbot.addWidget(view)
    cursor = TimeCursor()
    view.set_time_cursor(cursor)
    view.resize(1280, 720)
    view.show()
    view.set_run(scenario, result, base_dir)
    qtbot.waitUntil(lambda: view.scene is not None and view._page_ready, timeout=60000)
    qtbot.waitUntil(lambda: _js(qtbot, view, "MV.ready === true && MV.style !== null") is True, timeout=60000)
    assert view.view_combo.currentData()["mode"] == "orbit"
    view.set_thermal(analysis, result)
    settings = scale_settings()
    settings.set(12, "Plasma", None)
    assert view.show_temperatures("hot")
    assert view.view_combo.currentData() == {"mode": "follow", "craft": 0}

    def thermal():
        return json.loads(_js(qtbot, view, "JSON.stringify(MV.state())"))["thermalMesh"][0]

    qtbot.waitUntil(lambda: thermal() is not None, timeout=30000)
    first = thermal()
    assert first["modelShown"] is False and first["triangles"] == len(view._temperatures[0]["field"]["triangle_element"])
    assert not view.readouts_card.isHidden() and view.readouts.table.model.rows
    cursor.set_time(3000.0)
    qtbot.waitUntil(lambda: view.readouts.sheet.value("Time") == "T+00:50:00", timeout=5000)
    assert view.readouts.sheet.value("Sun") in ("sunlit", "eclipse")
    view.temperature_bar.readouts_button.setChecked(False)
    assert view.readouts_card.isHidden()
    view.temperature_bar.readouts_button.setChecked(True)
    colour = thermal()["colour"]
    settings.set(12, "Rainbow", None)
    qtbot.waitUntil(lambda: view._temperatures is not None
                    and view._temperatures[0]["scale"]["palette"] == "Rainbow", timeout=30000)
    qtbot.waitUntil(lambda: thermal() is not None and thermal()["colour"] != colour, timeout=20000)
    view.colour_combo.setCurrentText(MODEL_COLOURS)
    state = json.loads(_js(qtbot, view, "JSON.stringify(MV.state())"))
    assert state["thermalMesh"] == [None] and state["temperatures"] is None and view.readouts_card.isHidden()
    settings.set(12, "Plasma", None)  # the next test's default
