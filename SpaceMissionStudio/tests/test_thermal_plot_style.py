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
"""The thermal plots' two looks (decisions T-31 and T-40) and the 3D
scene's part per triangle (T-42): the exported SVG text stays the 2.11.0
picture byte for byte; a ``style`` and a size give the screen copy, in
the theme's colours and fonts at the view's size; each triangle of a
spacecraft's mesh names its 3D model part."""

import hashlib
import math
import xml.etree.ElementTree as ET
from types import SimpleNamespace as NS

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.engine import scene3d
from spacemissionstudio.thermal import plots

_SVG = "{http://www.w3.org/2000/svg}"
_PERIOD_S = 5800.0  # [s] an invented orbit period


def _case():
    """An invented case: three nodes over three orbits, 2,400 samples (so
    the lines are decimated), the battery with operating and survival
    ranges, and four heat flows."""
    t = np.linspace(0.0, 3 * _PERIOD_S, 2400)
    names = ["bus", "battery", "radiator"]
    temperatures = np.column_stack([10 + 15 * np.sin(2 * np.pi * t / _PERIOD_S + k) + 5 * k for k in range(3)])
    flows = {n: {"solar": 40 * np.clip(np.sin(2 * np.pi * t / _PERIOD_S), 0, None), "emitted": -30 + 0 * t,
                 "albedo": 0 * t, "conduction": 5 * np.cos(2 * np.pi * t / _PERIOD_S)} for n in names}
    summary = [NS(name="battery", operating_c=[0.0, 30.0], survival_c=[-10.0, 40.0]),
               NS(name="bus", operating_c=None, survival_c=None), NS(name="radiator", operating_c=None, survival_c=None)]
    return NS(name="nominal", time_s=t, network=NS(names=names), summary=summary, flows=flows,
              temperature_c=lambda n: temperatures[:, names.index(n)])


_STYLE = {"background": "#111418", "text": "#E6E8EB", "muted": "#A1A7B0", "grid": "#2A2F36", "frame": "#4A515B",
          "font": "Inter", "mono": "JetBrains Mono", "size": 12, "title_size": 15, "title_weight": 600,
          "colours": ["#CA4ED3", "#B36C0D", "#8B63B6"], "operating": "#00A45D", "survival": "#E5A50A"}


def test_the_exported_plots_are_the_2_11_pictures_byte_for_byte():
    """SHA-256 of the default SVG text (900 x 420, white, DejaVu Sans, the
    Okabe-Ito colours), taken from 2.11.0's code before the style
    argument existed: all nodes, one node with its bands, its heat flows."""
    case = _case()
    texts = (plots.temperature_svg(case), plots.temperature_svg(case, ["battery"], "battery"),
             plots.heat_flow_svg(case, "battery"))
    assert [hashlib.sha256(t.encode()).hexdigest() for t in texts] == [
        "f41e54a24123177086e1c496b875f52831bd137bc9f1ffdd7b7726acad6f99f1",
        "03aa226a086da462f14ab8cfa79652bb4d0032bebddf3bc0bbe08bbe71259907",
        "751b881e2c926ed2846fa3bb1878fb4c2c1fbcbc13b55189d83137dc619e8b07"]


def test_a_style_and_a_size_make_the_screen_copy():
    """At the size asked (no fixed 900 x 420), on the style's background,
    in its fonts and colours; the same lines, bands and legend as the
    file; no colour of the file's own left."""
    case = _case()
    text = plots.temperature_svg(case, ["battery"], "battery", 1312, 512, style=_STYLE)
    root = ET.fromstring(text)
    assert (root.get("width"), root.get("height"), root.get("viewBox")) == ("1312", "512", "0 0 1312 512")
    assert root.get("font-family") == "Inter" and root.get("fill") == "#E6E8EB"
    assert root.find(f"{_SVG}rect").get("fill") == "#111418"
    numbers = [e for e in root.iter(f"{_SVG}text") if e.get("font-family") == "JetBrains Mono"]
    assert numbers and all(e.get("fill") == "#A1A7B0" for e in numbers)  # the tick labels
    title = root.find(f"{_SVG}text")
    assert (title.get("font-size"), title.get("font-weight")) == ("15", "600")
    assert "battery operating" in text and "battery survival" in text
    assert "#00A45D" in text and "#E5A50A" in text and "#CA4ED3" in text
    for colour in ("#ffffff", "#e3e3e3", "#555555", "#0072B2", "#009E73", "#D55E00", "DejaVu"):
        assert colour not in text
    default = ET.fromstring(plots.temperature_svg(case, ["battery"], "battery"))
    assert len(root.findall(f"{_SVG}polyline")) == len(default.findall(f"{_SVG}polyline"))
    flows = ET.fromstring(plots.heat_flow_svg(case, "battery", 700, 300, style=_STYLE))
    assert flows.get("viewBox") == "0 0 700 300"
    assert [p.get("stroke") for p in flows.findall(f"{_SVG}polyline")] == ["#CA4ED3", "#B36C0D", "#8B63B6"]


