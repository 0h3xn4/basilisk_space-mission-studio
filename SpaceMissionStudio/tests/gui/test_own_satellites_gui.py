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
"""The user's own satellites in the app (``gui.satellite_save_dialog``,
``gui.satellite_gallery_dialog``): saved from a spacecraft, found again in
every scenario, renamed and deleted."""

import pytest

from spacemissionstudio.engine import own_satellites as own
from spacemissionstudio.engine import satellite_gallery as gallery

pytestmark = pytest.mark.requires_gui


@pytest.fixture
def editor(qtbot):
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    widget = ScenarioEditorWidget()
    qtbot.addWidget(widget)
    widget.reset_to_default()
    return widget


@pytest.fixture
def answers(monkeypatch):
    """``answers(class name, act)``: a dialog of that class does ``act(dialog)``
    in place of its event loop and gives its result back."""
    from PySide6.QtWidgets import QDialog

    acts = {}
    monkeypatch.setattr(QDialog, "exec", lambda dialog: acts[type(dialog).__name__](dialog) or dialog.result())
    return acts.__setitem__


def _add(editor, answers, key):
    def choose(dialog):
        dialog.choose(key)
        dialog.accept()

    answers("SatelliteGalleryDialog", choose)
    editor.spacecraft_list.choose_satellite_button.click()


def _save(name, kind="", said=None):
    def act(dialog):
        if said is not None:
            said.append((dialog.name_edit.text(), dialog.kind_combo.currentText(), dialog.save_button.text()))
        if name:
            dialog.name_edit.setText(name)
        if kind:
            dialog.kind_combo.setCurrentText(kind)
        dialog.accept()
    return act


def _own(name="My satellite", key="survey-100"):
    made = gallery.new_spacecraft(gallery.BY_KEY[key].variants[0], "s")
    return own.save(made, gallery.Setup(), name, "Science", "Mine.")


def _gallery(qtbot, *args, **kwargs):
    from spacemissionstudio.gui.satellite_gallery_dialog import SatelliteGalleryDialog

    dialog = SatelliteGalleryDialog(*(args or (gallery.Setup(),)), **kwargs)
    qtbot.addWidget(dialog)
    return dialog


def test_a_satellite_saved_in_one_scenario_is_used_in_the_next(editor, answers):
    """Save to gallery... in the Spacecraft list; a new scenario then has
    the satellite first in the gallery, changes included."""
    _add(editor, answers, "earth-observation-150")
    (config,) = editor.spacecraft_list.to_list()
    config.power.battery_capacity_wh = 777.0  # [Wh]
    said = []
    answers("SaveSatelliteDialog", _save("My EO satellite", said=said))
    editor.spacecraft_list.list_widget.setCurrentRow(0)
    before = editor._draft_scenario().to_dict()
    editor.spacecraft_list.save_satellite_button.click()
    assert said == [("earth-observation-150", "Earth observation", "Save")]  # the kind of the satellite it was made of
    assert editor._draft_scenario().to_dict() == before
    editor.reset_to_default()
    assert editor.spacecraft_list.to_list() == []

    def first(dialog):
        assert dialog.satellite().name == "My EO satellite" and dialog.count_label.text() == "46 of 46"
        dialog.accept()

    answers("SatelliteGalleryDialog", first)
    editor.spacecraft_list.choose_satellite_button.click()
    editor.flush_forms()
    scenario = editor.to_scenario()  # raises when it is not valid
    (made,) = scenario.spacecraft
    assert made.name == "my-eo-satellite" and made.power.battery_capacity_wh == 777.0  # [Wh]
    assert scenario.simulation_mode == "full_attitude" and scenario.gravity.third_body_perturbers == ["sun"]
    assert scenario.sim_settings.dynamics_task_rate_s == 1.0  # [s]
    assert scenario.presets[0].preset == "My EO satellite, 150 kg"


def test_an_edited_satellite_replaces_the_one_it_was_made_of(editor, answers):
    """A spacecraft made of one's own satellite offers its name and kind
    again and says that it takes its place; another name makes a second one."""
    _own()
    _add(editor, answers, "own:my-satellite")
    editor.spacecraft_list.list_widget.setCurrentRow(0)
    said = []
    answers("SaveSatelliteDialog", _save("", said=said))
    editor.spacecraft_list.save_satellite_button.click()
    assert said == [("My satellite", "Science", "Replace")] and len(own.listed()[0]) == 1
    answers("SaveSatelliteDialog", _save("My satellite B"))
    editor.spacecraft_list.save_satellite_button.click()
    assert [satellite.name for satellite in own.listed()[0]] == ["My satellite", "My satellite B"]


def test_the_3d_model_page_saves_too_and_a_page_with_a_problem_does_not(editor, answers, qtbot, monkeypatch):
    """The button beside Choose another satellite...; while the page has a
    value that cannot be, the reason is said, since the spacecraft is not what the page shows."""
    from spacemissionstudio.gui import spacecraft_editor

    _add(editor, answers, "survey-100")
    qtbot.waitUntil(lambda: editor._spacecraft_nodes[0].form is not None)
    form = editor._spacecraft_nodes[0].form
    form.build_sections("3D model")
    answers("SaveSatelliteDialog", _save("From the page"))
    form.save_satellite_button.click()
    assert [satellite.name for satellite in own.listed()[0]] == ["From the page"]
    said = []
    monkeypatch.setattr(spacecraft_editor, "report", lambda _parent, text, **_kind: said.append(text))
    form.name_edit.setText("")
    form.save_satellite_button.click()
    assert len(said) == 1 and "name" in said[0] and len(own.listed()[0]) == 1


