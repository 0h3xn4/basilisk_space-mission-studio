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

"""The Environment page's dynamics model (slices TR-R4-01 and TR-R4-03):
the integrator's error tolerances from the project configuration, written
into it, and the force model with a Go to per force and the Not modelled
list, as Explain shows them."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture(autouse=True)
def _no_real_cached_fetch(monkeypatch):
    from spacemissionstudio.engine import spaceweather as sw

    monkeypatch.setattr(sw, "cached_fetch_path", lambda *a, **k: None)


class _Configuration:
    """What the form reads from the Assumptions page: the file and its values."""

    def __init__(self, path):
        self.path = path

    def file_path(self):
        return self.path

    def overrides(self):
        from spacemissionstudio.config import files

        return dict(files.read(self.path).overrides) if self.path is not None else {}


def _dialog(qtbot, integrator="rkf78"):
    from spacemissionstudio.gui.propagation_setup_dialog import PropagationSetupDialog
    from spacemissionstudio.schema.scenario import GravityConfig, SimSettings, SpaceWeatherConfig

    dialog = PropagationSetupDialog(GravityConfig(), SimSettings(integrator=integrator), SpaceWeatherConfig())
    qtbot.addWidget(dialog)
    return dialog


def test_the_tolerances_in_effect_show_for_the_adaptive_integrators(qtbot):
    """rkf78 shows its two tolerances (the defaults without a file, read
    only, with the reason); euler has none; dp87 has its own pair."""
    dialog = _dialog(qtbot)
    assert dialog.tolerance_parameters() == ("dynamics.integrator_relative_tolerance",
                                             "dynamics.integrator_absolute_tolerance")
    assert float(dialog.relative_tolerance_edit.text()) == 1e-10
    assert float(dialog.absolute_tolerance_edit.text()) == 1e-8
    assert not dialog.relative_tolerance_edit.isEnabled()
    assert "Assumptions" in dialog.relative_tolerance_edit.toolTip()
    dialog.integrator_combo.setCurrentText("dp87")
    assert float(dialog.relative_tolerance_edit.text()) == 1e-12
    dialog.integrator_combo.setCurrentText("euler")
    assert dialog.tolerance_parameters() is None
    assert dialog.relative_tolerance_edit.text() == "" and "fixed steps" in dialog.relative_tolerance_edit.toolTip()


def test_a_tolerance_typed_goes_into_the_configuration_file(qtbot, tmp_path):
    """With a configuration file named, a tolerance typed is written into
    it as Assumptions writes it, and the page says so; a value the
    parameter refuses leaves the file as it was and says why."""
    from spacemissionstudio.config import files

    path = files.new_file(tmp_path / "project.yaml")
    dialog = _dialog(qtbot)
    dialog.set_configuration(_Configuration(path))
    edited = []
    dialog.configuration_edited.connect(lambda: edited.append(True))
    assert dialog.relative_tolerance_edit.isEnabled()
    dialog.relative_tolerance_edit.setText("1e-11")
    dialog.relative_tolerance_edit.editingFinished.emit()
    assert edited == [True]
    assert files.read(path).overrides["dynamics.integrator_relative_tolerance"] == 1e-11
    dialog.set_configuration(_Configuration(path))
    assert "project.yaml" in dialog.tolerance_note.text()
    before = path.read_text(encoding="utf-8")
    dialog.absolute_tolerance_edit.setText("1")  # above the parameter's maximum
    dialog.absolute_tolerance_edit.editingFinished.emit()
    assert path.read_text(encoding="utf-8") == before and edited == [True]
    assert float(dialog.absolute_tolerance_edit.text()) == 1e-8


def test_the_force_model_lists_each_force_with_a_go_to(qtbot):
    """The force model's rows are Explain's; a force's Go to asks for the
    field that sets it; without a readable scenario the page says so."""
    from spacemissionstudio.engine.scenario_explainer import ForceTerm

    dialog = _dialog(qtbot)
    assert dialog.force_model_empty.isVisibleTo(dialog) and not dialog.force_table.isVisibleTo(dialog)
    terms = [ForceTerm("All", "Gravity of Earth", "Point mass", "gravity.central_body_degree"),
             ForceTerm("sat-1", "Atmospheric drag", "Off", "spacecraft[sat-1].enable_drag")]
    dialog.set_force_model(terms, ["Atmospheric drag", "General relativity"])
    assert dialog.force_rows() == [term.row() for term in terms]
    assert dialog.not_modelled_list.notes == ["Atmospheric drag", "General relativity"]
    asked = []
    dialog.field_requested.connect(asked.append)
    dialog.force_go_buttons[1].click()
    assert asked == ["spacecraft[sat-1].enable_drag"]


def test_the_environment_page_shows_the_scenarios_force_model_and_goes_to_a_field(qtbot):
    """In the Scenario editor the page shows the loaded scenario's forces,
    as Explain lists them, and Go to opens the spacecraft's drag field."""
    from spacemissionstudio.engine.scenario_explainer import NEVER_MODELLED, force_model
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget
    from spacemissionstudio.schema import load_scenario

    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    scenario = load_scenario(next(_TEMPLATES.glob("01_*.json")))
    editor.from_scenario(scenario)
    form = editor._environment_form
    assert form.force_rows() == [term.row() for term in force_model(scenario)]
    assert all(line in form.not_modelled_list.notes for line in NEVER_MODELLED)
    row = next(i for i, term in enumerate(force_model(scenario)) if term.force == "Atmospheric drag")
    form.force_go_buttons[row].click()
    name = scenario.spacecraft[0].name
    node = next(node for node in editor._spacecraft_nodes if node.config.name == name)
    assert editor.page_tree.current_page() is node.holder


def test_explain_shows_the_force_model_and_what_no_run_models(qtbot):
    """The Simulation section of Explain has the force table and the
    effects no run models, beside the scenario's own Not modelled list."""
    from spacemissionstudio.engine.scenario_explainer import NEVER_MODELLED, simulation_summary
    from spacemissionstudio.gui.scenario_explainer_widget import ScenarioExplainerWidget
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(next(_TEMPLATES.glob("01_*.json")))
    widget = ScenarioExplainerWidget()
    qtbot.addWidget(widget)
    widget._show_simulation(simulation_summary(scenario))
    assert widget.force_table is not None and widget.force_table.rows == simulation_summary(scenario).forces
    assert widget.never_modelled_list.notes == list(NEVER_MODELLED)
