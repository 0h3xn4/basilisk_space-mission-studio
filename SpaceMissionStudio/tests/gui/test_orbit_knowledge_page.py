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
"""Orbit › Orbit knowledge (gui.orbit_knowledge_page), GMAT review GM-05:
the empty states, the fields, the chart and the file."""

import numpy as np
import pytest
from PySide6.QtWidgets import QFileDialog

from spacemissionstudio import api
from spacemissionstudio.analyses import orbit_knowledge as ok
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui import orbit_knowledge_page

pytestmark = pytest.mark.requires_gui

GM, RADIUS_M = 3.986004418e14, 7.0e6


def _scenario():
    return api.load(api.template("22_starter_first_leo_satellite"))


def _run(name: str, days: float) -> ResultSet:
    """A circular two-body orbit, inclined 60 deg."""
    t = np.arange(0.0, days * 86400.0 + 1.0, 60.0)
    rate, tilt = np.sqrt(GM / RADIUS_M ** 3), np.radians(60.0)
    along = np.array([0.0, np.cos(tilt), np.sin(tilt)])
    r = RADIUS_M * (np.outer(np.cos(rate * t), [1.0, 0.0, 0.0]) + np.outer(np.sin(rate * t), along))
    v = RADIUS_M * rate * (np.outer(-np.sin(rate * t), [1.0, 0.0, 0.0]) + np.outer(np.cos(rate * t), along))
    result = ResultSet("run")
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"), r, "m"))
    result.add(TimeSeries(f"{name}.velocity_N", t, ("x", "y", "z"), v, "m/s"))
    return result


@pytest.fixture
def page(qtbot):
    page = orbit_knowledge_page.OrbitKnowledgePage()
    qtbot.addWidget(page)
    page.resize(1100, 800)
    return page


def _worked(qtbot, page):
    page.work_now()
    page.wait()
    qtbot.waitUntil(lambda: page.found is not None or "Nothing to show" in page.empty.text(), timeout=20000)


def test_the_run_shown_gives_a_chart_a_table_and_a_file(qtbot, page, tmp_path, monkeypatch):
    """Without a run the page offers Run. With one it shows how well the
    orbit is known, with its limits, and Save writes the steps."""
    page.show()
    assert "No run yet" in page.empty.text() and page.stack.currentIndex() == 0
    with qtbot.waitSignal(page.run_requested):
        page.empty.button.click()
    scenario = _scenario()
    page.set_run(scenario, _run(scenario.spacecraft[0].name, 0.5), "Run 1")
    page.until_box.setChecked(True)
    page.until_field.setValue(0.25)
    _worked(qtbot, page)
    assert page.stack.currentIndex() == 1 and page.found.until_s == pytest.approx(21600.0)
    assert [name for name, _values in page.chart.lines] == list(ok.AXES)
    low, high = page.chart.range
    top = ok.SIGMAS * page.found.position_m.max()
    assert 10.0 ** (high - 1) < top <= 10.0 ** high and high - low <= orbit_knowledge_page.MAX_DECADES
    assert page.chart.cursor_s == page.found.until_s
    assert page.table.row_count() == len(page.found.spans) and "is known within" in page.summary.text()
    assert "not an orbit determination" in page.notes.text()
    page.chart.grab()
    target = tmp_path / "known.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
    page.save_button.click()
    assert target.read_text(encoding="utf-8") == ok.csv_text(page.found)


def test_the_fields_are_the_tracking_and_the_model(qtbot, page):
    """The fields start with the values of the analysis, in the units they
    show; a field that does not count is off."""
    scenario = _scenario()
    page.set_run(scenario, _run(scenario.spacecraft[0].name, 0.1))
    start = ok.Tracking(stations=(scenario.ground_stations[0].name,))
    assert page.tracking() == start and page.model() == pytest.approx(ok.Model())
    page.gnss_box.setChecked(True)
    page.angle_box.setChecked(True)
    page.range_box.setChecked(False)
    assert not page.range_field.isEnabled() and not page.bias_field.isEnabled() and page.angle_field.isEnabled()
    tracking = page.tracking()
    assert tracking.range_m is None and tracking.gnss_m == 10.0 and tracking.angle_deg == 0.05
    page.show()
    _worked(qtbot, page)
    assert [source.name for source in page.found.sources] == [start.stations[0], "GNSS"]


def test_a_choice_without_an_answer_says_why(qtbot, page):
    """Without a station and a receiver nothing measures the orbit: the
    page says so, and a receiver brings the answer."""
    page.show()
    scenario = _scenario()
    scenario.ground_stations = []
    page.set_run(scenario, _run(scenario.spacecraft[0].name, 0.1))
    _worked(qtbot, page)
    assert page.found is None and "Nothing measures the orbit" in page.empty.text()
    assert not page.range_box.isEnabled() and not page.range_field.isEnabled()
    page.gnss_box.setChecked(True)
    _worked(qtbot, page)
    assert page.found is not None and page.stack.currentIndex() == 1
