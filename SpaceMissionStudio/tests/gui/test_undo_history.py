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
"""Undo and redo of scenario edits (UX/UI guidelines, "undo and redo")."""

import pytest

from spacemissionstudio.gui.undo_history import ScenarioHistory


def test_undo_and_redo_walk_the_recorded_states():
    """Undo and redo walk the recorded states; an unchanged state is not
    recorded, and a new edit drops what could be redone."""
    history = ScenarioHistory()
    history.reset({"name": "a"})
    assert not history.can_undo()
    assert history.record({"name": "b"}) and history.record({"name": "c"})
    assert history.record({"name": "c"}) is False  # nothing changed
    assert history.undo() == {"name": "b"} and history.undo() == {"name": "a"}
    assert history.undo() is None
    assert history.redo() == {"name": "b"}
    history.record({"name": "d"})  # a new edit drops what could be redone
    assert not history.can_redo() and history.undo() == {"name": "b"}


def test_states_are_copies_and_the_history_is_capped():
    """The history keeps copies, not the caller's dicts, and at most max_steps
    undo steps."""
    history = ScenarioHistory(max_steps=3)
    state = {"list": [1]}
    history.reset(state)
    state["list"].append(2)  # the caller changing its dict does not change the history
    for n in range(5):
        history.record({"n": n})
    steps = 0
    while history.undo() is not None:
        steps += 1
    assert steps == 3


@pytest.fixture
def window(qtbot, monkeypatch):
    """A main window whose close never waits on the unsaved-changes prompt
    (as tests/gui/test_main_window.py: offscreen, nothing would answer it)."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question",
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))

    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    w.on_new()  # the window starts with nothing open (the landing page): New opens a scenario
    return w


def test_the_edit_menu_undoes_and_redoes_scenario_edits(window, qtbot):
    """Each settled edit is one step; undo brings back the earlier
    scenario in the editor, redo the later one."""
    editor = window.scenario_editor
    original = editor.name_edit.text()
    assert not window.undo_action.isEnabled()
    editor.name_edit.setText("first edit")
    window._history_timer.stop()
    window._record_history()  # as the settle timer would
    editor.name_edit.setText("second edit")  # not yet settled: undo records it first
    window.undo_action.trigger()
    assert editor.name_edit.text() == "first edit"
    window.undo_action.trigger()
    assert editor.name_edit.text() == original and not window.undo_action.isEnabled()
    window.redo_action.trigger()
    window.redo_action.trigger()
    assert editor.name_edit.text() == "second edit" and not window.redo_action.isEnabled()
    assert window._dirty


def test_an_unfinished_scenario_is_recorded_and_loading_starts_a_new_history(window):
    """A scenario being built is invalid until it has a spacecraft; its
    edits are undoable all the same. New starts the history again."""
    editor = window.scenario_editor
    editor.name_edit.setText("")  # an empty name does not validate
    window._history_timer.stop()
    window._record_history()
    assert window.undo_action.isEnabled()
    window.undo_action.trigger()
    assert editor.name_edit.text() != ""
    window._dirty = False
    window.on_new()
    assert not window.undo_action.isEnabled() and not window.redo_action.isEnabled()


def _settle(window) -> None:
    window._history_timer.stop()
    window._record_history()  # as the settle timer would


def _two_spacecraft(window):
    """A scenario with two spacecraft, their forms built; returns the editor."""
    import dataclasses

    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.schema.scenario import load_scenario

    editor = window.scenario_editor
    scenario = load_scenario(sorted(TEMPLATES_DIR.glob("*.json"))[0])
    second = dataclasses.replace(scenario.spacecraft[0], name="second")
    editor.from_scenario(dataclasses.replace(scenario, spacecraft=[*scenario.spacecraft, second]))
    window._history.reset(window._editor_state())
    for node in editor._spacecraft_nodes:
        editor.page_tree.show_page(node.holder)
        node.form.build_sections()
    return editor


def test_undo_keeps_the_forms_it_does_not_change(window):
    """RESP-5: undo and redo of the scenario's name keep the live
    Environment and spacecraft forms (building them again took most of the
    time of an undo)."""
    editor = _two_spacecraft(window)
    environment = editor._environment_form
    forms = [node.form for node in editor._spacecraft_nodes]
    before = editor.name_edit.text()
    editor.name_edit.setText("renamed")
    _settle(window)
    window.undo_action.trigger()
    assert editor.name_edit.text() == before
    window.redo_action.trigger()
    assert editor.name_edit.text() == "renamed"
    assert editor._environment_form is environment
    assert [node.form for node in editor._spacecraft_nodes] == forms


def test_undo_builds_the_form_of_what_it_changes(window):
    """RESP-5: undo of one spacecraft's mass shows the old mass in its
    form, and keeps the other spacecraft's form. Undo of a spacecraft's
    name builds every form again: the others list the names."""
    editor = _two_spacecraft(window)
    first, second = editor._spacecraft_nodes
    kept, mass = second.form, first.form.dry_mass_kg.value()
    first.form.dry_mass_kg.setValue(mass + 5.0)
    first.debounce.flush()
    _settle(window)
    assert editor.to_scenario().spacecraft[0].dry_mass_kg == mass + 5.0
    window.undo_action.trigger()
    editor.page_tree.show_page(first.holder)
    assert first.form.dry_mass_kg.value() == mass and editor.to_scenario().spacecraft[0].dry_mass_kg == mass
    assert second.form is kept

    first.form.name_edit.setText("other")
    first.debounce.flush()
    _settle(window)
    assert editor.spacecraft_list.to_list()[0].name == "other"
    window.undo_action.trigger()
    assert editor.spacecraft_list.to_list()[0].name != "other"
    assert editor._spacecraft_nodes[1].form is not kept


def test_undo_builds_a_form_with_a_wrong_entry_again(window):
    """RESP-5: a form that shows something its config does not hold (here
    an edit that is not applied yet) is not kept: undo shows the scenario's
    value, as before."""
    editor = _two_spacecraft(window)
    node = editor._spacecraft_nodes[1]
    kept, mass = node.form, node.form.dry_mass_kg.value()
    editor.name_edit.setText("renamed")
    _settle(window)
    state = window._history.undo()
    node.form.dry_mass_kg.setValue(mass + 5.0)
    assert node.debounce.waiting()
    window._restore_history(state, "Undone.")
    editor.page_tree.show_page(node.holder)
    assert node.form is not kept and node.form.dry_mass_kg.value() == mass
