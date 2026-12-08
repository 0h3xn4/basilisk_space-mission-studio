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
"""How was this computed? on the analysis pages of R1b (gui.analysis_traces;
slices TR-R1b-07 to TR-R1b-10, decision TR-81): each figure of the Design
checks, Model analyses, re-entry and Plan pages opens its trace, and each
number those pages show has the action or a reason (the coverage test of
TR-R1a-17, for these pages)."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _asks(qtbot, widget, page):
    """``widget``'s action: its explanation, sent by the page's signal."""
    from spacemissionstudio.gui import trace_affordance

    assert trace_affordance.has_action(widget)
    with qtbot.waitSignal(page.calculation_requested) as sent:
        assert trace_affordance.request(widget)
    return sent.args[0]


def _at(table, row: int, column: int):
    """Make the table's cell (``row``, ``column`` of its model) the current one."""
    table.view.setCurrentIndex(table.proxy.mapFromSource(table.model.index(row, column)))


# -- Design checks (TR-R1b-07) ----------------------------------------------------------------------------------

def _design_page(qtbot):
    """Template 28 with a camera that a panel blocks, a thruster with a
    plume on a panel's edge, a full fuel tank, folded panels and a launcher
    envelope with a mass limit: every table and sheet of the page shows."""
    from spacemissionstudio.analyses import design_checks
    from spacemissionstudio.gui.design_checks_widget import DesignChecksWidget
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.schema.scenario import (
        FuelTankConfig,
        LauncherConfig,
        MassBudgetConfig,
        MountConfig,
        MountedEquipmentConfig,
        PartPoseConfig,
    )

    path = _TEMPLATES / "28_octagonal_bus_3d_model.json"
    scenario = load_scenario(path)
    sc = scenario.spacecraft[0]
    sc.model.equipment.append(MountedEquipmentConfig("camera", "camera", MountConfig(
        position_m=[0.0, 1.7, 1.0], boresight=[0.0, 0.0, -1.0], field_of_view_deg=40.0)))  # [m], [deg]
    sc.model.equipment.append(MountedEquipmentConfig("orbit thruster", "thruster", MountConfig(
        position_m=[0.5, 1.7, 0.5], boresight=[0.0, 0.0, 1.0], plume_half_angle_deg=45.0), thrust_n=22.0))
    sc.fuel_tank = FuelTankConfig(50.0, 60.0, [0.0, 0.0, 0.6])  # [kg], [kg], [m]
    sc.model.stowed += [PartPoseConfig("panel +y", [0.0, 0.62, 0.0], [90.0, 0.0, 0.0]),
                        PartPoseConfig("panel -y", [0.0, -0.62, 0.0], [90.0, 0.0, 0.0])]  # [m], [deg]
    sc.model.launcher = LauncherConfig(shape="cylinder", diameter_m=2.0, height_m=3.0, origin_b_m=[0.0, 0.0, -0.7],
                                       source="a test envelope")  # [m]
    sc.model.mass_budget = MassBudgetConfig(system_margin_percent=20.0, mass_limit_kg=500.0,
                                            limit_source="a test limit")  # [%], [kg]
    page = DesignChecksWidget()
    qtbot.addWidget(page)
    page.set_scenario(scenario, path.parent)
    page._show(design_checks.design_checks(sc, base_dir=path.parent))
    return page


