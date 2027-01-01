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
"""The satellite gallery's dialog (``gui.satellite_gallery_dialog``) and
what its two buttons do to the scenario: a new spacecraft, and another
satellite in place of one's own, which Undo takes back."""

from dataclasses import asdict

import pytest

pytestmark = pytest.mark.requires_gui


@pytest.fixture
def accepts(monkeypatch):
    """``accepts(key, ...)``: the next gallery chooses that satellite and is
    accepted; without a key it is cancelled. The dialogs shown are listed."""
    from PySide6.QtWidgets import QDialog

    from spacemissionstudio.gui.satellite_gallery_dialog import SatelliteGalleryDialog

    shown = []

    def prepare(key="", **choice):
        def run(dialog):
            shown.append(dialog)
            if not key:
                return QDialog.DialogCode.Rejected
            dialog.choose(key, **choice)
            return QDialog.DialogCode.Accepted
        monkeypatch.setattr(SatelliteGalleryDialog, "exec", run)
        return shown
    return prepare


@pytest.fixture
def editor(qtbot):
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    widget = ScenarioEditorWidget()
    qtbot.addWidget(widget)
    widget.reset_to_default()
    return widget


def _dialog(qtbot, *args, **kwargs):
    from spacemissionstudio.engine.satellite_gallery import Setup
    from spacemissionstudio.gui.satellite_gallery_dialog import SatelliteGalleryDialog

    dialog = SatelliteGalleryDialog(*(args or (Setup(),)), **kwargs)
    qtbot.addWidget(dialog)
    return dialog


def test_the_gallery_opens_with_every_satellite_and_reads_no_mission(qtbot, monkeypatch):
    """All satellites are listed from the stored facts and pictures: only
    the chosen one (the default satellite, which is no mission's) is built."""
    from spacemissionstudio.engine import satellite_gallery

    monkeypatch.setattr(satellite_gallery, "_mission_file", lambda number: pytest.fail(f"mission {number} was read"))
    dialog = _dialog(qtbot)
    assert dialog.list_widget.count() == len(satellite_gallery.SATELLITES)
    assert dialog.satellite().key == "survey-100" and dialog.result_spacecraft.dry_mass_kg == 100.0  # [kg]
    assert not dialog.picture_label.pixmap().isNull()


def test_the_filter_and_the_kinds_narrow_the_gallery(qtbot):
    """Words in the name, the description or the facts, and a kind; the
    chosen satellite stays while it matches, and nothing found turns the
    button off."""
    dialog = _dialog(qtbot)
    dialog.search.setText("RADAR 500 kg")
    assert [dialog.list_widget.item(i).text() for i in range(dialog.list_widget.count())] == ["Radar satellite"]
    assert dialog.satellite().key == "radar-500" and dialog.ok_button.isEnabled()
    dialog.search.setText("no such thing")
    assert dialog.satellite() is None and dialog.result_spacecraft is None and not dialog.ok_button.isEnabled()
    assert dialog.none_label.isVisibleTo(dialog)
    dialog.search.clear()
    dialog.kind_combo.setCurrentText("Deep space")
    assert dialog.count_label.text() == "3 of 45"


def test_the_details_say_what_is_on_board_and_the_versions(qtbot):
    """A satellite with versions offers them; the chosen one's mass and
    devices are shown."""
    dialog = _dialog(qtbot)
    dialog.choose("sun-150", 2)
    assert dialog.variant().label == dialog.variant_combo.currentText() == "1.3 m² of cells, three wheels"
    assert ("Reaction wheels", "3", "") in dialog.board_sheet.rows
    assert ("Mass", "150", "kg") in dialog.facts_sheet.rows
    dialog.choose("radar-500")
    assert dialog.variant_combo.isHidden() and dialog.board_sheet.rows == []


def test_a_new_spacecraft_in_a_blank_scenario_works_as_it_is(editor, accepts):
    """In a blank Orbit only scenario, the wings that turn to the Sun come
    with what they need, ticked: Full attitude, the Sun, a short step. The
    page that opens keeps everything the satellite has, and the scenario is
    valid."""
    from spacemissionstudio.engine import satellite_gallery

    accepts("earth-observation-150")
    editor.spacecraft_list.choose_satellite_button.click()
    editor.flush_forms()
    scenario = editor.to_scenario()  # raises when it is not valid
    assert scenario.simulation_mode == "full_attitude" and scenario.gravity.third_body_perturbers == ["sun"]
    assert scenario.sim_settings.dynamics_task_rate_s == 1.0  # [s]
    assert editor._environment_form.to_sim_settings() == scenario.sim_settings
    (made,) = scenario.spacecraft
    source = satellite_gallery.new_spacecraft(satellite_gallery.BY_KEY["earth-observation-150"].variants[0], made.name)
    assert made.name == "earth-observation-150" and asdict(made) == asdict(source)
    assert scenario.presets[0].preset == "Earth observation satellite, 150 kg"


