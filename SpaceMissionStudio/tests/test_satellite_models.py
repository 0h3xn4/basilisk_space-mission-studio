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

"""What the templates' satellites are made of (decisions SM-1 to SM-6):
units of published sizes that do not stand in each other, a bus shell of a
credible mass, an equipment list that is the model's own, wings that fold
into the launcher, and drawn blankets that neither shade nor add thermal
nodes."""

import itertools
import json
import re
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import scenario_checks
from spacemissionstudio.model3d import equipment, kit, part_frames, raycast, satellites
from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.schema.base import content_text
from spacemissionstudio.schema.scenario import ModelJointConfig, ModelPartConfig, SpacecraftModelConfig, load_scenario
from spacemissionstudio.thermal import generate

TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
TEMPLATE_PATHS = sorted(TEMPLATES.glob("*.json"))
SOURCES_PAGE = Path(__file__).resolve().parents[1] / "docs" / "sources.md"

# The items of the templates' equipment lists and the parts of the model that are each of them.
_PLATFORM = {
    "structure": "bus|shelf|corner post|ring interface|separation ring", "solar array": "wing", "battery": "battery",
    "PCDU": "PCDU", "OBC": "OBC", "star tracker": "star tracker", "IMU": "IMU", "sun sensors (6)": "css-",
    "magnetometer": "magnetometer", "GNSS receiver": "GNSS", "reaction wheels (4)": "reaction wheel",
    "torque rods": "torque rod", "S-band transceiver": "S-band", "harness": "harness",
    "thermal hardware": "blanket|radiator|heat pipe", "trim masses": "trim mass"}
EQUIPMENT = {
    "03": {"structure": "bus|shelf|corner post|ring interface|separation ring", "solar array drives (2)": r"wing [-+]y drive", "solar wings (2)": "wing",
           "battery": "battery", "PCDU": "PCDU", "OBC": "OBC|GNSS", "star tracker": "star tracker",
           "Earth sensor": "Earth sensor", "IMU": "IMU", "sun sensors (6)": "css-",
           "reaction wheels (4)": "reaction wheel",
           "propulsion (tank, thrusters, valves)": "main engine|propellant|station-keeping thruster",
           "TT&C transponder": "S-band", "Ku-band amplifiers (12)": "tube amplifier",
           "Ku-band receivers and multiplexers": "receiver", "reflectors and feeds": "east|west|feed horn|earth deck",
           "harness": "harness", "trim masses": "trim mass",
           "thermal hardware (heat pipes, radiators, heaters)": "blanket|radiator|heat pipe"},
    "23": {**_PLATFORM, "payload allocation": "ultraviolet|X-ray|data processor|Sun instruments"},
    "26": {"solar array drives (2)": r"wing-\d drive", **_PLATFORM, "solar array": "wing|body array",
           "structure": _PLATFORM["structure"] + "|payload module web|telescope (mounting ring|strut)",
           "camera": "camera|telescope optics", "mass memory": "mass memory"},
}


def _models(path):
    return [(sc, sc.model) for sc in load_scenario(path).spacecraft]


@pytest.mark.parametrize("path", TEMPLATE_PATHS, ids=lambda p: p.stem[:2])
def test_the_bus_shell_has_a_credible_mass(path):
    """The bus panels weigh between 10 and 30 % of the parts' mass, and no
    part stands in for units that are not modelled (decision SM-1)."""
    for sc, model in _models(path):
        counted = [part for part in model.parts if part.counts_toward_mass]
        total = sum(part.mass_kg for part in counted)  # [kg]
        bus = next(part for part in counted if part.name == "bus")
        assert 0.10 <= bus.mass_kg / total <= 0.30, f"{path.name}: {sc.name}"
        assert not any(part.name == "internal equipment" for part in model.parts)
        others = [part for part in counted if part is not bus and part.mass_kg > 0.45 * total]
        assert not others, f"{path.name}: {sc.name}: {others}"


def _boxes(model, names):
    """The corners' extent [m] of each part of ``names`` in the body frame."""
    derived = model3d.derive(model, TEMPLATES)
    return {part.name: (np.min(part.mesh.vertices, axis=0), np.max(part.mesh.vertices, axis=0))
            for part in derived.parts if part.name in names and part.mesh is not None}


