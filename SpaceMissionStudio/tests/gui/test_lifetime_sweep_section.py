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

"""End of Life › Lifetime against altitude (gui.lifetime_sweep_section):
the altitude sweep of examples/altitude_lifetime_sweep.py in the app
(template recreatability audit TR-04)."""

import importlib.util
from datetime import datetime, UTC
from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui

_ROOT = Path(__file__).resolve().parents[2]
_TEMPLATE_22 = _ROOT / "spacemissionstudio" / "scenarios" / "templates" / "22_starter_first_leo_satellite.json"


def _scenario():
    from spacemissionstudio.schema import load_scenario

    return load_scenario(_TEMPLATE_22)


def _page(qtbot):
    from spacemissionstudio.gui.lifetime_widget import LifetimeWidget

    widget = LifetimeWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(_scenario())
    return widget


def _sweep(qtbot, section, altitudes: str) -> None:
    section.altitudes_edit.setText(altitudes)
    section.sweep_button.click()
    qtbot.waitUntil(lambda: section._worker is None, timeout=300000)


def _table(section) -> list:
    model = section.table.model
    return [[model.text(r, c) for c in range(model.columnCount())] for r in range(model.rowCount())]


def _stub(monkeypatch, fail_below_km=None):
    """end_of_life replaced: 2 years per 100 km above 300 km, never
    coming down above 1000 km; under ``fail_below_km`` an error."""
    from spacemissionstudio.engine import lifetime, lifetime_sweep

    def end_of_life(scenario, name, *_args, max_years=None, **_kwargs):
        altitude_km = scenario.spacecraft[0].orbit.semi_major_axis_km - lifetime_sweep.EARTH_RADIUS_KM  # [km]
        if fail_below_km is not None and altitude_km < fail_below_km:
            raise lifetime.LifetimeError("below the re-entry altitude")
        down = altitude_km <= 1000.0  # [km]
        years = (altitude_km - 300.0) / 50.0 if down else max_years  # [year]
        result = lifetime.LifetimeResult(down, years * 365.25 * 86400.0, np.array([0.0]), np.array([altitude_km]),
                                         np.array([altitude_km]), datetime(2030, 1, 1, tzinfo=UTC),
                                         warnings=["one space-weather note"], horizon_years=max_years)
        return lifetime.EndOfLife(result, False, 100.0, traces={"lifetime": _trace("lifetime")})

    monkeypatch.setattr(lifetime, "end_of_life", end_of_life)


def _trace(title):
    from spacemissionstudio.engine.trace import Trace

    return Trace(title, "L", 1.0, "[year]", "stub", "none")


def test_the_end_of_life_page_has_an_altitude_sweep(qtbot):
    """TR-04: the altitude sweep example had no counterpart in the app.
    The End of Life page now has one, ready for template 22: the sweep
    button on, Keep Sun-synchronous ticked for its Sun-synchronous orbit,
    and an empty table that says what to do."""
    widget = _page(qtbot)
    section = widget.sweep_section
    assert section.title() == "Lifetime against altitude"
    assert section.sweep_button.isEnabled() and section.sweep_button.text() == "Sweep altitudes"
    assert section.sso_check.isChecked()
    assert "Sweep altitudes" in section.table.empty_label.text()
    scenario = _scenario()
    scenario.spacecraft[0].orbit.inclination_deg = 51.6  # [deg] no longer Sun-synchronous
    widget.set_scenario(scenario)
    assert not section.sso_check.isChecked()


def test_a_sweep_fills_the_table_the_plot_and_the_notes(qtbot, monkeypatch):
    """One row per altitude, lowest first, with the rules' verdicts; an
    altitude that failed keeps its reason in the notes; a note repeated
    at every altitude shows once; the page's options reach the engine."""
    from spacemissionstudio.engine import lifetime_sweep

    _stub(monkeypatch, fail_below_km=150.0)
    asked = []
    real = lifetime_sweep.altitude_sweep
    monkeypatch.setattr(lifetime_sweep, "altitude_sweep", lambda *a, **k: asked.append(k) or real(*a, **k))
    widget = _page(qtbot)
    widget.horizon_spin.setValue(20.0)
    section = widget.sweep_section
    _sweep(qtbot, section, "550, 400, 100, 1100")
    assert asked[0]["max_years"] == 20.0 and asked[0]["drag_coeff"] == 2.2
    assert asked[0]["forecast_percentile"] == 50.0
    rows = _table(section)
    assert [row[0] for row in rows] == ["100", "400", "550", "1100"]
    assert rows[1][1] == "97.03" and rows[1][3] == "2.00" and rows[1][4:] == ["met", "met"]
    assert rows[2][3] == "5.00" and rows[2][4:] == ["met", "met"]
    assert rows[3][2] == "not within the look ahead" and rows[3][3] == "> 20" and rows[3][4:] == ["not met", "not known"]
    assert rows[0][2] == "not estimated" and rows[0][4:] == ["not known", "not known"]
    assert section.notes_label.notes == ["100 km: below the re-entry altitude", "one space-weather note"]
    assert section.chart.isVisibleTo(section)
    assert section.chart.points() == [(400.0, 2.0, True), (550.0, 5.0, True), (1100.0, 20.0, False)]
    assert not section.chart.grab().isNull()


