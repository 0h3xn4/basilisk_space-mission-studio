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
"""B-dot detumble, then the spacecraft's attitude control (engine.detumble,
``SpacecraftConfig.detumble``; second-pass 42 review I42-32, decisions BD-1
to BD-8): the law, the published gain, the split over the rods, the
hand-over, the discrete-step notes, the scenario's checks and a run."""

import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import detumble
from spacemissionstudio.schema import ScenarioValidationError
from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION
from spacemissionstudio.schema.migrations import migrate
from spacemissionstudio.schema.scenario import Scenario

TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
TEMPLATE_13 = TEMPLATES / "13_magnetic_torque_rod_momentum_management.json"  # four wheels, torque rods, LEO
MU_EARTH = 3.986004415e14  # [m^3/s^2]


def _data(detumble_section=None, rate_deg_s=(5.0, -4.0, 3.0), hours: float = 2.0, management: bool = True):
    """Template 13 with a starting body rate and ``detumble_section``."""
    data = json.loads(TEMPLATE_13.read_text(encoding="utf-8"))
    sc = data["spacecraft"][0]
    sc["omega_bn_b_init_rad_s"] = [math.radians(v) for v in rate_deg_s]
    if not management:
        sc["magnetic_momentum_management"] = None
    if detumble_section is not None:
        sc["detumble"] = detumble_section
    data["sim_settings"]["duration_days"] = hours / 24.0
    return data


# -- the law ---------------------------------------------------------------------------------------------------------

def test_the_dipole_is_minus_the_gain_over_the_field_squared_times_its_rate():
    """m = -(k / |B|^2) dB/dt: a 3e-5 T field turning at 1e-7 T/s across it with k 0.01 N*m*s gives
    -0.01 / 9e-10 * 1e-7 = -1.11 A*m^2 along the rate; no field gives none."""
    m = detumble.body_dipole([3e-5, 0.0, 0.0], [0.0, 1e-7, 0.0], 0.01)
    assert m == pytest.approx([0.0, -0.01 / 9e-10 * 1e-7, 0.0])
    assert np.all(detumble.body_dipole([0.0, 0.0, 0.0], [1.0, 0.0, 0.0], 1.0) == 0.0)


def test_the_published_gain_is_two_n_one_plus_sine_i_times_the_smallest_inertia():
    """2 n (1 + sin i) J_min for a 7000 km orbit at 60 deg and inertia diag(22, 17, 19)."""
    n = math.sqrt(MU_EARTH / 7.0e6 ** 3)
    expected = 2.0 * n * (1.0 + math.sin(math.radians(60.0))) * 17.0
    gain = detumble.published_gain(n, math.radians(60.0), [22.0, 0, 0, 0, 17.0, 0, 0, 0, 19.0])
    assert gain == pytest.approx(expected)
    r = [7.0e6, 0.0, 0.0]
    v = [0.0, math.sqrt(MU_EARTH / 7.0e6) * 0.5, math.sqrt(MU_EARTH / 7.0e6) * math.sqrt(3.0) / 2.0]
    assert detumble.start_gain(MU_EARTH, r, v, [22.0, 0, 0, 0, 17.0, 0, 0, 0, 19.0]) == pytest.approx(expected)


def test_the_rods_share_the_dipole_and_scale_down_together():
    """Three orthogonal rods take the body dipole as it is; past a rod's limit all three scale by one factor,
    so the direction stays."""
    axes = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    assert detumble.rod_dipoles([1.0, -2.0, 0.5], axes, [5.0, 5.0, 5.0]) == pytest.approx([1.0, -2.0, 0.5])
    scaled = detumble.rod_dipoles([10.0, -20.0, 5.0], axes, [5.0, 5.0, 5.0])
    assert scaled == pytest.approx([2.5, -5.0, 1.25])


def test_the_detumble_ends_when_the_rate_stays_low_for_the_hold_time():
    """No dipole on the first step; a dipole while the rate is high; a low rate restarts the hold when it
    rises again; after the hold the detumble ends for good and gives no dipole."""
    state = detumble.Detumble(0.01, math.radians(0.5), 60.0)
    field = np.array([3e-5, 0.0, 0.0])
    assert np.all(state.step(0.0, field, math.radians(5.0)) == 0.0)
    assert np.linalg.norm(state.step(1.0, field + [0.0, 1e-7, 0.0], math.radians(5.0))) > 0.0
    state.step(10.0, field, math.radians(0.1))
    state.step(40.0, field, math.radians(1.0))  # the rate rises again: the hold starts over
    state.step(50.0, field, math.radians(0.1))
    state.step(100.0, field, math.radians(0.1))
    assert state.active
    assert np.all(state.step(110.0, field, math.radians(0.1)) == 0.0)
    assert not state.active and state.endedAt == 110.0
    assert np.all(state.step(120.0, field, math.radians(5.0)) == 0.0) and not state.active


def test_the_step_notes_name_both_discrete_limits():
    """k dt / J_min of 2 or more, and half a turn per step, each give a note; a safe step gives none."""
    inertia = [2.0, 0, 0, 0, 3.0, 0, 0, 0, 4.0]
    assert detumble.step_notes("sat", 0.01, inertia, 1.0, 5.0) == []
    notes = detumble.step_notes("sat", 5.0, inertia, 1.0, 200.0)
    assert len(notes) == 2 and "unstable" in notes[0] and "half a turn" in notes[1]


# -- the scenario ----------------------------------------------------------------------------------------------------

