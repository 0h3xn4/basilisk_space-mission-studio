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
"""Thermal is easy to find (thermal review TH-02, TH-03, TH-11; slices
R2a and R3): a Thermal model node under each spacecraft, the reason and
the way out in orbit-only mode, palette commands, Results › Thermal, and
template 20 named for what it holds."""

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture(autouse=True)
def _isolated_autosave(tmp_path, monkeypatch):
    """Keep the window's autosave away from the real home directory."""
    from spacemissionstudio.gui import autosave

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")


def _window(qtbot, monkeypatch, template: str):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(_TEMPLATES / template)
    return window


def _visible_in(widget, page) -> bool:
    return page is widget or page.isAncestorOf(widget)


def test_each_spacecraft_has_a_thermal_model_node_that_shows_the_editor(qtbot, monkeypatch):
    """Template 33: Scenario › Spacecraft › microsat-1 › Thermal model is a
    node of the tree; it shows the thermal model's editor, which is no
    longer at the bottom of the 3D model section (TH-02)."""
    window = _window(qtbot, monkeypatch, "33_microsat_thermal.json")
    editor = window.scenario_editor
    paths = dict(editor.page_tree.paths())
    assert "Spacecraft > microsat-1 > Thermal model" in paths
    window._show_tree_item(paths["Spacecraft > microsat-1 > Thermal model"])
    form = editor._spacecraft_nodes[0].form
    group = form.thermal_group
    assert group.isChecked()
    assert _visible_in(group, form.tab_page("Thermal model"))
    assert not _visible_in(group, form.tab_page("3D model"))
    assert form.tab_of(group) == "Thermal model"
    assert form.to_dataclass().thermal is not None  # the section still gives the spacecraft its model


def test_orbit_only_says_why_thermal_is_off_and_switches_the_mode(qtbot, monkeypatch):
    """Template 22 (orbit only): the Thermal model node is there; its page
    says that thermal needs the attitude, and its button switches the
    scenario to Full attitude, after which the editor shows on the same
    node; Undo brings Orbit only back (TH-03)."""
    window = _window(qtbot, monkeypatch, "22_starter_first_leo_satellite.json")
    editor = window.scenario_editor
    assert editor.simulation_mode_combo.currentData() == "orbit_only"
    assert editor.show_thermal_model("my-sat")
    form = editor._spacecraft_nodes[0].form
    note = form.thermal_needs_attitude
    assert not note.isHidden() and form.thermal_group.isHidden()
    assert "needs the attitude" in note.title_label.text()
    assert note.button.text() == "Switch to Full attitude" and not note.button.isHidden()
    note.button.click()
    qtbot.waitUntil(lambda: editor.simulation_mode_combo.currentData() == "full_attitude", timeout=5000)
    tree = editor.page_tree
    qtbot.waitUntil(lambda: tree.section_key(tree.tree.currentItem()) == "Thermal model", timeout=5000)
    form = editor._spacecraft_nodes[0].form
    qtbot.waitUntil(lambda: form is not None and hasattr(form, "thermal_needs_attitude"), timeout=5000)
    assert form.thermal_needs_attitude.isHidden() and not form.thermal_group.isHidden()
    qtbot.waitUntil(window.undo_action.isEnabled, timeout=5000)
    window.on_undo()
    qtbot.waitUntil(lambda: editor.simulation_mode_combo.currentData() == "orbit_only", timeout=5000)


