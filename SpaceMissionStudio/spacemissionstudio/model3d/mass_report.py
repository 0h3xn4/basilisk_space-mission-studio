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

"""A mass properties report of a model (model editor review slice S7,
findings ME-09 and ME-13): one row per part and per equipment item with a
mass, the inertia about a chosen point, each part's volume and area, and
export files that :mod:`.mass_import` reads back.

- :func:`report`: the rows and the total, from a
  :class:`~.model.DerivedModel` (so the total is exactly the computed mass
  properties the model applies).
- :func:`write_json` and :func:`write_csv`: the total about the centre of
  mass in :mod:`.mass_import`'s formats (an import of the file gives the
  same values back); the JSON also lists the rows.
- :func:`write_parts_csv`: the rows as a table, for a spreadsheet.
- :func:`material_density`, :func:`mass_from_density` and
  :func:`spread_by_volume`: masses for parts that have none yet.
- :func:`zero_mass_parts`: counted parts with 0 kg (ME-09: before, the
  only warning came when no part at all had a mass).

Volumes and areas of the shapes are the exact closed forms (a cylinder's
is pi r^2 h, not its drawn polygon's); a mesh part's are its triangles',
and its volume is None when it is not closed.
"""

from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import mass_properties as mp
from .geometry import triangle_areas_and_normals

REFERENCE_POINTS = ("center_of_mass", "origin", "custom")


@dataclass(frozen=True)
class Row:
    """One line of the report: a part or an equipment item (``kind``
    ``"part"`` or ``"equipment"``). ``props`` is in the body frame, about
    its own centre of mass; None for a part whose mass does not count.
    ``volume_m3`` and ``area_m2`` are None where they do not apply."""

    name: str
    kind: str
    mass_kg: float
    counts: bool
    props: mp.MassProperties | None
    volume_m3: float | None
    area_m2: float | None
    material: str = ""

    def share(self, total_kg: float) -> float:
        """Its share of ``total_kg`` [-] (0 when it does not count)."""
        return self.props.mass_kg / total_kg if self.props is not None and total_kg > 0.0 else 0.0


@dataclass(frozen=True)
class Report:
    rows: list[Row]
    total: mp.MassProperties  # the computed mass properties (the parts and equipment that count)

    def inertia_about(self, reference: str = "center_of_mass", point_m=(0.0, 0.0, 0.0)) -> np.ndarray:
        """The total's inertia [kg m^2] about its centre of mass, body point B
        (``"origin"``) or ``point_m`` (``"custom"``); body axes, tensor form."""
        if reference not in REFERENCE_POINTS:
            raise ValueError(f"reference {reference!r} must be one of {REFERENCE_POINTS}")
        if reference == "center_of_mass":
            return self.total.inertia_kg_m2.copy()
        return self.total.inertia_about([0.0, 0.0, 0.0] if reference == "origin" else point_m)

    @property
    def volume_m3(self) -> float | None:
        """The parts' volumes added up (None when a counted part has none)."""
        volumes = [row.volume_m3 for row in self.rows if row.kind == "part" and row.counts]
        return None if any(v is None for v in volumes) else float(sum(volumes))

    @property
    def area_m2(self) -> float:
        return float(sum(row.area_m2 or 0.0 for row in self.rows if row.kind == "part"))


def shape_volume_area(shape: str, dims: dict, sides: int = 8) -> tuple[float, float]:
    """The exact volume [m^3] and surface area [m^2] of a shape (the local
    frame's dimensions, as in ``ModelPartConfig.dimensions_m``)."""
    d = {k: float(v) for k, v in dims.items()}
    if shape in ("box", "panel"):
        x, y, z = (d["x"], d["y"], d["z"]) if shape == "box" else (d["width"], d["length"], d["thickness"])
        return x * y * z, 2.0 * (x * y + y * z + z * x)
    if shape == "prism":
        apothem, h = 0.5 * d["width_across_flats"], d["height"]
        edge = 2.0 * apothem * math.tan(math.pi / sides)
        cap = 0.5 * sides * edge * apothem
        return cap * h, 2.0 * cap + sides * edge * h
    if shape == "cylinder":
        r, h = 0.5 * d["diameter"], d["height"]
        return math.pi * r * r * h, 2.0 * math.pi * r * r + 2.0 * math.pi * r * h
    if shape == "cone":
        r, h = 0.5 * d["base_diameter"], d["height"]
        return math.pi * r * r * h / 3.0, math.pi * r * r + math.pi * r * math.hypot(r, h)
    if shape == "sphere":
        r = 0.5 * d["diameter"]
        return 4.0 / 3.0 * math.pi * r ** 3, 4.0 * math.pi * r * r
    raise ValueError(f"unknown shape {shape!r}")


