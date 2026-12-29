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
"""Sun-tracking solar arrays (schema 11, 42 review I42-05, decisions
SAD-1 to SAD-6; end stops, two axes and drive power SAD-8 to SAD-10):
the drive's reference arithmetic, the schema's fields, checks and
migration, and -- with Basilisk -- that a tracking array turns to the
best angle one axis allows, no faster than its drive, and generates more
than a fixed one; that end stops hold it, a second axis turns the cells
fully to the Sun and the drive's power comes off the battery."""

import dataclasses
import json
import math

import numpy as np
import pytest

from spacemissionstudio.engine import array_drive
from spacemissionstudio.engine.scenario_explainer import explain
from spacemissionstudio.engine.series_names import expected_series_names
from spacemissionstudio.schema import migrations
from spacemissionstudio.schema.scenario import (DEFAULT_DRIVE_MAX_RATE_DEG_S, SOLAR_ARRAY_DRIVES, GravityConfig,
                                                OrbitIC, PowerConfig, Scenario, ScenarioValidationError, SimSettings,
                                                SolarArrayConfig, SpacecraftConfig, scenario_text)

_EPOCH = "2030-01-01T08:30:00"


def _wing(name="wing+y", sign=1.0, **overrides):
    values = dict(name=name, mass_kg=5.0, span_m=1.2, width_m=0.6, hinge_position_b=[0.0, 0.4 * sign, 0.0],
                  deploy_direction_b=[0.0, sign, 0.0], normal_b=[0.0, 0.0, 1.0], first_mode_hz=1.0,
                  damping_ratio=0.02)  # [kg], [m], [m], [m], [Hz], [-]
    values.update(overrides)
    return SolarArrayConfig(**values)


def _scenario(arrays, power=False, **settings):
    orbit = OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0, inclination_deg=97.6,
                    raan_deg=48.0, arg_periapsis_deg=0.0, true_anomaly_deg=180.0)  # [km], [deg]: in sunlight
    sc = SpacecraftConfig(name="sat", orbit=orbit, dry_mass_kg=150.0,
                          inertia_kg_m2=[20.5, 0, 0, 0, 20.5, 0, 0, 0, 16.0], solar_arrays=arrays)  # [kg], [kg*m^2]
    if power:
        sc.power = PowerConfig(panel_area_m2=0.2, panel_efficiency=0.29, bus_idle_power_w=0.0,
                               battery_capacity_wh=500.0, battery_initial_soc=0.5)
    return Scenario(name="drive", epoch_utc=_EPOCH, spacecraft=[sc],
                    gravity=GravityConfig(central_body="earth", third_body_perturbers=["sun"]),
                    sim_settings=SimSettings(**{"duration_days": 0.01, **settings}))


# -- the reference arithmetic (Basilisk-free) -------------------------------------------

def test_the_target_angle_turns_the_cells_as_close_to_the_sun_as_one_axis_allows():
    """For random axes, normals and Sun directions, the cell normal at the
    target angle is at least as close to the Sun as at any of 3600 angles,
    and its angle to the Sun is |90 deg - the Sun's angle to the axis|."""
    rng = np.random.default_rng(7)
    grid = np.radians(np.arange(3600) / 10.0)
    for _ in range(50):
        a = rng.normal(size=3)
        a /= np.linalg.norm(a)
        n0 = np.cross(a, rng.normal(size=3))
        n0 /= np.linalg.norm(n0)
        sun = rng.normal(size=3)
        target = array_drive.sun_angle_target(a, n0, sun)
        s = sun / np.linalg.norm(sun)
        best = float(array_drive.turned_normal(a, n0, target) @ s)
        assert best >= float(np.max(array_drive.turned_normal(a, n0, grid) @ s)) - 1e-9
        expected = abs(90.0 - math.degrees(math.acos(float(s @ a))))
        assert math.degrees(math.acos(min(1.0, best))) == pytest.approx(expected, abs=1e-6)


def test_the_turned_normal_follows_the_right_hand_about_the_axis():
    """A quarter turn about +y takes the normal +z to +x."""
    assert array_drive.turned_normal(np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0]), math.pi / 2) == \
        pytest.approx([1.0, 0.0, 0.0])


def test_the_drive_stops_while_the_sun_is_along_the_axis():
    """No angle is better than another with the Sun on the axis: no target,
    no rate."""
    a, n0 = np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0])
    assert array_drive.sun_angle_target(a, n0, np.array([0.001, 1.0, 0.0])) is None
    assert array_drive.sun_angle_target(a, n0, np.array([0.0, -1.0, 0.0])) is None


def test_the_sun_in_the_body_is_basilisk_s_rotation():
    """The drive turns the Sun into the body frame on plain numbers, for
    speed: the same as Basilisk's MRP2C to rounding."""
    from Basilisk.utilities import RigidBodyKinematics as rbk

    random = np.random.default_rng(12)
    for _ in range(50):
        sigma, sun_n = random.uniform(-0.6, 0.6, 3), random.normal(size=3) * 1.5e11  # [-], [m]
        assert np.array(array_drive.sun_in_body(sigma, sun_n)) == pytest.approx(
            rbk.MRP2C(sigma) @ sun_n, abs=1e-14 * float(np.linalg.norm(sun_n)))
    assert array_drive.rate_command(0.3, None, 0.0, 0.01, 1.0) == 0.0
    assert array_drive.target_rate(None, 0.2, 1.0) == 0.0 and array_drive.target_rate(0.1, None, 1.0) == 0.0


