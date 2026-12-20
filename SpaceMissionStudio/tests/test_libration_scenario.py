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
"""The libration_point orbit type in a scenario: validation, the file format
and real Basilisk runs with the rotating-frame results (idea I42-12)."""

import json
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.scenario import OrbitIC, Scenario, ScenarioValidationError

_TEMPLATE = (Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
             / "01_two_body_circular_orbit.json")


def _orbit(**changes) -> dict:
    orbit = {"type": "libration_point", "libration_system": "earth_moon", "libration_point": "L2",
             "libration_family": "halo", "libration_branch": "north", "libration_amplitude_km": 15000.0,
             "libration_phase_deg": 0.0}
    orbit.update(changes)
    return orbit


def _scenario(days=1.0, perturbers=("sun", "moon"), **orbit) -> Scenario:
    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    data["gravity"]["third_body_perturbers"] = list(perturbers)
    data["sim_settings"].update(duration_days=days, dynamics_task_rate_s=60.0, record_interval_s=3600.0)
    data["spacecraft"][0]["orbit"] = _orbit(**orbit)
    return Scenario.from_dict(data)


def test_a_libration_point_orbit_validates_and_round_trips():
    """A valid orbit passes and keeps every field through to_dict/from_dict."""
    scenario = _scenario()
    scenario.validate()
    orbit = scenario.to_dict()["spacecraft"][0]["orbit"]
    assert {key: orbit[key] for key in _orbit()} == _orbit()
    assert Scenario.from_dict(scenario.to_dict()).spacecraft[0].orbit == scenario.spacecraft[0].orbit


def test_other_orbit_types_save_no_libration_fields():
    """A template's orbit saves as before: the new fields are written only for the new type."""
    scenario = load_scenario(_TEMPLATE)
    orbit = scenario.to_dict()["spacecraft"][0]["orbit"]
    assert not any(key.startswith("libration_") for key in orbit)


def test_the_step_from_13_to_14_only_sets_the_version():
    """A version 13 file opens as it was (decision LP-14); a libration-point orbit needs version 14."""
    from spacemissionstudio.schema import migrations
    from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION
    from spacemissionstudio.schema.scenario import scenario_text

    data = json.loads(scenario_text(load_scenario(_TEMPLATE)))
    data["schema_version"] = 13
    assert migrations.MIGRATIONS[13](json.loads(json.dumps(data))) == {**data, "schema_version": 14}
    changes: list = []
    migrated = migrations.migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION
    assert {k: v for k, v in migrated.items() if k != "schema_version"} == \
        {k: v for k, v in data.items() if k != "schema_version"}


@pytest.mark.parametrize("changes, message", [
    ({"libration_system": "earth_mars"}, "libration_system"),
    ({"libration_point": "L6"}, "libration_point"),
    ({"libration_family": "vertical"}, "libration_family"),
    ({"libration_branch": "up"}, "libration_branch"),
    ({"libration_amplitude_km": 0.0}, "libration_amplitude_km must be > 0"),
    ({"libration_amplitude_km": 70000.0}, "<= 58,000 km"),
    ({"libration_amplitude_km": None}, "finite number"),
    ({"libration_phase_deg": float("nan")}, "finite number"),
])
def test_invalid_libration_fields_are_refused(changes, message):
    """Each field is checked, with the field's name in the message."""
    with pytest.raises(ScenarioValidationError, match=message):
        OrbitIC(**_orbit(**changes)).validate()


def test_the_system_needs_its_bodies():
    """A Sun-Earth orbit needs the Sun as a third body, an Earth-Moon one the Moon, and both the Earth
    as central body."""
    with pytest.raises(ScenarioValidationError, match="needs 'moon' in gravity.third_body_perturbers"):
        _scenario(perturbers=("sun",)).validate()
    with pytest.raises(ScenarioValidationError, match="needs 'sun' in gravity.third_body_perturbers"):
        _scenario(perturbers=("moon",), libration_system="sun_earth", libration_amplitude_km=200000.0).validate()
    scenario = _scenario()
    scenario.gravity.central_body = "moon"
    scenario.gravity.third_body_perturbers = ["earth", "sun"]
    with pytest.raises(ScenarioValidationError, match="needs gravity.central_body 'earth'"):
        scenario.validate()


def test_orbit_conversion_refuses_the_type():
    """The editor's type switch neither converts from nor to a libration-point orbit."""
    from spacemissionstudio.engine import orbit_conversion

    with pytest.raises(orbit_conversion.OrbitConversionError, match="libration-point orbit"):
        orbit_conversion.convert(OrbitIC(**_orbit()), "cartesian", "earth", "2030-01-01T00:00:00")
    with pytest.raises(orbit_conversion.OrbitConversionError, match="libration-point orbit"):
        orbit_conversion.convert(OrbitIC(type="cartesian", position_km=[7000.0, 0, 0], velocity_km_s=[0, 7.5, 0]),
                                 "libration_point")


def test_series_names_predict_the_rotating_frame_series():
    """The pre-run prediction lists the two rotating-frame series."""
    from spacemissionstudio.engine.series_names import expected_series_names

    names = expected_series_names(_scenario())
    assert {"sat-1.libration.position_R", "sat-1.libration.distance"} <= set(names)
    assert not any(".libration." in name for name in expected_series_names(load_scenario(_TEMPLATE)))