def mesh_volume_area(mesh) -> tuple[float | None, float]:
    """A mesh's enclosed volume [m^3] (None when it is not closed) and its
    surface area [m^2]."""
    area = float(triangle_areas_and_normals(mesh)[0].sum())
    if not mesh.is_closed():
        return None, area
    a, b, c = mesh.corners()
    return abs(float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)), area


def part_volume_area(part, derived_part) -> tuple[float | None, float | None]:
    """``(volume, area)`` of a model part, from its shape or its built mesh;
    ``(None, None)`` when it could not be built."""
    if part.shape != "mesh":
        return shape_volume_area(part.shape, part.dimensions_m, part.sides)
    if derived_part is None or derived_part.mesh is None:
        return None, None
    return mesh_volume_area(derived_part.mesh)


def report(model, derived, configuration: str = "deployed") -> Report:
    """The report of ``model`` as ``derived`` (:func:`~.model.derive` with
    the same ``configuration``) built it."""
    from .equipment import named_point_masses

    built = {p.name: p for p in derived.parts}
    rows = []
    for part in model.parts:
        derived_part = built.get(part.name)
        volume, area = part_volume_area(part, derived_part)
        props = derived_part.mass_properties if derived_part is not None else None
        rows.append(Row(part.name, "part", float(part.mass_kg), props is not None, props, volume, area,
                        part.material))
    for name, props in named_point_masses(model, configuration):
        rows.append(Row(name, "equipment", props.mass_kg, True, props, None, None))
    return Report(rows, derived.computed)


def zero_mass_parts(model) -> list[str]:
    """Names of the parts that count toward the mass but have 0 kg."""
    return [part.name for part in model.parts if part.counts_toward_mass and part.mass_kg <= 0.0]


def material_density(model, name: str) -> float | None:
    """The density [kg/m^3] of material ``name``: the model's own material
    first, then the library's; None when neither gives one."""
    from ..config import materials as library

    own = next((m for m in getattr(model, "materials", []) if m.name == name), None)
    if own is not None:
        return float(own.density_kg_m3) if own.density_kg_m3 is not None else None
    material = library.MATERIALS.get(name)
    if material is None or material.density_kg_m3 is None:
        return None
    return float(material.density_kg_m3.value)


def mass_from_density(model, part, derived_part) -> tuple[float | None, str]:
    """``(mass [kg], '')`` of a solid part from its material's density and
    its volume, or ``(None, why not)``."""
    if part.distribution != "solid":
        return None, ("its mass is spread over the surface (shell): a density gives no mass without a wall "
                      "thickness. Choose Solid, or type the mass")
    if not part.material:
        return None, "it has no material: choose one in Material and mass budget"
    density = material_density(model, part.material)
    if density is None:
        return None, f"the material {part.material} has no density"
    volume, _ = part_volume_area(part, derived_part)
    if volume is None:
        return None, "its mesh is not closed, so it has no volume"
    return density * volume, ""


def spread_by_volume(model, derived, total_kg: float, names) -> dict[str, float]:
    """``{part: mass}`` sharing ``total_kg`` [kg] over the parts ``names``
    in proportion to their volumes. Raises ValueError when one has no
    volume or they have none in all."""
    built = {p.name: p for p in derived.parts}
    volumes = {}
    for part in model.parts:
        if part.name in names:
            volume, _ = part_volume_area(part, built.get(part.name))
            if volume is None:
                raise ValueError(f"part {part.name!r} has no volume (its mesh is not closed, or it cannot be built)")
            volumes[part.name] = volume
    whole = sum(volumes.values())
    if whole <= 0.0:
        raise ValueError("the parts have no volume")
    return {name: total_kg * volume / whole for name, volume in volumes.items()}


# Below this a position is summation noise (as model.tidy): written as 0.
_POSITION_NOISE_M = 1.0e-9  # [m]


