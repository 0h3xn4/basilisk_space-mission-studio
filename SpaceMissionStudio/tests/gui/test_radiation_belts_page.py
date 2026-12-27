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
"""Orbit › Radiation belts (gui.radiation_belts_page), idea I42-15: the
map, the chart and the table of a made-up run, the electron maps' prompt,
and the page's place in the window."""

import json

import numpy as np
import pytest

from spacemissionstudio.constants import EARTH_GM_M3_S2
from spacemissionstudio.engine import radiation_belts
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.schema.scenario import GravityConfig, OrbitIC, Scenario, SimSettings, SpacecraftConfig

pytestmark = pytest.mark.requires_gui


def _scenario(body="earth") -> Scenario:
    orbit = OrbitIC(type="classical_elements", semi_major_axis_km=6878.0, eccentricity=0.0, inclination_deg=51.6)
    return Scenario(name="belts", epoch_utc="2026-03-20T12:00:00", gravity=GravityConfig(central_body=body),
                    spacecraft=[SpacecraftConfig(name="sat", orbit=orbit)],
                    sim_settings=SimSettings(duration_days=0.25))


def _run() -> ResultSet:
    """Six hours of a circular two-body orbit at 500 km, a sample every two minutes."""
    t = np.arange(0.0, 6.0 * 3600.0 + 1.0, 120.0)
    a = 6878137.0  # [m]
    angle, i = np.sqrt(EARTH_GM_M3_S2 / a ** 3) * t, np.radians(51.6)
    data = a * np.column_stack([np.cos(angle), np.sin(angle) * np.cos(i), np.sin(angle) * np.sin(i)])
    result = ResultSet(scenario_name="belts")
    result.add(TimeSeries("sat.position_N", t, ("x", "y", "z"), data, "m"))
    return result


@pytest.fixture
def coarse_map(monkeypatch):
    """The world map on a coarse grid: the page is tested here, not the map."""
    from spacemissionstudio.analyses import trapped_radiation

    fine = trapped_radiation.belt_map
    monkeypatch.setattr(trapped_radiation, "belt_map", lambda *args: fine(*args, step_deg=15.0))


@pytest.fixture
def page(qtbot, coarse_map):
    from spacemissionstudio.gui.radiation_belts_page import RadiationBeltsPage

    widget = RadiationBeltsPage()
    qtbot.addWidget(widget)
    widget.resize(1000, 900)
    return widget


def _shown(qtbot, page, scenario=None, result=None):
    page.show()
    page.set_run(scenario or _scenario(), result or _run(), "Run 1")
    page.wait()
    qtbot.waitUntil(lambda: page.found is not None, timeout=10000)


def test_the_page_shows_a_runs_protons_and_that_electrons_are_missing(qtbot, page):
    """Without AE8: protons only, the line that says electrons are missing,
    and its button. The chosen energy reaches the map and the chart; the
    table has a row per energy."""
    _shown(qtbot, page)
    assert [page.particle_combo.itemText(k) for k in range(page.particle_combo.count())] == ["Protons"]
    assert page.missing.isVisible() and "Electrons are missing" in page.missing_label.text()
    with qtbot.waitSignal(page.electrons_requested, timeout=1000):
        page.electrons_button.click()
    assert page.energy_combo.currentText() == "10 MeV" and page.energy_combo.count() == 20
    assert "AP8 MIN in IGRF-14 at 1960.0" in page.caption.text() and page.caption.text().startswith("Run 1")
    assert page.table.row_count() == 20 and page.table.cell(0, 0) == "0.1"
    column = page.energy_combo.currentIndex()
    assert page.chart.flux.max() == pytest.approx(page.found.belts["proton"].flux[:, column].max())
    assert page.map.legend()[0][1] == "1 to 10" and page.chart.title.startswith("Protons above 10 MeV")
    before = page.map.flux_image()
    page.energy_combo.setCurrentIndex(0)
    assert page.map.column == 0 and page.map.flux_image() != before
    assert "sat" == page.spacecraft_combo.currentText() and page.save_button.isEnabled()


