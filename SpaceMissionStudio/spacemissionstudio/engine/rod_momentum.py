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
r"""
Momentum management with the magnetic torque rods: the flight software
module ``rodMomentumManagement`` (decisions ROD-1 to ROD-6).

**The law** is that of Basilisk's ``mtbMomentumManagement`` (Autonomous
Vehicle Systems Lab, University of Colorado at Boulder, ISC licence), from
E. Hogan and H. Schaub, "Three-Axis Attitude Control Using Redundant Reaction
Wheels with Continuous Momentum Dumping", J. Guid. Control Dyn. 38(10), 2015.
The rods' dipoles ``m`` give the torque nearest to the one that takes the
wheels' momentum error out,

    (G m) x b = -c Gs Js (Omega - Omega_bias)

by least squares and with the smallest ``m``; each dipole is then cut at the
rod's largest one, and the wheels give back what the rods do to the body.

**Why it is the app's own.** Basilisk finds ``m`` with an iteration
(``svdcmp``) that now and then does not end in 30 tries, about once in 10,000 to
30,000 steps. The command of that step is then wrong, by up to all of it, and the last
bits of the field decide which step it is. No rod can push along the field,
so two of the three equations are enough. This module writes them in two
directions across the field and makes their rows perpendicular with one
rotation. The answer comes from a fixed number of operations.

**Two versions of one module.** ``fsw_export/app_modules/rodMomentumManagement.c``
is the module in C: the runs of the installers take it (``cpp/controller``), and
the flight software export writes it into its projects. An install from
source has no extension and runs the class here. Both do the same operations
in the same order and give the same bits.

The module keeps Basilisk's names, and the spacecraft's module keeps its tag
``<spacecraft>_mtbMomentumManagement``, so a value override or a probe
of an older scenario still finds it.
"""

from __future__ import annotations

import ctypes
import math
from functools import lru_cache
from types import SimpleNamespace
from typing import Any

#: [T] the least field across a combination of rods that can be used (as Basilisk's).
LEAST_FIELD = 1.0e-11
#: [-] the least determinant of the wheels' axes times their transpose for a torque about every axis.
LEAST_DETERMINANT = 1.0e-12
NAME = "rodMomentumManagement"


def _dot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b) -> list[float]:
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _across(u) -> tuple[list[float], list[float]]:
    """Two directions across the unit vector ``u``: first x second = u."""
    least = 0  # the body axis that is farthest from u
    for i in (1, 2):
        if abs(u[i]) < abs(u[least]):
            least = i
    axis = [0.0, 0.0, 0.0]
    axis[least] = 1.0
    first = _cross(u, axis)
    length = math.sqrt(_dot(first, first))
    first = [value / length for value in first]
    return first, _cross(u, first)


def rod_dipoles(axes_b, field_b, wanted_b) -> list[float]:
    """[A*m^2] The smallest dipoles of the rods along ``axes_b`` whose
    torque in the field ``field_b`` [T] is nearest to ``wanted_b`` [N*m]
    (module docstring). No rod's largest dipole is in it."""
    dipoles = [0.0] * len(axes_b)
    size = math.sqrt(_dot(field_b, field_b))  # [T]
    if not size >= LEAST_FIELD:
        return dipoles
    first, second = _across([value / size for value in field_b])
    # The torque of a rod g of 1 A*m^2 about a direction e is e . (g x b) = g . (b x e).
    sides = [_dot(first, wanted_b), _dot(second, wanted_b)]  # [N*m]
    rows = [[size * _dot(g, second) for g in axes_b], [-size * _dot(g, first) for g in axes_b]]  # [T]
    squares, product = [0.0, 0.0], 0.0  # [T^2]
    for one, other in zip(*rows):
        squares[0] += one * one
        squares[1] += other * other
        product += one * other
    if product != 0.0:  # one Jacobi rotation makes the two rows perpendicular
        zeta = (squares[1] - squares[0]) / (2.0 * product)
        t = (-1.0 if zeta < 0.0 else 1.0) / (abs(zeta) + math.sqrt(1.0 + zeta * zeta))
        c = 1.0 / math.sqrt(1.0 + t * t)
        s = c * t
        sides = [c * sides[0] - s * sides[1], s * sides[0] + c * sides[1]]
        rows = [[c * one - s * other for one, other in zip(*rows)], [s * one + c * other for one, other in zip(*rows)]]
    for side, row in zip(sides, rows):
        square = 0.0  # [T^2]
        for value in row:
            square += value * value
        if math.sqrt(square) >= LEAST_FIELD:
            share = side / square
            for j, value in enumerate(row):
                dipoles[j] += share * value
    return dipoles


