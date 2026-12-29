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
"""The regression baseline (docs/transparency_audit.md, Phase 1a): every
template gives the outputs stored in ``tests/golden/``. See
``tests/golden_capture.py`` for what is captured and how it is compared.

A failure lists each output that changed. If the change is meant, record
each changed number in ``docs/changes.md`` (before and after) and rewrite the
baseline with ``python scripts/update_golden_outputs.py --write``.
"""

import copy
import json
import math
import warnings

import pytest

import golden_capture

pytestmark = pytest.mark.requires_basilisk


# About a minute or more each here (their budgets solve the re-entry), so
# "slow" as the repository marks such tests; CI runs them.
_SLOW = {"03_geo_station_keeping", "05_formation_flying_phasing", "24_formation_mean_element_control",
         "29_roe_formation_helix", "35_eo_operations_week", "36_constellation_operations",  # 35, 36: the plans
         "48_eo_detailed_thermal",  # its thermal analysis sizes the heaters on a meshed model (about 7 min)
         "33_microsat_thermal", "34_microsat_flexible_thermal"}  # meshed (TM-07): about 2 min each


@pytest.mark.parametrize("path", [pytest.param(p, marks=pytest.mark.slow) if p.stem in _SLOW else p
                                  for p in golden_capture.template_paths()], ids=lambda p: p.stem)
def test_every_template_gives_its_recorded_outputs(path, request):
    """Each template, run as ``spacemissionstudio run`` runs it (capped at
    6 hours of simulated time), with its lifetime, budget, Monte Carlo batch
    and Explain text, matches its stored fingerprint."""
    if path.stem.startswith("31_"):
        request.getfixturevalue("real_small_body_files")  # Eros needs the installed kernel, as its other tests do
    _check(path, golden_capture.GOLDEN / f"{path.stem}.json", golden_capture.SPAN_DAYS)


def _check(path, stored, span_days: float) -> None:
    """Capture ``path`` over ``span_days`` and compare it with ``stored``.
    On another standard library than the recording one, a "golden spread"
    warning in the log says how far it is from the baseline (audit CQ-06:
    what the template's cross-library tolerance is set from)."""
    golden = json.loads(stored.read_text(encoding="utf-8"))
    actual = golden_capture.capture(path, span_days)
    if golden.get("rng_library") != golden_capture.rng_library():
        beyond, largest = golden_capture.cross_library_spread(golden, actual)
        warnings.warn(f"golden spread {stored.parent.name}/{stored.stem} on {golden_capture.rng_library()}: "
                      f"{beyond} number(s) beyond {golden_capture.RELATIVE_TOLERANCE:g}, largest {largest:.3g} of "
                      "scale", stacklevel=2)
    problems = golden_capture.compare(golden, actual)
    assert not problems, f"{len(problems)} output(s) of {path.name} changed:\n" + "\n".join(problems[:200])


@pytest.mark.slow
@pytest.mark.parametrize("stem", sorted(golden_capture.LONG_SPANS))
def test_each_long_case_gives_its_recorded_outputs(stem):
    """The long cases (audit CQ-06): the template over its whole span
    (3, 14, 110 and 120 days), with its lifetime, budget and Explain text,
    matches its stored fingerprint in ``tests/golden/long/``."""
    _check(golden_capture.TEMPLATES / f"{stem}.json", golden_capture.LONG_GOLDEN / f"{stem}.json",
           golden_capture.LONG_SPANS[stem])


def test_every_template_has_a_recorded_fingerprint():
    """No template is left out of the baseline, and none is recorded that no longer exists."""
    templates = {p.stem for p in golden_capture.template_paths()}
    recorded = {p.stem for p in golden_capture.GOLDEN.glob("*.json")}
    assert templates == recorded
    assert {p.stem for p in golden_capture.LONG_GOLDEN.glob("*.json")} == set(golden_capture.LONG_SPANS) <= templates


