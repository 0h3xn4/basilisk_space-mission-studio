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
"""Tests for gui.scenario_explainer_widget.ScenarioExplainerWidget."""

import pytest

pytestmark = pytest.mark.requires_gui


def _rich_scenario():
    from spacemissionstudio.schema.scenario import (
        OrbitIC,
        PhasingKeepingConfig,
        Scenario,
        SpacecraftConfig,
        StationKeepingConfig,
    )

    chief = SpacecraftConfig(
        name="chief-1",
        orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.001,
                       inclination_deg=97.59, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0),
        station_keeping=StationKeepingConfig(target_altitude_km=550.0, deadband_km=15.0, thrust_n=0.05,
                                              isp_s=1500.0, propellant_kg=5.0),
        enable_drag=True,
    )
    follower = SpacecraftConfig(
        name="follower-1",
        orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.001,
                       inclination_deg=97.59, raan_deg=0.0, arg_periapsis_deg=0.0,
                       anomaly_type="mean", mean_anomaly_deg=0.413509),
        station_keeping=StationKeepingConfig(target_altitude_km=550.0, deadband_km=15.0, thrust_n=0.05,
                                              isp_s=1500.0, propellant_kg=5.0),
        phasing_keeping=PhasingKeepingConfig(chief_spacecraft="chief-1", target_separation_km=[50.0]),
    )
    return Scenario(name="formation test", epoch_utc="2030-01-01T00:00:00", spacecraft=[chief, follower])


def _trivial_scenario():
    from spacemissionstudio.schema.scenario import OrbitIC, Scenario, SpacecraftConfig

    return Scenario(
        name="trivial", epoch_utc="2030-01-01T00:00:00",
        spacecraft=[SpacecraftConfig(name="sat-1", orbit=OrbitIC(
            type="classical_elements", semi_major_axis_km=7000.0, eccentricity=0.001,
            inclination_deg=51.6, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0))],
    )


def test_none_scenario_shows_placeholder_without_raising(qtbot):
    """Without a scenario, the Explain page shows its placeholder and nothing
    else."""
    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget

    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(None)
    assert not widget._placeholder_label.isHidden()
    assert widget._headline_label.isHidden()
    assert widget._tiles_row.count() == 0
    assert widget._table.isHidden()


def test_rich_scenario_renders_tiles_badges_and_table(qtbot):
    """A two-spacecraft formation shows its headline, tiles, sections and a
    two-row table."""
    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget

    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(_rich_scenario())

    assert widget._placeholder_label.isHidden()
    assert not widget._headline_label.isHidden()
    assert widget._headline_label.text() == "formation test"
    # tiles_row ends with a stretch item, so count > 0 is the real signal
    assert widget._tiles_row.count() > 0
    assert widget._sections_layout.count() > 0
    assert not widget._table.isHidden()
    assert widget._table.rowCount() == 2


def test_rich_scenario_renders_a_formation_diagram(qtbot):
    """A formation shows one formation diagram with a size."""
    from spacemissionstudio.gui.formation_diagram_widget import FormationDiagramWidget
    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget

    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(_rich_scenario())

    diagrams = widget.findChildren(FormationDiagramWidget)
    assert len(diagrams) == 1
    assert diagrams[0].height() > 0  # it was actually given a diagram, not left empty


def test_trivial_scenario_has_no_formation_diagram(qtbot):
    """A single spacecraft shows no formation diagram."""
    from spacemissionstudio.gui.formation_diagram_widget import FormationDiagramWidget
    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget

    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(_trivial_scenario())

    assert widget.findChildren(FormationDiagramWidget) == []


def test_switching_from_rich_to_trivial_removes_the_formation_diagram(qtbot):
    """Switching to a single spacecraft removes the formation diagram."""
    from spacemissionstudio.gui.formation_diagram_widget import FormationDiagramWidget
    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget

    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(_rich_scenario())
    assert len(widget.findChildren(FormationDiagramWidget)) == 1

    widget.set_scenario(_trivial_scenario())
    qtbot.wait(10)  # deleteLater() is deferred to the next event loop pass, not immediate
    assert widget.findChildren(FormationDiagramWidget) == []


def test_trivial_scenario_renders_no_table_and_fewer_badges_than_rich(qtbot):
    """A single spacecraft shows no table and no more sections than a
    formation."""
    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget

    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)

    widget.set_scenario(_trivial_scenario())
    assert widget._table.isHidden()
    trivial_sections = widget._sections_layout.count()

    widget.set_scenario(_rich_scenario())
    rich_sections = widget._sections_layout.count()
    assert not widget._table.isHidden()

    assert rich_sections >= trivial_sections


def test_switching_between_scenarios_clears_previous_table(qtbot):
    """Switching to a single spacecraft empties and hides the table."""
    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget

    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(_rich_scenario())
    assert widget._table.rowCount() == 2

    widget.set_scenario(_trivial_scenario())
    assert widget._table.rowCount() == 0
    assert widget._table.isHidden()


