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


def placements(model, configuration: str = "deployed", joint_angles: dict | None = None) -> dict:
    """``{part name: (R, p)}``: each part's rotation and position in the
    body frame (``x_B = R x_local + p``) in ``configuration``. A part in a
    group (slice S12) is placed in the group's frame, and the group in its
    parent's; a part in no group is placed as it says, exactly as before
    groups. The joints (slice S13, :func:`joint_angles`) then turn the
    parts they carry; ``joint_angles`` (``{joint name: deg}``) replaces
    the angles the configuration gives (the editor's deploy slider)."""
    moved = poses(model, configuration)
    result = {}
    turns: dict = {}  # rotation_deg -> R: most parts share a few rotations
    frames: dict = {}  # group -> [(R, p)] of it and its parents, innermost first
    for part in model.parts:
        position, rotation_deg = moved.get(part.name, (part.position_b_m, part.rotation_deg))
        turn = tuple(rotation_deg)
        if turn not in turns:
            turns[turn] = rotation_matrix(turn)
        rotation, at = turns[turn].copy(), np.asarray(position, dtype=float)
        name = getattr(part, "group", "")
        if name and name not in frames:
            frames[name] = [(rotation_matrix(group.rotation_deg), np.asarray(group.position_b_m, dtype=float))
                            for group in model.group_chain(name)]
        for frame, origin in frames[name] if name else ():
            rotation, at = frame @ rotation, frame @ at + origin
        result[part.name] = (rotation, at)
    _articulate(model, result, configuration, set(moved), joint_angles)
    return result


def has_stowed(model) -> bool:
    """Whether ``model`` has a stowed configuration: a stowed pose of a
    part, or a joint with an angle for launch."""
    return bool(getattr(model, "stowed", [])) or any(joint.stowed_angle_deg is not None
                                                     for joint in getattr(model, "joints", []))


def joint_angles(model, configuration: str = "deployed") -> dict:
    """``{joint name: deg}``: the angle each joint takes in
    ``configuration``: its ``angle_deg`` deployed, its
    ``stowed_angle_deg`` stowed when set (else ``angle_deg``)."""
    if configuration not in CONFIGURATIONS:
        raise ValueError(f"configuration {configuration!r} must be one of {CONFIGURATIONS}")
    angles = {}
    for joint in getattr(model, "joints", []):
        stowed = joint.stowed_angle_deg if configuration == "stowed" else None
        angles[joint.name] = float(joint.angle_deg if stowed is None else stowed)
    return angles


def axis_rotation(axis, angle_deg: float) -> np.ndarray:
    """The rotation by ``angle_deg`` about the direction ``axis`` (right hand)."""
    axis = np.asarray(axis, dtype=float)
    axis = axis / np.linalg.norm(axis)
    angle = np.radians(float(angle_deg))
    cross = np.array([[0.0, -axis[2], axis[1]], [axis[2], 0.0, -axis[0]], [-axis[1], axis[0], 0.0]])
    return np.eye(3) + np.sin(angle) * cross + (1.0 - np.cos(angle)) * (cross @ cross)


def _articulate(model, placed: dict, configuration: str, posed: set, angles: dict | None) -> None:
    """Turn the parts each joint carries in ``placed`` (in place) by its
    angle about its hinge line, inner joints first (the one that carries
    fewer parts: validation makes the carried sets nested or apart). A
    joint at 0 deg changes nothing, so a model whose joints are all at 0
    places its parts bit for bit as without them. A part with a stowed
    pose of its own (``posed``) keeps it when stowed."""
    joints = list(getattr(model, "joints", []))
    if not joints:
        return
    given = joint_angles(model, configuration)
    given.update(angles or {})
    carried = {joint.name: model.joint_parts(joint) for joint in joints}
    for joint in sorted(joints, key=lambda j: len(carried[j.name])):
        angle = float(given.get(joint.name, 0.0))
        if angle == 0.0:
            continue
        turn = axis_rotation(joint.axis_b, angle)
        origin = np.asarray(joint.origin_b_m, dtype=float)
        for name in carried[joint.name]:
            if name not in placed or (configuration == "stowed" and name in posed):
                continue
            rotation, at = placed[name]
            placed[name] = (turn @ rotation, turn @ (at - origin) + origin)


def group_frame(model, name: str) -> tuple[np.ndarray, np.ndarray]:
    """``(R, p)`` of group ``name``'s frame in the body frame (identity for "")."""
    rotation, at = np.eye(3), np.zeros(3)
    for group in model.group_chain(name):
        frame = rotation_matrix(group.rotation_deg)
        rotation, at = frame @ rotation, frame @ at + np.asarray(group.position_b_m, dtype=float)
    return rotation, at