def test_on_another_library_a_template_is_held_to_1e_5_unless_listed():
    """Audit CQ-06: on another standard library a template is held to
    1e-5 of scale (a 1e-4 change is caught, a 2e-6 one is not), a template
    listed in CROSS_LIBRARY_TOLERANCES to its own value (here 1e-3); the
    spread names how many numbers are beyond 1e-6 and the largest."""
    golden = _fingerprint({"sat.position_N": _series("m", "x", [-7.0e6, 1.0, 7.0e6])})
    golden["rng_library"] = "another library"
    moved, nudged = copy.deepcopy(golden), copy.deepcopy(golden)
    moved["run"]["series"]["sat.position_N"] = _series("m", "x", [-7.0e6, 1.0 + 7.0e6 * 1e-4, 7.0e6])
    nudged["run"]["series"]["sat.position_N"] = _series("m", "x", [-7.0e6, 1.0 + 7.0e6 * 2e-6, 7.0e6])
    assert len(golden_capture.compare(golden, moved)) == 2  # the sample and the mean
    assert golden_capture.compare(golden, nudged) == []
    assert golden_capture.cross_library_spread(golden, moved) == (2, pytest.approx(1e-4, rel=1e-6))
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(golden_capture.CROSS_LIBRARY_TOLERANCES, "t", 1e-3)
        assert golden_capture.compare(golden, moved) == []


def test_a_spiked_series_keeps_its_samples_but_not_its_extremes_on_another_library():
    """Decision B213-11: the rod command of template 51 leaves its curve for one step, at another time
    on another computer. Its extremes are compared on the recording library only, its samples everywhere."""
    name = "track-sat.mtb_dipole_commanded"
    golden = _fingerprint({name: _series("A*m^2", "x", [-1.0, 0.5, 1.0])})
    golden["template"] = "51_sun_tracking_solar_arrays.json"
    spike, moved = copy.deepcopy(golden), copy.deepcopy(golden)
    spike["run"]["series"][name]["data"][0].update(min=-3.4, max=1.7)
    moved["run"]["series"][name]["data"][0]["samples"][1] = 0.6
    assert len(golden_capture.compare(golden, spike)) == 2
    golden["rng_library"] = "another library"
    assert golden_capture.compare(golden, spike) == []
    assert len(golden_capture.compare(golden, moved)) == 1


def _fingerprint(series: dict) -> dict:
    """A fingerprint recorded on this platform's standard library."""
    return {"template": "t.json", "rng_library": golden_capture.rng_library(), "run": {"series": series}}


def _series(units: str, column: str, values: list[float]) -> dict:
    return {"units": units, "columns": [column], "time_s": {"n": len(values)},
            "data": [{"first": values[0], "last": values[-1], "min": min(values), "max": max(values),
                      "mean": sum(values) / len(values), "samples": values, "non_finite": 0}]}


def _changed(golden: dict, name: str, values: list[float], library: str | None = None) -> list[str]:
    actual = copy.deepcopy(golden)
    actual["run"]["series"][name] = _series(golden["run"]["series"][name]["units"],
                                            golden["run"]["series"][name]["columns"][0], values)
    return golden_capture.compare(golden, actual)


def test_the_comparison_holds_each_number_to_its_own_scale():
    """A change of 1e-5 of a column's size is caught; 1e-8 is not (what two
    computers disagree on); text and counts must match exactly."""
    golden = _fingerprint({"sat.position_N": _series("m", "x", [-7.0e6, 1.0, 7.0e6])})
    assert _changed(golden, "sat.position_N", [-7.0e6, 1.0 + 7.0e6 * 1e-8, 7.0e6]) == []
    assert _changed(golden, "sat.position_N", [-7.0e6, 1.0 + 7.0e6 * 1e-5, 7.0e6])
    assert _changed(golden, "sat.position_N", [-7.0e6, 7.0e6])
    assert golden_capture.compare({"label": "a"}, {"label": "b"})


