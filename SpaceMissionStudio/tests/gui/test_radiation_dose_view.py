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
"""Orbit › Radiation belts › Dose (gui.radiation_dose_view): the dose
behind aluminium of a made-up run's belts."""

import json

import pytest

from spacemissionstudio.engine import radiation_belts
from test_radiation_belts_page import _run, _scenario, _shown, coarse_map, page  # noqa: F401 -- fixtures

pytestmark = pytest.mark.requires_gui


@pytest.fixture
def electrons(monkeypatch):
    """AP8 MAX in the place of the electron maps, which a test cannot have."""
    stand_in = radiation_belts.load("ap8max")
    protons = radiation_belts.load
    monkeypatch.setattr(radiation_belts, "available", lambda _particle: True)
    monkeypatch.setattr(radiation_belts, "load", lambda key: stand_in if key.startswith("ae8") else protons(key))


def _dose(qtbot, page):  # noqa: F811 -- the fixture's page
    """The page with its Dose tab in front and the dose worked out."""
    from spacemissionstudio.gui.radiation_belts_page import DOSE_TAB

    view = page.dose_view
    page.tabs.setCurrentWidget(view)
    assert page.tabs.tabText(page.tabs.currentIndex()) == DOSE_TAB
    _shown(qtbot, page)
    qtbot.waitUntil(lambda: view.dose is not None, timeout=10000)
    return view


def test_without_electrons_the_page_shows_no_total(qtbot, page):  # noqa: F811
    """The protons' dose, and in the place of the total why there is none;
    the first note says it too, and the table has no total."""
    view = _dose(qtbot, page)
    assert view.sheet.title_label.text() == "Behind 2 mm of aluminium, in 1 yr"
    assert float(view.sheet.value("Protons")) > 0.0
    assert view.sheet.value("Electrons") == "Missing" and view.sheet.value("Total") == "Unknown without the electrons"
    assert view.table.column_count() == 3 and view.table.row_count() == 18
    assert [text for _colour, text in view.chart.legend()] == ["Protons"]
    assert "not the total dose" in view.notes.text() and page.missing.isVisible()


def test_with_electrons_the_parts_and_the_total_are_shown(qtbot, page, electrons):  # noqa: F811
    """Four values, four lines, and the total is the sum."""
    view = _dose(qtbot, page)
    assert [name for name, _value, _unit in view.sheet.rows] == ["Protons", "Electrons", "X-rays (bremsstrahlung)",
                                                                  "Total"]
    parts = [float(value) for _name, value, _unit in view.sheet.rows]
    assert parts[3] == pytest.approx(sum(parts[:3]), rel=0.02)
    assert [text for _colour, text in view.chart.legend()][-1] == "Total" and view.table.column_count() == 6
    assert "not the total dose" not in view.notes.text()


def test_the_choices_change_the_dose(qtbot, page, tmp_path):  # noqa: F811
    """The years and the thickness at once, the material and the shape in
    the worker; a click in the chart sets the thickness; Save writes what is shown."""
    from PySide6.QtCore import Qt

    view = _dose(qtbot, page)
    first = float(view.sheet.value("Protons"))
    view.years_field.setValue(10.0)
    assert float(view.sheet.value("Protons")) == pytest.approx(10.0 * first, rel=0.01)
    view.thickness_field.setValue(20.0)
    assert float(view.sheet.value("Protons")) < 10.0 * first and view.chart.marker_mm == 20.0
    assert view.sheet.title_label.text() == "Behind 20 mm of aluminium, in 10 yr"
    qtbot.mouseClick(view.chart, Qt.MouseButton.LeftButton, pos=view.chart.plot_rect().center().toPoint())
    assert view.thickness_field.value() == pytest.approx(2.236, rel=0.03)  # the middle of 0.05 to 100 mm, in logarithms
    sphere = float(view.sheet.value("Protons"))
    view.geometry_combo.setCurrentIndex(view.geometry_combo.findData("slab"))
    assert view.dose is None and not view.save_button.isEnabled()
    qtbot.waitUntil(lambda: view.dose is not None, timeout=10000)
    assert float(view.sheet.value("Protons")) < 0.7 * sphere
    record = json.loads(view.save(tmp_path / "dose.json").read_text(encoding="utf-8"))
    assert record["inputs"]["shield_shape"] == "slab" and record["inputs"]["mission_years"] == 10.0
    assert view.thickness_field.value() in record["results"]["thickness_mm"]


def test_a_new_choice_of_the_belts_forgets_the_dose_and_an_error_has_its_reason(qtbot, page):  # noqa: F811
    """Another solar activity: the old dose goes until the new flux is there."""
    view = _dose(qtbot, page)
    page.solar_combo.setCurrentIndex(page.solar_combo.findData("maximum"))
    assert view.dose is None and view.sheet.rows == []
    qtbot.waitUntil(lambda: view.dose is not None, timeout=10000)
    view.set_belts(None)
    view.worker.finished.emit(None, "ShieldingDoseError: the reason")
    assert view.sheet.text().endswith("No dose: the reason")


def test_the_chart_draws_in_each_theme_and_without_a_dose(qtbot, page, restored_theme, electrons):  # noqa: F811
    """Light and dark, and an empty chart; the axis shows at most seven decades."""
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui.radiation_dose_view import MAX_DECADES, power_text
    from spacemissionstudio.gui.theme import apply_theme

    chart = _dose(qtbot, page).chart
    assert 0 < chart.range[1] - chart.range[0] <= MAX_DECADES
    values = []
    for mode in ("light", "dark"):
        apply_theme(QApplication.instance(), mode)
        values.append(chart.grab().toImage().pixelColor(2, chart.height() - 2).value())
    assert values[0] > 200 > 80 > values[1]
    chart.set_dose(None)
    chart.grab()
    assert chart.legend() == [] and [power_text(k) for k in (-6, -2, 0, 3)] == ["1e-6", "0.01", "1", "1000"]