def test_the_command_turns_the_short_way_at_no_more_than_the_rate():
    """From 170 deg to -170 deg is 20 deg forward, not 340 back, at the full
    0.5 deg/s; a small angle to go gives the gain times the angle plus the
    target's own rate; the gain drops for a long step; the target's rate
    is taken the short way round too."""
    rate = math.radians(0.5)  # [rad/s]
    assert array_drive.rate_command(math.radians(170.0), math.radians(-170.0), 0.0, rate, 1.0) == pytest.approx(rate)
    assert array_drive.rate_command(math.radians(-170.0), math.radians(170.0), 0.0, rate, 1.0) == \
        pytest.approx(-rate)
    small = array_drive.rate_command(0.0, math.radians(0.5), math.radians(0.06), rate, 1.0)
    assert math.degrees(small) == pytest.approx(0.06 + array_drive.ANGLE_GAIN_PER_S * 0.5)
    assert math.degrees(array_drive.rate_command(0.0, math.radians(0.5), 0.0, rate, 10.0)) == pytest.approx(0.025)
    assert math.degrees(array_drive.target_rate(math.radians(179.9), math.radians(-179.9), 2.0)) == \
        pytest.approx(0.1)


def test_the_rate_loop_has_the_documented_bandwidth_on_the_panel_inertia():
    """c = J 2 pi f, J = m w^2 / 12 about the long axis: the rate settles
    with time constant 1 / (2 pi f)."""
    inertia = 5.0 * 0.6 ** 2 / 12.0  # [kg*m^2]
    assert array_drive.rate_damping(_wing()) / inertia == pytest.approx(2.0 * math.pi * array_drive.RATE_LOOP_HZ)


# -- the schema ---------------------------------------------------------------------------

def test_an_array_without_a_drive_saves_none_of_the_drive_fields():
    """The defaults are left out, so files and hashes stay as before."""
    saved = json.loads(scenario_text(_scenario([_wing()])))
    array = saved["spacecraft"][0]["solar_arrays"][0]
    assert not {"drive", "drive_max_rate_deg_s", "drive_initial_angle_deg"} & set(array)
    assert not _wing().has_drive


def test_drive_fields_are_saved_when_set_and_round_trip():
    """A tracking array and a held one keep their drive through JSON."""
    arrays = [_wing(drive="sun_tracking", drive_max_rate_deg_s=0.2),
              _wing("wing-y", -1.0, drive_initial_angle_deg=30.0)]
    scenario = _scenario(arrays)
    scenario.validate()
    saved = json.loads(scenario_text(scenario))
    first, second = saved["spacecraft"][0]["solar_arrays"]
    assert first["drive"] == "sun_tracking" and first["drive_max_rate_deg_s"] == 0.2
    assert "drive_initial_angle_deg" not in first
    assert second["drive_initial_angle_deg"] == 30.0 and "drive" not in second
    back = Scenario.from_dict(saved)
    assert back.spacecraft[0].solar_arrays == arrays
    assert all(array.has_drive for array in back.spacecraft[0].solar_arrays)
    assert Scenario.from_dict(json.loads(json.dumps(dataclasses.asdict(scenario)))).spacecraft[0].solar_arrays == arrays


@pytest.mark.parametrize("change, message", [
    (lambda a: setattr(a, "drive", "tracking"), "drive must be one of fixed, sun_tracking"),
    (lambda a: setattr(a, "drive_max_rate_deg_s", 0.0), "drive_max_rate_deg_s must be > 0"),
    (lambda a: setattr(a, "drive_max_rate_deg_s", 30.0), "at most 10 deg/s"),
    (lambda a: setattr(a, "drive_max_rate_deg_s", math.nan), "drive_max_rate_deg_s must be > 0"),
    (lambda a: setattr(a, "drive_initial_angle_deg", 400.0), "drive_initial_angle_deg must be a finite number"),
])
def test_bad_drive_settings_are_refused_plainly(change, message):
    """A drive that is not a known one, a zero, huge or missing rate and an
    angle beyond a turn are refused, naming the field."""
    scenario = _scenario([_wing(drive="sun_tracking")])
    change(scenario.spacecraft[0].solar_arrays[0])
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_a_tracking_array_needs_the_sun_and_a_held_one_does_not():
    """Tracking reads the Sun's position; holding an angle does not."""
    scenario = _scenario([_wing(drive="sun_tracking")])
    scenario.gravity.third_body_perturbers = []
    with pytest.raises(ScenarioValidationError, match="tracks the Sun, which needs the Sun's position"):
        scenario.validate()
    held = _scenario([_wing(drive_initial_angle_deg=20.0)])
    held.gravity.third_body_perturbers = []
    held.validate()