UNITS = re.compile(r"(battery|PCDU|OBC|IMU|GNSS receiver|S-band transceiver|reaction wheel \d|torque rod|payload unit|"
                   r"instrument unit|mass memory|tube amplifier|receiver|propellant feed|xenon|hosted|shelf|"
                   r"payload electronics|thruster power unit|star tracker electronics|experiment unit)( |$|\d)")


@pytest.mark.parametrize("path", TEMPLATE_PATHS, ids=lambda p: p.stem[:2])
def test_no_unit_stands_in_another(path):
    """The units inside a bus are apart (their extents along the body axes,
    1 mm allowed), and inside the bus."""
    for sc, model in _models(path)[:2]:
        names = {part.name for part in model.parts if UNITS.match(part.name)
                 and not re.search("rim$|ring$|wheel|strut", part.name)}
        boxes = _boxes(model, names | {"bus"})
        low, high = boxes.pop("bus")
        assert len(boxes) >= 5, f"{path.name}: {sc.name}"
        for name, (a, b) in boxes.items():
            assert np.all(a > low - 1e-9) and np.all(b < high + 1e-9), f"{path.name}: {sc.name}: {name} leaves the bus"
        for (one, (a, b)), (other, (c, d)) in itertools.combinations(boxes.items(), 2):
            assert np.any((b < c + 0.001) | (d < a + 0.001)), f"{path.name}: {sc.name}: {one} stands in {other}"


@pytest.mark.parametrize("number", sorted(EQUIPMENT))
def test_the_equipment_list_is_the_models(number):
    """Each item of the equipment list weighs what the model's parts of that
    item weigh, to its last digit (0.1 kg), every part belongs to one item,
    and the list says the model holds the mass (decision SM-2)."""
    path = next(p for p in TEMPLATE_PATHS if p.stem.startswith(number))
    sc, model = _models(path)[0]
    items = {item.name: item for item in sc.budgets.equipment}
    assert set(items) == set(EQUIPMENT[number])
    left = {part.name: part.mass_kg for part in model.parts if part.counts_toward_mass and part.mass_kg > 0.0}
    left |= {array.name: array.mass_kg for array in sc.solar_arrays}  # their mass is beside the model's
    for name, pattern in EQUIPMENT[number].items():
        mine = [part for part in left if re.match(pattern, part)]
        mass = sum(left.pop(part) for part in mine)  # [kg]
        assert items[name].mass_kg.value == pytest.approx(mass, abs=0.11), name  # [kg]
        assert items[name].mass_in_model, name
    assert not left
    assert sum(item.mass_kg.value for item in items.values()) == pytest.approx(sc.dry_mass_kg)


def test_template_38s_parts_carry_their_items_column_and_maturity():
    """Template 38's parts hold each item of its equipment list exactly,
    with the item's S-120 column and maturity."""
    sc, model = _models(next(p for p in TEMPLATE_PATHS if p.stem.startswith("38")))[0]
    held, listed = {}, {}
    for part in model.parts:
        if part.mass_kg > 0.0:
            key = (part.subsystem, part.maturity)
            held[key] = held.get(key, 0.0) + part.mass_kg
    for item in sc.budgets.equipment:
        key = (item.mass_column, item.maturity)
        listed[key] = listed.get(key, 0.0) + item.mass_kg.value
    assert held == pytest.approx(listed)


def test_units_far_from_the_earth_need_no_earth():
    """The geostationary satellites, the probes and the observatory at L2
    carry no torque rods, and the last two no GNSS receiver either."""
    for number, gnss in (("03", True), ("30", False), ("31", False), ("50", False)):
        _sc, model = _models(next(p for p in TEMPLATE_PATHS if p.stem.startswith(number)))[0]
        names = [part.name for part in model.parts]
        assert not any("torque rod" in name for name in names), number
        assert any("GNSS" in name for name in names) == gnss, number


def test_every_published_size_names_its_source():
    """Each entry of ``kit.PUBLISHED`` says what is published and where, and
    ``docs/sources.md`` lists every one of the pages."""
    page = SOURCES_PAGE.read_text(encoding="utf-8")
    for unit, (what, links) in kit.PUBLISHED.items():
        assert what and links, unit
        for link in links:
            assert link.startswith("https://"), unit
            assert link in page, f"{unit}: {link} is not on docs/sources.md"


def test_the_same_satellite_is_built_the_same_way_twice():
    """Placing the units takes no chance: two builds give equal models."""
    assert satellites.default_model() == satellites.default_model()