def test_unreadable_altitudes_are_said_and_nothing_runs(qtbot, monkeypatch):
    """A word that is not a number: the reason under the field, no sweep."""
    _stub(monkeypatch)
    section = _page(qtbot).sweep_section
    section.altitudes_edit.setText("400, four hundred")
    section.sweep_button.click()
    assert section._worker is None and "'four hundred' is not a number of km" in section.status_label.text()


def test_a_sweep_of_an_earlier_scenario_is_not_current(qtbot, monkeypatch):
    """HF-02: after an edit the banner shows and the verdicts read "not
    current"; undoing the edit makes them current again."""
    _stub(monkeypatch)
    widget = _page(qtbot)
    section = widget.sweep_section
    _sweep(qtbot, section, "400")
    assert _table(section)[0][4:] == ["met", "met"] and not section.is_stale()
    edited = _scenario()
    edited.spacecraft[0].dry_mass_kg += 1.0  # [kg]
    widget.set_scenario(edited)
    assert section.is_stale() and section.stale_banner.isVisibleTo(section)
    assert _table(section)[0][4:] == ["not current", "not current"]
    widget.set_scenario(_scenario())
    assert not section.is_stale() and _table(section)[0][4:] == ["met", "met"]


def test_a_row_opens_its_altitudes_calculation(qtbot, monkeypatch):
    """How was this computed? on a row: that altitude's lifetime trace,
    passed on by the page's calculation_requested."""
    _stub(monkeypatch)
    widget = _page(qtbot)
    section = widget.sweep_section
    _sweep(qtbot, section, "400, 500")
    shown = []
    widget.calculation_requested.connect(shown.append)
    explanation = section.explanation_of(1, 3)
    assert explanation.title == "End of Life: my-sat at 500 km"
    section.calculation_requested.emit(explanation)
    assert shown == [explanation]
    assert section.explanation_of(5) is None


def test_the_sweep_is_off_for_an_orbit_not_given_as_classical_elements(qtbot):
    """The sweep moves the semi-major axis: a Cartesian orbit says why it is off."""
    widget = _page(qtbot)
    scenario = _scenario()
    scenario.spacecraft[0].orbit.type = "cartesian"
    widget.set_scenario(scenario)
    button = widget.sweep_section.sweep_button
    assert not button.isEnabled() and "classical elements" in button.toolTip()


def test_cancel_stops_a_running_sweep(qtbot, monkeypatch):
    """The button reads Cancel while it runs; pressing it ends the sweep
    after the step under way, with "Sweep cancelled."."""
    import threading

    from spacemissionstudio.engine import lifetime

    started, release = threading.Event(), threading.Event()

    def slow(scenario, name, *_args, should_cancel=None, **_kwargs):
        started.set()
        release.wait(30.0)
        raise lifetime.LifetimeError("cancelled")

    monkeypatch.setattr(lifetime, "end_of_life", slow)
    section = _page(qtbot).sweep_section
    section.altitudes_edit.setText("400, 450")
    section.sweep_button.click()
    assert started.wait(10.0)
    assert section.sweep_button.text() == "Cancel"
    section.sweep_button.click()
    release.set()
    qtbot.waitUntil(lambda: section._worker is None, timeout=30000)
    assert section.status_label.text() == "Sweep cancelled." and section.sweep is None
    assert section.sweep_button.text() == "Sweep altitudes"


@pytest.mark.requires_basilisk
def test_the_app_recreates_the_altitude_sweep_example(qtbot):
    """TR-04: the app's sweep gives the numbers of
    examples/altitude_lifetime_sweep.py (the same engine, the same
    defaults: template 22, Sun-synchronous, Cd 2.2, 50th percentile)."""
    spec = importlib.util.spec_from_file_location("altitude_lifetime_sweep",
                                                  _ROOT / "examples" / "altitude_lifetime_sweep.py")
    example = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(example)
    expected = example.main(["--altitudes", "400,450", "--max-years", "10"])
    widget = _page(qtbot)
    widget.horizon_spin.setValue(10.0)
    section = widget.sweep_section
    _sweep(qtbot, section, "400, 450")
    rows = _table(section)
    assert [float(row[3]) for row in rows] == [round(expected[400.0], 2), round(expected[450.0], 2)]
    assert rows[0][4] == "met"  # 400 km comes down within the 5-year rule
