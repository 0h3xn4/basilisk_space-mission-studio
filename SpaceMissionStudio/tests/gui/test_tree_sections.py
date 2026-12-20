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
"""A spacecraft's tabs as nodes of the scenario tree (docs/ux-audit.md
U-01, iteration 6a): one node per tab of the spacecraft editor under the
spacecraft, the tree and the form kept on the same tab, and a tab's count
of the problems about its fields."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_ORBIT_ONLY_TABS = ["Orbit", "Orbit control and propulsion", "Mass and drag", "Navigation", "Power", "Communications",
                    "3D model", "Thermal model"]


@pytest.fixture(autouse=True)
def _isolated_autosave(tmp_path, monkeypatch):
    """Keep the window's autosave away from the real home directory."""
    from spacemissionstudio.gui import autosave

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")


@pytest.fixture
def window(qtbot, monkeypatch):
    """A main window with template 22 (orbit only, one spacecraft) open."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    assert w.open_path(_TEMPLATES / "22_starter_first_leo_satellite.json")
    return w


def _sections(editor, row=0):
    return editor.page_tree.sections(editor._spacecraft_nodes[row].item)


def _titles(editor, row=0):
    return [editor.page_tree.section_key(item) for item in _sections(editor, row)]


def test_a_spacecraft_has_a_node_per_tab_of_its_mode(window):
    """Orbit only: the eight tabs without attitude, in the editor's order;
    full attitude adds Attitude and Sensors and actuators. The
    nodes are there before the form is built."""
    from spacemissionstudio.gui.spacecraft_editor import TAB_TITLES

    editor = window.scenario_editor
    assert editor._spacecraft_nodes[0].form is None and _titles(editor) == _ORBIT_ONLY_TABS
    editor.simulation_mode_combo.setCurrentIndex(editor.simulation_mode_combo.findData("full_attitude"))
    assert _titles(editor) == list(TAB_TITLES)


def test_the_tree_lists_the_tabs_the_editor_shows(qtbot):
    """The tree's sections are the dialog's visible tabs, in order, in
    both modes (the tree builds them before the form)."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog, tab_titles

    for mode in ("orbit_only", "full_attitude"):
        dialog = SpacecraftEditorDialog(simulation_mode=mode)
        qtbot.addWidget(dialog)
        tabs = dialog.tabs
        assert [tabs.tabText(i) for i in range(tabs.count()) if tabs.isTabVisible(i)] == tab_titles(mode)


def test_a_tab_node_shows_its_tab_without_a_tab_bar(window):
    """Opening the spacecraft goes to Orbit; another node shows
    its tab; the form has no tab bar of its own in the tree."""
    editor = window.scenario_editor
    tree = editor.page_tree
    tree.tree.setCurrentItem(editor._spacecraft_nodes[0].item)
    form = editor._spacecraft_nodes[0].form
    assert tree.tree.currentItem() is _sections(editor)[0] and form.tabs.tabText(form.tabs.currentIndex()) == "Orbit"
    assert not form.tabs.tabBar().isVisibleTo(form)
    tree.show_section(editor._spacecraft_nodes[0].item, "Orbit control and propulsion")
    assert form.tabs.tabText(form.tabs.currentIndex()) == "Orbit control and propulsion"
    assert tree.current_page() is editor._spacecraft_nodes[0].holder


def test_a_problem_in_another_tab_moves_the_tree_there(window):
    """Problems opens a field on another tab: the form shows the tab and
    the tree selects its node."""
    editor = window.scenario_editor
    editor.show_spacecraft_problem("my-sat", "propellant_budget", "propellant_budget: not finite")
    form = editor._spacecraft_nodes[0].form
    assert form.tabs.tabText(form.tabs.currentIndex()) == "Orbit control and propulsion"
    assert editor.page_tree.section_key(editor.page_tree.tree.currentItem()) == "Orbit control and propulsion"


def test_a_tab_counts_the_problems_about_its_fields(window):
    """An empty name counts on the spacecraft and on Orbit, where
    the name is, in the error colour."""
    from spacemissionstudio.gui.theme import PALETTE

    editor = window.scenario_editor
    editor.show_spacecraft(0)
    form = editor._spacecraft_nodes[0].form
    form.name_edit.setText("")
    editor.flush_forms()
    orbit = _sections(editor)[0]
    assert orbit.text(0) == "Orbit (1)" and editor._spacecraft_nodes[0].item.text(0) == "my-sat (1)"
    assert orbit.foreground(0).color().name().upper() == PALETTE["danger_text"]
    assert all(item.text(0) == editor.page_tree.section_key(item) for item in _sections(editor)[1:])
    form.name_edit.setText("my-sat")
    editor.flush_forms()
    assert orbit.text(0) == "Orbit"


