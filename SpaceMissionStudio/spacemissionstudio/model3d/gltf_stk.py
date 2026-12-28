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

"""A spacecraft's 3D model as a glTF 2.0 file for STK (model editor
review slice S15): the parts, its joints as articulations, its mounted
equipment as attach points and its solar arrays as solar panel groups,
in AGI's two glTF vendor extensions (`AGI_articulations`,
`AGI_stk_metadata`, https://help.agi.com/stk/Content/vo/glTFmodel.htm).
Both are listed as used, never as required: any other glTF viewer shows
the model as the plain glTF export does.

The node tree:

- one top node, the spacecraft, turns the body frame's +z up to glTF's
  +y up (as :func:`mesh_files.write_gltf` turns the vertices);
- each joint (``schema.model.ModelJointConfig``) is a node at its hinge
  point whose local +x is the hinge direction, inside the joint that
  carries it (or the spacecraft node). Its articulation has one stage,
  ``xRotate`` (degrees, right hand about the hinge), from ``min_deg`` to
  ``max_deg``, starting at the deployed angle;
- each part is a node with its mesh in the frame of the innermost joint
  that carries it, as placed at joint angle 0, so STK turns it from
  there;
- each mounted item (``equipment.mounted_items``: sensors, actuators,
  the RF antenna and the model's equipment) is an attach point at its
  mount, its local +z along the boresight, inside the node of the part
  it rides on;
- each joint that names a solar array makes a solar panel group of that
  name, with the power budget's panel efficiency as a percentage (left
  out without one), and its parts' nodes join it.
"""

from __future__ import annotations

import copy
from pathlib import Path

import numpy as np

from .mesh_files import GltfNode, write_gltf_tree
from .obj_io import ObjGroup

ARTICULATIONS = "AGI_articulations"
STK_METADATA = "AGI_stk_metadata"
# The top node's turn: the body frame's +z to glTF's +y (x stays, y goes to -z), as a quaternion [x, y, z, w].
Z_UP_TO_Y_UP = [-np.sqrt(0.5), 0.0, 0.0, np.sqrt(0.5)]
STAGE_NAME = "Angle"


def quaternion(rotation: np.ndarray) -> list[float]:
    """The unit quaternion ``[x, y, z, w]`` (glTF's order) of the rotation
    matrix ``rotation``, with ``w >= 0``."""
    m = np.asarray(rotation, dtype=float)
    trace = np.trace(m)
    if trace > 0.0:
        s = 2.0 * np.sqrt(1.0 + trace)
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s]
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = 2.0 * np.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2])
        q = [0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
    elif m[1, 1] > m[2, 2]:
        s = 2.0 * np.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2])
        q = [(m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
    else:
        s = 2.0 * np.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1])
        q = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s]
    q = np.asarray(q) / np.linalg.norm(q)
    return [float(v) for v in (q if q[3] >= 0.0 else -q)]


def frame_along(direction, axis: int) -> np.ndarray:
    """A right-handed rotation whose column ``axis`` (0 x, 1 y, 2 z) is the
    unit ``direction``; the identity for the axis itself."""
    d = np.asarray(direction, dtype=float)
    d = d / np.linalg.norm(d)
    helper = np.eye(3)[(axis + 1) % 3] if abs(d[(axis + 1) % 3]) < 0.9 else np.eye(3)[(axis + 2) % 3]
    first = helper - np.dot(helper, d) * d
    first /= np.linalg.norm(first)
    second = np.cross(d, first)
    columns = [None, None, None]
    columns[axis], columns[(axis + 1) % 3], columns[(axis + 2) % 3] = d, first, second
    frame = np.column_stack(columns)
    if np.allclose(d, np.eye(3)[axis]):
        return np.eye(3)
    return frame


def _unique(name: str, taken: set) -> str:
    candidate, k = name, 2
    while candidate in taken:
        candidate, k = f"{name} {k}", k + 1
    taken.add(candidate)
    return candidate


def _rest_model(model):
    """A copy of ``model`` with every joint at 0: the parts as placed."""
    rest = copy.deepcopy(model)
    for joint in rest.joints:
        joint.angle_deg = 0.0
    return rest


def _joint_tree(model) -> tuple[dict, dict]:
    """``(parent joint of each joint or "", innermost joint of each carried
    part)``: a joint sits in the smallest joint that carries all its parts
    (validation makes carried sets nested or apart)."""
    carried = {joint.name: model.joint_parts(joint) for joint in model.joints}
    parents = {}
    for name, parts in carried.items():
        outer = [other for other, theirs in carried.items() if other != name and parts < theirs]
        parents[name] = min(outer, key=lambda other: len(carried[other])) if outer else ""
    owners = {}
    for name in sorted(carried, key=lambda n: -len(carried[n])):  # outer first: the inner one wins
        for part in carried[name]:
            owners[part] = name
    return parents, owners


