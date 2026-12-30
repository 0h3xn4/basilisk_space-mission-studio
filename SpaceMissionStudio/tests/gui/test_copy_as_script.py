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

"""Tests for Copy as script on the analysis pages (TR-R3-19, TR-R3-20):
the copied program, run in a new process, prints the page's numbers."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


# Runs a script with the data folders of the tests (conftest.py): no Earth orientation, small-body, ITU-R or
# space weather files but those a test installs, so the script sees what the page saw.
_RUN_AS_THE_TESTS = """
import runpy, sys
from pathlib import Path
from spacemissionstudio.engine import earth_orientation, gaseous_attenuation, small_bodies, spaceweather
home = Path(sys.argv[1])
for module, name in ((earth_orientation, "earth_orientation"), (small_bodies, "small_bodies"),
                     (gaseous_attenuation, "itu_p676")):
    module.DEFAULT_DIR = home / ".cache" / "SpaceMissionStudio" / name
    module.SYSTEM_DIR = home / "share" / name
spaceweather.DEFAULT_CACHE_DIR = home / ".cache" / "SpaceMissionStudio" / "spaceweather"
runpy.run_path(sys.argv[2], run_name="__main__")
"""


def _printed(text: str, tmp_path) -> dict[str, str]:
    """Run ``text`` as a program (this copy of the package, the tests' data
    folders); ``{label: value}`` of each line it prints (the label is the
    text before the last space)."""
    import spacemissionstudio

    script = tmp_path / "copied.py"
    script.write_text(text, encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(Path(spacemissionstudio.__file__).resolve().parents[1]))
    done = subprocess.run([sys.executable, "-c", _RUN_AS_THE_TESTS, str(tmp_path / "home"), str(script)],
                          capture_output=True, text=True, timeout=600, cwd=tmp_path, env=env)
    assert done.returncode == 0, done.stderr[-2000:]
    return dict(line.rsplit(" ", 1) for line in done.stdout.splitlines() if " " in line)


def _copied(qtbot, button) -> str:
    """Click ``button`` (on) and give the clipboard's text."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication

    assert button.isEnabled()
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    return QGuiApplication.clipboard().text()


def test_the_copied_lifetime_script_gives_the_pages_lifetime(qtbot, tmp_path):
    """The lifetime page's script, with an edit not saved and a deorbit
    burn, prints the lifetime, the re-entry and the burn's delta-V that the
    page shows."""
    from spacemissionstudio.gui.lifetime_widget import LifetimeWidget
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(_TEMPLATES / "18_leo_station_keeping.json")
    scenario.spacecraft[0].orbit.semi_major_axis_km = 6378.1366 + 550.0  # [km] not in the file
    widget = LifetimeWidget()
    qtbot.addWidget(widget)
    assert not widget.copy_script_button.isEnabled()
    widget.set_scenario(scenario)
    widget.deorbit_check.setChecked(True)
    widget.compute()
    qtbot.waitUntil(lambda: widget.tiles_row.count() > 0, timeout=60000)
    widget.wait_for_worker()
    text = _copied(qtbot, widget.copy_script_button)
    assert "found = api.lifetime(scenario, spacecraft=\"leo-sat-1\"" in text
    printed = _printed(text, tmp_path)
    end = widget._end_of_life
    assert float(printed["Lifetime [year]"]) == pytest.approx(end.lifetime.lifetime_years, rel=1e-9)
    assert float(printed["Deorbit burn delta-V [m/s]"]) == pytest.approx(end.deorbit.delta_v_m_s, rel=1e-9)


def test_the_copied_budget_script_gives_the_pages_totals(qtbot, tmp_path):
    """The budget page's script prints the total delta-V and propellant
    that the page shows."""
    from spacemissionstudio.gui.budget_widget import BudgetWidget
    from spacemissionstudio.schema import load_scenario

    widget = BudgetWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(load_scenario(_TEMPLATES / "18_leo_station_keeping.json"))
    assert not widget.copy_script_button.isEnabled()
    widget.compute()
    qtbot.waitUntil(lambda: widget.table.row_count() > 0, timeout=120000)
    widget.wait_for_worker()
    qtbot.waitUntil(widget.copy_script_button.isEnabled, timeout=10000)
    text = _copied(qtbot, widget.copy_script_button)
    assert "found = propellant_budget.compute_budget(scenario, spacecraft_name=\"leo-sat-1\")" in text
    printed = _printed(text, tmp_path)
    assert float(printed["Delta-V [m/s]"]) == pytest.approx(widget._budget.total_delta_v_m_s, rel=1e-9)
    assert float(printed["Propellant [kg]"]) == pytest.approx(widget._budget.total_propellant_kg, rel=1e-9)


