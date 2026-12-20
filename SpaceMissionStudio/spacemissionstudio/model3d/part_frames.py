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
"""Where a 3D model's parts are: each part's rotation and position in
the body frame, deployed or stowed. Here, not in ``model``, because the
equipment mounts (``equipment``) need it and ``model`` adds the
equipment's masses (audit CQ-04)."""

from __future__ import annotations

import numpy as np

from .geometry import rotation_matrix


CONFIGURATIONS = ("deployed", "stowed")


def poses(model, configuration: str = "deployed") -> dict:
    """``{part name: (position_b_m, rotation_deg)}`` of the parts that are
    elsewhere in ``configuration``: the stowed poses, or nothing for the
    deployed configuration (the parts' own placement)."""
    if configuration not in CONFIGURATIONS:
        raise ValueError(f"configuration {configuration!r} must be one of {CONFIGURATIONS}")
    if configuration == "deployed":
        return {}
    return {pose.part: (pose.position_b_m, pose.rotation_deg) for pose in getattr(model, "stowed", [])}


def placements(model, configuration: str = "deployed") -> dict:
    """``{part name: (R, p)}``: each part's rotation and position in the
    body frame (``x_B = R x_local + p``) in ``configuration``. A part in a
    group (slice S12) is placed in the group's frame, and the group in its
    parent's; a part in no group is placed as it says, exactly as before
    groups."""
    moved = poses(model, configuration)
    result = {}
    for part in model.parts:
        position, rotation_deg = moved.get(part.name, (part.position_b_m, part.rotation_deg))
        rotation, at = rotation_matrix(rotation_deg), np.asarray(position, dtype=float)
        for group in model.group_chain(getattr(part, "group", "")) if getattr(part, "group", "") else ():
            frame = rotation_matrix(group.rotation_deg)
            rotation, at = frame @ rotation, frame @ at + np.asarray(group.position_b_m, dtype=float)
        result[part.name] = (rotation, at)
    return result


def group_frame(model, name: str) -> tuple[np.ndarray, np.ndarray]:
    """``(R, p)`` of group ``name``'s frame in the body frame (identity for "")."""
    rotation, at = np.eye(3), np.zeros(3)
    for group in model.group_chain(name):
        frame = rotation_matrix(group.rotation_deg)
        rotation, at = frame @ rotation, frame @ at + np.asarray(group.position_b_m, dtype=float)
    return rotation, at
