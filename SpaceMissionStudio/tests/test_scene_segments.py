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
"""Arms and booms in Results › 3D View (engine.scene_segments, decision
MB-37): the parts each segment moves, where they go, and the boxes of
segments that the 3D model does not show."""

import numpy as np
import pytest
from tests.test_arms import _arm, _boom, _hinged, _scenario

from spacemissionstudio.engine import arms, scene3d, scene_segments
from spacemissionstudio.engine.live_view import LiveFeed
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui import mission_view_payload
from spacemissionstudio.schema.model import ModelJointConfig, ModelPartConfig

_RADIUS_M = 7.0e6
_ANGLES = {"shoulder": [10.0, 60.0], "upper": [0.0, -40.0], "fore": [20.0, 45.0]}  # [deg] from 0 s to 100 s
_REACH = {"stage-1": [0.0, 0.8], "stage-2": [0.0, 0.5]}  # [m]


def _with_model(scenario):
    """The arm of ``scenario`` in its 3D model: an upper arm, a forearm and
    a hand on it, each joint with all that it carries."""
    model = scenario.spacecraft[0].model
    for name, x_m in (("upper arm", 1.0), ("forearm", 2.0), ("hand", 2.6)):
        model.parts.append(ModelPartConfig(name=name, shape="box", dimensions_m={"x": 0.4, "y": 0.1, "z": 0.1},
                                         position_b_m=[x_m, 0.0, 0.0]))
    model.joints += [ModelJointConfig("upper", parts=["upper arm", "forearm", "hand"], origin_b_m=[0.5, 0.0, 0.0]),
                     ModelJointConfig("fore", parts=["forearm", "hand"], origin_b_m=[1.5, 0.0, 0.0])]
    return scenario


def _run(scenario, still=()):
    """A run of 100 s with every joint moved evenly, its command elsewhere,
    without those of ``still``."""
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 100.0, 11)
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"), np.column_stack([_RADIUS_M + 0 * t, 7.5e3 * t, 0 * t]),
                          units="m"))
    result.add(TimeSeries(f"{name}.attitude_sigma_BN", t, ("1", "2", "3"), np.zeros((11, 3)), units="-"))
    for kind, leaf, ends, unit in (("hinged", "angle", _ANGLES, np.pi / 180.0), ("sliding", "extension", _REACH, 1.0)):
        for segment, (first, last) in ends.items():
            if segment not in still:
                own = unit * np.linspace(first, last, 11)
                result.add(TimeSeries(f"{name}.{kind}.{segment}.{leaf}", t, (leaf, "command"),
                                      np.column_stack([own, own + 9.0])))
    return result


def _middle(craft, frame, part):
    """The middle [m] of the corners of ``part`` as drawn at ``frame``."""
    owner = np.repeat(np.asarray(craft.part_of_triangle), 3)
    corners = scene3d.turned_vertices(craft, frame)[0][owner == craft.part_names.index(part)]
    return 1000.0 * (corners.max(axis=0) + corners.min(axis=0)) / 2.0 if part not in ("upper arm", "forearm", "hand") \
        else 1000.0 * np.unique(corners.round(9), axis=0).mean(axis=0)


def test_the_joints_of_the_model_say_what_each_segment_moves():
    """A joint with a segment's name gives it the parts it carries; a part
    that two of them carry goes with the outer one. The first shoulder
    joint has no mass and no part, so nothing is drawn for it, and the
    parts are where engine.arms puts their segment."""
    scenario = _with_model(_scenario(_arm()))
    scenario.validate()
    scene = scene3d.build_scene(scenario, _run(scenario), max_frames=11)
    (craft,) = scene.crafts
    assert [(s["segment"], [craft.part_names[k] for k in s["parts"]]) for s in craft.segments] == [
        ("upper", ["upper arm"]), ("fore", ["forearm", "hand"])]
    assert not any("segment" in note for note in scene.notes)
    for frame, part in ((0, 0.0), (10, 1.0), (4, 0.4)):
        joints = [first + part * (last - first) for first, last in _ANGLES.values()]
        places = arms.poses(_arm(), joints)
        for name, (turn, shift), x_m in (("upper arm", places[1], 1.0), ("forearm", places[2], 2.0), ("hand", places[2], 2.6)):
            np.testing.assert_allclose(_middle(craft, frame, name), turn @ [x_m, 0.0, 0.0] + shift, atol=2e-6)
    bus = np.isin(np.repeat(craft.part_of_triangle, 3), [p for s in craft.segments for p in s["parts"]], invert=True)
    np.testing.assert_array_equal(scene3d.turned_vertices(craft, 10)[0][bus], scene3d.turned_vertices(craft, 0)[0][bus])