def test_renaming_keeps_the_tab_shown(window):
    """A rename rebuilds the spacecraft's node; the tree stays on its tab."""
    editor = window.scenario_editor
    editor.show_spacecraft(0)
    editor._spacecraft_nodes[0].form.name_edit.setText("my-sat-2")
    editor.flush_forms()
    assert editor.page_tree.tree.currentItem() is _sections(editor)[0]
    assert editor._spacecraft_nodes[0].item.text(0) == "my-sat-2"


def test_the_palette_goes_to_a_tab(window):
    """The command palette lists each tab of a spacecraft and goes there."""
    entry = next(e for e in window.palette_entries()
                 if e.label == "Go to > Scenario > Spacecraft > my-sat > Orbit control and propulsion")
    window.show_view(window.lifetime_widget)
    entry.run()
    editor = window.scenario_editor
    form = editor._spacecraft_nodes[0].form
    assert window.shell.current_area() == "scenario" and window.current_view() is editor
    assert form.tabs.tabText(form.tabs.currentIndex()) == "Orbit control and propulsion"


def test_a_warning_only_count_is_yellow(window):
    """A plausibility warning (a perigee that re-enters at once) counts on
    the spacecraft and on Spacecraft in the warning colour, not red."""
    from spacemissionstudio.gui.theme import PALETTE

    editor = window.scenario_editor
    editor.show_spacecraft(0)
    form = editor._spacecraft_nodes[0].form
    form.orbit_widget.sma_km.setValue(6378.137 + 100.0)  # [km] a 100 km circular orbit
    editor.flush_forms()
    item, group = editor._spacecraft_nodes[0].item, editor.spacecraft_item
    assert any("re-enters" in text for severity, text in editor.problems if severity == "warning")
    assert item.text(0) == "my-sat (1)" and group.text(0) == "Spacecraft (1)"
    for node in (item, group):
        assert node.foreground(0).color().name().upper() == PALETTE["warning"]
    assert item.toolTip(0) == "1 warning here: see Problems"


def test_a_spacecraft_page_builds_its_first_section_then_the_rest(window, qtbot):
    """The spacecraft's page builds Orbit when first shown and the
    other sections one per event-loop turn after it; orbit-only still hides
    the groups it has no use for, in the sections built later."""
    editor = window.scenario_editor
    editor.page_tree.tree.setCurrentItem(editor._spacecraft_nodes[0].item)
    form = editor._spacecraft_nodes[0].form
    assert [title for title, _build in form._pending_sections][0] == "Mass and drag"
    assert form.tab_page("Orbit").widget().layout() is not None
    assert form.tab_page("Orbit control and propulsion").widget().layout() is None
    qtbot.waitUntil(lambda: not form._pending_sections, timeout=5000)
    assert form.power_group.isHidden() and form.facet_group.isHidden()  # orbit only (template 22)


def test_reading_the_form_early_reads_every_section(window):
    """Reading the form before its other sections are built builds them
    first: the spacecraft read back is the one the scenario has."""
    editor = window.scenario_editor
    editor.page_tree.tree.setCurrentItem(editor._spacecraft_nodes[0].item)
    form = editor._spacecraft_nodes[0].form
    assert form._pending_sections
    assert form.to_dataclass() == editor.spacecraft_list.to_list()[0]
    assert not form._pending_sections


def test_an_edit_in_a_section_built_later_reaches_the_scenario(window, qtbot):
    """A field of a section built after the page was shown is watched like
    the others: its edit settles the form into the scenario."""
    editor = window.scenario_editor
    editor.page_tree.tree.setCurrentItem(editor._spacecraft_nodes[0].item)
    form = editor._spacecraft_nodes[0].form
    qtbot.waitUntil(lambda: not form._pending_sections, timeout=5000)
    form.budget_group.setChecked(True)  # the Orbit control and propulsion section, built after Orbit
    form.budget_group.mission_years.setValue(7.5)  # [year]
    qtbot.waitUntil(lambda: getattr(editor.spacecraft_list.to_list()[0].propellant_budget, "mission_years", None)
                    == 7.5, timeout=5000)
