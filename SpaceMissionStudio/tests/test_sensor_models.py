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

"""Schema 17 (42 review I42-07 and I42-08, decisions SEN-1 to SEN-8): the
GNSS receiver, fine sun sensor and accelerometer, and star tracker
blinding inside the loop. The models' geometry without Basilisk, the
schema's refusals, round trip and migration, and, with Basilisk, the
readings of a run of template 32 with the new sensors and a drift while
blinded."""

import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import blinded_navigation as bn
from spacemissionstudio.engine import sensor_models as sm
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.scenario import (NavigationErrorConfig, ScenarioValidationError, SensorConfig,
                                                scenario_text)

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
_GNSS = {"position_noise_m": 3.0, "velocity_noise_m_s": 0.05, "update_interval_s": 1.0}  # [m], [m/s], [s]
_FSS = {"nHat_B": [0.0, 0.0, 1.0], "fov_deg": 120.0, "noise_arcsec": 60.0}  # [-], [deg], [arcsec]
_DRIFT_DEG_H = 10.0  # [deg/h]


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


# -- the models, without Basilisk ------------------------------------------------------------------------------


def test_the_fine_sun_sensor_frame_is_right_handed_and_measures_two_angles():
    """The frame is orthonormal with the boresight third; a Sun 10 deg
    toward x reads alpha 10 deg, beta 0; toward y, beta."""
    x, y, n = sm.sensor_axes([0.0, 0.0, 2.0], [1.0, 0.0, 0.5])
    assert np.allclose(np.column_stack([x, y, n]).T @ np.column_stack([x, y, n]), np.eye(3))
    assert np.allclose(np.cross(x, y), n) and np.allclose(x, [1.0, 0.0, 0.0])
    tilt = math.radians(10.0)  # [rad]
    alpha, beta, off = sm.sun_angles([math.sin(tilt), 0.0, math.cos(tilt)], (x, y, n))
    assert alpha == pytest.approx(tilt) and beta == pytest.approx(0.0) and off == pytest.approx(tilt)
    alpha, beta, _ = sm.sun_angles([0.0, math.sin(tilt), math.cos(tilt)], (x, y, n))
    assert alpha == pytest.approx(0.0) and beta == pytest.approx(tilt)
    # an x axis along the boresight falls back to a body axis
    x2, _, n2 = sm.sensor_axes([1.0, 0.0, 0.0], [2.0, 0.0, 0.0])
    assert abs(float(x2 @ n2)) < 1e-12 and np.linalg.norm(x2) == pytest.approx(1.0)


def test_quantization_rounds_to_the_step():
    """A reading is rounded to the nearest multiple of its step; a step of 0 leaves it as it is."""
    assert sm.quantize(0.37, 0.1) == pytest.approx(0.4) and sm.quantize(0.37, 0.0) == 0.37


def test_a_gnss_fix_needs_a_low_orbit_and_an_antenna_facing_away_from_the_earth():
    """No fix above max_altitude_km, or with the antenna more than the
    largest zenith angle from the zenith; with neither set, always."""
    r = np.array([7000e3, 0.0, 0.0])  # [m]
    identity = np.eye(3)
    up, down = np.array([1.0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0])
    assert sm.gnss_fix_valid(r, identity, None, None, math.radians(90.0))
    assert sm.gnss_fix_valid(r, identity, up, 1000e3, math.radians(90.0))
    assert not sm.gnss_fix_valid(r, identity, up, 500e3, math.radians(90.0))  # 622 km above the 500 km limit
    assert not sm.gnss_fix_valid(r, identity, down, None, math.radians(90.0))
    side = np.array([math.cos(math.radians(80.0)), math.sin(math.radians(80.0)), 0.0])
    assert sm.gnss_fix_valid(r, identity, side, None, math.radians(90.0))
    assert not sm.gnss_fix_valid(r, identity, side, None, math.radians(70.0))


