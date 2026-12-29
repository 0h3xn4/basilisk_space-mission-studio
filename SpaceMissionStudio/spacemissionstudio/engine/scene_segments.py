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
"""The arms and booms of a spacecraft in Results › 3D View (decision
MB-37): which triangles each segment carries, and where its joints put
them in each frame.

A joint of the 3D model with a segment's name says which parts the
segment carries. The model shows them with every joint of the chain at
zero, the pose in which the segments are given (``schema.arms``). A part
that the joints of several segments carry, as the hand that the shoulder
and the elbow carry, moves with the outermost one. A segment without such
a joint is drawn as the uniform box that has its mass and its inertia
(:func:`box`), so an arm is seen before anyone has drawn it; a segment
without mass has nothing to draw.

The angles and extensions are the run's own (``<spacecraft>.hinged.
<segment>.angle`` and ``<spacecraft>.sliding.<segment>.extension``), and
``engine.arms.poses`` says where they put a segment; :func:`placed` does
the same for all frames at once. Geometry for display: it changes no
result.
"""

from __future__ import annotations

import math

import numpy as np

from ..schema.arms import all_segments
from . import arms

#: The colour of a segment drawn as its box, the grey of bare metal.
BOX_COLOR = "rgb(150,156,166)"
#: [m] the thinnest side of such a box: a rod, or a mass in one point, is still seen.
THINNEST_M = 0.02
#: The recorded series of each kind of joint: its last part, and what turns it into the joint's own unit.
POSITION = {"hinged": ("angle", math.degrees(1.0)), "sliding": ("extension", 1.0)}  # [rad] to [deg]; [m]


def box(segment) -> tuple[np.ndarray, np.ndarray]:
    """The corners (8, 3) [m] in the body frame, every joint at zero, and
    the triangles of the uniform box with the mass and the inertia of
    ``segment``: its sides lie along the principal axes, and a side
    squared is ``6 (I2 + I3 - I1) / m``."""
    inertia = np.asarray(segment.inertia_kg_m2, dtype=float).reshape(3, 3)
    # Two equal moments leave the axes open: a last-digit slope along x, y and z picks those of the body.
    slope = 1.0e-9 * np.trace(inertia) * np.diag([1.0, 2.0, 3.0])
    moments, axes = np.linalg.eigh((inertia + inertia.T) / 2.0 + slope)
    squared = 6.0 * (moments.sum() - 2.0 * moments) / segment.mass_kg  # [m^2]
    half = np.maximum(np.sqrt(np.maximum(squared, 0.0)), THINNEST_M) / 2.0  # [m]
    if np.linalg.det(axes) < 0.0:
        axes[:, 0] = -axes[:, 0]  # right-handed, so the triangles still face outward
    signs = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
    corners = (signs * half) @ axes.T + np.asarray(segment.center_of_mass_b_m, dtype=float)
    return corners, BOX_TRIANGLES.copy()


#: The triangles of a box whose corners run through x, then y, then z, seen from outside.
BOX_TRIANGLES = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1],
                          [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])


def _carried(model, chain: list, index: dict[str, int], taken: set[int]) -> list[set[int]]:
    """The parts (their places in ``index``) that each segment of ``chain``
    moves: those of the model's joint with its name, without those of the
    segments further out and without ``taken``."""
    joints = {joint.name: joint for joint in getattr(model, "joints", None) or []}
    found: list[set[int]] = []
    outer = set(taken)
    for segment in reversed(chain):
        joint = joints.get(segment.name)
        parts = set() if joint is None else {index[name] for name in model.joint_parts(joint) if name in index}
        found.append(parts - outer)
        outer |= parts
    return found[::-1]


def segments_of(sc, part_names: list[str], taken: set[int]) -> tuple[list[dict], list[tuple], list[str]]:
    """What :attr:`scene3d.Craft.segments` holds for ``sc``, the boxes to
    add to its mesh (each a name, corners and triangles, in the order of
    the part numbers they get after ``part_names``), and notes. Each
    segment: ``segment`` (its name), ``parts`` (part numbers), ``chain``
    (the configs of its chain), ``place`` (its place in it), ``kind``,
    ``start`` ((1, 12): its turn, row by row, and its shift [km] at the
    start of the run) and ``poses`` ((n, 12): the same per frame; None
    until :func:`record` or :func:`extend` has it). ``taken``: the parts
    that solar array drives turn."""
    index = {name: k for k, name in enumerate(part_names)}
    model = getattr(sc, "model", None)
    found: list[dict] = []
    boxes: list[tuple] = []
    boxed: list[str] = []
    for field_name, kind in arms.KINDS:
        for chain in arms.chains_of(sc, field_name):
            carried = _carried(model, chain, index, taken) if model is not None else [set() for _ in chain]
            for place, (segment, parts) in enumerate(zip(chain, carried)):
                if not parts and segment.mass_kg > 0.0:
                    parts = {len(part_names) + len(boxes)}
                    boxes.append((segment.name, *box(segment)))
                    boxed.append(segment.name)
                if parts:
                    found.append({"segment": segment.name, "parts": sorted(parts), "chain": chain, "place": place,
                                  "kind": kind, "start": placed(chain, np.array([[s.start for s in chain]]))[place],
                                  "poses": None})
    notes = [] if not boxed else [
        f"{sc.name}: no joint of the 3D model with parts has the name of {_listed(boxed)}: drawn as "
        f"{'a box' if len(boxed) == 1 else 'boxes'} with the segment's mass and inertia"]
    bent = [joint.name for joint in getattr(model, "joints", None) or []
            if joint.angle_deg and joint.name in {segment.name for segment in all_segments(sc)}]
    if bent:
        notes.append(f"{sc.name}: the 3D model has {_listed(bent)} at an angle other than 0, so the segment is drawn "
                     "turned by that much too far")
    return found, boxes, notes


