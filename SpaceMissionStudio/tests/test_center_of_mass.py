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
"""The center of mass in a run without attitude (end-to-end test 2027-01,
E2E-29, decision E2E-D9): drag, sunlight and each burn act at the body's
origin. With the center of mass beside it, they turned the spacecraft
faster and faster, until the run stopped."""

import json
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema.scenario import Scenario

_TEMPLATES = Path(__file__).parent.parent / "spacemissionstudio" / "scenarios" / "templates"
OFFSET_M = [0.0, 0.0, 0.24]


def _template(number: str, center_m, **settings) -> Scenario:
    data = json.loads(next(_TEMPLATES.glob(f"{number}_*.json")).read_text(encoding="utf-8"))
    for spacecraft in data["spacecraft"]:
        spacecraft["center_of_mass_b_m"] = list(center_m)
    data["sim_settings"].update(settings)
    return Scenario.from_dict(data)


def _halo(center_m) -> Scenario:
    """20 days on the halo orbit of template 50, with station keeping and steps of 10 minutes."""
    scenario = _template("50", center_m, duration_days=20.0).to_dict()
    scenario["spacecraft"][0]["libration_station_keeping"] = {
        "thrust_n": 0.1, "isp_s": 220.0, "propellant_kg": 5.0, "maneuver_interval_days": None, "min_delta_v_m_s": 0.001}
    return Scenario.from_dict(scenario)


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("make", [_halo, lambda center: _template("18", center, duration_days=0.25)],
                         ids=["halo orbit with station keeping", "low orbit with drag"])
def test_an_orbit_only_run_does_not_depend_on_the_center_of_mass(make):
    """It has no attitude, so the same orbit comes out, bit by bit."""
    from spacemissionstudio.engine.service import SimulationService

    at_origin, beside = (SimulationService(make(center)).run().series for center in ([0.0, 0.0, 0.0], OFFSET_M))
    assert set(at_origin) == set(beside)
    for name, series in at_origin.items():
        assert np.array_equal(series.data, beside[name].data, equal_nan=True), name


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("mode, center_m", [("orbit_only", [0.0, 0.0, 0.0]), ("full_attitude", OFFSET_M)])
def test_the_hub_of_the_run_and_its_record(mode, center_m):
    """Only a run with attitude has the scenario's center of mass, and the build journal says which one it has."""
    from spacemissionstudio.engine import build_journal
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("01", OFFSET_M)
    scenario.simulation_mode = mode
    service = SimulationService(scenario, journal=True)
    service.build()
    hub = next(iter(service.spacecraft_handles.values())).sc_object.hub
    assert np.ravel(hub.r_BcB_B).tolist() == center_m
    entry = next(e for e in service.journal.entries if e.attribute == "hub.r_BcB_B")
    assert list(entry.value) == center_m
    assert entry.source == (build_journal.FIELD if mode == "full_attitude" else build_journal.ENGINE_DEFAULT)
