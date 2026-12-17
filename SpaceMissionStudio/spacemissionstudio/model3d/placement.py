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

"""Placement helpers for model parts (model editor review slice S5,
finding ME-06): put a part against another part's face, turn it in 90
degree steps, point one of its axes along a body direction, and make a
mirrored copy across a body plane.

Each helper only computes the part's two placement fields,
``position_b_m`` and ``rotation_deg`` (roll, pitch, yaw, 3-2-1: ``R =
Rz(yaw) Ry(pitch) Rx(roll)``, see :func:`.geometry.rotation_matrix`), as a
user would type them; nothing else is stored. Faces are those of a part's
bounding box in its own frame (``"+x"`` ... ``"-z"``), so a mesh part
places by its box too.

Angles come back rounded to 1e-9 degree and positions to 1e-12 m, so a
turn of exactly 90 degrees is stored as 90, not 89.99999999999999.
"""

from __future__ import annotations

import copy
import math

import numpy as np

from .geometry import rotation_matrix

AXES = ("+x", "-x", "+y", "-y", "+z", "-z")
PLANES = ("x", "y", "z")  # a body plane by the axis it is normal to: "y" is the plane y = 0
ALIGNMENTS = ("centre", "keep")  # in the target face's plane: centred on it, or where the part is now
_ANGLE_DIGITS = 9  # [deg] decimals kept
_POSITION_DIGITS = 12  # [m] decimals kept


def axis_vector(axis: str) -> np.ndarray:
    """``"+x"`` ... ``"-z"`` as a unit vector."""
    if axis not in AXES:
        raise ValueError(f"axis {axis!r} must be one of {AXES}")
    vector = np.zeros(3)
    vector["xyz".index(axis[1])] = 1.0 if axis[0] == "+" else -1.0
    return vector


def _clean_angle(value: float) -> float:
    value = round(float(value), _ANGLE_DIGITS)
    if value <= -180.0:
        value += 360.0
    return 0.0 if value == 0.0 else value  # no -0.0


def euler_from_matrix(rotation: np.ndarray) -> list[float]:
    """``[roll, pitch, yaw]`` [deg] of a rotation matrix, the inverse of
    :func:`.geometry.rotation_matrix`. At pitch +/-90 deg (gimbal lock)
    roll is 0 and yaw takes the whole turn about the vertical."""
    r = np.asarray(rotation, dtype=float)
    sine = max(-1.0, min(1.0, -r[2, 0]))
    pitch = math.asin(sine)
    if abs(sine) > 1.0 - 1.0e-12:
        roll = 0.0
        yaw = math.atan2(-r[0, 1], r[1, 1])
    else:
        roll = math.atan2(r[2, 1], r[2, 2])
        yaw = math.atan2(r[1, 0], r[0, 0])
    return [_clean_angle(math.degrees(a)) for a in (roll, pitch, yaw)]


def _axis_rotation(axis: np.ndarray, angle_deg: float) -> np.ndarray:
    """The rotation by ``angle_deg`` about the unit ``axis`` (Rodrigues)."""
    k = np.asarray(axis, dtype=float)
    k = k / np.linalg.norm(k)
    angle = math.radians(angle_deg)
    cross = np.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
    return np.eye(3) + math.sin(angle) * cross + (1.0 - math.cos(angle)) * cross @ cross


def _snap(rotation: np.ndarray) -> np.ndarray:
    """``rotation`` with entries within 1e-12 of -1, 0 or 1 set to them: a
    product of quarter turns is then exact."""
    snapped = rotation.copy()
    for target in (-1.0, 0.0, 1.0):
        snapped = np.where(np.abs(snapped - target) < 1.0e-12, target, snapped)
    return snapped


def turned(rotation_deg, axis: str, angle_deg: float, frame: str = "body") -> list[float]:
    """The rotation after turning a part by ``angle_deg`` about ``axis``
    (``"x"``, ``"y"`` or ``"z"``) of the body frame, or of the part's own
    frame (``frame="part"``)."""
    if axis not in PLANES:
        raise ValueError(f"axis {axis!r} must be one of {PLANES}")
    current = rotation_matrix(rotation_deg)
    step = _axis_rotation(axis_vector(f"+{axis}"), angle_deg)
    return euler_from_matrix(_snap(step @ current if frame == "body" else current @ step))


def _rotation_onto(source: np.ndarray, target: np.ndarray) -> np.ndarray:
    """The smallest rotation that turns unit ``source`` onto unit ``target``."""
    source = source / np.linalg.norm(source)
    target = target / np.linalg.norm(target)
    cosine = float(np.clip(source @ target, -1.0, 1.0))
    if cosine > 1.0 - 1.0e-12:
        return np.eye(3)
    if cosine < -1.0 + 1.0e-12:  # opposite: a half turn about any perpendicular axis
        helper = np.eye(3)[int(np.argmin(np.abs(source)))]
        return _axis_rotation(np.cross(source, helper), 180.0)
    return _axis_rotation(np.cross(source, target), math.degrees(math.acos(cosine)))


def pointed(rotation_deg, local_axis: str, body_direction: str) -> list[float]:
    """The rotation after the smallest turn that points the part's
    ``local_axis`` (``"+x"`` ... ``"-z"`` of its own frame) along
    ``body_direction`` (``"+x"`` ... ``"-z"``, or any 3-vector)."""
    current = rotation_matrix(rotation_deg)
    target = axis_vector(body_direction) if isinstance(body_direction, str) else np.asarray(body_direction, float)
    now = current @ axis_vector(local_axis)
    return euler_from_matrix(_snap(_rotation_onto(now, target) @ current))


