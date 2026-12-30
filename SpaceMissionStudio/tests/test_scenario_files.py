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
"""Tests for spacemissionstudio.scenario_files: a scenario's own files go
with it when it is saved in another folder (decision SAF-1)."""

import json

import pytest

from spacemissionstudio import cli, reproduction, scenario_files as sf
from spacemissionstudio.config import files as config_files
from spacemissionstudio.scenarios.catalog import TEMPLATES_DIR
from spacemissionstudio.schema import load_scenario

TEMPLATE_43 = TEMPLATES_DIR / "43_3d_model_cylinders_spheres_and_mesh.json"
MESH_43 = TEMPLATES_DIR.parent / "meshes" / "43_synthetic_camera.obj"


def _own_scenario(folder, mesh="meshes/camera.obj", config="project.yaml"):
    """Template 43 saved in ``folder`` with its mesh at ``mesh`` and a
    project configuration at ``config``, both relative to the folder."""
    scenario = load_scenario(TEMPLATE_43)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / mesh).parent.mkdir(parents=True, exist_ok=True)
    (folder / mesh).write_bytes(MESH_43.read_bytes())
    scenario.spacecraft[0].model.meshes[0].path = mesh
    if config:
        config_files.new_file(folder / config)
        scenario.config_file = config
    path = folder / "mission.json"
    scenario.save(path)
    return load_scenario(path), path


def test_a_save_in_another_folder_copies_the_mesh_and_the_configuration(tmp_path):
    scenario, path = _own_scenario(tmp_path / "old")
    plan = sf.plan_copy(scenario, path.parent, tmp_path / "new")

    assert [(f.role, f.state) for f in plan.files] == [("spacecraft[cyl-sat].model.meshes[0]", sf.COPY),
                                                       ("config_file", sf.COPY)]
    copied = sf.copy_files(plan)

    assert len(copied) == 2
    assert (tmp_path / "new" / "meshes" / "camera.obj").read_bytes() == MESH_43.read_bytes()
    assert (tmp_path / "new" / "project.yaml").read_bytes() == (tmp_path / "old" / "project.yaml").read_bytes()
    assert not plan.moved and not plan.refused


def test_the_same_folder_copies_nothing(tmp_path):
    scenario, path = _own_scenario(tmp_path)
    assert sf.plan_copy(scenario, path.parent, tmp_path / "." / "").files == []


def test_an_identical_file_is_not_copied_again_and_a_different_one_is_kept_unless_overwrite(tmp_path):
    scenario, path = _own_scenario(tmp_path / "old")
    new = tmp_path / "new"
    (new / "meshes").mkdir(parents=True)
    (new / "meshes" / "camera.obj").write_bytes(MESH_43.read_bytes())  # the same file
    (new / "project.yaml").write_text("format: 1\nparameters: {}\n", encoding="utf-8")  # another file
    plan = sf.plan_copy(scenario, path.parent, new)

    assert [f.state for f in plan.files] == [sf.SAME, sf.DIFFERS]
    assert sf.copy_files(plan) == []
    assert (new / "project.yaml").read_text(encoding="utf-8") == "format: 1\nparameters: {}\n"
    assert [f.role for f in sf.copy_files(plan, overwrite=True)] == ["config_file"]
    assert sf.sha256(new / "project.yaml") == sf.sha256(path.parent / "project.yaml")


def test_an_absolute_path_stays_and_is_not_copied(tmp_path):
    scenario, path = _own_scenario(tmp_path / "old", config="")
    scenario.spacecraft[0].model.meshes[0].path = str(path.parent / "meshes" / "camera.obj")
    assert sf.plan_copy(scenario, path.parent, tmp_path / "new").files == []


def test_a_missing_file_and_a_path_out_of_the_folder_are_refused_with_a_reason(tmp_path):
    scenario, path = _own_scenario(tmp_path / "old")
    (tmp_path / "secret.yaml").write_text("format: 1\n", encoding="utf-8")
    scenario.config_file = "../secret.yaml"
    (path.parent / "meshes" / "camera.obj").unlink()
    plan = sf.plan_copy(scenario, path.parent, tmp_path / "new")

    assert [f.state for f in plan.files] == [sf.MISSING, sf.OUTSIDE]
    assert sf.copy_files(plan) == []
    assert not (tmp_path / "new").exists()
    problems = plan.problems()
    assert "meshes/camera.obj" in problems[0] and "was not found" in problems[0]
    assert "../secret.yaml" in problems[1] and "outside the scenario's folder" in problems[1]


def test_the_space_weather_files_are_read_from_the_working_folder_and_are_not_copied(tmp_path):
    scenario, path = _own_scenario(tmp_path / "old", config="")
    scenario.space_weather.msfc_file_path = "msfc.txt"
    (path.parent / "msfc.txt").write_text("x", encoding="utf-8")
    assert [f.role for f in sf.plan_copy(scenario, path.parent, tmp_path / "new").files] == [
        "spacecraft[cyl-sat].model.meshes[0]"]


