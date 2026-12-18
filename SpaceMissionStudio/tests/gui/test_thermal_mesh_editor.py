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
"""The thermal model editor's mesh (decisions TM-01, TM-06): the Nodes
table's Element [m], Shell t [m] and Shell k columns hold a node's mesh
(blank Element: lumped), and Generate from the 3D model always meshes
(TM-09)."""

import copy
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

from spacemissionstudio.gui.thermal_editor import ThermalGroup
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.thermal import ThermalMeshConfig

pytestmark = pytest.mark.requires_gui

_TEMPLATE = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates" \
    / "33_microsat_thermal.json"


@pytest.fixture
def spacecraft():
    return load_scenario(_TEMPLATE).spacecraft[0]


def _group(qtbot, sc, thermal) -> ThermalGroup:
    group = ThermalGroup(copy.deepcopy(thermal), lambda: sc, lambda: _TEMPLATE.parent)
    qtbot.addWidget(group)
    return group


def test_the_nodes_table_holds_each_nodes_mesh(qtbot, spacecraft):
    """The Nodes table shows and edits each node's element size, shell
    thickness and conductivity, and a blank element size means lumped."""
    thermal = copy.deepcopy(spacecraft.thermal)
    for node in thermal.nodes:
        node.mesh = None
    thermal.nodes[0].mesh = ThermalMeshConfig(element_size_m=0.05, thickness_m=0.002)
    group = _group(qtbot, spacecraft, thermal)
    nodes = group.tables["nodes"]
    assert nodes.column_texts("mesh.element_size_m")[:2] == ["0.05", ""]
    assert nodes.column_texts("mesh.thickness_m")[0] == "0.002"
    assert group.to_config().nodes == thermal.nodes  # round trip: lumped nodes keep mesh None
    nodes.set_cell(1, nodes.column("mesh.element_size_m"), "0.1")
    nodes.set_cell(1, nodes.column("mesh.conductivity_w_m_k"), "120")
    assert group.to_config().nodes[1].mesh == ThermalMeshConfig(element_size_m=0.1, conductivity_w_m_k=120.0)
    nodes.set_cell(0, nodes.column("mesh.element_size_m"), "")
    with pytest.raises(ValueError, match=r"nodes\[0\]\.mesh\.thickness_m: give the element size too"):
        nodes.record(0, "nodes")


def test_generate_always_meshes(qtbot, spacecraft, monkeypatch):
    """Generate makes a meshed model, every node at the one suggested
    element size, and offers no lumped choice (TM-09)."""
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    group = _group(qtbot, spacecraft, spacecraft.thermal)
    assert not hasattr(group, "generate_mesh_combo")
    group.generate_button.click()
    dialog = group.generate_dialog  # TG-01: Generate opens its dialog; accept its preview
    qtbot.waitUntil(dialog.generate_button.isEnabled, timeout=60000)
    dialog.accept()
    nodes = group.to_config().nodes
    assert nodes and all(node.mesh is not None for node in nodes)
    assert len({node.mesh.element_size_m for node in nodes}) == 1
    assert "meshed: every node cut into elements" in group.status_label.text()