def wheel_shares(axes_b) -> list[list[float]]:
    """[-] For each wheel along ``axes_b``, the three numbers that give its
    part of a torque on the body, the smallest wheel torques together; zeros
    when the wheels cannot turn the body about every axis."""
    m = [[0.0] * 3 for _ in range(3)]
    for i in range(3):
        for j in range(3):
            for g in axes_b:
                m[i][j] += g[i] * g[j]
    inverse = [_cross(m[1], m[2]), _cross(m[2], m[0]), _cross(m[0], m[1])]  # m is symmetric, and so is its inverse
    determinant = _dot(m[0], inverse[0])
    if not determinant > LEAST_DETERMINANT:
        return [[0.0, 0.0, 0.0] for _ in axes_b]
    return [[_dot(inverse[i], g) / determinant for i in range(3)] for g in axes_b]


def _to_body(axes_b, values) -> list[float]:
    out = [0.0, 0.0, 0.0]
    for g, value in zip(axes_b, values):
        for i in range(3):
            out[i] += g[i] * value
    return out


@lru_cache(maxsize=1)
def _python_class() -> type:
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging, sysModel

    slots = len(messaging.RWSpeedMsgPayload().wheelSpeeds)  # Basilisk's MAX_EFF_CNT

    def filled(values) -> list[float]:
        """As a C array of the module: ``values`` and then zeros."""
        values = [float(value) for value in values]
        if len(values) > slots:
            raise ValueError(f"{NAME}: {len(values)} values for {slots} wheels or rods")
        return values + [0.0] * (slots - len(values))

    class rodMomentumManagement(sysModel.SysModel):  # noqa: N801 -- as the module in C
        """The module in Python (module docstring). Its messages and values
        have the names and the kinds of the module in C, so the flight
        software export reads both the same way."""

        def __init__(self):
            super().__init__()
            # The first two fields of the module in C, as they lie there: NASA cFS changes them by their
            # address while a run goes on (cfs.flight_software).
            self._settings = (ctypes.c_double * (slots + 1))()
            self.rwParamsInMsg = messaging.RWArrayConfigMsg_C()
            self.mtbParamsInMsg = messaging.MTBArrayConfigMsg_C()
            self.tamSensorBodyInMsg = messaging.TAMSensorBodyMsg_C()
            self.rwSpeedsInMsg = messaging.RWSpeedMsg_C()
            self.rwMotorTorqueInMsg = messaging.ArrayMotorTorqueMsg_C()
            self.mtbCmdOutMsg = messaging.MTBCmdMsg_C()
            self.rwMotorTorqueOutMsg = messaging.ArrayMotorTorqueMsg_C()
            for message in (self.mtbCmdOutMsg, self.rwMotorTorqueOutMsg):
                message.init()
            self.rwConfigParams = messaging.RWArrayConfigMsgPayload()
            self.mtbConfigParams = messaging.MTBArrayConfigMsgPayload()
            self._speedError = self._momentumError = self._ideal = self._wheelTorques = ()
            self.hDeltaWheels_B = self.tauIdealRW_B = self.tauDesiredMTB_B = self.tauDesiredRW_B = [0.0, 0.0, 0.0]
            self._wheels: list = []  # the axis of each
            self._inertias: list = []  # [kg*m^2]
            self._shares: list = []
            self._rods: list = []  # the axis of each
            self._largest: list = []  # [A*m^2]

        @property
        def wheelSpeedBiases(self) -> list[float]:  # noqa: N802
            return self._settings[:slots]  # [rad/s]

        @wheelSpeedBiases.setter
        def wheelSpeedBiases(self, values) -> None:  # noqa: N802
            self._settings[:slots] = filled(values)

        @property
        def cGain(self) -> float:  # noqa: N802
            return self._settings[slots]  # [1/s]

        @cGain.setter
        def cGain(self, value) -> None:  # noqa: N802
            self._settings[slots] = float(value)

        def getConfig(self):  # noqa: N802
            """The address of the settings, as ``this``: what Basilisk's
            modules in C give of their structure."""
            return SimpleNamespace(this=ctypes.addressof(self._settings))

        # The arrays of the module in C, made only when something reads them.
        wheelSpeedError_W = property(lambda self: filled(self._speedError))  # [rad/s]
        hDeltaWheels_W = property(lambda self: filled(self._momentumError))  # [N*m*s]
        tauIdealRW_W = property(lambda self: filled(self._ideal))  # [N*m]
        tauDesiredRW_W = property(lambda self: filled(self._wheelTorques))  # [N*m]
        GsInverse = property(lambda self: [v for share in self._shares for v in share]
                             + [0.0] * 3 * (slots - len(self._shares)))

        def Reset(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            for name in ("rwParamsInMsg", "mtbParamsInMsg", "tamSensorBodyInMsg", "rwSpeedsInMsg",
                         "rwMotorTorqueInMsg"):
                if not getattr(self, name).header.isLinked:
                    raise RuntimeError(f"Error: {NAME}.{name} is not connected.")
            self.rwConfigParams, self.mtbConfigParams = self.rwParamsInMsg.read(), self.mtbParamsInMsg.read()
            wheels, rods = int(self.rwConfigParams.numRW), int(self.mtbConfigParams.numMTB)
            axes, self._inertias = list(self.rwConfigParams.GsMatrix_B), list(self.rwConfigParams.JsList)[:wheels]
            self._wheels = [axes[3 * k:3 * k + 3] for k in range(wheels)]
            self._shares = wheel_shares(self._wheels)
            matrix, self._largest = list(self.mtbConfigParams.GtMatrix_B), list(self.mtbConfigParams.maxMtbDipoles)[:rods]
            self._rods = [[matrix[j], matrix[rods + j], matrix[2 * rods + j]] for j in range(rods)]

        def UpdateState(self, CurrentSimNanos):  # noqa: N802,N803
            field = list(self.tamSensorBodyInMsg.read().tam_B)  # [T]
            speeds = self.rwSpeedsInMsg.read().wheelSpeeds  # [rad/s]
            torques = self.rwMotorTorqueInMsg.read()
            gain = -self.cGain
            self._speedError = [speed - bias for speed, bias in zip(speeds, self._settings[:len(self._wheels)])]
            self._momentumError = [inertia * error for inertia, error in zip(self._inertias, self._speedError)]
            self._ideal = [gain * momentum for momentum in self._momentumError]
            self.hDeltaWheels_B = _to_body(self._wheels, self._momentumError)
            self.tauIdealRW_B = _to_body(self._wheels, self._ideal)
            dipoles = [limit if m > limit else -limit if m < -limit else m
                       for m, limit in zip(rod_dipoles(self._rods, field, self.tauIdealRW_B), self._largest)]
            self.tauDesiredMTB_B = _cross(_to_body(self._rods, dipoles), field)
            missing = [given - asked for given, asked in zip(self.tauDesiredMTB_B, self.tauIdealRW_B)]
            self._wheelTorques = [ideal + _dot(share, missing) for ideal, share in zip(self._ideal, self._shares)]
            self.tauDesiredRW_B = [-value for value in _to_body(self._wheels, self._wheelTorques)]
            command = messaging.MTBCmdMsgPayload()
            command.mtbDipoleCmds = dipoles
            self.mtbCmdOutMsg.write(command, CurrentSimNanos, self.moduleID)
            wheels = len(self._wheels)
            motors = list(torques.motorTorque)
            torques.motorTorque = [motor + own for motor, own in zip(motors, self._wheelTorques)] + motors[wheels:]
            self.rwMotorTorqueOutMsg.write(torques, CurrentSimNanos, self.moduleID)

    return rodMomentumManagement


def module() -> Any:
    """A module of this installation: in C with the extension, else in Python."""
    from . import controller_extension

    made = controller_extension.rod_momentum()
    return _python_class()() if made is None else made
