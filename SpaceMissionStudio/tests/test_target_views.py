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
"""analyses.target_views and operations.new_target: when a camera has a
target in view, and a place on the map as a target (decisions FOV-6 to
FOV-8)."""

import math

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.analyses import target_views
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.operations import geometry, opportunities
from spacemissionstudio.operations.new_target import new_target, unique_name, with_target
from spacemissionstudio.operations.timebase import TimeBase
from spacemissionstudio.schema.model import MountConfig, MountedEquipmentConfig, SpacecraftModelConfig
from spacemissionstudio.schema.operations import TargetConfig

RADIUS_KM, PERIOD_S = 7000.0, 5800.0  # [km], [s] a circular orbit over the equator
EARTH_RATE = 7.2921159e-5  # [rad/s]


def _run(step_s: float = 20.0, stop_s: float = PERIOD_S, fov_deg: float = 20.0):
    """Template 01's spacecraft over the equator, its camera (along -x) straight down."""
    scenario = api.load(api.template("01_two_body_circular_orbit"))
    craft = scenario.spacecraft[0]
    craft.model = SpacecraftModelConfig()
    craft.model.equipment = [MountedEquipmentConfig("camera", "camera", MountConfig(
        position_m=[0.0, 0.0, 0.0], boresight=[-1.0, 0.0, 0.0], field_of_view_deg=fov_deg))]
    t = np.arange(0.0, stop_s + 1e-9, step_s)
    angle = 2.0 * math.pi * t / PERIOD_S
    out, along = (np.column_stack([np.cos(angle), np.sin(angle), 0.0 * t]),
                  np.column_stack([-np.sin(angle), np.cos(angle), 0.0 * t]))
    result = ResultSet(scenario.name)
    result.add(TimeSeries(f"{craft.name}.position_N", t, ("x", "y", "z"), 1e3 * RADIUS_KM * out, "m"))
    result.add(TimeSeries(f"{craft.name}.velocity_N", t, ("x", "y", "z"),
                          1e3 * RADIUS_KM * 2.0 * math.pi / PERIOD_S * along, "m/s"))
    result.add(TimeSeries(f"{craft.name}.attitude_sigma_BN", t, ("s1", "s2", "s3"),
                          np.column_stack([0.0 * t, 0.0 * t, np.tan(angle / 4.0)])))
    return scenario, result


def _target(name: str = "place", latitude_deg: float = 0.0, longitude_deg: float = 0.0, **more) -> TargetConfig:
    return TargetConfig(name=name, priority=1, activity="image", max_off_nadir_deg=30.0, latitude_deg=latitude_deg,
                        longitude_deg=longitude_deg, **more)


def _under(scenario, result, time_s: float) -> float:
    """The longitude [deg] under the spacecraft at ``time_s``."""
    scene = target_views.run_scene(scenario, result)
    k = int(np.argmin(np.abs(scene.times_s - time_s)))
    x, y, _z = scene.body_dcm_FN[k] @ scene.crafts[0].position_km[k]
    return math.degrees(math.atan2(y, x))


@pytest.mark.parametrize("step_s", [10.0, 200.0])
def test_a_target_is_in_view_as_long_as_plain_geometry_says(step_s):
    """FOV-6: over the equator the ground passes the camera's cone at the
    orbit's rate less the Earth's. The run's samples may be far apart."""
    scenario, result = _run(step_s)
    longitude = _under(scenario, result, 2000.0)
    (view,) = target_views.of_run(scenario, result, [target_views.ground_target(_target(longitude_deg=longitude))])
    half, ground = math.radians(10.0), 6378.137  # [rad], [km]
    reach = math.asin(RADIUS_KM / ground * math.sin(half)) - half  # [rad] at the Earth's centre
    expected = 2.0 * reach / (2.0 * math.pi / PERIOD_S - EARTH_RATE)  # [s]
    assert (view.target, view.spacecraft, view.camera) == ("place", scenario.spacecraft[0].name, "camera")
    assert view.end_s - view.start_s == pytest.approx(expected, abs=2.0)
    assert 0.5 * (view.start_s + view.end_s) == pytest.approx(2000.0, abs=1.0)


def test_a_run_shown_as_it_goes_finds_what_the_finished_run_has():
    """FOV-6: the frames of a live run, a few at a time, give the same views; one still open ends at the newest."""
    scenario, result = _run()
    targets = [target_views.ground_target(_target(longitude_deg=_under(scenario, result, 2000.0)))]
    (whole,) = target_views.of_run(scenario, result, targets)
    found = target_views.TargetViews(targets)
    for stop_s in (0.0, 500.0, 1960.0, 1980.0, 2000.0, PERIOD_S):
        found.extend(target_views.run_scene(*_run(stop_s=stop_s)))
        if stop_s == 2000.0:
            assert found.views[0].end_s == 2000.0
    (view,) = found.views
    assert (view.start_s, view.end_s) == pytest.approx((whole.start_s, whole.end_s), abs=1.0)


