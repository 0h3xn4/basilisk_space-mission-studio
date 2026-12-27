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
"""Driven solar arrays in the ray-traced thermal scene (decisions MA-01
to MA-04): each Sun-tracking array is traced at the drive and hinge
angles the run recorded, the shading per pose and the exchange averaged
over the poses; the option is thermal section version 12, off by default
and written only when on. No Basilisk."""

import math
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.scenario import ModelPartConfig, SolarArrayConfig, SpacecraftModelConfig
from spacemissionstudio.schema.thermal import ThermalRadiationConfig, compact, required_version
from spacemissionstudio.thermal import analysis, geometry, radiation


def _wing(**kw) -> SolarArrayConfig:
    """A 2 m x 1 m wing on a drive, from (0, 0.5, 0) along +y, its cells facing +x at drive angle 0."""
    values = dict(name="wing", mass_kg=6.0, span_m=2.0, width_m=1.0, hinge_position_b=[0.0, 0.5, 0.0],
                  deploy_direction_b=[0.0, 1.0, 0.0], normal_b=[1.0, 0.0, 0.0], first_mode_hz=0.3,
                  damping_ratio=0.01, drive="sun_tracking")
    values.update(kw)
    return SolarArrayConfig(**values)


def _with_wing(wing=None):
    """A bus and a 1 m box in front of the wing's cells (x 0.5 to 1.5, y 1 to 2)."""
    model = SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=100.0),
        ModelPartConfig(name="box", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=5.0,
                        position_b_m=[1.0, 1.5, 0.0])])
    return model, geometry.build(model, arrays=[wing or _wing()])


def _facet(geom, key) -> int:
    return next(i for i, f in enumerate(geom.facets) if f.key == key)


def _poses(*drive_deg) -> radiation.Poses:
    """The wing at each drive angle in turn, undeflected."""
    return radiation.Poses({"wing": np.radians(drive_deg)}, {"wing": np.zeros(len(drive_deg))})


def test_a_driven_array_shades_where_the_run_turned_it():
    """Sun on -x: at drive angle 0 the wing stands between the Sun and the
    box's -x face and hides it; turned 90 deg it lies edge-on and the box
    is lit. Without poses the driven wing stays out of the scene, as
    before (RT-02)."""
    model, geom = _with_wing()
    box = _facet(geom, "box:-x")
    sun = np.array([[-1.0, 0.0, 0.0], [-1.0, 0.0, 0.0]])
    posed = radiation.lit_fractions(model, geom, sun, np.ones(2), samples=400, arrays=True, poses=_poses(0.0, 90.0))
    assert posed.lit[0, box] == pytest.approx(0.0, abs=1e-9)
    assert posed.lit[1, box] == pytest.approx(1.0, abs=0.02)
    plain = radiation.lit_fractions(model, geom, sun, np.ones(2), samples=400, arrays=True)
    assert plain.lit[:, box].tolist() == [1.0, 1.0]


