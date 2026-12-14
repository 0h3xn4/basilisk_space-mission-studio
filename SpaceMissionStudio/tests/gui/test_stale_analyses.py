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


"""An analysis computed on request is never shown as current after the
design changed (audit 2026-12, HF-02): End of Life, its re-entry section,
Design Checks and Propellant say "computed for an earlier version of the
scenario", offer to compute again, and set their verdicts to "not current"
until they are recomputed or the scenario is back to the one computed for."""

import copy
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _template(name: str):
    from spacemissionstudio.schema import load_scenario

    return load_scenario(_TEMPLATES / name)


_WORKER_MS = 300000  # [ms]
"""How long a test waits for an analysis worker. Template 22's lifetime
takes about 14 s on a developer machine; on a loaded Windows runner it
did not finish within 120 s (platforms 3/3, 2026-12-14), while the build
journal's coverage child in the same job also ran slow. A failed estimate
does not wait this long: :func:`_estimated` stops when the worker ends."""


def _estimated(qtbot, page) -> None:
    """Wait until the End of Life page's worker has ended, then require an
    estimate; a failed one fails here with the page's message."""
    qtbot.waitUntil(lambda: page._worker is None, timeout=_WORKER_MS)
    assert page._end_of_life is not None, page.status_label.text()


def _badge_texts(widget) -> list:
    return [widget.badges_row.itemAt(i).widget().text() for i in range(widget.badges_row.count())
            if widget.badges_row.itemAt(i).widget() is not None]


def test_end_of_life_says_its_verdict_is_not_current_after_the_orbit_changes(qtbot):
    """HF-02's reproduction: template 22 estimated, then the orbit lowered
    by 350 km. The page kept "5-year rule: not met" and "25-year guideline:
    met" with no mark. Now the banner shows, the badges read "not current"
    and Export is off; Estimate lifetime on the banner computes it again,
    and the scenario put back shows the verdict again."""
    from spacemissionstudio.gui.lifetime_widget import LifetimeWidget

    widget = LifetimeWidget()
    qtbot.addWidget(widget)
    widget.show()
    scenario = _template("22_starter_first_leo_satellite.json")
    widget.set_scenario(scenario)
    widget.compute()
    _estimated(qtbot, widget)
    verdicts = _badge_texts(widget)
    assert verdicts and not any("not current" in text for text in verdicts)
    assert not widget.stale_banner.isVisibleTo(widget) and widget.export_button.isEnabled()

    lowered = copy.deepcopy(scenario)
    lowered.spacecraft[0].orbit.semi_major_axis_km -= 350.0  # [km]
    widget.set_scenario(lowered)
    assert widget.is_stale() and widget.stale_banner.isVisibleTo(widget)
    assert "earlier version of the scenario" in widget.stale_banner.label.text()
    assert all(text.endswith(": not current") for text in _badge_texts(widget))
    assert not widget.export_button.isEnabled()

    widget.set_scenario(None)  # the editor's scenario does not validate
    assert widget.stale_banner.isVisibleTo(widget) and not widget.stale_banner.rerun_button.isEnabled()

    widget.set_scenario(copy.deepcopy(scenario))  # undone: the estimate is current again
    assert not widget.is_stale() and not widget.stale_banner.isVisibleTo(widget)
    assert _badge_texts(widget) == verdicts and widget.export_button.isEnabled()

    widget.set_scenario(lowered)
    widget.stale_banner.rerun_button.click()
    qtbot.waitUntil(lambda: widget._worker is None and not widget.is_stale(), timeout=_WORKER_MS)
    widget.wait_for_worker()
    assert not widget.stale_banner.isVisibleTo(widget)
    assert not any("not current" in text for text in _badge_texts(widget))


def test_an_estimate_from_the_last_run_is_stale_after_a_new_run(qtbot):
    """From the end of the last run: a newer run makes it not current."""
    from spacemissionstudio.engine.results import ResultSet
    from spacemissionstudio.gui.analysis_staleness import scenario_key
    from spacemissionstudio.gui.lifetime_widget import _FROM_LAST_RUN, LifetimeWidget

    widget = LifetimeWidget()
    qtbot.addWidget(widget)
    scenario = _template("22_starter_first_leo_satellite.json")
    widget.set_scenario(scenario)
    first = ResultSet(scenario_name="s")
    widget.set_last_run(scenario, first)
    widget.from_combo.setCurrentText(_FROM_LAST_RUN)
    widget._end_of_life = object()  # an estimate shown, stamped as compute() stamps it
    widget._computed_key, widget._computed_run = scenario_key(scenario), first
    assert not widget.is_stale()
    widget.set_last_run(scenario, ResultSet(scenario_name="s"))
    assert widget.is_stale()


