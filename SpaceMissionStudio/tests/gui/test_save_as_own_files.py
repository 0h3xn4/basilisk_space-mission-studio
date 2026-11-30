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
"""Save As and Customize take a scenario's own files with it into another
folder: a 3D model's mesh and the project configuration (decision SAF-1).
QFileDialog is replaced, and the conflict question with it."""

import pytest

pytestmark = pytest.mark.requires_gui


@pytest.fixture(autouse=True)
def _isolated_autosave(tmp_path, monkeypatch):
    from spacemissionstudio.gui import autosave

    recovery_dir = tmp_path / "autosave"
    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", recovery_dir)
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", recovery_dir / "recovery.json")


@pytest.fixture
def window(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question",
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    return w


def _save_as(window, monkeypatch, path):
    from PySide6.QtWidgets import QFileDialog

    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(path), "")))
    window.on_save_as()


def _own_scenario(folder):
    """Template 43 in ``folder``, its mesh in ``meshes/`` and a project
    configuration next to it."""
    from spacemissionstudio.config import files as config_files
    from spacemissionstudio.scenarios.catalog import TEMPLATES_DIR
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(TEMPLATES_DIR / "43_3d_model_cylinders_spheres_and_mesh.json")
    (folder / "meshes").mkdir(parents=True)
    (folder / "meshes" / "camera.obj").write_bytes((TEMPLATES_DIR.parent / "meshes" /
                                                    "43_synthetic_camera.obj").read_bytes())
    scenario.spacecraft[0].model.meshes[0].path = "meshes/camera.obj"
    config_files.new_file(folder / "project.yaml")
    scenario.config_file = "project.yaml"
    path = folder / "mission.json"
    scenario.save(path)
    return path


def test_save_as_into_another_folder_copies_the_mesh_and_the_configuration(window, tmp_path, monkeypatch):
    from spacemissionstudio.schema import load_scenario

    source = _own_scenario(tmp_path / "old")
    assert window.open_path(source)
    target = tmp_path / "new" / "mission.json"
    target.parent.mkdir()
    _save_as(window, monkeypatch, target)

    assert window._current_path == target and not window._dirty
    assert (target.parent / "meshes" / "camera.obj").read_bytes() == (source.parent / "meshes" /
                                                                      "camera.obj").read_bytes()
    assert (target.parent / "project.yaml").is_file()
    load_scenario(target)  # validates: its configuration is found in its own folder
    bar = window.statusBar()
    assert "copied 2 of its files" in bar.currentMessage()
    assert str(target.parent / "meshes" / "camera.obj") in bar.toolTip()


@pytest.mark.parametrize("answer", ["cancel", "keep", "overwrite"])
def test_save_as_asks_before_it_replaces_a_different_file(window, tmp_path, monkeypatch, answer):
    source = _own_scenario(tmp_path / "old")
    assert window.open_path(source)
    target = tmp_path / "new" / "mission.json"
    (target.parent / "meshes").mkdir(parents=True)
    theirs = target.parent / "meshes" / "camera.obj"
    theirs.write_text("# another mesh\n", encoding="utf-8")
    asked = []
    monkeypatch.setattr(window, "ask_file_conflicts", lambda plan: asked.append(plan.conflicts) or answer)
    _save_as(window, monkeypatch, target)

    assert [f.target for f in asked[0]] == [theirs]
    if answer == "cancel":
        assert not target.exists() and window._current_path == source
        assert not (target.parent / "project.yaml").exists()
    else:
        assert target.exists() and window._current_path == target
        assert (theirs.read_bytes() == (source.parent / "meshes" / "camera.obj").read_bytes()) == (answer ==
                                                                                                  "overwrite")


def test_save_as_says_which_files_could_not_go_with_the_scenario(window, tmp_path, monkeypatch, reported):
    source = _own_scenario(tmp_path / "old")
    assert window.open_path(source)
    (source.parent / "meshes" / "camera.obj").unlink()
    target = tmp_path / "new" / "mission.json"
    target.parent.mkdir()
    _save_as(window, monkeypatch, target)

    assert target.exists()
    assert any("1 of its files could not go with it" in message and kind == "warning"
               for message, kind in reported)


def test_customize_of_template_43_then_save_as_takes_its_mesh(window, tmp_path, monkeypatch):
    """Customize gives a scenario with no file, whose mesh is the
    template's (``../meshes/...``). Save As copies it to ``meshes/`` in
    the new folder; the saved file and the editor name it there."""
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.scenario_files import resolve
    from spacemissionstudio.schema import load_scenario

    template = TEMPLATES_DIR / "43_3d_model_cylinders_spheres_and_mesh.json"
    shipped = template.read_bytes()
    window.load_scenario_widget.scenario_customized.emit(load_scenario(template))
    assert window._current_path is None
    target = tmp_path / "mine" / "camera_sat.json"
    target.parent.mkdir()
    _save_as(window, monkeypatch, target)

    assert window._current_path == target and not window._dirty
    copy = target.parent / "meshes" / "43_synthetic_camera.obj"
    assert copy.read_bytes() == (TEMPLATES_DIR.parent / "meshes" / "43_synthetic_camera.obj").read_bytes()
    saved = load_scenario(target)
    assert saved.spacecraft[0].model.meshes[0].path == "meshes/43_synthetic_camera.obj"
    assert resolve(saved.spacecraft[0].model.meshes[0].path, target.parent) == copy
    edited = window.scenario_editor.to_scenario()
    assert resolve(edited.spacecraft[0].model.meshes[0].path, window._scenario_dir()).is_file()
    assert template.read_bytes() == shipped