def test_a_star_tracker_is_blinded_as_the_model_analyses_say():
    """The Sun inside its exclusion plus the Sun's radius (not in umbra),
    the Earth's limb plus the atmosphere, or the Moon."""
    tracker = bn.Tracker("st", (0.0, 0.0, 1.0), sun_rad=math.radians(30.0), earth_rad=math.radians(20.0),
                         moon_rad=math.radians(10.0), atmosphere_m=100e3)
    au = 1.496e11  # [m]
    sun_in = au * np.array([math.sin(math.radians(25.0)), 0.0, math.cos(math.radians(25.0))])
    sun_out = au * np.array([math.sin(math.radians(40.0)), 0.0, math.cos(math.radians(40.0))])
    earth_far = np.array([0.0, 0.0, -7000e3])  # [m] behind the tracker
    assert bn.blinded(tracker, sun_in, True, earth_far, 6378e3)
    assert not bn.blinded(tracker, sun_in, False, earth_far, 6378e3)  # umbra
    assert not bn.blinded(tracker, sun_out, True, earth_far, 6378e3)
    # the Earth's limb: centre 80 deg off, angular radius asin(6478/7000) = 67.7 deg, + 20 deg exclusion
    earth_near = 7000e3 * np.array([math.sin(math.radians(80.0)), 0.0, math.cos(math.radians(80.0))])
    assert bn.blinded(tracker, None, True, earth_near, 6378e3)
    assert not bn.blinded(tracker, None, True, earth_near, 6378e3 - 2000e3)


def test_the_drift_grows_while_blinded_and_is_corrected_on_reacquisition():
    """theta = rate * time blinded, about a unit axis drawn at the start;
    0 once a tracker sees stars, and a new axis for the next period."""
    drift = bn.DriftState(math.radians(36.0) / 3600.0, np.random.default_rng(1))  # [rad/s]
    assert drift.step(0.0, False) == 0.0
    assert drift.step(10.0, True) == 0.0
    axis = drift.axis.copy()
    assert np.linalg.norm(axis) == pytest.approx(1.0)
    assert drift.step(110.0, True) == pytest.approx(math.radians(1.0))  # 100 s at 0.01 deg/s
    assert drift.step(120.0, False) == 0.0
    assert drift.step(130.0, True) == 0.0 and not np.allclose(drift.axis, axis)
    assert np.linalg.norm(bn.drift_mrp(axis, math.radians(4.0))) == pytest.approx(math.tan(math.radians(1.0)))


# -- the schema -----------------------------------------------------------------------------------------------


def test_the_new_kinds_validate_save_and_load(tmp_path):
    """A spacecraft with the three new sensors and a drift while blinded
    saves and loads unchanged; the drift is written only when set."""
    scenario = _template("32")
    sc = scenario.spacecraft[0]
    sc.sensors += [SensorConfig("gnss_receiver", "gnss", dict(_GNSS, nHat_B=[0.0, 0.0, -1.0])),
                   SensorConfig("fine_sun_sensor", "fss", dict(_FSS)),
                   SensorConfig("accelerometer", "acc", {"noise_m_s2": 1e-4, "bias_m_s2": [0.0, 0.0, 1e-5]})]
    sc.navigation_error = NavigationErrorConfig(blinded_drift_deg_h=_DRIFT_DEG_H)
    scenario.validate()
    path = tmp_path / "s.json"
    scenario.save(path)
    loaded = load_scenario(path)
    assert loaded.spacecraft[0].sensors == sc.sensors
    assert loaded.spacecraft[0].navigation_error.blinded_drift_deg_h == _DRIFT_DEG_H
    sc.navigation_error = NavigationErrorConfig(attitude_step_deg=0.01, attitude_bound_deg=0.1)  # [deg]
    assert "blinded_drift_deg_h" not in scenario_text(scenario)


@pytest.mark.parametrize("kind, params, reason", [
    ("fine_sun_sensor", {}, "needs params\\['nHat_B'\\]"),
    ("fine_sun_sensor", {"nHat_B": [0.0, 0.0, 1.0], "fov_deg": 200.0}, "fov_deg"),
    ("fine_sun_sensor", {"nHat_B": [0.0, 0.0, 1.0], "noise_arcsec": -1.0}, "noise_arcsec"),
    ("gnss_receiver", {"update_interval_s": 0.0}, "update_interval_s"),
    ("gnss_receiver", {"nHat_B": [0.0, 0.0, 0.0]}, "antenna"),
    ("gnss_receiver", {"max_zenith_angle_deg": 0.0}, "max_zenith_angle_deg"),
    ("accelerometer", {"bias_m_s2": [0.0, 1.0]}, "bias_m_s2"),
    ("accelerometer", {"saturation_m_s2": 0.0}, "saturation_m_s2"),
])
def test_the_schema_refuses_bad_params(kind, params, reason):
    """Each bad parameter of a new sensor kind is refused with a message that names it."""
    scenario = _template("32")
    scenario.spacecraft[0].sensors.append(SensorConfig(kind, "new", params))
    with pytest.raises(ScenarioValidationError, match=reason):
        scenario.validate()


