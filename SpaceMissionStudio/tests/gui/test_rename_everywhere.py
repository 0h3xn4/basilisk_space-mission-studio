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
"""A new name typed in a spacecraft's or a ground station's page reaches
everything in the scenario that names it, as the JSON page's rename does
(decision E2E-D7)."""

import copy
import json
from pathlib import Path

import pytest
from controls import press_ok  # OK through its button (audit CQ-10)

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture
def editor(qtbot):
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    widget = ScenarioEditorWidget()
    qtbot.addWidget(widget)
    return widget


def _rename_in_its_page(editor, kind: str, row: int, name: str) -> None:
    nodes = editor._spacecraft_nodes if kind == "spacecraft" else editor._station_nodes
    editor._show_node(nodes, row)
    node = nodes[row]
    node.form.name_edit.setText(name)
    editor.flush_forms()


def _plain(scenario) -> dict:
    return json.loads(json.dumps(scenario.to_dict(), default=str))


@pytest.mark.parametrize("template, kind", [
    ("05_formation_flying_phasing", "spacecraft"),  # the chief of a phasing formation
    ("29_roe_formation_helix", "spacecraft"),  # the chief of a relative orbit
    ("37_monte_carlo_requirements_and_reproducibility", "spacecraft"),  # dispersions and requirements
    ("46_mission_sequence_control_flow", "spacecraft"),  # targets, conditions and reported series
    ("19_sun_pointing_comms_link", "ground_station"),  # the station an antenna points at
    ("23_starter_complete_small_satellite_mission", "ground_station"),  # steps that wait for a pass
])
def test_a_new_name_reaches_everything_that_names_it(editor, template, kind):
    """The page's rename gives the scenario that ``schema.references`` gives."""
    from spacemissionstudio.schema import load_scenario, references

    scenario = load_scenario(next(_TEMPLATES.glob(f"{template[:3]}*.json")))
    editor.from_scenario(scenario)
    wanted = copy.deepcopy(editor.to_scenario())
    if kind == "spacecraft":
        references.rename_spacecraft(wanted, wanted.spacecraft[0].name, "new-name")
    else:
        references.rename_ground_station(wanted, wanted.ground_stations[0].name, "new-name")

    _rename_in_its_page(editor, kind, 0, "new-name")

    renamed = editor.to_scenario()  # it raises while anything names an unknown spacecraft or station
    renamed.validate()
    assert _plain(renamed) == _plain(wanted)


def test_an_edit_that_waits_in_another_page_survives_a_rename(editor):
    """Template 05: the follower's mass is typed, and the chief renamed
    before the follower's page has settled."""
    from spacemissionstudio.schema import load_scenario

    editor.from_scenario(load_scenario(next(_TEMPLATES.glob("05_*.json"))))
    editor.show_spacecraft(1)
    follower = editor._spacecraft_nodes[1].form
    follower.name_edit.setText("wing")
    assert editor._spacecraft_nodes[1].debounce.waiting()
    editor.show_spacecraft(0)
    chief = editor._spacecraft_nodes[0]
    chief.form.name_edit.setText("lead")
    chief.debounce.flush()
    assert [sc.name for sc in editor.to_scenario().spacecraft] == ["lead", "wing"]
    assert editor.to_scenario().spacecraft[1].phasing_keeping.chief_spacecraft == "lead"


def _rename_part(editor, model_editor, old: str, new: str) -> None:
    model_editor.parts_list.setCurrentRow([part.name for part in model_editor._model.parts].index(old))
    model_editor.part_widgets["name"].setText(new)
    model_editor.part_widgets["name"].editingFinished.emit()


def test_a_part_renamed_in_the_3d_model_editor_is_renamed_in_the_thermal_model(editor):
    """Template 48: two parts exchange their names, and one goes through a
    name in between, before OK (E2E-25)."""
    from spacemissionstudio.schema import load_scenario

    editor.from_scenario(load_scenario(next(_TEMPLATES.glob("48_*.json"))))
    before = {node.name: node.parts for node in editor.to_scenario().spacecraft[0].thermal.nodes if node.parts}
    first, second = [parts[0] for parts in before.values()][:2]
    model_editor = editor.spacecraft_list.open_model_editor(0)
    _rename_part(editor, model_editor, first, "between")
    _rename_part(editor, model_editor, second, first)
    _rename_part(editor, model_editor, "between", second)
    assert model_editor.renamed_parts() == {first: second, second: first}
    press_ok(model_editor)
    renamed = editor.to_scenario()
    renamed.validate()
    swap = {first: second, second: first}
    assert {node.name: node.parts for node in renamed.spacecraft[0].thermal.nodes if node.parts} == \
        {name: [swap.get(part, part) for part in parts] for name, parts in before.items()}


def test_a_rename_taken_back_in_the_3d_model_editor_renames_nothing(editor):
    """Undo in the editor takes the kept name back too."""
    from spacemissionstudio.schema import load_scenario

    editor.from_scenario(load_scenario(next(_TEMPLATES.glob("48_*.json"))))
    part = next(node.parts[0] for node in editor.to_scenario().spacecraft[0].thermal.nodes if node.parts)
    model_editor = editor.spacecraft_list.open_model_editor(0)
    _rename_part(editor, model_editor, part, "other")
    model_editor.recompute_now()
    assert model_editor.renamed_parts() == {part: "other"}
    model_editor.undo()
    assert model_editor.renamed_parts() == {}
    model_editor.discard()


def test_contact_studies_follow_a_renamed_part(editor):
    """Template 54: a study names the parts that can touch."""
    from spacemissionstudio.schema import load_scenario

    editor.from_scenario(load_scenario(next(_TEMPLATES.glob("54_*.json"))))
    scenario = editor.to_scenario()
    study = next(item for item in scenario.contact_studies if item.parts_1)
    docking = next((item for item in scenario.dockings if item.name == study.docking), None)
    owner = docking.spacecraft_1 if docking is not None else study.spacecraft
    row = [sc.name for sc in scenario.spacecraft].index(owner)
    model_editor = editor.spacecraft_list.open_model_editor(row)
    _rename_part(editor, model_editor, study.parts_1[0], "new-part")
    press_ok(model_editor)
    after = next(item for item in editor.to_scenario().contact_studies if item.name == study.name)
    assert after.parts_1 == ["new-part", *study.parts_1[1:]]


def test_the_path_in_the_top_bar_follows_a_new_name(qtbot, tmp_path, monkeypatch):
    """Scenario › Spacecraft › sat-1 › Orbit kept the old name until another
    page was opened (E2E-26)."""
    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.open_path(next(_TEMPLATES.glob("46_*.json")))
    _rename_in_its_page(window.scenario_editor, "spacecraft", 0, "new-name")
    assert "› new-name" in window.top_bar.breadcrumb_label.text()
    window._mark_clean()
