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
"""Comms › Sun outages (gui.sun_outage_page), GMAT review GM-07: the two
questions, the empty states, the Timeline's events and the CSV."""

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.analyses import sun_outage
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui import sun_outage_page
from spacemissionstudio.operations import geometry

pytestmark = pytest.mark.requires_gui


def _scenario():
    """Template 19 with one station in Berlin, on a day of the season."""
    scenario = api.load(api.template("19_sun_pointing_comms_link"))
    station = scenario.ground_stations[0]
    station.name, station.latitude_deg, station.longitude_deg, station.altitude_m = "berlin", 52.5, 13.4, 0.0
    station.rx_antenna_gain_dbi, station.system_noise_temp_k = 60.0, 150.0
    scenario.ground_stations = [station]
    scenario.epoch_utc = "2027-03-01T00:00:00Z"
    return scenario


def _run(scenario) -> ResultSet:
    """The scenario's spacecraft held over 19.2 deg E for a day."""
    longitude, name = np.radians(19.2), scenario.spacecraft[0].name
    fixed = sun_outage.GEO_RADIUS_M * np.array([np.cos(longitude), np.sin(longitude), 0.0])
    times = np.arange(0.0, 86401.0, 300.0)

    def place(t):
        return np.einsum("nji,j->ni", geometry.earth_dcm(scenario.epoch_utc, t), fixed)

    result = ResultSet(scenario.name)
    result.add(TimeSeries(f"{name}.position_N", times, ("x", "y", "z"), place(times), "m"))
    result.add(TimeSeries(f"{name}.velocity_N", times, ("x", "y", "z"), place(times + 0.5) - place(times - 0.5),
                          "m/s"))
    return result


@pytest.fixture
def page(qtbot):
    page = sun_outage_page.SunOutagePage()
    qtbot.addWidget(page)
    page.resize(1100, 700)
    return page


def _done(qtbot, page):
    page.search_now()
    page.wait()
    qtbot.waitUntil(lambda: page.found is not None or "cannot" in page.empty.text(), timeout=20000)


def test_the_run_shown_gives_its_outages_to_the_timeline(qtbot, page):
    """Without a run the page offers Run; with one it lists the outage and
    sends it as an event. The next run takes the event back."""
    sent = []
    page.events_changed.connect(sent.append)
    page.show()
    assert "No run yet" in page.empty.text() and not page.save_button.isEnabled()
    scenario = _scenario()
    page.set_run(scenario, _run(scenario), "Run 1")
    _done(qtbot, page)
    assert page.table.row_count() == 1 and page.table.cell(0, 0) == "berlin"
    assert [event.kind for event in sent[-1]] == ["Sun outage"]
    assert "1 outage" in page.summary.text() and "beam" in page.notes.text()
    assert "quiet Sun" in page.notes.text()
    page.set_run(None, None)
    assert sent[-1] == []


def test_a_geostationary_satellite_is_looked_at_ahead(qtbot, page):
    """The longitude, the first day (the scenario's epoch until it is typed)
    and the days; nothing goes to the Timeline."""
    sent = []
    page.events_changed.connect(sent.append)
    page.set_scenario(_scenario())
    page.question_combo.setCurrentIndex(1)
    assert page.start_edit.text() == "2027-03-01T00:00:00Z" and not page.longitude_field.parent().isHidden()
    page.longitude_field.setValue(19.2)
    page.days_spin.setValue(3)
    page.show()
    _done(qtbot, page)
    assert page.table.row_count() == 2 and page.table.cell(0, 2) == "2027-03-01 10:51:28" and sent == []
    page.rule_combo.setCurrentIndex(1)
    assert page.loss_field.isHidden() and not page.angle_field.isHidden()
    page.found = None
    _done(qtbot, page)
    assert page.table.row_count() == 3
    page.start_edit.setText("soon")
    page.found = None
    _done(qtbot, page)
    assert "is not a date" in page.empty.text()


def test_save_csv_writes_the_rows(qtbot, page, tmp_path, monkeypatch):
    """One line per outage after the header."""
    from PySide6.QtWidgets import QFileDialog

    scenario = _scenario()
    page.set_run(scenario, _run(scenario), "Run 1")
    page.show()
    _done(qtbot, page)
    path = tmp_path / "outages.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(path), "")))
    page.save_button.click()
    assert len(path.read_text(encoding="utf-8").splitlines()) == 2


def test_without_a_station_the_page_says_so(page):
    """Both questions need one."""
    scenario = _scenario()
    scenario.ground_stations = []
    page.set_scenario(scenario)
    page.question_combo.setCurrentIndex(1)
    page.show()
    assert "No ground station" in page.empty.text()