def test_a_design_check_cell_or_sheet_row_opens_the_trace_of_its_figure(qtbot):
    """The current cell picks the figure: a field of view's blocked share,
    its standard error or a part's share; a thruster's torque at the end of
    life or its arm's movement; a plume; a mass line's growth; a part out
    of the envelope. The sheets' rows open the totals and the launcher's
    figures. Each explanation holds the report's other traces."""
    page = _design_page(qtbot)
    report = page.report
    traces = report.traces
    _at(page.fov_table, 0, 3)
    first = report.fov.obstructions[0]
    key = f"fov/{first.item}/{first.configuration}/"
    explanation = _asks(qtbot, page.fov_table.view, page)
    assert explanation.traces[0] is traces[key + "blocked"] and explanation.title == f"Design checks: {report.spacecraft}"
    assert len(explanation.traces) == len(traces)
    _at(page.fov_table, 0, 4)
    assert _asks(qtbot, page.fov_table.view, page).traces[0] is traces[key + "standard_error"]
    _at(page.thruster_table, 0, 3)
    name = report.authority.columns[0].name
    assert _asks(qtbot, page.thruster_table.view, page).traces[0] is traces[f"thruster/{name}/torque_eol"]
    _at(page.thruster_table, 0, 4)
    assert _asks(qtbot, page.thruster_table.view, page).traces[0] is traces[f"thruster/{name}/arm_change"]
    _at(page.plume_table, 0, 2)
    assert _asks(qtbot, page.plume_table.view, page).traces[0] is traces["plume/orbit thruster/blocked"]
    _at(page.mass_table, 0, 4)
    assert _asks(qtbot, page.mass_table.view, page).traces[0] is report.mass.traces["line/0/growth_percent"]
    _at(page.launcher_table, 0, 1)
    part = report.launcher.protrusions[0].part
    assert _asks(qtbot, page.launcher_table.view, page).traces[0] is traces[f"launcher/part/{part}/outside"]
    launch = _asks(qtbot, page.mass_sheet.value_label("= Launch mass"), page)
    assert launch.traces[0] is report.mass.traces["launch_mass"]
    height = _asks(qtbot, page.launcher_sheet.value_label("Centre of mass above the separation plane"), page)
    assert height.traces[0] is traces["launcher/com_height"]


# -- Model analyses (TR-R1b-08) -----------------------------------------------------------------------------------

def _model_analyses_page(qtbot):
    """The synthetic run of ``test_run_analyses`` with every table, shown
    on Results › Model Analyses."""
    from types import SimpleNamespace

    from test_run_analyses import _analysed_run

    from spacemissionstudio.gui.model_analyses_widget import ModelAnalysesWidget

    result, sc = _analysed_run()
    page = ModelAnalysesWidget()
    qtbot.addWidget(page)
    page.set_run(SimpleNamespace(spacecraft=[sc]), result)
    return page


def test_a_model_analysis_cell_opens_the_trace_of_its_figure(qtbot):
    """A table's current cell picks its figure (a torque's mean, a
    blinding's minutes, a face's sun hours); a cell of the momentum table
    opens the momentum needed or held about its axis; the largest momentum
    opens its own."""
    page = _model_analyses_page(qtbot)
    traces = page.report.traces
    table = page.tables["disturbance_torques"]
    _at(table, 0, 2)
    source = list(page.report.disturbances.sources)[0]
    explanation = _asks(qtbot, table.view, page)
    assert explanation.traces[0] is traces[f"disturbance/{source}/mean"]
    assert explanation.title == "Model analyses: sc" and len(explanation.traces) == len(traces)
    _at(table, 0, 0)
    assert _asks(qtbot, table.view, page).traces[0] is traces[f"disturbance/{source}/max"]
    _at(page.tables["blinding"], 0, 2)
    assert _asks(qtbot, page.tables["blinding"].view, page).traces[0] is traces["blinding/st/minutes"]
    exposure = page.tables["surface_exposure"]
    row = next(r for r in range(exposure.row_count()) if exposure.model.text(r, 0) == "bus: +x")
    _at(exposure, row, 2)
    assert _asks(qtbot, exposure.view, page).traces[0] is traces["exposure/bus: +x/sun_hours"]
    cell = page.momentum_table.grid.itemAtPosition(1, 3).widget()
    assert _asks(qtbot, cell, page).traces[0] is traces["momentum/needed/z"]
    cell = page.momentum_table.grid.itemAtPosition(2, 1).widget()
    assert _asks(qtbot, cell, page).traces[0] is traces["momentum/wheels/x"]
    largest = page.momentum_sheet.value_label("Largest over the run")
    assert _asks(qtbot, largest, page).traces[0] is traces["momentum/max"]


