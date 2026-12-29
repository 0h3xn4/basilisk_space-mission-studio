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
"""Contact studies (``schema.contact``, ``engine.contact``,
``analyses.contact_study``, decisions MB-19 to MB-24): the bounce, the
friction and the fall against hand calculations, the momentum of a hit to
the side, the capture, and the records in the scenario file."""

import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.analyses import contact_study
from spacemissionstudio.engine import contact, docking
from spacemissionstudio.schema import load_scenario, references
from spacemissionstudio.schema.scenario import (ContactStudyConfig, DockingConfig, ScenarioValidationError,
                                                parse_scenario_text, scenario_text)

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
_BIG, _SMALL = 500.0, 150.0  # [kg]
_REDUCED = _BIG * _SMALL / (_BIG + _SMALL)  # [kg]
_DOCKING = DockingConfig("port", "big", "small", port_1_b_m=[1.0, 0.0, 0.0], port_2_b_m=[-0.5, 0.0, 0.0])


def _box(half: float) -> np.ndarray:
    return half * np.array([[x, y, z] for x in (-1.0, 1.0) for y in (-1.0, 1.0) for z in (-1.0, 1.0)])


def _craft(name: str, mass: float, half: float, center=(0.0, 0.0, 0.0)) -> contact.Craft:
    body = docking.Body(mass, mass * half ** 2 * np.diag([0.6, 0.7, 0.55]), list(center))
    return contact.Craft(name, body, [("box", _box(half))])


def _pair(center=(0.0, 0.0, 0.0)) -> list:
    return [_craft("big", _BIG, 1.0), _craft("small", _SMALL, 0.5, center)]


def _run(study: ContactStudyConfig, crafts: list, joint=None) -> contact.ContactResult:
    """``study`` with bodies of the test in place of a scenario's."""
    pytest.importorskip("Basilisk")
    mass = _REDUCED if joint is not None else crafts[0].body.mass_kg
    frequency, damping = math.sqrt(study.stiffness_n_m / mass), contact.damping_ratio(study.restitution)
    start = (contact.docking_start(study, joint, crafts[0].body, crafts[1].body) if joint is not None
             else contact.ground_start(study, crafts[0]))
    return contact.simulate(contact.Setup(study, crafts, start, joint, mass, frequency, damping,
                                          min(contact.CONTACT_PER_STEP / frequency, contact.LONGEST_STEP_S)))


def _study(**changes) -> ContactStudyConfig:
    return ContactStudyConfig(**{**dict(name="touch", docking="port", latch=False, duration_s=5.0), **changes})


# -- the file ------------------------------------------------------------------------

def _scenario(*studies):
    """Template 21's two satellites, with a docking on their +z and -z sides."""
    scenario = load_scenario(next(_TEMPLATES.glob("21_*.json")))
    scenario.sim_settings.integrator = "rkf45"
    names = [sc.name for sc in scenario.spacecraft]
    scenario.dockings = [DockingConfig("port", *names, port_1_b_m=[0.0, 0.0, 2.0], axis_1_b=[0.0, 0.0, 1.0],
                                       up_1_b=[1.0, 0.0, 0.0], port_2_b_m=[0.0, 0.0, 2.0], axis_2_b=[0.0, 0.0, 1.0],
                                       up_2_b=[1.0, 0.0, 0.0])]
    scenario.contact_studies = list(studies)
    return scenario


def test_a_study_round_trips_and_is_left_out_when_unset():
    """A study comes back unchanged from the saved text, and a scenario
    without one saves no field of it."""
    scenario = _scenario()
    assert "contact_studies" not in scenario_text(scenario)
    scenario.contact_studies = [_study(tilt_deg=[0.0, 2.0, 0.0], parts_1=["bus"]),
                                ContactStudyConfig("landing", spacecraft="rods-on", gravity_m_s2=0.01)]
    scenario.validate()
    assert parse_scenario_text(scenario_text(scenario), "test").contact_studies == scenario.contact_studies


def test_the_step_from_41_only_sets_the_version():
    """A version 41 file is the same scenario, without a study."""
    from spacemissionstudio.schema.migrations import migrate

    data = json.loads(scenario_text(_scenario()))
    data["schema_version"] = 41
    assert {**migrate(dict(data)), "schema_version": 41} == data


