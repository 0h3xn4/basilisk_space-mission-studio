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

"""Every spacecraft a user starts from has a real 3D model, not the 1 m
cube the 3D views draw without one (decisions MDL-1 to MDL-3): each
bundled template's spacecraft, a new spacecraft, the spacecraft presets
and the examples. The models are applied, so the stored mass properties
and facets are what they give. ``test_satellite_models.py`` checks what
the satellites are made of (decisions SM-1 to SM-6)."""

from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.model3d import kit, payloads, satellites, stock
from spacemissionstudio.model3d.geometry import rotation_matrix
from spacemissionstudio.schema.scenario import load_scenario

TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
TEMPLATE_PATHS = sorted(TEMPLATES.glob("*.json"))
# The templates about an offset centre of mass: the octagonal bus with a heavy unit to one side (28), and the
# boom and the camera (43).
OFF_CENTRE = {"28": (0.040, 0.0, -0.065333), "43": (0.020, 0.0, -0.040856)}  # [m]


def _spacecraft(path):
    scenario = load_scenario(path)
    return scenario, scenario.spacecraft


def _visible_shapes(model) -> int:
    return sum(1 for part in model.parts if part.visible)


def _is_a_box(model) -> bool:
    """A model that draws as one box: what the stock models replace."""
    visible = [part for part in model.parts if part.visible]
    return len(visible) <= 1 and all(part.shape == "box" for part in visible)


@pytest.mark.parametrize("path", TEMPLATE_PATHS, ids=lambda p: p.stem[:2])
def test_every_template_spacecraft_has_a_model_that_is_not_a_box(path):
    """Each spacecraft of each template has a 3D model that is more than one
    box, so no template is drawn as the fallback cube: at least a hundred
    visible parts (decision SM-1)."""
    _scenario, crafts = _spacecraft(path)
    for sc in crafts:
        assert sc.model is not None, f"{path.name}: {sc.name} has no 3D model"
        assert not _is_a_box(sc.model), f"{path.name}: {sc.name}'s model is a single box"
        assert _visible_shapes(sc.model) >= 100, f"{path.name}: {sc.name}'s model has too few parts"


@pytest.mark.parametrize("path", TEMPLATE_PATHS, ids=lambda p: p.stem[:2])
def test_every_template_model_builds_and_its_values_are_applied(path):
    """Each template's model builds without errors or warnings and the
    spacecraft's stored mass properties and facets are the model's (no
    'differ from the 3D model' warning when the template opens)."""
    scenario, crafts = _spacecraft(path)
    orbit_only = scenario.simulation_mode == "orbit_only"
    for sc in crafts:
        derived = model3d.derive(sc.model, TEMPLATES)
        assert derived.errors == [] and derived.warnings == [], f"{path.name}: {sc.name}"
        assert model3d.stale_fields(sc, derived, orbit_only=orbit_only) == [], f"{path.name}: {sc.name}"


@pytest.mark.parametrize("path", TEMPLATE_PATHS, ids=lambda p: p.stem[:2])
def test_the_models_keep_the_dry_mass_and_the_centre_of_mass(path):
    """A model's parts add up to the template's dry mass (flexible arrays
    and the segments of arms and booms excepted), and the centre of mass of
    the body and its arrays together is the body origin B, but for the
    templates about an offset one: the body of template 48 balances its
    single wing. In a full-attitude template each moment
    of inertia is that of a hollow or solid bus with its wings: from 0.7 to
    2.2 times the solid bus's own."""
    scenario, crafts = _spacecraft(path)
    for sc in crafts:
        hub = sc.dry_mass_kg - sum(part.mass_kg for part in
                                   [*sc.solar_arrays, *sc.hinged_segments, *sc.sliding_segments])
        mass = sum(part.mass_kg for part in sc.model.parts if part.counts_toward_mass)
        assert mass == pytest.approx(hub, abs=1e-6)
        arrays = sum((array.mass_kg * (np.array(array.hinge_position_b) + 0.5 * array.span_m * np.array(
            array.deploy_direction_b)) for array in sc.solar_arrays), np.zeros(3))  # [kg*m] about B
        centre = np.array(OFF_CENTRE.get(path.stem[:2], (0.0, 0.0, 0.0))) - arrays / hub  # [m]
        assert sc.center_of_mass_b_m == pytest.approx(centre, abs=1e-5)  # [m]
        if scenario.simulation_mode == "orbit_only":
            continue
        dims = next(part for part in sc.model.parts if part.name == "bus").dimensions_m
        width = dims.get("width_across_flats", dims.get("diameter"))
        size = [dims.get("x", width), dims.get("y", width), dims.get("z", dims.get("height"))]  # [m]
        bus = hub / 12.0 * np.array([size[1] ** 2 + size[2] ** 2, size[0] ** 2 + size[2] ** 2,
                                     size[0] ** 2 + size[1] ** 2])  # [kg*m^2] the solid bus alone
        moments = np.diag(np.asarray(sc.inertia_kg_m2).reshape(3, 3))
        assert np.all((moments / bus > 0.7) & (moments / bus < 2.2)), f"{path.name}: {sc.name}: {moments} vs {bus}"


