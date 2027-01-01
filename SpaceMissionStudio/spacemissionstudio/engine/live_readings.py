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
"""What the card of the 3D View shows of a run while it goes on (decision
VAL-12): the body rate, the battery, the stored data, the propellant and
the delta-V, for the probe of ``engine.live_view``.

The probe is in C++ and copies numbers by their addresses, so it needs no
subscription and no Python in a step. This module names the numbers when a
run is built. A reading is the sum of its numbers, taken when the view
takes the samples: a spacecraft can have more than one tank and more than
one controller.

=================  ========  ==============================================
Key                Unit      Where the results have the same number from
=================  ========  ==============================================
``omega_x`` ...    rad/s     the message of ``attitude_sigma_BN``
``battery``        W s       Basilisk's battery, ``storageLevel``
``stored_data``    bit       Basilisk's data storage, ``storageLevel``
``propellant``     kg        the tanks of ``run_summary.PROPELLANT_SUFFIXES``
``delta_v``        m/s       ``run_summary.DELTA_V_CONTROLLERS``, and the
                             impulsive burns of the Mission Sequence
=================  ========  ==============================================
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .run_summary import DELTA_V_CONTROLLERS
from .series_names import burning_spacecraft

#: A number of a reading: what has it (a message, a controller of ``cpp/step_modules``, or an array of
#: one number here), the name in it, and the element.
Number = tuple[object, str, int]

_TANKS = ("station_keeping", "geo_station_keeping", "libration_station_keeping", "constant_thrust")


def controllers(handle, names) -> list:
    """The orbit controllers of ``handle`` with ``names`` (``run_summary.DELTA_V_CONTROLLERS``) that it has."""
    found = [getattr(handle, f"{name}_controller") for name in names]
    return [controller for controller in found if controller is not None]


def of(service, handle, attitude: tuple[object | None, bool], spent: np.ndarray) -> dict[str, list[Number]]:
    """The readings of one spacecraft by their keys. ``attitude`` is its ``live_view.attitude_source``,
    ``spent`` the delta-V [m/s] that no controller counts: of the impulsive burns, and of the segments before."""
    found: dict[str, list[Number]] = {}
    message, from_state = attitude
    if message is not None:
        rates = handle.sc_object.scStateOutMsg if from_state else message
        found.update({f"omega_{axis}": [(rates, "omega_BN_B", i)] for i, axis in enumerate("xyz")})
    if handle.battery_module is not None:
        found["battery"] = [(handle.battery_module.batPowerOutMsg, "storageLevel", 0)]
    if handle.data_handling is not None:
        found["stored_data"] = [(handle.data_handling.storage.storageUnitDataOutMsg, "storageLevel", 0)]
    tanks: list[Number] = [(controller, "propellant", 0) for controller in controllers(handle, _TANKS)]
    if handle.fuel_tank_effector is not None:
        tanks.append((handle.fuel_tank_effector.fuelTankOutMsg, "fuelMass", 0))
    if tanks:
        found["propellant"] = tanks
    flying = controllers(handle, DELTA_V_CONTROLLERS)
    if flying or handle.name in burning_spacecraft(service.scenario.mission_sequence):
        found["delta_v"] = [(spent, "", 0), *(
            (controller, "delta_v_m_s" if controller is handle.finite_burn_controller else "cumulativeDeltaV", 0)
            for controller in flying)]
    return found


def address(source, name: str) -> int | None:
    """Where a number is that no message has, or a message without a layout in Python; None for another message."""
    if isinstance(source, np.ndarray):
        return int(source.ctypes.data)
    if hasattr(source, "deltaVAddress"):
        return int(source.propellantAddress() if name == "propellant" else source.deltaVAddress())
    if name == "storageLevel" and type(source).__name__ == "DataStorageStatusMsg":
        from . import step_modules  # it imports Basilisk: only in a run, not when the window starts (FAST-3)

        extension: Any = step_modules.extension()
        return int(extension.storageLevelAddress(source.getPayloadAddress()))
    return None


def spent_m_s(numbers: list[Number]) -> float:
    """The sum [m/s] of the numbers of a ``delta_v`` now, for the next segment of a run."""
    return float(sum(source[0] if isinstance(source, np.ndarray) else getattr(source, name)
                     for source, name, _element in numbers))