@pytest.mark.requires_basilisk
def test_start_state_matches_the_three_body_orbit_on_the_real_ephemeris():
    """The run's first sample, seen in the rotating frame of the DE430 Earth
    and Moon, is the periodic orbit's phase-0 state scaled by the real
    Earth-Moon distance."""
    from spacemissionstudio.engine import libration
    from spacemissionstudio.engine.initial_orbit import orbit_ic_to_rv

    scenario = _scenario()
    orbit_ic = scenario.spacecraft[0].orbit
    r, v = orbit_ic_to_rv(0.0, orbit_ic, scenario.epoch_utc)
    states = libration.spice_states(scenario.epoch_utc, [0.0])
    larger, smaller = libration.system_primaries("earth_moon", states["sun"], states["moon"])
    offset = libration.rotating_offset_m(r, libration.mass_ratio("earth_moon"), "L2", larger, smaller)[0]
    periodic = libration.periodic_orbit("earth_moon", "L2", "halo", 15000.0)
    distance = np.linalg.norm(smaller[0, :3] - larger[0, :3])
    expected = (np.array(periodic.state0[:3]) - [libration.point_x(periodic.mu, "L2"), 0, 0]) * distance
    assert offset == pytest.approx(expected, abs=1e-3)
    assert 300e6 < np.linalg.norm(r) < 500e6 and 0.0 < np.linalg.norm(v) < 2000.0  # [m], [m/s]


@pytest.mark.requires_basilisk
def test_a_run_stays_near_l2_for_its_first_days_and_has_its_results():
    """A 3-day Earth-Moon L2 halo run: the rotating-frame series exist with
    the predicted names, start at the periodic orbit, stay within the orbit's
    size, and the run notes the periodic orbit's period."""
    from spacemissionstudio.engine.series_names import expected_series_names
    from spacemissionstudio.engine.service import SimulationService

    scenario = _scenario(days=3.0)
    scenario.validate()
    result = SimulationService(scenario).run()
    assert set(expected_series_names(scenario)) == set(result.series)
    distance = result.series["sat-1.libration.distance"].data[:, 0]
    assert distance.max() < 60e6  # [m] the 15,000 km halo's largest distance is about 37,000 km
    position = result.series["sat-1.libration.position_R"]
    assert position.units == "m" and position.data.shape == (len(position.time_s), 3)
    notes = [w for w in result.warnings if getattr(w, "rule_id", None) == "libration.orbit"]
    assert len(notes) == 1 and "Earth-Moon L2 northern halo orbit, period 14." in notes[0]
    assert not any(getattr(w, "rule_id", None) == "libration.departed" for w in result.warnings)
    assert result.provenance.series_frames["sat-1.libration.position_R"] == "R"


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("orbit", [
    {"libration_family": "lissajous", "libration_amplitude_km": 8000.0, "libration_y_amplitude_km": 15000.0,
     "libration_z_phase_deg": 90.0},
    {"libration_point": "L4", "libration_family": "short_period", "libration_amplitude_km": 10000.0},
])
def test_a_lissajous_or_l4_run_starts_on_its_three_body_orbit(orbit):
    """FU-LP (LP-16, LP-17): the run starts on the CR3BP orbit, scaled by the real Earth-Moon distance, and
    notes the orbit; the rotating offset of an L4 orbit is measured from L4."""
    from spacemissionstudio.engine import libration
    from spacemissionstudio.engine.service import SimulationService

    scenario = _scenario(days=1.0, **orbit)
    scenario.validate()
    result = SimulationService(scenario).run()
    cr3bp = libration.orbit_of(scenario.spacecraft[0].orbit)
    start = np.array(cr3bp.state0[:3])
    xl, yl = libration.point_position(cr3bp.mu, scenario.spacecraft[0].orbit.libration_point)
    states = libration.spice_states(scenario.epoch_utc, [0.0])
    larger, smaller = libration.system_primaries("earth_moon", states["sun"], states["moon"])
    real = np.linalg.norm(smaller[0, :3] - larger[0, :3])  # [m] the Earth-Moon distance at the epoch
    expected = np.linalg.norm(start - [xl, yl, 0.0]) * real
    distance = result.series["sat-1.libration.distance"].data[:, 0]
    assert distance[0] == pytest.approx(expected, rel=1e-6)
    assert distance.max() < 3.0 * expected
    notes = [w for w in result.warnings if getattr(w, "rule_id", None) == "libration.orbit"]
    assert len(notes) == 1 and libration.FAMILY_LABELS[orbit["libration_family"]].split()[0].lower() in \
        notes[0].lower()


def test_the_step_from_17_to_18_only_sets_the_version():
    """A version 17 file opens as it was; the new points, families and Lissajous fields need version 18
    (FU-LP)."""
    from spacemissionstudio.schema import migrations
    from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION

    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    data["schema_version"] = 17
    assert migrations.MIGRATIONS[17](json.loads(json.dumps(data))) == {**data, "schema_version": 18}
    changes: list = []
    migrated = migrations.migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION >= 18
    assert {k: v for k, v in migrated.items() if k != "schema_version"} == \
        {k: v for k, v in data.items() if k != "schema_version"}
