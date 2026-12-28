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
"""What the attitude gains give (42 review I42-02, ``engine.control_gains``):
the small-angle natural frequency, damping, settling time and overshoot
against their closed forms and against a step response of the simulation,
and the warnings for a loop too fast for the flight software step."""

import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import control_gains

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def test_the_read_out_is_the_second_order_loop_of_k_and_p():
    """K 1 N*m, P 0.7 N*m*s, I 1 kg*m^2: w_n = sqrt(1 / 4) = 0.5 rad/s,
    zeta = 0.7 / sqrt(1) = 0.7, overshoot exp(-pi 0.7 / sqrt(0.51)) = 4.6 %;
    the settling time is where the free response last leaves 2 %."""
    response = control_gains.axis_response("x", 1.0, 0.7, 1.0)
    assert response.natural_frequency_rad_s == pytest.approx(0.5)
    assert response.natural_frequency_hz == pytest.approx(0.5 / (2.0 * math.pi))
    assert response.damping == pytest.approx(0.7)
    assert response.overshoot == pytest.approx(math.exp(-math.pi * 0.7 / math.sqrt(1.0 - 0.49)))
    t = response.settling_time_s
    assert abs(control_gains.free_response(np.array([t]), 0.5, 0.7)[0]) == pytest.approx(0.02, abs=1e-6)
    later = np.linspace(t + 1e-6, t + 200.0, 20001)
    assert np.all(np.abs(control_gains.free_response(later, 0.5, 0.7)) <= 0.02 + 1e-9)


def test_an_overdamped_loop_settles_on_its_slow_pole_without_overshoot():
    """zeta 10: no overshoot; the slow pole w_n (zeta - sqrt(zeta^2 - 1))
    sets the settling time, about ln(1 / 0.02) over it."""
    response = control_gains.axis_response("z", 1.0, 10.0, 1.0)
    assert response.overshoot == 0.0
    slow = 0.5 * (10.0 - math.sqrt(99.0))  # [1/s]
    assert response.settling_time_s == pytest.approx(math.log(1.0 / 0.02) / slow, rel=0.01)
    critical = control_gains.axis_response("y", 1.0, 1.0, 1.0)  # zeta = 1
    assert critical.damping == 1.0 and critical.overshoot == 0.0
    assert critical.settling_time_s == pytest.approx(5.834 / 0.5, rel=1e-3)  # (1 + w t) e^(-w t) = 0.02


def test_the_read_out_uses_the_gains_the_engine_applies_per_body_axis():
    """Unticked K and P are the reference gains scaled to the mean inertia,
    as engine.fsw applies them; each body axis takes its own moment; a
    gain that is not positive gives no read-out."""
    inertia = [10.0, 0.0, 0.0, 0.0, 20.0, 0.0, 0.0, 0.0, 30.0]  # [kg*m^2]
    scaled = control_gains.default_mrp_gains_for_inertia(inertia)
    assert control_gains.applied_gains({}, inertia) == scaled
    assert control_gains.applied_gains({"K": 2.0}, inertia) == {"K": 2.0, "P": scaled["P"]}
    responses = control_gains.gain_response({}, inertia)
    assert [r.axis for r in responses] == ["x", "y", "z"]
    assert [r.inertia_kg_m2 for r in responses] == [10.0, 20.0, 30.0]
    assert responses[0].natural_frequency_rad_s == pytest.approx(math.sqrt(scaled["K"] / 40.0))
    assert control_gains.gain_response({"K": 0.0}, inertia) == []
    assert control_gains.gain_response({}, None) == []
    rows = control_gains.response_rows(responses)
    assert rows[0][0] == "x" and len(rows[0]) == 5


def test_a_loop_too_fast_for_the_flight_software_or_barely_damped_is_a_warning():
    """f_n above a tenth of the flight software rate, or zeta below 0.3,
    each gives one warning naming the axes; the default gains give none."""
    fast = control_gains.gain_response({"K": 400.0, "P": 40.0}, [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0])  # f_n 1.6 Hz
    notes = control_gains.gain_warnings(fast, 1.0)
    assert len(notes) == 1 and "tenth of the flight software rate" in notes[0] and "x, y, z" in notes[0]
    assert control_gains.gain_warnings(fast, 0.01) == []
    assert control_gains.gain_warnings(fast, None) == []
    ringing = control_gains.gain_response({"K": 1.0, "P": 0.1}, [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0])
    assert any("damping ratio is below 0.3" in note for note in control_gains.gain_warnings(ringing, 0.1))
    assert control_gains.gain_warnings(control_gains.gain_response({}, [10.0, 0, 0, 0, 10.0, 0, 0, 0, 10.0]),
                                       1.0) == []


def test_a_step_response_of_the_simulation_matches_the_read_out():
    """Released 1 deg off an inertial reference about x (K 1, P 0.7,
    I 1 kg*m^2, 0.05 s step, ideal torque): the simulated overshoot is
    within half a percentage point of the read-out and the settling time
    within 5 %, the accuracy of the small-angle, continuous loop."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(_TEMPLATES / "06_attitude_pointing_basic.json")
    sc = scenario.spacecraft[0]
    # the template's wings turn and swing: not the rigid body of the hand calculation
    sc.solar_arrays, sc.model.joints = [], []
    sc.fsw_mode, sc.fsw_params = "inertial3D", {"sigma_R0N": [0.0, 0.0, 0.0]}
    sc.inertia_kg_m2 = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]  # [kg*m^2]
    sc.control_params = {"K": 1.0, "P": 0.7}
    theta0 = math.radians(1.0)  # [rad]
    sc.sigma_bn_init = [math.tan(theta0 / 4.0), 0.0, 0.0]
    sc.omega_bn_b_init_rad_s = [0.0, 0.0, 0.0]
    scenario.sim_settings.dynamics_task_rate_s = 0.05  # [s]
    scenario.sim_settings.duration_days = 40.0 / 86400.0  # [day]
    service = SimulationService(scenario, loop_margin={sc.name: (1.0, 0)})
    service.run()
    stage = service.spacecraft_handles[sc.name].loop_margin
    t, error = np.asarray(stage.time_s), np.asarray(stage.error_rad) / theta0
    expected = control_gains.axis_response("x", 1.0, 0.7, 1.0)
    first_zero = int(np.argmax(np.diff(error) > 0.0))  # |error| turns up again after crossing zero
    assert error[first_zero:].max() == pytest.approx(expected.overshoot, abs=0.005)
    settled = t[np.flatnonzero(error > control_gains.SETTLING_BAND)[-1]]
    assert settled == pytest.approx(expected.settling_time_s, rel=0.05)
