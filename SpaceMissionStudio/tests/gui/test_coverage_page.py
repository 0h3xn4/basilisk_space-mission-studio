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
"""Orbit › Coverage (gui.coverage_page), GMAT review GM-02: the empty
states, what the fields ask for, the map with its tooltip, and the CSV."""

import numpy as np
import pytest
from PySide6.QtWidgets import QFileDialog

from spacemissionstudio import api
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui import coverage_map, coverage_page

pytestmark = pytest.mark.requires_gui

GM, RADIUS_M = 3.986004418e14, 7.0e6


def _run(scenario, days: float = 0.5) -> ResultSet:
    """The scenario's spacecraft on circular orbits, inclined 50 deg, one after the other."""
    t, result = np.arange(0.0, days * 86400.0 + 1.0, 60.0), ResultSet("run")
    rate, tilt = np.sqrt(GM / RADIUS_M ** 3), np.radians(50.0)
    ahead, aside = np.array([1.0, 0.0, 0.0]), np.array([0.0, np.cos(tilt), np.sin(tilt)])
    for k, spacecraft in enumerate(scenario.spacecraft):
        u = rate * t + k
        r = RADIUS_M * (np.outer(np.cos(u), ahead) + np.outer(np.sin(u), aside))
        v = RADIUS_M * rate * (np.outer(np.cos(u), aside) - np.outer(np.sin(u), ahead))
        result.add(TimeSeries(f"{spacecraft.name}.position_N", t, ("x", "y", "z"), r, "m"))
        result.add(TimeSeries(f"{spacecraft.name}.velocity_N", t, ("x", "y", "z"), v, "m/s"))
    return result


@pytest.fixture
def page(qtbot):
    page = coverage_page.CoveragePage()
    qtbot.addWidget(page)
    page.resize(1200, 800)
    return page


def _looked(qtbot, page):
    page.look_now()
    page.wait()
    qtbot.waitUntil(lambda: page.found is not None or "No coverage" in page.empty.text(), timeout=20000)


def test_the_run_shown_gives_the_map_the_table_and_the_csv(qtbot, page, tmp_path, monkeypatch):
    """Without a run the page offers Run; with one it shows how often the
    places are seen, by place, by latitude and as a whole."""
    page.show()
    assert "No run yet" in page.empty.text() and not page.save_button.isEnabled()
    with qtbot.waitSignal(page.run_requested):
        page.empty.button.click()
    scenario = api.load(api.template("04_walker_constellation"))
    page.set_run(scenario, _run(scenario), "Run 1")
    assert page.spacecraft_combo.currentText() == coverage_page.ALL_SPACECRAFT
    page.cell_combo.setCurrentIndex(page.cell_combo.count() - 1)
    _looked(qtbot, page)
    assert len(page.found.spacecraft) == len(scenario.spacecraft) and page.caption.text().startswith("Run 1, 0.50 days")
    assert page.table.row_count() == 18 and page.sheet.value("Seen at least once").startswith("8")
    assert "clouds, terrain" in page.notes.text()
    rect = page.map.map_rect()
    text = page.map.text_at(rect.center().x() + 1.0, rect.center().y() - 1.0)
    assert "° N" in text and "Longest gap" in text
    assert "Not seen" in page.map.text_at(rect.center().x(), rect.top() + 1.0)
    assert page.map.text_at(rect.left() - 5.0, rect.top()) == ""
    assert page.map.overlay_image() is not None and len(page.map.edge_texts()) >= 3
    page.show_combo.setCurrentIndex(page.show_combo.findData("accesses"))
    assert page.map.unit == "1/d"
    target = tmp_path / "coverage.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
    page.save_button.click()
    assert len(target.read_text(encoding="utf-8").splitlines()) == 1 + len(page.found.accesses)


def test_the_fields_say_what_sees_a_place(qtbot, page):
    """The cone, the number at once, the daylight, one spacecraft and an
    item of the model reach the look; what a choice does not use is off."""
    page.show()
    scenario = api.load(api.template("04_walker_constellation"))
    page.set_run(scenario, _run(scenario))
    assert not page.cone_field.isVisibleTo(page) and not page.sun_field.isEnabled()
    page.by_combo.setCurrentIndex(page.by_combo.findData(coverage_page.CONE))
    page.cone_field.setValue(40.0)
    page.least_spin.setValue(2)
    page.daylight_box.setChecked(True)
    look = page.look()
    assert (look.cone_deg, look.at_least, look.sun_elevation_deg, look.spacecraft) == (40.0, 2, 10.0, ())
    page.spacecraft_combo.setCurrentIndex(1)
    assert page.look().spacecraft == (scenario.spacecraft[0].name,) and page.look().at_least == 1
    assert not page.least_spin.isEnabled() and "Only one" in page.least_spin.toolTip()
    camera = api.load(api.template("43_3d_model_cylinders_spheres_and_mesh"))
    page.set_run(camera, _run(camera))
    page.by_combo.setCurrentIndex(2)
    assert page.look().item == "camera aperture" and page.look().cone_deg is None
    _looked(qtbot, page)
    assert "no attitude" in page.empty.text()


def test_a_payload_of_the_scenario_is_a_field_of_view(qtbot, page):
    """Each payload that covers the ground is in the list and keeps its place
    when the run shown changes; its own limits are in the notes."""
    page.show()
    scenario = api.load(api.template("55_earth_observation_payloads"))
    page.set_run(scenario, _run(scenario))
    names = [page.by_combo.itemText(k) for k in range(page.by_combo.count())]
    assert "camera (payload)" in names and "ships (payload)" in names and "altimeter (payload)" not in names
    page.by_combo.setCurrentIndex(names.index("camera (payload)"))
    assert page.look().payload == "camera" and not page.look().item and page.look().cone_deg is None
    assert not page.cone_field.isVisibleTo(page)
    page.cell_combo.setCurrentIndex(page.cell_combo.count() - 1)
    _looked(qtbot, page)
    assert page.found.look.payload == "camera" and "camera needs the Sun" in page.notes.text()
    page.set_run(scenario, _run(scenario), "Run 2")
    assert page.look().payload == "camera"


@pytest.mark.parametrize("values, edges", [
    ([1.2, 7.9], [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]), ([0.0, 0.0], [0.0, 1e-6]),
    ([3.0, np.nan, 41.0], [0.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 45.0]), ([np.nan], [])])
def test_the_bands_lie_between_round_numbers(values, edges):
    """At most eight bands hold every value; without a value there is none."""
    found = coverage_map.band_edges(np.array(values))
    assert len(found) <= coverage_map.MAX_BANDS + 1
    if len(edges) <= coverage_map.MAX_BANDS + 1:
        assert found == edges
    finite = [value for value in values if np.isfinite(value)]
    assert not finite or found[0] <= min(finite) and max(finite) <= found[-1]
