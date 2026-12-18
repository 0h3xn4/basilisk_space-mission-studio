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
"""Actuator sizing from the disturbance momentum (``analyses.disturbances``,
``DisturbanceBudget.sizing``; 42 review I42-04): a constant plus a
sinusoidal torque splits into its known secular and cyclic parts, and the
wheels, the time between dumps and the torque rods follow from them."""

import math

import numpy as np
import pytest
from test_disturbance_torques import _synthetic

from spacemissionstudio.analyses import disturbances
from spacemissionstudio.schema.scenario import ActuatorConfig

PERIOD = 6000.0  # [s]
SECULAR = 2e-6  # [N*m]
CYCLIC = 1e-5  # [N*m]


def _budget(orbits=2, **kwargs):
    w = 2.0 * math.pi / PERIOD  # [rad/s]
    result, sc = _synthetic(lambda t: np.column_stack([SECULAR + CYCLIC * np.sin(w * t), 0 * t, 0 * t]), PERIOD,
                            orbits, **kwargs)
    return result, sc


def test_a_constant_plus_a_sinusoid_splits_into_its_secular_and_cyclic_parts():
    """T = 2e-6 + 1e-5 sin(w t) about x over two orbits: H = 2e-6 t +
    (1e-5 / w)(1 - cos w t), so the secular torque is 2e-6 N*m and the
    cyclic amplitude 1e-5 / w; y and z have neither."""
    result, sc = _budget()
    sizing = disturbances.disturbance_budget(result, sc).sizing()
    assert sizing.whole_orbits and sizing.window_s == pytest.approx(2 * PERIOD)
    assert sizing.secular_torque_n_m == pytest.approx([SECULAR, 0.0, 0.0], abs=1e-12)
    amplitude = CYCLIC * PERIOD / (2.0 * math.pi)  # [N*m*s]
    assert sizing.cyclic_amplitude_n_m_s[0] == pytest.approx(amplitude, rel=1e-3)
    assert sizing.cyclic_amplitude_n_m_s[1:] == pytest.approx([0.0, 0.0], abs=1e-15)
    assert sizing.wheel_needed_n_m_s[0] == pytest.approx(amplitude, rel=1e-3)
    assert disturbances.disturbance_budget(result, sc).sizing(0.25).wheel_needed_n_m_s[0] == pytest.approx(
        1.25 * amplitude, rel=1e-3)


def test_the_wheels_dump_when_the_secular_torque_has_filled_what_the_cyclic_part_leaves():
    """A 0.05 N*m*s wheel on x: (0.05 - H_cyc (1 + margin)) / 2e-6 s
    between dumps; inf about an axis with no secular torque; 0 when the
    wheel cannot even hold the cyclic momentum."""
    result, sc = _budget()
    sc.actuators = [ActuatorConfig("reaction_wheel", "rw-x", {"gsHat_B": [1.0, 0.0, 0.0], "maxMomentum": 0.05}),
                    ActuatorConfig("reaction_wheel", "rw-y", {"gsHat_B": [0.0, 1.0, 0.0], "maxMomentum": 0.05})]
    budget = disturbances.disturbance_budget(result, sc)
    sizing = budget.sizing(0.1)
    amplitude = sizing.cyclic_amplitude_n_m_s[0]
    dumps = sizing.time_between_dumps_s()
    assert dumps[0] == pytest.approx((0.05 - 1.1 * amplitude) / SECULAR, rel=1e-6)
    assert math.isinf(dumps[1])
    assert budget.sizing(500.0).time_between_dumps_s()[0] == 0.0
    rows = sizing.rows()
    assert [row[0] for row in rows] == ["Secular torque [N·m]", "Cyclic momentum [N·m·s]",
                                        "Wheel momentum needed, margin 10 % [N·m·s]", "The wheels hold [N·m·s]",
                                        "Time between dumps [h]"]
    assert rows[-1][2] == "no secular torque"
    record = sizing.to_record()
    assert record["time_between_dumps_s"][1] is None and record["margin"] == 0.1


def test_the_torque_rods_cancel_the_secular_torque_at_the_weakest_field():
    """|T_sec| / B_min = 2e-6 / 3e-5 A*m^2 with a constant 30 uT field; no
    field recorded, no rod sizing."""
    result, sc = _budget(dipole=(0.0, 0.0, 0.1))
    sc.actuators = [ActuatorConfig("magnetic_torque_rod", "mtb-x", {"gtHat_B": [1.0, 0.0, 0.0],
                                                                    "max_dipole_a_m2": 0.2})]
    sizing = disturbances.disturbance_budget(result, sc).sizing()
    assert sizing.field_min_t == pytest.approx(3e-5)
    assert sizing.dipole_needed_a_m2() == pytest.approx(SECULAR / 3e-5, rel=1e-9)
    labels = [row[0] for row in sizing.dipole_rows()]
    assert labels == ["Dipole to cancel the secular torque", "Weakest field of the run", "The rods give, weakest axis"]
    result, sc = _budget(field=(0.0, 0.0, 0.0))
    assert disturbances.disturbance_budget(result, sc).sizing().dipole_needed_a_m2() is None


def test_a_run_shorter_than_an_orbit_is_sized_over_the_run():
    """Half an orbit: the sizing window is the run, not whole orbits."""
    result, sc = _budget(orbits=0.5)
    sizing = disturbances.disturbance_budget(result, sc).sizing()
    assert not sizing.whole_orbits and sizing.window_s == pytest.approx(0.5 * PERIOD)


def test_the_sizing_figures_have_their_traces():
    """The secular torque, the cyclic momentum per axis and the dipole each
    have a trace whose value is the figure."""
    from spacemissionstudio.analyses import run_analyses

    result, sc = _budget(dipole=(0.0, 0.0, 0.1))
    budget = disturbances.disturbance_budget(result, sc)
    traces = run_analyses._sizing_traces("p/", budget, sc, "source")
    sizing = budget.sizing()
    assert traces["sizing/secular/x"].value == pytest.approx(sizing.secular_torque_n_m[0])
    assert traces["sizing/cyclic/x"].value == pytest.approx(sizing.cyclic_amplitude_n_m_s[0])
    assert traces["sizing/dipole"].value == pytest.approx(sizing.dipole_needed_a_m2())
    assert traces["sizing/dipole"].equation_id == "analyses.secular_dipole"