def test_an_ill_conditioned_angle_is_held_to_its_floor_and_compares_modulo_two_pi():
    """The angles of a circular orbit differ by 1.5e-8 rad between computers
    and a RAAN of 0 is one of 2*pi: both pass. A change of 1e-5 rad does
    not."""
    golden = _fingerprint({"sat.orbit_elements.raan": _series("rad", "raan", [0.0, 1.0e-8, 3.0])})
    assert _changed(golden, "sat.orbit_elements.raan", [2.0 * math.pi, 2.5e-8, 3.0]) == []
    assert _changed(golden, "sat.orbit_elements.raan", [0.0, 1.0e-5, 3.0])


def test_sensor_noise_compares_value_by_value_only_on_the_library_that_recorded_it():
    """A sensor's noise from another C++ standard library is another draw:
    only its count is compared there. On the recording library every value
    is. Holds on every platform: the fixture is recorded on this one."""
    golden = _fingerprint({"sat.sensor.imu-1.gyro": _series("rad/s", "x", [1.0e-5, -2.0e-5, 3.0e-5])})
    other = copy.deepcopy(golden)
    other["rng_library"] = "another library"
    noise = [-4.0e-5, 1.0e-5, 2.0e-5]  # [rad/s]
    assert _changed(golden, "sat.sensor.imu-1.gyro", noise)
    assert _changed(other, "sat.sensor.imu-1.gyro", noise) == []
    assert _changed(other, "sat.sensor.imu-1.gyro", noise[:2])


def test_a_navigation_error_compares_value_by_value_only_on_the_library_that_recorded_it():
    """A navigation error is drawn by the same GaussMarkov as sensor noise
    (template 41): on the recording library every value is compared;
    elsewhere only its count. The attitude it steers is not noise: it is
    still held to template 41's 1 % on the other library."""
    golden = _fingerprint({"sat-1.navigation_error.attitude": _series("deg", "angle", [0.01, 0.02, 0.03]),
                           "sat-1.attitude_sigma_BN": _series("-", "s1", [-0.2, 0.01, 0.2])})
    golden["template"] = "41_velocity_pointing_with_navigation_errors.json"
    other = copy.deepcopy(golden)
    other["rng_library"] = "another library"
    drawn = [0.03, 0.005, 0.01]  # [deg]
    assert _changed(golden, "sat-1.navigation_error.attitude", drawn)
    assert _changed(other, "sat-1.navigation_error.attitude", drawn) == []
    assert _changed(other, "sat-1.navigation_error.attitude", drawn[:2])
    assert _changed(other, "sat-1.attitude_sigma_BN", [-0.2, 0.01 + 0.001, 0.2]) == []
    assert _changed(other, "sat-1.attitude_sigma_BN", [-0.2, 0.01 + 0.004, 0.2])

def test_a_template_steered_by_large_navigation_errors_compares_its_attitude_by_shape_on_another_library():
    """Templates 07, 23 and 26 fly the datasheet navigation errors (a sun
    heading within 0.9 deg): another library's draws move their attitude,
    wheels and power by more than 1 % (PR #471). There those outputs are
    compared by count only; the orbit still is value by value. On the
    recording library every value is."""
    golden = _fingerprint({"sat-1.attitude_sigma_BN": _series("-", "s1", [-0.2, 0.01, 0.2]),
                           "sat-1.position_N": _series("m", "x", [-7.0e6, 1.0, 7.0e6]),
                           "berlin-gs.access_to_sat-1.link_margin_db": _series("dB", "margin", [3.0, 9.0, 16.0]),
                           "berlin-gs.access_to_sat-1.elevation": _series("deg", "elevation", [10.0, 40.0, 80.0])})
    golden["template"] = "07_attitude_pointing_with_adcs_hardware.json"
    other = copy.deepcopy(golden)
    other["rng_library"] = "another library"
    steered = [-0.21, 0.05, 0.25]
    assert _changed(golden, "sat-1.attitude_sigma_BN", steered)
    assert _changed(other, "sat-1.attitude_sigma_BN", steered) == []
    assert _changed(other, "sat-1.attitude_sigma_BN", steered[:2])
    assert _changed(other, "berlin-gs.access_to_sat-1.link_margin_db", [3.5, 8.0, 16.2]) == []
    assert _changed(other, "sat-1.position_N", [-7.0e6, 1.0 + 7.0e6 * 1e-3, 7.0e6])
    assert _changed(other, "berlin-gs.access_to_sat-1.elevation", [10.0, 41.0, 80.0])
    not_listed = copy.deepcopy(other)
    not_listed["template"] = "41_velocity_pointing_with_navigation_errors.json"
    assert _changed(not_listed, "sat-1.attitude_sigma_BN", steered)
    figure = {"decimals": 2, "key": "sat-1.lowest_link_margin", "label": "Lowest link margin", "note": "",
              "unit": "dB", "value": 3.7083}
    for fingerprint in (golden, other):
        fingerprint["run"]["summary"] = [dict(figure)]
    nudged, moved = copy.deepcopy(other), copy.deepcopy(other)
    nudged["run"]["summary"][0]["value"] = 3.7083 * (1 + 1e-4)
    moved["run"]["summary"][0]["value"] = 3.7083 * 1.02
    assert golden_capture.compare(other, nudged) == []
    assert golden_capture.compare(other, moved)
    on_linux = copy.deepcopy(golden)
    on_linux["run"]["summary"][0]["value"] = 3.7083 * (1 + 1e-4)
    assert golden_capture.compare(golden, on_linux)


