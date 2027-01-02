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
"""The command of the magnetic torque rods (``engine.rod_momentum``,
decisions ROD-1 to ROD-6): right in every step, also in the fields where the
solver of Basilisk's ``mtbMomentumManagement`` does not converge, and the
law of that module in all the others."""

import ctypes

import numpy as np
import pytest
import rod_rig
from spacemissionstudio.engine import controller_extension, rod_momentum
from spacemissionstudio.fsw_export import catalog

basilisk = pytest.mark.requires_basilisk

#: [T] Fields where ``svdcmp`` prints "no convergence in 30 svdcmp iterations" and Basilisk's command is wrong by 10 %
#: to 100 %: 8 of 120,000 random ones (Basilisk 2.13.0 on Linux).
_HARD_FIELDS = [
    [-1.7167644712674042e-05, 2.2539926910220194e-05, 1.0269136229927895e-05],
    [-1.2671661397653708e-05, -2.9327786942265226e-05, 2.051687071602291e-05],
    [-2.4006761399296805e-05, -2.2442069243414177e-05, -1.9433100570187888e-05],
    [1.4068331081700838e-05, 4.167826340294069e-06, -1.6427041022931827e-05],
    [-7.057689238626534e-06, -2.2414555123299944e-05, 6.480762090616391e-06],
    [2.2284411789580457e-05, 3.741788143026798e-08, 9.558142107190885e-06],
    [2.1668304537116858e-05, 2.215561513342248e-05, 2.4635109174420156e-05],
    [-5.9527979338952274e-06, 2.9746601549353196e-05, -2.6488667697477855e-06],
]
_SPEEDS = [100.0, -200.0, 50.0]  # [rad/s] of the wheels
_GAIN = 0.003  # [1/s]
_PYRAMID = np.array([[1.0, 1.0, 1.0], [-1.0, 1.0, 1.0], [1.0, -1.0, 1.0], [-1.0, -1.0, 1.0]]) / np.sqrt(3.0)


def _fields(count: int, seed: int = 5) -> np.ndarray:
    return np.random.default_rng(seed).uniform(-3e-5, 3e-5, (count, 3))  # [T]


@basilisk
def test_the_flight_software_commands_the_right_dipoles_in_the_fields_where_basilisks_solver_fails():
    """Three rods along the body axes have an exact answer, b x L / b^2 for a wanted torque L. Before decision ROD-1
    the commands in these fields were wrong by 10 % to 100 %."""
    fields = np.array(_HARD_FIELDS)
    wanted = -_GAIN * rod_rig.JS * np.array(_SPEEDS)  # [N*m]
    exact = np.cross(fields, wanted) / np.sum(fields * fields, axis=1)[:, None]
    assert rod_rig.flown(fields, _SPEEDS, gain=_GAIN) == pytest.approx(exact, rel=1e-9, abs=1e-9 * np.abs(exact).max())


@basilisk
@pytest.mark.parametrize("rods, largest", [(3, 1e9), (3, 1.0), (4, 1e9), (2, 1e9), (1, 1e9)])
def test_the_law_is_that_of_basilisks_module(monkeypatch, rods, largest):
    """The dipoles and the wheel torques of Basilisk's module in the fields where its solver converges, with four
    wheels and their wanted speeds, with a limit that the rods reach, and with fewer than three rods."""
    from Basilisk.fswAlgorithms import mtbMomentumManagement

    monkeypatch.setattr(controller_extension, "rod_momentum", lambda: None)  # the version in Python
    setup = {"rods": np.vstack([rod_rig.AXES, _PYRAMID[:1]])[:rods], "wheels": _PYRAMID, "largest": largest,
             "speeds": [100.0, -200.0, 50.0, 300.0], "biases": [10.0, 0.0, -20.0, 80.0], "motors": [0.01, 0.02, 0.0, -0.01]}
    fields = _fields(200)
    ours = rod_rig.commanded(rod_momentum.module(), fields, **setup)
    theirs = rod_rig.commanded(mtbMomentumManagement.mtbMomentumManagement(), fields, **setup)
    for mine, other in zip(ours, theirs):
        assert np.abs(mine - other).max() <= 1e-9 * np.abs(other).max()
    if largest == 1.0:
        assert np.any(np.abs(ours[0]) == largest)
        assert np.any(np.abs(ours[0]) < largest)