def test_the_scenario_checks_the_detumble_section():
    """A rate of 0, a negative hold, a zero gain, no torque rods, no wheels or a momentum-bias mode are refused;
    the torque rods need no momentum management with a detumble."""
    Scenario.from_dict(_data({"until_rate_deg_s": 0.5}, management=False)).validate()
    for section, message in (({"until_rate_deg_s": 0.0}, "until_rate_deg_s must be a rate > 0"),
                             ({"until_rate_deg_s": 0.5, "hold_s": -1.0}, "hold_s must be a time >= 0"),
                             ({"until_rate_deg_s": 0.5, "gain_n_m_s": 0.0}, "gain_n_m_s must be a gain > 0")):
        with pytest.raises(ScenarioValidationError, match=message):
            Scenario.from_dict(_data(section)).validate()
    data = _data({"until_rate_deg_s": 0.5}, management=False)
    data["spacecraft"][0]["actuators"] = [a for a in data["spacecraft"][0]["actuators"]
                                          if a["kind"] != "magnetic_torque_rod"]
    with pytest.raises(ScenarioValidationError, match="detumble needs at least one 'magnetic_torque_rod'"):
        Scenario.from_dict(data).validate()
    data = _data({"until_rate_deg_s": 0.5}, management=False)
    data["spacecraft"][0]["actuators"] = [a for a in data["spacecraft"][0]["actuators"]
                                          if a["kind"] != "reaction_wheel"]
    with pytest.raises(ScenarioValidationError, match="reaction wheels to hand over to"):
        Scenario.from_dict(data).validate()


def test_an_older_file_opens_without_a_detumble():
    """Version 36 migrates to the current version by only setting the version, and has no detumble."""
    data = _data()
    data["schema_version"] = 36
    migrated = migrate(copy.deepcopy(data))
    assert migrated["schema_version"] == CURRENT_SCHEMA_VERSION
    assert Scenario.from_dict(migrated).spacecraft[0].detumble is None


def test_the_series_names_list_the_detumble_s_own():
    """A spacecraft with a detumble lists its three series and the rods' dipoles."""
    from spacemissionstudio.engine import series_names

    scenario = Scenario.from_dict(_data({"until_rate_deg_s": 0.5}, management=False))
    names = series_names.expected_series_names(scenario)
    name = scenario.spacecraft[0].name
    assert {f"{name}.detumble.active", f"{name}.detumble.body_rate", f"{name}.detumble.dipole",
            f"{name}.mtb_dipole_commanded"} <= set(names)


# -- a run -----------------------------------------------------------------------------------------------------------

def test_a_run_detumbles_with_the_rods_then_hands_over_to_the_wheels():
    """Template 13 started at 7.1 deg/s with momentum management: the wheels stay at rest while the rods
    detumble, the detumble ends within the two hours, and then the wheels turn (the pointing mode and
    momentum management took over)."""
    from spacemissionstudio.engine.service import SimulationService

    result = SimulationService(Scenario.from_dict(_data({"until_rate_deg_s": 0.5, "hold_s": 60.0}))).run()
    name = json.loads(TEMPLATE_13.read_text(encoding="utf-8"))["spacecraft"][0]["name"]
    active = result.series[f"{name}.detumble.active"]
    rate = result.series[f"{name}.detumble.body_rate"].data.ravel()
    speeds = result.series[f"{name}.rw_speeds"]
    assert active.data[0, 0] == 1.0 and rate[0] == pytest.approx(math.sqrt(50.0), rel=1e-6)
    ended = int(np.argmax(active.data.ravel() < 0.5))
    assert ended > 0, "the detumble did not end"
    end_s = float(active.time_s[ended])
    before = speeds.time_s < end_s - 10.0
    # No motor torque while detumbling: each wheel keeps its inertial speed, Omega + g . omega, at its start value.
    axes = np.array([a["params"]["gsHat_B"] for a in json.loads(TEMPLATE_13.read_text(encoding="utf-8"))
                     ["spacecraft"][0]["actuators"] if a["kind"] == "reaction_wheel"])
    body = result.series[f"{name}.body_rate_omega_BN_B"]
    assert np.array_equal(body.time_s, speeds.time_s)
    inertial = speeds.data + body.data @ axes.T  # [rad/s]
    assert np.max(np.abs(inertial[before] - inertial[0])) < 1e-6
    assert np.max(np.abs(speeds.data[-1])) > 1.0  # [rad/s] the wheels follow the control afterwards
    assert rate[ended - 1] < 0.5
    assert not [w for w in result.warnings if getattr(w, "rule_id", "") == "detumble.not_ended"]


def test_a_detumble_that_does_not_end_is_a_warning():
    """A 10-minute run from 7.1 deg/s cannot detumble: the run warns detumble.not_ended."""
    from spacemissionstudio.engine.service import SimulationService

    result = SimulationService(Scenario.from_dict(_data({"until_rate_deg_s": 0.5}, hours=1.0 / 6.0,
                                                        management=False))).run()
    assert [w for w in result.warnings if getattr(w, "rule_id", "") == "detumble.not_ended"]


def test_the_flight_software_export_refuses_a_detumble():
    """The detumble runs in Python (engine.detumble): the C export and SIL refuse it, with the reason."""
    from spacemissionstudio.fsw_export.capture import CaptureError, check_exportable

    scenario = Scenario.from_dict(_data({"until_rate_deg_s": 0.5}))
    with pytest.raises(CaptureError, match="detumble"):
        check_exportable(scenario, scenario.spacecraft[0].name)