def test_the_copied_link_budget_script_gives_the_pages_figures(qtbot, tmp_path):
    """The link budget page's script, with the page's own range and
    pointing error, prints each figure that the page shows and whether
    the link closes."""
    from spacemissionstudio.engine import link_budget
    from spacemissionstudio.gui.link_budget_window import LinkBudgetPage
    from spacemissionstudio.schema import load_scenario

    page = LinkBudgetPage()
    qtbot.addWidget(page)
    page.set_scenario(load_scenario(_TEMPLATES / "19_sun_pointing_comms_link.json"))
    page.from_orbit_check.setChecked(False)
    page.range_field.setValue(1500.0)  # [km]
    page.pointing_field.setValue(2.0)  # [deg]
    page.compute()
    text = _copied(qtbot, page.copy_script_button)
    assert "range_km=1500.0" in text and "pointing_deg=2.0" in text
    printed = _printed(text, tmp_path)
    traces = page.budget.traces
    for key in link_budget.FIGURES:
        if key in traces:
            label = f"{traces[key].quantity} [{traces[key].unit.strip('[]')}]"
            assert float(printed[label]) == pytest.approx(traces[key].value, rel=1e-12), label
    assert printed["The link closes"] == traces["closes"].value


_MODEL_TEMPLATE = _TEMPLATES / "28_octagonal_bus_3d_model.json"


def test_the_copied_design_checks_script_gives_the_pages_mass(qtbot, tmp_path):
    """The design checks page's script, with a part's mass changed in
    the editor and not saved, prints the launch mass and headroom that the
    page shows."""
    from spacemissionstudio.gui.design_checks_widget import DesignChecksWidget
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(_MODEL_TEMPLATE)
    scenario.spacecraft[0].model.parts[0].mass_kg += 3.0  # [kg] not in the file
    page = DesignChecksWidget()
    qtbot.addWidget(page)
    page.set_scenario(scenario, _MODEL_TEMPLATE.parent)
    assert not page.copy_script_button.isEnabled()
    page.check()
    qtbot.waitUntil(lambda: page.report is not None and page._worker is None, timeout=60000)
    text = _copied(qtbot, page.copy_script_button)
    assert "found = api.design_checks(scenario, spacecraft=" in text
    printed = _printed(text, tmp_path)
    assert float(printed["Launch mass [kg]"]) == pytest.approx(page.report.mass.launch_mass_kg, rel=1e-12)
    assert printed["Mass headroom [kg]"] == repr(page.report.mass.headroom_kg)


def test_the_copied_reentry_script_gives_the_pages_risk(qtbot, tmp_path):
    """The re-entry page's script, with materials set in the editor and a
    population density, prints the casualty areas and the risk that the
    page shows."""
    from spacemissionstudio.gui.reentry_section import ReentrySection
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(_MODEL_TEMPLATE)
    materials = ("aluminium_6061_t6", "cfrp", "aluminium", "titanium_6al_4v", "stainless_steel")
    for k, part in enumerate(scenario.spacecraft[0].model.parts):
        part.material = materials[k % len(materials)]  # not in the file
    section = ReentrySection()
    qtbot.addWidget(section)
    section.set_scenario(scenario, _MODEL_TEMPLATE.parent)
    section.density_check.setChecked(True)
    section.density_field.setValue(25.0)
    section.compute()
    qtbot.waitUntil(lambda: section.estimate is not None and section._worker is None, timeout=60000)
    text = _copied(qtbot, section.copy_script_button)
    assert "population_density_per_km2=25.0" in text
    printed = _printed(text, tmp_path)
    estimate = section.estimate
    assert float(printed["Casualty area, survival-prone bound [m²]"]) == pytest.approx(estimate.casualty_area_m2,
                                                                                     rel=1e-12)
    assert float(printed["Casualty risk"]) == pytest.approx(estimate.risk, rel=1e-12)
    assert printed["Within the limit"] == repr(estimate.compliant)


_BUDGETS_TEMPLATE = _TEMPLATES / "38_budgets_equipment_power_mass_propellant.json"