def test_set_scenario_none_after_rich_hides_everything(qtbot):
    """Clearing the scenario after a formation brings back the placeholder
    alone."""
    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget

    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(_rich_scenario())
    widget.set_scenario(None)
    assert not widget._placeholder_label.isHidden()
    assert widget._tiles_row.count() == 0
    assert widget._sections_layout.count() == 0
    assert widget._table.isHidden()


def test_table_is_not_cut_off_in_a_narrow_pane(qtbot):
    """In a narrow pane the table scrolls sideways; its height must then
    include the scroll bar, or the last row is hidden behind it."""
    from pathlib import Path

    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget
    from spacemissionstudio.schema import load_scenario

    templates = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)
    widget.setFixedSize(420, 760)  # [px] narrow pane, set before the scenario arrives (as in the app)
    widget.show()
    qtbot.waitExposed(widget)
    widget.set_scenario(load_scenario(next(templates.glob("05_*.json"))))
    qtbot.wait(50)  # [ms] let the layout settle
    table = widget._table
    assert table.horizontalScrollBar().isVisible(), "precondition: the pane should be narrower than the table"
    rows_height = sum(table.rowHeight(r) for r in range(table.rowCount()))
    visible = table.viewport().height()
    assert visible >= rows_height, (visible, rows_height)
    assert not table.verticalScrollBar().isVisible()


def test_each_tile_has_how_was_this_computed(qtbot):
    """TR-R1b-13: each tile of Explain (the orbit's three too) has the
    action; its explanation starts with the tile's trace and names the
    spacecraft; the traces are made in the worker with the explanation."""
    from spacemissionstudio.engine.scenario_explainer import tile_traces
    from spacemissionstudio.gui import trace_affordance
    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget
    from spacemissionstudio.schema.scenario import GravityConfig, OrbitIC, Scenario, SpacecraftConfig

    scenario = Scenario(name="Traced", epoch_utc="2030-01-01T00:00:00",
                        spacecraft=[SpacecraftConfig(name="sat-1", orbit=OrbitIC(
                            type="classical_elements", semi_major_axis_km=6878.1366, eccentricity=0.0,
                            inclination_deg=97.4))],
                        gravity=GravityConfig(central_body="earth", central_body_degree=2))
    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)
    asked = []
    widget.calculation_requested.connect(asked.append)
    with qtbot.waitSignal(widget.explained, timeout=10000):
        widget.request(scenario)
    labels = [label for label, _value, _unit in widget.tiles]
    assert labels == ["Spacecraft", "Duration", "Gravity", "Orbit", "Inclination", "Altitude"]
    assert set(widget.tile_traces) == set(tile_traces(scenario))
    for (label, _value, _unit), frame in zip(widget.tiles, widget.tile_frames):
        assert trace_affordance.has_action(frame) and trace_affordance.icon_of(frame) is not None, label
        explanation = trace_affordance.explanation_for(frame)
        assert explanation.traces[0].quantity == label and explanation.title == "Explain: Traced, sat-1"
    altitude = widget.tile_frames[labels.index("Altitude")]
    assert trace_affordance.request(altitude)
    assert asked[-1].traces[0].id == "explain/altitude"
    assert asked[-1].traces[0].value == pytest.approx(500.0, abs=0.01)
    widget.set_scenario(None)
    assert widget.tile_traces == {} and widget.tile_explanation("Altitude") is None


def test_the_simulation_section_shows_after_the_others(qtbot):
    """Explain's Simulation section (TR-R2-18) is the last section: its
    title, a value sheet (integrator, step, recording, tasks), the terms
    not modelled as badges and the note on the module counts; a pipeline
    record of this scenario gives the counts, one of another scenario
    does not."""
    from PySide6.QtWidgets import QLabel

    from spacemissionstudio import output_provenance
    from spacemissionstudio.engine.scenario_explainer import NO_PIPELINE_NOTE
    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget

    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)
    scenario = _trivial_scenario()
    widget.set_scenario(scenario)
    last = widget._sections_layout.itemAt(widget._sections_layout.count() - 1).widget()
    texts = [label.text() for label in last.findChildren(QLabel)]
    assert texts[0] == "Simulation" and "Not modelled" in texts and NO_PIPELINE_NOTE in texts
    assert widget.simulation_sheet.value("Integrator") == "RKF78, adaptive"
    assert widget.simulation_sheet.value("Dynamics step") == "10"
    assert "Drag" in texts and "Solar radiation pressure" in texts
    record = {"spacecraft": ["sat-1"], "tasks": [{"name": "dynTask", "period_s": 10.0}],
              "modules": [{"key": "env", "spacecraft": "", "shared": True},
                          {"key": "sat-1", "spacecraft": "sat-1", "shared": False}]}
    widget.set_pipeline(record, "0" * 64)  # another scenario's
    widget.set_scenario(scenario)
    assert widget.simulation_sheet.value("Modules") == ""
    widget.set_pipeline(record, output_provenance.scenario_sha256(scenario))
    widget.set_scenario(scenario)
    assert widget.simulation_sheet.value("Modules") == "2"
    assert widget.simulation_sheet.value("Modules, sat-1") == "1"
    widget.set_scenario(None)
    assert widget._sections_layout.count() == 0
