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
"""The Sun sensors' kit (slice FIL-32, design section 15.1 P2c): the
scenario's ``coarse_sun_sensor`` cells as Basilisk ``CoarseSunSensor``
devices in a ``CSSConstellation``, and Basilisk's ``cssWlsEst`` on the
same cells as the reference.

A cell's current is ``full_sun_current_A`` times its output (the cosine
of the Sun's angle from its normal, with its noise, 0 outside its field
of view or in shadow). Each step records the true Sun in the body frame
(``sun_B``), the light, the angle between the firmware's direction and
the truth (``sun_error_deg``, 180 when the firmware says it has no Sun),
and the same for ``cssWlsEst`` (``wls_sun_B``, ``wls_error_deg``); the
firmware's error less ``cssWlsEst``'s is ``excess_error_deg``.
"""

from __future__ import annotations

import math

import numpy as np

from ...engine.seeds import derived_seed
from ...schema.firmware import SunSensorParameters
from ..interfaces.sun_sensor import CELLS_MAX
from .geometry import angle_deg

REFERENCE_THRESHOLD = 0.02  # [-] of full Sun: below it cssWlsEst leaves a cell out (its default 0 takes the noise)


class SunKit:
    open_loop = True
    fault_arrays = ("cell_current_A",)

    def __init__(self, sensors, parameters, seed: int):
        self.sensors = sensors.sensors
        self.parameters = parameters or SunSensorParameters()
        self.seed = int(seed)
        self.cells: list = []

    def build(self, sim, task: str, links) -> None:
        from Basilisk.architecture import messaging
        from Basilisk.fswAlgorithms import cssWlsEst
        from Basilisk.simulation import coarseSunSensor

        for sensor in self.sensors:
            cell = coarseSunSensor.CoarseSunSensor()
            cell.ModelTag = f"filCss_{sensor.name}"
            cell.nHat_B = [float(v) for v in sensor.params["nHat_B"]]
            cell.fov = math.radians(float(sensor.params.get("fov_deg", 90.0)) / 2.0)
            cell.senNoiseStd = float(sensor.params.get("noise_std", 0.0)) * self.parameters.noise_scale
            cell.RNGSeed = derived_seed(self.seed, f"filCss_{sensor.name}")
            cell.sunInMsg.subscribeTo(links.sun)
            cell.stateInMsg.subscribeTo(links.state)
            cell.sunEclipseInMsg.subscribeTo(links.eclipse)
            self.cells.append(cell)
        self.constellation = coarseSunSensor.CSSConstellation()
        self.constellation.ModelTag = "filCssConstellation"
        self.constellation.sensorList = coarseSunSensor.CSSVector(self.cells)  # the list holds no reference
        sim.AddModelToTask(task, self.constellation)
        self.config_msg = messaging.CSSConfigMsg().write(messaging.CSSConfigMsgPayload(
            nCSS=len(self.cells), cssVals=[messaging.CSSUnitConfigMsgPayload(CBias=1.0, nHat_B=_unit(s.params["nHat_B"]))
                                          for s in self.sensors]))
        self.estimator = cssWlsEst.cssWlsEst()
        self.estimator.ModelTag = "filCssWlsEst"
        self.estimator.sensorUseThresh = REFERENCE_THRESHOLD  # noise outside a cell's view is no reading
        self.estimator.cssDataInMsg.subscribeTo(self.constellation.constellationOutMsg)
        self.estimator.cssConfigInMsg.subscribeTo(self.config_msg)
        sim.AddModelToTask(task, self.estimator)

    def config(self, rate_ns: int) -> dict:
        normals = [float(v) for s in self.sensors for v in _unit(s.params["nHat_B"])]
        fov = [float(s.params.get("fov_deg", 90.0)) / 2.0 for s in self.sensors]
        return {"rate_ns": rate_ns, "num_cells": len(self.sensors),
                "full_sun_current_A": self.parameters.full_sun_current_A,
                "normal_B": normals + [0.0] * (3 * CELLS_MAX - len(normals)),
                "fov_half_deg": fov + [0.0] * (CELLS_MAX - len(fov))}

    def inputs(self, time_ns: int, truth) -> dict:
        cosines = list(self.constellation.constellationOutMsg.read().CosValue)[:len(self.cells)]
        currents = [max(float(c), 0.0) * self.parameters.full_sun_current_A for c in cosines]
        self.estimate = np.asarray(self.estimator.navStateOutMsg.read().vehSunPntBdy, dtype=float)
        return {"time_ns": time_ns, "cell_current_A": currents + [0.0] * (CELLS_MAX - len(currents))}

    def record(self, truth, outputs: dict) -> dict:
        sun_B = truth.sun_B
        wls = self.estimate
        found = outputs.get("sun_vector_B", [0.0, 0.0, 0.0])
        error = angle_deg(found, sun_B) if outputs.get("valid") else 180.0
        wls_error = angle_deg(wls, sun_B)
        return {"sun_B": [float(v) for v in sun_B], "illumination": truth.illumination, "sun_error_deg": error,
                "wls_sun_B": [float(v) for v in wls], "wls_error_deg": wls_error, "excess_error_deg": error - wls_error}


def _unit(vector) -> list[float]:
    v = np.asarray([float(x) for x in vector], dtype=float)
    norm = float(np.linalg.norm(v))
    return list(v / norm) if norm > 0.0 else [0.0, 0.0, 0.0]