def _clean(value: float) -> float:
    return float(f"{value:.10g}") if value != 0.0 else 0.0


def _position(value: float) -> float:
    return 0.0 if abs(value) < _POSITION_NOISE_M else _clean(value)


def _total_values(rep: Report) -> tuple[float, list[float], list[list[float]]]:
    from .model import tidy

    total = tidy(rep.total)
    return (total.mass_kg, [float(v) for v in total.center_of_mass_m],
            [[float(v) for v in row] for row in total.inertia_kg_m2])


def to_json(rep: Report, spacecraft: str = "", reference: str = "center_of_mass", point_m=(0.0, 0.0, 0.0)) -> dict:
    """The report as :func:`write_json` writes it."""
    if rep.total.mass_kg <= 0.0:
        raise ValueError("the model has no mass to report")
    mass, com, inertia = _total_values(rep)
    reference_point = {"center_of_mass": com, "origin": [0.0, 0.0, 0.0], "custom": [float(v) for v in point_m]}
    data = {
        "format": "SpaceMissionStudio mass properties report 1",
        "spacecraft": spacecraft,
        "mass_kg": mass,
        "center_of_mass_m": com,
        "inertia_kg_m2": inertia,
        "inertia_about": "center_of_mass",
        "products_of_inertia": "tensor",
        "reference_point_m": reference_point[reference],
        "inertia_about_reference_kg_m2": [[_clean(float(v)) for v in row]
                                          for row in rep.inertia_about(reference, point_m)],
        "parts": [],
    }
    for row in rep.rows:
        entry = {"name": row.name, "kind": row.kind, "mass_kg": _clean(row.mass_kg), "counts": row.counts,
                 "share": _clean(row.share(rep.total.mass_kg)), "volume_m3": row.volume_m3, "area_m2": row.area_m2,
                 "material": row.material}
        if row.props is not None:
            entry["center_of_mass_m"] = [_position(float(v)) for v in row.props.center_of_mass_m]
            entry["inertia_kg_m2"] = [[_clean(float(v)) for v in r] for r in row.props.inertia_kg_m2]
        data["parts"].append(entry)
    return data


def write_json(path, rep: Report, spacecraft: str = "", reference: str = "center_of_mass",
               point_m=(0.0, 0.0, 0.0)) -> None:
    """Write the report as JSON: the keys :mod:`.mass_import` reads (the
    total about its centre of mass, tensor form), then the inertia about
    the chosen reference point and one entry per row."""
    data = to_json(rep, spacecraft, reference, point_m)
    Path(path).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def write_csv(path, rep: Report) -> None:
    """Write the total as :mod:`.mass_import`'s ``quantity,value`` CSV."""
    if rep.total.mass_kg <= 0.0:
        raise ValueError("the model has no mass to report")
    mass, com, i = _total_values(rep)
    rows = [("quantity", "value"), ("mass_kg", mass), ("com_x_m", com[0]), ("com_y_m", com[1]), ("com_z_m", com[2]),
            ("Ixx", i[0][0]), ("Iyy", i[1][1]), ("Izz", i[2][2]), ("Ixy", i[0][1]), ("Ixz", i[0][2]),
            ("Iyz", i[1][2]), ("inertia_about", "center_of_mass"), ("products_of_inertia", "tensor")]
    with open(path, "w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows(rows)


PARTS_CSV_HEADER = ("name", "kind", "mass_kg", "counts", "share_percent", "com_x_m", "com_y_m", "com_z_m",
                    "volume_m3", "area_m2", "material")


def parts_table(rep: Report) -> list[list[str]]:
    """The rows as text cells, :data:`PARTS_CSV_HEADER` order."""
    def number(value) -> str:
        return "" if value is None else f"{value:.6g}"

    table = []
    for row in rep.rows:
        com = [_position(float(v)) for v in row.props.center_of_mass_m] if row.props is not None else [None] * 3
        table.append([row.name, row.kind, number(row.mass_kg), "yes" if row.counts else "no",
                      number(100.0 * row.share(rep.total.mass_kg)), *(number(v) for v in com),
                      number(row.volume_m3), number(row.area_m2), row.material])
    return table


def write_parts_csv(path, rep: Report) -> None:
    """Write the rows as a CSV table with a header row."""
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(PARTS_CSV_HEADER)
        writer.writerows(parts_table(rep))
