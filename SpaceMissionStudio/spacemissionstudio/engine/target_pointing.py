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
"""The recorded pointing error of target pointing (decision VAL-11).

``fsw_mode`` "locationPointing" turns a body axis to a celestial body or to
a ground station. The flight software of Basilisk gives its own error only
for the modes that Space Mission Studio switches between (``comms_pointing``,
``pointing_modes``, ``plan``). For a spacecraft that points at a target all
through a run, this module gives the series
``<sc>.target_pointing.pointing_error_deg``: the angle [deg] between the
**Pointing axis** (``pHat_B``) and the direction to the target.

It is the true error: from the true attitude and position, not from what
the navigation believes. It includes the control's error and the error of
the navigation. The direction is the geometric one, without light time.

During the run only Basilisk's own recorders work (:func:`recorder_message`
says of what); the angle is worked out once, from their samples, after the
run. Nothing in the run reads it, so the run itself does not change.
Basilisk-free.
"""

from __future__ import annotations

import numpy as np

from .attitude import mrp_to_dcm

MODE = "locationPointing"
LEAF = "target_pointing.pointing_error_deg"


def recorder_message(fsw_mode: str, fsw_params: dict, planet_messages: dict, ground_locations: dict):
    """The message with the target's place: of a body (``PositionVector``)
    or of a ground station (``r_LN_N``); None for another mode."""
    if fsw_mode != MODE:
        return None
    body = fsw_params.get("target_body")
    if body:
        return planet_messages[body]
    return ground_locations[fsw_params["target_ground_station"]].currentGroundStateOutMsg


def target_position_n(recorder) -> np.ndarray:
    """(n, 3) [m] what ``recorder`` has of the target: in the run's inertial
    axes, from the central body, as the spacecraft's own position."""
    place = recorder.PositionVector if hasattr(recorder, "PositionVector") else recorder.r_LN_N
    return np.asarray(place, dtype=float).reshape(-1, 3)


def error_deg(sigma_BN, position_n_m, target_n_m, axis_b) -> np.ndarray:
    """(n,) [deg] between the body axis ``axis_b`` and the direction from
    ``position_n_m`` to ``target_n_m`` (n, 3) at the attitudes ``sigma_BN``
    (n, 3). By the arctangent, so that a small angle keeps its digits."""
    way_b = np.einsum("nij,nj->ni", mrp_to_dcm(sigma_BN), np.asarray(target_n_m) - np.asarray(position_n_m))
    axis = np.asarray(axis_b, dtype=float)
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(way_b, axis), axis=1), way_b @ axis))


def series_names(sc) -> list[str]:
    """The series that a run adds for the spacecraft ``sc``."""
    return [f"{sc.name}.{LEAF}"] if sc.fsw_mode == MODE else []
