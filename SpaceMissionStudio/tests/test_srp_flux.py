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
"""The solar flux each of Basilisk's radiation-pressure effectors really
uses (audit 2026-12 SIM-14).

The installed bsk 2.12.0 compiles its faceted SRP with 1368 W/m^2 at 1
AU, though astroConstants (Python and C header) says 1361, which the
cannonball model uses. These tests push a black 1 m^2 plate, or a
cannonball of 1 m^2 with a reflection coefficient of 1, at 1 AU from
the Sun, and read the flux back from the force. A Basilisk release that
changes either constant fails here, and so does a run record that names
the wrong one.
"""

import numpy as np
import pytest

from spacemissionstudio import constants
from spacemissionstudio.engine import environment_models


def _force_at_1_au(model: str) -> float:
    """|F| [N] one second after the start on a craft 1 AU from the Sun,
    from ``model`` "facet" (a black plate facing the Sun) or "cannonball"."""
    from Basilisk.architecture import astroConstants, messaging
    from Basilisk.simulation import facetSRPDynamicEffector, radiationPressure, spacecraft
    from Basilisk.utilities import SimulationBaseClass, macros

    sim = SimulationBaseClass.SimBaseClass()
    sim.CreateNewProcess("p").addTask(sim.CreateNewTask("t", macros.sec2nano(1.0)))
    craft = spacecraft.Spacecraft()
    craft.ModelTag = "plate"
    craft.hub.mHub = 100.0  # [kg]
    craft.hub.IHubPntBc_B = np.eye(3).tolist()  # [kg m^2]
    craft.hub.r_CN_NInit = [[astroConstants.AU * 1000.0], [0.0], [0.0]]  # [m] 1 AU on x
    craft.hub.v_CN_NInit = [[0.0], [0.0], [0.0]]
    sun = messaging.SpicePlanetStateMsgPayload()
    sun.PositionVector = [0.0, 0.0, 0.0]
    sun.PlanetName = "sun"
    sun_msg = messaging.SpicePlanetStateMsg().write(sun)
    if model == "facet":
        effector = facetSRPDynamicEffector.FacetSRPDynamicEffector()
        effector.setNumFacets(1)
        effector.setNumArticulatedFacets(0)
        # 1 m^2, facing the Sun (-x), no diffuse or specular reflection: it absorbs all.
        effector.addFacet(1.0, np.eye(3), [-1.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], 0.0, 0.0)
        effector.sunInMsg.subscribeTo(sun_msg)
    else:
        effector = radiationPressure.RadiationPressure()
        effector.area = 1.0  # [m^2]
        effector.coefficientReflection = 1.0
        effector.sunEphmInMsg.subscribeTo(sun_msg)
    effector.ModelTag = "srp"
    craft.addDynamicEffector(effector)
    sim.AddModelToTask("t", craft)
    sim.AddModelToTask("t", effector)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(macros.sec2nano(1.0))
    sim.ExecuteSimulation()
    force = effector.forceExternal_B if model == "facet" else effector.forceExternal_N
    return float(np.linalg.norm(np.asarray(force, dtype=float).ravel()))


def test_the_faceted_srp_uses_1368_w_m2_not_astroconstants():
    """A black 1 m^2 plate at 1 AU feels 1368 W/m^2 over c: the flux
    compiled into the faceted SRP, not astroConstants' 1361."""
    flux = _force_at_1_au("facet") * constants.SPEED_OF_LIGHT_M_S  # [W/m^2]
    assert flux == pytest.approx(environment_models.BASILISK_FACET_SRP_FLUX_W_M2, rel=1e-9)
    assert flux != pytest.approx(constants.SOLAR_FLUX_1AU_W_M2, rel=1e-3)


def test_the_cannonball_srp_uses_the_one_set_flux():
    """A cannonball of 1 m^2 with a reflection coefficient of 1 at 1 AU
    feels 1361 W/m^2 over c, the app's SOLAR_FLUX_1AU_W_M2."""
    flux = _force_at_1_au("cannonball") * constants.SPEED_OF_LIGHT_M_S  # [W/m^2]
    assert flux == pytest.approx(constants.SOLAR_FLUX_1AU_W_M2, rel=1e-9)


def test_the_solar_panel_uses_the_one_set_flux():
    """A 1 m^2 panel of efficiency 1 facing the Sun at 1 AU makes 1361 W:
    the power and the cannonball SRP use the same sunlight."""
    from Basilisk.architecture import astroConstants, messaging
    from Basilisk.simulation import simpleSolarPanel
    from Basilisk.utilities import SimulationBaseClass, macros

    sim = SimulationBaseClass.SimBaseClass()
    sim.CreateNewProcess("p").addTask(sim.CreateNewTask("t", macros.sec2nano(1.0)))
    state = messaging.SCStatesMsgPayload()
    state.r_BN_N = [astroConstants.AU * 1000.0, 0.0, 0.0]  # [m]
    state.sigma_BN = [0.0, 0.0, 0.0]
    state_msg = messaging.SCStatesMsg().write(state)
    sun = messaging.SpicePlanetStateMsgPayload()
    sun.PositionVector = [0.0, 0.0, 0.0]
    sun.PlanetName = "sun"
    sun_msg = messaging.SpicePlanetStateMsg().write(sun)
    panel = simpleSolarPanel.SimpleSolarPanel()
    panel.ModelTag = "panel"
    panel.setPanelParameters([-1.0, 0.0, 0.0], 1.0, 1.0)  # normal to the Sun, 1 m^2, efficiency 1
    panel.stateInMsg.subscribeTo(state_msg)
    panel.sunInMsg.subscribeTo(sun_msg)
    recorder = panel.nodePowerOutMsg.recorder()
    sim.AddModelToTask("t", panel)
    sim.AddModelToTask("t", recorder)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(macros.sec2nano(1.0))
    sim.ExecuteSimulation()
    assert recorder.netPower[-1] == pytest.approx(constants.SOLAR_FLUX_1AU_W_M2, rel=1e-9)  # [W]


def test_the_run_record_names_the_flux_each_model_uses():
    """The build journal gives a faceted spacecraft 1368 W/m^2 and a
    cannonball one 1361 W/m^2, each with where it comes from."""
    from pathlib import Path

    from spacemissionstudio.engine import build_journal
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema import load_scenario

    templates = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"

    for template, expected, source in (("26_", environment_models.BASILISK_FACET_SRP_FLUX_W_M2, "compiled into"),
                                       ("03_", constants.SOLAR_FLUX_1AU_W_M2, "astroConstants")):
        scenario = load_scenario(next(templates.glob(f"{template}*.json")))
        sc_config = scenario.spacecraft[0]
        assert sc_config.enable_srp and bool(sc_config.facets) == (template == "26_")
        service = SimulationService(scenario, journal=True)
        service.build(initialize=False)
        flux = service.journal.last(f"{sc_config.name}Srp", "SOLAR_FLUX_EARTH")
        assert flux.value == expected and flux.source == build_journal.BASILISK_DEFAULT
        assert flux.detail.startswith(source)