def test_a_steered_template_holds_its_thermal_numbers_to_one_percent_or_a_floor_on_another_library():
    """Templates 23, 26, 35 and 36 carry a thermal model (template detail
    wave 3); its temperatures follow the attitude that another library's
    navigation errors move. There a thermal number may move by 1 % or
    0.05 K, whichever is larger; its texts still match, and on the
    recording library every number is held as before."""
    golden = _fingerprint({})
    golden["template"] = "26_earth_observation_data_downlink.json"
    golden["thermal"] = {"eo-sat": {"thermal_summary": [{"case": "nominal", "node": "avionics",
                                                          "min_c": -3.0, "max_c": -0.3}]}}
    other = copy.deepcopy(golden)
    other["rng_library"] = "another library"

    def moved(fingerprint, max_c, node="avionics"):
        changed = copy.deepcopy(fingerprint)
        changed["thermal"]["eo-sat"]["thermal_summary"][0].update(max_c=max_c, node=node)
        return golden_capture.compare(fingerprint, changed)

    assert moved(golden, -0.31)
    assert moved(other, -0.31) == []
    assert moved(other, -0.4)
    assert moved(other, -0.3, node="camera")
    not_listed = copy.deepcopy(other)
    not_listed["template"] = "33_microsat_thermal.json"
    assert moved(not_listed, -0.31)

def test_on_another_library_numbers_are_held_to_one_percent():
    """Off the recording platform every number of a template listed at
    1 % (template 21: switching controllers turn last bits into shifted
    switches there) is held to 1 % of its scale: a 0.1 % change passes, a
    5 % one does not, and a count still must match."""
    golden = _fingerprint({"sat.rw_speeds": _series("rad/s", "wheel_0", [-2.0, 1.0, 2.0])})
    golden["template"] = "21_disturbance_torques.json"
    golden["rng_library"] = "another library"
    assert _changed(golden, "sat.rw_speeds", [-2.0, 1.002, 2.0]) == []
    assert _changed(golden, "sat.rw_speeds", [-2.0, 1.1, 2.0])
    assert _changed(golden, "sat.rw_speeds", [-2.0, 2.0])