def test_save_is_off_until_a_spacecraft_is_selected(editor, answers):
    """Hidden in an empty list, off without a selection."""
    button = editor.spacecraft_list.save_satellite_button
    assert button.isHidden()
    _add(editor, answers, "survey-100")
    editor.spacecraft_list.list_widget.setCurrentRow(-1)
    assert not button.isHidden() and not button.isEnabled()


def test_a_name_that_cannot_be_one_and_a_broken_model_keep_save_off(qtbot):
    """An empty name turns the button off; a 3D file that is gone says so."""
    from spacemissionstudio.gui.satellite_save_dialog import SaveSatelliteDialog

    spacecraft = gallery.new_spacecraft(gallery.BY_KEY["cylinder-150"].variants[0], "c")
    dialog = SaveSatelliteDialog(spacecraft, gallery.Setup())
    qtbot.addWidget(dialog)
    assert dialog.save_button.isEnabled() and ("Mass", "150", "kg") in dialog.board_sheet.rows
    dialog.name_edit.setText("  ")
    assert not dialog.save_button.isEnabled()
    spacecraft.model.meshes[0].path = "gone.obj"
    dialog = SaveSatelliteDialog(spacecraft, gallery.Setup())
    qtbot.addWidget(dialog)
    dialog.name_edit.setText("Good name")
    from PySide6.QtWidgets import QLabel

    assert not dialog.save_button.isEnabled()
    assert any("gone.obj" in label.text() for label in dialog.findChildren(QLabel))


def test_a_save_that_fails_says_why_and_keeps_the_dialog(qtbot, monkeypatch):
    """What the user typed is still there to save in another way."""
    from PySide6.QtWidgets import QLabel

    from spacemissionstudio.gui.satellite_save_dialog import SaveSatelliteDialog

    def refuse(*_args, **_kwargs):
        raise own.OwnSatelliteError("the disk is full")

    monkeypatch.setattr(own, "save", refuse)
    dialog = SaveSatelliteDialog(gallery.new_spacecraft(gallery.SATELLITES[0].variants[0], "s"), gallery.Setup())
    qtbot.addWidget(dialog)
    dialog.accept()
    assert dialog.satellite is None and dialog.result() == 0
    assert any("the disk is full" in label.text() for label in dialog.findChildren(QLabel))


def test_the_gallery_lists_ones_own_and_says_how_to_save_one(qtbot):
    """The kind "Your own satellites" has them alone; without any it says where the button is."""
    dialog = _gallery(qtbot)
    dialog.kind_combo.setCurrentText("Your own satellites")
    assert dialog.list_widget.count() == 0 and "Save to gallery..." in dialog.none_label.text()
    dialog.search.setText("x")
    assert dialog.none_label.text() == "No satellite matches the filter."
    _own()
    dialog = _gallery(qtbot)
    assert not dialog.own_row.isHidden() and dialog.picture_label.isHidden()  # no picture was given
    assert "own satellite, saved on" in dialog.source_label.text()
    dialog.choose("survey-100")
    assert dialog.own_row.isHidden() and not dialog.picture_label.isHidden()
    assert "generic designs" in dialog.source_label.text()
    dialog.kind_combo.setCurrentText("Your own satellites")
    assert dialog.count_label.text() == "1 of 46" and dialog.satellite().key == "own:my-satellite"
    assert not dialog.grab().isNull()  # a card without a picture is drawn with a sign


def test_a_new_name_and_a_deletion(qtbot, answers, monkeypatch):
    """Name and description... changes the card; Delete... asks first and takes it away."""
    from PySide6.QtWidgets import QMessageBox

    saved = _own()
    _own("Another")
    dialog = _gallery(qtbot)
    dialog.choose(saved.key)
    answers("DescribeSatelliteDialog", _save("another"))
    dialog.describe_button.click()
    assert dialog.satellite().name == "My satellite"  # the name of the other one: refused

    answers("DescribeSatelliteDialog", _save("Renamed", "Deep space"))
    dialog.describe_button.click()
    assert dialog.name_label.text() == "Renamed" and dialog.satellite().kind == "Deep space"
    assert dialog.satellite().description == "Mine."

    replies = [QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Yes]
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *_args: replies.pop(0)))
    dialog.delete_button.click()
    assert len(own.listed()[0]) == 2
    dialog.delete_button.click()
    assert [satellite.name for satellite in own.listed()[0]] == ["Another"]
    assert dialog.satellite() is not None and dialog.count_label.text() == "46 of 46"


def test_a_damaged_satellite_cannot_be_used_and_says_why(qtbot):
    """Its card is there, since its facts can be read, but not its
    scenario; the next satellite works. One whose facts are gone is named
    above the list."""
    saved = _own()
    (saved.folder / own.SCENARIO).write_text("{", encoding="utf-8")
    other = _own("Other")
    (other.folder / own.FACTS).write_text("{", encoding="utf-8")
    dialog = _gallery(qtbot)
    assert dialog.satellite().key == saved.key and not dialog.ok_button.isEnabled()
    assert dialog.result_spacecraft is None and "cannot be used" in dialog.unusable_label.text()
    assert len(dialog.unreadable_notes.notes) == 1 and "other" in dialog.unreadable_notes.notes[0]
    dialog.choose("survey-100")
    assert dialog.ok_button.isEnabled() and dialog.unusable_label.isHidden()


def test_ones_own_satellite_takes_the_place_of_another(qtbot):
    """A swap to it lists what changes, as for the app's satellites."""
    _own("Radar", "radar-500")
    mine = gallery.new_spacecraft(gallery.BY_KEY["sun-150"].variants[0], "sat")
    dialog = _gallery(qtbot, gallery.Setup(), mine)
    dialog.choose("own:radar")
    assert dialog.result_spacecraft.dry_mass_kg == 500.0 and dialog.result_spacecraft.name == "sat"  # [kg]
    assert dialog.changes_table.rowCount() > 0
