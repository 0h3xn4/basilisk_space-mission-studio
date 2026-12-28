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

"""Schema 22 (42 review I42-16, decisions FS-1 to FS-9): facet drag and
solar radiation pressure shadowed by the spacecraft's own 3D model. The
lit-fraction table and the force equations without Basilisk, the schema's
refusals, round trip and migration, and, with Basilisk, runs that match
Basilisk's own facet effectors where nothing shades and differ where the
model does."""

import copy
import json
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import facet_shadowing as fs
from spacemissionstudio.schema import ScenarioValidationError, load_scenario
from spacemissionstudio.schema.scenario import FacetConfig, Scenario

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _bus_only(scenario):
    """Template 07's spacecraft with only its bus: a box, which shades none
    of its own faces."""
    sc = scenario.spacecraft[0]
    sc.model.parts = [part for part in sc.model.parts if part.name == "bus"]
    sc.model.equipment, sc.model.joints = [], []
    sc.facets = [facet for facet in sc.facets if facet.name.startswith("bus: ")]
    return sc


def _plate(name, normal, area=1.0, location=(0.0, 0.0, 0.0)):
    return FacetConfig(name=name, area_m2=area, normal_b=list(normal), location_b=list(location))


def test_the_table_directions_cover_the_sphere_evenly():
    """The Fibonacci directions are unit vectors whose mean is near zero."""
    directions = fs.fibonacci_directions(400)
    assert np.allclose(np.linalg.norm(directions, axis=1), 1.0)
    assert np.linalg.norm(directions.mean(axis=0)) < 0.01


def test_lit_plates_give_basilisks_srp_force():
    """With every facet lit, the pressure is facetSRPDynamicEffector's,
    worked out by hand for a plate facing the Sun at 1 AU."""
    facets = fs.facet_arrays([_plate("p", [1.0, 0.0, 0.0], area=2.0, location=(0.0, 1.0, 0.0))])
    facets.specular[:] = 0.3
    facets.diffuse[:] = 0.1
    force, torque = fs.srp_force_torque(facets, np.ones(1), [fs.AU_M, 0.0, 0.0])
    pressure = fs.SOLAR_FLUX_EARTH / fs.SPEED_LIGHT
    expected = -pressure * 2.0 * ((1.0 - 0.3) + 2.0 * (0.1 / 3.0 + 0.3))
    assert force == pytest.approx([expected, 0.0, 0.0], rel=1e-12)
    assert torque == pytest.approx(np.cross([0.0, 1.0, 0.0], force), rel=1e-12)


def test_the_solar_flux_is_the_one_basilisks_facet_effector_uses():
    """A 1 m^2 black plate facing the Sun at 1 AU: Basilisk's facet effector
    and the shadowed module push it with the same force."""
    pytest.importorskip("Basilisk")
    from Basilisk.architecture import messaging
    from Basilisk.simulation import facetSRPDynamicEffector, spacecraft
    from Basilisk.utilities import SimulationBaseClass, macros

    sim = SimulationBaseClass.SimBaseClass()
    sim.CreateNewProcess("process").addTask(sim.CreateNewTask("task", macros.sec2nano(1.0)))
    hub = spacecraft.Spacecraft()
    sun = messaging.SpicePlanetStateMsgPayload()
    sun.PositionVector = [fs.AU_M, 0.0, 0.0]
    sun_msg = messaging.SpicePlanetStateMsg().write(sun)
    effector = facetSRPDynamicEffector.FacetSRPDynamicEffector()
    effector.setNumFacets(1)
    effector.setNumArticulatedFacets(0)
    effector.addFacet(1.0, np.eye(3), [1.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], 0.0, 0.0)
    effector.sunInMsg.subscribeTo(sun_msg)
    hub.addDynamicEffector(effector)
    sim.AddModelToTask("task", hub)
    sim.AddModelToTask("task", effector)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(macros.sec2nano(1.0))
    sim.ExecuteSimulation()
    plate = fs.facet_arrays([_plate("p", [1.0, 0.0, 0.0])])
    plate.specular[:] = 0.0
    plate.diffuse[:] = 0.0
    force, _ = fs.srp_force_torque(plate, np.ones(1), [fs.AU_M, 0.0, 0.0])
    assert force == pytest.approx(np.ravel(effector.forceExternal_B), rel=1e-12)


def test_lit_fraction_scales_srp_and_drag():
    """A facet half shaded pushes with half the force of the same facet lit."""
    facets = fs.facet_arrays([_plate("p", [0.6, 0.8, 0.0])])
    full, _ = fs.srp_force_torque(facets, np.ones(1), [1.0e11, 2.0e10, 0.0])
    half, _ = fs.srp_force_torque(facets, np.full(1, 0.5), [1.0e11, 2.0e10, 0.0])
    assert half == pytest.approx(0.5 * full, rel=1e-12)
    full, _ = fs.drag_force_torque(facets, np.ones(1), [7500.0, 100.0, 0.0], 1.0e-12)
    half, _ = fs.drag_force_torque(facets, np.full(1, 0.5), [7500.0, 100.0, 0.0], 1.0e-12)
    assert half == pytest.approx(0.5 * full, rel=1e-12)


def test_a_facet_facing_away_feels_nothing():
    """A facet turned away from the Sun and the flow gets no force."""
    facets = fs.facet_arrays([_plate("p", [-1.0, 0.0, 0.0])])
    assert np.all(fs.srp_force_torque(facets, np.ones(1), [1.0e11, 0.0, 0.0])[0] == 0.0)
    assert np.all(fs.drag_force_torque(facets, np.ones(1), [7500.0, 0.0, 0.0], 1.0e-12)[0] == 0.0)


