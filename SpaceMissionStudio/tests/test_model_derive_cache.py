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
"""Review slice S8 (ME-10): the per-part derive cache gives exactly what a
fresh derive gives, re-places only what changed, keeps no stale parts and
can be used from two threads; the exact distance cuts the meshes down
first and still finds the same distance."""

import threading
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.model3d import measure, shapes
from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.model3d.geometry import Mesh
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.scenario import ModelMeshConfig, ModelPartConfig, SpacecraftModelConfig

TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _signature(derived) -> tuple:
    """Everything a derive gives, exactly (bytes of every array)."""
    def props(p):
        return None if p is None else (p.mass_kg, np.asarray(p.center_of_mass_m).tobytes(),
                                       np.asarray(p.inertia_kg_m2).tobytes())
    return (tuple(derived.errors), tuple(derived.warnings),
            tuple((p.name, p.error, None if p.mesh is None else (p.mesh.vertices.tobytes(), p.mesh.triangles.tobytes()),
                   props(p.mass_properties)) for p in derived.parts),
            tuple((f.name, f.group, f.area_m2, f.normal.tobytes(), f.centroid_m.tobytes()) for f in derived.faces),
            None if derived.facets is None else tuple(repr(f) for f in derived.facets),
            props(derived.computed), props(derived.mass_properties))


def _template_models():
    for path in sorted(TEMPLATES.glob("*.json")):
        for sc in load_scenario(path).spacecraft:
            if getattr(sc, "model", None) is not None:
                yield path, sc.model


def _model() -> SpacecraftModelConfig:
    return SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=100.0),
        ModelPartConfig(name="tank", shape="sphere", dimensions_m={"diameter": 0.6}, position_b_m=[0.0, 0.0, 0.0],
                        mass_kg=20.0, in_surface_model=False),
        ModelPartConfig(name="panel", shape="box", dimensions_m={"x": 0.02, "y": 1.0, "z": 0.8},
                        position_b_m=[0.0, 1.2, 0.0], rotation_deg=[0.0, 0.0, 30.0], mass_kg=5.0)])


def test_a_cached_derive_gives_exactly_what_a_fresh_one_gives_for_every_template():
    """Bit-identical (the S8 condition): deployed and stowed, a cache used
    once, twice, and in turn for both configurations."""
    cache = model3d.MeshCache()
    count = 0
    for path, model in _template_models():
        for configuration in model3d.CONFIGURATIONS:
            fresh = _signature(model3d.derive(model, path.parent, configuration=configuration))
            assert _signature(model3d.derive(model, path.parent, cache=cache, configuration=configuration)) == fresh
            assert _signature(model3d.derive(model, path.parent, cache=cache, configuration=configuration)) == fresh
            count += 1
    assert count > 10


def test_an_edit_re_places_only_the_part_it_changed(monkeypatch):
    """ME-10: moving one part, or excluding a face, re-places that part
    only; a mass change re-places nothing."""
    cache = model3d.MeshCache()
    model = _model()
    model3d.derive(model, cache=cache)
    built = []
    real = model3d._placed_part
    monkeypatch.setattr(model3d, "_placed_part", lambda part, *a: built.append(part.name) or real(part, *a))
    model3d.derive(model, cache=cache)
    assert built == []  # nothing changed: nothing rebuilt
    model.parts[2].position_b_m = [0.0, 1.3, 0.0]
    model.parts[0].mass_kg = 120.0  # a mass does not move a mesh
    model3d.derive(model, cache=cache)
    assert built == ["panel"]
    model.parts[0].excluded_faces = ["+z"]
    model3d.derive(model, cache=cache)
    assert built == ["panel", "bus"]


def test_the_cache_keeps_only_the_placements_of_the_last_derive():
    """Dragging a part through 20 positions keeps one placement per part."""
    cache = model3d.MeshCache()
    model = _model()
    for k in range(20):
        model.parts[2].position_b_m = [0.0, 1.2 + 0.01 * k, 0.0]
        model3d.derive(model, cache=cache)
    assert len(cache._placed) == len(model.parts)


