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
"""The design tools of the attitude control against python-control, and the
wheels' jitter against Pinocchio (docs/validation.md)."""

import math

import numpy as np
import pytest
from external_cases import COUPLED_INERTIA, COUPLED_LOOPS, FILTERS, IMBALANCE, LOOP_INERTIA, LOOPS, MARGIN_RUN
from external_check import agrees, reference, worst
from test_external_attitude import attitude_scenario


def control_config(loop):
    from spacemissionstudio.schema.designed_controller import DesignedControllerConfig, TorqueFilterConfig

    return DesignedControllerConfig(law="axes", kp=list(loop["kp"]), kd=list(loop["kd"]), ki=list(loop["ki"]),
                                    filters=[TorqueFilterConfig(**FILTERS[name]) for name in loop["filters"]])


def test_the_filters_are_python_controls():
    """CTL-01: each filter, made discrete by the bilinear transform that keeps its frequency."""
    from spacemissionstudio.engine.designed_controller import filter_coefficients
    from spacemissionstudio.schema.designed_controller import TorqueFilterConfig

    for name, values in reference("control_loops")["results"]["filters"].items():
        ours = filter_coefficients(TorqueFilterConfig(**FILTERS[name]), 0.1)
        half = len(values) // 2 + 1  # a first-order filter has no third coefficient
        agrees("CTL-01 filters", f"numbers of the filter {name}", worst([*ours[:half], *ours[3:3 + half - 1]], values), 1e-9, "-")


@pytest.mark.parametrize("name", LOOPS)
def test_the_margins_and_the_response_of_a_loop_are_python_controls(name):
    """CTL-02: the linear loop of a designed controller about each axis."""
    from spacemissionstudio.engine.designed_controller import linear

    loop = LOOPS[name]
    found = linear(control_config(loop), np.diag(LOOP_INERTIA).ravel().tolist(), loop["step_s"])
    same_margins(f"CTL-02 loop {name}", found, reference("control_loops")["results"][name], loop["step_s"])


def same_margins(where, found, theirs, step_s):
    assert found.stable
    for axis, their in zip(found.axes, theirs, strict=True):
        agrees(where, "phase margin", abs(axis.phase_margin_deg - their["phase_deg"]), 0.2, "deg")
        agrees(where, "crossover (relative)", abs(axis.crossover_hz / their["crossover_hz"] - 1.0), 5e-3, "-")
        agrees(where, "delay margin (relative)", abs(axis.delay_margin_s / their["delay_s"] - 1.0), 0.01, "-")
        agrees(where, "gain margin", abs((-1.0 if axis.gain_margin_db is None else axis.gain_margin_db) - their["gain_db"]),
               0.1, "dB")
        agrees(where, "least gain", abs((1.0 if axis.low_gain_margin_db is None else axis.low_gain_margin_db)
                                        - their["low_gain_db"]), 0.2, "dB")
        agrees(where, "settling time", abs(axis.settling_s - their["settling_s"]), 1.01 * step_s, "s")
        agrees(where, "overshoot", abs(axis.overshoot - their["overshoot"]), 1e-6, "-")


@pytest.mark.parametrize("name", COUPLED_LOOPS)
def test_the_margins_of_a_loop_with_coupled_axes_are_python_controls(name):
    """CTL-05: a controller given as a gain matrix or as the matrices of a system with states, continuous or sampled."""
    from spacemissionstudio.engine.designed_controller import linear
    from spacemissionstudio.schema.designed_controller import DesignedControllerConfig, StateSpaceConfig

    loop, theirs = COUPLED_LOOPS[name], reference("control_coupled")["results"]
    if "matrix" in loop:
        config = DesignedControllerConfig(law="matrix", matrix=[list(row) for row in loop["matrix"]])
    else:
        sampled = "method" in loop  # the app gets the sampled matrices themselves
        given = theirs["sampled"][name] if sampled else {k: [list(row) for row in loop[k]] for k in "abcd"}
        config = DesignedControllerConfig(law="states", states=StateSpaceConfig(
            **given, sample_time_s=loop["step_s"] if sampled else 0.0))
    config.validate("law")
    same_margins(f"CTL-05 {name.replace('_', ' ')}", linear(config, list(COUPLED_INERTIA), loop["step_s"]),
                 theirs["loops"][name], loop["step_s"])


def test_the_margins_found_in_runs_are_python_controls():
    """CTL-03: the gain and the delay that make a run unstable, found with runs, and the prediction."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.analyses.control_margins import control_margins, predicted_delay_margin

    case, theirs = MARGIN_RUN, reference("control_loops")["results"]
    smooth, sampled = theirs["run_continuous"], theirs["run_sampled"]
    guess = predicted_delay_margin("x", case["K"], case["P"], case["inertia_kg_m2"])
    agrees("CTL-03 margins of a run", "predicted delay margin (relative)", abs(guess.delay_margin_s / smooth["delay_s"] - 1.0),
           1e-6, "-")
    agrees("CTL-03 margins of a run", "predicted phase margin", abs(guess.phase_margin_deg - smooth["phase_deg"]), 1e-4, "deg")
    moment = case["inertia_kg_m2"]
    made = attitude_scenario(
        {"epoch_utc": "2026-03-01T00:00:00", "r_km": (7000.0, 0.0, 0.0), "v_km_s": (0.0, 7.546, 0.0), "seconds": 600.0,
         "step_s": case["step_s"], "mass_kg": 50.0, "inertia_kg_m2": (moment, 0, 0, 0, moment, 0, 0, 0, moment)},
        **{"sat.fsw_mode": "inertial3D", "sat.control_params": {"K": case["K"], "P": case["P"]}})
    found = control_margins(made, "sat-1", max_gain=10.0)
    limit = 10.0 ** (sampled["gain_db"] / 20.0)
    off = max(found.gain_margin / limit, limit / found.gain_unstable)
    agrees("CTL-03 margins of a run", "gain margin outside its two runs", max(0.0, 20.0 * math.log10(off)), 0.5, "dB")
    agrees("CTL-03 margins of a run", "delay margin", abs(found.delay_margin_steps - theirs["run_delay_steps"]), 1, "steps")


def test_the_swing_from_an_unbalanced_wheel_is_pinocchios():
    """CTL-04: the static and the dynamic imbalance, each alone, on a rigid body."""
    from spacemissionstudio.engine.wheel_jitter import wheel_jitter
    from spacemissionstudio.schema.scenario import ActuatorConfig

    case = IMBALANCE
    for name, static, dynamic in (("static", case["static_kg_m"], 0.0), ("dynamic", 0.0, case["dynamic_kg_m2"])):
        made = attitude_scenario({"epoch_utc": "2026-03-01T00:00:00", "r_km": (7000.0, 0.0, 0.0), "v_km_s": (0.0, 7.546, 0.0),
                                  "seconds": 60.0, "step_s": 1.0, **case})
        made.spacecraft[0].actuators = [ActuatorConfig("reaction_wheel", "w", {
            "gsHat_B": list(case["wheel_axis"]), "rWB_B": list(case["wheel_position_m"]), "rw_type": "custom",
            "Omega_max": 6000.0, "u_max": 0.1, "Js": 1e-3, "U_s": static, "U_d": dynamic, "Omega": case["speed_rpm"]})]
        ours, theirs = wheel_jitter(made.spacecraft[0])[0].amplitude_rad, reference("pinocchio_jitter")["results"][name]
        agrees("CTL-04 wheel jitter", f"swing from the {name} imbalance (relative)",
               worst(ours, theirs) / max(theirs), 0.02, "-")