def test_wings_fold_against_the_bus_for_launch():
    """The default satellite has a stowed configuration, through its wings'
    joints, much narrower than the deployed one."""
    model = satellites.default_model()
    assert model.stowed == [] and part_frames.has_stowed(model)
    reach = {}
    for configuration in part_frames.CONFIGURATIONS:
        derived = model3d.derive(model, configuration=configuration)
        points = np.vstack([part.mesh.vertices for part in derived.parts if part.mesh is not None])
        reach[configuration] = float(np.max(np.ptp(points, axis=0)))  # [m]
    assert reach["stowed"] < 0.6 * reach["deployed"]


def test_a_driven_wing_hangs_on_a_drive_mechanism():
    """Decision SM-11: template 51's wings hang on solar array drives of
    the published masses, each between the bus's face and the wing's root;
    the shaft and what follows it turn with the wing, the housing does not,
    and nothing that turns touches the bus at any angle."""
    craft = load_scenario(TEMPLATES / "51_sun_tracking_solar_arrays.json").spacecraft[0]
    parts, joints = {part.name: part for part in craft.model.parts}, {joint.name: joint for joint in craft.model.joints}
    built = {part.name: part.mesh.vertices for part in model3d.derive(craft.model).parts if part.mesh is not None}
    face = float(built["bus"][:, 2].max())  # [m]
    for array, drives, mass_kg in ((craft.solar_arrays[0], ("drive slip ring", "drive housing", "drive flange",
                                                            "drive bearing", "drive shaft"), 4.0),  # [kg]
                                   (craft.solar_arrays[1], ("drive housing", "drive bearing", "drive shaft"), 1.36),
                                   (craft.solar_arrays[1], ("elevation drive", "elevation shaft 1",
                                                            "elevation shaft 2"), 1.36)):
        assert sum(parts[f"{array.name} {part}"].mass_kg for part in drives) == pytest.approx(mass_kg)
        turning = craft.model.joint_parts(joints[f"{array.name} drive"])
        assert set(craft.model.joint_parts(joints[f"{array.name} hinge"])) < set(turning)
        assert f"{array.name} drive shaft" in turning and f"{array.name} drive housing" not in turning
        assert min(np.abs(built[name][:, 2]).min() for name in turning) > face + 0.05  # [m] clear of the bus
        root = abs(array.hinge_position_b[2])  # [m]
        assert np.abs(built[f"{array.name} drive housing"][:, 2]).max() < root


def test_a_joint_with_an_angle_for_launch_is_a_stowed_configuration():
    """``has_stowed``: a joint without an angle for launch gives none."""
    parts = [ModelPartConfig("bus", "box"), ModelPartConfig("wing", "box", position_b_m=[0.0, 1.0, 0.0])]  # [m]
    model = SpacecraftModelConfig(parts=parts, joints=[ModelJointConfig("hinge", parts=["wing"])])
    assert not part_frames.has_stowed(model)
    model.joints[0].stowed_angle_deg = 90.0  # [deg]
    assert part_frames.has_stowed(model)


def _covered_box():
    """A 1 m cube in the surface model with a drawn blanket 3 mm over its
    +x face, a mast on its +z face and a drawn sail beside it, level with
    its +y face: none of the three in the surface model."""
    cube = {"x": 1.0, "y": 1.0, "z": 1.0}  # [m]
    return SpacecraftModelConfig(parts=[
        ModelPartConfig("bus", "box", dimensions_m=cube, mass_kg=10.0),  # [kg]
        ModelPartConfig("blanket", "box", dimensions_m={"x": 0.004, "y": 0.9, "z": 0.9}, position_b_m=[0.505, 0.0, 0.0],
                        in_surface_model=False),
        ModelPartConfig("mast", "box", dimensions_m={"x": 0.05, "y": 0.05, "z": 0.6}, position_b_m=[0.0, 0.0, 0.8],
                        in_surface_model=False),
        ModelPartConfig("sail", "box", dimensions_m={"x": 0.8, "y": 0.004, "z": 0.8}, position_b_m=[1.0, 0.503, 0.0],
                        in_surface_model=False)])  # [m]