def test_a_part_renamed_or_reshaped_is_placed_again():
    """A renamed or resized part is placed again, giving what a fresh derive
    gives."""
    cache = model3d.MeshCache()
    model = _model()
    model3d.derive(model, cache=cache)
    model.parts[0].name = "core"
    model.parts[1].dimensions_m = {"diameter": 0.7}
    derived = model3d.derive(model, cache=cache)
    assert [f.name.split(": ")[0] for f in derived.faces][:6] == ["core"] * 6
    assert _signature(derived) == _signature(model3d.derive(model))


def test_a_mesh_file_changed_on_disk_is_placed_again(tmp_path):
    """A mesh file saved again with other vertices is read and placed again."""
    path = tmp_path / "part.obj"
    def write(size):
        mesh = shapes.mesh("box", {"x": size, "y": size, "z": size})
        path.write_text("o block\n" + "".join(f"v {x} {y} {z}\n" for x, y, z in mesh.vertices)
                        + "".join(f"f {a + 1} {b + 1} {c + 1}\n" for a, b, c in mesh.triangles))
    write(1.0)
    model = SpacecraftModelConfig(meshes=[ModelMeshConfig(path=str(path))], parts=[
        ModelPartConfig(name="block", shape="mesh", mesh_index=0, mesh_group="block", mass_kg=1.0)])
    cache = model3d.MeshCache()
    first = model3d.derive(model, cache=cache)
    write(2.0)
    import os
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 10**9))
    second = model3d.derive(model, cache=cache)
    assert np.ptp(second.parts[0].mesh.vertices[:, 0]) == pytest.approx(2.0)
    assert np.ptp(first.parts[0].mesh.vertices[:, 0]) == pytest.approx(1.0)


def test_two_threads_deriving_with_one_cache_get_the_serial_result():
    """The editor derives in a worker and on the GUI thread with one cache."""
    model = _model()
    expected = _signature(model3d.derive(model))
    cache = model3d.MeshCache()
    results, problems = [], []

    def work():
        try:
            for _ in range(20):
                results.append(_signature(model3d.derive(model, cache=cache)))
        except Exception as exc:  # noqa: BLE001 -- the test reports it
            problems.append(exc)

    threads = [threading.Thread(target=work) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert problems == [] and len(results) == 60 and all(r == expected for r in results)


def _random_mesh(rng, center, count):
    """A closed, bumpy sphere of ``count``-ish triangles around ``center``."""
    mesh = shapes.mesh("sphere", {"diameter": 1.0}, segments=count)
    radii = 1.0 + 0.2 * rng.random(len(mesh.vertices))
    return Mesh(mesh.vertices * radii[:, None] + center, mesh.triangles)


@pytest.mark.parametrize("seed", range(6))
def test_cutting_the_meshes_down_keeps_the_exact_distance(monkeypatch, seed):
    """Cutting the meshes down first gives the same exact distance as
    measuring every triangle."""
    rng = np.random.default_rng(seed)
    a = _random_mesh(rng, np.zeros(3), 24)
    b = _random_mesh(rng, rng.normal(size=3) * 1.5 + [1.6, 0.0, 0.0], 12)
    cut = measure.distance(a, b)
    monkeypatch.setattr(measure, "_near_parts", lambda first, second: (first, second))
    whole = measure.distance(a, b)
    assert cut.exact and whole.exact
    assert cut.distance_m == pytest.approx(whole.distance_m, rel=1e-12, abs=1e-15)


def test_cutting_down_leaves_far_triangles_out():
    """A detailed hull against a small cap far along x: only the hull's
    triangles near the cap stay (review ME-10: 4 s before)."""
    hull = shapes.mesh("sphere", {"diameter": 2.0}, segments=64)
    cap = shapes.mesh("box", {"x": 0.1, "y": 0.1, "z": 0.1}).transformed(np.eye(3), [1.5, 0.0, 0.0])
    near_hull, near_cap = measure._near_parts(hull, cap)
    assert 0 < len(near_hull.triangles) < len(hull.triangles) / 4
    assert 0 < len(near_cap.triangles) < len(cap.triangles)  # its far face goes too
    assert measure.distance(hull, cap).distance_m == pytest.approx(0.45, abs=0.01)