def test_design_checks_say_they_are_not_current_after_the_model_changes(qtbot):
    """Template 28 checked, then a part moved: the banner shows and Save
    is off until Check runs again."""
    from spacemissionstudio.gui.design_checks_widget import DesignChecksWidget

    page = DesignChecksWidget()
    qtbot.addWidget(page)
    page.show()
    scenario = _template("28_octagonal_bus_3d_model.json")
    page.set_scenario(scenario, _TEMPLATES)
    page.check()
    qtbot.waitUntil(lambda: page.report is not None and page._worker is None, timeout=_WORKER_MS)
    assert not page.stale_banner.isVisibleTo(page) and page.save_button.isEnabled()
    heavier = copy.deepcopy(scenario)
    heavier.spacecraft[0].dry_mass_kg *= 2.0  # [kg]
    page.set_scenario(heavier, _TEMPLATES)
    assert page.is_stale() and page.stale_banner.isVisibleTo(page) and not page.save_button.isEnabled()
    page.stale_banner.rerun_button.click()
    qtbot.waitUntil(lambda: page._worker is None and not page.is_stale(), timeout=_WORKER_MS)
    assert not page.stale_banner.isVisibleTo(page) and page.save_button.isEnabled()


def test_the_reentry_verdict_is_not_current_after_the_model_changes(qtbot):
    """The casualty verdict of the End of Life page's re-entry section."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.gui.reentry_section import ReentrySection

    section = ReentrySection()
    qtbot.addWidget(section)
    section.show()
    scenario = _template("28_octagonal_bus_3d_model.json")
    for part in scenario.spacecraft[0].model.parts:
        part.material = "aluminium"
    section.set_scenario(scenario, _TEMPLATES)
    section.compute()
    qtbot.waitUntil(lambda: section.estimate is not None and section._worker is None, timeout=_WORKER_MS)
    verdict = section.result_label.text()
    assert verdict and not section.stale_banner.isVisibleTo(section) and section.save_button.isEnabled()
    changed = copy.deepcopy(scenario)
    changed.spacecraft[0].model.parts[0].material = "titanium_6al_4v"
    section.set_scenario(changed, _TEMPLATES)
    assert section.stale_banner.isVisibleTo(section) and not section.save_button.isEnabled()
    assert section.result_label.text().startswith("Not current")
    section.set_scenario(copy.deepcopy(scenario), _TEMPLATES)
    assert section.result_label.text() == verdict and section.save_button.isEnabled()


def test_the_propellant_budget_is_not_current_after_the_scenario_changes(qtbot):
    """Template 18's budget, then its dry mass doubled: banner, Copy off."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.gui.budget_widget import BudgetWidget
    from spacemissionstudio.schema.scenario import PropellantBudgetConfig

    scenario = _template("18_leo_station_keeping.json")
    scenario.spacecraft[0].propellant_budget = PropellantBudgetConfig(in_plane_control_delta_v_m_s=100.0)  # [m/s]
    widget = BudgetWidget()
    qtbot.addWidget(widget)
    widget.show()
    widget.set_scenario(scenario)
    widget.compute()
    qtbot.waitUntil(lambda: widget.table.row_count() > 0 and widget._worker is None, timeout=_WORKER_MS)
    widget.wait_for_worker()
    assert not widget.stale_banner.isVisibleTo(widget) and widget.copy_button.isEnabled()
    changed = copy.deepcopy(scenario)
    changed.spacecraft[0].dry_mass_kg *= 2.0  # [kg]
    widget.set_scenario(changed)
    assert widget.is_stale() and widget.stale_banner.isVisibleTo(widget) and not widget.copy_button.isEnabled()
    widget.set_scenario(copy.deepcopy(scenario))
    assert not widget.stale_banner.isVisibleTo(widget) and widget.copy_button.isEnabled()


def test_the_window_marks_end_of_life_stale_after_an_edit_in_the_editor(qtbot, monkeypatch, tmp_path):
    """The whole path of HF-02 in the app: template 22, End of Life
    estimated, the semi-major axis edited in the Scenario Editor."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(_TEMPLATES / "22_starter_first_leo_satellite.json")
    page = window.lifetime_widget
    page.compute()
    _estimated(qtbot, page)
    page.wait_for_worker()
    assert not page.is_stale()
    editor = window.scenario_editor
    editor.show_spacecraft(0)
    orbit = editor._spacecraft_nodes[0].form.orbit_widget
    orbit.sma_km.setValue(orbit.sma_km.value() - 350.0)  # [km]
    qtbot.waitUntil(page.is_stale, timeout=10000)
    assert all(text.endswith(": not current") for text in _badge_texts(page))