def test_the_drives_cover_the_schema_choices():
    """The three drives, in the field help's choices."""
    from spacemissionstudio.schema import fields

    assert SOLAR_ARRAY_DRIVES == ("fixed", "sun_tracking", "sun_tracking_two_axis")
    drive = next(f for f in fields.fields(SolarArrayConfig) if f.name == "drive")
    assert tuple(drive.choices) == SOLAR_ARRAY_DRIVES and DEFAULT_DRIVE_MAX_RATE_DEG_S == 0.5


def test_the_step_to_11_only_sets_the_version():
    """A version 10 file opens with its arrays fixed, as before."""
    data = json.loads(scenario_text(_scenario([_wing()])))
    data["schema_version"] = 10
    changes: list = []
    migrated = migrations.migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == migrations.CURRENT_SCHEMA_VERSION  # 11, then each later step
    assert {k: v for k, v in migrated.items() if k != "schema_version"} == \
        {k: v for k, v in data.items() if k != "schema_version"}
    assert not Scenario.from_dict(migrated).spacecraft[0].solar_arrays[0].has_drive


def test_predicted_series_and_the_explain_tab_name_the_drive():
    """A drive adds the drive angle, tracking also the Sun angle; the
    explain tab says how many arrays track and how fast they turn."""
    scenario = _scenario([_wing(drive="sun_tracking", drive_max_rate_deg_s=0.3),
                          _wing("wing-y", -1.0, drive_initial_angle_deg=10.0)])
    names = expected_series_names(scenario)
    assert {"sat.solar_array.wing+y.drive_angle", "sat.solar_array.wing+y.sun_angle",
            "sat.solar_array.wing-y.drive_angle"} <= set(names)
    assert "sat.solar_array.wing-y.sun_angle" not in names
    assert "sat.solar_array.wing+y.drive_angle" not in expected_series_names(_scenario([_wing()]))
    section = next(s for s in explain(scenario).sections if s.title == "Flexible solar arrays")
    assert "sat: 1 array tracking the Sun, drives up to 0.3 deg/s" in section.notes
    assert any(b.label == "Sun-tracking arrays" for b in section.badges)


def test_the_plots_show_the_drive_and_sun_angles_in_degrees():
    """Both angles have a display, in degrees."""
    from spacemissionstudio.plot_categories import _solar_array_display

    drive = _solar_array_display("sat.solar_array.wing+y.drive_angle")
    sun = _solar_array_display("sat.solar_array.wing+y.sun_angle")
    assert drive.unit == "deg" and sun.unit == "deg"
    assert drive.title == "Solar Array Drive Angle: wing+y" and sun.title == "Solar Array Sun Angle: wing+y"


# -- end stops, two axes, drive power (SAD-8 to SAD-10) ----------------------------------

def test_with_end_stops_the_drive_heads_for_the_target_between_them_or_the_nearer_stop():
    """A target between the stops is the goal (the turn nearest the drive);
    one in the gap sends it to the stop nearer the target."""
    low, high = math.radians(-20.0), math.radians(20.0)
    goal, reachable = array_drive.stopped_target(math.radians(10.0), 0.0, low, high)
    assert reachable and goal == pytest.approx(math.radians(10.0))
    goal, reachable = array_drive.stopped_target(math.radians(156.0), 0.0, low, high)
    assert not reachable and goal == pytest.approx(high)
    goal, reachable = array_drive.stopped_target(math.radians(-150.0), 0.0, low, high)
    assert not reachable and goal == pytest.approx(low)
    assert array_drive.stopped_target(None, 0.0, low, high) == (None, False)
    wide = (math.radians(-180.0), math.radians(180.0))
    goal, _ = array_drive.stopped_target(math.radians(-179.0), math.radians(170.0), *wide)
    assert goal == pytest.approx(math.radians(-179.0))  # it cannot go across +-180, where the stops are


def test_with_end_stops_the_drive_goes_the_long_way_rather_than_across_the_gap():
    """At 170 deg with stops at +-175, a target at -170 is reached by
    turning back through 0, not forward across the gap; no target, no turn."""
    command = array_drive.stopped_rate_command(math.radians(170.0), math.radians(-170.0), True, 0.0,
                                               math.radians(0.5), 1.0)
    assert command == pytest.approx(-math.radians(0.5))
    assert array_drive.rate_command(math.radians(170.0), math.radians(-170.0), 0.0, math.radians(0.5), 1.0) > 0.0
    assert array_drive.stopped_rate_command(0.0, None, False, 0.0, 1.0, 1.0) == 0.0
    at_stop = array_drive.stopped_rate_command(math.radians(20.0), math.radians(20.0), False, 0.01, 1.0, 1.0)
    assert at_stop == 0.0  # waiting at the stop: no feed-forward of a target it cannot follow


