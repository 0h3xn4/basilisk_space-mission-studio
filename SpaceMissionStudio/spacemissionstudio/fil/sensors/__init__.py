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
"""The sensor kits of the sensor bench (slice FIL-32): per sensor
interface, the Basilisk modules, the firmware's configuration and inputs,
and the truth and errors each step records (:mod:`..sensor_bench`).

A kit has ``fault_arrays`` (the inputs that hold the sensor's reading),
``build(sim, task, links)``, ``config(rate_ns)``, ``inputs(time_ns,
truth)`` and ``record(truth, outputs)``. A kit may also have
``prepare(truth, time_ns, first)``, called before the modules run (and
once more before the simulation starts, with ``first`` true). With
``open_loop``, nothing that the firmware does acts on what it reads, and
``record`` needs only the kit as ``inputs`` left it, not a message. The power
bench's kit (slice FIL-33) lives with its plant in
:mod:`..plants.power_bus`, the heater bench's (slice FIL-34) in
:mod:`..plants.thermal_bench` and the data store's (slice FIL-35) in
:mod:`..plants.data_store`.
"""

from __future__ import annotations


def kit(kind: str) -> type:
    """The kit class of the interface ``kind``."""
    if kind == "sun_sensor":
        from .sun import SunKit

        return SunKit
    if kind == "magnetometer":
        from .magnetometer import MagnetometerKit

        return MagnetometerKit
    if kind == "imu":
        from .imu import ImuKit

        return ImuKit
    if kind == "star_tracker":
        from .star_tracker import StarTrackerKit

        return StarTrackerKit
    if kind == "power":
        from ..plants.power_bus import PowerKit

        return PowerKit
    if kind == "heater":
        from ..plants.thermal_bench import HeaterKit

        return HeaterKit
    if kind == "data_handling":
        from ..plants.data_store import DataStoreKit

        return DataStoreKit
    raise ValueError(f"no sensor kit for {kind}")