def test_a_dialog_has_no_switch_button(qtbot):
    """The spacecraft editor as a dialog (no scenario around it) says why
    in orbit-only mode, without a button it could not act on."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    dialog = SpacecraftEditorDialog(simulation_mode="orbit_only")
    qtbot.addWidget(dialog)
    assert not dialog.thermal_needs_attitude.isHidden()
    assert dialog.thermal_needs_attitude.button.isHidden()


def test_the_palette_finds_the_thermal_model_before_the_templates(qtbot, monkeypatch):
    """Ctrl+K "thermal": an entry per spacecraft that opens its thermal
    model, Solve and Results, all before any template; the entry opens
    the thermal model in Thermal › Model (TH-02; thermal coherence TC-07:
    it opened the Scenario area's Thermal model node)."""
    from spacemissionstudio.gui.command_palette import matches

    window = _window(qtbot, monkeypatch, "33_microsat_thermal.json")
    found = [entry.label for entry in matches("thermal", window.palette_entries())]
    for label in ("Thermal > Edit thermal model of microsat-1", "Thermal > Solve Thermal Model",
                  "Thermal > Thermal Results", "Go to > Results > Thermal"):
        assert label in found
    first_template = next(i for i, label in enumerate(found) if label.startswith("Open template >"))
    assert found.index("Thermal > Edit thermal model of microsat-1") < first_template
    entry = next(e for e in window.palette_entries() if e.label == "Thermal > Edit thermal model of microsat-1")
    entry.run()
    assert window.shell.current_area() == "thermal"
    assert window.thermal_workspace.current_page() is window.thermal_workspace.model_page
    assert window.thermal_workspace.editor_form() is window.scenario_editor._spacecraft_nodes[0].form


def test_results_shows_the_thermal_page_too(qtbot, monkeypatch):
    """Results has a Thermal tab before Compare: picking it moves the one
    thermal page there; picking Run › Thermal moves it back (TH-02);
    Thermal Results opens Thermal › Results (thermal coherence TC-07)."""
    window = _window(qtbot, monkeypatch, "33_microsat_thermal.json")
    page = window.thermal_widget
    results, run = window.results_views, window.run_views
    titles = [results.tabText(i) for i in range(results.count())]
    assert titles.index("Thermal") == titles.index("Compare") - 1
    assert run.indexOf(page) >= 0 and results.indexOf(page) < 0
    results.setCurrentIndex(titles.index("Thermal"))
    qtbot.waitUntil(lambda: results.indexOf(page) >= 0, timeout=5000)
    assert run.indexOf(page) < 0 and results.currentWidget() is page
    assert [run.tabText(i) for i in range(run.count())].count("Thermal") == 1
    run.setCurrentIndex([run.tabText(i) for i in range(run.count())].index("Thermal"))
    qtbot.waitUntil(lambda: run.indexOf(page) >= 0, timeout=5000)
    assert results.indexOf(page) < 0
    window.show_thermal_results()
    assert window.thermal_workspace.analysis_holder.currentWidget() is page


def test_the_thermal_page_moves_while_in_its_own_window(qtbot, monkeypatch):
    """With the thermal page in its own window, its placeholder moves
    between Run and Results; Bring back puts the page in the area that
    holds the placeholder."""
    window = _window(qtbot, monkeypatch, "33_microsat_thermal.json")
    page, results = window.thermal_widget, window.results_views
    window.breakouts.detach("thermal")
    placeholder = window.breakouts.placeholder("thermal")
    window.thermal_tab.move_to(results)
    assert results.indexOf(placeholder) >= 0 and window.run_views.indexOf(placeholder) < 0
    window.breakouts.attach("thermal")
    assert results.indexOf(page) >= 0


def test_the_thermal_editor_reads_the_flexible_arrays(qtbot):
    """The thermal editor's spacecraft has its flexible solar arrays, so
    an array node's capacitance can show (R4 follow-up)."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog
    from spacemissionstudio.schema import load_scenario

    config = load_scenario(_TEMPLATES / "34_microsat_flexible_thermal.json").spacecraft[0]
    assert config.solar_arrays
    dialog = SpacecraftEditorDialog(config=config, simulation_mode="full_attitude")
    qtbot.addWidget(dialog)
    target = dialog._thermal_target()
    assert [a.name for a in target.solar_arrays] == [a.name for a in config.solar_arrays]


def test_template_20_is_named_for_what_it_holds():
    """Template 20 has thermal sensors and a wheel motor, no thermal model:
    its name says so and its description points to 33 and 34 (TH-11)."""
    data = json.loads((_TEMPLATES / "20_thermal_simulation.json").read_text(encoding="utf-8"))
    assert data["name"] == "20 - Sensor and wheel-motor temperatures"
    assert data["spacecraft"][0].get("thermal") is None
    assert "templates 33 and 34" in data["description"]


def test_opening_an_area_on_its_thermal_tab_brings_the_page(qtbot, monkeypatch):
    """Run's current tab is Thermal; the page moves to Results; opening
    Run again shows the page there, not an empty stand-in."""
    window = _window(qtbot, monkeypatch, "33_microsat_thermal.json")
    window.show()
    page, run = window.thermal_widget, window.run_views
    window.show_view(page)
    assert run.currentWidget() is page
    window.show_thermal_results()
    assert run.indexOf(page) < 0
    window.shell.show_area("run")
    qtbot.waitUntil(lambda: run.currentWidget() is page, timeout=5000)
    assert page.isVisible()