def test_the_template_models_come_from_the_generator(tmp_path, monkeypatch, capsys):
    """``scripts/_generate_templates.py`` (through ``_template_models``)
    writes each template's spacecraft with exactly the model, mass
    properties and facets in the shipped file, so a regenerated template
    keeps them. (The generator writes template 03's orbit with other last
    digits, so only the spacecraft's model fields are compared; and the
    platform's maths library can change the last digit of a facet, as it
    did for template 28's octagon on Windows, so numbers agree to 1e-12.)"""
    import json

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import _generate_templates

    monkeypatch.setattr(_generate_templates, "OUT_DIR", tmp_path)
    _generate_templates.main()
    capsys.readouterr()
    fields = ("model", "dry_mass_kg", "center_of_mass_b_m", "inertia_kg_m2", "facets")
    for path in TEMPLATE_PATHS:
        shipped = json.loads(path.read_text(encoding="utf-8"))["spacecraft"]
        generated = json.loads((tmp_path / path.name).read_text(encoding="utf-8"))["spacecraft"]
        for one, other in zip(shipped, generated):
            assert _close({k: one.get(k) for k in fields}, {k: other.get(k) for k in fields}), \
                f"{path.name}: {one['name']}"


def _close(one, other) -> bool:
    """``one == other``, with each number to a relative 1e-12 (absolute
    1e-12 near zero)."""
    if isinstance(one, dict) and isinstance(other, dict):
        return one.keys() == other.keys() and all(_close(one[k], other[k]) for k in one)
    if isinstance(one, list) and isinstance(other, list):
        return len(one) == len(other) and all(_close(a, b) for a, b in zip(one, other))
    if isinstance(one, float) or isinstance(other, float):
        return isinstance(one, (int, float)) and isinstance(other, (int, float)) and \
            one == pytest.approx(other, rel=1e-12, abs=1e-12)
    return one == other


def test_default_model_is_a_spacecraft_not_a_box():
    """The model a new spacecraft starts with has a bus, two solar wings,
    antennas and sensors, weighs the default 100 kg, and is applied."""
    built = satellites.default_model()
    built.validate("new")
    names = {part.name for part in built.parts}
    assert {"bus", "S-band patch", "camera", "star tracker", "magnetometer"} <= names
    assert sum(1 for name in names if name.startswith("wing")) >= 6
    assert built.apply_mass_properties and not built.apply_facets  # drag and SRP start off
    derived = model3d.derive(built)
    assert derived.errors == [] and derived.warnings == []
    assert derived.mass_properties.mass_kg == pytest.approx(stock.DEFAULT_DRY_MASS_KG)
    assert np.allclose(derived.mass_properties.center_of_mass_m, 0.0, atol=1e-5)  # [m] the trims are set to the gram
    assert 0 < len(derived.facets) <= 40


def test_default_spacecraft_values_are_the_applied_model():
    """``default_spacecraft_values`` gives the new spacecraft's fields as
    applying the default model writes them: the mass properties, and no
    facets while drag and SRP are off (the default)."""
    full = satellites.default_spacecraft_values()
    orbit = satellites.default_spacecraft_values(orbit_only=True)
    assert full["dry_mass_kg"] == pytest.approx(100.0)
    assert len(full["inertia_kg_m2"]) == 9 and "facets" not in full
    assert "facets" not in orbit and orbit["model"].parts


@pytest.mark.parametrize("direction", [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1),
                                       (0.6, 0.0, 0.8), (0.3, -0.5, 0.2)])