def test_the_window_shows_a_design_checks_trace(qtbot, monkeypatch, tmp_path):
    """The window opens the Design checks page's explanation in the Trace
    panel."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.engine.trace import Trace
    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.calculation_panel import Explanation
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    trace = Trace("Figure", "x", 1.0, "[-]", "x = 1", "SpaceMissionStudio's own")
    pages = [window.design_checks_widget, window.model_analyses_widget]
    for page in pages:
        page.calculation_requested.emit(Explanation("A page: Figure", [trace]))
        assert window.calculation_panel.trace is trace
        window.calculation_panel.explain(Explanation("none", []))


# -- coverage: every number of these pages has the action, or a reason --------------------------------------------

#: Each page, how to show it with numbers, and the tables that must have the action.
CLAIMS = {
    "Design checks": (_design_page, ("fov_table.view", "thruster_table.view", "plume_table.view",
                                     "mass_table.view", "launcher_table.view")),
    "Model analyses": (_model_analyses_page, ("tables.disturbance_torques.view", "tables.blinding.view",
                                              "tables.antenna_obstruction.view", "tables.array_shading.view",
                                              "tables.surface_exposure.view", "tables.brightness.view")),
}

#: A number shown without the action, by page and name, with the reason.
NOT_TRACED = {
    ("Design checks", "Launch mass limit"): "an input (model.mass_budget.mass_limit_kg), not computed: the "
                                            "headroom's trace names it",
    ("Design checks", "6 line(s) without a maturity category carry no growth allowance: bus, panel +y, panel -y, "
                      "dish, star tracker, battery"): "a note, not a number: it starts with a count of lines",
}


def _number_name(page, label) -> str:
    """A number's name: its value sheet's row, else its attribute, else its text."""
    from spacemissionstudio.gui.value_sheet import ValueSheet

    for sheet in page.findChildren(ValueSheet):
        for (row, _value, _unit), shown in zip(sheet.rows, getattr(sheet, "value_labels", [])):
            if shown is label:
                return row
    for attribute, value in vars(page).items():
        if value is label:
            return attribute
    return label.text()


@pytest.mark.parametrize("name", list(CLAIMS))
def test_every_number_of_the_analysis_pages_has_the_action_or_a_reason(qtbot, name):
    """On each page, each label that shows a number, and each table that
    :data:`CLAIMS` names, has "How was this computed?" and gives an
    explanation, or is in :data:`NOT_TRACED` with its reason; each entry of
    NOT_TRACED is still on its page and still without the action."""
    from PySide6.QtWidgets import QLabel
    from test_trace_affordance import _looks_like_a_number

    from spacemissionstudio.gui import trace_affordance

    build, widgets = CLAIMS[name]
    page = build(qtbot)
    for path in widgets:
        widget = page
        for part in path.split("."):
            widget = widget[part] if isinstance(widget, dict) else getattr(widget, part)
        assert trace_affordance.has_action(widget), f"{name}: {path}"
    found, missing = set(), []
    for label in page.findChildren(QLabel):
        if not label.isVisibleTo(page) or not _looks_like_a_number(label.text()):
            continue
        number = _number_name(page, label)
        found.add(number)
        if trace_affordance.owner_of(label) is None:
            if (name, number) not in NOT_TRACED:
                missing.append(f"{number} ({label.text()})")
            continue
        assert (name, number) not in NOT_TRACED, f"{name}: {number} has the action; drop it from NOT_TRACED"
        assert trace_affordance.explanation_for(label) is not None, f"{name}: {number} gives no explanation"
    assert not missing, f"{name}: numbers without the action or a reason: {missing}"
    stale = [number for page_name, number in NOT_TRACED if page_name == name and number not in found]
    assert not stale, f"{name}: NOT_TRACED names numbers the page does not show: {stale}"