def local_box(mesh, position_b_m, rotation_deg) -> tuple[np.ndarray, np.ndarray]:
    """``(low, high)`` of a placed part's body-frame ``mesh`` in the part's
    own frame (the box its faces ``+x`` ... ``-z`` are on)."""
    vertices = (np.asarray(mesh.vertices, dtype=float) - np.asarray(position_b_m, dtype=float)) \
        @ rotation_matrix(rotation_deg)
    return vertices.min(axis=0), vertices.max(axis=0)


def _face_centre(low: np.ndarray, high: np.ndarray, face: str) -> np.ndarray:
    """The centre of face ``face`` of the box ``low``-``high`` (own frame)."""
    centre = 0.5 * (low + high)
    k = "xyz".index(face[1])
    centre[k] = high[k] if face[0] == "+" else low[k]
    return centre


def placed_against(part_mesh, part_position, part_rotation, own_face: str, target_mesh, target_position,
                   target_rotation, target_face: str, offset_m: float = 0.0,
                   alignment: str = "centre") -> tuple[list[float], list[float]]:
    """``(position_b_m, rotation_deg)`` that put the part's ``own_face``
    flat against the target's ``target_face``, facing it, ``offset_m``
    [m] away along the target face's outward normal (negative: into it).

    The part turns by the smallest rotation that makes its face look the
    opposite way to the target's. ``alignment`` ``"centre"`` puts the
    part's face centre on the target face's centre; ``"keep"`` keeps the
    part where it is in that plane. Both meshes are the parts' body-frame
    meshes as built (``DerivedPart.mesh``)."""
    if own_face not in AXES or target_face not in AXES:
        raise ValueError(f"faces must be among {AXES}")
    if alignment not in ALIGNMENTS:
        raise ValueError(f"alignment {alignment!r} must be one of {ALIGNMENTS}")
    target_r = rotation_matrix(target_rotation)
    t_low, t_high = local_box(target_mesh, target_position, target_rotation)
    normal = target_r @ axis_vector(target_face)
    target_point = np.asarray(target_position, dtype=float) + target_r @ _face_centre(t_low, t_high, target_face)

    own_low, own_high = local_box(part_mesh, part_position, part_rotation)
    current = rotation_matrix(part_rotation)
    rotation = _snap(_rotation_onto(current @ axis_vector(own_face), -normal) @ current)
    own_centre = _face_centre(own_low, own_high, own_face)
    position = target_point + offset_m * normal - rotation @ own_centre
    if alignment == "keep":
        moved = np.asarray(part_position, dtype=float) - position
        position = position + moved - (moved @ normal) * normal
    return ([0.0 if v == 0.0 else v for v in (round(float(p), _POSITION_DIGITS) for p in position)],
            euler_from_matrix(rotation))


_FACE_SWAP = {"y": {"+y": "-y", "-y": "+y"}}


def _mirrored_name(name: str, plane: str) -> str:
    """``name`` with ``+x`` and ``-x`` swapped for a mirror across the plane
    ``x`` = 0 (and so on); unchanged when it names neither."""
    plus, minus = f"+{plane}", f"-{plane}"
    if plus in name or minus in name:
        return name.replace(plus, "\0").replace(minus, plus).replace("\0", minus)
    return name


def mirrored(part, plane: str, taken: list[str]):
    """A copy of model part ``part`` mirrored across the body plane
    ``plane`` = 0 (``"x"``, ``"y"`` or ``"z"``), named after it with
    ``+plane`` and ``-plane`` swapped (or ``"<name> mirror"``), unique
    among ``taken``.

    The placement is ``M R L``, with ``M`` the body reflection and ``L``
    the reflection of the part's own y axis: every shape is symmetric
    about its own x-z plane, so the copy is the exact mirror image. A
    mesh part, which may not be symmetric, also gets its y scale negated,
    which makes ``M R L diag(s_y = -s_y)`` the mirror of ``R diag(s)``
    for any mesh. A box's ``+y`` and ``-y`` face settings swap with its
    faces."""
    if plane not in PLANES:
        raise ValueError(f"plane {plane!r} must be one of {PLANES}")
    k = PLANES.index(plane)
    reflect = np.eye(3)
    reflect[k, k] = -1.0
    flip_y = np.diag([1.0, -1.0, 1.0])
    twin = copy.deepcopy(part)
    twin.rotation_deg = euler_from_matrix(_snap(reflect @ rotation_matrix(part.rotation_deg) @ flip_y))
    position = list(part.position_b_m)
    position[k] = -position[k]
    twin.position_b_m = [0.0 if v == 0.0 else float(v) for v in position]
    if part.shape == "mesh":
        twin.scale = [float(part.scale[0]), -float(part.scale[1]), float(part.scale[2])]
    elif part.shape == "box":
        twin.excluded_faces = [_FACE_SWAP["y"].get(face, face) for face in part.excluded_faces]
    base = _mirrored_name(part.name, plane)
    if base == part.name:
        base = f"{part.name} mirror"
    name, number = base, 2
    while name in taken:
        name, number = f"{base} {number}", number + 1
    twin.name = name
    twin.source_id = ""  # the user's own: a re-import does not match it
    return twin


def mirrored_face(shape: str, face: str) -> str:
    """The face of the mirrored copy (:func:`mirrored`) that a face
    property of ``face`` belongs on."""
    return _FACE_SWAP["y"].get(face, face) if shape == "box" else face