def test_the_second_axis_tips_the_cells_onto_the_sun_within_its_limit():
    """With the first axis at its target, the tip ``e*`` turns the normal
    onto the Sun; past the limit it stops at the limit."""
    a, n0 = np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0])
    sun = np.array([0.3, 0.5, 0.8])
    sun = sun / np.linalg.norm(sun)
    drive = array_drive.sun_angle_target(a, n0, sun)
    tip = array_drive.elevation_target(a, n0, sun, drive, math.radians(90.0))
    normal = array_drive.panel_normal(a, n0, drive, tip)
    assert float(normal @ sun) == pytest.approx(1.0)
    limited = array_drive.elevation_target(a, n0, sun, drive, math.radians(10.0))
    assert limited == pytest.approx(math.copysign(math.radians(10.0), tip))
    assert np.allclose(array_drive.panel_normal(a, n0, 0.0, math.radians(90.0)), -a)  # n cos e - a sin e


def test_the_new_drive_fields_save_only_when_set_and_round_trip():
    """End stops, the second axis and the drive's power are written only
    when set and read back the same."""
    plain = json.loads(scenario_text(_scenario([_wing(drive="sun_tracking")])))["spacecraft"][0]["solar_arrays"][0]
    assert not {"drive_min_angle_deg", "drive_max_angle_deg", "drive_elevation_limit_deg",
                "drive_initial_elevation_deg", "drive_power_w"} & set(plain)
    arrays = [_wing(drive="sun_tracking", drive_min_angle_deg=-90.0, drive_max_angle_deg=120.0, drive_power_w=4.0),
              _wing("wing-y", -1.0, drive="sun_tracking_two_axis", drive_elevation_limit_deg=45.0,
                    drive_initial_elevation_deg=-10.0)]
    scenario = _scenario(arrays)
    scenario.validate()
    saved = json.loads(scenario_text(scenario))
    first, second = saved["spacecraft"][0]["solar_arrays"]
    assert (first["drive_min_angle_deg"], first["drive_max_angle_deg"], first["drive_power_w"]) == (-90.0, 120.0, 4.0)
    assert (second["drive_elevation_limit_deg"], second["drive_initial_elevation_deg"]) == (45.0, -10.0)
    assert Scenario.from_dict(saved).spacecraft[0].solar_arrays == arrays
    assert arrays[0].has_end_stops and not arrays[1].has_end_stops


@pytest.mark.parametrize("overrides, message", [
    (dict(drive="sun_tracking", drive_min_angle_deg=-10.0), "set drive_min_angle_deg and drive_max_angle_deg together"),
    (dict(drive="sun_tracking", drive_min_angle_deg=10.0, drive_max_angle_deg=-10.0), "must be less than"),
    (dict(drive="sun_tracking", drive_min_angle_deg=-200.0, drive_max_angle_deg=10.0), "within 180 deg"),
    (dict(drive_initial_angle_deg=5.0, drive_min_angle_deg=-10.0, drive_max_angle_deg=10.0),
     "end stops need a Sun-tracking drive"),
    (dict(drive="sun_tracking", drive_initial_angle_deg=30.0, drive_min_angle_deg=-10.0, drive_max_angle_deg=10.0),
     "drive_initial_angle_deg must be between the end stops"),
    (dict(drive="sun_tracking", drive_elevation_limit_deg=30.0), "need drive sun_tracking_two_axis"),
    (dict(drive="sun_tracking_two_axis", drive_elevation_limit_deg=0.0), "drive_elevation_limit_deg must be > 0"),
    (dict(drive="sun_tracking_two_axis", drive_initial_elevation_deg=70.0), "within drive_elevation_limit_deg"),
    (dict(drive="sun_tracking_two_axis", drive_elevation_limit_deg=90.0, drive_initial_elevation_deg=60.0,
          initial_deflection_deg=40.0), "together must be within 90 deg"),
    (dict(drive="sun_tracking", drive_power_w=-1.0), "drive_power_w must be at least 0"),
    (dict(drive_initial_angle_deg=5.0, drive_power_w=3.0), "drive_power_w needs a Sun-tracking drive"),
])
def test_bad_end_stops_tips_and_drive_power_are_refused_plainly(overrides, message):
    """Each new field is checked, naming it."""
    scenario = _scenario([_wing(**overrides)])
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_a_two_axis_array_needs_the_sun_and_names_its_tip():
    """A two-axis drive tracks the Sun too; it adds the tip to the series,
    the explain tab counts it, its stops and its power, and the plots show
    the tip in degrees."""
    from spacemissionstudio.plot_categories import _solar_array_display

    scenario = _scenario([_wing(drive="sun_tracking_two_axis", drive_power_w=2.5),
                          _wing("wing-y", -1.0, drive="sun_tracking", drive_min_angle_deg=-45.0,
                                drive_max_angle_deg=45.0, drive_power_w=2.5)])
    names = set(expected_series_names(scenario))
    assert {"sat.solar_array.wing+y.drive_elevation", "sat.solar_array.wing+y.sun_angle"} <= names
    assert "sat.solar_array.wing-y.drive_elevation" not in names
    section = next(s for s in explain(scenario).sections if s.title == "Flexible solar arrays")
    assert ("sat: 2 arrays tracking the Sun, drives up to 0.5 deg/s, 1 with two axes, 1 with end stops, "
            "drives draw 5 W") in section.notes
    display = _solar_array_display("sat.solar_array.wing+y.drive_elevation")
    assert display.unit == "deg" and display.title == "Solar Array Drive Elevation: wing+y"
    scenario.gravity.third_body_perturbers = []
    with pytest.raises(ScenarioValidationError, match="tracks the Sun"):
        scenario.validate()


