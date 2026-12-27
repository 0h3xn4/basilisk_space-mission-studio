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
"""Orbit › TLE from a run (gui.tle_page), GMAT review GM-06: the empty
states, the fields, and the lines copied and saved."""

import numpy as np
import pytest
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog

from spacemissionstudio import api
from spacemissionstudio.engine import tle
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui import tle_page

pytestmark = pytest.mark.requires_gui

GM, RADIUS_M = 3.986004418e14, 7.0e6


def _scenario():
    return api.load(api.template("22_starter_first_leo_satellite"))


def _run(name: str, days: float) -> ResultSet:
    """A circular two-body orbit, inclined 50 deg."""
    t = np.arange(0.0, days * 86400.0 + 1.0, 120.0)
    rate, tilt = np.sqrt(GM / RADIUS_M ** 3), np.radians(50.0)
    along = np.array([0.0, np.cos(tilt), np.sin(tilt)])
    r = RADIUS_M * (np.outer(np.cos(rate * t), [1.0, 0.0, 0.0]) + np.outer(np.sin(rate * t), along))
    v = RADIUS_M * rate * (np.outer(-np.sin(rate * t), [1.0, 0.0, 0.0]) + np.outer(np.cos(rate * t), along))
    result = ResultSet("run")
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"), r, "m"))
    result.add(TimeSeries(f"{name}.velocity_N", t, ("x", "y", "z"), v, "m/s"))
    return result


@pytest.fixture
def page(qtbot):
    page = tle_page.TLEPage()
    qtbot.addWidget(page)
    page.resize(1100, 700)
    return page


def _fitted(qtbot, page):
    page.fit_now()
    page.wait()
    qtbot.waitUntil(lambda: page.found is not None or "No TLE" in page.empty.text(), timeout=20000)


def test_the_run_shown_gives_a_tle_to_copy_and_save(qtbot, page, tmp_path, monkeypatch):
    """Without a run the page offers Run; with one it shows two lines that
    read back, and Copy and Save give the name with them."""
    page.show()
    assert "No run yet" in page.empty.text() and page.stack.currentIndex() == 0
    with qtbot.waitSignal(page.run_requested):
        page.empty.button.click()
    scenario = _scenario()
    name = scenario.spacecraft[0].name
    page.set_run(scenario, _run(name, 0.5), "Run 1")
    assert page.end_field.value() == pytest.approx(0.5)
    page.designator_edit.setText("27001A")
    _fitted(qtbot, page)
    lines = page.lines.toPlainText().splitlines()
    assert lines[0] == name and "27001A" in lines[1]
    assert np.degrees(tle.parse(*lines[1:]).inclo) == pytest.approx(50.0, abs=0.5)
    assert page.table.row_count() > 0 and "km from the run" in page.summary.text()
    assert "not a tracked orbit" in page.notes.text()
    page.copy_button.click()
    assert QGuiApplication.clipboard().text() == page.found.text
    target = tmp_path / "sat.tle"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
    page.save_button.click()
    assert target.read_text(encoding="ascii") == page.found.text


def test_a_part_that_cannot_be_fitted_says_why(qtbot, page):
    """An empty part of the run gives the reason and no lines; a part that
    can be fitted brings them back."""
    page.show()
    scenario = _scenario()
    page.set_run(scenario, _run(scenario.spacecraft[0].name, 0.5))
    page.end_field.setValue(0.001)
    _fitted(qtbot, page)
    assert page.found is None and page.stack.currentIndex() == 0
    assert "No TLE from this part" in page.empty.text() and "samples" in page.empty.text()
    page.end_field.setValue(0.25)
    _fitted(qtbot, page)
    assert page.found is not None and page.stack.currentIndex() == 1
    assert "after the part" in page.summary.text()
