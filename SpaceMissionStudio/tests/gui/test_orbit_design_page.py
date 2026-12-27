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
"""Orbit › Orbit design (gui.orbit_design_page), GMAT review GM-01: the
search, the fields of each kind, the map, and Use for spacecraft as one
edit that Undo takes back."""

import pytest

from spacemissionstudio.engine import orbit_finder as finder
from spacemissionstudio.schema.scenario import GravityConfig, OrbitIC, Scenario, SpacecraftConfig

pytestmark = pytest.mark.requires_gui


def _scenario(body="earth") -> Scenario:
    orbit = OrbitIC(type="classical_elements", semi_major_axis_km=6878.0, eccentricity=0.0, inclination_deg=51.6)
    return Scenario(name="design", epoch_utc="2030-01-01T00:00:00", gravity=GravityConfig(central_body=body),
                    spacecraft=[SpacecraftConfig(name="sat-1", orbit=orbit)])


@pytest.fixture
def page(qtbot):
    from spacemissionstudio.gui.orbit_design_page import OrbitDesignPage

    widget = OrbitDesignPage()
    qtbot.addWidget(widget)
    widget.resize(1000, 800)
    widget.set_scenario(_scenario(), ["sat-1"])
    return widget


@pytest.fixture
def window(qtbot):
    from spacemissionstudio.gui.main_window import MainWindow

    main = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(main)
    return main


def _pick(qtbot, page, kind: str) -> None:
    """Choose ``kind`` and wait for its orbits."""
    from spacemissionstudio.gui import orbit_design_page

    page.kind_combo.setCurrentIndex([key for _l, key, _t in orbit_design_page.KINDS].index(kind))
    page.search_now()
    page.wait()
    qtbot.waitUntil(lambda: not page.worker.busy, timeout=10000)


def test_the_page_searches_when_shown_and_a_row_shows_its_track(qtbot, page):
    """Nothing is searched while hidden; shown, the orbits of the fields are
    listed and the first one's whole cycle is on the map. Another row: its
    track."""
    assert page.designs == []
    page.show()
    qtbot.waitUntil(lambda: len(page.designs) == 11, timeout=10000)
    assert page.design().revolutions == 15 and "whole cycle, 1 d" in page.caption.text()
    one_day = len(page.map.track_deg)
    page.table.view.selectRow(1)
    assert page.design().revolutions == 29 and len(page.map.track_deg) == pytest.approx(2 * one_day, abs=2)
    assert not page.ltan_row.isHidden() and page.longitude_row.isHidden()


def test_each_kind_shows_its_own_fields(qtbot, page):
    """The fields that a kind does not use are away; the inclination comes
    when Sun-synchronous is off."""
    page.show()
    shown = {}
    for kind in (finder.REPEAT, finder.SUN_SYNC, finder.FROZEN, "molniya", "tundra", finder.GEOSTATIONARY):
        _pick(qtbot, page, kind)
        shown[kind] = {key for key, (widget, _kinds) in page.fields.items() if not widget.isHidden()}
        assert page.designs and page.stack.currentIndex() == 1
    assert shown == {finder.REPEAT: {"min_days", "max_days", "min_altitude", "max_altitude", "sun", "frozen"},
                     finder.SUN_SYNC: {"altitude", "frozen"}, finder.FROZEN: {"altitude", "inclination"},
                     "molniya": {"perigee", "south"}, "tundra": {"perigee", "south"}, finder.GEOSTATIONARY: set()}
    _pick(qtbot, page, finder.REPEAT)
    page.sun_check.setChecked(False)
    assert not page.fields["inclination"][0].isHidden()


def test_no_orbit_says_why(qtbot, page):
    """Fields that no orbit fits: the reason, in place of the table."""
    page.show()
    page.max_days_spin.setValue(1)
    page.min_altitude_field.setValue(600.0)
    _pick(qtbot, page, finder.REPEAT)
    assert page.stack.currentIndex() == 0 and "Widen" in page.empty.text()
    page.max_altitude_field.setValue(500.0)
    _pick(qtbot, page, finder.REPEAT)
    assert "below the lowest" in page.empty.text()


def test_use_is_off_without_a_spacecraft_or_around_another_body(page):
    """The reason is in the tooltip."""
    assert page.use_button.isEnabled()
    page.set_scenario(_scenario("mars barycenter"), ["sat-1"])
    assert not page.use_button.isEnabled() and "around the Earth" in page.use_button.toolTip()
    page.set_scenario(_scenario(), [])
    assert not page.use_button.isEnabled() and "no spacecraft" in page.use_button.toolTip()


def test_use_for_spacecraft_is_one_edit_of_the_scenario(qtbot, window):
    """In the app: the orbit picked becomes the spacecraft's initial orbit,
    and Undo brings the old one back."""
    from pathlib import Path

    assert window.open_path(Path(__file__).parents[2] / "spacemissionstudio" / "scenarios" / "templates" / "01_two_body_circular_orbit.json")
    page = window.orbit_workspace.design_page

    def axis_km() -> float:
        return window.scenario_editor.to_scenario().spacecraft[0].orbit.semi_major_axis_km

    before = axis_km()
    _pick(qtbot, page, finder.GEOSTATIONARY)
    page.longitude_field.setValue(13.0)
    qtbot.wait(800)  # [ms] opening the file settled: it is no undo step
    page.use_button.click()
    qtbot.waitUntil(lambda: axis_km() > 42000.0, timeout=10000)
    undo = window.commands["edit.undo"].action
    qtbot.waitUntil(undo.isEnabled, timeout=5000)
    qtbot.wait(800)  # [ms] the edit settled into one undo step
    undo.trigger()
    qtbot.waitUntil(lambda: axis_km() == pytest.approx(before))