@pytest.mark.parametrize("sides,angle", [((0.4, 0.2, 0.1), 0.7), ((0.3, 0.3, 1.0), 0.0)])
def test_a_segment_without_a_part_is_the_box_of_its_mass_and_inertia(sides, angle):
    """The box has the sides whose uniform mass gives the inertia, also
    about turned axes, and its faces look outward. A box with two equal
    sides lies along the body's axes."""
    mass = 3.0
    own = np.diag([mass / 12.0 * (sum(s ** 2 for s in sides) - side ** 2) for side in sides])
    turn = arms.rotation(np.array([1.0, 2.0, 2.0]) / 3.0, angle)
    segment = _hinged(mass_kg=mass, inertia_kg_m2=(turn @ own @ turn.T).reshape(-1).tolist())
    corners, triangles = scene_segments.box(segment)
    offsets = corners - segment.center_of_mass_b_m
    np.testing.assert_allclose(offsets.mean(axis=0), 0.0, atol=1e-12)
    np.testing.assert_allclose(np.sort(np.ptp(offsets @ turn, axis=0)), np.sort(sides), atol=1e-6)
    a, b, c = (offsets[triangles[:, k]] for k in range(3))
    assert (np.einsum("ij,ij->i", np.cross(b - a, c - a), a + b + c) > 0.0).all()
    point = scene_segments.box(_hinged(inertia_kg_m2=[0.0] * 9))[0]
    np.testing.assert_allclose(np.ptp(point, axis=0), scene_segments.THINNEST_M)


def test_a_boom_that_the_model_does_not_show_slides_as_boxes():
    """Each stage of the boom is a box, added to the model, and the outer
    one goes as far as both extensions; the view says that they are
    boxes. A box moves without any 3D model too."""
    scenario = _scenario([], _boom())
    result = _run(scenario)
    for model in (scenario.spacecraft[0].model, None):
        scenario.spacecraft[0].model = model
        scene = scene3d.build_scene(scenario, result, max_frames=11)
        (craft,) = scene.crafts
        assert craft.part_names[-2:] == ["stage-1", "stage-2"] and len(craft.face_colors) == len(craft.triangles)
        assert any("stage-1 and stage-2: drawn as boxes" in note for note in scene.notes)
        for name, extension in (("stage-1", 0.8), ("stage-2", 1.3)):
            np.testing.assert_allclose(_middle(craft, 10, name) - _middle(craft, 0, name), [-extension, 0.0, 0.0], atol=1e-6)


def test_a_joint_that_was_not_recorded_and_a_model_drawn_bent_are_said_so():
    """Without one of its joints a chain stays at the start of the run;
    a model joint off 0 would turn the segment twice."""
    scenario = _with_model(_scenario(_arm()))
    scenario.spacecraft[0].model.joints[-1].angle_deg = 15.0
    scene = scene3d.build_scene(scenario, _run(scenario, still=("fore",)), max_frames=11)
    (craft,) = scene.crafts
    assert any("shoulder, upper and fore were not recorded" in note for note in scene.notes)
    assert any("has fore at an angle other than 0" in note for note in scene.notes)
    np.testing.assert_array_equal(*(scene3d.turned_vertices(craft, frame)[0] for frame in (0, 10)))


