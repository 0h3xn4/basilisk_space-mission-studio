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
"""Import nodes and couplings... in the thermal model editor (thermal
review R11): a node of the same name keeps its parts and takes the file's
capacitance and ranges, a new node is added, a conductor of the same name
is replaced, and couplings to nodes the model does not have are refused
with nothing changed."""

import copy
import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QFileDialog, QPushButton

from spacemissionstudio.schema.scenario import Scenario

pytestmark = pytest.mark.requires_gui

_TEMPLATE = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates" \
    / "33_microsat_thermal.json"


def _group(qtbot):
    from spacemissionstudio.gui.thermal_editor import ThermalGroup

    sc = Scenario.from_dict(json.loads(_TEMPLATE.read_text(encoding="utf-8"))).spacecraft[0]
    group = ThermalGroup(copy.deepcopy(sc.thermal), spacecraft_provider=lambda: sc)
    qtbot.addWidget(group)
    return group, sc.thermal


def test_import_merges_nodes_and_replaces_couplings(qtbot, tmp_path, monkeypatch):
    """The button reads the chosen files; the first node takes the file's
    capacitance and keeps its parts, a new node and a new radiative link
    come in, and the status line counts them."""
    group, thermal = _group(qtbot)
    first, second = thermal.nodes[0], thermal.nodes[1]
    nodes = tmp_path / "nodes.csv"
    nodes.write_text("node,capacitance_j_k,operating_low_c,operating_high_c\n"
                     f"{first.name},1234,-5,45\nboom tip,77,,\n", encoding="utf-8")
    couplings = tmp_path / "couplings.csv"
    couplings.write_text(f"type,name,node_a,node_b,value\nGL,,{first.name},boom tip,0.3\n"
                         f"GR,view,{second.name},boom tip,0.02\nGR,out,boom tip,SPACE,0.1\n", encoding="utf-8")
    monkeypatch.setattr(QFileDialog, "getOpenFileNames",
                        staticmethod(lambda *a, **k: ([str(nodes), str(couplings)], "")))
    button = next(b for b in group.findChildren(QPushButton) if b.text() == "Import nodes and couplings...")
    button.click()
    config = group.to_config()
    merged = next(n for n in config.nodes if n.name == first.name)
    assert (merged.capacitance_j_k, merged.operating_c, merged.parts) == (1234.0, [-5.0, 45.0], first.parts)
    assert merged.mass_kg is None and [n.name for n in config.nodes][-1] == "boom tip"
    assert (config.conductors[-1].name, config.conductors[-1].conductance_w_k) == (f"{first.name}-boom tip", 0.3)
    assert [(r.name, r.effective_area_m2) for r in config.radiative_links][-1] == ("view", 0.02)
    text = group.status_label.text()
    assert text.startswith("Imported 2 nodes, 1 conductors and 1 radiative links.") and "Left out 1" in text


def test_couplings_to_unknown_nodes_are_refused(qtbot, tmp_path):
    """A conductors file alone that names a node the model does not have
    changes nothing and says to import the nodes too."""
    group, thermal = _group(qtbot)
    before = group.to_config()
    couplings = tmp_path / "couplings.csv"
    couplings.write_text(f"node_a,node_b,value\n{thermal.nodes[0].name},ghost,1\n", encoding="utf-8")
    assert not group.import_csv([couplings])
    assert "(ghost); import the nodes too" in group.status_label.text()
    assert group.to_config() == before
    other = tmp_path / "other.csv"
    other.write_text("a,b\n1,2\n", encoding="utf-8")
    assert not group.import_csv([other])
    assert "no column capacitance_j_k" in group.status_label.text()