def stk_scene(sc, base_dir=None):
    """``(nodes, roots, extensions, extensions_used)`` of spacecraft
    ``sc``'s model for :func:`mesh_files.write_gltf_tree` (see the module's
    description). ``sc`` has ``name``, ``model`` and, when it has them, the
    devices (``sensors``, ``actuators``, ``rf_link``), ``solar_arrays`` and
    ``power``. Raises ValueError when the model has no part to draw."""
    from types import SimpleNamespace

    from .equipment import mounted_items
    from .model import derive

    deployed = {joint.name: float(joint.angle_deg) for joint in sc.model.joints}
    model = _rest_model(sc.model)
    derived = derive(model, base_dir)
    built = [p for p in derived.parts if p.mesh is not None and p.visible and len(p.mesh.triangles)]
    if not built:
        raise ValueError("the model has no part that can be drawn")
    parents, owners = _joint_tree(model)
    frames = {"": (np.eye(3), np.zeros(3))}  # each joint node's frame in the body frame
    for joint in model.joints:
        frames[joint.name] = (frame_along(joint.axis_b, 0), np.asarray(joint.origin_b_m, dtype=float))
    taken: set = set()
    nodes = [GltfNode(_unique(getattr(sc, "name", "") or "spacecraft", taken), rotation=Z_UP_TO_Y_UP)]
    index = {"": 0}
    articulations = []
    pending = list(model.joints)
    while pending:  # parents first
        joint = next(j for j in pending if parents[j.name] in index)
        pending.remove(joint)
        parent_rotation, parent_origin = frames[parents[joint.name]]
        rotation, origin = frames[joint.name]
        node = GltfNode(_unique(joint.name, taken), translation=parent_rotation.T @ (origin - parent_origin),
                        rotation=quaternion(parent_rotation.T @ rotation),
                        extensions={ARTICULATIONS: {"articulationName": joint.name}})
        index[joint.name] = len(nodes)
        nodes[index[parents[joint.name]]].children.append(len(nodes))
        nodes.append(node)
        articulations.append({"name": joint.name, "stages": [
            {"name": STAGE_NAME, "type": "xRotate", "minimumValue": float(joint.min_deg),
             "maximumValue": float(joint.max_deg), "initialValue": deployed[joint.name]}]})
    # An array's drive and hinge both name it: its panels are what the inner one of them carries.
    arrays = {joint.solar_array: joint for joint in sorted(model.joints, key=lambda j: -len(model.joint_parts(j)))
              if joint.solar_array}
    panel_of = {part: name for name, joint in arrays.items() for part in model.joint_parts(joint)}
    part_nodes = {}
    for part in built:
        owner = owners.get(part.name, "")
        rotation, origin = frames[owner]
        local = (part.mesh.vertices - origin) @ rotation  # rows: R^T (v - o)
        mesh = type(part.mesh)(local, part.mesh.triangles)
        node = GltfNode(_unique(part.name, taken), group=ObjGroup(part.name, mesh, part.color))
        if part.name in panel_of:
            node.extensions[STK_METADATA] = {"solarPanelGroupName": panel_of[part.name]}
        part_nodes[part.name] = len(nodes)
        nodes[index[owner]].children.append(len(nodes))
        nodes.append(node)
    holder = SimpleNamespace(model=model, sensors=list(getattr(sc, "sensors", []) or []),
                             actuators=list(getattr(sc, "actuators", []) or []), rf_link=getattr(sc, "rf_link", None))
    for item in mounted_items(holder):
        if item.position_b_m is None:
            continue
        owner = owners.get(item.part, "") if item.part else ""
        rotation, origin = frames[owner]
        boresight = item.boresight_b if item.boresight_b is not None else np.array([0.0, 0.0, 1.0])
        node = GltfNode(_unique(item.name, taken), translation=rotation.T @ (np.asarray(item.position_b_m) - origin),
                        rotation=quaternion(rotation.T @ frame_along(boresight, 2)),
                        extensions={ARTICULATIONS: {"isAttachPoint": True}})
        nodes[index[owner]].children.append(len(nodes))
        nodes.append(node)
    extensions, used = {}, []
    if articulations or any(ARTICULATIONS in n.extensions for n in nodes):
        used.append(ARTICULATIONS)
        if articulations:
            extensions[ARTICULATIONS] = {"articulations": articulations}
    if arrays:
        efficiency = getattr(getattr(sc, "power", None), "panel_efficiency", None)
        groups = []
        for name in arrays:
            group = {"name": name}
            if efficiency is not None:
                group["efficiency"] = round(100.0 * float(efficiency), 6)  # [%]
            groups.append(group)
        extensions[STK_METADATA] = {"solarPanelGroups": groups}
        used.append(STK_METADATA)
    return nodes, [0], extensions, used


def write_stk_gltf(path, sc, base_dir=None) -> Path:
    """Write spacecraft ``sc``'s model as glTF for STK (:func:`stk_scene`):
    a ``.glb``, or a ``.gltf`` with its buffer inside. Returns the path."""
    nodes, roots, extensions, used = stk_scene(sc, base_dir)
    return write_gltf_tree(path, nodes, roots, extensions, used)
