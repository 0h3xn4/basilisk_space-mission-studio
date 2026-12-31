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
"""The magnetometer's kit (slice FIL-32, design section 15.1 P2d): the
scenario's ``magnetometer`` as Basilisk's ``Magnetometer`` (TAM), with
its noise and bias, the converter's offset and range from the plant,
and the sensor frame turned from the body frame by the plant's mount.

The bench turns the module's sensor-frame field into counts: divided by
``lsb_T``, rounded and held within the range. The sample counter goes
up by one each step. Each step records the true field in the body frame
(``field_true_B_T``), the firmware's error from it in nT
(``field_error_nT``), and the same for the reference: the counts
calibrated exactly, in double precision (``ref_field_B_T``,
``ref_error_nT``). The firmware's error less the reference's is
``excess_error_nT``.
"""

from __future__ import annotations

import math

import numpy as np

from ...engine.seeds import derived_seed
from ...schema.firmware import MagnetometerParameters


class MagnetometerKit:
    open_loop = True
    fault_arrays = ("field_counts", "sample_count")

    def __init__(self, sensors, parameters, seed: int):
        self.sensor = sensors.sensors[0]
        self.parameters = parameters or MagnetometerParameters()
        self.seed = int(seed)
        self.samples = 0
        self.counts = [0, 0, 0]

    def dcm_SB(self) -> np.ndarray:
        """[-] Body to sensor, from the plant's 3-2-1 mount angles."""
        from Basilisk.utilities import RigidBodyKinematics as rbk

        p = self.parameters
        angles = [math.radians(a) for a in (p.mount_yaw_deg, p.mount_pitch_deg, p.mount_roll_deg)]
        return np.asarray(rbk.euler3212C(angles), dtype=float)

    def build(self, sim, task: str, links) -> None:
        from Basilisk.simulation import magnetometer

        p, params = self.parameters, self.sensor.params
        tam = magnetometer.Magnetometer()
        tam.ModelTag = f"filTam_{self.sensor.name}"
        tam.senNoiseStd = [float(v) * p.noise_scale for v in params.get("noise_std_tesla", (0.0, 0.0, 0.0))]
        bias = params.get("bias_tesla", (0.0, 0.0, 0.0))
        tam.senBias = [[float(b) + o] for b, o in zip(bias, p.offset_T(), strict=True)]
        tam.maxOutput, tam.minOutput = p.range_T, -p.range_T
        tam.dcm_SB = self.dcm_SB().tolist()
        tam.RNGSeed = derived_seed(self.seed, f"filTam_{self.sensor.name}")
        tam.stateInMsg.subscribeTo(links.state)
        tam.magInMsg.subscribeTo(links.field)
        sim.AddModelToTask(task, tam)
        self.tam = tam

    def config(self, rate_ns: int) -> dict:
        p = self.parameters
        return {"rate_ns": rate_ns, "lsb_T": [p.lsb_T] * 3, "offset_T": list(p.offset_T()),
                "dcm_BS": [float(v) for v in self.dcm_SB().T.flatten()], "field_min_T": p.field_min_T,
                "field_max_T": p.field_max_T, "range_counts": p.range_counts()}

    def inputs(self, time_ns: int, truth) -> dict:
        p = self.parameters
        top = p.range_counts()
        field_S = list(self.tam.tamDataOutMsg.read().tam_S)
        self.counts = [int(max(-top, min(top, round(v / p.lsb_T)))) for v in field_S]
        self.samples = (self.samples + 1) & 0xFFFFFFFF
        return {"time_ns": time_ns, "field_counts": list(self.counts), "sample_count": self.samples}

    def record(self, truth, outputs: dict) -> dict:
        p = self.parameters
        true_B = truth.field_B
        ref = self.dcm_SB().T @ (np.asarray(self.counts, dtype=float) * p.lsb_T - np.asarray(p.offset_T()))
        found = np.asarray(outputs.get("field_B_T", [0.0, 0.0, 0.0]), dtype=float)
        error = float(np.linalg.norm(found - true_B)) * 1e9
        ref_error = float(np.linalg.norm(ref - true_B)) * 1e9
        return {"field_true_B_T": [float(v) for v in true_B], "field_error_nT": error,
                "ref_field_B_T": [float(v) for v in ref], "ref_error_nT": ref_error,
                "excess_error_nT": error - ref_error}
