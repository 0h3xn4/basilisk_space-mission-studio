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
"""The IMU's kit (slice FIL-32, design section 15.1 P2e): the scenario's
``imu`` as Basilisk's ``ImuSensor``, with its noise and bias, the
converters' biases and ranges from the plant, and the platform frame
turned from the body frame by the plant's mount.

The bench turns the module's platform-frame rate and acceleration into
counts: divided by their step, rounded and held within the range. The
sample counter goes up by one each step, and the IMU's status word is 0.
Each step records the truth in the body frame (``rate_true_B_rad_s``,
``accel_true_B_m_s2``), the firmware's errors from it
(``rate_error_urad_s``, ``accel_error_mm_s2``), and the same for the
reference: the counts calibrated exactly, in double precision
(``ref_rate_error_urad_s``, ``ref_accel_error_mm_s2``). The firmware's
errors less the reference's are ``excess_rate_error_urad_s`` and
``excess_accel_error_mm_s2``.
"""

from __future__ import annotations

import math

import numpy as np

from ...engine.seeds import derived_seed
from ...schema.firmware import ImuParameters


def _counts(values, step: float, top: int) -> list[int]:
    return [int(max(-top, min(top, round(float(v) / step)))) for v in values]


class ImuKit:
    open_loop = True
    fault_arrays = ("rate_counts", "accel_counts", "sample_count")

    def __init__(self, sensors, parameters, seed: int):
        self.sensor = sensors.sensors[0]
        self.parameters = parameters or ImuParameters()
        self.seed = int(seed)
        self.samples = 0
        self.rate_counts = [0, 0, 0]
        self.accel_counts = [0, 0, 0]

    def dcm_PB(self) -> np.ndarray:
        """[-] Body to platform, from the plant's 3-2-1 mount angles."""
        from Basilisk.utilities import RigidBodyKinematics as rbk

        p = self.parameters
        angles = [math.radians(a) for a in (p.mount_yaw_deg, p.mount_pitch_deg, p.mount_roll_deg)]
        return np.asarray(rbk.euler3212C(angles), dtype=float)

    def build(self, sim, task: str, links) -> None:
        from Basilisk.simulation import imuSensor

        p, params = self.parameters, self.sensor.params
        imu = imuSensor.ImuSensor()
        imu.ModelTag = f"filImu_{self.sensor.name}"
        imu.PMatrixGyro = (float(params.get("gyro_noise_rad_s", 0.0)) * p.noise_scale * np.eye(3)).tolist()
        imu.PMatrixAccel = (float(params.get("accel_noise_m_s2", 0.0)) * p.noise_scale * np.eye(3)).tolist()
        gyro_bias = params.get("gyro_bias_rad_s", (0.0, 0.0, 0.0))
        accel_bias = params.get("accel_bias_m_s2", (0.0, 0.0, 0.0))
        imu.senRotBias = [[float(b) + o] for b, o in zip(gyro_bias, p.rate_bias(), strict=True)]
        imu.senTransBias = [[float(b) + o] for b, o in zip(accel_bias, p.accel_bias(), strict=True)]
        imu.senRotMax, imu.senTransMax = p.rate_range_rad_s, p.accel_range_m_s2
        imu.dcm_PB = self.dcm_PB().tolist()
        imu.RNGSeed = derived_seed(self.seed, f"filImu_{self.sensor.name}")
        imu.scStateInMsg.subscribeTo(links.state)
        sim.AddModelToTask(task, imu)
        self.imu = imu

    def config(self, rate_ns: int) -> dict:
        p = self.parameters
        return {"rate_ns": rate_ns, "rate_lsb_rad_s": p.rate_lsb_rad_s, "accel_lsb_m_s2": p.accel_lsb_m_s2,
                "rate_bias_rad_s": list(p.rate_bias()), "accel_bias_m_s2": list(p.accel_bias()),
                "dcm_BP": [float(v) for v in self.dcm_PB().T.flatten()],
                "rate_range_counts": p.rate_range_counts(), "accel_range_counts": p.accel_range_counts(),
                "stale_steps": int(p.stale_steps)}

    def inputs(self, time_ns: int, truth) -> dict:
        p = self.parameters
        out = self.imu.sensorOutMsg.read()
        self.rate_counts = _counts(out.AngVelPlatform, p.rate_lsb_rad_s, p.rate_range_counts())
        self.accel_counts = _counts(out.AccelPlatform, p.accel_lsb_m_s2, p.accel_range_counts())
        self.samples = (self.samples + 1) & 0xFFFFFFFF
        return {"time_ns": time_ns, "rate_counts": list(self.rate_counts), "accel_counts": list(self.accel_counts),
                "sample_count": self.samples, "imu_status": 0}

    def record(self, truth, outputs: dict) -> dict:
        p = self.parameters
        dcm_BP = self.dcm_PB().T
        ref_rate = dcm_BP @ (np.asarray(self.rate_counts, dtype=float) * p.rate_lsb_rad_s - np.asarray(p.rate_bias()))
        ref_accel = dcm_BP @ (np.asarray(self.accel_counts, dtype=float) * p.accel_lsb_m_s2
                              - np.asarray(p.accel_bias()))
        rate = np.asarray(outputs.get("rate_B_rad_s", [0.0, 0.0, 0.0]), dtype=float)
        accel = np.asarray(outputs.get("accel_B_m_s2", [0.0, 0.0, 0.0]), dtype=float)
        rate_error = float(np.linalg.norm(rate - truth.omega_B)) * 1e6
        accel_error = float(np.linalg.norm(accel - truth.accel_B)) * 1e3
        ref_rate_error = float(np.linalg.norm(ref_rate - truth.omega_B)) * 1e6
        ref_accel_error = float(np.linalg.norm(ref_accel - truth.accel_B)) * 1e3
        return {"rate_true_B_rad_s": [float(v) for v in truth.omega_B],
                "accel_true_B_m_s2": [float(v) for v in truth.accel_B],
                "rate_error_urad_s": rate_error, "accel_error_mm_s2": accel_error,
                "ref_rate_error_urad_s": ref_rate_error, "ref_accel_error_mm_s2": ref_accel_error,
                "excess_rate_error_urad_s": rate_error - ref_rate_error,
                "excess_accel_error_mm_s2": accel_error - ref_accel_error}