def test_more_series_than_colours_are_dashed_not_cycled():
    """Past the style's colours a series is dashed, so two lines never
    look the same."""
    case = _case()
    style = dict(_STYLE, colours=["#CA4ED3", "#B36C0D"])
    root = ET.fromstring(plots.temperature_svg(case, style=style))
    dashes = [p.get("stroke-dasharray") for p in root.findall(f"{_SVG}polyline")]
    assert dashes == [None, None, "6 3"]


def test_each_triangle_of_the_scene_names_its_part():
    """Template 33's microsatellite: the scene's mesh keeps, per triangle,
    which visible part of the 3D model it belongs to, in the mesh's order;
    the four values of spacecraft_mesh are unchanged."""
    path = api.template("33_microsat_thermal")
    sc = api.load(path).spacecraft[0]
    vertices, triangles, colours, notes, names, owner = scene3d.spacecraft_mesh_parts(sc, path.parent)
    assert [a.tolist() if hasattr(a, "tolist") else a for a in scene3d.spacecraft_mesh(sc, path.parent)] == \
        [vertices.tolist(), triangles.tolist(), colours, notes]
    assert len(owner) == len(triangles) and owner.min() == 0 and owner.max() == len(names) - 1
    assert set(names) == {p.name for p in sc.model.parts if p.visible}
    assert np.all(np.diff(owner) >= 0)  # the parts' triangles in turn
    start = 0
    for index, part in enumerate(names):
        count = int(np.sum(owner == index))
        assert len(set(colours[start:start + count])) == 1  # one part, one colour
        start += count


def test_a_spacecraft_without_a_model_has_no_parts():
    sc = api.load(api.template("01_two_body_circular_orbit")).spacecraft[0]
    sc.model = None  # template 01's stock model taken off: drawn as the 1 m cube
    *_mesh, names, owner = scene3d.spacecraft_mesh_parts(sc)
    assert names == [] and owner.tolist() == [-1] * 12


def test_the_temperature_scale_is_plotly_s_plasma():
    """theme.palettes' scale is the one the Thermal page's 3D model takes
    by name, so the two views agree colour for colour."""
    pytest.importorskip("PySide6")
    from plotly.colors import sample_colorscale

    from spacemissionstudio.gui.theme.palettes import temperature_rgb

    for fraction in np.linspace(0.0, 1.0, 41):
        expected = [float(v) for v in sample_colorscale("Plasma", [fraction])[0][4:-1].split(",")]
        np.testing.assert_allclose(temperature_rgb(fraction), expected, atol=0.51)
    assert temperature_rgb(np.array([[-1.0, 2.0]])).shape == (1, 2, 3)  # clipped, any shape


# -- TH-10: the screen copy's frame and reading options -----------------------------------------------------

def _lit_case():
    """:func:`_case` with its sunlight (an eclipse in the second half of
    each orbit) and its orbit period, as ``analysis.solve_case`` gives them."""
    case = _case()
    case.sunlight = (case.time_s, (np.sin(2 * np.pi * case.time_s / _PERIOD_S) > -0.3).astype(float))
    case.period_s = _PERIOD_S
    return case