def _budgets_scenario():
    """Template 38 with an equipment item's power changed in the editor
    (not in the file)."""
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(_BUDGETS_TEMPLATE)
    item = next(item for item in scenario.spacecraft[0].budgets.equipment
                if item.mass_kg is not None and item.mass_kg.value is not None)
    item.mass_kg.value += 0.5  # [kg]
    return scenario


def test_the_copied_power_and_mass_scripts_give_the_pages_totals(qtbot, tmp_path):
    """The power and mass budget pages' scripts, with an edit not saved,
    print each mode's loads and the launch mass that the pages show."""
    from spacemissionstudio.gui.budgets_area import MassPage, PowerPage

    scenario = _budgets_scenario()
    sc = scenario.spacecraft[0]
    power, mass = PowerPage(), MassPage()
    qtbot.addWidget(power)
    qtbot.addWidget(mass)
    assert not power.copy_script_button.isEnabled()
    power.set_spacecraft(sc, scenario)
    mass.set_spacecraft(sc, scenario)
    printed = _printed(_copied(qtbot, power.copy_script_button), tmp_path)
    for mode in power.budget.modes:
        assert printed[f"{mode.mode}: average load [W]"] == repr(mode.average.load_w)
        assert printed[f"{mode.mode}: peak load [W]"] == repr(mode.peak.load_w)
    text = _copied(qtbot, mass.copy_script_button)
    assert "found = mass_budget.mass_budget(common.spacecraft(scenario, \"eo-sat\"))" in text
    printed = _printed(text, tmp_path)
    assert printed["Launch mass [kg]"] == repr(mass.budget.launch_mass_kg)
    assert printed["Headroom [kg]"] == repr(mass.budget.headroom_kg)


def test_the_copied_pointing_script_gives_the_pages_results(qtbot, tmp_path):
    """The pointing budget page's script prints each requirement's value
    and status that the page shows."""
    from spacemissionstudio.gui.budgets_area import PointingPage

    scenario = _budgets_scenario()
    page = PointingPage()
    qtbot.addWidget(page)
    page.set_spacecraft(scenario.spacecraft[0], scenario)
    qtbot.waitUntil(lambda: page.budget is not None, timeout=10000)  # computed in the next event
    assert page.budget.results
    printed = _printed(_copied(qtbot, page.copy_script_button), tmp_path)
    for result in page.budget.results:
        assert printed[f"{result.requirement}: value [rad]"] == repr(result.value_rad)
        assert printed[f"{result.requirement}: status"] == result.status


def test_the_copied_altitude_sweep_script_gives_the_pages_lifetimes(qtbot, tmp_path):
    """The Lifetime against altitude sweep's script prints the lifetime at
    each altitude that the page shows."""
    from spacemissionstudio.gui.lifetime_widget import LifetimeWidget
    from spacemissionstudio.schema import load_scenario

    widget = LifetimeWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(load_scenario(_TEMPLATES / "22_starter_first_leo_satellite.json"))
    section = widget.sweep_section
    assert not section.copy_script_button.isEnabled()
    section.altitudes_edit.setText("380, 420")
    section.sweep_button.click()
    qtbot.waitUntil(lambda: section._worker is None, timeout=300000)
    text = _copied(qtbot, section.copy_script_button)
    assert "altitudes_km=[380.0, 420.0]" in text
    printed = _printed(text, tmp_path)
    for point in section.sweep.points:
        assert float(printed[f"{point.altitude_km:g} km: lifetime [year]"]) == pytest.approx(
            point.lifetime.lifetime_years, rel=1e-9)


@pytest.mark.slow
def test_the_copied_thermal_script_gives_the_pages_temperatures(qtbot, tmp_path):
    """The thermal page's script, after an edit of the thermal model only
    (solved on the earlier run), runs the run's scenario again, solves the
    edited model and prints each case's hottest and coldest temperatures
    that the page shows."""
    import copy
    import dataclasses

    from spacemissionstudio import api
    from spacemissionstudio.gui.thermal_widget import ThermalWidget
    from spacemissionstudio.schema import load_scenario

    template = _TEMPLATES / "33_microsat_thermal.json"
    scenario = load_scenario(template)
    scenario.sim_settings.duration_days = 0.07  # [d] about one orbit
    result = api.run(scenario)
    edited = copy.deepcopy(scenario)
    thermal = edited.spacecraft[0].thermal
    thermal.faces = [dataclasses.replace(f, absorptance=0.9) if f.part == "radiator" else f for f in thermal.faces]
    widget = ThermalWidget()
    qtbot.addWidget(widget)
    widget.size_check.setChecked(False)
    widget.set_run(scenario, result, template.parent, "Run 1")
    widget.set_scenario(edited)
    assert not widget.copy_script_button.isEnabled()
    widget.solve()
    qtbot.waitUntil(lambda: widget.analysis is not None and widget._worker is None, timeout=240000)
    text = _copied(qtbot, widget.copy_script_button)
    assert "RUN_SCENARIO = " in text and "size_heaters=False" in text
    printed = _printed(text, tmp_path)
    for case in widget.analysis.cases:
        assert float(printed[f"{case.name}: hottest [degC]"]) == pytest.approx(
            max(node.max_c for node in case.summary), abs=1e-6)
        assert float(printed[f"{case.name}: coldest [degC]"]) == pytest.approx(
            min(node.min_c for node in case.summary), abs=1e-6)


