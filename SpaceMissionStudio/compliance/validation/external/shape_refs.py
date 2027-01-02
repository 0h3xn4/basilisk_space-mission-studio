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
"""References for the 3D model: MuJoCo (Apache-2.0) for the mass, the center of
mass and the inertia of parts put together, and VTK (BSD-3-Clause) through
PyVista (MIT) for what a ray meets.

    python shape_refs.py [--only groups mass rays]"""

from __future__ import annotations

import argparse
import math
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
import reference_file

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "validation"))
import external_cases as cases  # noqa: E402

MADE_WITH = "shape_refs.py"


def mass() -> None:
    """SHP-01: one body of all the parts. MuJoCo's own shapes, and hulls of points for the prism and the cone."""
    import mujoco

    meshes, shapes = [], []
    for name, (shape, hollow, weight, size, place, turn) in cases.PARTS.items():
        geom = {"box": lambda s: f'type="box" size="{s["x"] / 2} {s["y"] / 2} {s["z"] / 2}"',
                "panel": lambda s: f'type="box" size="{s["width"] / 2} {s["length"] / 2} {s["thickness"] / 2}"',
                "sphere": lambda s: f'type="sphere" size="{s["diameter"] / 2}"',
                "cylinder": lambda s: f'type="cylinder" size="{s["diameter"] / 2} {s["height"] / 2}"'}.get(shape)
        if geom is None:
            count, radius = (8, size["width_across_flats"] / 2 / math.cos(math.pi / 8)) if shape == "prism" else \
                (720, size["base_diameter"] / 2)
            half, first = size["height"] / 2, math.pi / 8 if shape == "prism" else 0.0
            ring = [(radius * math.cos(first + 2 * math.pi * k / count), radius * math.sin(first + 2 * math.pi * k / count))
                    for k in range(count)]
            points = [(x, y, -half) for x, y in ring] + ([(x, y, half) for x, y in ring] if shape == "prism" else [(0, 0, half)])
            meshes.append(f'<mesh name="{name}" vertex="{" ".join(f"{x:.9f}" for p in points for x in p)}"/>')
            text = f'type="mesh" mesh="{name}"'
        else:
            text = geom(size)
        shapes.append(f'<geom name="{name}" {text} mass="{weight}" pos="{" ".join(map(str, place))}" '
                      f'euler="{" ".join(map(str, turn))}"{" shellinertia=" + chr(34) + "true" + chr(34) if hollow else ""}/>')
    model = mujoco.MjModel.from_xml_string(
        f'<mujoco><compiler angle="degree" eulerseq="XYZ" balanceinertia="false"/><asset>{"".join(meshes)}</asset>'
        f'<worldbody><body><freejoint/>{"".join(shapes)}</body></worldbody></mujoco>')
    turn = np.zeros(9)
    mujoco.mju_quat2Mat(turn, model.body_iquat[1])
    turn = turn.reshape(3, 3)
    # MuJoCo moves the corners of a mesh to its center of mass, and the place given with them.
    reference_file.write("mujoco_mass", f"MuJoCo {version('mujoco')}", MADE_WITH, cases.PARTS,
                         {"mass_kg": float(model.body_mass[1]), "center_m": model.body_ipos[1],
                          "inertia_kg_m2": turn @ np.diag(model.body_inertia[1]) @ turn.T},
                         "mass, center of mass, and inertia about it in the body's axes")


def groups() -> None:
    """SHP-03: MuJoCo's frames for the groups and for the joint, which turns everything that it carries about its line."""
    import mujoco

    case, meshes = cases.GROUPS, []

    def placed(name: str) -> str:
        """The parts and the groups in a group."""
        text = ""
        for part, (shape, hollow, weight, size, place, turn, sides, group) in case["parts"].items():
            if group != name or part in case["left_out"]:
                continue
            if shape == "prism":  # with a flat side toward x
                radius, half = size["width_across_flats"] / 2 / math.cos(math.pi / sides), size["height"] / 2
                ring = [math.pi * (2 * k + 1) / sides for k in range(sides)]
                points = [(radius * math.cos(a), radius * math.sin(a), z) for z in (-half, half) for a in ring]
                meshes.append(f'<mesh name="{part}" vertex="{" ".join(f"{x:.9f}" for p in points for x in p)}"/>')
                made = f'type="mesh" mesh="{part}"'
            elif shape == "sphere":
                made = f'type="sphere" size="{size["diameter"] / 2}"'
            else:
                made = f'type="box" size="{" ".join(str(x / 2) for x in size.values())}"'
            text += (f'<geom {made} mass="{weight}" pos="{" ".join(map(str, place))}" euler="{" ".join(map(str, turn))}"'
                     f'{" shellinertia=" + chr(34) + "true" + chr(34) if hollow else ""}/>')
        for group, (place, turn, parent) in case["groups"].items():
            if parent == name:
                inside = f'<frame pos="{" ".join(map(str, place))}" euler="{" ".join(map(str, turn))}">{placed(group)}</frame>'
                if group in joint["groups"]:
                    at, line = joint["origin_b_m"], (*joint["axis_b"], joint["angle_deg"])
                    inside = (f'<frame pos="{" ".join(map(str, at))}" axisangle="{" ".join(map(str, line))}">'
                              f'<frame pos="{" ".join(str(-x) for x in at)}">{inside}</frame></frame>')
                text += inside
        return text

    joint = case["joint"]
    model = mujoco.MjModel.from_xml_string(
        f'<mujoco><compiler angle="degree" eulerseq="XYZ" balanceinertia="false"/><worldbody><body><freejoint/>{placed("")}'
        f'</body></worldbody><asset>{"".join(meshes)}</asset></mujoco>')
    turn = np.zeros(9)
    mujoco.mju_quat2Mat(turn, model.body_iquat[1])
    turn = turn.reshape(3, 3)
    reference_file.write("mujoco_groups", f"MuJoCo {version('mujoco')}", MADE_WITH, case,
                         {"mass_kg": float(model.body_mass[1]), "center_m": model.body_ipos[1],
                          "inertia_kg_m2": turn @ np.diag(model.body_inertia[1]) @ turn.T},
                         "mass, center of mass, and inertia about it in the body's axes")


