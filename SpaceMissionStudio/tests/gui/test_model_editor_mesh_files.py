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
"""Review slice S10 in the 3D model editor: STL and glTF files import as
parts (glTF in its own units and up axis), with their buffers copied
beside the scenario, and the model exports as glTF."""

import base64
import json

import numpy as np
import pytest

from spacemissionstudio.model3d import mesh_files, obj_io, shapes

pytestmark = pytest.mark.requires_gui

BOX = shapes.mesh("box", {"x": 1.0, "y": 2.0, "z": 3.0})


def _editor(qtbot, base_dir=None):
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog
    from spacemissionstudio.schema.scenario import SpacecraftModelConfig

    dialog = ModelEditorDialog(SpacecraftModelConfig(parts=[]), spacecraft_name="sat-1", base_dir=base_dir)
    qtbot.addWidget(dialog)
    return dialog


def _gltf_with_bin(folder):
    """sat.gltf with its buffer in sat.bin: the box as node "bus"."""
    path = mesh_files.write_gltf(folder / "sat.gltf", [obj_io.ObjGroup("bus", BOX, (0.1, 0.2, 0.3))])
    document = json.loads(path.read_text())
    (folder / "sat.bin").write_bytes(base64.b64decode(document["buffers"][0]["uri"].split(",", 1)[1]))
    document["buffers"][0]["uri"] = "sat.bin"
    path.write_text(json.dumps(document))
    return path


def test_the_options_show_a_gltf_files_own_units_and_up_axis(qtbot, tmp_path):
    """glTF fixes metres and +Y up: shown, and not to be changed; an STL
    file asks for both, as an .obj does."""
    from spacemissionstudio.gui.model_editor_dialog import _ImportOptionsDialog

    gltf = _ImportOptionsDialog(tmp_path / "sat.glb", True)
    qtbot.addWidget(gltf)
    assert gltf.units.currentData() == "m" and gltf.up_axis.currentData() == "y"
    assert not gltf.units.isEnabled() and not gltf.up_axis.isEnabled()
    stl = _ImportOptionsDialog(tmp_path / "part.stl", True)
    qtbot.addWidget(stl)
    assert stl.units.isEnabled() and stl.up_axis.isEnabled()


def test_an_stl_file_imports_as_a_part(qtbot, tmp_path):
    """An STL in millimetres becomes one mesh part drawn in metres."""
    path = tmp_path / "bracket.stl"
    path.write_text("solid bracket\n" + "".join(
        "facet normal 0 0 0\nouter loop\n" + "".join(f"vertex {x} {y} {z}\n" for x, y, z in BOX.vertices[t] * 1000)
        + "endloop\nendfacet\n" for t in BOX.triangles) + "endsolid bracket\n")
    dialog = _editor(qtbot)
    assert dialog.import_obj(path, units="mm") == ["bracket"]
    dialog.recompute_now()
    part = next(p for p in dialog.derived.parts if p.name == "bracket")
    assert part.error is None and np.ptp(part.mesh.vertices, axis=0) == pytest.approx([1.0, 2.0, 3.0])


def test_a_gltf_file_imports_in_its_own_frame_with_its_buffer_copied(qtbot, tmp_path):
    """The model records metres and +Y up whatever was asked, and the .bin
    goes with the .gltf into models/."""
    source = tmp_path / "cad"
    source.mkdir()
    path = _gltf_with_bin(source)
    scenario_dir = tmp_path / "scenario"
    scenario_dir.mkdir()
    dialog = _editor(qtbot, base_dir=scenario_dir)
    assert dialog.import_obj(path, units="mm", up_axis="z", copy_to_scenario=True) == ["bus"]
    mesh = dialog.model().meshes[0]
    assert (mesh.path, mesh.units, mesh.up_axis) == ("models/sat.gltf", "m", "y")
    assert (scenario_dir / "models" / "sat.bin").is_file()
    dialog.recompute_now()
    bus = next(p for p in dialog.derived.parts if p.name == "bus")
    assert bus.error is None and np.ptp(bus.mesh.vertices, axis=0) == pytest.approx([1.0, 2.0, 3.0], abs=1e-6)
    assert dialog.model().parts[0].color == pytest.approx([0.1, 0.2, 0.3])


@pytest.mark.parametrize("chosen, typed, written", [
    ("glTF binary (*.glb)", "sat-1.glb", "sat-1.glb"),
    ("glTF binary (*.glb)", "sat-1", "sat-1.glb"),
    ("Wavefront OBJ (*.obj)", "sat-1.obj", "sat-1.obj"),
])
def test_the_model_exports_as_gltf_or_obj(qtbot, tmp_path, monkeypatch, chosen, typed, written):
    """Export mesh... writes by the extension typed, or the filter's when none is."""
    from spacemissionstudio.gui import model_editor_dialog

    dialog = _editor(qtbot)
    dialog.add_part("box")
    dialog.recompute_now()
    monkeypatch.setattr(model_editor_dialog.QFileDialog, "getSaveFileName",
                        lambda *a, **k: (str(tmp_path / typed), chosen))
    monkeypatch.setattr(model_editor_dialog, "report", lambda *a, **k: None)
    dialog.export_button.click()
    read = mesh_files.read_mesh(tmp_path / written, *(mesh_files.fixed_frame(tmp_path / written) or ("m", "z")))
    assert len(read.groups) == 1
