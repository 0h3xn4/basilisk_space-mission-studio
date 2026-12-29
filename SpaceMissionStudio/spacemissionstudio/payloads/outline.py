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
"""Where a payload looks in the body frame: its look direction, the flight
direction and the edge of what it sees, as directions. For the drawing on
the ground, the 3D views and :mod:`.over_run`."""

from __future__ import annotations

import numpy as np

from .design import KINDS, half_angles_deg
from .geometry import PayloadError

_EDGE_DEG = 5.0  # [deg] at most between two directions of an outline
_PER_SIDE = 48  # [-] at most
#: [deg] From the look direction to the edge of what is drawn, at least. A line of pixels or a laser spot is only metres
#: wide: the globe would not show it, and a target could fall between two steps along the way.
LEAST_DRAWN_DEG = 0.1


def _unit(vector) -> np.ndarray:
    vector = np.asarray(vector, dtype=float)
    return vector / np.linalg.norm(vector)


def axes(payload, spacecraft) -> np.ndarray:
    """The rows ``along``, ``right`` and ``look`` (3, 3): unit vectors in the
    body frame of ``spacecraft``, right-handed. ``right`` is to the right of
    the flight direction for a payload that looks down."""
    from ..model3d.equipment import mounted_items

    look = payload.boresight_b
    if payload.equipment:
        item = next((item for item in mounted_items(spacecraft) if item.name == payload.equipment), None)
        if item is None or item.boresight_b is None:
            raise PayloadError(f"{payload.equipment!r} has no look direction in the 3D model of {spacecraft.name!r}")
        look = item.boresight_b
    look = _unit(look)
    right = np.cross(look, _unit(payload.along_b))
    if np.linalg.norm(right) < 0.04:  # [-] 2.3 deg
        raise PayloadError("the flight direction of the image points along the look direction: change it")
    right = _unit(right)
    return np.array([np.cross(right, look), right, look])


def rectangle(half_across_deg: float, half_along_deg: float) -> np.ndarray:
    """The edge of a rectangular field of view as unit directions (n, 3) in
    the axes along, right, look: a closed loop with its first direction once,
    anticlockwise about the look direction."""
    x, y = np.tan(np.radians(half_along_deg)), np.tan(np.radians(half_across_deg))
    corners = np.array([[x, -y], [x, y], [-x, y], [-x, -y]])
    points = []
    for start, end, half in zip(corners, np.roll(corners, -1, axis=0),
                                (half_across_deg, half_along_deg, half_across_deg, half_along_deg)):
        count = min(max(int(np.ceil(2.0 * half / _EDGE_DEG)), 1), _PER_SIDE)
        points.append(start + (end - start) * np.linspace(0.0, 1.0, count, endpoint=False)[:, None])
    flat = np.column_stack([np.vstack(points), np.ones(sum(len(part) for part in points))])
    return flat / np.linalg.norm(flat, axis=1)[:, None]


def directions_b(payload, spacecraft) -> np.ndarray:
    """The edge of what ``payload`` sees, as unit directions (n, 3) in the
    body frame of its carrier ``spacecraft`` (:func:`rectangle`)."""
    across, along = half_angles_deg(payload)
    return rectangle(across, along) @ axes(payload, spacecraft)


def drawn_b(payload, spacecraft) -> tuple[np.ndarray, np.ndarray] | None:
    """The edge of what the globe and the map draw of ``payload``, as :func:`directions_b` but at least
    :data:`LEAST_DRAWN_DEG` to each side, and its look direction; None for a kind that is not drawn."""
    form = KINDS[payload.kind].outline
    if not form:
        return None
    along, right, look = axes(payload, spacecraft)
    half = [min(max(angle, LEAST_DRAWN_DEG), 89.0) for angle in half_angles_deg(payload)]  # across, along
    if form == "rectangle":
        return rectangle(*half) @ np.array([along, right, look]), look
    turn = 2.0 * np.pi * np.arange(_PER_SIDE) / _PER_SIDE
    side = np.cos(turn)[:, None] * along + np.sin(turn)[:, None] * right
    return np.cos(np.radians(half[0])) * look + np.sin(np.radians(half[0])) * side, look