def test_rotation_to_turns_local_z_onto_the_direction(direction):
    """``rotation_to`` gives the roll, pitch and yaw that turn a part's
    local +z axis (a cone's or cylinder's axis, a panel's normal) onto a
    body-frame direction."""
    turned = rotation_matrix(stock.rotation_to(direction)) @ np.array([0.0, 0.0, 1.0])
    assert np.allclose(turned, np.asarray(direction) / np.linalg.norm(direction))


def test_wings_put_their_cells_on_the_asked_face_along_the_asked_axis():
    """A wing's panel has its +z face (the cells) along the asked normal and
    its length along the side it leaves, for every pairing."""
    faces = ("+x", "-x", "+y", "-y", "+z", "-z")
    for normal in faces:
        for side in faces:
            if side[1] == normal[1]:
                continue
            m = kit.Satellite((1.0, 1.0, 1.0), 100.0)  # [m], [kg]
            m.wing(side, normal, panels=1, width_m=0.5, length_m=2.0)
            panel = next(p for p in m.parts if p.shape == "panel")
            rotation = rotation_matrix(panel.rotation_deg)
            assert np.allclose(rotation @ [0.0, 0.0, 1.0], stock.axis(normal))
            assert np.allclose(np.abs(rotation @ [0.0, 1.0, 0.0]), np.abs(stock.axis(side)))
            assert np.dot(panel.position_b_m, stock.axis(side)) > 0.5  # [m]


def test_finish_balances_the_centre_of_mass():
    """``Satellite.finish`` places the units and sets four trim masses, so
    the parts weigh the dry mass with the centre of mass at B even when an
    instrument is off centre."""
    m = kit.Satellite((0.8, 0.8, 1.0), 150.0)  # [m], [kg]
    satellites.services(m, tracker=("+x", (0.2, 0.0), (1.0, 0.0, 0.0)), patch=("-z", (0.3, 0.3)),
                        gnss=("+z", (0.3, 0.3)))
    payloads.telescope(m, "-z", diameter_m=0.2, out_m=0.12, inside_m=0.2, offset=(0.1, 0.1), mass_kg=24.0)  # [m], [kg]
    for number in range(1, 5):
        m.unit(f"payload unit {number}", (0.3, 0.2, 0.15), 8.0)  # [m], [kg]
    built = m.build()
    props = model3d.derive(built).mass_properties
    assert props.mass_kg == pytest.approx(150.0)
    assert np.allclose(props.center_of_mass_m, 0.0, atol=1e-5)  # [m] the trims are set to the gram
    trims = [p.mass_kg for p in built.parts if p.name.startswith("trim mass")]
    assert len(trims) == 4 and min(trims) >= 0.0 and sum(trims) == pytest.approx(3.0, abs=0.01)  # [kg] 2 %


def test_finish_refuses_units_that_leave_no_mass_for_the_bus():
    """The bus panels must keep their share of the mass: units too heavy
    for the dry mass are an error, not a negative bus."""
    m = kit.Satellite((1.0, 1.0, 1.0), 10.0)  # [m], [kg]
    m.unit("camera", (0.3, 0.3, 0.2), 12.0)  # [m], [kg]
    with pytest.raises(ValueError, match="for the bus panels"):
        m.build()


def test_spacecraft_presets_have_applied_models():
    """Each 'New from template...' preset comes with its 3D model, applied:
    the mass is the preset's, the stored inertia and facets are the
    model's."""
    from spacemissionstudio.engine.spacecraft_templates import SPACECRAFT_TEMPLATES

    for template in SPACECRAFT_TEMPLATES:
        sc = template.build()
        assert sc.model is not None and not _is_a_box(sc.model), template.name
        derived = model3d.derive(sc.model)
        assert derived.errors == [] and derived.warnings == [], template.name
        assert model3d.stale_fields(sc, derived) == [], template.name
        assert derived.mass_properties.mass_kg == pytest.approx(sc.dry_mass_kg)


def test_the_example_scenario_has_an_applied_model(tmp_path):
    """examples/build_a_scenario.py builds its satellite with a 3D model,
    applied, so the scenario it saves opens without a stale-model warning."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "build_a_scenario", Path(__file__).resolve().parents[1] / "examples" / "build_a_scenario.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    scenario = module.build_scenario()
    sc = scenario.spacecraft[0]
    assert sc.model is not None and not _is_a_box(sc.model)
    assert model3d.stale_fields(sc, model3d.derive(sc.model), orbit_only=True) == []