@pytest.mark.parametrize("change, match", [
    ({"docking": ""}, "needs a docking, or a spacecraft"),
    ({"spacecraft": "rods-on"}, "not both"),
    ({"docking": "gone"}, "not one of this scenario's dockings"),
    ({"docking": "", "spacecraft": "gone"}, "not one of this scenario's spacecraft"),
    ({"docking": "", "spacecraft": "rods-on", "parts_2": ["bus"]}, "the ground has no parts"),
    ({"offset_m": [0.0, 0.0, 0.0]}, "2 finite numbers"),
    ({"restitution": 1.0}, "restitution must be in"),
    ({"stiffness_n_m": 0.0}, "stiffness_n_m must be in"),
    ({"down_b": [0.0, 0.0, 0.0]}, "down_b"),
    ({"parts_1": [""]}, "names of parts"),
    ({"latch": 1}, "latch"),
])
def test_bad_studies_are_refused(change, match):
    """Each rule of a study names its field."""
    with pytest.raises(ScenarioValidationError, match=match):
        _scenario(_study(**change)).validate()


def test_two_studies_cannot_have_one_name_and_a_new_name_of_the_spacecraft_is_followed():
    """The names tell the output files apart, and a study over ground keeps its spacecraft."""
    with pytest.raises(ScenarioValidationError, match="unique"):
        _scenario(_study(), _study(name="TOUCH")).validate()
    scenario = _scenario(ContactStudyConfig("landing", spacecraft="rods-on"))
    references.rename_spacecraft(scenario, "rods-on", "lander")
    assert scenario.contact_studies[0].spacecraft == "lander"


# -- without Basilisk ----------------------------------------------------------------

def test_the_damping_gives_the_speed_back_that_is_asked_for():
    """The spring and the damper push only: integrated by hand here, the
    speed after the touch is the one of the formula, and back."""
    for ratio in (0.05, 0.3, 0.9, 1.0, 2.0):
        x, v, dt = 0.0, 1.0, 1.0e-4
        while x * 1.0 + 2.0 * ratio * v > 0.0:  # until the force is zero, with a frequency of 1 rad/s
            middle = v - 0.5 * dt * (x + 2.0 * ratio * v)
            x_middle = x + 0.5 * dt * v
            x, v = x + dt * middle, v - dt * (x_middle + 2.0 * ratio * middle)
        assert contact.restitution(ratio) == pytest.approx(-v, abs=2e-3)
        assert contact.damping_ratio(contact.restitution(ratio)) == pytest.approx(ratio, rel=1e-6)


def test_the_start_is_given_at_the_ports():
    """The distance, the offsets, the speeds and the rate are those of port
    2 as seen from port 1, and the common center of mass rests."""
    joint = DockingConfig("port", "big", "small", port_1_b_m=[0.0, 1.0, 0.2], axis_1_b=[0.0, 1.0, 0.0],
                          up_1_b=[0.0, 0.0, 1.0], port_2_b_m=[0.4, 0.0, 0.1], axis_2_b=[1.0, 0.0, 0.0],
                          up_2_b=[0.0, 0.0, 1.0])
    study = _study(distance_m=0.3, offset_m=[0.02, -0.01], closing_speed_m_s=0.05, lateral_speed_m_s=[0.004, 0.002],
                   tilt_deg=[0.0, 3.0, 0.0], rate_deg_s=[1.0, 0.0, 0.5])
    one, two = (craft.body for craft in _pair((0.1, 0.0, 0.05)))
    start = contact.docking_start(study, joint, one, two)
    turn = start.dcm[1].T  # to the frame of the study
    port_2 = start.r[1] + turn @ joint.port_2_b_m
    out, up, third = np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0]), np.array([1.0, 0.0, 0.0])
    assert port_2 - joint.port_1_b_m == pytest.approx(0.3 * out + 0.02 * up - 0.01 * third)
    spin = turn @ start.omega[1]
    assert spin == pytest.approx(np.radians(1.0 * out + 0.5 * third))
    speed = start.v[1] + np.cross(spin, turn @ joint.port_2_b_m) - start.v[0]
    assert speed == pytest.approx(-0.05 * out + 0.004 * up + 0.002 * third)
    assert _BIG * start.v[0] + _SMALL * (start.v[1] + np.cross(spin, turn @ two.center_of_mass_b_m)) == pytest.approx(
        np.zeros(3), abs=1e-12)
    way_out_2 = turn @ [1.0, 0.0, 0.0]
    assert math.degrees(math.acos(-way_out_2 @ out)) == pytest.approx(3.0, abs=0.01) or way_out_2 == pytest.approx(-out)
    first, second = contact.port_frames(joint)
    level = contact.docking_start(_study(), joint, one, two)
    assert level.dcm[1] @ first == pytest.approx(second)  # joined, the frames of the ports agree