def test_a_fine_sun_sensor_needs_the_sun_and_a_gnss_receiver_the_earth():
    """A fine sun sensor without the Sun in the scenario, and a GNSS receiver around another body,
    are refused."""
    scenario = _template("06")
    scenario.gravity.third_body_perturbers = []
    scenario.spacecraft[0].sensors.append(SensorConfig("fine_sun_sensor", "fss", dict(_FSS)))
    with pytest.raises(ScenarioValidationError, match="needs the Sun's position"):
        scenario.validate()
    mars = _template("30")
    mars.simulation_mode = "full_attitude"
    mars.spacecraft[0].sensors.append(SensorConfig("gnss_receiver", "gnss", {}))
    with pytest.raises(ScenarioValidationError, match="needs the Earth as the central body"):
        mars.validate()


def test_a_drift_out_of_range_is_refused_and_one_without_a_tracker_is_a_finding():
    """A negative drift while blinded is refused. A drift with a mounted star tracker gives no
    finding; with no tracker mounted (none can be blinded) it is a pre-run finding."""
    from spacemissionstudio.engine.scenario_checks import scenario_warnings

    scenario = _template("32")
    scenario.spacecraft[0].navigation_error = NavigationErrorConfig(blinded_drift_deg_h=-1.0)
    with pytest.raises(ScenarioValidationError, match="blinded_drift_deg_h"):
        scenario.validate()
    scenario.spacecraft[0].navigation_error = NavigationErrorConfig(blinded_drift_deg_h=_DRIFT_DEG_H)
    assert not [w for w in scenario_warnings(scenario) if getattr(w, "rule_id", "") == "navigation.blinding_no_tracker"]
    for sensor in scenario.spacecraft[0].sensors:
        sensor.mount = None
    assert [w for w in scenario_warnings(scenario) if getattr(w, "rule_id", "") == "navigation.blinding_no_tracker"]


def test_the_step_to_17_only_sets_the_version():
    """The migration from schema 16 to 17 changes nothing but the version."""
    from spacemissionstudio.schema import migrations

    data = json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))
    data["schema_version"] = 16
    assert migrations.MIGRATIONS[16](copy.deepcopy(data)) == {**data, "schema_version": 17}


def test_the_catalog_has_the_new_kinds():
    """The device catalogue has an entry of each new sensor kind, and each entry validates."""
    from spacemissionstudio.engine.device_catalog import catalog_entries_for_kind

    for kind in ("gnss_receiver", "fine_sun_sensor", "accelerometer"):
        entries = catalog_entries_for_kind(kind)
        assert entries
        for entry in entries:
            scenario = _template("32")
            scenario.spacecraft[0].sensors.append(SensorConfig(kind, "device", dict(entry.params)))
            scenario.validate()


def test_the_new_series_have_a_lineage():
    """Each new series has a lineage rule, with the producer (SMS module or Basilisk message) that makes it."""
    from spacemissionstudio.engine.lineage import lineage_of

    scenario = _template("32")
    scenario.spacecraft[0].sensors.append(SensorConfig("fine_sun_sensor", "fss", dict(_FSS)))
    sc = scenario.spacecraft[0].name
    for name, producer in ((f"{sc}.sensor.gnss.position", "sms_module"), (f"{sc}.sensor.fss", "sms_module"),
                           (f"{sc}.sensor.fss.valid", "sms_module"), (f"{sc}.sensor.acc.accel", "basilisk_message"),
                           (f"{sc}.navigation_error.blinding_drift", "sms_module")):
        found = lineage_of(name, scenario)
        assert found is not None and found.producer == producer, name