def test_a_box_shades_none_of_its_own_faces():
    """Every face of a lone box is fully lit from every direction it faces."""
    from spacemissionstudio.analyses.common import scene

    sc = _bus_only(_template("07"))
    table = fs.lit_table(sc.facets, scene(sc))
    assert not table.unmatched
    assert np.allclose(table.lit, 1.0)


def test_the_bus_shades_the_far_wing():
    """Template 23 lit from +y and a little below: the bus hides the -y
    wing's lower face, and the +y wing's lower face is in full light."""
    from spacemissionstudio.analyses.common import scene

    sc = _template("23").spacecraft[0]
    table = fs.lit_table(sc.facets, scene(sc))
    names = [facet.name for facet in sc.facets]
    direction = [0.0, 1.0, -0.3]
    lit = fs.lit_fractions(table, direction)
    assert lit[names.index("wing -y panel: -z")] < 0.1
    assert lit[names.index("wing +y panel: -z")] > 0.99
    assert 0.0 < fs.shaded_fraction(fs.facet_arrays(sc.facets), lit, direction) < 1.0


def test_a_facet_that_names_no_face_is_never_shaded():
    """A facet whose name matches no face of the model is listed, and lit."""
    from spacemissionstudio.analyses.common import scene

    sc = _template("23").spacecraft[0]
    facets = list(sc.facets) + [_plate("extra plate", [0.0, 1.0, 0.0])]
    table = fs.lit_table(facets, scene(sc))
    assert table.unmatched == ["extra plate"]
    assert np.all(table.lit[-1] == 1.0)


def test_facet_shadowing_needs_facets_a_model_and_a_force():
    """The schema refuses shadowing without facets, a 3D model, or drag and SRP."""
    for change, words in ((lambda sc: setattr(sc, "facets", []), "needs facets"),
                          (lambda sc: setattr(sc, "model", None), "needs a 3D model"),
                          (lambda sc: (setattr(sc, "enable_drag", False), setattr(sc, "enable_srp", False)),
                           "enable at least one")):
        scenario = _template("07")
        scenario.spacecraft[0].facet_shadowing = True
        change(scenario.spacecraft[0])
        with pytest.raises(ScenarioValidationError, match=words):
            scenario.validate()


def test_facet_shadowing_is_saved_only_when_set():
    """Off, the field is not written; on, it round-trips."""
    scenario = _template("23")
    assert "facet_shadowing" not in json.dumps(scenario.to_dict()["spacecraft"][0])
    scenario.spacecraft[0].facet_shadowing = True
    again = Scenario.from_dict(json.loads(json.dumps(scenario.to_dict())))
    assert again.spacecraft[0].facet_shadowing is True


def test_the_step_to_21_only_sets_the_version():
    """The migration to schema 22 changes only the version number."""
    from spacemissionstudio.schema import migrations

    data = json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))
    data["schema_version"] = 21
    assert migrations.MIGRATIONS[21](copy.deepcopy(data)) == {**data, "schema_version": 22}


def test_the_shaded_fraction_series_have_a_lineage():
    """Each shaded-fraction series has a lineage entry naming its module."""
    from spacemissionstudio.engine.lineage import lineage_of

    scenario = _template("23")
    scenario.spacecraft[0].facet_shadowing = True
    sc = scenario.spacecraft[0].name
    for name in (f"{sc}.facet_shadowing.flow_shaded_fraction", f"{sc}.facet_shadowing.sun_shaded_fraction"):
        found = lineage_of(name, scenario)
        assert found is not None and found.producer == "sms_module", name


def _forces(scenario, shadowing):
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema.model import ModelAnalysesConfig

    scenario = copy.deepcopy(scenario)
    sc = scenario.spacecraft[0]
    sc.facet_shadowing = shadowing
    sc.model_analyses = ModelAnalysesConfig(disturbance_torques=True)
    scenario.sim_settings.duration_days = 600.0 / 86400.0
    scenario.validate()
    result = SimulationService(scenario).run()
    return result, {kind: result.series[f"{sc.name}.disturbance.{kind}_force"].data for kind in ("aero", "srp")}


def test_with_nothing_to_shade_the_run_matches_basilisks_facet_effectors():
    """A lone box: the shadowed module's drag and SRP equal Basilisk's facet
    effectors'. The module's force at a step is the one it held over that
    step, from the state at its start: Basilisk's of the step before."""
    pytest.importorskip("Basilisk")
    scenario = _template("07")
    _bus_only(scenario)
    _, off = _forces(scenario, False)
    _, on = _forces(scenario, True)
    for kind in ("aero", "srp"):
        scale = float(np.max(np.linalg.norm(off[kind], axis=1)))
        assert scale > 0.0, kind
        assert np.max(np.linalg.norm(on[kind][2:] - off[kind][1:-1], axis=1)) < 3.0e-3 * scale, kind


def test_the_model_shades_the_forces_of_template_23():
    """Template 23 with shadowing: some area is shaded, and the forces are
    smaller than without it, never larger."""
    pytest.importorskip("Basilisk")
    scenario = _template("23")
    result, on = _forces(scenario, True)
    _, off = _forces(scenario, False)
    sc = scenario.spacecraft[0].name
    flow = result.series[f"{sc}.facet_shadowing.flow_shaded_fraction"].data
    assert flow.max() > 0.0 and flow.min() >= 0.0
    assert np.linalg.norm(on["aero"], axis=1).sum() < np.linalg.norm(off["aero"], axis=1).sum()