def _listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _turns(axis: np.ndarray, angles_rad: np.ndarray) -> np.ndarray:
    """:func:`arms.rotation` for each of ``angles_rad``: (n, 3, 3)."""
    cross = np.array([[0.0, -axis[2], axis[1]], [axis[2], 0.0, -axis[0]], [-axis[1], axis[0], 0.0]])
    return (np.eye(3) + np.sin(angles_rad)[:, None, None] * cross
            + (1.0 - np.cos(angles_rad))[:, None, None] * (cross @ cross))


def placed(chain: list, positions: np.ndarray) -> list[np.ndarray]:
    """:func:`arms.poses` for ``positions`` (n, joints) [deg] or [m]: for
    each segment of ``chain`` its turn, row by row, and its shift [km]
    (n, 12)."""
    count = len(positions)
    turn, shift = np.broadcast_to(np.eye(3), (count, 3, 3)), np.zeros((count, 3))
    found = []
    for segment, position in zip(chain, positions.T):
        axis = np.asarray(segment.joint_axis_b, dtype=float)
        axis = axis / np.linalg.norm(axis)
        if arms.is_hinged(segment):
            at = np.asarray(segment.joint_position_b_m, dtype=float)
            own = _turns(axis, np.radians(position))
            shift = shift + np.einsum("nij,nj->ni", turn, at - own @ at)
            turn = turn @ own
        else:
            shift = shift + np.einsum("nij,nj->ni", turn, position[:, None] * axis)
        found.append(np.column_stack([turn.reshape(count, 9), shift / 1000.0]))
    return found


def record(craft, result, times_s: np.ndarray) -> list[str]:
    """The segments of ``craft`` where the run's recorded joints put them
    at ``times_s``; a chain with a joint that was not recorded keeps the
    start of the run, said in a note."""
    notes: list[str] = []
    chains: dict[str, list[np.ndarray] | None] = {}
    for moved in craft.segments:
        key = moved["chain"][0].name
        if key not in chains:
            chains[key] = _recorded(craft.name, moved, result, times_s)
            if chains[key] is None:
                notes.append(f"{craft.name}: the joints of {_listed([s.name for s in moved['chain']])} were not "
                             "recorded: drawn at their start")
        flown = chains[key]
        if flown is not None:
            moved["poses"] = flown[moved["place"]]
    return notes


def _recorded(name: str, moved: dict, result, times_s: np.ndarray) -> list[np.ndarray] | None:
    leaf, unit = POSITION[moved["kind"]]
    columns = []
    for segment in moved["chain"]:
        series = result.series.get(f"{name}.{moved['kind']}.{segment.name}.{leaf}")
        if series is None or not len(series.time_s):
            return None
        own = np.asarray(series.data, dtype=float).reshape(len(series.time_s), -1)[:, 0]  # without its command
        columns.append(unit * np.interp(times_s, np.asarray(series.time_s, dtype=float), own))
    return placed(moved["chain"], np.column_stack(columns))


def poses_of(segment: dict) -> np.ndarray:
    """Where ``segment`` (of :func:`segments_of`) is per frame, or the one
    row of the start of the run."""
    return segment["start"] if segment["poses"] is None else segment["poses"]


def extend(craft, joints: dict[tuple[str, str], np.ndarray]) -> list[dict]:
    """The segments of ``craft`` with the frames of a live run added, as
    new ones: the scene before keeps its own. ``joints``: per spacecraft
    and segment, its angle [rad] or extension [m] in each new frame."""
    out = []
    for moved in craft.segments:
        keys = [(craft.name, segment.name) for segment in moved["chain"]]
        if any(key not in joints for key in keys):
            out.append(moved)
            continue
        positions = POSITION[moved["kind"]][1] * np.column_stack([joints[key] for key in keys])
        poses = placed(moved["chain"], positions)[moved["place"]]
        before = np.zeros((0, 12)) if moved["poses"] is None else moved["poses"]
        out.append({**moved, "poses": np.vstack([before, poses])})
    return out