# -- in Basilisk ------------------------------------------------------------------------

def _run(scenario):
    from spacemissionstudio.engine.service import SimulationService

    service = SimulationService(scenario)
    return service, service.run()


def _sun_n(service, result) -> np.ndarray:
    """The Sun's direction from the spacecraft in N at the end of the run,
    from the run's own ephemeris."""
    sun = np.asarray(service._sun_state_out_msg.read().PositionVector, dtype=float)
    to_sun = sun - result.series["sat.position_N"].data[-1]
    return to_sun / np.linalg.norm(to_sun)


def _best_sun_angle_deg(service, result, axis_b) -> float:
    """[deg] The smallest angle to the Sun that a panel turning about
    ``axis_b`` can reach at the end of the run: |90 deg - the Sun's angle
    to the axis|."""
    from Basilisk.utilities import RigidBodyKinematics as rbk

    axis_n = np.asarray(rbk.MRP2C(result.series["sat.attitude_sigma_BN"].data[-1])).T @ axis_b
    return abs(90.0 - math.degrees(math.acos(float(np.clip(axis_n @ _sun_n(service, result), -1.0, 1.0)))))


@pytest.mark.requires_basilisk
def test_a_tracking_array_turns_to_the_best_angle_no_faster_than_its_drive():
    """On a hub that does not turn, the array turns at its drive's rate, then
    holds the best angle one axis allows (within 0.05 deg); it generates
    more than the same array fixed; the hub's mass is still dry_mass_kg and
    the drive barely excites the flexing."""
    tracking_service, tracking = _run(_scenario([_wing(drive="sun_tracking")], power=True,
                                                dynamics_task_rate_s=1.0))
    _, fixed = _run(_scenario([_wing()], power=True, dynamics_task_rate_s=1.0))
    angle = tracking.series["sat.solar_array.wing+y.drive_angle"]
    turned = np.unwrap(angle.data[:, 0])
    rate = np.abs(np.diff(turned) / np.diff(angle.time_s))  # [rad/s]
    assert math.degrees(rate.max()) <= 0.5 * 1.001
    assert math.degrees(abs(turned[60] - turned[0])) == pytest.approx(30.0, abs=1.0)  # still slewing at 0.5 deg/s
    sun = tracking.series["sat.solar_array.wing+y.sun_angle"]
    best = _best_sun_angle_deg(tracking_service, tracking, np.array([0.0, 1.0, 0.0]))
    settled = np.degrees(sun.data[sun.time_s > 700.0, 0])
    assert settled == pytest.approx(best, abs=0.05)  # the Sun moves 0.01 deg in the 3 minutes
    assert math.degrees(sun.data[0, 0]) > best + 10.0
    power = tracking.series["sat.solar_array.wing+y.power"].data[:, 0]
    assert power[-1] > 1.5 * fixed.series["sat.solar_array.wing+y.power"].data[-1, 0]
    assert power[-1] == pytest.approx(1.2 * 0.6 * 0.29 * 1408.0 * math.cos(math.radians(best)), rel=0.03)
    handle = tracking_service.spacecraft_handles["sat"]
    assert handle.sc_object.scMassOutMsg.read().massSC == pytest.approx(150.0)  # [kg]
    deflection = tracking.series["sat.solar_array.wing+y.deflection"].data[:, 0]
    assert math.degrees(np.abs(deflection).max()) < 0.01


@pytest.mark.requires_basilisk
def test_a_tracking_array_follows_a_turning_hub():
    """The hub turns at 0.1 deg/s about the drive axis: the array turns back
    with it and keeps the best angle within 0.1 deg."""
    scenario = _scenario([_wing(drive="sun_tracking")], dynamics_task_rate_s=1.0)
    scenario.spacecraft[0].omega_bn_b_init_rad_s = [0.0, math.radians(0.1), 0.0]
    service, result = _run(scenario)
    sun = result.series["sat.solar_array.wing+y.sun_angle"]
    best = _best_sun_angle_deg(service, result, np.array([0.0, 1.0, 0.0]))
    assert math.degrees(sun.data[-1, 0]) == pytest.approx(best, abs=0.1)
    assert np.degrees(sun.data[sun.time_s > 700.0, 0]) == pytest.approx(best, abs=0.2)
    angle = result.series["sat.solar_array.wing+y.drive_angle"]
    late = angle.time_s > 700.0
    slope = np.polyfit(angle.time_s[late], np.degrees(np.unwrap(angle.data[late, 0])), 1)[0]  # [deg/s]
    assert slope == pytest.approx(-0.1, abs=0.005)


@pytest.mark.requires_basilisk
def test_a_held_array_stays_at_its_angle_and_its_cells_face_that_way():
    """A "fixed" drive at 90 deg turns the cell side from +z to +x (right hand
    about +y) and holds it there; its power is that of a panel facing +x."""
    service, held = _run(_scenario([_wing(drive_initial_angle_deg=90.0)], power=True, dynamics_task_rate_s=1.0))
    angle = held.series["sat.solar_array.wing+y.drive_angle"].data[:, 0]
    assert np.degrees(angle) == pytest.approx(90.0, abs=1e-3)
    facing = max(0.0, float(_sun_n(service, held)[0]))  # the cosine of the Sun's angle to +x (the hub does not turn)
    assert facing > 0.1
    power = held.series["sat.solar_array.wing+y.power"].data[-1, 0]
    assert power == pytest.approx(1.2 * 0.6 * 0.29 * 1408.0 * facing, rel=0.03)


