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
"""Groups of parts, placed as one (review slice S12, finding ME-11).

A group (``ModelGroupConfig``) has a frame, placed in its parent group's
frame or the body frame; its parts and subgroups are placed in it (see
:func:`.model.placements`). The functions here change a model's groups
while every part keeps where it is in the body frame, unless they say
otherwise: putting parts in a group, making a group of parts, taking a
group apart, moving a group into another. Positions and angles are
rounded as the editor writes them (10 significant digits, angles to
1e-9 deg), so a part moved into a group and out again is where it was to
that precision.

:func:`mirror_copy` copies a whole group mirrored across a body plane:
the copy's frame is ``M F L`` (``M`` the body reflection, ``F`` the
group's frame, ``L`` the reflection of the group's own y axis), and every
part and subgroup inside is mirrored about its frame's own x-z plane, as
:func:`.placement.mirrored` mirrors one part. The copy is the exact
mirror image, with proper rotations only.
"""

from __future__ import annotations

import copy

import numpy as np

from .geometry import rotation_matrix
from .model import group_frame
from .placement import PLANES, _mirrored_name, _snap, euler_from_matrix, mirrored, mirrored_face

_FLIP_Y = np.diag([1.0, -1.0, 1.0])


def _clean(value: float) -> float:
    return 0.0 if abs(value) < 1.0e-12 else float(f"{value:.10g}")


def _pose(rotation: np.ndarray, position: np.ndarray) -> tuple[list, list]:
    return [_clean(v) for v in position], euler_from_matrix(_snap(rotation))


def _reframed(position, rotation_deg, old: tuple, new: tuple) -> tuple[list, list]:
    """A pose given in frame ``old`` (``(R, p)`` in the body frame) as given in frame ``new``."""
    (r_old, p_old), (r_new, p_new) = old, new
    rotation = r_old @ rotation_matrix(rotation_deg)
    position = r_old @ np.asarray(position, dtype=float) + p_old
    return _pose(r_new.T @ rotation, r_new.T @ (position - p_new))


def unique(base: str, taken) -> str:
    name, number = base, 2
    while name in taken:
        name, number = f"{base} {number}", number + 1
    return name


def members(model, name: str) -> list:
    """The parts in group ``name`` or in any group inside it, in model order."""
    inside = {name} | {group.name for group in model.groups if name in [g.name for g in model.group_chain(group.name)]}
    return [part for part in model.parts if part.group in inside]


def subgroups(model, name: str) -> list:
    """The groups inside group ``name`` (at any depth), in model order."""
    return [group for group in model.groups
            if group.name != name and name in [g.name for g in model.group_chain(group.name)]]


def move_into(model, part_names, group: str) -> list[str]:
    """Put the parts ``part_names`` in ``group`` ("" for none), each where
    it is in the body frame (its stowed pose too); returns their names."""
    target = group_frame(model, group)
    moved = []
    for part in model.parts:
        if part.name not in part_names or part.group == group:
            continue
        old = group_frame(model, part.group)
        part.position_b_m, part.rotation_deg = _reframed(part.position_b_m, part.rotation_deg, old, target)
        for pose in model.stowed:
            if pose.part == part.name:
                pose.position_b_m, pose.rotation_deg = _reframed(pose.position_b_m, pose.rotation_deg, old, target)
        part.group = group
        moved.append(part.name)
    return moved


def new_group(model, part_names, name: str = "group", parent: str = ""):
    """A new group in ``parent``, at the middle of the parts' positions
    (body frame) and turned as ``parent``, holding the parts
    ``part_names``, which stay where they are. Returns the group."""
    from ..schema.scenario import ModelGroupConfig

    placed = [np.asarray(group_frame(model, part.group)[0] @ np.asarray(part.position_b_m, dtype=float)
                         + group_frame(model, part.group)[1]) for part in model.parts if part.name in part_names]
    middle = np.mean(placed, axis=0) if placed else np.zeros(3)
    r_parent, p_parent = group_frame(model, parent)
    group = ModelGroupConfig(name=unique(name, {g.name for g in model.groups}),
                             position_b_m=[_clean(v) for v in r_parent.T @ (middle - p_parent)],
                             rotation_deg=[0.0, 0.0, 0.0], parent=parent)
    model.groups.append(group)
    move_into(model, part_names, group.name)
    return group


def set_parent(model, name: str, parent: str) -> None:
    """Put group ``name`` in group ``parent`` ("" for none), where it is in
    the body frame. Raises ValueError when ``parent`` is inside it."""
    group = next(g for g in model.groups if g.name == name)
    if parent == name or parent in [g.name for g in subgroups(model, name)]:
        raise ValueError(f"group {name!r} cannot go inside itself")
    old = group_frame(model, group.parent)
    group.position_b_m, group.rotation_deg = _reframed(group.position_b_m, group.rotation_deg, old,
                                                       group_frame(model, parent))
    group.parent = parent


