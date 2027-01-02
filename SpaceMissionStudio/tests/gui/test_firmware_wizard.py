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
"""The New Firmware Test wizard (slice FIL-10, decisions FW-1 to FW-7):
its four steps, a step refused until the one before it is done, Create
Starter Files that keeps the files there, the review with the trust
text, a refused entry name, and the window that puts the new project
into the scenario and shows it on Software › Firmware (Undo takes it
back)."""

import json
from pathlib import Path

import pytest

from spacemissionstudio.schema import load_scenario

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix: str):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _wizard(qtbot, scenario, path):
    from spacemissionstudio.gui.firmware_wizard import FirmwareWizard

    wizard = FirmwareWizard(scenario, path)
    qtbot.addWidget(wizard)
    return wizard


def test_the_steps_go_in_order_and_create_adds_a_wheel_project(qtbot, tmp_path):
    """Step 1 lists sat-1's choices; step 2 refuses to go on without a
    folder; Create Starter Files writes the header, the stub and the README
    and keeps a file there; the review names the folder, the C files and
    the trust text; Create gives the section with the new project."""
    from spacemissionstudio.gui.firmware_wizard import TRUST_TEXT

    scenario = _template("07")
    wizard = _wizard(qtbot, scenario, tmp_path / "s.json")
    assert wizard.step_label.text() == "Step 1 of 4: What to test" and wizard.choice().is_attitude
    wizard.choice_list.setCurrentRow(4)
    wizard.go(1)
    wizard.go(2)
    assert wizard.stack.currentIndex() == 1 and wizard.problem.text() == "Choose the folder of your C files."
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "README.md").write_text("mine", encoding="utf-8")
    wizard.folder_edit.setText("fw")
    assert wizard.files.row_count() == 0
    wizard.create_starter()
    assert wizard.files.row_count() == 2 and "Kept README.md as it was." in wizard.starter_note.text()
    wizard.go(2)
    assert wizard.entry_edits[2].placeholderText() == "fil_rw_step" and wizard.entry_edits[2].isEnabled()
    wizard.defines_edit.setText("BOARD=2, USE_FLOAT")
    wizard.go(3)
    assert wizard.review.value("Folder") == str(tmp_path / "fw") and wizard.review.value("C files") == "2"
    assert any(label.text() == TRUST_TEXT for label in wizard.findChildren(type(wizard.step_label)))
    assert wizard.create() and wizard.result() == wizard.DialogCode.Accepted
    assert wizard.project.source.folder == "fw" and wizard.project.devices == [wizard.choices[4].devices[0]]
    assert wizard.project.source.defines == {"BOARD": "2", "USE_FLOAT": ""}
    assert [p.id for p in wizard.section.projects] == [wizard.project.id]
    wizard.wait()


def test_a_wrong_entry_name_is_refused_and_the_attitude_entry_is_fixed(qtbot, tmp_path):
    """A step function that is no C name is refused with the scenario's
    reason; for the attitude flight software the entry fields are off."""
    scenario = _template("07")
    wizard = _wizard(qtbot, scenario, tmp_path / "s.json")
    wizard.choice_list.setCurrentRow(3)
    wizard.go(1)
    wizard.folder_edit.setText(str(tmp_path))
    wizard.go(2)
    wizard.entry_edits[2].setText("my step")
    wizard.go(3)
    assert not wizard.create() and "C function name" in wizard.problem.text() and wizard.section is None
    wizard.go(0)
    wizard.choice_list.setCurrentRow(0)
    wizard.go(1)
    wizard.go(2)
    assert not wizard.entry_edits[0].isEnabled() and "fsw_init" in wizard.entry_note.text()
    wizard.wait()


def test_a_scenario_with_nothing_to_test_says_so(qtbot, tmp_path):
    """Template 01 has no wheel and no flight software: step 1 says what a
    project needs, and Next is off."""
    wizard = _wizard(qtbot, _template("01"), None)
    assert not wizard.choice_empty.isHidden() and not wizard.next_button.isEnabled()