# -- a run (Basilisk) -----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def run():
    """Template 32 (a Sun-pointing smallsat whose star tracker is blinded
    for part of its orbit) with the three new sensors and a drift of
    10 deg/h while blinded."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.series_names import expected_series_names
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("32")
    sc = scenario.spacecraft[0]
    sc.sensors += [SensorConfig("gnss_receiver", "gnss", dict(_GNSS)),
                   SensorConfig("gnss_receiver", "gnss_down", dict(_GNSS, nHat_B=[0.0, 0.0, -1.0])),
                   SensorConfig("fine_sun_sensor", "fss", dict(_FSS)),
                   SensorConfig("accelerometer", "acc", {"noise_m_s2": 1e-4})]
    sc.navigation_error = NavigationErrorConfig(blinded_drift_deg_h=_DRIFT_DEG_H)
    scenario.validate()
    result = SimulationService(scenario).run()
    return scenario, result, expected_series_names(scenario)


def test_the_run_has_every_expected_series(run):
    """The run of the blinded template has every series that expected_series_names lists."""
    _scenario, result, expected = run
    assert set(expected) <= set(result.series)


def test_a_gnss_fix_is_the_truth_plus_its_noise(run):
    """Each axis' error has about the noise's standard deviation; with the
    antenna along -z of a Sun-pointing spacecraft the fix comes and goes."""
    scenario, result, _ = run
    sc = scenario.spacecraft[0].name
    fix, truth = result.series[f"{sc}.sensor.gnss.position"], result.series[f"{sc}.position_N"]
    error = fix.data - np.column_stack([np.interp(fix.time_s, truth.time_s, truth.data[:, k]) for k in range(3)])
    assert np.all(result.series[f"{sc}.sensor.gnss.valid"].data == 1.0)
    assert 0.0 < np.std(error) < 3.0 * _GNSS["position_noise_m"]
    velocity = result.series[f"{sc}.sensor.gnss.velocity"].data
    assert np.all(np.isfinite(velocity))
    down = result.series[f"{sc}.sensor.gnss_down.valid"].data[:, 0]
    assert 0.0 < down.mean() < 1.0
    assert np.all(np.isnan(result.series[f"{sc}.sensor.gnss_down.position"].data[down == 0.0]))


def test_a_fine_sun_sensor_reads_the_suns_angles_in_its_field_of_view(run):
    """Where valid the two angles are inside the half field of view;
    where not, they are empty."""
    scenario, result, _ = run
    sc = scenario.spacecraft[0].name
    angles, valid = result.series[f"{sc}.sensor.fss"], result.series[f"{sc}.sensor.fss.valid"].data[:, 0]
    assert valid.any()
    lit = angles.data[valid == 1.0]
    assert np.all(np.isfinite(lit)) and np.all(np.abs(lit) <= 60.0 + 0.1)
    assert np.all(np.isnan(angles.data[valid == 0.0]))


def test_the_accelerometer_reads_only_the_acceleration_that_is_not_gravity(run):
    """Template 32 has drag and SRP only: micro-g, not the 8 m/s^2 of
    gravity."""
    scenario, result, _ = run
    accel = result.series[f"{scenario.spacecraft[0].name}.sensor.acc.accel"].data
    assert np.max(np.abs(accel)) < 0.01


def test_the_drift_grows_at_its_rate_while_every_tracker_is_blinded(run):
    """The added error is 0 while a tracker sees stars, grows at
    10 deg/h while every one is blinded, and is in the attitude error the
    navigation error series show."""
    scenario, result, _ = run
    sc = scenario.spacecraft[0].name
    blind = result.series[f"{sc}.navigation_error.all_trackers_blinded"].data[:, 0]
    drift = result.series[f"{sc}.navigation_error.blinding_drift"]
    assert blind.any() and not blind.all()
    assert np.all(drift.data[blind == 0.0, 0] == 0.0)
    on = np.flatnonzero(blind == 1.0)
    start = on[0]
    end = start
    while end + 1 < len(blind) and blind[end + 1] == 1.0:
        end += 1
    rate = (drift.data[end, 0] - drift.data[start, 0]) / (drift.time_s[end] - drift.time_s[start])  # [deg/s]
    assert rate * 3600.0 == pytest.approx(_DRIFT_DEG_H, rel=1e-6)
    attitude = result.series[f"{sc}.navigation_error.attitude"].data[:, 0]
    assert attitude[end] == pytest.approx(drift.data[end, 0], abs=1e-6)