def test_a_template_s_own_mesh_goes_under_the_new_folder_and_the_scenario_names_it_there(tmp_path):
    """Template 43 names its mesh ``../meshes/...``, out of the templates'
    folder: the copy goes to ``meshes/...`` in the new folder."""
    scenario = load_scenario(TEMPLATE_43)
    plan, copied = sf.copy_for_save(scenario, TEMPLATES_DIR, tmp_path)

    assert [f.saved_reference for f in copied] == ["meshes/43_synthetic_camera.obj"]
    assert (tmp_path / "meshes" / "43_synthetic_camera.obj").read_bytes() == MESH_43.read_bytes()
    assert scenario.spacecraft[0].model.meshes[0].path == "meshes/43_synthetic_camera.obj"
    scenario.save(tmp_path / "mine.json")
    saved = load_scenario(tmp_path / "mine.json")
    assert sf.resolve(saved.spacecraft[0].model.meshes[0].path, tmp_path).is_file()
    assert not plan.refused


def test_template_43_s_note_says_what_save_as_does(tmp_path):
    """The template's note names the copy that Save As makes (the path of
    the test above). It said to give the mesh's full path after Save As,
    which is not needed since Save As copies the mesh (decisions SAF-3 and
    SAF-7)."""
    scenario = load_scenario(TEMPLATE_43)
    note = scenario.description.split("Note:")[1]
    assert "full path" not in note and "import it again" not in note
    _plan, copied = sf.copy_for_save(scenario, TEMPLATES_DIR, tmp_path)
    assert f"Save As in another folder copies the mesh to {copied[0].saved_reference} there" in note


def test_copy_for_save_refuses_a_different_file_in_the_way_and_copies_nothing(tmp_path):
    scenario, path = _own_scenario(tmp_path / "old")
    new = tmp_path / "new"
    new.mkdir()
    (new / "project.yaml").write_text("format: 1\nparameters: {}\n", encoding="utf-8")
    with pytest.raises(sf.FileCopyError, match="a different file is already there"):
        sf.copy_for_save(scenario, path.parent, new)
    assert not (new / "meshes").exists()


def test_the_reproduction_bundle_uses_the_same_list_of_files():
    assert reproduction._references is sf.references
    assert reproduction._sha256 is sf.sha256


def test_the_command_line_out_copies_the_files_and_refuses_a_conflict(tmp_path, capsys):
    """generate-constellation --out into another folder: the mesh and the
    configuration go with the scenario; a different file in the way stops
    the command, with nothing saved."""
    _scenario, path = _own_scenario(tmp_path / "old")
    out = tmp_path / "new" / "constellation.json"
    out.parent.mkdir()
    args = ["generate-constellation", str(path), "--out", str(out), "--total-satellites", "2", "--planes", "1",
            "--phasing-factor", "0", "--altitude-km", "700", "--inclination-deg", "98.0"]

    assert cli.main(args) == 0
    assert "copied" in capsys.readouterr().out
    assert (out.parent / "meshes" / "camera.obj").is_file() and (out.parent / "project.yaml").is_file()
    load_scenario(out)  # its configuration is found

    other = tmp_path / "other" / "constellation.json"
    other.parent.mkdir()
    (other.parent / "project.yaml").write_text("format: 1\nparameters: {}\n", encoding="utf-8")
    args[args.index(str(out))] = str(other)
    assert cli.main(args) == 1
    assert "a different file is already there" in capsys.readouterr().err
    assert not other.exists()
    assert json.loads(path.read_text(encoding="utf-8"))["config_file"] == "project.yaml"


@pytest.mark.parametrize("folder", ["", "new"])
def test_a_mesh_of_the_app_is_copied_beside_the_saved_scenario(tmp_path, folder):
    """A satellite of the gallery with a mesh names the app's own file: a
    save, in the same folder too, takes a copy and names that."""
    from spacemissionstudio.engine import satellite_gallery

    scenario, path = _own_scenario(tmp_path)
    scenario.spacecraft = [satellite_gallery.new_spacecraft(satellite_gallery.BY_KEY["cylinder-150"].variants[0],
                                                            "cyl-sat")]
    new = tmp_path / folder
    plan, copied = sf.copy_for_save(scenario, path.parent, new)

    assert [item.target for item in copied if item.role.endswith("meshes[0]")] == [
        new / "meshes" / "43_synthetic_camera.obj"]
    assert scenario.spacecraft[0].model.meshes[0].path == "meshes/43_synthetic_camera.obj"
    assert (new / "meshes" / "43_synthetic_camera.obj").read_bytes() == MESH_43.read_bytes()
    assert not plan.refused