@pytest.mark.parametrize("count", [1, 2, 3, 6])
def test_the_dipoles_are_the_smallest_that_come_nearest_to_the_torque(count):
    """As numpy's pseudo-inverse of the field-rod matrix gives them, for rods in any direction."""
    draw = np.random.default_rng(count)
    for field in _fields(300, seed=count):
        rods = draw.normal(size=(count, 3))
        rods /= np.linalg.norm(rods, axis=1)[:, None]
        wanted = draw.normal(size=3) * 1e-4  # [N*m]
        best = np.linalg.pinv(np.cross(rods, field).T, rcond=1e-9) @ wanted
        assert rod_momentum.rod_dipoles(rods.tolist(), field.tolist(), wanted.tolist()) == pytest.approx(
            best, rel=1e-9, abs=1e-9 * np.abs(best).max())


def test_the_last_bits_of_the_field_do_not_decide_the_command():
    """A field changed by 1e-14 of itself changes the dipoles by about as much, in the fields that were hard too."""
    wanted = [1e-4, -2e-4, 5e-5]  # [N*m]
    for field in [*_HARD_FIELDS, *_fields(300).tolist()]:
        before, after = (np.array(rod_momentum.rod_dipoles(rod_rig.AXES.tolist(), [b * size for b in field], wanted))
                         for size in (1.0, 1.0 + 1e-14))
        assert np.abs(after - before).max() <= 1e-12 * np.abs(before).max()


def test_no_field_and_a_rod_along_the_field_give_no_command():
    """Neither can make a torque, and neither divides by zero."""
    axes = rod_rig.AXES.tolist()
    assert rod_momentum.rod_dipoles(axes, [0.0, 0.0, 0.0], [1e-4, 0.0, 0.0]) == [0.0, 0.0, 0.0]
    assert rod_momentum.rod_dipoles(axes[:1], [3e-5, 0.0, 0.0], [1e-4, 1e-4, 1e-4]) == [0.0]
    assert rod_momentum.rod_dipoles(axes, [float("nan"), 0.0, 0.0], [1e-4, 0.0, 0.0]) == [0.0, 0.0, 0.0]


def test_two_wheels_take_no_share_as_in_basilisks_module():
    """Two wheels cannot turn the body about every axis."""
    assert rod_momentum.wheel_shares(rod_rig.AXES[:2].tolist()) == [[0.0] * 3] * 2
    assert np.array(rod_momentum.wheel_shares(_PYRAMID.tolist())) == pytest.approx(np.linalg.pinv(_PYRAMID.T), abs=1e-12)


@basilisk
def test_a_module_that_is_not_connected_says_so(monkeypatch):
    """As Basilisk's modules in C do at the start of a run."""
    monkeypatch.setattr(controller_extension, "rod_momentum", lambda: None)
    module = rod_momentum.module()
    with pytest.raises(RuntimeError, match="rodMomentumManagement.rwParamsInMsg is not connected"):
        module.Reset(0)
    with pytest.raises(ValueError, match="99 values"):
        module.wheelSpeedBiases = [0.0] * 99


@basilisk
def test_the_export_takes_the_version_in_python_for_the_module_in_c(monkeypatch):
    """An exported project gets the C code, whichever version flew (decision ROD-2)."""
    monkeypatch.setattr(controller_extension, "rod_momentum", lambda: None)
    assert catalog.python_name(type(rod_momentum.module())) in catalog.MODULES


@basilisk
def test_the_settings_can_be_changed_by_their_address(monkeypatch):
    """NASA cFS writes a module's settings by the address that getConfig gives, while a run goes on: the wheel
    speeds first, then the gain, as the structure in C has them."""
    monkeypatch.setattr(controller_extension, "rod_momentum", lambda: None)
    module = rod_momentum.module()
    module.wheelSpeedBiases, module.cGain = [1.0, 2.0], 0.003  # [rad/s], [1/s]
    slots = len(module.wheelSpeedBiases)
    memory = (ctypes.c_double * (slots + 1)).from_address(int(module.getConfig().this))
    assert list(memory) == [1.0, 2.0] + [0.0] * (slots - 2) + [0.003]
    memory[1], memory[slots] = 5.0, 0.01
    assert module.wheelSpeedBiases[:3] == [1.0, 5.0, 0.0]
    assert module.cGain == 0.01