def test_what_is_out_of_the_cone_or_off_is_not_seen():
    """A target beside the strip or switched off, a half typed one, and a run without a camera give no view."""
    scenario, result = _run()
    longitude = _under(scenario, result, 2000.0)

    class Section:
        targets = [_target("north", 10.0, longitude), _target("off", 0.0, longitude, enabled=False),
                   _target("typed", None, longitude)]

    targets = target_views.ground_targets(Section)
    assert [target.name for target in targets] == ["north"]
    assert target_views.of_run(scenario, result, targets) == []
    seen = [target_views.ground_target(_target(longitude_deg=longitude))]
    assert len(target_views.of_run(scenario, result, seen)) == 1
    scenario.spacecraft[0].model.equipment.clear()
    assert target_views.of_run(scenario, result, seen) == []


def test_an_area_is_in_view_from_its_first_to_its_last_corner():
    """An area counts as seen while the camera sees any part of it: longer than its middle alone."""
    scenario, result = _run()
    longitude = _under(scenario, result, 2000.0)
    area = TargetConfig(name="area", priority=1, activity="image", max_off_nadir_deg=30.0, kind="polygon", cell_km=50.0,
                        vertices_deg=[[-1.0, longitude - 2.0], [-1.0, longitude + 2.0], [1.0, longitude + 2.0],
                                      [1.0, longitude - 2.0]])
    target = target_views.ground_target(area)
    assert target.corners_km.shape == (4, 3)
    (view,) = target_views.of_run(scenario, result, [target])
    (middle,) = target_views.of_run(scenario, result, [target_views.ground_target(_target(longitude_deg=longitude))])
    assert view.start_s < middle.start_s - 20.0 and view.end_s > middle.end_s + 20.0


def test_the_picture_times_of_a_run_are_the_planner_s_windows():
    """FOV-8: the whole run is looked at; straight overhead is the best time, and inside what the camera saw."""
    scenario, result = _run()
    target = _target(longitude_deg=_under(scenario, result, 2000.0))
    whole = geometry.of_whole_run(result, scenario)
    assert (whole.time_s[0], whole.time_s[-1]) == pytest.approx((0.0, result.series[
        f"{scenario.spacecraft[0].name}.position_N"].time_s[-1]))
    (window,) = opportunities.target_windows(whole, target, list(whole.tracks), TimeBase(scenario.epoch_utc))
    assert window.best_s == pytest.approx(2000.0, abs=10.0) and window.min_off_nadir_deg < 1.0
    with pytest.raises(geometry.GeometryError):
        geometry.of_whole_run(ResultSet("empty"), scenario)


def test_a_place_becomes_a_target_of_the_section_with_the_limits_of_the_last_one():
    """FOV-8: the same activity and limits as the last target; its own name."""
    scenario = api.load(api.template("35_eo_operations_week"))
    section = scenario.operations
    target = new_target(section, 10.123456, -20.0)
    last = section.targets[-1]
    assert (target.activity, target.max_off_nadir_deg, target.sun_elevation_deg) == \
        (last.activity, last.max_off_nadir_deg, last.sun_elevation_deg)
    assert (target.latitude_deg, target.longitude_deg) == (10.1235, -20.0)
    scenario.operations, added = with_target(scenario, section, target)
    assert added == [] and len(section.targets) + 1 == len(scenario.operations.targets)
    scenario.validate()
    assert new_target(scenario.operations, 0.0, 0.0).name == "target-2"
    assert unique_name("a-2", {"a-2"}) == "a-3"


@pytest.mark.parametrize("camera", [True, False])
def test_a_scenario_without_a_section_gets_an_activity_that_it_can_fly(camera):
    """FOV-8: a picture with the mounted camera; without one, straight down. The scenario is valid."""
    pytest.importorskip("PySide6")
    from spacemissionstudio.gui.operations_editor import default_section

    scenario = api.load(api.template("35_eo_operations_week"))
    scenario.operations = None
    if not camera:
        scenario.spacecraft[0].model.equipment.clear()
    section = default_section(scenario)
    scenario.operations, (added,) = with_target(scenario, section, new_target(section, 48.0, 11.0))
    (activity,) = scenario.operations.activity_types
    assert (activity.pointing, activity.equipment) == (("target", "imager") if camera else ("nadir", ""))
    assert "20 s" in added and ("imager" in added) == camera
    scenario.validate()
