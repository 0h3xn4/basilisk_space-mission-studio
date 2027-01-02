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
"""The momentum management of the torque rods on a bench, for
``tests/test_rod_momentum.py`` and ``cpp/tests/test_native_rod_momentum.py``:
the magnetic fields of a list go through it, one a step."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np

STEP_NS = 500_000_000  # [ns]
JS = 0.016  # [kg*m^2] of each wheel
AXES = np.eye(3)  # of three rods or wheels, in the body frame


def _messages(wheels, speeds):
    from Basilisk.architecture import messaging

    array = messaging.RWArrayConfigMsgPayload(GsMatrix_B=np.ravel(wheels).tolist(), JsList=[JS] * len(wheels),
                                              numRW=len(wheels))
    return (messaging.RWArrayConfigMsg().write(array),
            messaging.RWSpeedMsg().write(messaging.RWSpeedMsgPayload(wheelSpeeds=list(speeds))))


def _run(sim, field, payload, name: str, fields, logs) -> list:
    """Each of ``fields`` [T] for a step, as the value ``name`` of the message ``field``."""
    for log in logs:
        sim.AddModelToTask("t", log)
    sim.InitializeSimulation()
    for k, b in enumerate(fields):
        field.write(payload(**{name: [float(v) for v in b]}), k * STEP_NS)
        sim.ConfigureStopTime(k * STEP_NS)
        sim.ExecuteSimulation()
    return logs


def _simulation():
    from Basilisk.utilities import SimulationBaseClass

    sim = SimulationBaseClass.SimBaseClass()
    sim.CreateNewProcess("p").addTask(sim.CreateNewTask("t", STEP_NS))
    return sim


def flown(fields, speeds, *, gain=0.003, largest=1e9) -> np.ndarray:
    """[A*m^2] The commands of the flight software that a run builds
    (``fsw.build_mtb_desaturation``) for three rods and three wheels along
    the body axes: a row for each field in ``fields`` [T]."""
    from Basilisk.architecture import messaging

    from spacemissionstudio.engine import fsw
    from spacemissionstudio.schema.scenario import ActuatorConfig, MagneticMomentumManagementConfig

    sim = _simulation()
    field = messaging.MagneticFieldMsg().write(messaging.MagneticFieldMsgPayload())
    wheel_array, wheel_speeds = _messages(AXES, speeds)
    motors = messaging.ArrayMotorTorqueMsg().write(messaging.ArrayMotorTorqueMsgPayload())
    body = SimpleNamespace(addDynamicEffector=lambda effector: None,
                           scStateOutMsg=messaging.SCStatesMsg().write(messaging.SCStatesMsgPayload()))
    earth = SimpleNamespace(scStateInMsgs=[], envOutMsgs=[field], addSpacecraftToModel=lambda message: None)
    wheels = SimpleNamespace(rwSpeedOutMsg=wheel_speeds, rwMotorCmdInMsg=messaging.ArrayMotorTorqueMsgReader())
    rods = [ActuatorConfig(kind="magnetic_torque_rod", name=f"rod {k}",
                           params={"gtHat_B": axis.tolist(), "max_dipole_a_m2": largest}) for k, axis in enumerate(AXES)]
    config = MagneticMomentumManagementConfig(wheel_speed_biases_rad_s=[0.0] * 3, c_gain=gain)
    kept = fsw.build_mtb_desaturation(sim, "t", "sat", body, rods, SimpleNamespace(rwMotorTorqueOutMsg=motors),
                                      wheel_array, wheels, earth, config)
    log = kept[1].mtbCmdOutMsg.recorder()
    _run(sim, field, messaging.MagneticFieldMsgPayload, "magField_N", fields, [log])
    return np.array(log.mtbDipoleCmds)[:, :3]


def commanded(module, fields, *, rods, wheels, speeds, biases, motors, largest, gain=0.003) -> tuple:
    """The dipoles [A*m^2] and the motor torques [N*m] of ``module`` for
    rods and wheels along the rows of ``rods`` and ``wheels``."""
    from Basilisk.architecture import messaging

    sim = _simulation()
    field = messaging.TAMSensorBodyMsg().write(messaging.TAMSensorBodyMsgPayload())
    array = messaging.MTBArrayConfigMsgPayload(numMTB=len(rods), GtMatrix_B=np.ravel(np.transpose(rods)).tolist(),
                                               maxMtbDipoles=[largest] * len(rods))
    kept = [*_messages(wheels, speeds), messaging.MTBArrayConfigMsg().write(array),
            messaging.ArrayMotorTorqueMsg().write(messaging.ArrayMotorTorqueMsgPayload(motorTorque=list(motors)))]
    for reader, message in zip((module.rwParamsInMsg, module.rwSpeedsInMsg, module.mtbParamsInMsg,
                                module.rwMotorTorqueInMsg), kept):
        reader.subscribeTo(message)
    module.tamSensorBodyInMsg.subscribeTo(field)
    module.wheelSpeedBiases, module.cGain = [float(b) for b in biases], gain
    sim.AddModelToTask("t", module)
    dipoles, torques = _run(sim, field, messaging.TAMSensorBodyMsgPayload, "tam_B", fields,
                            [module.mtbCmdOutMsg.recorder(), module.rwMotorTorqueOutMsg.recorder()])
    return np.array(dipoles.mtbDipoleCmds)[:, :len(rods)], np.array(torques.motorTorque)[:, :len(wheels)]
