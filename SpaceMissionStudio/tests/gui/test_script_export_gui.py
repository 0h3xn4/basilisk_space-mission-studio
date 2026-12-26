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
"""The script export in the app (release R3, slice TR-R3-05; decisions
TR-112 to TR-114): File › Export Script... and File › Import Script
Values... are in the File menu and the palette, work in a worker, show
the differences before they change anything, and apply them as one edit
that Undo takes back and the next save records."""

import json
import shutil
from pathlib import Path

import pytest

import spacemissionstudio
from spacemissionstudio import history
from spacemissionstudio.engine import script_export

pytestmark = pytest.mark.requires_gui

TEMPLATES = Path(spacemissionstudio.__file__).resolve().parent / "scenarios" / "templates"
_FIRST = "01_two_body_circular_orbit.json"


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    w.resize(1280, 720)  # [px]
    w.show()
    yield w
    if w._script_job is not None:
        w._script_job.wait()
    w.close_own_windows()


def _opened(window, tmp_path) -> Path:
    path = tmp_path / "mission" / _FIRST
    path.parent.mkdir()
    shutil.copy2(TEMPLATES / _FIRST, path)
    assert window.open_path(path)
    return path


def _wait(qtbot, window):
    qtbot.waitUntil(lambda: window._script_job is None, timeout=30_000)


def _dry_mass(window) -> float:
    return window.scenario_editor.to_scenario().spacecraft[0].dry_mass_kg


def test_the_script_commands_are_in_the_file_menu_and_the_palette(window):
    """Reachability: both commands are in the File menu and in the command
    palette, under File, each with its tooltip."""
    labels = {entry.label for entry in window.palette_entries()}
    file_menu = next(menu for title, menu in window.menus.items() if title.replace("&", "") == "File")
    in_menu = [action.objectName() for action in file_menu.actions()]
    for command_id, label in (("file.export_script", "Export script..."),
                              ("file.import_script", "Import script values...")):
        command = window.commands[command_id]
        assert f"File > {label}" in labels, command_id
        assert command_id in in_menu, command_id
        assert command.action.toolTip(), command_id


def test_export_script_writes_what_export_script_writes(window, qtbot, tmp_path, reported):
    """Export script writes what export script writes."""
    path = _opened(window, tmp_path)
    out = tmp_path / "out" / "s.py"
    out.parent.mkdir()
    assert window.export_script(out)
    _wait(qtbot, window)
    text = out.read_text(encoding="utf-8")
    from spacemissionstudio.schema import load_scenario

    assert text == script_export.export(load_scenario(path), path.parent, path.name)
    assert any("Script written: s.py" in message for message, _kind in reported)


def test_import_shows_the_differences_and_apply_is_one_undoable_edit(window, qtbot, tmp_path, reported):
    """The differences show first; Apply changes the editor as one edit,
    Undo takes all of it back, and the next save records the script in
    the change history."""
    path = _opened(window, tmp_path)
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(path)
    mass = scenario.spacecraft[0].dry_mass_kg
    text = script_export.export(scenario, path.parent, path.name)
    edited = text.replace(f'"dry_mass_kg": {mass!r}', '"dry_mass_kg": 432.0', 1)
    assert edited != text
    script = tmp_path / "edited.py"
    script.write_text(edited, encoding="utf-8")
    assert window.import_script(script)
    _wait(qtbot, window)
    dialog = window._script_dialog
    assert dialog.isVisible()
    assert dialog.table.model.rowCount() == 1
    assert "1 value of the scenario differs from edited.py" in dialog.summary_label.text()
    assert _dry_mass(window) == mass  # nothing changed before Apply
    dialog.apply_button.click()
    assert _dry_mass(window) == 432.0
    assert any("Imported 1 value from edited.py" in message for message, _kind in reported)
    window.on_undo()
    assert _dry_mass(window) == mass
    window.on_redo()
    assert _dry_mass(window) == 432.0
    window._save_to(path)
    entries, _problems = history.read(path)
    assert entries[-1]["reason"] == "values from the script edited.py"
    assert json.loads(path.read_text(encoding="utf-8"))["spacecraft"][0]["dry_mass_kg"] == 432.0


def test_cancel_changes_nothing(window, qtbot, tmp_path):
    """Cancel changes nothing."""
    path = _opened(window, tmp_path)
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(path)
    mass = scenario.spacecraft[0].dry_mass_kg
    script = tmp_path / "edited.py"
    script.write_text(script_export.export(scenario).replace(f'"dry_mass_kg": {mass!r}', '"dry_mass_kg": 1.5', 1),
                      encoding="utf-8")
    assert window.import_script(script)
    _wait(qtbot, window)
    window._script_dialog.reject()
    assert _dry_mass(window) == mass