def test_the_frame_says_where_the_plot_area_legend_and_data_are():
    """The figure's SVG is the screen copy's text; its frame maps the
    data to the plot area's pixels and keeps every line at full
    resolution (2,400 samples, though the SVG draws at most 1,500)."""
    case = _lit_case()
    figure = plots.temperature_figure(case, width=1000, height=500, style=_STYLE)
    assert figure.svg == plots.temperature_svg(case, width=1000, height=500, style=_STYLE)
    frame = figure.frame
    assert [s.name for s in frame.series] == ["bus", "battery", "radiator"]
    assert all(len(s.x) == 2400 for s in frame.series) and frame.unit == "°C"
    assert frame.seconds_per_x == 3600.0 and frame.x_range == (0.0, 3 * _PERIOD_S / 3600.0)
    x, y = frame.to_px(frame.x_range[0], frame.y_range[1])
    assert (x, y) == (frame.left, frame.top)
    assert frame.to_x(frame.left + frame.width) == pytest.approx(frame.x_range[1])
    assert set(frame.legend) == {"bus", "battery", "radiator"}


def test_a_hidden_line_keeps_a_faint_legend_entry_and_the_axis_fits_the_rest():
    """A node hidden from its legend entry has no line; its entry stays,
    faint, so a click shows it again; the y axis fits the lines shown."""
    case = _lit_case()
    every = plots.temperature_figure(case, style=_STYLE)
    figure = plots.temperature_figure(case, hidden={"radiator"}, style=_STYLE)
    root = ET.fromstring(figure.svg)
    assert len(root.findall(f"{_SVG}polyline")) == 2
    faint = [e for e in root.iter(f"{_SVG}text") if e.get("opacity")]
    assert [e.text for e in faint] == ["radiator"]
    assert [s.name for s in figure.frame.series] == ["bus", "battery"] and figure.frame.hidden == {"radiator"}
    assert figure.frame.y_range[1] < every.frame.y_range[1]  # the radiator ran 10 K above the bus
    flows = plots.heat_flow_figure(case, "battery", hidden={"solar"}, style=_STYLE)
    assert [s.name for s in flows.frame.series] == ["emitted", "conduction"] and "solar" in flows.frame.legend


def test_a_zoom_draws_only_its_time_span_clipped_to_the_plot():
    """``x_range`` sets the axis to that span; the lines keep only its
    samples (and one each side), clipped at the plot's edge."""
    case = _lit_case()
    figure = plots.temperature_figure(case, x_range=(1.0, 2.0), style=_STYLE)
    assert figure.frame.x_range == (1.0, 2.0)
    root = ET.fromstring(figure.svg)
    assert root.find(f"{_SVG}clipPath") is not None
    lines = root.findall(f"{_SVG}polyline")
    assert lines and all(p.get("clip-path") == "url(#plot-area)" for p in lines)
    inside = np.count_nonzero((case.time_s / 3600.0 >= 1.0) & (case.time_s / 3600.0 <= 2.0))
    assert len(lines[0].get("points").split()) <= inside + 2


def test_eclipses_are_shaded_and_named_and_the_axis_can_count_orbits():
    """The case's eclipses (eclipse factor below 0.5) are full-height bands
    named "Eclipse" in the legend, one per orbit here; the orbit axis is
    time over the period. Without sunlight there is no band and no entry,
    and without a period the axis stays in hours."""
    case = _lit_case()
    spans = plots.eclipses(case)
    assert len(spans) == 3 and all(0.3 * _PERIOD_S < b - a < 0.45 * _PERIOD_S for a, b in spans)
    figure = plots.temperature_figure(case, style=_STYLE, show_eclipses=True, time_unit="orbit")
    assert "Eclipse" in figure.frame.legend and figure.frame.x_title == plots.ORBIT_AXIS
    assert figure.frame.x_range == pytest.approx((0.0, 3.0)) and figure.frame.seconds_per_x == _PERIOD_S
    bands = [r for r in ET.fromstring(figure.svg).iter(f"{_SVG}rect") if r.get("fill-opacity") == "0.16"]
    assert len(bands) == 3
    plain = _case()
    assert plots.eclipses(plain) == [] and math.isinf(plots.period_s(plain))
    figure = plots.temperature_figure(plain, style=_STYLE, show_eclipses=True, time_unit="orbit")
    assert "Eclipse" not in figure.frame.legend and figure.frame.seconds_per_x == 3600.0


def test_the_exported_files_ignore_the_case_s_sunlight():
    """A case that carries its sunlight still exports 2.11.0's picture
    byte for byte: eclipses are a screen option only."""
    lit, plain = _lit_case(), _case()
    assert plots.temperature_svg(lit) == plots.temperature_svg(plain)
    assert plots.heat_flow_svg(lit, "battery") == plots.heat_flow_svg(plain, "battery")
