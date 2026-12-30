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
"""Ground-station access from the geodetic elevation (audit 2026-12 SIM-08).

Basilisk's ``groundLocation`` tests its ``minimumElevation`` against the
elevation above the site's geocentric horizon, while the recorded
``<station>.access_to_<spacecraft>.elevation`` series is above the geodetic
(WGS-84 normal) horizon (``engine.geodesy.geodetic_elevation_azimuth``).
The two differ by up to the difference of the site's two latitudes, about
0.19 deg, so a sample could show 10.03 deg on the plot without access.

:class:`GeodeticAccess` sits after one station's ``groundLocation`` and
re-publishes each of its access messages with ``hasAccess`` set from the
geodetic elevation of ``r_BL_L``: 1 when it is at least the station's
``min_elevation_deg``. Every other field is Basilisk's, so the slant range,
the geocentric ``elevation`` and ``r_BL_L`` that the link budget reads are
unchanged. ``engine.service`` sets that ``groundLocation``'s own
``minimumElevation`` to -90 deg, so Basilisk refuses no sample this test
would accept, and points every reader of access (the recorders, the
Mission Sequence's pass events, comms pointing, the downlink gate) at
these messages. The module runs at the task's default priority, after the
``groundLocation`` (added first) and before its readers (added after).
"""

from __future__ import annotations

from typing import Any

import math

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel

from . import geodesy, step_modules


class _PythonAccess(sysModel.SysModel):
    """``GeodeticAccess`` of ``cpp/step_modules``, for an install without it."""

    def __init__(self):
        super().__init__()
        self.minimumElevation = 0.0  # [rad] above the geodetic horizon
        self._latitudes = (0.0, 0.0)  # [rad]
        self.accessInMsgs = []
        self.accessOutMsgs = []

    def setCount(self, count):
        self.accessInMsgs = [messaging.AccessMsgReader() for _ in range(count)]
        self.accessOutMsgs = [messaging.AccessMsg() for _ in range(count)]

    def setLatitudes(self, geocentric, geodetic):
        self._latitudes = (geocentric, geodetic)

    def UpdateState(self, CurrentSimNanos):
        for reader, out in zip(self.accessInMsgs, self.accessOutMsgs):
            access = reader()
            elevation, _azimuth = geodesy.geodetic_elevation_azimuth(np.asarray(access.r_BL_L, dtype=float),
                                                                     *self._latitudes)
            seen = math.isfinite(float(elevation[0])) and float(elevation[0]) >= self.minimumElevation
            access.hasAccess = 1 if (seen and access.slantRange > 0.0) else 0
            out.write(access, CurrentSimNanos, self.moduleID)


_GeodeticAccess: Any = step_modules.base("GeodeticAccess", _PythonAccess)


class GeodeticAccess(_GeodeticAccess):
    """One station's access to every spacecraft, from the geodetic elevation."""

    latitudes = (0.0, 0.0)  # [rad] the station's geocentric and geodetic one

    def __init__(self, count: int, minimum_elevation_rad: float, geocentric_latitude_rad: float,
                 geodetic_latitude_rad: float):
        super().__init__()
        self.minimumElevation = float(minimum_elevation_rad)  # [rad] above the geodetic horizon
        self.latitudes = (float(geocentric_latitude_rad), float(geodetic_latitude_rad))
        self.setLatitudes(*self.latitudes)
        self.setCount(count)


def build(scSim, task_name: str, ground_location, count: int, minimum_elevation_deg: float,
          latitudes: tuple[float, float], tag: str) -> GeodeticAccess:
    """A :class:`GeodeticAccess` reading the first ``count`` access messages
    of ``ground_location`` (one per spacecraft, in order), added to
    ``task_name`` after it."""
    module = GeodeticAccess(count, math.radians(minimum_elevation_deg), *latitudes)
    module.ModelTag = tag
    for index in range(count):
        module.accessInMsgs[index].subscribeTo(ground_location.accessOutMsgs[index])
    scSim.AddModelToTask(task_name, module)
    return module
