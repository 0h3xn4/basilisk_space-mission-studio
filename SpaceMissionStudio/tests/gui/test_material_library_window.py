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
"""The material library window of the thermal model editor (thermal
review R10): a library is typed, saved to a file and linked to the
spacecraft's 3D model, whose Coating cells then offer its materials; the
window says when the file and the model's copies differ; without a 3D
model the link is off and says why."""

import copy
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QPushButton

from spacemissionstudio.config import material_library as ml
from spacemissionstudio.schema.scenario import MaterialConfig, Scenario

pytestmark = pytest.mark.requires_gui

_TEMPLATE = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates" \
    / "33_microsat_thermal.json"


def _group(qtbot, tmp_path, with_model=True):
    from spacemissionstudio.gui.thermal_editor import ThermalGroup

    sc = Scenario.from_dict(json.loads(_TEMPLATE.read_text(encoding="utf-8"))).spacecraft[0]
    target = sc if with_model else NS(name=sc.name, model=None, solar_arrays=[])
    group = ThermalGroup(copy.deepcopy(sc.thermal), spacecraft_provider=lambda: target,
                         base_dir_provider=lambda: tmp_path)
    qtbot.addWidget(group)
    return group, target


def _button(widget, text):
    return next(b for b in widget.findChildren(QPushButton) if b.text() == text)


def _type(table, row, name, text):
    column = next(i for i, (field, _label, _kind) in enumerate(table.columns) if field == name)
    table.model_.setData(table.model_.index(row, column), text, Qt.ItemDataRole.EditRole)


def test_a_typed_library_is_saved_and_linked_to_the_model(qtbot, tmp_path, monkeypatch):
    """Add material, type its optics with end-of-life values, Save as...
    and Use in this spacecraft: the file holds the material, the model a
    copy marked library with the link, the form hears of it, and the face
    table's Coating cells offer it."""
    group, sc = _group(qtbot, tmp_path)
    _button(group, "Material library...").click()
    window = group.library_dialog
    assert window.isVisible() and not window.link_button.isEnabled()
    assert window.link_button.toolTip().startswith("Off: save the library")
    _button(window, "Add material").click()
    for name, text in (("name", "project white paint"), ("solar_absorptance", "0.2"),
                       ("solar_absorptance_eol", "0.5"), ("emissivity", "0.88"), ("eol_years", "10"),
                       ("source", "supplier datasheet WP-1")):
        _type(window.table, 0, name, text)
    path = tmp_path / "project.materials.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(path), "")))
    _button(window, "Save as...").click()
    assert [m.name for m in ml.read(path)] == ["project white paint"]
    assert window.link_button.isEnabled()
    with qtbot.waitSignal(group.model_changed, timeout=2000):
        window.link_button.click()
    copied = next(m for m in sc.model.materials if m.name == "project white paint")
    assert copied.library is True and copied.solar_absorptance_eol == 0.5 and copied.eol_years == 10.0
    assert sc.model.material_library.path == "project.materials.json"
    assert "are the file's" in window.status_label.text()
    coating = group.tables["faces"].itemDelegateForColumn(
        next(i for i, (f, _l, _k) in enumerate(group.tables["faces"].columns) if f == "coating"))
    assert "project white paint" in coating._choices(0)


def test_the_window_says_when_the_file_differs_and_unlinks(qtbot, tmp_path):
    """A model linked to a file that another scenario changed opens with
    the change named; Unlink keeps the copies as the model's own."""
    path = tmp_path / "lib.materials.json"
    ml.write(path, [MaterialConfig("project kapton", emissivity=0.7, source="handbook")])
    group, sc = _group(qtbot, tmp_path)
    ml.link(sc.model, path, tmp_path)
    ml.write(path, [MaterialConfig("project kapton", emissivity=0.75, source="handbook")])
    window = group.open_library()
    assert "changed: project kapton" in window.status_label.text()
    assert window.materials()[0].emissivity == 0.75  # the table shows the file
    with qtbot.waitSignal(group.model_changed, timeout=2000):
        _button(window, "Unlink").click()
    assert sc.model.material_library is None
    assert [m.library for m in sc.model.materials if m.name == "project kapton"] == [None]
    assert not window.unlink_button.isEnabled() and window.unlink_button.toolTip().startswith("Off:")


def test_without_a_3d_model_the_link_is_off_and_says_why(qtbot, tmp_path):
    """A spacecraft without a 3D model edits the library as a file only."""
    group, _sc = _group(qtbot, tmp_path, with_model=False)
    window = group.open_library()
    assert not window.link_button.isEnabled()
    assert window.link_button.toolTip() == ("Off: the spacecraft has no 3D model, whose materials the library "
                                            "feeds")
    assert window.status_label.text().startswith("No 3D model")