def test_the_time_cursor_marks_the_chart_and_the_map(qtbot, page):
    """A click in the chart sets the shared time; both views mark it."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.time_cursor import TimeCursor

    cursor = TimeCursor()
    page.set_time_cursor(cursor)
    _shown(qtbot, page)
    assert page.map.index == -1
    qtbot.mouseClick(page.chart, Qt.MouseButton.LeftButton, pos=page.chart.plot_rect().center().toPoint())
    assert cursor.time_s == pytest.approx(3.0 * 3600.0, abs=120.0)
    assert page.chart.cursor_s == cursor.time_s and page.map.index in (89, 90, 91)
    cursor.clear()
    assert page.chart.cursor_s is None and page.map.index == -1


def test_a_choice_computes_again_and_the_record_is_saved(qtbot, page, tmp_path):
    """Solar maximum reads AP8 MAX; Save writes the record of what is shown."""
    _shown(qtbot, page)
    page.solar_combo.setCurrentIndex(page.solar_combo.findData("maximum"))
    assert page.found is None and not page.save_button.isEnabled()
    page.wait()
    qtbot.waitUntil(lambda: page.found is not None, timeout=10000)
    assert page.found.belts["proton"].map_key == "ap8max"
    record = json.loads(page.save(tmp_path / "belts.json").read_text(encoding="utf-8"))
    assert record["inputs"]["solar_activity"] == "maximum" and "ap8max" in record["provenance"]["data_files"]


def test_the_page_says_when_there_is_nothing_to_show(qtbot, page):
    """No run: the empty state with Run. A run about Mars: no belts, no Run button. A failure: its reason."""
    page.show()
    assert page.stack.currentWidget() is page.empty and page.empty.button.isVisible()
    with qtbot.waitSignal(page.run_requested, timeout=1000):
        page.empty.button.click()
    page.set_run(_scenario("mars barycenter"), _run())
    assert "No belts for this run" in page.empty.text() and not page.empty.button.isVisible()
    page.worker.finished.emit(None, "TrappedRadiationError: the reason")
    assert "the reason" in page.empty.text() and "Error" not in page.empty.text()
    page.set_run(None, None)
    assert "No run yet" in page.empty.text() and page.empty.button.isVisible()


def test_a_hidden_page_waits_until_it_is_shown_and_sees_new_electron_maps(qtbot, page, monkeypatch):
    """A run set on a hidden page is computed when the page shows. Shown
    again after the electron maps came, the page computes again."""
    page.set_run(_scenario(), _run())
    assert page.found is None and not page.worker.busy
    page.show()
    page.wait()
    qtbot.waitUntil(lambda: page.found is not None, timeout=10000)
    page.hide()
    page.show()
    assert page.found is not None  # nothing new: nothing computed
    stand_in = radiation_belts.load("ap8max")
    monkeypatch.setattr(radiation_belts, "available", lambda _particle: True)
    monkeypatch.setattr(radiation_belts, "load", lambda _key: stand_in)
    page.hide()
    page.show()
    page.wait()
    qtbot.waitUntil(lambda: page.found is not None, timeout=10000)
    assert "electron" in page.found.belts and not page.missing.isVisible()
    page.particle_combo.setCurrentIndex(page.particle_combo.findData("electron"))
    assert page.energy_combo.currentText() == "1 MeV" and page.chart.title.startswith("Electrons above 1 MeV")


def test_the_views_draw_in_each_theme_and_without_flux(qtbot, page, restored_theme):
    """Light and dark: the map is the Earth's image in both, the chart takes
    the theme's surface; an energy without flux draws a line that says so."""
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui.theme import apply_theme

    _shown(qtbot, page)
    values = []
    for mode in ("light", "dark"):
        apply_theme(QApplication.instance(), mode)
        values.append(page.chart.grab().toImage().pixelColor(2, page.chart.height() - 2).value())
        assert page.map.grab().toImage().pixelColor(page.map.width() // 2, 60).value() < 200
    assert values[0] > 200 > 80 > values[1]
    grid = page.map.grid
    grid.flux[:] = 0.0
    page.map.set_data(grid, 0, page.found.track_deg)
    page.chart.set_data(page.found.time_s, np.zeros(len(page.found.time_s)), "none")
    assert page.map.flux_image() is None and page.map.legend() == []
    page.map.grab()
    page.chart.grab()


def test_the_scales_show_whole_decades():
    """The bands go from a decade below to the one above the highest flux, at
    most eight; the axis ticks are round and inside the span."""
    from spacemissionstudio.gui.log_time_chart import ticks, time_unit
    from spacemissionstudio.gui.radiation_belts_page import decades, flux_text

    assert decades(np.array([0.0, 0.0])) == (0, 0) and decades(np.array([350.0])) == (0, 3)
    assert decades(np.array([2e9])) == (2, 10) and decades(np.array([])) == (0, 0)
    assert [flux_text(k) for k in (0, 3, 4)] == ["1", "1000", "1e4"]
    assert ticks(0.0, 24.0) == [0.0, 6.0, 12.0, 18.0, 24.0]
    assert [time_unit(s)[1] for s in (600.0, 86400.0, 10 * 86400.0)] == ["min", "h", "d"]


# -- in the window ------------------------------------------------------------------------------------------

@pytest.fixture
def window(qtbot, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    return w


def test_the_page_is_in_the_orbit_area_and_asks_before_the_download(qtbot, window, monkeypatch):
    """Orbit › Radiation belts, before Results. Get electron maps opens
    Reference Data's prompt, which names the source and the licence; a No
    downloads nothing."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio import network

    workspace = window.orbit_workspace
    titles = [path for path, _item in workspace.paths()]
    assert titles.index("Radiation belts") == titles.index("Delta-V and propellant") + 1
    asked, opened = [], []
    monkeypatch.setattr(QMessageBox, "question", staticmethod(
        lambda _parent, title, text, *a: asked.append((title, text)) or QMessageBox.StandardButton.No))
    monkeypatch.setattr(network, "open_url", lambda *a, **k: opened.append(a))
    workspace.belts_page.electrons_requested.emit()
    assert len(asked) == 1 and not opened
    text = asked[0][1]
    assert "NASA Open Source Agreement 1.3" in text and "pypi.org/project/radbelt" in text and "29 kB" in text
