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
"""The Spacecraft model area (workspaces review 2026-12, slice M-2): the
3D model editor as pages of the main window. It is the window's editor,
embedded: one per spacecraft, owned by the spacecraft list, applied with
"Apply to <spacecraft>" as OK applies the window, and movable to a window
of its own and back with its edits."""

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


@pytest.fixture
def asked(monkeypatch):
    """Every question is answered Discard; the titles asked are kept."""
    from PySide6.QtWidgets import QMessageBox

    titles = []

    def question(_parent, title, *_args, **_kwargs):
        titles.append(title)
        return QMessageBox.StandardButton.Discard

    monkeypatch.setattr(QMessageBox, "question", staticmethod(question))
    return titles


def _window(qtbot, template: str | None = "22_starter_first_leo_satellite.json"):
    from spacemissionstudio.gui.main_window import MainWindow

    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.show()
    if template is not None:
        assert window.open_path(_TEMPLATES / template)
    return window


@pytest.fixture
def window(qtbot, asked):
    """A shown main window with template 22 (one spacecraft, a stock model)."""
    return _window(qtbot)


def _open_area(qtbot, window):
    """Show the Spacecraft model area at Parts (it opens at its Overview,
    slice M-1) and wait for its editor."""
    window.shell.rail.buttons["model"].click()
    workspace = window.model_workspace
    workspace.show_parts()
    qtbot.waitUntil(lambda: workspace.editor() is not None)
    return workspace, workspace.editor()


def _titles(workspace) -> list[str]:
    tree = workspace.tree
    return [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]


def test_the_area_lists_parts_and_each_tab_of_the_editor(qtbot, window):
    """The area is on the rail after Results, Ctrl+5 (Budgets' key until X-1); its list has Parts and one
    page per tab of the editor, named as the tabs are; showing it opens
    the spacecraft's editor in the page, owned by the spacecraft list like
    the window's, and the breadcrumbs name the page."""
    from spacemissionstudio.gui.model_editor_dialog import TAB_TITLES

    rail = window.shell.rail
    order = [area.id for area in window.shell.page_areas()]  # rail order
    assert order.index("model") == order.index("results") + 1 and "model" in rail.buttons
    assert window.commands["go.model"].action.shortcut().toString() == "Ctrl+5"
    workspace, editor = _open_area(qtbot, window)
    assert window.shell.current_area() == "model"
    assert _titles(workspace) == ["Overview", "Parts", *TAB_TITLES, "Mass and drag", "Equipment list", "Mass budget",
                                  "Design checks", "Results"]
    tabs = editor.bottom_tabs
    assert [tabs.tabText(i) for i in range(tabs.count())] == list(TAB_TITLES)
    assert not editor.isWindow() and workspace.editor_page.isAncestorOf(editor)
    assert window.scenario_editor.spacecraft_list.model_editors() == [editor]
    assert window.top_bar.breadcrumb_label.text() == "Spacecraft model › Parts"


def test_parts_gives_the_tabs_height_and_a_tab_page_shows_its_tab(qtbot, window):
    """On Parts the editor's tabs are out of the way; a tab's page shows
    that tab under the view, without the tab bar (the list names it), and
    a tab picked in the editor moves the list."""
    workspace, editor = _open_area(qtbot, window)
    workspace.show_parts()
    assert not editor.bottom_tabs.isVisible()
    workspace.show_tab("Stowed")
    assert editor.bottom_tabs.isVisible() and not editor.bottom_tabs.tabBar().isVisible()
    assert editor.bottom_tabs.tabText(editor.bottom_tabs.currentIndex()) == "Stowed"
    editor.bottom_tabs.setCurrentIndex(editor.bottom_tabs.count() - 1)
    assert workspace.tree.currentItem() is workspace.tab_items["Use"]
    assert window.top_bar.breadcrumb_label.text() == "Spacecraft model › Use"


def test_apply_writes_the_model_and_the_page_shows_the_scenarios_model(qtbot, window):
    """Embedded, OK is "Apply to <spacecraft>" and Cancel "Discard changes";
    Apply writes the edited model into the spacecraft, and the page then
    shows a fresh editor of the model as the scenario has it."""
    spacecraft_list = window.scenario_editor.spacecraft_list
    workspace, editor = _open_area(qtbot, window)
    name = spacecraft_list.to_list()[0].name
    stock = len(spacecraft_list.to_list()[0].model.parts)
    assert editor.apply_button.isVisible() and editor.apply_button.text() == f"Apply to {name}"
    assert editor.discard_button.isVisible() and editor.discard_button.text() == "Discard changes"
    assert editor.pop_out_button.isVisible() and not editor.button_box.isVisible()
    assert editor.applies_label.text().startswith(f"Apply to {name} writes")
    editor.add_part("box")
    editor.apply_button.click()
    assert len(spacecraft_list.to_list()[0].model.parts) == stock + 1
    qtbot.waitUntil(lambda: workspace.editor() is not None and workspace.editor() is not editor)
    assert len(workspace.editor().model().parts) == stock + 1
    assert spacecraft_list.model_editors() == [workspace.editor()]