def test_a_part_without_thickness_gets_one():
    """A flat part has no hull, so it gets a millimetre."""
    flat = np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 1.0], [0.0, 1.0, 1.0], [1.0, 1.0, 1.0]])
    thick = contact._thick(flat)
    assert np.ptp(thick[:, 2]) == pytest.approx(contact.THINNEST_M) and contact._thick(2.0 * thick) == pytest.approx(2.0 * thick)


# -- with Basilisk -------------------------------------------------------------------

@pytest.mark.parametrize("restituted", [0.2, 0.8])
def test_a_central_touch_gives_the_speed_the_force_and_the_time_of_the_hand_calculation(restituted):
    """Two boxes meet face to face at 0.05 m/s from 0.1 m: the touch is at
    2 s, and the force is at most what the spring alone gives."""
    result = _run(_study(restitution=restituted, stiffness_n_m=5.0e4), _pair(), _DOCKING)
    assert result.touches == 1 and result.first_touch_s == pytest.approx(2.0, abs=0.01)
    assert result.speed_m_s[-1] == pytest.approx(0.05 * restituted, rel=0.01)
    assert result.impulse_n_s == pytest.approx(_REDUCED * 0.05 * (1.0 + restituted), rel=0.005)
    if restituted == 0.8:  # nearly a spring: m v w, less the little that the damper takes
        w = math.sqrt(5.0e4 / _REDUCED)  # [rad/s]
        ratio = contact.damping_ratio(0.8)
        lag = math.acos(ratio) / math.sqrt(1.0 - ratio ** 2)
        assert result.peak_force_n == pytest.approx(_REDUCED * 0.05 * w * math.exp(-ratio * lag), rel=0.03)


def _momentum(crafts, result, at):
    """The momentum and the angular momentum of the two bodies, summed here."""
    linear, angular = np.zeros(3), np.zeros(3)
    for craft, r, v, dcm, omega in zip(crafts, result.r, result.v, result.dcm, result.omega_deg_s):
        body, turn = craft.body, dcm[at].T
        center = r[at] + turn @ body.center_of_mass_b_m
        linear += body.mass_kg * v[at]
        angular += np.cross(center, body.mass_kg * v[at]) + turn @ body.inertia_kg_m2 @ np.radians(omega[at])
    return linear, angular


def test_a_touch_to_the_side_keeps_the_momentum_and_the_angular_momentum():
    """Off the middle, tilted and with friction: both bodies turn after the
    touch, and the sums over the two stay as they were."""
    crafts = _pair((0.05, 0.0, 0.1))
    result = _run(_study(offset_m=[0.3, 0.1], tilt_deg=[2.0, 1.0, 3.0], lateral_speed_m_s=[0.02, 0.0],
                         rate_deg_s=[0.5, 0.0, 0.2]), crafts, _DOCKING)
    assert result.touches >= 1 and np.linalg.norm(result.omega_deg_s[0][-1]) > 0.1

    (linear_0, angular_0), (linear, angular) = _momentum(crafts, result, 0), _momentum(crafts, result, -1)
    assert linear == pytest.approx(linear_0, abs=1e-6 * _SMALL * 0.05)
    assert angular == pytest.approx(angular_0, abs=1e-4 * float(np.linalg.norm(angular_0)))