def test_the_view_gets_each_segment_with_its_triangles_and_places():
    """The payload lists the segments after the array drives: their runs of
    triangles, and a turn and a shift [km] per frame."""
    scenario = _with_model(_scenario(_arm()))
    scene = scene3d.build_scene(scenario, _run(scenario), max_frames=11)
    upper, fore = mission_view_payload.turns_payload(scene.crafts[0])
    assert (upper["segment"], fore["segment"]) == ("upper", "fore")
    assert np.array(fore["pose"]).shape == (11, 12)
    turn, shift = arms.poses(_arm(), [60.0, -40.0, 45.0])[2]
    np.testing.assert_allclose(fore["pose"][-1], [*turn.reshape(-1), *shift / 1000.0], atol=2e-9)
    counts = [sum(stop - start for start, stop in np.reshape(turn["runs"], (-1, 2))) for turn in (upper, fore)]
    assert counts == [12, 24]


def test_a_live_run_moves_the_segments_from_its_first_sample():
    """Live, each frame has the joints of its sample; the scene before
    keeps its own frames."""
    scenario = _with_model(_scenario(_arm(), _boom()))
    name = scenario.spacecraft[0].name
    feed = LiveFeed(duration_s=100.0)
    order = [*_ANGLES, *_REACH]
    feed.start([name], [True], _RADIUS_M, joints=[(name, segment) for segment in order])

    def push(start, stop):
        for n in range(start, stop):
            joints = [np.radians(first + n / 10.0 * (last - first)) for first, last in _ANGLES.values()]
            joints += [n / 10.0 * last for _first, last in _REACH.values()]
            feed.push(10.0 * n, [(_RADIUS_M, 7.5e4 * n, 0.0)], [(0.0, 7.5e3, 0.0)], [(0.0, 0.0, 0.0)], joints=joints)

    push(0, 4)
    scene = mission_view_payload.live_scene(scenario, feed, feed.drain())
    before = scene.crafts[0].segments
    push(4, 11)
    grown = mission_view_payload.live_frames(scene, feed, feed.drain())
    assert [len(s["poses"]) for s in before] == [4] * 4 and len(grown.crafts[0].segments[0]["poses"]) == 11
    whole = scene3d.build_scene(scenario, _run(scenario), max_frames=11)
    for live, flown in zip(grown.crafts[0].segments, whole.crafts[0].segments, strict=True):
        np.testing.assert_allclose(live["poses"], flown["poses"], atol=1e-12)
    frames = mission_view_payload.frames_payload(grown, 4, 11)["crafts"][0]["turns"]
    assert [np.shape(turn["pose"]) for turn in frames] == [(7, 12)] * 4


@pytest.mark.requires_basilisk
def test_the_probe_samples_the_joints_of_a_run():
    """Each live sample has every joint's angle and extension as the
    results hold it at that time, and the samples change no result."""
    from spacemissionstudio.engine.service import SimulationService

    from tests.test_live_view import _identical

    scenario = _scenario(_arm(), _boom())
    scenario.sim_settings.duration_days = 0.0008  # [day]
    scenario.sim_settings.dynamics_task_rate_s = 0.5  # [s] short enough for the joints
    plain = SimulationService(scenario).run()
    service = SimulationService(scenario)
    service.live_feed = LiveFeed(interval_s=10.0)  # [s]
    probed = service.run()
    _identical(plain, probed)
    name = scenario.spacecraft[0].name
    samples = service.live_feed.drain()
    assert service.live_feed.joints == [(name, segment) for segment in [*_ANGLES, *_REACH]]
    for column, series in enumerate([*(f"hinged.{s}.angle" for s in _ANGLES), *(f"sliding.{s}.extension" for s in _REACH)]):
        recorded = probed.series[f"{name}.{series}"]
        rows = [np.flatnonzero(np.isclose(recorded.time_s, t)) for t in samples.times_s]
        pairs = [(samples.joints[k, column], recorded.data[row[0], 0]) for k, row in enumerate(rows) if len(row)]
        assert len(pairs) >= 3 and np.ptp(recorded.data[:, 0]) > 0.1
        np.testing.assert_allclose(*np.transpose(pairs), atol=1e-12)