def solid(shape: str, size: dict):
    import pyvista as pv

    if shape in ("box", "panel"):
        edges = [size[k] for k in (("x", "y", "z") if shape == "box" else ("width", "length", "thickness"))]
        return pv.Cube(x_length=edges[0], y_length=edges[1], z_length=edges[2])
    if shape == "sphere":
        return pv.Sphere(radius=size["diameter"] / 2, theta_resolution=360, phi_resolution=360)
    if shape == "cone":
        return pv.Cone(direction=(0, 0, 1), height=size["height"], radius=size["base_diameter"] / 2, resolution=720)
    if shape == "cylinder":
        return pv.Cylinder(direction=(0, 0, 1), height=size["height"], radius=size["diameter"] / 2, resolution=720)
    eight = pv.Cylinder(direction=(0, 0, 1), height=size["height"], resolution=8,
                        radius=size["width_across_flats"] / 2 / math.cos(math.pi / 8))
    return eight


def rays() -> None:
    """SHP-02: the distance to the first part that each ray meets, and its number (-1 none)."""
    from scipy.spatial.transform import Rotation

    case, parts = cases.VIEW, []
    for shape, _, _, size, place, turn in cases.PARTS.values():
        made = solid(shape, size).triangulate()
        points = np.asarray(made.points, float)
        if shape == "prism":  # its flats look along the axes, as the app's do
            at = np.arctan2(points[:, 1], points[:, 0])
            ring = np.hypot(points[:, 0], points[:, 1]) > 1e-9
            shift = math.pi / 8 - at[ring][0] % (math.pi / 4)
            points = Rotation.from_euler("z", shift).apply(points)
        made.points = Rotation.from_euler("ZYX", turn[::-1], degrees=True).apply(points) + place
        parts.append(made)
    start, axis = np.array(case["place_m"]), np.array(case["toward"]) / np.linalg.norm(case["toward"])
    half = math.radians(case["half_angle_deg"])

    def first(direction) -> tuple[float, int]:
        best = (math.inf, -1)
        for number, part in enumerate(parts):
            points, _ = part.ray_trace(start, start + 20.0 * direction)  # in no order
            if len(points):
                best = min(best, (float(np.linalg.norm(points - start, axis=1).min()), number))
        return best

    rng = np.random.default_rng(case["seed"])
    across = np.cross(axis, [1.0, 0.0, 0.0])
    across /= np.linalg.norm(across)
    other = np.cross(axis, across)

    def toward(u: np.ndarray, angle: np.ndarray) -> np.ndarray:
        cosine = 1.0 - u * (1.0 - math.cos(half))
        sine = np.sqrt(1.0 - cosine ** 2)
        return cosine[:, None] * axis + sine[:, None] * (np.cos(angle)[:, None] * across + np.sin(angle)[:, None] * other)

    chosen = toward(rng.random(case["rays"]), 2 * math.pi * rng.random(case["rays"]))
    found = [(*d, *first(d)) for d in chosen]
    found = [(*row[:3], row[3] if row[4] >= 0 else -1.0, row[4]) for row in found]
    u, angle = np.meshgrid((np.arange(60) + 0.5) / 60, 2 * math.pi * (np.arange(120) + 0.5) / 120)
    hidden = [first(d)[1] >= 0 for d in toward(u.ravel(), angle.ravel())]
    seen = {}
    for name, toward_it in {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1),
                            "-z": (0, 0, -1)}.items():
        total = 0.0
        for part in parts:
            corners = np.asarray(part.points)[part.faces.reshape(-1, 4)[:, 1:]]
            across_both = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]) / 2.0
            total += float(np.abs(across_both @ np.array(toward_it, float)).sum()) / 2.0  # of a closed surface
        seen[name] = total
    light = np.array(case["sun"]) / np.linalg.norm(case["sun"])
    size = cases.PARTS["bus"][3]
    grid = (np.arange(120) + 0.5) / 120 - 0.5
    shaded = 0
    for x in grid * size["x"]:
        for y in grid * size["y"]:
            spot = np.array([x, y, size["z"] / 2])
            shaded += any(len(part.ray_trace(spot, spot + 20.0 * light, first_point=True)[0]) for part in parts[1:])
    reference_file.write("vtk_rays", f"VTK {version('vtk')}", MADE_WITH, {"parts": cases.PARTS, "view": case},
                         {"rows": found, "hidden": float(np.mean(hidden)),
                          "area_m2": seen, "shaded": shaded / 120 ** 2},
                         "direction, distance [m] to the first part, its number (-1: none); hidden share of the cone; "
                         "area toward each side; shaded share of the top of the bus")


JOBS = {"groups": groups, "mass": mass, "rays": rays}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--only", nargs="+", choices=sorted(JOBS), default=sorted(JOBS))
    for name in parser.parse_args().only:
        JOBS[name]()


if __name__ == "__main__":
    main()