@pytest.mark.requires_basilisk
def test_the_drive_angle_carries_across_long_run_segments(monkeypatch):
    """Twelve minutes in one run, then as two six-minute segments: the
    drive angle at the end agrees within 0.1 deg."""
    from spacemissionstudio.engine import long_run

    def scenario():
        return _scenario([_wing(drive="sun_tracking", drive_max_rate_deg_s=0.1)],
                         duration_days=720.0 / 86400.0, dynamics_task_rate_s=1.0)  # [day], [s]

    single = _run(scenario())[1].series["sat.solar_array.wing+y.drive_angle"]
    monkeypatch.setattr(long_run, "SEGMENT_DAYS", 360.0 / 86400.0)  # [day]
    monkeypatch.setattr(SimSettings, "_MAX_SINGLE_RUN_DAYS", 360.0 / 86400.0)  # [day]
    split = _run(scenario())[1].series["sat.solar_array.wing+y.drive_angle"]
    assert split.time_s[-1] == pytest.approx(single.time_s[-1])
    assert math.degrees(split.data[-1, 0]) == pytest.approx(math.degrees(single.data[-1, 0]), abs=0.1)


@pytest.mark.requires_basilisk
def test_the_build_journal_names_each_drive_field():
    """The effector and the drive record their values against the array's
    fields, and each FIELD path is a field of the scenario."""
    from spacemissionstudio.engine import build_journal
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema import fields

    scenario = _scenario([_wing(drive="sun_tracking", drive_max_rate_deg_s=0.25), _wing("wing-y", -1.0,
                                                                                       drive_initial_angle_deg=5.0)],
                         power=True)
    service = SimulationService(scenario, journal=True)
    service.build(initialize=False)
    journal = service.journal
    for entry in journal.entries:
        if entry.source == build_journal.FIELD:
            for path in entry.detail.split(" (")[0].split(", "):
                assert fields.field_at(path) is not None, (entry.module, entry.attribute, path)
    rate = journal.last("satArrayDrive_wing+y", "maxRateRadS")
    assert rate.value == pytest.approx(math.radians(0.25))
    assert rate.detail.startswith("spacecraft[0].solar_arrays[0].drive_max_rate_deg_s")
    angle = journal.last("satArray_wing-y", "theta1Init")
    assert angle.value == pytest.approx(math.radians(5.0)) and angle.module_class == "SpinningBodyTwoDOFStateEffector"
    assert journal.last("satArrayPower_wing-y", "stateInMsg").value == \
        "satArray_wing-y.spinningBodyConfigLogOutMsgs[1]"


@pytest.mark.requires_basilisk
def test_end_stops_hold_the_drive_and_it_waits_at_the_nearer_one():
    """The best angle (about 156 deg here) is outside stops at +-20 deg: the
    drive never leaves them and waits at +20, the stop nearer the target."""
    _, result = _run(_scenario([_wing(drive="sun_tracking", drive_min_angle_deg=-20.0, drive_max_angle_deg=20.0)],
                               dynamics_task_rate_s=1.0))
    angle = np.degrees(result.series["sat.solar_array.wing+y.drive_angle"].data[:, 0])
    assert angle.min() >= -1e-6 and angle.max() <= 20.0 + 0.01
    assert angle[-1] == pytest.approx(20.0, abs=0.01)


@pytest.mark.requires_basilisk
def test_a_two_axis_array_turns_its_cells_onto_the_sun_and_flexes_about_its_tip():
    """With two axes and a 90 deg limit the cells face the Sun at the end
    (where one axis leaves 64 deg); at the default 60 deg limit the tip
    stops at 60 deg; the flexing about the tip stays small; it makes more
    power than one axis."""
    _, one = _run(_scenario([_wing(drive="sun_tracking")], power=True, dynamics_task_rate_s=1.0))
    _, two = _run(_scenario([_wing(drive="sun_tracking_two_axis", drive_elevation_limit_deg=90.0)], power=True,
                            dynamics_task_rate_s=1.0))
    _, limited = _run(_scenario([_wing(drive="sun_tracking_two_axis")], dynamics_task_rate_s=1.0))
    sun = np.degrees(two.series["sat.solar_array.wing+y.sun_angle"].data[:, 0])
    assert sun[-1] < 0.05 and np.degrees(one.series["sat.solar_array.wing+y.sun_angle"].data[-1, 0]) > 60.0
    tip = np.degrees(limited.series["sat.solar_array.wing+y.drive_elevation"].data[:, 0])
    assert tip.max() == pytest.approx(60.0, abs=1e-6)
    tip_rate = np.abs(np.diff(tip) / np.diff(limited.series["sat.solar_array.wing+y.drive_elevation"].time_s))
    assert tip_rate.max() <= 0.5 * 1.001  # [deg/s]
    deflection = np.degrees(two.series["sat.solar_array.wing+y.deflection"].data[:, 0])
    assert np.abs(deflection).max() < 1.0 and abs(deflection[-1]) < 0.05
    assert two.series["sat.solar_array.wing+y.power"].data[-1, 0] > \
        2.0 * one.series["sat.solar_array.wing+y.power"].data[-1, 0]