def test_the_ports_join_within_the_capture_distance_and_stay_together():
    """With a stiff latch, the ports join when they are 0.05 m apart, and
    the pair ends as one body. A soft one lets them swing, which a note tells."""
    crafts = _pair()
    study = _study(latch=True, tilt_deg=[0.0, 1.0, 0.5], offset_m=[0.01, 0.0], duration_s=30.0)
    result = _run(study, crafts, replace(_DOCKING, frequency_hz=0.5, damping_ratio=0.7))
    assert result.joined_at_s == pytest.approx(1.02, abs=0.01) and result.notes == []
    assert result.touches == 0 and result.peak_force_n == 0.0 < result.peak_latch_n  # joined before the shapes met
    assert result.gap_m[-1] < 1e-3 and result.misalignment_deg[-1] < 0.01 and result.speed_m_s[-1] < 1e-3
    assert np.diff(result.t_s) == pytest.approx(result.step_s, rel=1e-4)  # the latch leaves no gap in the course
    (linear, angular), (linear_0, angular_0) = _momentum(crafts, result, -1), _momentum(crafts, result, 0)
    assert linear == pytest.approx(linear_0, abs=1e-6)
    # The latch pulls at both ports, which are 0.01 m beside each other at the capture: at most that lever.
    assert float(np.linalg.norm(angular - angular_0)) < 0.01 * float(np.sum(np.linalg.norm(result.force_n, axis=1)) * result.step_s)
    soft = _run(study, crafts, _DOCKING)
    assert soft.joined_at_s == result.joined_at_s and "The latch is soft" in soft.notes[0]


def test_ports_that_miss_and_bodies_that_never_meet_are_told():
    """The notes give how near the ports came, and that nothing touched."""
    result = _run(_study(latch=True, offset_m=[0.2, 0.0], restitution=0.5), _pair(), _DOCKING)
    assert result.joined_at_s is None and "did not join" in result.notes[0]
    result = _run(_study(closing_speed_m_s=0.001), _pair(), _DOCKING)
    assert result.touches == 0 and result.first_touch_s is None and "did not touch" in result.notes[0]


def test_a_fall_and_a_slide_over_ground_by_hand():
    """A box falls half a metre at 1 m/s^2 in 1 s and then carries its
    weight. On a slope of 20 deg it slides with g (sin a - f cos a), and
    with more friction than the slope it stays."""
    fall = _run(ContactStudyConfig("fall", spacecraft="big", gravity_m_s2=1.0, distance_m=0.5, closing_speed_m_s=0.0,
                                   duration_s=15.0, down_b=[0.0, 1.0, 0.0]), [_craft("big", _BIG, 1.0)])
    assert fall.first_touch_s == pytest.approx(1.0, abs=0.01)
    assert fall.dcm[0][-1].T @ [0.0, 1.0, 0.0] == pytest.approx([0.0, 0.0, -1.0], abs=1e-3)
    assert fall.force_n[-500:].mean(axis=0) == pytest.approx([0.0, 0.0, _BIG], abs=2.0)
    slope, angle = [], math.radians(20.0)
    for friction in (0.2, 0.6):
        slide = _run(ContactStudyConfig("slide", spacecraft="big", gravity_m_s2=1.0, distance_m=0.0,
                                        closing_speed_m_s=0.0, slope_deg=20.0, friction=friction, duration_s=4.0),
                     [_craft("big", _BIG, 1.0)])
        slope.append(slide.r[0][-1][0])
    assert slope[0] == pytest.approx(0.5 * (math.sin(angle) - 0.2 * math.cos(angle)) * 16.0, rel=0.01)
    assert abs(slope[1]) < 0.01


def test_two_detailed_satellites_touch_and_the_command_writes_the_study(tmp_path, capsys):
    """The 3D models of template 21, more than 100 parts each, give the
    shapes; ``contact FILE --csv OUT`` prints and writes the study."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.cli import main

    scenario = _scenario(_study(distance_m=0.05, duration_s=1.5, latch=True))
    path, out = tmp_path / "touch.json", tmp_path / "touch.csv"
    path.write_text(scenario_text(scenario), encoding="utf-8")
    setup = contact.set_up(scenario.contact_studies[0], scenario)
    assert min(len(craft.hulls) for craft in setup.crafts) > 100
    assert main(["contact", str(path), "--csv", str(out)]) == 0
    text = capsys.readouterr().out
    assert "Largest contact force" in text and "not a full run" in text
    lines = out.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("time [s],rods-off position x [m]") and len(lines) == math.ceil(1.5 / setup.step_s) + 2
    scenario.contact_studies[0].parts_1 = ["no such part"]
    with pytest.raises(contact.ContactError, match="no part 'no such part'"):
        contact_study.contact_study(scenario, "touch")
    with pytest.raises(contact.ContactError, match="no contact study 'gone'"):
        contact_study.contact_study(scenario, "gone")