def test_the_window_adds_the_project_and_undo_takes_it_back(qtbot, monkeypatch, tmp_path):
    """New firmware test... in the palette: the wizard's project goes into
    the scenario, Software › Firmware shows it, and Undo removes it."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    data = json.loads(next(_TEMPLATES.glob("07_*.json")).read_text(encoding="utf-8"))
    path = tmp_path / "s.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "fw").mkdir()
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(path)

    def run(wizard):
        wizard.choice_list.setCurrentRow(3)
        wizard.go(1)
        wizard.folder_edit.setText(str(tmp_path / "fw"))
        wizard.go(3)
        return wizard.create()

    monkeypatch.setattr(window, "exec_firmware_wizard", run)
    window.commands["software.new_firmware_test"].action.trigger()
    page = window.software_workspace.firmware_page
    assert window.current_view() is page and page.projects.row_count() == 1
    assert page.project() is not None and page.project().source.folder == "fw"
    assert window.scenario_editor.firmware().projects[0].id == page.project().id
    window.on_undo()
    qtbot.waitUntil(lambda: window.scenario_editor.firmware() is None, timeout=5000)


def test_control_law_in_c_makes_a_project_from_the_controller_test(qtbot, tmp_path, monkeypatch):
    """In the window, a new scenario's way to a law of one's own: Control
    law in C... opens the wizard on the spacecraft's law, with the folder
    beside the scenario; Create Starter Files writes a law that works;
    Create adds the project and ticks it for the next test."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    path = tmp_path / "s.json"
    path.write_text(next(_TEMPLATES.glob("07_*.json")).read_text(encoding="utf-8"), encoding="utf-8")
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(path)

    def drive(wizard):
        assert wizard.stack.currentIndex() == 1 and wizard.choice().is_control_law
        wizard.create_starter()
        wizard.wait()
        qtbot.waitUntil(lambda: "control_law.c" in wizard.starter_note.text(), timeout=20000)
        wizard.go(2)
        assert wizard.entry_edits[2].placeholderText() == "control_law_step" and not wizard.entry_edits[2].isEnabled()
        wizard.go(3)
        assert wizard.review.value("C files") == "2"
        return wizard.create()

    window.exec_firmware_wizard = drive
    page = window.attitude_workspace.controller_test_page
    page.law_requested.emit("sat-1")
    project, = window.scenario_editor.to_scenario().firmware.projects
    assert project.is_control_law() and project.source.folder == "control_law"
    assert (tmp_path / "control_law" / "control_law.h").is_file()
    qtbot.waitUntil(lambda: project.id in page.program_checks, timeout=5000)
    assert page.program_checks[project.id].isChecked()
    # Built, its program goes into the SIL form with one click; the consent stays with the user.
    firmware = window.firmware_page
    firmware.show_project_id(project.id)
    program = tmp_path / "fsw_control_law_host"
    program.write_bytes(b"\x7fELF")
    program.chmod(0o755)
    from types import SimpleNamespace

    firmware._builds[project.id] = SimpleNamespace(succeeded=True, programs={"fsw_control_law_host": program})
    firmware._update_buttons()
    firmware.fly_button.click()
    assert window.run_page.sil_form.path_edit.text() == str(program) and not window.run_page.sil_form.consented()


def test_the_first_step_says_what_the_starter_files_do_and_what_a_complete_one_needs(qtbot, tmp_path):
    """Template 07: the empty and the complete flight software each say what
    their files do. Without a star tracker only the empty one is offered,
    and it says what is missing (decision CFT-2)."""
    scenario = _template("07")
    wizard = _wizard(qtbot, scenario, tmp_path / "s.json")
    assert "do nothing yet: you write the flight software" in wizard.choice_note.text()
    wizard.choice_list.setCurrentRow(1)
    assert wizard.choice().starter and "a flight software that flies the spacecraft" in wizard.choice_note.text()
    wizard.choice_list.setCurrentRow(4)
    assert wizard.choice_note.isHidden()
    wizard.wait()

    craft = scenario.spacecraft[0]
    craft.sensors = [sensor for sensor in craft.sensors if sensor.kind != "star_tracker"]
    wizard = _wizard(qtbot, scenario, tmp_path / "s.json")
    assert not any(choice.starter for choice in wizard.choices)
    assert "sat-1 also needs a star tracker." in wizard.choice_note.text()
    wizard.wait()
