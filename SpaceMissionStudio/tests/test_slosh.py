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

"""Schema 19 (42 review I42-10, decisions SL-1 to SL-6): propellant slosh
as a spring-mass or pendulum mode coupled to the hub. The stiffness,
damping, rest points and inertia without Basilisk, the schema's refusals,
round trip and migration, and, with Basilisk, the motion of a mode in a
run of template 32."""

import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import slosh
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.scenario import (ScenarioValidationError, SloshConfig, parse_scenario_text,
                                                scenario_text)

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _spring(**changes):
    values = dict(name="tank", model="spring_mass", mass_kg=4.0, position_b_m=[0.0, 0.0, 0.2], axis_b=[1.0, 0.0, 0.0],
                  frequency_hz=0.2, damping_ratio=0.01, initial_displacement_m=0.02)
    values.update(changes)
    return SloshConfig(**values)


def _pendulum(**changes):
    values = dict(name="tank", model="pendulum", mass_kg=4.0, position_b_m=[0.0, 0.0, 0.2], axis_b=[0.0, 0.0, -1.0],
                  length_m=0.15, damping_n_s_m=0.05)
    values.update(changes)
    return SloshConfig(**values)


def test_the_spring_gives_its_frequency_and_damping_ratio():
    """The spring-mass mode's stiffness and damping give back its frequency and damping ratio."""
    mode = _spring()
    k, c = slosh.spring_damper(mode)
    w = math.sqrt(k / mode.mass_kg)
    assert math.isclose(w / (2.0 * math.pi), 0.2) and math.isclose(c / (2.0 * mode.mass_kg * w), 0.01)


def test_rest_points_frames_and_inertia():
    """Rest points, the pendulum's frame and the slosh inertia added to the flight software's come
    out as set."""
    assert np.allclose(slosh.rest_point_b(_spring()), [0.0, 0.0, 0.2])
    assert np.allclose(slosh.rest_point_b(_pendulum()), [0.0, 0.0, 0.05])
    p1, p2, p3 = slosh.pendulum_frame([0.0, 0.0, -2.0])
    assert np.allclose(p1, [0.0, 0.0, -1.0]) and np.allclose(np.cross(p1, p2), p3)
    sc = _template("32").spacecraft[0]
    sc.slosh = [_spring()]
    assert np.allclose(slosh.inertia_kg_m2(sc), 4.0 * np.diag([0.04, 0.04, 0.0]))
    assert slosh.mass_kg(sc) == 4.0


def test_slosh_round_trips_and_is_left_out_when_unset():
    """Slosh modes come back unchanged from the saved text, and a spacecraft without them saves no
    slosh field."""
    scenario = _template("32")
    assert '"slosh"' not in scenario_text(scenario)
    scenario.spacecraft[0].slosh = [_spring(), _pendulum(name="ox")]
    scenario.validate()
    again = parse_scenario_text(scenario_text(scenario), "test")
    assert again.spacecraft[0].slosh == scenario.spacecraft[0].slosh


@pytest.mark.parametrize("mode, match", [
    (_spring(model="wave"), "model"),
    (_spring(mass_kg=0.0), "mass_kg"),
    (_spring(frequency_hz=0.0), "frequency_hz"),
    (_spring(axis_b=[0.0, 0.0, 0.0]), "axis_b"),
    (_pendulum(length_m=0.0), "length_m"),
    (_pendulum(damping_n_s_m=-1.0), "damping_n_s_m"),
    (_spring(mass_kg=500.0), "dry_mass_kg"),
])
def test_bad_slosh_modes_are_refused(mode, match):
    """Each bad slosh mode is refused with a message that names the problem."""
    scenario = _template("32")
    scenario.spacecraft[0].slosh = [mode]
    with pytest.raises(ScenarioValidationError, match=match):
        scenario.validate()


def test_slosh_needs_attitude_dynamics():
    """Slosh needs full_attitude dynamics: a scenario without them is refused."""
    scenario = _template("01")
    scenario.spacecraft[0].slosh = [_spring()]
    with pytest.raises(ScenarioValidationError, match="full_attitude"):
        scenario.validate()


def test_the_step_to_19_only_sets_the_version():
    """The migration to schema 19 changes only the version number."""
    from spacemissionstudio.schema import migrations

    data = json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))
    data["schema_version"] = 18
    assert migrations.MIGRATIONS[18](copy.deepcopy(data)) == {**data, "schema_version": 19}


def test_the_slosh_series_have_a_lineage():
    """Each slosh series has a lineage entry naming its module."""
    from spacemissionstudio.engine.lineage import lineage_of

    scenario = _template("32")
    sc = scenario.spacecraft[0].name
    for name in (f"{sc}.slosh.tank.displacement", f"{sc}.slosh.tank.angles"):
        found = lineage_of(name, scenario)
        assert found is not None and found.producer == "sms_module", name


def test_a_sloshing_mass_oscillates_at_its_frequency_and_moves_the_hub():
    """A run with a spring-mass mode oscillates at the mode's frequency and moves the hub, and
    records the expected series."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.series_names import expected_series_names
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("32")
    scenario.sim_settings.duration_days = 120.0 / 86400.0
    scenario.sim_settings.record_interval_s = 0.0
    scenario.sim_settings.dynamics_task_rate_s = 0.1
    scenario.spacecraft[0].slosh = [_spring(damping_ratio=0.0)]
    scenario.validate()
    result = SimulationService(scenario).run()
    assert set(expected_series_names(scenario)) <= set(result.series)
    sc = scenario.spacecraft[0].name
    rho = result.series[f"{sc}.slosh.tank.displacement"]
    data, t = rho.data[:, 0], rho.time_s
    assert math.isclose(data[0], 0.02, rel_tol=1e-6)
    crossings = t[1:][np.sign(data[1:]) != np.sign(data[:-1])]
    period = 2.0 * float(np.mean(np.diff(crossings)))  # [s]
    assert 1.0 / period > 0.2  # coupled to a free hub, the mode is above its held-hub frequency
    assert 1.0 / period < 0.3
    assert np.max(np.abs(data)) < 0.021  # no energy from nowhere