@pytest.mark.requires_basilisk
def test_the_drive_s_power_comes_off_the_battery():
    """A 6 W drive takes 6 W x the run from the battery's charge, on top of
    the same run without it."""
    duration_s = 0.01 * 86400.0
    _, plain = _run(_scenario([_wing(drive="sun_tracking")], power=True, dynamics_task_rate_s=1.0))
    _, drawn = _run(_scenario([_wing(drive="sun_tracking", drive_power_w=6.0)], power=True, dynamics_task_rate_s=1.0))
    used = plain.series["sat.battery_charge"].data[-1, 0] - drawn.series["sat.battery_charge"].data[-1, 0]  # [W*h]
    assert used == pytest.approx(6.0 * duration_s / 3600.0, rel=0.01)


@pytest.mark.requires_basilisk
def test_the_tip_carries_across_long_run_segments(monkeypatch):
    """A two-axis drive's tip at the end of twelve minutes agrees within
    0.1 deg whether the run is one or two segments."""
    from spacemissionstudio.engine import long_run

    def scenario():
        return _scenario([_wing(drive="sun_tracking_two_axis", drive_max_rate_deg_s=0.05)],
                         duration_days=720.0 / 86400.0, dynamics_task_rate_s=1.0)  # [day], [s]

    single = _run(scenario())[1].series["sat.solar_array.wing+y.drive_elevation"]
    monkeypatch.setattr(long_run, "SEGMENT_DAYS", 360.0 / 86400.0)  # [day]
    monkeypatch.setattr(SimSettings, "_MAX_SINGLE_RUN_DAYS", 360.0 / 86400.0)  # [day]
    split = _run(scenario())[1].series["sat.solar_array.wing+y.drive_elevation"]
    assert math.degrees(single.data[-1, 0]) > 10.0  # still turning at 0.05 deg/s
    assert math.degrees(split.data[-1, 0]) == pytest.approx(math.degrees(single.data[-1, 0]), abs=0.1)


@pytest.mark.requires_basilisk
def test_the_build_journal_names_the_stops_the_tip_and_the_drive_power():
    """The new fields reach the journal against the array's paths."""
    from spacemissionstudio.engine import build_journal
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema import fields

    scenario = _scenario([_wing(drive="sun_tracking_two_axis", drive_initial_elevation_deg=5.0, drive_power_w=3.0),
                          _wing("wing-y", -1.0, drive="sun_tracking", drive_min_angle_deg=-30.0,
                                drive_max_angle_deg=30.0)], power=True)
    service = SimulationService(scenario, journal=True)
    service.build(initialize=False)
    journal = service.journal
    for entry in journal.entries:
        if entry.source == build_journal.FIELD:
            for path in entry.detail.split(" (")[0].split(", "):
                assert fields.field_at(path) is not None, (entry.module, entry.attribute, path)
    assert journal.last("satArray_wing+y", "theta2Init").value == pytest.approx(math.radians(5.0))
    assert journal.last("satArrayDrivePower_wing+y", "nodePowerOut").value == pytest.approx(-3.0)
    assert journal.last("satArrayDrive_wing-y", "endStops").value == pytest.approx([math.radians(-30.0),
                                                                                    math.radians(30.0)])


# -- the thermal model (decision SAD-6; the synthetic run, no Basilisk) -----------------

def _thermal_wing(**overrides):
    """A 2 m x 1 m wing deploying along +y, its cells facing +x."""
    values = dict(name="wing", mass_kg=6.0, span_m=2.0, width_m=1.0, hinge_position_b=[0.0, 0.5, 0.0],
                  deploy_direction_b=[0.0, 1.0, 0.0], normal_b=[1.0, 0.0, 0.0], first_mode_hz=0.3,
                  damping_ratio=0.01)
    values.update(overrides)
    return SolarArrayConfig(**values)


def _thermal_spacecraft(*arrays):
    from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig

    parts = [ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=200.0)]
    return type("Sc", (), {"name": "sat", "model": SpacecraftModelConfig(parts=parts), "solar_arrays": list(arrays),
                           "power": None, "data_handling": None, "comms_pointing": None})()