def ungroup(model, name: str) -> None:
    """Take group ``name`` apart: its parts and subgroups go to its parent,
    where they are in the body frame."""
    group = next(g for g in model.groups if g.name == name)
    children = [g for g in model.groups if g.parent == name]
    for child in children:
        set_parent(model, child.name, group.parent)
    members_ = [p.name for p in model.parts if p.group == name]
    move_into(model, members_, group.parent)
    model.groups.remove(group)
    for joint in getattr(model, "joints", []):  # a joint that carried the group carries its parts (slice S13)
        if name in joint.groups:
            joint.groups.remove(name)
            joint.groups += [child.name for child in children if child.name not in joint.groups]
            joint.parts += [part for part in members_ if part not in joint.parts]


def rename(model, old: str, new: str) -> None:
    """Rename group ``old``; its parts and subgroups follow."""
    for group in model.groups:
        if group.name == old:
            group.name = new
        if group.parent == old:
            group.parent = new
    for part in model.parts:
        if part.group == old:
            part.group = new
    for joint in getattr(model, "joints", []):  # a joint that carries the group follows (slice S13)
        joint.groups = [new if name == old else name for name in joint.groups]


def _mirrored_local(item) -> None:
    """``item`` (a group or a part's pose fields) mirrored about its frame's x-z plane, in place."""
    item.position_b_m = [_clean(v) for v in _FLIP_Y @ np.asarray(item.position_b_m, dtype=float)]
    item.rotation_deg = euler_from_matrix(_snap(_FLIP_Y @ rotation_matrix(item.rotation_deg) @ _FLIP_Y))


def mirror_copy(model, name: str, plane: str) -> tuple:
    """Add a copy of group ``name`` with everything in it, mirrored across
    the body plane ``plane`` = 0 (module docstring), in the same parent.
    Names swap ``+plane`` and ``-plane`` (else get " mirror"); face
    properties come along. Returns ``(group, parts)`` of the copy."""
    if plane not in PLANES:
        raise ValueError(f"plane {plane!r} must be one of {PLANES}")
    source = next(g for g in model.groups if g.name == name)
    reflect = np.eye(3)
    reflect[PLANES.index(plane), PLANES.index(plane)] = -1.0
    group_names = {g.name for g in model.groups}
    renamed = {}
    for group in [source, *subgroups(model, name)]:
        base = _mirrored_name(group.name, plane)
        renamed[group.name] = unique(base if base != group.name else f"{group.name} mirror", group_names)
        group_names.add(renamed[group.name])
    frame_r, frame_p = group_frame(model, name)
    r_parent, p_parent = group_frame(model, source.parent)
    copies = []
    for group in [source, *subgroups(model, name)]:
        twin = copy.deepcopy(group)
        twin.name = renamed[group.name]
        if group is source:
            twin.position_b_m, twin.rotation_deg = _pose(r_parent.T @ reflect @ frame_r @ _FLIP_Y,
                                                         r_parent.T @ (reflect @ frame_p - p_parent))
        else:
            twin.parent = renamed[group.parent]
            _mirrored_local(twin)
        copies.append(twin)
    model.groups.extend(copies)
    taken = [p.name for p in model.parts]
    parts = []
    for part in members(model, name):
        twin = mirrored(part, "y", taken)  # about its group's x-z plane: the exact image there
        base = _mirrored_name(part.name, plane)
        twin.name = unique(base if base != part.name else f"{part.name} mirror", taken)
        twin.group = renamed[part.group]
        taken.append(twin.name)
        parts.append(twin)
        for face in [f for f in model.face_properties if f.part == part.name]:
            copied = copy.deepcopy(face)
            copied.part, copied.face = twin.name, mirrored_face(part.shape, face.face)
            model.face_properties.append(copied)
    model.parts.extend(parts)
    return copies[0], parts


def body_pose(model, part) -> tuple[list, list]:
    """A part's deployed position and rotation in the body frame, as the
    editor's placement helpers read them: its own for a part in no group."""
    if not part.group:
        return list(part.position_b_m), list(part.rotation_deg)
    rotation, position = group_frame(model, part.group)
    return _pose(rotation @ rotation_matrix(part.rotation_deg),
                 rotation @ np.asarray(part.position_b_m, dtype=float) + position)


def local_pose(model, part, position, rotation_deg) -> tuple[list, list]:
    """A body-frame pose as the part's own (in its group's frame)."""
    if not part.group:
        return list(position), list(rotation_deg)
    return _reframed(position, rotation_deg, (np.eye(3), np.zeros(3)), group_frame(model, part.group))