def test_the_copied_model_analyses_script_gives_the_pages_momentum(qtbot, tmp_path):
    """The model analyses page's script runs the run's scenario again and
    prints the tables' sizes and the momentum at the end that the page
    shows."""
    from spacemissionstudio import api
    from spacemissionstudio.gui.model_analyses_widget import ModelAnalysesWidget
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.schema.scenario import ModelAnalysesConfig, MountConfig

    scenario = load_scenario(_MODEL_TEMPLATE)
    scenario.sim_settings.duration_days = 0.01  # [day]
    sc = scenario.spacecraft[0]
    sc.sensors[0].mount = MountConfig(part="star tracker", position_m=[0.0, 0.0, 0.125], boresight=[0.0, 0.0, 1.0],
                                      field_of_view_deg=20.0, exclusion_sun_deg=30.0)
    sc.model_analyses = ModelAnalysesConfig(disturbance_torques=True, sensor_blinding=True)
    result = api.run(scenario)
    page = ModelAnalysesWidget()
    qtbot.addWidget(page)
    assert not page.copy_script_button.isEnabled()
    page.set_run(scenario, result)
    printed = _printed(_copied(qtbot, page.copy_script_button), tmp_path)
    assert int(printed["Blinding: rows"]) == len(page.report.blinding) > 0
    for index, axis in enumerate("xyz"):
        assert float(printed[f"Momentum at the end, {axis} [N·m·s]"]) == pytest.approx(
            float(page.report.disturbances.momentum_n_m_s[-1, index]), rel=1e-9, abs=1e-15)


@pytest.mark.slow
def test_the_copied_control_margins_script_gives_the_pages_margins(qtbot, tmp_path):
    """The control margins page's script, with the gains tried changed,
    prints the gain and delay margins that the page shows."""
    from spacemissionstudio.gui.control_margins_page import ControlMarginsPage
    from spacemissionstudio.schema import load_scenario

    page = ControlMarginsPage()
    qtbot.addWidget(page)
    page.set_scenario(load_scenario(_TEMPLATES / "07_attitude_pointing_with_adcs_hardware.json"))
    page.max_gain_spin.setValue(4.0)
    page.run_test()
    page.wait_for_worker()
    qtbot.waitUntil(lambda: page._worker is None, timeout=60000)
    assert page.result is not None
    text = _copied(qtbot, page.copy_script_button)
    assert "max_gain=4.0" in text
    printed = _printed(text, tmp_path)
    assert printed["Gain margin [-]"] == repr(page.result.gain_margin)
    assert printed["Low gain margin [-]"] == repr(page.result.low_gain_margin)
    assert printed["Delay margin [steps]"] == repr(page.result.delay_margin_steps)


@pytest.mark.slow
def test_the_copied_controller_test_script_gives_the_pages_figures(qtbot, tmp_path):
    """The controller test page's script, with the turn changed, prints the
    final error of each controller that the page shows."""
    from spacemissionstudio.gui.controller_test_page import ControllerTestPage
    from spacemissionstudio.schema import load_scenario

    page = ControllerTestPage()
    qtbot.addWidget(page)
    page.set_scenario(load_scenario(_TEMPLATES / "07_attitude_pointing_with_adcs_hardware.json"))
    page.turn_spin.setValue(20.0)
    page.length_spin.setValue(120.0)
    page.run_test()
    page.wait_for_worker()
    qtbot.waitUntil(lambda: page._worker is None, timeout=60000)
    assert page.result is not None and len(page.result.runs) == 2
    text = _copied(qtbot, page.copy_script_button)
    assert "turn_deg=20.0" in text
    printed = _printed(text, tmp_path)
    for run in page.result.runs:
        assert printed[f"{run.label}, final error [deg]"] == repr(run.final_deg)
        assert printed[f"{run.label}, settling time [s]"] == repr(run.settling_s)