def test_a_driven_array_is_shaded_on_its_own_cells_at_its_pose():
    """Sun on +x: at drive angle 0 the box hides about half of the wing's
    cells (its span from y 1 to 2 of 0.5 to 2.5); turned 180 deg the cells
    face -x, away from the Sun, and its back is the lit side."""
    model, geom = _with_wing()
    cells, back = _facet(geom, "solar array wing:cells"), _facet(geom, "solar array wing:back")
    sun = np.array([[1.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    posed = radiation.lit_fractions(model, geom, sun, np.ones(2), samples=400, arrays=True, poses=_poses(0.0, 180.0))
    assert posed.lit[0, cells] == pytest.approx(0.5, abs=0.05)
    assert posed.lit[1, back] == pytest.approx(0.5, abs=0.05)


def test_a_driven_array_hides_the_planet_where_the_run_turned_it():
    """The planet small and on -x: the wing at drive angle 0 hides it from
    the box's -x face, edge-on at 90 deg it does not."""
    model, geom = _with_wing()
    box = _facet(geom, "box:-x")
    nadir = np.array([[-1.0, 0.0, 0.0], [-1.0, 0.0, 0.0]])
    found = radiation.planet_fractions(model, geom, nadir, np.radians([0.5, 0.5]), samples=256, arrays=True,
                                       poses=_poses(0.0, 90.0))
    assert found.lit[0, box] == pytest.approx(0.0, abs=0.02) and found.lit[1, box] == pytest.approx(1.0, abs=0.02)


def test_the_exchange_is_averaged_over_the_poses_by_time():
    """Half the pass at drive angle 0 (cells toward the box) and half at
    180 deg (back toward it): each side's view factor to the box is half
    of the cells' at 0, the mean of the two poses' own factors."""
    model, geom = _with_wing()
    cells, back, box = (_facet(geom, k) for k in ("solar array wing:cells", "solar array wing:back", "box:-x"))
    both = radiation.view_factors(model, geom, rays=8000, arrays=True, poses=_poses(0.0, 0.0, 180.0, 180.0))
    at_0 = radiation.view_factors(model, geom, rays=8000, arrays=True, poses=_poses(0.0))
    at_180 = radiation.view_factors(model, geom, rays=8000, arrays=True, poses=_poses(180.0))
    assert 0.1 < at_0.matrix[cells, box] < 0.35 and at_0.matrix[back, box] == 0.0
    assert both.matrix == pytest.approx(0.5 * (at_0.matrix + at_180.matrix))
    assert both.matrix[cells, box] == pytest.approx(0.5 * at_0.matrix[cells, box], rel=0.15)
    assert both.matrix[back, box] == pytest.approx(0.5 * at_0.matrix[cells, box], rel=0.15)
    assert both.traced[cells] and both.traced[back]


def test_poses_round_the_angles_and_take_the_drive_angle_round_the_circle():
    """Angles within the step share a pose; a drive angle a turn on, or
    just past -180 deg, is the same as near +180 deg."""
    poses = radiation.Poses({"wing": np.radians([0.2, 0.4, 179.8, -180.1, 360.3])},
                            {"wing": np.radians([0.0, 0.0, 0.0, 0.0, 0.1])})
    index, found = poses.grouped(1.0)
    assert index[0] == index[1] == index[4] and index[2] == index[3] and len(found) == 2
    assert found[index[0]]["wing"] == pytest.approx((0.0, 0.0))
    assert abs(found[index[2]]["wing"][0]) == pytest.approx(math.pi)


def test_the_solve_takes_the_recorded_drive_angle_else_the_initial_one():
    """With driven_arrays the poses come from the run's drive and hinge
    angles; an angle not recorded is the initial one (here 30 deg and the
    5 deg deflection); without the option, or with no driven array, there
    are none."""
    wing = _wing(drive_initial_angle_deg=30.0, initial_deflection_deg=5.0)
    prepared = SimpleNamespace(geometry=SimpleNamespace(arrays={"wing": wing}))
    on = ThermalRadiationConfig(shading=True, arrays=True, driven_arrays=True)
    env = SimpleNamespace(time_s=np.arange(3.0), drive_rad={}, hinge_rad={})
    poses = analysis._poses(prepared, env, on)
    assert poses.drive_rad["wing"] == pytest.approx(np.radians([30.0] * 3))
    assert poses.hinge_rad["wing"] == pytest.approx(np.radians([5.0] * 3))
    env.drive_rad = {"wing": np.array([0.1, 0.2, 0.3])}
    assert analysis._poses(prepared, env, on).drive_rad["wing"].tolist() == [0.1, 0.2, 0.3]
    assert analysis._poses(prepared, env, ThermalRadiationConfig(shading=True, arrays=True)) is None
    fixed = SimpleNamespace(geometry=SimpleNamespace(arrays={"wing": _wing(drive="fixed")}))
    assert analysis._poses(fixed, env, on) is None


def test_driven_arrays_is_version_12_needs_arrays_and_is_off_by_default():
    """On, it saves version 12; off it is not written and the section
    keeps its version; it needs arrays."""
    assert required_version({"radiation": {"shading": True, "arrays": True, "driven_arrays": True}}) == 12
    assert required_version({"radiation": {"shading": True, "arrays": True, "driven_arrays": False}}) == 11
    assert ThermalRadiationConfig().driven_arrays is False
    ThermalRadiationConfig(shading=True, arrays=True, driven_arrays=True).validate("sc")
    with pytest.raises(ScenarioValidationError, match="driven_arrays needs arrays"):
        ThermalRadiationConfig(shading=True, driven_arrays=True).validate("sc")
    off = {"version": 11, "environment": {}, "solver": {},
           "radiation": {"shading": True, "exchange": False, "shading_samples": 64, "view_factor_rays": 4000,
                         "planet_shading": False, "arrays": True, "driven_arrays": False}}
    assert compact(off)["version"] == 11 and "driven_arrays" not in compact(off)["radiation"]


def test_the_parts_drawn_for_a_driven_array_give_way_to_its_traced_panel():
    """A 3D wing that a joint naming the array carries stays where it was
    drawn, so the traced panel takes its place: at drive angle 90 deg the
    box's -x face is lit (the drawn wing would hide it), and at 0 deg the
    cells are half lit, not hidden inside the drawn wing."""
    from spacemissionstudio.schema.model import ModelJointConfig

    drawn = ModelPartConfig(name="drawn wing", shape="panel", dimensions_m={"width": 1.0, "length": 2.0,
                                                                            "thickness": 0.025},
                            position_b_m=[0.0, 1.5, 0.0], mass_kg=0.0, counts_toward_mass=False,
                            rotation_deg=[0.0, 90.0, 0.0])
    model, _geom = _with_wing()
    model = SpacecraftModelConfig(parts=[*model.parts, drawn], joints=[ModelJointConfig(
        name="wing hinge", parts=["drawn wing"], origin_b_m=[0.0, 0.5, 0.0], axis_b=[0.0, 1.0, 0.0],
        solar_array="wing")])
    geom = geometry.build(model, arrays=[_wing()])
    assert radiation.drawn_for(model, [_wing()]) == {"drawn wing"}
    assert radiation.drawn_for(model, [_wing(name="other")]) == set()
    box, cells = _facet(geom, "box:-x"), _facet(geom, "solar array wing:cells")
    shade = radiation.lit_fractions(model, geom, np.array([[-1.0, 0.0, 0.0], [1.0, 0.0, 0.0]]), np.ones(2),
                                    samples=400, arrays=True, poses=_poses(90.0, 0.0))
    assert shade.lit[0, box] == pytest.approx(1.0, abs=0.02)
    assert shade.lit[1, cells] == pytest.approx(0.5, abs=0.05)


def test_a_wing_drawn_without_a_joint_gives_way_to_a_fixed_arrays_panel():
    """A fixed array traced with ``arrays`` (RT-02) and a wing drawn at its
    place without a joint (no mass of its own, as in template 27): the
    drawn wing leaves the scene, so the box still hides half of the
    cells from a Sun on +x instead of all of them (decision MA-05). A
    massless part away from the array, and a part with mass, stay."""
    drawn = ModelPartConfig(name="drawn wing", shape="panel", dimensions_m={"width": 1.0, "length": 2.0,
                                                                            "thickness": 0.025},
                            position_b_m=[0.0, 1.5, 0.0], mass_kg=0.0, counts_toward_mass=False,
                            rotation_deg=[0.0, 90.0, 0.0])
    aside = ModelPartConfig(name="antenna", shape="box", dimensions_m={"x": 0.1, "y": 0.1, "z": 0.1},
                            position_b_m=[0.0, -1.0, 0.0], counts_toward_mass=False)
    model, _geom = _with_wing(_wing(drive="fixed"))
    model = SpacecraftModelConfig(parts=[*model.parts, drawn, aside])
    geom = geometry.build(model, arrays=[_wing(drive="fixed")])
    scene = radiation._scene(model, geom, arrays=True)
    assert "drawn wing" not in scene.names and {"bus", "box", "antenna", "solar array wing"} <= set(scene.names)
    cells = _facet(geom, "solar array wing:cells")
    shade = radiation.lit_fractions(model, geom, np.array([[1.0, 0.0, 0.0]]), np.ones(1), samples=400, arrays=True)
    assert shade.lit[0, cells] == pytest.approx(0.5, abs=0.05)
    assert "drawn wing" in radiation._scene(model, geom).names  # not traced: the model as drawn