def test_a_wing_at_rest_and_a_thermal_number_have_a_floor():
    """Template 48's hinge rate may move by 5e-8 rad/s where the wing is at
    rest (5.6e-9 measured), and by no more; another template's may not. A
    thermal number may move by 2e-9 W (1.6e-10 measured), and by no more."""
    name = "sat.solar_array.wing.deflection_rate"
    golden = _fingerprint({name: _series("rad/s", "deflection_rate", [-2e-5, 1e-9, 4e-5])})
    golden["template"] = "48_eo_detailed_thermal.json"
    golden["thermal"] = {"sat": {"conduction_w": -1.5e-4}}
    assert _changed(golden, name, [-2e-5, 7e-9, 4e-5]) == []
    assert _changed(golden, name, [-2e-5, 7e-8, 4e-5])
    for change, found in ((2e-10, 0), (1e-8, 1)):  # [W]
        actual = copy.deepcopy(golden)
        actual["thermal"]["sat"]["conduction_w"] += change
        assert len(golden_capture.compare(golden, actual)) == found
    golden["template"] = "27_flexible_solar_arrays.json"
    assert _changed(golden, name, [-2e-5, 7e-9, 4e-5])


def test_only_the_named_amplified_series_gets_a_wider_tolerance():
    """Template 27's wheel speeds may move by 1e-5 of their scale (its
    barely damped hinge mode amplifies last bits: 1.04e-6 measured between
    two CI runs), and so may template 33's (1.19e-6 measured between CI
    and a development machine); 1e-4 is still caught there, and the same
    2e-6 change is caught in another template's wheels and in template
    27's other series."""
    golden = _fingerprint({"flex-sat.rw_speeds": _series("rad/s", "wheel_0", [-2.0, 0.5, 2.0]),
                           "flex-sat.body_rate_omega_BN_B": _series("rad/s", "x", [-2.0, 0.5, 2.0])})
    golden["template"] = "27_flexible_solar_arrays.json"
    assert _changed(golden, "flex-sat.rw_speeds", [-2.0, 0.5 + 4e-6, 2.0]) == []
    assert _changed(golden, "flex-sat.rw_speeds", [-2.0, 0.5 + 2e-4, 2.0])
    assert _changed(golden, "flex-sat.body_rate_omega_BN_B", [-2.0, 0.5 + 4e-6, 2.0])
    golden["template"] = "33_microsat_thermal.json"
    assert _changed(golden, "flex-sat.rw_speeds", [-2.0, 0.5 + 4e-6, 2.0]) == []
    assert _changed(golden, "flex-sat.rw_speeds", [-2.0, 0.5 + 2e-4, 2.0])
    golden["template"] = "07_attitude_pointing_with_adcs_hardware.json"
    assert _changed(golden, "flex-sat.rw_speeds", [-2.0, 0.5 + 4e-6, 2.0])


def test_on_another_library_the_rod_command_of_template_51_is_held_to_1e_3():
    """Decision CI-12: on one Windows runner the rod command of template 51 moved by 7.47e-4 of its scale, where the
    template is held to 5e-4 there; the same tree gave 0 on another. Its rod command is held to 1e-3 on another
    library, its other outputs keep 5e-4, the recording library keeps 1e-5, and the spread still shows the move."""
    rods, wheels = "track-sat.mtb_dipole_commanded", "track-sat.rw_speeds"
    golden = _fingerprint({rods: _series("A*m^2", "x", [-2.0, 0.5, 2.0]),
                           wheels: _series("rad/s", "wheel_0", [-2.0, 0.5, 2.0])})
    golden["template"] = "51_sun_tracking_solar_arrays.json"
    moved = [-2.0, 0.5 + 2.0 * 7.5e-4, 2.0]
    assert _changed(golden, rods, moved)
    golden["rng_library"] = "another library"
    assert _changed(golden, rods, moved) == []
    assert _changed(golden, rods, [-2.0, 0.5 + 2.0 * 2e-3, 2.0])
    assert _changed(golden, wheels, moved)
    actual = copy.deepcopy(golden)
    actual["run"]["series"][rods]["data"][0]["samples"] = moved
    assert golden_capture.cross_library_spread(golden, actual) == (1, pytest.approx(7.5e-4, rel=1e-6))
    golden["template"] = "33_microsat_thermal.json"
    assert _changed(golden, rods, moved) == []  # 33 is held to 1e-3 as a whole
    golden["template"] = "13_magnetic_torque_rod_momentum_management.json"
    assert _changed(golden, rods, moved)