def test_a_script_with_no_difference_says_so_and_opens_nothing(window, qtbot, tmp_path, reported):
    """A script with no difference says so and opens nothing."""
    path = _opened(window, tmp_path)
    from spacemissionstudio.schema import load_scenario

    script = tmp_path / "same.py"
    script.write_text(script_export.export(load_scenario(path), path.parent), encoding="utf-8")
    window._script_dialog = None
    assert window.import_script(script)
    _wait(qtbot, window)
    assert window._script_dialog is None
    assert any("No difference" in message for message, _kind in reported)


def test_a_script_edited_outside_its_blocks_is_refused_with_the_reason(window, qtbot, tmp_path, reported):
    """A script edited outside its blocks is refused with the reason."""
    path = _opened(window, tmp_path)
    from spacemissionstudio.schema import load_scenario

    script = tmp_path / "edited.py"
    text = script_export.export(load_scenario(path))
    script.write_text(text.replace("def main(argv=None):", "def main(argv=None):  # mine", 1), encoding="utf-8")
    window._script_dialog = None
    assert window.import_script(script)
    _wait(qtbot, window)
    assert window._script_dialog is None
    assert any("plugin or a script block" in message and kind == "error" for message, kind in reported)


def test_parameters_without_a_configuration_file_keep_apply_off(window, qtbot, tmp_path):
    """Parameters without a configuration file keep apply off."""
    path = _opened(window, tmp_path)
    from spacemissionstudio.schema import load_scenario

    script = tmp_path / "edited.py"
    text = script_export.export(load_scenario(path))
    script.write_text(text.replace("PARAMETERS = {}", 'PARAMETERS = {"propellant_budget.cam_count_factor": 2}'),
                      encoding="utf-8")
    assert window.import_script(script)
    _wait(qtbot, window)
    dialog = window._script_dialog
    assert not dialog.apply_button.isEnabled()
    assert "no project configuration file" in " ".join(dialog.notes.notes)


def _flat(value, path: str = "") -> dict:
    """``{path: leaf}`` of a scenario's ``to_dict()``."""
    if isinstance(value, dict):
        return {key: leaf for name, item in value.items() for key, leaf in _flat(item, f"{path}.{name}").items()}
    if isinstance(value, list):
        return {key: leaf for index, item in enumerate(value) for key, leaf in _flat(item, f"{path}[{index}]").items()}
    return {path: value}


def test_a_round_trip_changes_exactly_the_values_edited_in_the_blocks(window, qtbot, tmp_path, reported):
    """Export from the app, change a number and a script block's code in
    their marked blocks, import and apply: the app's scenario differs from
    before in exactly those two values, each exactly as written, and the
    app exports the edited script again, character for character
    (TR-R3-21)."""
    name = "46_mission_sequence_control_flow.json"
    path = tmp_path / "mission" / name
    path.parent.mkdir()
    shutil.copy2(TEMPLATES / name, path)
    assert window.open_path(path)
    before = window.scenario_editor.to_scenario()
    exported = tmp_path / "exported.py"
    assert window.export_script(exported)
    _wait(qtbot, window)
    text = exported.read_text(encoding="utf-8")
    axis = before.spacecraft[0].orbit.semi_major_axis_km
    edited = text.replace(f'"semi_major_axis_km": {axis!r}', '"semi_major_axis_km": 6912.345678901234', 1)
    block = script_export.script_blocks(before.to_dict()["mission_sequence"])[0]
    first = block.code.split("\n")[0]
    edited = edited.replace(first, first + "\n# checked in the round trip", 1)
    assert edited.count("6912.345678901234") == 1 and edited.count("# checked in the round trip") == 1
    script = tmp_path / "edited.py"
    script.write_text(edited, encoding="utf-8")
    assert window.import_script(script)
    _wait(qtbot, window)
    dialog = window._script_dialog
    assert dialog.table.model.rowCount() == 2
    dialog.apply_button.click()
    old, new = _flat(before.to_dict()), _flat(window.scenario_editor.to_scenario().to_dict())
    changed = {key for key in old.keys() | new.keys() if old.get(key, object()) != new.get(key, object())}
    assert changed == {".spacecraft[0].orbit.semi_major_axis_km", next(key for key in old if key.endswith(
        ".params.code") and old[key] == block.code)}
    assert new[".spacecraft[0].orbit.semi_major_axis_km"] == 6912.345678901234
    assert block.code.replace(first, first + "\n# checked in the round trip", 1) in new.values()
    again = tmp_path / "again.py"
    assert window.export_script(again)
    _wait(qtbot, window)
    assert again.read_text(encoding="utf-8") == edited