def test_the_copied_plan_script_gives_the_pages_plan(qtbot, tmp_path):
    """The plan page's script prints the number of activities planned and
    of requests not placed that the page shows; after an edit of the plan
    the button is off (the script gives the plan as scheduled)."""
    from spacemissionstudio.gui.plan_widget import PlanWidget

    pytest.importorskip("Basilisk")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import operations_fixtures

    scenario = operations_fixtures.scenario(horizon={"start_utc": "2030-01-01T08:30:00Z",
                                                     "end_utc": "2030-01-01T20:30:00Z"})
    page = PlanWidget()
    qtbot.addWidget(page)
    page.set_scenario_provider(lambda: scenario)
    assert not page.copy_script_button.isEnabled()
    page.make_plan()
    qtbot.waitUntil(lambda: page.plan is not None and page._worker is None, timeout=120000)
    text = _copied(qtbot, page.copy_script_button)
    assert "found = api.plan_schedule(scenario)" in text
    printed = _printed(text, tmp_path)
    assert int(printed["Activities planned"]) == len(page.plan.activities) > 0
    assert int(printed["Requests not placed"]) == len(page.plan.unscheduled)
    page._set_plan(page.plan)  # as an edit of the plan shown does
    assert not page.copy_script_button.isEnabled()


def _pages_with_the_button():
    from spacemissionstudio.gui.budget_widget import BudgetWidget
    from spacemissionstudio.gui.compare_widget import CompareWidget
    from spacemissionstudio.gui.control_margins_page import ControlMarginsPage
    from spacemissionstudio.gui.controller_test_page import ControllerTestPage
    from spacemissionstudio.gui.design_checks_widget import DesignChecksWidget
    from spacemissionstudio.gui.lifetime_widget import LifetimeWidget
    from spacemissionstudio.gui.link_budget_window import LinkBudgetPage
    from spacemissionstudio.gui.model_analyses_widget import ModelAnalysesWidget
    from spacemissionstudio.gui.monte_carlo_results_widget import MonteCarloResultsWidget
    from spacemissionstudio.gui.plan_widget import PlanWidget
    from spacemissionstudio.gui.reentry_section import ReentrySection
    from spacemissionstudio.gui.thermal_widget import ThermalWidget

    lifetime = LifetimeWidget()
    return [("lifetime", lifetime), ("lifetime_sweep", lifetime.sweep_section), ("budget", BudgetWidget()),
            ("link budget", LinkBudgetPage()), ("design checks", DesignChecksWidget()),
            ("reentry", ReentrySection()), ("thermal", ThermalWidget()), ("model analyses", ModelAnalysesWidget()),
            ("control margins", ControlMarginsPage()),
            ("controller test", ControllerTestPage()), ("plan", PlanWidget()), ("compare", CompareWidget()),
            ("monte carlo", MonteCarloResultsWidget())]


def _layout_holding(layout, widget):
    """The layout under ``layout`` that holds ``widget`` itself."""
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item.widget() is widget:
            return layout
        if item.layout() is not None:
            found = _layout_holding(item.layout(), widget)
            if found is not None:
                return found
    return None


def test_the_button_makes_no_page_wider_and_goes_below_its_row_when_narrow(app_look, qtbot):
    """The button adds nothing to a page's least width (the visual comfort
    rule: no page wider than before at 1280 x 720 and 150 %); on a page
    too narrow for the row and the button, the button sits whole below
    the row, inside the page (decision TR-134)."""
    for name, page in _pages_with_the_button():
        top = page if page.parent() is None else page.window()
        qtbot.addWidget(top)
        found = page.copy_script_button
        row = _layout_holding(found.parentWidget().layout(), found)
        assert row is not None, name
        with_button = row.minimumSize().width()
        found.hide()
        row.invalidate()
        without = row.minimumSize().width()
        found.show()
        row.invalidate()
        assert with_button == without, name
        top.show()
        top.resize(max(top.minimumSizeHint().width(), 1), top.height())
        qtbot.waitUntil(lambda page=page: page.isVisible())
        if not found.isVisible():
            continue  # a page that shows its body later (control margins): its width is checked above
        place = found.geometry()
        inside = found.parentWidget().rect()
        assert inside.contains(place), (name, place, inside)
        assert place.width() >= found.sizeHint().width(), name
        top.hide()


