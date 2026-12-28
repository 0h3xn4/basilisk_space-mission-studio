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
"""The banded temperature map on Run › Thermal › 3D model (decision
TM-08): each thermal element painted the flat colour of its band, a
banded legend (with < and > bands when the range is fixed), the element
edges and a caption, for meshed and lumped models; built within the GUI
thread's 50 ms."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from timing import best_of  # noqa: E402

pytestmark = pytest.mark.requires_gui

_SIMPLE = Path(__file__).resolve().parents[1] / "data" / "simple_satellites" / "33_microsat_thermal.json"
_GUI_THREAD_MS = 50.0  # [ms] CLAUDE.md "Never freeze"


def _square_map(values):
    """A map of len(values) unit squares in a row (two triangles each)."""
    from spacemissionstudio.gui.thermal_map import TemperatureMap

    vertices, owner, x = [], [], []
    for k in range(len(values)):
        a, b, c, d = (k, 0, 0), (k + 1, 0, 0), (k + 1, 1, 0), (k, 1, 0)
        vertices += [a, b, c, a, c, d]
        owner += [k, k]
        x += [k, k + 1, k + 1, k, k, None]
    return TemperatureMap(np.array(vertices, float), np.array(owner), x, [0.0] * len(x), [0.0] * len(x),
                          [f"plate #{k + 1}" for k in range(len(values))], np.array(values, float),
                          "Temperature [°C], case hot, hottest over the run, orbit-periodic", True)


def test_a_blanket_does_not_hide_the_temperatures_under_it():
    """Decision SM-9: the map and Results › 3D View leave out the parts that
    only cover an outer face. Before, the blankets and the cells of a
    detailed satellite covered nearly all of it in grey."""
    from types import SimpleNamespace

    from spacemissionstudio.gui import thermal_map
    from spacemissionstudio.gui.mission_view_widget import temperature_frames
    from spacemissionstudio.model3d import model as model3d
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.thermal import generate, mesh

    templates = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
    sc = load_scenario(templates / "28_octagonal_bus_3d_model.json").spacecraft[0]
    sc.thermal = generate.generate(sc).thermal
    derived = model3d.derive(sc.model)
    cut = mesh.build(sc.model, {}, derived=derived)
    outside = {part.name for part in sc.model.parts if part.in_surface_model}
    assert any("blanket" in name for name in cut.covers) and not cut.covers & outside

    names = [node.name for node in sc.thermal.nodes]
    warm = np.tile(np.linspace(-20.0, 40.0, len(names)), (2, 1))  # [degC] at two times
    case = SimpleNamespace(elements=None, network=SimpleNamespace(names=names), time_s=np.array([0.0, 60.0]),
                           solution=SimpleNamespace(temperature_c=warm, start="steady"), name="hot",
                           temperature_c=lambda name: warm[:, names.index(name)])
    prepared = SimpleNamespace(spacecraft=sc, geometry=SimpleNamespace(derived=derived))
    made = thermal_map.case_field(case, prepared)
    drawn = {cut.elements[k].part for k in made.drawing["triangle_element"]}
    assert not drawn & cut.covers and outside <= drawn
    in_no_node = {e.part for e, column in zip(cut.elements, made.element_column, strict=True) if column < 0}
    assert not in_no_node & outside  # so no outer face is grey

    craft = SimpleNamespace(name=sc.name, part_names=[], part_of_triangle=None, triangles=[])
    analysis = SimpleNamespace(spacecraft=sc.name, prepared=prepared, case=lambda name: case)
    table = temperature_frames(SimpleNamespace(crafts=[craft], times_s=[0.0, 60.0]), analysis, "hot",
                               (8, "Plasma", None))
    assert len(table["field"]["p"]) == 9 * len(made.drawing["triangle_element"])


def test_bands_cover_the_range_and_out_of_range_values_get_their_own():
    """Equal bands span the range, and values below or above it fall in the
    '<' and '>' bands with labels of their own."""
    from spacemissionstudio.gui.thermal_map import band_edges, band_of, legend_labels

    edges = band_edges(0.0, 10.0, 5)
    assert list(edges) == [0.0, 2.0, 4.0, 6.0, 8.0, 10.0]
    assert list(band_of(np.array([0.0, 1.9, 2.0, 9.99, 10.0, -0.1, 10.1, np.nan]), edges)) == \
        [0, 0, 1, 4, 4, -1, 5, -2]
    assert legend_labels(edges, False) == ["0.0", "2.0", "4.0", "6.0", "8.0", "10.0"]  # a digit finer than a band
    assert legend_labels(edges, True)[0] == "< 0.0" and legend_labels(edges, True)[-1] == "> 10.0"
    assert np.ptp(band_edges(5.0, 5.0, 4)) == pytest.approx(0.1)  # one value: a tenth of a kelvin wide


def test_each_element_is_painted_its_bands_flat_colour():
    """Auto range: the coldest element in the first band's colour, the
    hottest in the last; a fixed range paints the elements outside it in
    the palette's < and > colours, and the legend says so."""
    from spacemissionstudio.gui.model_view_widget import plotly_figure
    from spacemissionstudio.gui.thermal_map import map_spec
    from spacemissionstudio.gui.theme.palettes import CONTOUR_OUT_OF_RANGE, NO_TEMPERATURE_COLOUR, \
        contour_band_colours

    data = _square_map([10.0, 15.0, 20.0, np.nan])
    figure = plotly_figure(map_spec(data, bands=4))
    mesh, edges, legend = figure.data
    bands = contour_band_colours(4, "Plasma")
    assert list(mesh.facecolor) == [bands[0]] * 2 + [bands[2]] * 2 + [bands[3]] * 2 + [NO_TEMPERATURE_COLOUR] * 2
    assert mesh.text[0] == "plate #1: 10.00 °C" and mesh.text[-1] == "plate #4: no node"
    assert edges.mode == "lines" and list(legend.marker.colorbar.ticktext) == ["10.0", "12.5", "15.0", "17.5", "20.0"]
    assert figure.layout.annotations[0].text.startswith("Temperature [°C], case hot")

    fixed = plotly_figure(map_spec(data, bands=4, fixed_range=(12.0, 18.0), palette="Rainbow", edges=False))
    below, above = CONTOUR_OUT_OF_RANGE["Rainbow"]
    assert fixed.data[0].facecolor[0] == below and fixed.data[0].facecolor[4] == above
    assert len(fixed.data) == 2  # no edges
    ticks = list(fixed.data[1].marker.colorbar.ticktext)
    assert ticks[0] == "< 12.0" and ticks[-1] == "> 18.0" and len(ticks) == 4 + 1 + 2


