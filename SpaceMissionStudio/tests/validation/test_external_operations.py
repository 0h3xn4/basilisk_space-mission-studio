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
"""The planner and the files (cases OPS-01, OPS-02 and FIL-01 to FIL-04):
the app against CS Group's Orekit, HiGHS, and other readers of the files."""

import numpy as np
import pytest
from external_cases import OPERATIONS
from external_check import agrees, reference, worst

pytestmark = [pytest.mark.requires_basilisk, pytest.mark.requirement("E-ST-40C 5.6.3.1", "E-ST-40C 5.6.4.1")]


@pytest.fixture
def planned(real_earth_orientation):
    import operations_fixtures as fixtures

    from spacemissionstudio.operations import analysis

    case = OPERATIONS
    targets = [{"name": name, "priority": priority, "activity": "image", "max_off_nadir_deg": case["off_nadir_deg"],
                "latitude_deg": north, "longitude_deg": east, "sun_elevation_deg": [case["sun_elevation_deg"], 90.0]}
               for name, north, east, priority in case["cities"]]
    made = fixtures.scenario(
        horizon={"start_utc": case["epoch_utc"] + "Z", "end_utc": "2030-01-02T20:30:00Z"}, targets=targets, requests=[],
        geometry={"source": "propagation", "step_s": 10.0}, spacecraft=[{"spacecraft": "eo-sat", "min_soc": 0.0, "agility": {
            "source": "limits", "max_rate_deg_s": 30.0, "max_acceleration_deg_s2": 30.0}}],
        scheduler={"seed": 1, "improvement_iterations": 60})
    made.gravity.central_body_degree, made.gravity.third_body_perturbers, made.gravity.albedo = 0, ["sun", "moon"], False
    craft, elements = made.spacecraft[0], case["elements"]
    craft.enable_drag = craft.enable_srp = False
    craft.orbit.semi_major_axis_km, craft.orbit.eccentricity = elements["axis_km"], 0.0
    craft.orbit.inclination_deg, craft.orbit.raan_deg = elements["inclination_deg"], elements["node_deg"]
    made.validate()
    return analysis.plan(made)


def test_the_windows_of_targets_agree_with_orekit(planned):
    """OPS-01: off-nadir angle, daylight and the horizon. Half a step of the planner's grid is allowed (VAL-8)."""
    theirs = reference("orekit_windows")["results"]
    for name, spans in theirs.items():
        ours = sorted((w.start_s, w.end_s) for w in planned.opportunities.windows if w.target == name)
        assert len(ours) == len(spans), name
        if spans:
            agrees("OPS-01", "start and end of the windows of a target", worst(ours, spans), 5.1, "s")


def test_the_plan_is_near_the_best_that_highs_finds(planned):
    """OPS-02: no plan can have more pictures of a priority than the program of whole numbers, which leaves the turns
    of the spacecraft out."""
    best = reference("highs_plan")["results"]["pictures"]
    done = [a.target for a in planned.plan.activities if a.kind == "acquisition"]
    ours = [sum(1 for c in OPERATIONS["cities"] if c[3] == p and c[0] in done) for p in (1, 2, 3)]
    agrees("OPS-02", "pictures of the first priority below the best possible plan", best[0] - ours[0], 0, "pictures")
    agrees("OPS-02", "all pictures below the best possible plan", sum(best) - sum(ours), 0, "pictures")