def test_the_gallery_is_freed_after_its_use(editor, accepts, qtbot):
    """The satellite is added first, then the dialog goes (decision FAST-8)."""
    from PySide6.QtCore import QTimer

    from spacemissionstudio.gui.satellite_gallery_dialog import SatelliteGalleryDialog

    spacecraft = editor.spacecraft_list
    accepts("earth-observation-150")
    QTimer.singleShot(0, spacecraft.choose_satellite_button.click)
    qtbot.waitUntil(lambda: spacecraft.list_widget.count() == 1
                    and not spacecraft.findChildren(SatelliteGalleryDialog))


def test_what_is_not_ticked_stays_as_it_was(qtbot):
    """Without the attitude, the satellite has no devices and needs no
    short step; without the Sun, the dialog says what is then wrong."""
    from PySide6.QtWidgets import QCheckBox

    from spacemissionstudio.engine.satellite_gallery import Setup

    said = []
    dialog = _dialog(qtbot, Setup(orbit_only=True), problem_of=lambda _sc, setup: said.append(setup) or "no Sun")
    dialog.choose("earth-observation-150")
    assert set(dialog._needs) == {"attitude", "sun", "step"} and dialog.result_spacecraft.actuators
    dialog.findChild(QCheckBox, "need-sun").setChecked(False)
    assert said[-1].gravity.third_body_perturbers == [] and "no Sun" in dialog.problem_label.text()
    dialog.findChild(QCheckBox, "need-attitude").setChecked(False)
    assert set(dialog._needs) == {"attitude", "sun"} and not dialog.result_spacecraft.actuators
    assert dialog.result_setup() == Setup(orbit_only=True)


def test_a_scenario_with_spacecraft_keeps_its_mode_unless_ticked(qtbot):
    """The attitude is ticked at first only in an empty scenario: with other
    spacecraft it would change their runs."""
    from spacemissionstudio.engine.satellite_gallery import Setup

    dialog = _dialog(qtbot, Setup(orbit_only=True), names={"survey-100"})
    assert dialog.result_setup().orbit_only and dialog.result_spacecraft.name == "survey-100-2"


def test_cancel_adds_nothing(editor, accepts):
    """Cancel leaves the scenario as it was."""
    shown = accepts()
    editor.spacecraft_list.choose_satellite_button.click()
    assert len(shown) == 1 and editor.spacecraft_list.to_list() == []
    assert editor.simulation_mode_combo.currentData() == "orbit_only"


def test_a_swap_shows_what_changes_first_and_undo_takes_it_back(qtbot, accepts, tmp_path, monkeypatch):
    """Choose another satellite... on the 3D model page: the gallery lists
    each value that changes, the page shows the new satellite, and one Undo
    brings the old one and the scenario's settings back."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path)
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.on_new()
    editor = window.scenario_editor
    accepts("survey-100")
    editor.spacecraft_list.choose_satellite_button.click()
    editor._switch_to_full_attitude()
    qtbot.waitUntil(lambda: editor._spacecraft_nodes[0].form is not None)
    window._record_history()
    before = window._editor_state()

    shown = accepts("earth-observation-150", everything=True)
    editor._spacecraft_nodes[0].form.choose_satellite_button.click()
    qtbot.waitUntil(lambda: editor.spacecraft_list.to_list()[0].dry_mass_kg == 150.0)  # [kg]
    table = shown[-1].changes_table
    rows = [[table.item(row, column).text() for column in range(3)] for row in range(table.rowCount())]
    assert ["Mass [kg]", "100", "150"] in rows and ["Star trackers", "none", "1"] in rows
    (swapped,) = editor.to_scenario().spacecraft
    assert swapped.name == "survey-100" and len(swapped.solar_arrays) == 2
    qtbot.waitUntil(lambda: editor._spacecraft_nodes[0].form is not None)
    window._record_history()
    window.on_undo()
    assert window._editor_state() == before


def test_a_swap_waits_for_an_open_model_editor(editor, accepts, monkeypatch):
    """An open 3D model editor would put the old model back at its OK, so
    the swap says to close it first."""
    from spacemissionstudio.gui import spacecraft_editor

    accepts("survey-100")
    editor.spacecraft_list.choose_satellite_button.click()
    shown = accepts("radar-500")
    said = []
    monkeypatch.setattr(spacecraft_editor, "report", lambda _parent, text, **_kind: said.append(text))
    model_editor = editor.spacecraft_list.open_model_editor(0)
    editor.spacecraft_list.swap_satellite(0)
    model_editor.discard()
    assert "3D model editor" in said[0] and len(shown) == 1
    assert editor.spacecraft_list.to_list()[0].dry_mass_kg == 100.0  # [kg]
