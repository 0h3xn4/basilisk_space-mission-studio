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
"""The Generate dialog's choices in the generator (decision TG-01):
parts left out, parts sharing a node, a part's element size, shell and
material, a coating, the contact coefficient and the contact switches.
With no choice the model is what ``generate`` makes without options."""

from pathlib import Path

import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.thermal import generate, library

# Template 33 as it was before the detailed satellites: six parts.
_SIMPLE = Path(__file__).resolve().parent / "data" / "simple_satellites" / "33_microsat_thermal.json"


@pytest.fixture(scope="module")
def spacecraft():
    return load_scenario(_SIMPLE).spacecraft[0]


def _made(spacecraft, **parts):
    options = generate.GenerateOptions(element_size_m=0.1, parts=dict(parts))  # [m]
    return generate.generate(spacecraft, options=options)


def test_no_choice_makes_the_plain_meshed_model(spacecraft):
    """Options left at their defaults give the model of ``element_size_m``
    alone, with the cut and each part's node."""
    plain = generate.generate(spacecraft, element_size_m=0.1)
    made = _made(spacecraft)
    assert made.thermal == plain.thermal
    assert made.mesh is not None and len(made.mesh.elements) > 0
    assert made.owner == {name: name for name in ("bus", "array +y", "array -y", "radiator", "battery", "avionics")}


def test_a_part_left_out_has_no_node_and_no_conductor(spacecraft):
    """A part that is not included gets no node, no elements and no
    contact conductor; the preview draws it uncut, in no node."""
    made = _made(spacecraft, radiator=generate.PartChoice(include=False))
    assert "radiator" not in [n.name for n in made.thermal.nodes]
    assert all("radiator" not in (c.a, c.b) for c in made.thermal.conductors)
    assert "radiator" not in made.owner and len(made.mesh.by_part["radiator"]) == 1


def test_parts_given_one_node_name_share_it(spacecraft):
    """Two parts named into one node are one node of both parts; the
    contact between them goes, the other contacts move to the node."""
    made = _made(spacecraft, battery=generate.PartChoice(node="core"), avionics=generate.PartChoice(node="core"))
    core = next(n for n in made.thermal.nodes if n.name == "core")
    assert core.parts == ["battery", "avionics"]
    pairs = {(c.a, c.b): c.contact_area_m2 for c in made.thermal.conductors}
    assert pairs[("bus", "core")] == pytest.approx(0.05 + 0.09)  # [m^2] both mounts, summed
    assert made.owner["battery"] == made.owner["avionics"] == "core"


def test_a_part_keeps_its_element_size_shell_material_and_coating(spacecraft):
    """A part's own element size, thickness, conductivity, material and
    coating land on its node's mesh, the node and a face entry; the node's
    elements follow its size."""
    coarse = _made(spacecraft)
    made = _made(spacecraft, bus=generate.PartChoice(element_size_m=0.05, thickness_m=0.002,  # [m]
                                                     conductivity_w_m_k=120.0,  # [W/(m*K)]
                                                     material="aluminium_6061_t6", coating="white_paint_z93"))
    bus = next(n for n in made.thermal.nodes if n.name == "bus")
    assert (bus.mesh.element_size_m, bus.mesh.thickness_m, bus.mesh.conductivity_w_m_k) == (0.05, 0.002, 120.0)
    assert bus.material == "aluminium_6061_t6"
    assert [(f.part, f.face, f.coating) for f in made.thermal.faces] == [("bus", "", "white_paint_z93")]
    assert len(made.mesh.by_part["bus"]) > 3 * len(coarse.mesh.by_part["bus"])
    assert next(n for n in made.thermal.nodes if n.name == "radiator").mesh.element_size_m == 0.1


def test_the_contact_coefficient_and_switches(spacecraft):
    """The chosen coefficient goes on every contact conductor; with touching
    parts and mounts off there are none."""
    filled = generate.generate(spacecraft, options=generate.GenerateOptions(
        element_size_m=0.1, contact_coefficient_w_m2_k=library.FILLED_JOINT_W_M2_K))
    assert filled.thermal.conductors
    assert all(c.contact_coefficient_w_m2_k == pytest.approx(library.FILLED_JOINT_W_M2_K, abs=1e-3)
               for c in filled.thermal.conductors)
    none = generate.generate(spacecraft, options=generate.GenerateOptions(element_size_m=0.1, contacts=False,
                                                                          mounts=False))
    assert none.thermal.conductors == []