def test_a_driven_array_s_faces_start_at_its_initial_angle_and_turn_with_the_drive():
    """The initial drive angle turns the cells about +y from +x toward -z
    (right hand); a recorded drive angle turns them over time, and a
    deflection then tips them as before, about the turned hinge."""
    from spacemissionstudio.thermal import geometry

    sc = _thermal_spacecraft(_thermal_wing(drive_initial_angle_deg=90.0))
    geom = geometry.build(sc.model, arrays=sc.solar_arrays)
    cells, back = [f for f in geom.facets if f.array == "wing"]
    assert np.allclose(cells.normal_b, [0.0, 0.0, -1.0]) and np.allclose(back.normal_b, [0.0, 0.0, 1.0])
    turned = geometry.articulated_normals(geom.facets, geom.arrays, {}, {"wing": np.radians([0.0, 90.0, 180.0])})
    index = len(geom.facets) - 2
    assert np.allclose(turned[:, index], [[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [-1.0, 0.0, 0.0]])
    tipped = geometry.articulated_normals(geom.facets, geom.arrays, {"wing": np.radians([90.0])},
                                          {"wing": np.radians([90.0])})
    assert np.allclose(tipped[0, index], [0.0, -1.0, 0.0])  # the tip along the turned normal, the cells to -e
    assert np.allclose(turned[:, 0], geom.facets[0].normal_b)  # the bus does not turn


def test_the_thermal_sunlight_follows_the_recorded_drive_angle():
    """Inertial attitude, the Sun along +x: with the drive angle recorded as
    phi(t), the cells get S cos(phi) in sunlight; without the record the
    initial angle holds, with a warning."""
    import thermal_fixtures as fixtures

    from spacemissionstudio.constants import SOLAR_FLUX_1AU_W_M2
    from spacemissionstudio.engine.results import TimeSeries
    from spacemissionstudio.thermal import environment, geometry

    sc = _thermal_spacecraft(_thermal_wing(drive="sun_tracking"))
    geom = geometry.build(sc.model, arrays=sc.solar_arrays)
    run = fixtures.circular_run(orbits=1.0)
    t = run.series["sat.position_N"].time_s
    phi = np.radians(60.0) * np.sin(2.0 * np.pi * t / 900.0)
    wrapped = np.remainder(phi + np.pi, 2.0 * np.pi) - np.pi
    run.add(TimeSeries("sat.solar_array.wing.drive_angle", t, ("drive_angle",), wrapped[:, None], "rad"))
    env = environment.build(run, "sat", "earth", geom.facets, arrays=geom.arrays)
    cells = len(geom.facets) - 2
    lit = env.illumination > 0.5
    assert env.solar()[lit, cells] == pytest.approx(SOLAR_FLUX_1AU_W_M2 * np.cos(phi[lit]), rel=2e-4)
    assert not any("drive angle" in w for w in env.warnings)
    still = environment.build(fixtures.circular_run(orbits=1.0), "sat", "earth", geom.facets, arrays=geom.arrays)
    assert any("drive angle was not recorded" in w for w in still.warnings)


def test_the_meshed_array_starts_at_its_initial_drive_angle():
    """The meshed model places the array's elements turned by the initial
    drive angle too: their cell normals face -z for 90 deg about +y."""
    from spacemissionstudio.thermal import mesh

    rotation, hinge = mesh._array_frame(_thermal_wing(drive_initial_angle_deg=90.0))
    assert np.allclose(rotation[:, 2], [0.0, 0.0, -1.0]) and np.allclose(rotation[:, 1], [0.0, 1.0, 0.0])
    assert np.allclose(hinge, [0.0, 0.5, 0.0])


def test_a_two_axis_array_s_faces_start_tipped_and_follow_the_recorded_tip():
    """The initial tip tips the faces about the hinge line before a run and
    in the meshed model; in a run the recorded tip adds to the recorded
    deflection: with the cells at +x and the drive at 0, a 90 deg tip turns
    them to -y (n cos e - e sin e)."""
    import thermal_fixtures as fixtures

    from spacemissionstudio.engine.results import TimeSeries
    from spacemissionstudio.thermal import environment, geometry, mesh

    wing = _thermal_wing(drive="sun_tracking_two_axis", drive_elevation_limit_deg=90.0,
                         drive_initial_elevation_deg=30.0)
    geom = geometry.build(_thermal_spacecraft(wing).model, arrays=[wing])
    cells = [f for f in geom.facets if f.array == "wing"][0]
    tilt = math.radians(30.0)
    assert np.allclose(cells.normal_b, [math.cos(tilt), -math.sin(tilt), 0.0])
    rotation, _ = mesh._array_frame(wing)
    assert np.allclose(rotation[:, 2], cells.normal_b)
    run = fixtures.circular_run(orbits=0.1)
    t = run.series["sat.position_N"].time_s
    run.add(TimeSeries("sat.solar_array.wing.deflection", t, ("deflection",), np.full((len(t), 1), 0.1), "rad"))
    run.add(TimeSeries("sat.solar_array.wing.drive_elevation", t, ("drive_elevation",),
                       np.full((len(t), 1), math.pi / 2.0 - 0.1), "rad"))
    run.add(TimeSeries("sat.solar_array.wing.drive_angle", t, ("drive_angle",), np.zeros((len(t), 1)), "rad"))
    deflection = environment._deflections(run, "sat", geom.facets, t, [])
    assert deflection["wing"] == pytest.approx(np.full(len(t), math.pi / 2.0))
    turned = geometry.articulated_normals(geom.facets, geom.arrays, deflection, {"wing": np.zeros(len(t))})
    assert np.allclose(turned[0, len(geom.facets) - 2], [0.0, -1.0, 0.0])
