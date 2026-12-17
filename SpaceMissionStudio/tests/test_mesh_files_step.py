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

"""Review slice S11: STEP files read through the optional STEP reader
(cascadio), as glTF in metres with the STEP file's own axes, one part
per product; a clear message when the reader is not installed."""

import shutil
import sys
import types
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.model3d import mesh_files
from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.model3d.obj_io import ObjError
from spacemissionstudio.schema.scenario import ModelMeshConfig, ModelPartConfig, SpacecraftModelConfig

STEP = Path(__file__).parent / "data" / "step" / "boxes_mm.step"


def _extent(group) -> tuple:
    vertices = group.mesh.vertices
    return tuple(vertices.min(axis=0)), tuple(vertices.max(axis=0))


def test_step_is_a_kind_whose_unit_is_fixed_and_up_axis_asked():
    """A STEP file (.step or .stp, any case) is read in metres; the up axis
    stays the user's choice, unlike glTF, where both are fixed."""
    assert mesh_files.kind("model.STP") == ".stp" and mesh_files.is_step("a.Step")
    assert mesh_files.fixed_frame("a.step") == ("m", None)
    assert mesh_files.frame_for("a.step", "mm", "y") == ("m", "y")
    assert mesh_files.frame_for("a.glb", "mm", "z") == ("m", "y")
    assert mesh_files.frame_for("a.stl", "mm", "x") == ("mm", "x")


def test_without_the_step_reader_the_message_says_how_to_install_it(monkeypatch):
    """No cascadio: reading a STEP file fails with the install command and
    the formats that need nothing more."""
    monkeypatch.setattr(mesh_files, "step_available", lambda: False)
    with pytest.raises(ObjError, match=r'pip install "spacemissionstudio\[step\]".*glTF, STL or \.obj'):
        mesh_files.read_mesh(STEP)


def test_a_file_the_reader_cannot_read_is_an_obj_error(monkeypatch, tmp_path):
    """The reader gives nothing (not a STEP file) or raises: both are an
    ObjError that names the file, as for the other mesh kinds."""
    path = tmp_path / "broken.step"
    path.write_text("not a step file")
    fake = types.SimpleNamespace(load=lambda *args, **kwargs: b"")
    monkeypatch.setattr(mesh_files, "step_available", lambda: True)
    monkeypatch.setitem(sys.modules, "cascadio", fake)
    with pytest.raises(ObjError, match="broken.step: not a STEP file"):
        mesh_files.read_step(path)

    def fails(*args, **kwargs):
        raise RuntimeError("bad entity #12")

    fake.load = fails
    with pytest.raises(ObjError, match=r"the STEP reader failed \(RuntimeError: bad entity #12\)"):
        mesh_files.read_step(path)


def test_the_reader_is_asked_for_a_fine_mesh_in_the_files_unit(monkeypatch, tmp_path):
    """The STEP bytes go to cascadio with the relative deflection and angle
    of the module, and its .glb is read with the user's up axis."""
    from spacemissionstudio.model3d import obj_io

    seen = {}

    def load(data, **kwargs):
        seen.update(kwargs, data=data)
        return b"glb"

    def read_gltf(path, units, up_axis, data):
        seen.update(units=units, up_axis=up_axis, glb=data)
        return obj_io.ObjFile(groups=[], warnings=[])

    path = tmp_path / "part.stp"
    path.write_bytes(b"ISO-10303-21;")
    monkeypatch.setattr(mesh_files, "step_available", lambda: True)
    monkeypatch.setitem(sys.modules, "cascadio", types.SimpleNamespace(load=load))
    monkeypatch.setattr(mesh_files, "read_gltf", read_gltf)
    mesh_files.read_mesh(path, units="mm", up_axis="y")
    assert seen["data"] == b"ISO-10303-21;" and seen["glb"] == b"glb"
    assert (seen["units"], seen["up_axis"]) == ("m", "y")
    assert seen["file_type"] == "step" and seen["tol_relative"] is True
    assert seen["tol_linear"] == mesh_files.STEP_RELATIVE_DEFLECTION
    assert seen["tol_angular"] == mesh_files.STEP_ANGLE_RAD


def test_a_step_file_in_millimetres_reads_in_metres_one_part_per_product():
    """With cascadio installed (CI installs the "step" extra): the two
    boxes of the test file, in mm, are two parts in metres, where the
    file puts them, with +z up kept."""
    pytest.importorskip("cascadio")
    read = mesh_files.read_mesh(STEP, up_axis="z")
    assert [group.name for group in read.groups] == ["bus", "boom"]
    bus, boom = read.groups
    assert np.allclose(_extent(bus), ((0.0, 0.0, 0.0), (1.0, 0.8, 0.6)), atol=1e-9)
    assert np.allclose(_extent(boom), ((1.0, 0.35, 0.25), (3.0, 0.45, 0.35)), atol=1e-9)
    assert len(bus.mesh.triangles) == 12  # flat faces: two triangles each


def test_a_model_with_a_step_mesh_has_the_boxes_mass_properties(tmp_path):
    """A model that names the STEP file (units m, +z up) derives the solid
    boxes' volumes, so a mass gives the right inertia."""
    pytest.importorskip("cascadio")
    shutil.copy(STEP, tmp_path / "boxes.step")
    model = SpacecraftModelConfig(
        meshes=[ModelMeshConfig(path="boxes.step", units="m", up_axis="z")],
        parts=[ModelPartConfig(name="bus", shape="mesh", mesh_index=0, mesh_group="bus", mass_kg=48.0)])
    derived = model3d.derive(model, base_dir=tmp_path)
    props = derived.mass_properties
    assert props.mass_kg == pytest.approx(48.0)
    assert props.center_of_mass_m == pytest.approx([0.5, 0.4, 0.3])
    assert props.inertia_kg_m2[0, 0] == pytest.approx(48.0 / 12.0 * (0.8 ** 2 + 0.6 ** 2))