def test_discard_asks_then_shows_the_scenarios_model(qtbot, window, asked):
    """Discard changes on an edited model asks first, then the page shows
    the model as the scenario has it; nothing is applied."""
    spacecraft_list = window.scenario_editor.spacecraft_list
    workspace, editor = _open_area(qtbot, window)
    stock = len(spacecraft_list.to_list()[0].model.parts)
    editor.add_part("box")
    editor.discard_button.click()
    assert asked == ["Discard the changes?"]
    qtbot.waitUntil(lambda: workspace.editor() is not None and workspace.editor() is not editor)
    assert len(workspace.editor().model().parts) == stock
    assert len(spacecraft_list.to_list()[0].model.parts) == stock


def test_esc_and_enter_do_not_close_the_page(qtbot, window):
    """Embedded, Esc does not discard and Enter in a field does not apply."""
    from PySide6.QtCore import Qt

    workspace, editor = _open_area(qtbot, window)
    editor.add_part("box")
    qtbot.keyClick(editor.parts_list, Qt.Key.Key_Escape)
    qtbot.keyClick(editor.parts_list, Qt.Key.Key_Return)
    assert workspace.editor() is editor and editor.isVisible() and editor.has_changes()


def test_the_editors_keys_work_on_the_page_and_the_windows_elsewhere(qtbot, window):
    """Embedded, Ctrl+Z with the focus in the editor undoes the editor's
    last edit (the main window's Ctrl+Z does not fire with it); with the
    focus in the side list it is the main window's again."""
    from PySide6.QtCore import Qt

    import warnings

    from PySide6.QtWidgets import QApplication

    workspace, editor = _open_area(qtbot, window)
    parts = editor.parts_list.count()
    editor.add_part("box")
    # Qt's own active window, which the shortcut map and the focus need: activateWindow is only a request to
    # the window system, which other test workers' windows can refuse (as in test_keyboard_cursor.py).
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        QApplication.setActiveWindow(window)
    assert QApplication.activeWindow() is window
    editor.parts_list.setFocus()
    qtbot.waitUntil(editor.parts_list.hasFocus)
    undone = []
    window.undo_action.triggered.connect(lambda: undone.append(True))
    qtbot.keyClick(editor.parts_list, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert editor.parts_list.count() == parts and undone == []
    editor.add_part("box")
    workspace.tree.setFocus()
    qtbot.waitUntil(workspace.tree.hasFocus)
    qtbot.keyClick(workspace.tree, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert editor.parts_list.count() == parts + 1


def test_3d_model_brings_the_embedded_editor_back(qtbot, window):
    """Tools › 3D Model... for a spacecraft whose editor is on the pages
    shows the area at Parts, not a second editor or a window."""
    spacecraft_list = window.scenario_editor.spacecraft_list
    workspace, editor = _open_area(qtbot, window)
    workspace.show_tab("Materials")
    window.shell.show_area("scenario")
    window.model_3d_action.trigger()
    assert window.shell.current_area() == "model"
    assert workspace.tree.currentItem() is workspace.parts_item
    assert spacecraft_list.model_editors() == [editor] and not editor.isWindow()


def test_an_editor_moves_between_its_window_and_the_pages_with_its_edits(qtbot, window):
    """A spacecraft whose editor is open in a window says so on the page;
    Move it here brings the same editor, with its edits; Open in own window
    takes it back to a window, with OK and Cancel again."""
    spacecraft_list = window.scenario_editor.spacecraft_list
    editor = spacecraft_list.open_model_editor(0)
    editor.add_part("box")
    assert editor.isWindow()
    window.shell.rail.buttons["model"].click()
    window.model_workspace.show_parts()
    page = window.model_workspace.editor_page
    qtbot.waitUntil(lambda: page.stack.currentWidget() is page.window_state)
    assert "open in a window of its own" in page.window_state.text_label.text()
    page.window_state.button.click()
    assert page.editor() is editor and not editor.isWindow() and editor.has_changes()
    assert spacecraft_list.model_editors() == [editor]
    editor.pop_out_button.click()
    assert editor.isWindow() and editor.isVisible() and editor.has_changes()
    assert page.stack.currentWidget() is page.window_state
    assert editor.button_box.isVisible() and not editor.page_buttons.isVisible()
    assert not editor.pop_out_button.isVisible() and editor.bottom_tabs.tabBar().isVisible()
    assert editor.applies_label.text().startswith("OK applies")
    editor.discard()


def test_each_spacecraft_keeps_its_editor_and_its_edits(qtbot, asked):
    """With several spacecraft the picker chooses the model; an edited
    model stays as it is while another is shown."""
    window = _window(qtbot, "05_formation_flying_phasing.json")
    names = [config.name for config in window.scenario_editor.spacecraft_list.to_list()]
    assert len(names) > 1
    workspace, first = _open_area(qtbot, window)
    page = workspace.editor_page
    assert page.names() == names and page.picked() == names[0]
    first.add_part("box")
    page.pick(names[1])
    qtbot.waitUntil(lambda: workspace.editor() is not None and workspace.editor() is not first)
    assert workspace.editor().spacecraft_name == names[1]
    page.pick(names[0])
    assert workspace.editor() is first and first.has_changes()


def test_replacing_the_scenario_asks_about_an_edited_page_and_closes_it(qtbot, window, monkeypatch):
    """File › New with an edited model on the pages asks first, as about a
    window's: Cancel keeps the scenario and shows the model's page,
    Discard closes the editor with the scenario."""
    from PySide6.QtWidgets import QMessageBox

    answers, titles = [QMessageBox.StandardButton.Cancel], []

    def question(_parent, title, *_args, **_kwargs):
        titles.append(title)
        return answers.pop(0) if answers else QMessageBox.StandardButton.Discard

    monkeypatch.setattr(QMessageBox, "question", staticmethod(question))
    spacecraft_list = window.scenario_editor.spacecraft_list
    workspace, editor = _open_area(qtbot, window)
    editor.add_part("box")
    window.shell.show_area("scenario")
    window.on_new()
    assert titles == ["3D model editor open"]
    assert window.shell.current_area() == "model" and workspace.editor() is editor
    window.on_new()
    assert spacecraft_list.model_editors() == [] or editor not in spacecraft_list.model_editors()
    names = [config.name for config in spacecraft_list.to_list()]
    qtbot.waitUntil(lambda: workspace.editor_page.names() == names)
    assert workspace.editor() is not editor


def test_without_a_spacecraft_the_page_says_how_to_add_one(qtbot, asked):
    """A scenario without spacecraft: the page's empty state, whose button
    opens Scenario › Spacecraft."""
    window = _window(qtbot)
    window.scenario_editor.spacecraft_list.from_list([])
    window.shell.rail.buttons["model"].click()
    page = window.model_workspace.editor_page
    qtbot.waitUntil(lambda: page.stack.currentWidget() is page.empty_state)
    page.empty_state.button.click()
    assert window.shell.current_area() == "scenario"


# -- wave 3: Mass and drag, Results (M-3, M-4) -------------------------------------------------------------------

def test_mass_and_drag_is_the_scenario_forms_own_section(qtbot, window):
    """Mass and drag shows the spacecraft form's own section of that name,
    for the spacecraft picked in the area, and gives it back to the form
    when another area shows."""
    window.shell.rail.buttons["model"].click()
    workspace = window.model_workspace
    workspace.show_mass_and_drag()
    page = workspace.mass_drag_page
    qtbot.waitUntil(lambda: page.form() is not None)
    name = window.scenario_editor.spacecraft_list.to_list()[0].name
    assert page.picked() == name
    assert page.form() is window.scenario_editor.section_form(name, "Mass and drag")
    assert page.holder.indexOf(page.share().widget) >= 0
    form = page.form()
    window.shell.show_area("scenario")
    assert form.tabs.indexOf(page.share().widget) >= 0


def test_the_model_results_are_the_exposure_and_brightness_tables(qtbot, window, monkeypatch):
    """Results: the model analyses' surface exposure and brightness tables,
    fed with the run as the other model analyses views are."""
    workspace = window.model_workspace
    view = workspace.results_view
    assert set(view.groups) == {"surface_exposure", "brightness"}
    assert view in window.model_analyses_views
    fed = []
    monkeypatch.setattr(view, "set_run", lambda scenario, result, base_dir=None: fed.append((scenario, result)))
    window._set_model_analyses_tab(None, None)
    assert fed == [(None, None)]
    window.shell.rail.buttons["model"].click()
    workspace.tree.setCurrentItem(workspace.results_item)
    assert window.top_bar.breadcrumb_label.text() == "Spacecraft model › Results"
