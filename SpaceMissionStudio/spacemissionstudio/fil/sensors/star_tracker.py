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
"""The star tracker's kit (slice FIL-32, design section 15.1 P2f): the
scenario's ``star_tracker`` as Basilisk's ``StarTracker``, with its
noise, and the case frame turned from the body frame by the plant's
mount. Basilisk's ``stComm`` on the same frames, which turns the case's
attitude into the body's, is the reference.

Each step the tracker sends one frame: its quaternion (scalar first,
times the truth's ``q_sign``), its time tag and a counter one higher;
its status word is 0. Each step records the true attitude
(``q_true_BN``, scalar 0 or more), the angle between the firmware's
``q_BN`` and the truth in arcseconds (``attitude_error_arcsec``; a
zero quaternion is 180 degrees off), the same for ``stComm``
(``ref_error_arcsec``), and the firmware's error less the reference's
(``excess_error_arcsec``).
"""

from __future__ import annotations

import math

import numpy as np

from ...engine.seeds import derived_seed
from ...schema.firmware import StarTrackerParameters

ARCSEC_PER_RAD = 180.0 / math.pi * 3600.0


def angle_arcsec(q_a, q_b) -> float:
    """[arcsec] The turn between two attitudes as quaternions, either sign;
    180 degrees when one is zero or not finite."""
    a, b = np.asarray(q_a, dtype=float), np.asarray(q_b, dtype=float)
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    if not (na > 0.0 and nb > 0.0) or not (math.isfinite(na) and math.isfinite(nb)):
        return 180.0 * 3600.0
    return 2.0 * math.acos(min(1.0, abs(float(a @ b)) / (na * nb))) * ARCSEC_PER_RAD


def positive(q) -> list[float]:
    """The quaternion with its scalar 0 or more."""
    return [float(v) for v in (-np.asarray(q, dtype=float) if q[0] < 0.0 else np.asarray(q, dtype=float))]


class StarTrackerKit:
    open_loop = True
    fault_arrays = ("q_case", "frame_time_ns", "frame_count")

    def __init__(self, sensors, parameters, seed: int):
        self.sensor = sensors.sensors[0]
        self.parameters = parameters or StarTrackerParameters()
        self.seed = int(seed)
        self.frames = 0

    def dcm_CB(self) -> np.ndarray:
        """[-] Body to case, from the plant's 3-2-1 mount angles."""
        from Basilisk.utilities import RigidBodyKinematics as rbk

        p = self.parameters
        angles = [math.radians(a) for a in (p.mount_yaw_deg, p.mount_pitch_deg, p.mount_roll_deg)]
        return np.asarray(rbk.euler3212C(angles), dtype=float)

    def build(self, sim, task: str, links) -> None:
        from Basilisk.fswAlgorithms import stComm
        from Basilisk.simulation import starTracker

        tracker = starTracker.StarTracker()
        tracker.ModelTag = f"filSt_{self.sensor.name}"
        noise_rad = math.radians(float(self.sensor.params.get("noise_arcsec", 0.0)) / 3600.0)
        tracker.PMatrix = (noise_rad * self.parameters.noise_scale * np.eye(3)).tolist()
        tracker.dcm_CB = self.dcm_CB().tolist()
        tracker.RNGSeed = derived_seed(self.seed, f"filSt_{self.sensor.name}")
        tracker.scStateInMsg.subscribeTo(links.state)
        sim.AddModelToTask(task, tracker, None, 20)
        reference = stComm.stComm()
        reference.ModelTag = "filStComm"
        reference.dcm_BP = [float(v) for v in self.dcm_CB().T.flatten()]  # row by row
        reference.stSensorInMsg.subscribeTo(tracker.sensorOutMsg)
        sim.AddModelToTask(task, reference, None, 10)  # after the tracker
        self.tracker, self.reference = tracker, reference

    def config(self, rate_ns: int) -> dict:
        from Basilisk.utilities import RigidBodyKinematics as rbk

        p = self.parameters
        return {"rate_ns": rate_ns, "q_BC": positive(rbk.C2EP(self.dcm_CB().T)),
                "max_age_ns": int(round(p.max_age_s * 1e9)), "norm_tolerance": p.norm_tolerance,
                "max_jump_deg": p.max_jump_deg}

    def inputs(self, time_ns: int, truth) -> dict:
        frame = self.tracker.sensorOutMsg.read()
        self.frames = (self.frames + 1) & 0xFFFFFFFF
        self.estimate = list(self.reference.stAttOutMsg.read().MRP_BdyInrtl)
        return {"time_ns": time_ns, "frame_time_ns": int(frame.timeTag),
                "q_case": [truth.q_sign * float(v) for v in frame.qInrtl2Case], "frame_count": self.frames,
                "st_status": 0}

    def record(self, truth, outputs: dict) -> dict:
        from Basilisk.utilities import RigidBodyKinematics as rbk

        q_true = positive(rbk.C2EP(truth.dcm_BN))
        q_ref = rbk.MRP2EP(self.estimate)
        error = angle_arcsec(outputs.get("q_BN", [0.0, 0.0, 0.0, 0.0]), q_true)
        ref_error = angle_arcsec(q_ref, q_true)
        return {"q_true_BN": q_true, "attitude_error_arcsec": error, "ref_error_arcsec": ref_error,
                "excess_error_arcsec": error - ref_error}