def test_a_drawn_blanket_does_not_shade_the_face_it_covers():
    """A thin part drawn on a face of the surface model is that surface: a
    ray to the Sun starts above it. A mast on the face and a sail beside
    the cube still shade (decision SM-5)."""
    model = _covered_box()
    derived = model3d.derive(model)
    assert raycast.covers(model, derived) == {"blanket"}


def test_generate_gives_a_detailed_model_a_node_per_group():
    """The thermal nodes Generate proposes for a template's satellite: one
    for each part on the outside and one for each group of units inside,
    not one for each of its hundreds of parts (decision SM-6)."""
    model = satellites.default_model()
    nodes = generate.default_nodes(model)
    names = {nodes.get(part.name, part.name) for part in model.parts if part.mass_kg > 0.0}
    assert len(model.parts) > 100 and 5 <= len(names) <= 20
    assert "battery" in names


def test_generate_keeps_a_node_per_part_for_a_small_model():
    """A model of a few parts keeps a node for each of them."""
    model = _covered_box()
    for part in model.parts:
        part.mass_kg = 1.0  # [kg]
    nodes = generate.default_nodes(model)
    assert all(nodes.get(part.name, part.name) == part.name for part in model.parts)


def test_kept_mass_properties_are_not_shared_between_callers():
    """Decision SM-7: the mass properties of a shape are kept, and each
    caller gets its own arrays, so changing them changes no other's."""
    from spacemissionstudio.model3d import shapes

    size = {"x": 1.0, "y": 2.0, "z": 3.0}  # [m]
    first = shapes.mass_properties("box", size, 12.0, False)  # [kg]
    first.inertia_kg_m2[:] = 0.0
    first.center_of_mass_m[:] = 9.0  # [m]
    again = shapes.mass_properties("box", dict(reversed(size.items())), 12.0, False)  # [kg]
    assert np.allclose(np.diag(again.inertia_kg_m2), [13.0, 10.0, 5.0])  # [kg*m^2] m (b^2 + c^2) / 12
    assert np.allclose(again.center_of_mass_m, 0.0)


@pytest.mark.parametrize("path", TEMPLATE_PATHS, ids=lambda p: p.stem)
def test_the_content_text_is_the_text_of_asdict(path):
    """Decision SM-10: the key of the kept results, and the model's hash in
    the design check records, are made without a copy of every value. The
    text must stay the one that the records had."""
    scenario = load_scenario(path)
    for config in [scenario, *scenario.spacecraft, *(sc.model for sc in scenario.spacecraft if sc.model is not None)]:
        assert content_text(config) == json.dumps(asdict(config), sort_keys=True, default=str)


def test_a_model_in_use_stays_when_other_models_fill_the_cache(monkeypatch):
    """The scenes of the design checks go by their last use. They went by
    their age: with a full cache the two configurations of a model that is
    being edited pushed each other out, and each round built both again."""
    from spacemissionstudio.analyses import common

    monkeypatch.setattr(common, "_SCENES", {})
    monkeypatch.setattr(common, "_MAX_SCENES", 3)
    edited = load_scenario(next(TEMPLATES.glob("01_*.json"))).spacecraft[0]
    others = [load_scenario(next(TEMPLATES.glob(f"{n}_*.json"))).spacecraft[0] for n in ("02", "03", "06")]
    first = common.derived_and_scene(edited)
    for other in others:
        common.derived_and_scene(other)
        assert common.derived_and_scene(edited) is not None
    assert common.derived_and_scene(edited)[0] is first[0]
    assert len(common._SCENES) == 3


def test_one_round_of_checks_derives_and_places_each_model_once(monkeypatch):
    """Decision SM-10: the checks after an edit derived a model twice and
    placed its parts again for each mounted item. Template 32 needed 0.2 s
    so, with 12 items on 205 parts."""
    scenario = load_scenario(next(TEMPLATES.glob("32_*.json")))
    scenario_checks.plausibility_warnings(scenario, TEMPLATES)
    scenario.spacecraft[0].dry_mass_kg += 0.01
    derived, placed = [], []
    derive, placements = model3d.derive, part_frames.placements
    monkeypatch.setattr(model3d, "derive", lambda *a, **k: derived.append(1) or derive(*a, **k))
    monkeypatch.setattr(equipment, "placements", lambda *a, **k: placed.append(1) or placements(*a, **k))
    scenario_checks.plausibility_warnings(scenario, TEMPLATES)
    assert len(derived) == 1
    assert 0 < len(placed) < 12
