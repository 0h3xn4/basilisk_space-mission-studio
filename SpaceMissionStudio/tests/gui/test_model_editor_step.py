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

"""Review slice S11 in the 3D model editor: a STEP file imports as one
part per product in metres, the import options ask only for the up axis,
and a missing STEP reader is said with the command that installs it."""

import shutil
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.model3d import mesh_files
from spacemissionstudio.model3d.obj_io import ObjError

pytestmark = pytest.mark.requires_gui

STEP = Path(__file__).resolve().parents[1] / "data" / "step" / "boxes_mm.step"


def _editor(qtbot, base_dir=None):
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog
    from spacemissionstudio.schema.scenario import SpacecraftModelConfig

    dialog = ModelEditorDialog(SpacecraftModelConfig(parts=[]), spacecraft_name="sat-1", base_dir=base_dir)
    qtbot.addWidget(dialog)
    return dialog


def test_the_options_fix_a_step_files_units_and_ask_its_up_axis(qtbot, tmp_path):
    """STEP: metres shown and fixed (the reader gives metres), the up axis
    left to choose, and the note says why."""
    from spacemissionstudio.gui.model_editor_dialog import _ImportOptionsDialog

    options = _ImportOptionsDialog(tmp_path / "sat.STEP", True)
    qtbot.addWidget(options)
    assert options.units.currentData() == "m" and not options.units.isEnabled()
    assert options.up_axis.isEnabled()
    assert "A STEP file says its unit" in options.layout().itemAt(0).widget().text()


def test_a_step_file_imports_one_part_per_product(qtbot, tmp_path):
    """With the STEP reader: the bus and the boom become two mesh parts,
    the mesh record keeps metres and the chosen up axis, and the bus is
    where the file puts it."""
    pytest.importorskip("cascadio")
    shutil.copy(STEP, tmp_path / "boxes.step")
    dialog = _editor(qtbot, base_dir=tmp_path)
    names = dialog.import_obj(tmp_path / "boxes.step", units="mm", up_axis="z")
    assert names == ["bus", "boom"]
    mesh = dialog.model().meshes[0]
    assert (mesh.units, mesh.up_axis) == ("m", "z")
    dialog.recompute_now()
    bus = next(p for p in dialog.derived.parts if p.name == "bus")
    assert np.allclose(bus.mesh.vertices.max(axis=0), [1.0, 0.8, 0.6], atol=1e-9)


def test_without_the_step_reader_the_import_says_how_to_install_it(qtbot, tmp_path, monkeypatch):
    """No cascadio: the import raises the reader's message (shown as the
    import error), and the model is unchanged."""
    monkeypatch.setattr(mesh_files, "step_available", lambda: False)
    dialog = _editor(qtbot, base_dir=tmp_path)
    with pytest.raises(ObjError, match=r"spacemissionstudio\[step\]"):
        dialog.import_obj(STEP)
    assert dialog.model().parts == [] and dialog.model().meshes == []


def test_a_step_mesh_is_derived_in_the_worker(qtbot, tmp_path):
    """Meshing a STEP file's solids takes a while, so a model with one is
    derived in the worker (design rule 6), whatever its size."""
    from spacemissionstudio.schema.scenario import ModelMeshConfig

    dialog = _editor(qtbot, base_dir=tmp_path)
    dialog._last_derive_s = 0.0
    assert not dialog._heavy()
    dialog._model.meshes.append(ModelMeshConfig(path="boxes.step", units="m", up_axis="z"))
    assert dialog._heavy()