@pytest.fixture(scope="module")
def meshed():
    """Template 33 with its simple satellite, every node meshed into 0.1 m elements, run for
    0.07 days and its hot case solved without heater sizing."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio import api
    from spacemissionstudio.schema.thermal import ThermalMeshConfig

    path = _SIMPLE
    scenario = api.load(path)
    scenario.sim_settings.duration_days = 0.07
    for node in scenario.spacecraft[0].thermal.nodes:
        node.mesh = ThermalMeshConfig(element_size_m=0.1)
    result = api.run(scenario)
    return scenario, result, path.parent, api.thermal(scenario, result, cases=["hot"], base_dir=path.parent,
                                                      size_heaters=False)


@pytest.mark.requires_basilisk
def test_the_3d_tab_shows_each_element_in_its_band(qtbot, meshed, tmp_path):
    """The meshed case's map has one colour per element, follows the
    colour mode, the bands, the fixed range and the palette, and saves as
    a PNG (its 50 ms budget: the next test)."""
    from spacemissionstudio.gui.thermal_widget import ThermalWidget

    scenario, result, base_dir, analysis = meshed
    widget = ThermalWidget()
    qtbot.addWidget(widget)
    widget.set_run(scenario, result, base_dir)
    widget.resize(1280, 720)
    widget.show()
    qtbot.waitExposed(widget)
    widget.show_analysis(analysis)
    widget.tabs.setCurrentWidget(widget.model_page)
    assert widget.model_view is not None
    case = analysis.cases[0]
    data = widget.temperature_map()
    assert data.meshed and len(data.labels) == len(case.elements.mesh.elements) > 100
    hottest = case.elements.temperature_c.max(axis=0)
    assert data.range_c() == pytest.approx((hottest.min(), hottest.max()), abs=1e-3)
    mesh = widget.model_view.figure.data[0]
    assert len(mesh.facecolor) == len(data.triangle_element) and len(set(mesh.facecolor)) > 2
    widget.bands_combo.setCurrentText("6")
    assert len(widget.model_view.figure.data[-1].marker.colorbar.ticktext) == 7
    assert widget.range_low.isHidden()
    widget.auto_range_check.setChecked(False)
    assert not widget.range_low.isHidden() and widget.map_options()["fixed_range"] == (-20.0, 60.0)
    assert widget.model_view.figure.data[-1].marker.colorbar.ticktext[0] == "< -20.0"
    widget.palette_combo.setCurrentText("Rainbow")
    widget.edges_check.setChecked(False)
    assert [t.name for t in widget.model_view.figure.data] == ["temperature", "legend"]
    widget.colour_combo.setCurrentText("At a time")
    widget.time_slider.setValue(2)
    assert widget.temperature_map().caption.startswith("Temperature [°C], case hot, t = ")
    png = widget.save_map(tmp_path / "map.png")
    assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and (tmp_path / "map.png.provenance.json").exists()


@pytest.mark.timing
@pytest.mark.requires_basilisk
def test_the_meshed_map_is_made_within_the_gui_threads_50_ms(meshed):
    """The meshed case's map and its figure are made within the GUI
    thread's 50 ms (a timing test: CI runs it alone, audit CQ-07)."""
    from spacemissionstudio.gui import thermal_map
    from spacemissionstudio.gui.model_view_widget import prepared

    _scenario, _result, _base_dir, analysis = meshed
    case = analysis.cases[0]

    def draw():
        made = thermal_map.temperature_map(case, analysis.prepared, thermal_map.MODES[0])
        prepared(thermal_map.map_spec(made))

    assert best_of(draw) * 1000.0 < _GUI_THREAD_MS


@pytest.mark.requires_basilisk
def test_a_lumped_case_is_drawn_face_by_face_in_its_nodes_colours(meshed):
    """A lumped model gets the same view: each face of a part one element
    in its node's temperature."""
    from spacemissionstudio.gui import thermal_map
    from spacemissionstudio.thermal import analysis as analysis_module

    scenario, result, base_dir, _ = meshed
    lumped = scenario.spacecraft[0].thermal
    for node in lumped.nodes:
        node.mesh = None
    try:
        solved = analysis_module.analyse(scenario, result, scenario.spacecraft[0].name, base_dir, ["hot"],
                                         size_heaters=False)
    finally:
        for node in lumped.nodes:
            from spacemissionstudio.schema.thermal import ThermalMeshConfig

            node.mesh = ThermalMeshConfig(element_size_m=0.1)
    case = solved.cases[0]
    data = thermal_map.temperature_map(case, solved.prepared)
    assert not data.meshed and case.elements is None
    bus = [k for k, label in enumerate(data.labels) if label.startswith("bus (bus,")]
    assert len(bus) == 6 and np.allclose(data.values_c[bus], case.temperature_c("bus").max())