def test_the_copied_comparison_script_gives_the_compare_pages_figures(qtbot, tmp_path):
    """The Compare page's script runs both ticked runs again, as they ran,
    and prints each summary figure of the base and the other run and their
    difference, as the page shows them (decision TR-135); with one run
    ticked the button is off and says why."""
    from datetime import datetime

    from spacemissionstudio import api
    from spacemissionstudio.gui.compare_widget import CompareWidget
    from spacemissionstudio.gui.run_history import RunHistory

    pytest.importorskip("Basilisk")
    path = _TEMPLATES / "02_elliptical_orbit_with_perturbations.json"
    scenario = api.load(path)
    scenario.sim_settings.duration_days = 0.05  # [day]
    first = scenario.to_dict(), api.run(scenario)
    scenario.spacecraft[0].orbit.semi_major_axis_km += 50.0  # [km]
    second = scenario.to_dict(), api.run(scenario)
    history = RunHistory(store_root=tmp_path / "runs")
    for minute, (values, result) in enumerate((first, second)):
        history.add(values, result, "2030-01-01T00:00:00", finished=datetime(2026, 12, 26, 9, minute),
                    scenario_path=str(path))
    page = CompareWidget()
    qtbot.addWidget(page)
    page.set_runs(history.runs, history.runs[-1], None, history.store_root)
    page.set_checked([1])
    assert not page.copy_script_button.isEnabled()
    assert "Tick two or more runs" in page.copy_script_button.toolTip()
    page.set_checked([1, 2])
    text = _copied(qtbot, page.copy_script_button)
    assert "found = api.compare(base_scenario, base_result, scenario, result)" in text
    printed = _printed(text, tmp_path)
    base, other = (page._summary(record) for record in page.checked_runs())
    assert base, "the page shows no figures"
    for key, figure in base.items():
        label = f"{figure.label} [{figure.unit}]"
        assert float(printed[f"{label}, Run 1"]) == pytest.approx(figure.value, rel=1e-9, abs=1e-12), key
        if key in other:
            assert float(printed[f"{label}, Run 2"]) == pytest.approx(other[key].value, rel=1e-9, abs=1e-12), key


def test_the_copied_monte_carlo_script_gives_the_batchs_spreads(qtbot, tmp_path):
    """The Monte Carlo page's script runs the batch of the open scenario
    again and prints the runs, the failed runs and each spacecraft's
    spreads at the end that the page's tiles show (decision TR-135);
    with another scenario open the button is off and says why."""
    from spacemissionstudio import api
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.gui.monte_carlo_results_widget import MonteCarloResultsWidget

    pytest.importorskip("Basilisk")
    scenario = api.load(_TEMPLATES / "25_monte_carlo_orbit_and_drag_dispersions.json")
    scenario.sim_settings.duration_days = 0.01  # [day]
    scenario.monte_carlo.num_runs, scenario.monte_carlo.thread_count = 2, 1
    api.monte_carlo(scenario, tmp_path / "mc")
    page = MonteCarloResultsWidget()
    qtbot.addWidget(page)
    assert page.load_folder(tmp_path / "mc")
    other = api.load(_TEMPLATES / "25_monte_carlo_orbit_and_drag_dispersions.json")
    page.compare_with_scenario(other)
    assert not page.copy_script_button.isEnabled()
    assert "not this batch's" in page.copy_script_button.toolTip()
    page.compare_with_scenario(scenario)
    text = _copied(qtbot, page.copy_script_button)
    assert "    found = api.monte_carlo(scenario, archive_dir=tempfile.mkdtemp(" in text
    printed = _printed(text, tmp_path)
    batch = page.batch
    assert int(printed["Runs"]) == len(batch.runs)
    assert int(printed["Failed"]) == len(batch.failed)
    spread = mcr.final_spread(batch, batch.items[0])
    assert float(printed["Along-track spread, end [m]"]) == pytest.approx(spread.along_track_m, rel=1e-9)
    assert float(printed["Radial spread, end [m]"]) == pytest.approx(spread.radial_m, rel=1e-9)
    assert float(printed["Altitude, end, lowest [m]"]) == pytest.approx(spread.altitude_min_m, rel=1e-9)
